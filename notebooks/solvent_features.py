"""Features for the Level 2 solvent compatibility model.

Shared by notebooks/solvent_model.py (training) and notebooks/solvent_explain.py
(attribution). Experiment code: nothing in gms/ or ui/ imports it.

Two design choices matter.

1. The reaction side uses an **explicit substructure library**, not hashed fingerprint bits.
   RDKit's unhashed Morgan identifiers are collision-free, so each feature index means exactly
   one substructure environment. Hashing saturates long before this: a 4096-bit fingerprint
   uses every bit on this dataset, so several substructures share each one and an attribution
   on that bit cannot be read back to chemistry. Kim et al. (Chem. Sci. 2021, 12, 11028) made
   the same change for the same reason.

2. The solvent side carries **no greenness information** - no CHEM21 safety, health or
   environmental score, and no ranking. The model must judge whether a solvent *works*, and
   nothing else. Greenness is applied afterwards, when the candidates are re-ranked. Mixing
   the two would make the re-rank meaningless, because the model would already be preferring
   green solvents for reasons unrelated to chemistry.
"""

from __future__ import annotations

import collections
import gzip
import json
import sys
from pathlib import Path

import numpy as np
from scipy import sparse

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "gms" / "data" / "precedent_reactions.jsonl.gz"
RADIUS = 2
LIBRARY_SIZE = 4096          # most frequent substructures kept
MIN_REACTIONS = 5            # a substructure must appear in at least this many (paper: 5)
SOLVENT_BITS = 1024
SEED = 20261219

CLASSES = ("amide_coupling", "suzuki_miyaura", "reductive_amination")


# ---------------------------------------------------------------- rdkit helpers

def morgan_generator():
    from rdkit.Chem import rdFingerprintGenerator
    return rdFingerprintGenerator.GetMorganGenerator(radius=RADIUS)


def substructure_counts(smiles, gen, chem):
    """{unhashed Morgan identifier: count} for a molecule or a dot-joined set."""
    mol = chem.MolFromSmiles(smiles) if smiles else None
    if mol is None:
        return {}
    return gen.GetSparseCountFingerprint(mol).GetNonzeroElements()


def substructure_atoms(smiles, chem, gen):
    """{identifier: ((atom index, radius), ...)} - where each substructure sits.

    Used by the attribution step to colour the atoms behind a feature."""
    from rdkit.Chem import rdFingerprintGenerator
    mol = chem.MolFromSmiles(smiles) if smiles else None
    if mol is None:
        return {}, None
    output = rdFingerprintGenerator.AdditionalOutput()
    output.AllocateBitInfoMap()
    gen.GetSparseCountFingerprint(mol, additionalOutput=output)
    return output.GetBitInfoMap(), mol


# ---------------------------------------------------------------- reactions

def load_reactions():
    """Reactions that name a solvent and parse on both sides."""
    from rdkit import Chem, RDLogger
    RDLogger.DisableLog("rdApp.*")
    gen = morgan_generator()

    rows = []
    with gzip.open(DATA, "rt") as handle:
        for line in handle:
            rec = json.loads(line)
            solvents = rec.get("solvents") or []
            reactants = rec.get("reactants") or []
            if not solvents or not reactants or rec.get("class") not in CLASSES:
                continue
            product = substructure_counts(rec.get("product"), gen, Chem)
            educts = substructure_counts(".".join(reactants), gen, Chem)
            if not product or not educts:
                continue
            rows.append({
                "id": rec["id"],
                "source": rec.get("source") or rec["id"],
                "class": rec["class"],
                "solvents": tuple(sorted(set(solvents))),
                "product": product,
                "reactants": educts,
                "temperature_c": rec.get("temperature_c"),
                "ml_per_mmol": rec.get("ml_per_mmol"),
            })
    return rows


def split_by_patent(rows, holdout=0.15, seed=SEED):
    """Group split. A random split leaks: one patent contributes many similar reactions."""
    import random
    patents = sorted({r["source"] for r in rows})
    random.Random(seed).shuffle(patents)
    held = set(patents[: int(len(patents) * holdout)])
    return ([r for r in rows if r["source"] not in held],
            [r for r in rows if r["source"] in held])


def build_library(train_rows, size=LIBRARY_SIZE, min_reactions=MIN_REACTIONS):
    """Identifier -> feature index, for the most frequent substructures in the training set.

    Counted by *reactions containing* the substructure, not by total occurrences, so a
    substructure repeated many times in one molecule does not dominate."""
    seen = collections.Counter()
    for row in train_rows:
        for identifier in set(row["product"]) | set(row["reactants"]):
            seen[identifier] += 1
    keep = [i for i, n in seen.most_common() if n >= min_reactions][:size]
    return {identifier: index for index, identifier in enumerate(keep)}, seen


