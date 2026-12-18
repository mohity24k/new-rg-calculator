"""Level 1 prototype: substrate-aware solvent retrieval by Morgan fingerprint similarity.

Experiment, not part of the app. Nothing here is imported by gms/ or ui/.

The question
------------
gms/precedents.py ranks a solvent by how often it appears in the reaction class. That ranking
is the same for every substrate in the class. This script asks whether ranking instead by the
solvents of the *structurally nearest* reactions in the same class does better.

Method
------
Each reaction is described by two Morgan fingerprints (radius 2, 2048 bits): one of the product
and one of the reactants joined together. Similarity between two reactions is the mean of the
two Tanimoto coefficients. The transformation itself is not fingerprinted because the candidate
pool is already restricted to one reaction class.

For a query reaction, the k nearest training reactions vote for their solvents, each vote
weighted by similarity, and the solvents are ranked by total weight. When the nearest reaction
is below a similarity threshold the class ranking is used instead: retrieval is only better
than frequency when a close analogue exists, and below about 0.4 it is worse (see RESULTS).

Evaluation
----------
Held out by patent (the `source` field), not at random: the same patent often contributes many
near-identical reactions, so a random split would leak the answer into the training set and
flatter both methods.

A prediction counts as a hit when any solvent actually used in the reaction appears in the top n.
Reported against the class-frequency baseline that the app uses today.

Usage
-----
    python notebooks/solvent_knn_prototype.py                # evaluate, 2000 test reactions
    python notebooks/solvent_knn_prototype.py --queries all  # evaluate on the full test set
    python notebooks/solvent_knn_prototype.py --demo         # show suggestions for one reaction
"""

from __future__ import annotations

import argparse
import collections
import gzip
import json
import random
import sys
import time
from math import erfc, sqrt
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "gms" / "data" / "precedent_reactions.jsonl.gz"
RADIUS, NBITS = 2, 2048
SEED = 20261218


# ---------------------------------------------------------------- fingerprints

def _generator():
    from rdkit.Chem import rdFingerprintGenerator
    return rdFingerprintGenerator.GetMorganGenerator(radius=RADIUS, fpSize=NBITS)


def fingerprint(smiles, gen, chem):
    """Packed-bit Morgan fingerprint, or None when the SMILES will not parse."""
    mol = chem.MolFromSmiles(smiles) if smiles else None
    if mol is None:
        return None
    arr = np.zeros(NBITS, dtype=np.uint8)
    from rdkit import DataStructs
    DataStructs.ConvertToNumpyArray(gen.GetFingerprint(mol), arr)
    return np.packbits(arr)


def tanimoto(matrix, popcounts, query, query_popcount):
    """Tanimoto of one packed fingerprint against a packed matrix."""
    shared = np.bitwise_count(matrix & query).sum(axis=1, dtype=np.int32)
    union = popcounts + query_popcount - shared
    return np.where(union > 0, shared / np.maximum(union, 1), 0.0)


# ---------------------------------------------------------------- data

def load():
    """Reactions that have at least one solvent and fingerprints for both sides."""
    from rdkit import Chem, RDLogger
    RDLogger.DisableLog("rdApp.*")
    gen = _generator()

    rows, skipped = [], 0
    with gzip.open(DATA, "rt") as handle:
        for line in handle:
            rec = json.loads(line)
            solvents = rec.get("solvents") or []
            reactants = rec.get("reactants") or []
            if not solvents or not reactants:
                continue
            fp_product = fingerprint(rec.get("product"), gen, Chem)
            fp_reactants = fingerprint(".".join(reactants), gen, Chem)
            if fp_product is None or fp_reactants is None:
                skipped += 1
                continue
            rows.append({
                "id": rec["id"],
                "source": rec.get("source") or rec["id"],
                "class": rec["class"],
                "solvents": tuple(sorted(set(solvents))),
                "fp_product": fp_product,
                "fp_reactants": fp_reactants,
            })
    return rows, skipped


def split(rows, holdout=0.15):
    """Group split by patent, so no patent appears on both sides."""
    patents = sorted({r["source"] for r in rows})
    random.Random(SEED).shuffle(patents)
    test_patents = set(patents[: int(len(patents) * holdout)])
    train = [r for r in rows if r["source"] not in test_patents]
    test = [r for r in rows if r["source"] in test_patents]
    return train, test


class Index:
    """Packed fingerprint matrices for one reaction class."""

    def __init__(self, rows):
        self.rows = rows
        self.products = np.array([r["fp_product"] for r in rows])
        self.reactants = np.array([r["fp_reactants"] for r in rows])
        self.pop_products = np.bitwise_count(self.products).sum(axis=1, dtype=np.int32)
        self.pop_reactants = np.bitwise_count(self.reactants).sum(axis=1, dtype=np.int32)

    def similarity(self, row):
        sim_product = tanimoto(self.products, self.pop_products, row["fp_product"],
                               int(np.bitwise_count(row["fp_product"]).sum()))
        sim_reactants = tanimoto(self.reactants, self.pop_reactants, row["fp_reactants"],
                                 int(np.bitwise_count(row["fp_reactants"]).sum()))
        return (sim_product + sim_reactants) / 2.0

    def neighbours(self, row, k, similarity=None):
        sim = self.similarity(row) if similarity is None else similarity
        top = np.argpartition(-sim, min(k, len(sim) - 1))[:k]
        return [(self.rows[i], float(sim[i])) for i in sorted(top, key=lambda i: -sim[i])]


