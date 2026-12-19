"""Level 2: a solvent compatibility model.

Experiment. Nothing in gms/ or ui/ imports it.

What it is for
--------------
Level 1 (notebooks/solvent_knn_prototype.py) ranks solvents by what structurally similar
reactions used. It can only ever propose a solvent that appears in the data. 25 of the 77
CHEM21 solvents never appear at all - dimethyl carbonate among them, which this repository's
own benchmark names as a greener replacement for DMF. Counting cannot reach them.

This model scores one (reaction, solvent) pair at a time:

    score = f(reaction features, solvent features)

The solvent enters as data, not as an output slot, so a solvent with no precedents can still
be scored: it is judged by its structure and properties against what the model learned from
chemically similar solvents. That is the whole point of the exercise.

Training signal
---------------
The data records only solvents that *were* used. Nothing records a failure, so there are no
true negatives. Rather than invent them, the model is trained with a **margin ranking loss**:
the solvent actually used must score above solvents drawn at random. That asserts only
"this one was preferred here", which is what the data supports. Negatives are drawn in
proportion to overall solvent frequency, so DMF is frequently a negative; sampled uniformly,
the model would simply learn that common solvents are good and reproduce the baseline.

Evaluation
----------
Held out by patent. Reported against two baselines: class frequency (what the app does today)
and Level 1 retrieval.

Accuracy on held-out patents is NOT the headline, because the test set carries the same DMF
bias as the training set. The headline is --loso: delete a solvent from training entirely,
then see whether the model still ranks it for the reactions that used it. That measures the
only thing Level 2 adds over Level 1.

Usage
-----
    python notebooks/solvent_model.py --train --epochs 12
    python notebooks/solvent_model.py --evaluate
    python notebooks/solvent_model.py --loso "ethyl acetate" --epochs 12
"""

from __future__ import annotations

import argparse
import collections
import json
import random
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solvent_features as F                                        # noqa: E402

ROOT = F.ROOT
CHECKPOINT = ROOT / "notebooks" / "solvent_model.pt"
SEED = F.SEED
CLASS_ORDER = F.CLASSES
ALPHA = 0.5                  # popularity weight at scoring time; see class_log_prior


# ---------------------------------------------------------------- model

class CompatibilityModel(nn.Module):
    """Two towers meeting at a dot product.

    The towers are kept separate on purpose. Every solvent vector can be embedded once and
    cached, so scoring a new reaction costs one pass through the reaction tower plus a
    matrix product - fast enough to sit inside the app's suggestion flow.
    """

    def __init__(self, reaction_width, solvent_width, hidden=512, embedding=256):
        super().__init__()
        self.reaction = nn.Sequential(
            nn.Linear(reaction_width, hidden), nn.ReLU(), nn.Dropout(0.2),
            nn.Linear(hidden, embedding))
        self.solvent = nn.Sequential(
            nn.Linear(solvent_width, 256), nn.ReLU(),
            nn.Linear(256, embedding))
        self.scale = embedding ** -0.5

    def embed_solvents(self, solvents):
        return self.solvent(solvents)

    def forward(self, reactions, solvents):
        """reactions (B, R), solvents (B, S) -> (B,) score for each pair."""
        return (self.reaction(reactions) * self.solvent(solvents)).sum(-1) * self.scale

    def score_all(self, reactions, solvent_embeddings):
        """reactions (B, R) against every solvent -> (B, n_solvents)."""
        return self.reaction(reactions) @ solvent_embeddings.T * self.scale


# ---------------------------------------------------------------- data plumbing

def dense(matrix, rows):
    return torch.from_numpy(matrix[rows].toarray())


def training_pairs(rows, solvent_index, drop=None):
    """(reaction row, positive solvent column) for every usable (reaction, solvent) pair."""
    pairs = []
    for n, row in enumerate(rows):
        for smiles in row["solvents"]:
            if drop is not None and smiles == drop:
                continue
            column = solvent_index.get(smiles)
            if column is not None:
                pairs.append((n, column))
    return pairs


