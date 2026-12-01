"""Write docs/report/substitution_rules.md: a readable table of gms/data/substitutions.yaml.

    python scripts/make_rules_table.py
"""

import collections
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CLS = {"amide_coupling": "Amide coupling", "suzuki_miyaura": "Suzuki–Miyaura", "reductive_amination": "Reductive amination",
       "any": "Any reaction"}
KIND = {"reaction_solvent": "Reaction solvent", "workup_solvent": "Work-up solvent", "purification_solvent": "Chromatography solvent",
        "reagent": "Reagent", "catalyst": "Catalyst", "base": "Base", "additive": "Additive", "purification_method": "Purification method"}
EV = {"class_specific_study": "study on this class", "general_guide": "general guide", "single_report": "single report"}


def amount(a):
    if a is None:
        return "–"
    if isinstance(a, dict):
        return f"{a['equiv']:g} equiv" if "equiv" in a else f"{a['mol_percent']:g} mol%"
    return a.replace("_", " ")


def esc(t):
    return str(t).replace("|", "\\|").replace("\n", " ")


def main():
    rules = yaml.safe_load((ROOT / "gms/data/substitutions.yaml").read_text(encoding="utf-8"))["rules"]
    out = ["# Substitution rules", "",
           "Generated from `gms/data/substitutions.yaml` by `python scripts/make_rules_table.py`. Do not edit by hand.", "",
           f"**{len(rules)} rules, {sum(len(r['replacements']) for r in rules)} replacements.** "
           "A rule applies when the reaction is of the listed class (or the class is \"any\") and a material with a matching "
           "role has the same structure as the target. Each replacement then becomes one candidate, which must still pass "
           "the no-regression check.", "",
           "Evidence: **study on this class** = a published study tested this change on this reaction class; "
           "**general guide** = a solvent or reagent guide recommends it, not tested on this class; "
           "**single report** = one report with narrow scope. "
           "References: ✓ = content confirmed during curation, ✗ = the reference exists but its content was not confirmed.", ""]
    for cls in CLS:
        out += [f"## {CLS[cls]}", "", "| Rule | Kind | Replace | With | Amount | Adds | Evidence | References |",
                "|---|---|---|---|---|---|---|---|"]
        for r in (r for r in rules if cls in r["classes"]):
            tgt = r["target"].get("name") or r["target"].get("step")
            for i, rep in enumerate(r["replacements"]):
                refs = "; ".join(f"{s['citation'].split(',')[0].split(' and ')[0]} {'✓' if s.get('verified') else '✗'}"
                                 for s in rep.get("sources", []))
                adds = ", ".join(f"{a['name']} ({a['equiv']} equiv)" if a.get("equiv") else a["name"]
                                 for a in rep.get("adds") or []) or "–"
                first = i == 0
                out.append(f"| {r['id'] if first else ''} | {KIND[r['kind']] if first else ''} | {esc(tgt) if first else ''} | "
                           f"{esc(rep.get('name') or rep.get('step'))} | {amount(rep.get('amount'))} | {esc(adds)} | "
                           f"{EV[rep['evidence']]} | {esc(refs)} |")
        out.append("")
    out += ["## Why each target is replaced", "", "| Rule | Problem with the target |", "|---|---|"]
    out += [f"| {r['id']} | {esc(r['problem'])} |" for r in rules]
    out += ["", "The scope (where the change has worked) and the caveats (where it may fail) of every replacement are "
            "shown in the app with each suggestion, and are in the YAML file."]
    path = ROOT / "docs/report/substitution_rules.md"
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    print("wrote", path)


if __name__ == "__main__":
    main()