# ---------------------------------------------------------------- ranking

def rank_by_frequency(counts):
    """Baseline: the app's class-level ranking."""
    return [s for s, _ in counts.most_common()]


def rank_by_neighbours(index, row, k, similarity=None):
    """Similarity-weighted votes from the k nearest reactions of the same class."""
    weights = collections.Counter()
    neighbours = index.neighbours(row, k, similarity)
    for neighbour, sim in neighbours:
        for solvent in neighbour["solvents"]:
            weights[solvent] += sim
    nearest = neighbours[0][1] if neighbours else 0.0
    return [s for s, _ in weights.most_common()], nearest


def rank(index, counts, row, k, fallback):
    """Retrieval when a close analogue exists, class frequency when none does.

    Returns (ranking, nearest similarity, used_retrieval)."""
    similarity = index.similarity(row)
    ranking, nearest = rank_by_neighbours(index, row, k, similarity)
    if nearest < fallback or not ranking:
        return rank_by_frequency(counts), nearest, False
    return ranking, nearest, True


# ---------------------------------------------------------------- evaluation

def hit_rank(ranking, truth):
    for position, solvent in enumerate(ranking, start=1):
        if solvent in truth:
            return position
    return None


def build(train):
    indexes, frequencies = {}, {}
    for name in {r["class"] for r in train}:
        rows = [r for r in train if r["class"] == name]
        indexes[name] = Index(rows)
        counter = collections.Counter()
        for r in rows:
            counter.update(r["solvents"])
        frequencies[name] = counter
    return indexes, frequencies


def bucket_of(similarity):
    for floor in (0.8, 0.6, 0.4, 0.3, 0.2):
        if similarity >= floor:
            return f">= {floor}"
    return "< 0.2"


def evaluate(train, test, k, queries, fallback):
    indexes, frequencies = build(train)

    sample = [r for r in test if r["class"] in indexes]
    if queries != "all":
        random.Random(SEED).shuffle(sample)
        sample = sample[: int(queries)]

    stats = {m: collections.Counter() for m in ("baseline", "retrieval")}
    reciprocal = {m: [] for m in ("baseline", "retrieval")}
    buckets = collections.defaultdict(lambda: {"n": 0, "baseline": 0, "retrieval": 0})
    discordant = {"baseline_only": 0, "retrieval_only": 0}
    used_retrieval = 0
    started = time.time()

    for n, row in enumerate(sample, start=1):
        truth = set(row["solvents"])
        baseline = rank_by_frequency(frequencies[row["class"]])
        ranking, nearest, used = rank(indexes[row["class"]], frequencies[row["class"]],
                                      row, k, fallback)
        used_retrieval += used

        positions = {}
        for method, candidate in (("baseline", baseline), ("retrieval", ranking)):
            position = hit_rank(candidate, truth)
            positions[method] = position
            reciprocal[method].append(1.0 / position if position else 0.0)
            for cutoff in (1, 3, 5):
                if position and position <= cutoff:
                    stats[method][cutoff] += 1

        hit_b, hit_r = positions["baseline"] == 1, positions["retrieval"] == 1
        if hit_b and not hit_r:
            discordant["baseline_only"] += 1
        elif hit_r and not hit_b:
            discordant["retrieval_only"] += 1
        slot = buckets[bucket_of(nearest)]
        slot["n"] += 1
        slot["baseline"] += hit_b
        slot["retrieval"] += hit_r

        if n % 500 == 0:
            print(f"  {n}/{len(sample)} queries ({time.time() - started:.0f}s)", flush=True)

    return sample, stats, reciprocal, buckets, discordant, used_retrieval


def mcnemar(discordant):
    """Paired test on the top-1 hits, with continuity correction."""
    a, b = discordant["retrieval_only"], discordant["baseline_only"]
    if a + b == 0:
        return 0.0, 1.0
    chi2 = (abs(a - b) - 1) ** 2 / (a + b)
    return chi2, erfc(sqrt(chi2 / 2))


