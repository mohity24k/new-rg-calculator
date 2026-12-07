"""Reaction validity: can the product come from the materials that were entered?

Four checks, from certain to heuristic:
  structures     the product and reactant structures are known (otherwise nothing can be checked)
  elements       every element of the product is supplied by a reactant, reagent, base or additive
  carbon         the reactants (with coefficients up to 3) supply the product's carbon atoms
  incorporation  maximum common substructure: each reactant is largely found in the product, and
                 the product is largely built from the reactants
  mapping        optional: atom mapping with RXNMapper (a model trained on patent reactions);
                 every reactant should contribute atoms, and the model's confidence should not be low

The result is a warning for the user, never a block: an unusual but correct reaction (an atom
donated by a reagent, a rearrangement) can fail a heuristic check. Thresholds: config/validity.yaml.
"""

from __future__ import annotations

import logging
from collections import Counter
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from typing import Optional

from gms import config
from gms.chem import stoich
from gms.chem.structure import rdkit
from gms.model import Reaction

log = logging.getLogger(__name__)

LEVELS = ("ok", "warning", "error", "skipped")
VERDICT_LABEL = {"consistent": "Consistent", "questionable": "Check the reaction",
                 "inconsistent": "Product cannot come from these inputs", "unknown": "Not checked"}


@dataclass
class Check:
    code: str
    level: str            # ok | warning | error | skipped
    title: str
    detail: str = ""


@dataclass
class Validity:
    verdict: str          # consistent | questionable | inconsistent | unknown
    checks: list = field(default_factory=list)
    mapped_smiles: Optional[str] = None
    mapper_confidence: Optional[float] = None

    @property
    def label(self) -> str:
        return VERDICT_LABEL[self.verdict]

    def to_dict(self) -> dict:
        d = asdict(self)
        d["label"] = self.label
        return d


def _mol(smiles: Optional[str]):
    if not smiles:
        return None
    m = rdkit().MolFromSmiles(smiles)
    return m if m is not None and m.GetNumAtoms() > 0 else None


def _elements(mol) -> Counter:
    return Counter(a.GetSymbol() for a in mol.GetAtoms() if a.GetAtomicNum() > 1)


def _heavy(mol) -> int:
    return sum(1 for a in mol.GetAtoms() if a.GetAtomicNum() > 1)


# --- structure comparison -------------------------------------------------------------------

@lru_cache(maxsize=512)
def _mcs_query(reactant_smiles: str, product_smiles: str, timeout: int) -> Optional[str]:
    from rdkit.Chem import rdFMCS
    r, p = _mol(reactant_smiles), _mol(product_smiles)
    if r is None or p is None:
        return None
    res = rdFMCS.FindMCS([r, p], timeout=timeout, ringMatchesRingOnly=True, completeRingsOnly=True,
                         atomCompare=rdFMCS.AtomCompare.CompareElements,
                         bondCompare=rdFMCS.BondCompare.CompareAny)     # bond orders change in reactions
    return res.smartsString if res.numAtoms > 0 else None


def incorporation(reactants: list[tuple[str, str]], product_smiles: str, timeout: int = 2,
                  max_copies: int = 3) -> dict:
    """For each (name, smiles) reactant: the share of its heavy atoms found in the product (MCS);
    and the share of the product's heavy atoms covered by the reactants together. Matches are
    assigned greedily (largest common substructure first) so two reactants cannot claim the same product atom;
    a reactant can be matched up to `max_copies` times (e.g. two equivalents of an aldehyde)."""
    Chem = rdkit()
    p = _mol(product_smiles)
    covered, per = set(), {}
    queries = []
    for name, smi in reactants:
        q = _mcs_query(smi, product_smiles, timeout)
        queries.append((name, smi, Chem.MolFromSmarts(q) if q else None))
    # the largest common substructure claims its product atoms first (not the largest reactant:
    # a pinacol boronate is large, but only its aryl group ends up in the product)
    for name, smi, query in sorted(queries, key=lambda x: -(x[2].GetNumAtoms() if x[2] is not None else 0)):
        r = _mol(smi)
        if r is None or query is None:
            per[name] = {"found": 0, "atoms": _heavy(r) if r is not None else 0, "copies": 0}
            continue
        matches = p.GetSubstructMatches(query, uniquify=False, maxMatches=500)
        copies = 0
        for _ in range(max_copies):
            best = max(matches, key=lambda m: len(set(m) - covered), default=())
            new = set(best) - covered
            # a further copy counts only if it is a whole new match, not a few leftover atoms
            if not new or (copies and len(new) < len(best)):
                break
            covered |= new
            copies += 1
        per[name] = {"found": query.GetNumAtoms(), "atoms": _heavy(r), "copies": copies}
    return {"per_reactant": per, "product_atoms": _heavy(p), "covered": len(covered)}


