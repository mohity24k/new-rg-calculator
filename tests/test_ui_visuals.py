"""The reaction scheme and the score card visuals (no browser, no network)."""

from gms import diagnosis, examples, greenness, scoring
from gms.model import Component, Reaction
from ui import charts, scheme


def test_scheme_draws_structures_and_escapes_names():
    r = Reaction(name="x", components=[
        Component("[bad](https://evil.example) <script>", "reactant", mass_g=1, smiles="CC(=O)O"),
        Component("unknown thing", "reactant", mass_g=1),
        Component("HATU", "reagent", mass_g=1),
        Component("DMF", "reaction_solvent", volume_ml=5),
        Component("product", "product", mass_g=1, smiles="CC(=O)OC")], temperature_c=25, time_h=2)
    h = scheme.scheme_html(r)
    assert h.count("<svg") == 2                              # one reactant without a structure
    assert "structure not recognised" in h
    assert "<script>" not in h and "](https://evil.example)" not in h
    assert "HATU" in h and "DMF" in h and "25 °C" in h and "2 h" in h


def test_scheme_without_product_or_reactants():
    h = scheme.scheme_html(Reaction(name="empty", components=[]))
    assert "no reactant" in h and "no product" in h


def test_score_card_visuals_for_an_example():
    r, s, _ = scoring.prepare_and_score(examples.load("example-amide-hatu-dmf"))
    g = s.greenness
    hero = charts.score_hero(g, greenness.sensitivity(g))
    assert f"{g['score']:.2f}" in hero and "Not green" in hero and "Capped" in hero
    fig = charts.desirability_figure(g)
    assert fig is not None and len(fig.data[1].x) == len(g["desirabilities"])
    stages = charts.stage_figure(diagnosis.stage_breakdown(s)["by_stage"], s.metrics["pmi"])
    assert stages is not None and abs(sum(t.x[0] for t in stages.data) - s.metrics["pmi"]) < 1e-6 * s.metrics["pmi"]


def test_score_hero_without_a_score():
    g = {"score": None, "verdict": "unknown", "caps": []}
    assert "not enough data" in charts.score_hero(g, None)


def test_side_by_side_marks_the_changed_materials():
    from gms import suggest
    r, s, _ = scoring.prepare_and_score(examples.load("example-amide-hatu-dmf"))
    c = next(c for c in suggest.suggest(r, s) if c.status == "passed" and "DMF" in c.title)
    old, new = scheme.changed_names(r, c.reaction)
    assert "DMF" in old and new and "DMF" not in new
    left = scheme.scheme_html(r, compact=True, marked=old, mark="old")
    right = scheme.scheme_html(c.reaction, compact=True, marked=new, mark="new")
    assert 'gms-chg old">DMF<' in left and 'gms-chg new"' in right
    fig = charts.compare_desirability_figure([("Original", s.greenness), ("<a href='x'>alt</a>", c.score.greenness)])
    assert len(fig.data) == 2 and "<a" not in fig.data[1].name
    rows = charts.stages_figure([("Original", diagnosis.stage_breakdown(s)["by_stage"]),
                                 ("Alternative", diagnosis.stage_breakdown(c.score)["by_stage"])])
    assert len(rows.data) == 3 and len(rows.data[0].x) == 2
    assert "&lt;b&gt;" in charts.mini_score("<b>x</b>", s.greenness, charts.SERIES[0])


def test_diagnosis_visuals_for_an_example():
    r, s, _ = scoring.prepare_and_score(examples.load("example-amide-hatu-dmf"))
    findings = diagnosis.diagnose(r, s)
    assert findings
    # every finding code maps to one of the four types shown on the page
    assert {charts.finding_type(f.code) for f in findings} <= set(charts.FINDING_TYPES)
    fig = charts.impact_figure(findings, s.greenness["score"])
    bars = [t for t in fig.data if t.type == "bar"]
    assert sum(len(t.y) for t in bars) == sum(f.greenness_gain is not None for f in findings)
    assert all(b == s.greenness["score"] for t in bars for b in t.base)
    assert not any(lbl in ("+0.00", "-0.00") for t in bars for lbl in t.text)
    assert charts.impact_figure(findings, None) is None

    total = s.totals["total_input_mass_g"]
    mass = charts.material_mass_figure(s.contributions, total, 0.2)
    labels = [lbl for t in mass.data for lbl in t.text]
    assert sum(len(t.y) for t in mass.data) == sum(c["mass_g"] > 0 for c in s.contributions)
    assert any("hotspot" in lbl for lbl in labels)
    assert charts.material_mass_figure(s.contributions, 0, 0.2) is None

    heat = charts.hazard_heatmap(s.hazards)
    assert heat is not None and list(heat.data[0].x) == ["Health", "Safety", "Environ."]
    assert charts.hazard_heatmap([]) is None


def test_hazard_heatmap_escapes_names():
    heat = charts.hazard_heatmap([{"name": "<b>x</b>", "health": 9, "safety": None, "environment": 2, "worst": 9}])
    assert "<b>x</b>" not in list(heat.data[0].y)