def reaction_matrix(rows, library):
    """Sparse reaction features.

    Three blocks: the difference (product minus reactants, the transformation), the product
    itself (its context: size, functional groups, likely solubility), and the reaction class.
    """
    size = len(library)
    width = 2 * size + len(CLASSES) + 2
    data, indices, indptr = [], [], [0]

    for row in rows:
        values = {}
        for identifier, count in row["product"].items():
            index = library.get(identifier)
            if index is not None:
                values[index] = values.get(index, 0.0) + count
                values[size + index] = values.get(size + index, 0.0) + count
        for identifier, count in row["reactants"].items():
            index = library.get(identifier)
            if index is not None:
                values[index] = values.get(index, 0.0) - count

        offset = 2 * size
        values[offset + CLASSES.index(row["class"])] = 1.0
        temperature = row.get("temperature_c")
        if temperature is not None:
            values[offset + len(CLASSES)] = float(temperature) / 100.0
        concentration = row.get("ml_per_mmol")
        if concentration is not None:
            values[offset + len(CLASSES) + 1] = min(float(concentration), 100.0) / 10.0

        for index in sorted(k for k, v in values.items() if v != 0.0):
            indices.append(index)
            data.append(values[index])
        indptr.append(len(indices))

    return sparse.csr_matrix(
        (np.array(data, dtype=np.float32), np.array(indices), np.array(indptr)),
        shape=(len(rows), width))


# ---------------------------------------------------------------- solvents

def chem21_table():
    sys.path.insert(0, str(ROOT))
    from gms.chem import solvents
    return solvents.table()


FAMILIES = ("alcohol", "ester", "ether", "ketone", "hydrocarbon", "aromatic", "halogenated",
            "amide", "nitrile", "sulfoxide", "acid", "base", "water", "other")


def solvent_vector(smiles, info, gen, chem):
    """Structure plus bulk properties. No greenness: see the module docstring."""
    from rdkit import DataStructs
    from rdkit.Chem import rdFingerprintGenerator

    bits = np.zeros(SOLVENT_BITS, dtype=np.float32)
    mol = chem.MolFromSmiles(smiles) if smiles else None
    if mol is not None:
        hashed = rdFingerprintGenerator.GetMorganGenerator(
            radius=RADIUS, fpSize=SOLVENT_BITS).GetFingerprint(mol)
        array = np.zeros(SOLVENT_BITS, dtype=np.int8)
        DataStructs.ConvertToNumpyArray(hashed, array)
        bits = array.astype(np.float32)

    extra = np.zeros(6 + len(FAMILIES), dtype=np.float32)
    if mol is not None:
        from rdkit.Chem import Crippen, Descriptors
        extra[0] = Descriptors.MolWt(mol) / 100.0
        extra[1] = Crippen.MolLogP(mol)
        extra[2] = Descriptors.TPSA(mol) / 50.0
    if info is not None:
        if info.bp_c is not None:
            extra[3] = info.bp_c / 100.0
        if info.density_g_ml is not None:
            extra[4] = info.density_g_ml
        extra[5] = {"miscible": 1.0, "partially miscible": 0.5}.get(
            (info.water_miscibility or "").strip().lower(), 0.0)
        family = (info.family or "other").strip().lower()
        for n, name in enumerate(FAMILIES):
            if name in family:
                extra[6 + n] = 1.0
                break
        else:
            extra[6 + FAMILIES.index("other")] = 1.0
    return np.concatenate([bits, extra])


def solvent_catalogue(rows):
    """Every solvent that can be scored: those used in the data, plus every CHEM21 solvent.

    The CHEM21 entries that never appear in the data are the point of the whole exercise -
    dimethyl carbonate and the other recommended solvents a counting method can never reach."""
    from rdkit import Chem, RDLogger
    RDLogger.DisableLog("rdApp.*")
    gen = morgan_generator()
    table = chem21_table()

    used = collections.Counter()
    for row in rows:
        used.update(row["solvents"])

    keys = sorted(set(used) | set(table))
    vectors, index, meta = [], {}, []
    for key in keys:
        info = table.get(key)
        vectors.append(solvent_vector(key, info, gen, Chem))
        index[key] = len(index)
        meta.append({
            "smiles": key,
            "name": info.name if info else key,
            "uses": used.get(key, 0),
            "chem21": info.ranking if info else None,
        })
    return np.vstack(vectors).astype(np.float32), index, meta