# --- optional atom mapping --------------------------------------------------------------------

_MAPPER = None


def mapper_available() -> bool:
    try:
        import rxnmapper  # noqa: F401
        return True
    except Exception:
        return False


def _mapper():
    global _MAPPER
    if _MAPPER is None:
        from rxnmapper import RXNMapper
        _MAPPER = RXNMapper()
    return _MAPPER


def map_reaction(rxn_smiles: str) -> Optional[dict]:
    """{'mapped_rxn', 'confidence'} from RXNMapper, or None if it is not installed or fails."""
    if not mapper_available():
        return None
    try:
        return _mapper().get_attention_guided_atom_maps([rxn_smiles])[0]
    except Exception:                     # the check must never break the analysis
        log.exception("atom mapping failed")
        return None


def _canon(mol) -> str:
    m = rdkit().Mol(mol)
    for a in m.GetAtoms():
        a.SetAtomMapNum(0)
    return rdkit().MolToSmiles(m)


def mapped_contributions(mapped_rxn: str) -> tuple[dict, int]:
    """({canonical SMILES of a left-side molecule: how many of its atoms carry a map number that
    appears in the product}, number of product heavy atoms that are unmapped or mapped to an atom of
    another element). Molecules are matched by structure, not position: the mapper reorders the
    left side and splits salts into ions. The model maps every product atom it can, even when it
    must pair, say, a benzene carbon with a methoxy carbon; the second number counts what it could
    not explain at all."""
    Chem = rdkit()
    left, _, right = mapped_rxn.partition(">>")
    prod = Chem.MolFromSmiles(right)
    frags = [m for m in (Chem.MolFromSmiles(f) for f in left.split(".")) if m is not None]
    source = {a.GetAtomMapNum(): a.GetSymbol() for m in frags for a in m.GetAtoms() if a.GetAtomMapNum()}
    in_product, unexplained = set(), 0
    for a in (prod.GetAtoms() if prod is not None else []):
        n = a.GetAtomMapNum()
        if n:
            in_product.add(n)
        if a.GetAtomicNum() > 1 and (not n or source.get(n) != a.GetSymbol()):
            unexplained += 1
    contrib: dict = {}
    for m in frags:
        k = _canon(m)
        contrib[k] = contrib.get(k, 0) + sum(1 for a in m.GetAtoms() if a.GetAtomMapNum() in in_product)
    return contrib, unexplained


def _contribution(contrib: dict, smiles: str) -> int:
    """Atoms of one material (possibly a salt: several fragments) that end up in the product."""
    m = _mol(smiles)
    return sum(contrib.get(_canon(f), 0) for f in rdkit().GetMolFrags(m, asMols=True)) if m is not None else 0


# --- the check -----------------------------------------------------------------------------