def sampling_weights(rows, solvent_index, drop=None):
    """Frequency-proportional negative sampling, so common solvents are common negatives."""
    counts = np.zeros(len(solvent_index), dtype=np.float64)
    for row in rows:
        for smiles in row["solvents"]:
            if drop is not None and smiles == drop:
                continue
            column = solvent_index.get(smiles)
            if column is not None:
                counts[column] += 1
    weights = counts ** 0.75                     # flattened, or DMF swamps every batch
    total = weights.sum()
    return weights / total if total else np.full(len(counts), 1.0 / len(counts))


# ---------------------------------------------------------------- training

def train(model, matrix, vectors, pairs, weights, positives_by_row,
          epochs, batch=256, negatives=8, margin=0.3, lr=1e-3, log=print):
    optimiser = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-5)
    solvents = torch.from_numpy(vectors)
    generator = np.random.default_rng(SEED)
    order = np.arange(len(pairs))

    for epoch in range(1, epochs + 1):
        model.train()
        generator.shuffle(order)
        total, seen, started = 0.0, 0, time.time()

        for start in range(0, len(order), batch):
            chunk = order[start:start + batch]
            rows = np.array([pairs[i][0] for i in chunk])
            positive = np.array([pairs[i][1] for i in chunk])
            negative = generator.choice(len(weights), size=(len(chunk), negatives), p=weights)

            # never train against a solvent the reaction actually used
            for i, row in enumerate(rows):
                used = positives_by_row[row]
                for j in range(negatives):
                    while negative[i, j] in used:
                        negative[i, j] = generator.choice(len(weights), p=weights)

            reactions = dense(matrix, rows)
            positive_score = model(reactions, solvents[positive])
            negative_score = model.score_all(
                reactions, model.embed_solvents(solvents)).gather(
                    1, torch.from_numpy(negative))

            loss = torch.clamp(margin - positive_score.unsqueeze(1) + negative_score,
                               min=0).mean()
            optimiser.zero_grad()
            loss.backward()
            optimiser.step()

            total += float(loss.detach()) * len(chunk)
            seen += len(chunk)

        log(f"  epoch {epoch:>2}  loss {total / seen:.4f}  ({time.time() - started:.0f}s)")
    return model


# ---------------------------------------------------------------- evaluation

def class_log_prior(train_rows, solvent_index, n_solvents):
    """How common each solvent is in each reaction class, as a log prior.

    Needed because the negative sampler deliberately removes popularity during training
    (see the module docstring): drawing negatives in proportion to frequency makes the model
    learn the *residual* preference, once "DMF is everywhere" has been divided out. This adds
    that term back explicitly at scoring time, where it can be weighted - which is better than
    leaving it baked into the weights, because the weight is then a dial:

        alpha high -> conservative, reproduces common practice
        alpha 0    -> judges on chemistry alone, which is how a rare green solvent
                      such as dimethyl carbonate ever gets a hearing

    Add-one smoothing, so a solvent with no precedent keeps a finite prior and stays rankable.
    """
    prior = np.ones((len(CLASS_ORDER), n_solvents), dtype=np.float32)
    for row in train_rows:
        c = CLASS_ORDER.index(row["class"])
        for smiles in row["solvents"]:
            column = solvent_index.get(smiles)
            if column is not None:
                prior[c, column] += 1.0
    return np.log(prior ** 0.75)


def rank_all(model, matrix, vectors, rows_idx, rows, allowed=None, prior=None,
             alpha=0.5, batch=512):
    """Ranked solvent columns for each reaction, best first."""
    model.eval()
    solvents = torch.from_numpy(vectors)
    classes = np.array([CLASS_ORDER.index(rows[n]["class"]) for n in rows_idx])
    with torch.no_grad():
        embeddings = model.embed_solvents(solvents)
        out = []
        for start in range(0, len(rows_idx), batch):
            chunk = rows_idx[start:start + batch]
            scores = model.score_all(dense(matrix, chunk), embeddings)
            if prior is not None and alpha:
                scores = scores + alpha * torch.from_numpy(
                    prior[classes[start:start + batch]])
            if allowed is not None:
                scores[:, ~allowed] = -1e9
            out.append(torch.argsort(scores, dim=1, descending=True).numpy())
    return np.vstack(out)