def report(sample, stats, reciprocal, buckets, discordant, used_retrieval, k, fallback):
    total = len(sample)
    print(f"\nTest reactions evaluated: {total}")
    print(f"k = {k}, fallback to class frequency below similarity {fallback}")
    print(f"Retrieval used for {used_retrieval / total:.0%} of queries")

    header = f"{'':<30}{'top-1':>9}{'top-3':>9}{'top-5':>9}{'MRR':>9}"
    print("\n" + header)
    print("-" * len(header))
    for method, label in (("baseline", "class frequency"),
                          ("retrieval", f"nearest {k} reactions")):
        row = "".join(f"{stats[method][c] / total:>8.1%} " for c in (1, 3, 5))
        print(f"{label:<30}{row}{np.mean(reciprocal[method]):>8.3f}")

    gain = (stats["retrieval"][1] - stats["baseline"][1]) / total
    chi2, p = mcnemar(discordant)
    print(f"\ntop-1 difference: {gain:+.1%}  "
          f"(McNemar chi2 = {chi2:.1f}, p = {p:.1g}, "
          f"{discordant['retrieval_only']} vs {discordant['baseline_only']} discordant)")

    print(f"\ntop-1 by how close the nearest reaction is:")
    header = f"{'  similarity':<30}{'n':>7}{'frequency':>12}{'retrieval':>11}{'diff':>9}"
    print(header)
    print("-" * len(header))
    for key in (">= 0.8", ">= 0.6", ">= 0.4", ">= 0.3", ">= 0.2", "< 0.2"):
        slot = buckets.get(key)
        if not slot:
            continue
        n = slot["n"]
        print(f"  {key:<28}{n:>7}{slot['baseline'] / n:>11.1%}{slot['retrieval'] / n:>11.1%}"
              f"{(slot['retrieval'] - slot['baseline']) / n:>+9.1%}")


# ---------------------------------------------------------------- demo

def demo(train, k, fallback):
    """Rank solvents for one reaction, next to the class ranking."""
    from rdkit import Chem, RDLogger
    RDLogger.DisableLog("rdApp.*")
    gen = _generator()

    # benchmarks/cases/amide-hatu-dmf.yaml
    product = "CC(C)CC(=O)c1ccc(C(=O)NCc2ccccc2)cc1"
    reactants = ["CC(C)CC(=O)c1ccc(C(=O)O)cc1", "NCc1ccccc1"]
    row = {
        "class": "amide_coupling",
        "fp_product": fingerprint(product, gen, Chem),
        "fp_reactants": fingerprint(".".join(reactants), gen, Chem),
    }
    rows = [r for r in train if r["class"] == "amide_coupling"]
    index = Index(rows)
    counter = collections.Counter()
    for r in rows:
        counter.update(r["solvents"])

    names = solvent_names()
    print("\nAmide coupling, HATU in DMF (benchmarks/cases/amide-hatu-dmf.yaml)")
    print(f"product   {product}")
    print(f"reactants {' + '.join(reactants)}\n")

    similarity = index.similarity(row)
    neighbours = index.neighbours(row, k, similarity)
    print(f"{k} nearest reactions polled, the closest 5:")
    for neighbour, sim in neighbours[:5]:
        used = ", ".join(names.get(s, s) for s in neighbour["solvents"])
        print(f"  {sim:.3f}  {neighbour['source']:<16} {used}")

    ranking, nearest, used = rank(index, counter, row, k, fallback)
    baseline = rank_by_frequency(counter)
    print(f"\nnearest similarity {nearest:.3f} -> "
          f"{'retrieval' if used else 'class frequency (below the fallback)'}\n")
    print(f"{'':<4}{'class frequency':<34}{'nearest reactions':<34}")
    print("-" * 72)
    for i in range(8):
        left = names.get(baseline[i], baseline[i]) if i < len(baseline) else ""
        right = names.get(ranking[i], ranking[i]) if i < len(ranking) else ""
        print(f"{i + 1:<4}{left:<34}{right:<34}")


def solvent_names():
    """CHEM21 names for readability, keyed by the SMILES in the dataset."""
    sys.path.insert(0, str(ROOT))
    try:
        from gms.chem import solvents
    except Exception:
        return {}
    return {smiles: solvent.name for smiles, solvent in solvents.table().items()}


# ---------------------------------------------------------------- entry point

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-k", type=int, default=50, help="neighbours to poll (default 50)")
    parser.add_argument("--queries", default="2000", help="test reactions to score, or 'all'")
    parser.add_argument("--fallback", type=float, default=0.4,
                        help="below this nearest-neighbour Tanimoto, use the class ranking")
    parser.add_argument("--demo", action="store_true", help="show one reaction instead of scoring")
    args = parser.parse_args()

    print("Loading and fingerprinting...", flush=True)
    started = time.time()
    rows, skipped = load()
    print(f"{len(rows)} reactions with a solvent, {skipped} unparsable, "
          f"{time.time() - started:.0f}s")

    train, test = split(rows)
    print(f"train {len(train)}  test {len(test)}  (split by patent)")

    if args.demo:
        demo(train, args.k, args.fallback)
        return

    results = evaluate(train, test, args.k, args.queries, args.fallback)
    report(*results, args.k, args.fallback)


if __name__ == "__main__":
    main()
