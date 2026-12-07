"""Atom mapping with the real RXNMapper model. Skipped unless the optional package is installed
(requirements-ml.txt). The model runs locally; no network."""

import pytest

pytest.importorskip("rxnmapper")

from gms import examples, scoring  # noqa: E402
from gms.chem import validity  # noqa: E402


def test_mapper_accepts_the_example_and_flags_the_wrong_reactants():
    r, _, _ = scoring.prepare_and_score(examples.load("example-amide-hatu-dmf"))
    good = validity.check(r)
    assert good.verdict == "consistent" and good.mapper_confidence > 0.5
    r.components[0].name, r.components[0].smiles = "salicylic acid", "OC(=O)c1ccccc1O"
    r.components[1].name, r.components[1].smiles = "benzene", "c1ccccc1"
    bad = validity.check(r)
    assert bad.verdict == "questionable"
    assert bad.mapper_confidence < good.mapper_confidence