def check(reaction: Reaction) -> Validity:
    cfg = config.load("validity")
    checks: list[Check] = []
    product = reaction.product
    p = _mol(product.smiles) if product else None
    reactants = reaction.by_role("reactant")
    missing = [c.name for c in reactants if _mol(c.smiles) is None]

    if p is None:
        checks.append(Check("structures", "skipped", "Product structure unknown",
                            "The product's structure was not recognised, so the reaction cannot be checked. "
                            "Give a SMILES for the product in the advanced columns."))
        return Validity("unknown", checks)
    if missing:
        checks.append(Check("structures", "warning", "Some reactant structures unknown",
                            "Not recognised: " + ", ".join(missing) + ". The checks below use the other materials only."))
    else:
        checks.append(Check("structures", "ok", "All structures known"))

    # 1. elements
    donors = [c for c in reaction.by_role(*cfg["donor_roles"]) if _mol(c.smiles) is not None]
    others = [c for c in reaction.by_role("reaction_solvent", "catalyst") if _mol(c.smiles) is not None]
    have = set().union(*(_elements(_mol(c.smiles)) for c in donors)) if donors else set()
    have_other = set().union(*(_elements(_mol(c.smiles)) for c in others)) if others else set()
    need = set(_elements(p))
    lacking = sorted(need - have)
    if not lacking:
        checks.append(Check("elements", "ok", "Every element of the product is supplied"))
    else:
        only_other = [e for e in lacking if e in have_other]
        nowhere = [e for e in lacking if e not in have_other]
        if nowhere:
            checks.append(Check("elements", "error" if not missing else "warning",
                                "Element not supplied by any input",
                                f"The product contains {', '.join(nowhere)}, but no material with a known structure "
                                "does. A reactant or reagent is missing or wrong, or the product is wrong."))
        if only_other:
            src = [c.name for c in others if set(only_other) & set(_elements(_mol(c.smiles)))]
            checks.append(Check("elements", "warning", "Element supplied only by a solvent or catalyst",
                                f"{', '.join(only_other)} in the product comes only from {', '.join(src)}. If that "
                                "material is incorporated, give it the role 'reactant' (this changes AE and RME)."))

    # 2. carbon balance (reactants only, coefficients 1-3)
    rs = [c.smiles for c in reactants if _mol(c.smiles) is not None]
    inferred = stoich.infer_coefficients(rs, product.smiles) if rs else None
    if inferred is not None:
        if inferred["covered"]:
            checks.append(Check("carbon", "ok", "The reactants can supply the product's carbon atoms",
                                "Allowing up to 3 equivalents of each reactant."))
        else:
            pc = _elements(p).get("C", 0)
            rc = sum(_elements(_mol(s)).get("C", 0) for s in rs)
            checks.append(Check("carbon", "warning", "Not enough carbon in the reactants",
                                f"The product has {pc} carbon atoms; the reactants have {rc} together (up to 3 equivalents "
                                "each still does not cover it). A reactant may be missing, or have another role in the table."))

    # 3. incorporation (maximum common substructure)
    m = cfg["mcs"]
    named = [(c.name, c.smiles) for c in reactants if _mol(c.smiles) is not None]
    if named:
        inc = incorporation(named, product.smiles, m["timeout_s"])
        # small reactants (ammonia, methylamine) still count for the coverage, but are too small
        # for a meaningful "is it in the product" test of their own
        low = [f"{n} ({d['found']} of {d['atoms']} atoms)" for n, d in inc["per_reactant"].items()
               if d["atoms"] > m["ignore_reactants_below_atoms"] and d["found"] / d["atoms"] < m["min_reactant_fraction"]]
        cov = inc["covered"] / inc["product_atoms"] if inc["product_atoms"] else 1.0
        if low:
            checks.append(Check("incorporation", "warning", "A reactant is hardly found in the product",
                                "Largest common substructure with the product: " + "; ".join(low)
                                + ". Is this material a reactant, or is the product right?"))
        if cov < m["min_product_coverage"]:
            checks.append(Check("incorporation", "warning", "Part of the product is not found in the reactants",
                                f"Only {inc['covered']} of the product's {inc['product_atoms']} heavy atoms match a reactant "
                                f"({100 * cov:.0f}%). A reactant may be missing or wrong."))
        if not low and cov >= m["min_product_coverage"]:
            checks.append(Check("incorporation", "ok", "The product is built from the reactants",
                                f"{inc['covered']} of {inc['product_atoms']} product heavy atoms match a reactant."))

    # 4. optional atom mapping
    mapped, conf = None, None
    mc = cfg["mapper"]
    if not mc["enabled"]:
        pass
    elif not mapper_available():
        checks.append(Check("mapping", "skipped", "Atom mapping not installed",
                            "Install the optional package (requirements-ml.txt) for an atom-mapping check."))
    else:
        left = [c for c in reaction.by_role("reactant", "reagent") if _mol(c.smiles) is not None]
        rxn = ".".join(rdkit().MolToSmiles(_mol(c.smiles)) for c in left) + ">>" + rdkit().MolToSmiles(p)
        res = map_reaction(rxn) if left and len(rxn) <= mc["max_smiles_length"] else None
        if res is None:
            checks.append(Check("mapping", "skipped", "Atom mapping not possible for this reaction"))
        else:
            mapped, conf = res["mapped_rxn"], float(res["confidence"])
            contrib, unexplained = mapped_contributions(mapped)
            dead = [c.name for c in left if c.role == "reactant" and _contribution(contrib, c.smiles) == 0]
            if dead:
                checks.append(Check("mapping", "warning", "A reactant contributes no atoms (atom mapping)",
                                    f"The atom mapping assigns no product atom to: {', '.join(dead)}."))
            if unexplained:
                checks.append(Check("mapping", "warning", "Product atoms without a source (atom mapping)",
                                    f"{unexplained} heavy atom(s) of the product could not be traced to an atom of the "
                                    "same element in the reactants or reagents."))
            if conf < mc["min_confidence"]:
                checks.append(Check("mapping", "warning", "Atom mapping has low confidence",
                                    f"Confidence {conf:.2f} (below {mc['min_confidence']:g}). The mapping model finds "
                                    "this transformation unusual."))
            if not dead and not unexplained and conf >= mc["min_confidence"]:
                checks.append(Check("mapping", "ok", "Atom mapping finds a consistent transformation",
                                    f"Confidence {conf:.2f}."))

    levels = {c.level for c in checks}
    verdict = "inconsistent" if "error" in levels else "questionable" if "warning" in levels else "consistent"
    return Validity(verdict, checks, mapped, conf)
