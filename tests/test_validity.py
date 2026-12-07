"""Reaction validity check (no network; the optional atom-mapping model is not needed)."""

import pytest

from gms import examples, scoring
from gms.chem import validity


@pytest.fixture(autouse=True)
def no_mapper(monkeypatch):
    monkeypatch.setattr(validity, "mapper_available", lambda: False)


def _example(name="example-amide-hatu-dmf"):
    r, _, _ = scoring.prepare_and_score(examples.load(name))
    return r


@pytest.mark.parametrize("name", ["example-amide-hatu-dmf", "example-suzuki-dioxane", "example-redam-dce"])
def test_the_examples_are_consistent(name):
    v = validity.check(_example(name))
    assert v.verdict == "consistent", [(c.code, c.detail) for c in v.checks]
    assert any(c.code == "mapping" and c.level == "skipped" for c in v.checks)


def test_wrong_reactants_are_flagged():
    """The case reported by the user: salicylic acid + benzene cannot give the benzylamide."""
    r = _example()
    r.components[0].name, r.components[0].smiles = "salicylic acid", "OC(=O)c1ccccc1O"
    r.components[1].name, r.components[1].smiles = "benzene", "c1ccccc1"
    v = validity.check(r)
    assert v.verdict == "questionable"
    assert any(c.code == "incorporation" and c.level == "warning" for c in v.checks)


def test_an_element_no_input_supplies_is_an_error():
    r = _example()
    r.product.smiles = "COc1ccc(cc1)C(=O)NCc1ccc(Cl)cc1"
    v = validity.check(r)
    assert v.verdict == "inconsistent"
    assert any(c.code == "elements" and c.level == "error" and "Cl" in c.detail for c in v.checks)


def test_an_element_only_in_the_solvent_is_a_warning():
    r = _example()
    r.product.smiles = "COc1ccc(cc1)C(=O)NCc1ccc(Cl)cc1"
    solvent = r.by_role("reaction_solvent")[0]
    solvent.name, solvent.smiles = "dichloromethane", "ClCCl"
    v = validity.check(r)
    assert v.verdict == "questionable"
    assert any("dichloromethane" in c.detail for c in v.checks if c.code == "elements")


def test_unknown_product_is_not_checked():
    r = _example()
    r.product.smiles = None
    assert validity.check(r).verdict == "unknown"


def test_two_equivalents_of_a_reactant_cover_the_product():
    """Double reductive amination with acetaldehyde: one acetaldehyde record, two ethyl groups."""
    cov = validity.incorporation([("amine", "Nc1ccccc1"), ("acetaldehyde", "CC=O")], "CCN(CC)c1ccccc1")
    assert cov["covered"] == cov["product_atoms"]
    assert cov["per_reactant"]["acetaldehyde"]["copies"] == 2


def test_pinacol_boronate_is_not_flagged():
    r = _example("example-suzuki-dioxane")
    boronic = next(c for c in r.by_role("reactant") if "boronic" in c.name)
    boronic.smiles = "CC1(C)OB(c2ccccc2)OC1(C)C"       # phenyl Bpin: 9 of 15 atoms leave
    assert validity.check(r).verdict == "consistent"


def test_mapped_contributions_match_molecules_by_structure():
    """The mapper reorders the left side and splits salts; contributions are matched by structure."""
    mapped = ("[CH2:1]=[O:2].[Na+].[BH4-].[NH2:3][c:4]1[cH:5][cH:6][cH:7][cH:8][cH:9]1"
              ">>[CH3:1][NH:3][c:4]1[cH:5][cH:6][cH:7][cH:8][cH:9]1")
    contrib, unexplained = validity.mapped_contributions(mapped)
    assert unexplained == 0
    assert validity._contribution(contrib, "C=O") == 1
    assert validity._contribution(contrib, "Nc1ccccc1") == 7
    assert validity._contribution(contrib, "[Na+].[BH4-]") == 0
    _, unexplained = validity.mapped_contributions("[cH:1]1[cH:2][cH:3][cH:4][cH:5][cH:6]1>>[CH3:1][O:2]c1ccccc1")
    assert unexplained >= 1                              # O mapped to a carbon, unmapped ring atoms


def test_the_check_never_breaks_on_bad_smiles():
    r = _example()
    r.components[0].smiles = "not a smiles"
    v = validity.check(r)
    assert v.verdict in ("questionable", "inconsistent")
    assert v.checks[0].code == "structures" and v.checks[0].level == "warning"
