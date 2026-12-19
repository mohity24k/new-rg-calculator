# Level 2 solvent compatibility model: results

Produced by `notebooks/solvent_model.py`. Experiment only; nothing in `gms/` or `ui/` depends
on it.

**Summary: the model improves ranking accuracy slightly, but fails at the job it was built
for.** It cannot reliably rank a solvent that has no precedents, which was the entire reason
to prefer it over Level 1 retrieval. Reported here because the negative result is the useful
part.

## What was built

A two-tower scorer, `score = f(reaction, solvent)`:

- **Reaction tower.** An explicit substructure library of the 4,096 most frequent unhashed
  Morgan identifiers (radius 2) seen in at least 5 training reactions, covering 84.6% of the
  substructures in a typical reaction. Three blocks: product minus reactants (the
  transformation), the product alone (context), and reaction class, temperature, concentration.
- **Solvent tower.** 1,024-bit Morgan fingerprint plus molecular weight, logP, TPSA, boiling
  point, density, water miscibility and solvent family. **No CHEM21 safety, health or
  environmental score**, so that compatibility stays independent of greenness and the later
  green re-rank still means something.
- 4.66 million parameters. 15 epochs in about 5 minutes on 4 CPU cores.
- Margin ranking loss. The data has no true negatives (nothing records a solvent that failed),
  so the model is only ever asked to rank the solvent that was used above solvents drawn at
  random, which is all the data supports.

Trained on 61,014 reactions from 13,118 patents, held out by patent.

## Finding 1: the popularity knob

Negatives are drawn in proportion to solvent frequency, so DMF is often a negative. Trained
that way, the model learns the *residual* preference with popularity divided out — and scored
that way it is **worse** than the baseline, because the benchmark rewards predicting the
common solvent.

Adding the popularity term back explicitly at scoring time, as `score + α·log(class frequency)`,
fixes it:

| Ranking | top-1 | top-3 | top-5 | MRR |
|---|---|---|---|---|
| Class frequency (the app today) | 42.6% | 68.5% | 78.9% | 0.589 |
| Model, chemistry only (α = 0) | 36.4% | 57.1% | 64.1% | 0.492 |
| Model + popularity (α = 0.5) | **45.0%** | **73.3%** | **83.0%** | **0.616** |

10,865 held-out reactions, 407 candidate solvents.

This is worth keeping whatever happens to the rest. α is a dial between *conservative*
(reproduce common practice) and *adventurous* (judge on chemistry alone, which is the only way
a rare green solvent is ever heard). Keeping popularity as an explicit, weighted term rather
than baked into the weights is what makes that dial possible.

But note the comparison that matters: **Level 1 retrieval scored 44.2% / 72.8% / 83.1% /
0.609** with no training, no PyTorch and about a day of work. The model's accuracy edge over
retrieval is within noise. Accuracy alone does not justify it.

## Finding 2: it does not generalise to unseen solvents

This was the whole case for Level 2. Each solvent was deleted from training entirely, the
model retrained, and its rank checked on held-out reactions that did use it. Scored with
α = 0, since a solvent with no precedents can only be penalised by a popularity term.

| Removed solvent | Reactions lost | Median rank | top-5 | top-10 | Chance |
|---|---|---|---|---|---|
| methanol | 4,499 | **24** / 396 | 10.3% | 24.3% | 198 |
| toluene | 3,096 | 55 / ~400 | 8.5% | 17.9% | 201 |
| ethyl acetate | 7,022 | 82 / 381 | 0.3% | 2.0% | 191 |
| tetrahydrofuran | 5,752 | 125 / 391 | 1.9% | 4.6% | 196 |

Every case beats chance, so the model has learned something real about solvent properties.
None is usable. A suggestion list shows three to five solvents; a median rank of 24 — the best
case — never appears on it.

Methanol transfers best because ethanol (3,796 uses) is almost the same molecule. Ethyl acetate
transfers worst in the top-5 because it *is* the ester family: 8,343 of the 8,369 ester uses in
the whole dataset, so deleting it deletes the evidence that esters work at all.

## Finding 3: the target is the hardest case

Scoring the trained model on 600 held-out amide couplings, median rank of the CHEM21 solvents
that have no precedents (461 candidates):

| Solvent | CHEM21 | Median rank |
|---|---|---|
| methyl acetate | problematic | 44 |
| n-propyl acetate | recommended | 49 |
| isobutyl acetate | recommended | 62 |
| **dimethyl carbonate** | **recommended** | **72** |
| isoamyl alcohol | recommended | 251 |
| Cyrene | problematic | 252 |

The ordering is chemically sensible — the acetates cluster together, nearest to ethyl acetate —
so the transfer is real, not noise. But dimethyl carbonate at 72 of 461 would never surface.

This is the uncomfortable conclusion. Dimethyl carbonate is the solvent this whole exercise was
meant to reach: the benchmark case `amide-hatu-dmf.yaml` names it as a literature-backed greener
replacement for DMF. **The solvents most worth recommending are the ones most isolated in the
training data, so they are the hardest, not the easiest, for this approach.**

## Why it fails, and what to try

The solvent tower is given 1,024 hashed fingerprint bits and only six genuine physical numbers,
three of which (MolWt, logP, TPSA) are weak proxies. With roughly 400 solvents to learn from and
that much capacity, it can memorise the solvents it saw instead of learning a
property-to-behaviour mapping. Extrapolation then has little to stand on.

Worth trying, cheapest first:

1. **Real solvent physics.** Hansen parameters and dielectric constant are not in
   `gms/data/chem21_solvents.csv` and are not currently used. These are the properties that
   actually drive solvent choice, and they are public data for every solvent in the table.
   Likeliest single fix.
2. **Shrink or drop the solvent fingerprint.** Forcing the tower to rely on physical descriptors
   would prevent memorisation. Testable immediately with an ablation.
3. **Hold solvents out during training**, not just at evaluation — a few solvents masked per
   epoch, so the tower is trained to handle solvents it has not seen.
4. **Accept the limit.** Use retrieval for solvents with precedents and a rule or
   descriptor-distance argument for novel ones, rather than asking one model to do both.

## Honest conclusion

Level 2 as specified does not earn its place. It matches Level 1 on accuracy, costs a PyTorch
dependency and a training step, and does not deliver the generalisation that was its only real
advantage.

Before building anything on top of it, try fix 1 and fix 2 and re-run `--loso`. If the median
rank for ethyl acetate does not move well inside the top 10, the two-tower approach is not the
right instrument for this dataset, and attribution work on top of it (Level 3) would be
explaining a model that does not do the thing it is meant to do.

## Reproducing

```
python notebooks/solvent_model.py --train --epochs 15
python notebooks/solvent_model.py --loso "ethyl acetate" --epochs 15
```

The 20 MB checkpoint is not committed (see `.gitignore`); retrain to regenerate it.