def hit_rank(ranking, truth_columns):
    for position, column in enumerate(ranking, start=1):
        if column in truth_columns:
            return position
    return None


def score_rankings(rankings, truths):
    stats, reciprocal = collections.Counter(), []
    for ranking, truth in zip(rankings, truths):
        position = hit_rank(ranking, truth)
        reciprocal.append(1.0 / position if position else 0.0)
        for cutoff in (1, 3, 5):
            if position and position <= cutoff:
                stats[cutoff] += 1
    n = len(truths)
    return {"top1": stats[1] / n, "top3": stats[3] / n, "top5": stats[5] / n,
            "mrr": float(np.mean(reciprocal)), "n": n}


def baseline_frequency(train_rows, test_rows, solvent_index):
    """Class frequency, the app's current behaviour."""
    per_class = collections.defaultdict(collections.Counter)
    for row in train_rows:
        per_class[row["class"]].update(row["solvents"])
    rankings = []
    for row in test_rows:
        order = [solvent_index[s] for s, _ in per_class[row["class"]].most_common()
                 if s in solvent_index]
        rankings.append(order)
    return rankings


# ---------------------------------------------------------------- orchestration

def prepare(drop=None, log=print):
    log("Loading reactions...")
    rows = F.load_reactions()
    train_rows, test_rows = F.split_by_patent(rows)
    if drop is not None:
        before = len(train_rows)
        train_rows = [r for r in train_rows if drop not in r["solvents"]]
        log(f"Leave-one-solvent-out: removed {before - len(train_rows)} training reactions")
    log(f"train {len(train_rows)}  test {len(test_rows)}")

    log("Building the substructure library...")
    library, _ = F.build_library(train_rows)
    vectors, solvent_index, meta = F.solvent_catalogue(rows)
    log(f"library {len(library)} substructures, {len(meta)} solvents "
        f"({sum(1 for m in meta if m['uses'] == 0)} with no precedent)")

    log("Featurising...")
    train_matrix = F.reaction_matrix(train_rows, library)
    test_matrix = F.reaction_matrix(test_rows, library)
    return dict(train_rows=train_rows, test_rows=test_rows, library=library,
                vectors=vectors, solvent_index=solvent_index, meta=meta,
                train_matrix=train_matrix, test_matrix=test_matrix)


def fit(bundle, epochs, drop=None, log=print):
    train_rows = bundle["train_rows"]
    solvent_index = bundle["solvent_index"]
    pairs = training_pairs(train_rows, solvent_index, drop)
    weights = sampling_weights(train_rows, solvent_index, drop)
    positives = [set(solvent_index[s] for s in r["solvents"] if s in solvent_index)
                 for r in train_rows]
    log(f"{len(pairs)} (reaction, solvent) training pairs")

    torch.manual_seed(SEED)
    model = CompatibilityModel(bundle["train_matrix"].shape[1], bundle["vectors"].shape[1])
    log(f"{sum(p.numel() for p in model.parameters()):,} parameters")
    return train(model, bundle["train_matrix"], bundle["vectors"], pairs, weights,
                 positives, epochs=epochs, log=log)


def evaluate(model, bundle, alphas=(0.0, ALPHA), log=print):
    test_rows, solvent_index = bundle["test_rows"], bundle["solvent_index"]
    truths = [set(solvent_index[s] for s in r["solvents"] if s in solvent_index)
              for r in test_rows]
    keep = [n for n, t in enumerate(truths) if t]
    truths = [truths[n] for n in keep]
    rows_idx = np.array(keep)

    seen = np.zeros(len(bundle["meta"]), dtype=bool)
    for row in bundle["train_rows"]:
        for smiles in row["solvents"]:
            if smiles in solvent_index:
                seen[solvent_index[smiles]] = True

    prior = class_log_prior(bundle["train_rows"], solvent_index, len(bundle["meta"]))
    results = {"class frequency": score_rankings(
        baseline_frequency(bundle["train_rows"], [test_rows[n] for n in keep],
                           solvent_index), truths)}
    for alpha in alphas:
        ranks = rank_all(model, bundle["test_matrix"], bundle["vectors"], rows_idx,
                         test_rows, allowed=torch.from_numpy(seen), prior=prior, alpha=alpha)
        label = "model, chemistry only" if not alpha else f"model + popularity a={alpha}"
        results[label] = score_rankings(ranks, truths)

    header = f"{'':<28}{'top-1':>9}{'top-3':>9}{'top-5':>9}{'MRR':>9}"
    log("\n" + header)
    log("-" * len(header))
    for name, r in results.items():
        log(f"{name:<28}{r['top1']:>8.1%} {r['top3']:>8.1%} {r['top5']:>8.1%} {r['mrr']:>8.3f}")
    log(f"\n{len(truths)} held-out reactions, {int(seen.sum())} candidate solvents")
    return results


