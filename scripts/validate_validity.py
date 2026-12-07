"""How well does the reaction validity check separate real reactions from wrong ones?

Real: patent reactions from the bundled precedent set (ORD, USPTO grants) with exactly two reactants.
Wrong, made from the same records (fixed seed, so the result is reproducible):
  wrong product    the product of another reaction of the same class
  wrong reactant   one reactant replaced by a reactant of another reaction of the same class
A reaction counts as flagged if the check returns 'questionable' or 'inconsistent'.

    python scripts/validate_validity.py [--n 500] [--seed 7] [--mapper]

No network access. Without --mapper the optional atom-mapping check is switched off.
"""

from __future__ import annotations

import argparse
import gzip
import json
import random
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gms import config  # noqa: E402
from gms.chem import validity  # noqa: E402
from gms.model import Component, Reaction  # noqa: E402

DATA = Path(__file__).resolve().parents[1] / "gms" / "data" / "precedent_reactions.jsonl.gz"


def load(n_per_class: int, rng: random.Random) -> list[dict]:
    by_class = {}
    with gzip.open(DATA, "rt", encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            rs = d.get("reactants") or []
            if len(rs) == 2 and all("." not in s for s in rs) and d.get("product") and "." not in d["product"]:
                by_class.setdefault(d["class"], []).append(d)
    out = []
    for cls, recs in sorted(by_class.items()):
        out += rng.sample(recs, min(n_per_class, len(recs)))
    return out


def reaction(d: dict, product: str, reactants: list[str]) -> Reaction:
    comps = [Component(f"reactant {i + 1}", "reactant", smiles=s) for i, s in enumerate(reactants)]
    comps += [Component(f"agent {i + 1}", "reagent", smiles=s) for i, s in enumerate(d.get("agents") or {})]
    comps.append(Component("product", "product", smiles=product))
    return Reaction(name=d.get("id", ""), components=comps, reaction_class=d["class"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=200, help="reactions per class")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--mapper", action="store_true", help="also run the optional atom mapping")
    a = ap.parse_args()
    cfg = config.load("validity")
    cfg["mapper"]["enabled"] = a.mapper            # cached dict: this run only
    rng = random.Random(a.seed)
    recs = load(a.n, rng)
    by_class = {}
    for d in recs:
        by_class.setdefault(d["class"], []).append(d)

    results = Counter()
    codes = Counter()
    conf = {}
    t0 = time.time()
    for d in recs:
        pool = [x for x in by_class[d["class"]] if x is not d]
        other = rng.choice(pool)
        cases = {"real": reaction(d, d["product"], d["reactants"]),
                 "wrong product": reaction(d, other["product"], d["reactants"]),
                 "wrong reactant": reaction(d, d["product"], [d["reactants"][0], rng.choice(other["reactants"])])}
        for kind, r in cases.items():
            v = validity.check(r)
            flagged = v.verdict in ("questionable", "inconsistent")
            if v.mapper_confidence is not None:
                conf.setdefault(kind, []).append(v.mapper_confidence)
            results[(d["class"], kind, flagged)] += 1
            for c in v.checks:
                if c.level in ("warning", "error"):
                    codes[(kind, c.code)] += 1
    print(f"{len(recs)} reactions, {time.time() - t0:.0f} s, atom mapping {'on' if a.mapper else 'off'}\n")
    print(f"{'class':22s} {'real flagged':>14s} {'wrong product caught':>22s} {'wrong reactant caught':>23s}")
    for cls in sorted(by_class):
        row = []
        for kind in ("real", "wrong product", "wrong reactant"):
            yes, no = results[(cls, kind, True)], results[(cls, kind, False)]
            row.append(f"{100 * yes / (yes + no):.1f}% ({yes}/{yes + no})")
        print(f"{cls:22s} {row[0]:>14s} {row[1]:>22s} {row[2]:>23s}")
    if conf:
        print("\nAtom-mapping confidence (percentiles 5 / 10 / 25 / 50):")
        for kind, xs in conf.items():
            xs = sorted(xs)
            q = lambda f: xs[min(len(xs) - 1, int(f * len(xs)))]
            print(f"  {kind:15s} {q(0.05):.2f} / {q(0.10):.2f} / {q(0.25):.2f} / {q(0.50):.2f}   (n={len(xs)})")
    print("\nWhich check fired (count of reactions):")
    for (kind, code), n in sorted(codes.items()):
        print(f"  {kind:15s} {code:14s} {n}")


if __name__ == "__main__":
    main()