def leave_one_out(name, epochs, log=print):
    """Delete a solvent from training, then ask where the model ranks it."""
    table = F.chem21_table()
    target = next((s for s, info in table.items() if info.name.lower() == name.lower()), None)
    if target is None:
        raise SystemExit(f"'{name}' is not in the CHEM21 table")
    log(f"Target: {table[target].name} ({target})")

    bundle = prepare(drop=target, log=log)
    model = fit(bundle, epochs, drop=target, log=log)

    column = bundle["solvent_index"][target]
    test_rows = bundle["test_rows"]
    keep = [n for n, r in enumerate(test_rows) if target in r["solvents"]]
    if not keep:
        raise SystemExit("no held-out reaction used that solvent")
    log(f"\n{len(keep)} held-out reactions used it; it was absent from training.")

    seen = np.zeros(len(bundle["meta"]), dtype=bool)
    for row in bundle["train_rows"]:
        for smiles in row["solvents"]:
            if smiles in bundle["solvent_index"]:
                seen[bundle["solvent_index"][smiles]] = True
    seen[column] = True                      # scoreable although never trained on

    # alpha = 0: the solvent has no precedents by construction, so a popularity term could
    # only penalise it. This is exactly the regime the knob exists for.
    ranks = rank_all(model, bundle["test_matrix"], bundle["vectors"], np.array(keep),
                     test_rows, allowed=torch.from_numpy(seen), alpha=0.0)
    positions = np.array([int(np.where(r == column)[0][0]) + 1 for r in ranks])
    candidates = int(seen.sum())
    log(f"\nRank of the held-out solvent among {candidates} candidates (chemistry only):")
    log(f"  median {int(np.median(positions))}   mean {positions.mean():.1f}")
    for cutoff in (1, 3, 5, 10):
        log(f"  top-{cutoff:<3} {(positions <= cutoff).mean():>6.1%}")
    log(f"\n  (a model that learned nothing about it would average "
        f"{(candidates + 1) / 2:.0f})")
    return positions, candidates


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", action="store_true")
    parser.add_argument("--evaluate", action="store_true")
    parser.add_argument("--loso", metavar="SOLVENT",
                        help="CHEM21 name, e.g. 'ethyl acetate'")
    parser.add_argument("--epochs", type=int, default=12)
    args = parser.parse_args()

    random.seed(SEED)
    np.random.seed(SEED)

    if args.loso:
        leave_one_out(args.loso, args.epochs)
        return

    if args.train:
        bundle = prepare()
        model = fit(bundle, args.epochs)
        torch.save({"state": model.state_dict(),
                    "library": bundle["library"],
                    "solvent_index": bundle["solvent_index"],
                    "meta": bundle["meta"],
                    "reaction_width": bundle["train_matrix"].shape[1],
                    "solvent_width": bundle["vectors"].shape[1],
                    "vectors": bundle["vectors"]}, CHECKPOINT)
        print(f"saved {CHECKPOINT}")
        evaluate(model, bundle)
        return

    if args.evaluate:
        if not CHECKPOINT.exists():
            raise SystemExit("train first")
        blob = torch.load(CHECKPOINT, weights_only=False)
        bundle = prepare()
        model = CompatibilityModel(blob["reaction_width"], blob["solvent_width"])
        model.load_state_dict(blob["state"])
        evaluate(model, bundle)
        return

    parser.print_help()


if __name__ == "__main__":
    main()
