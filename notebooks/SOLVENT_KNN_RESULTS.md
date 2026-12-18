# Substrate-aware solvent retrieval: prototype results

Produced by `python notebooks/solvent_knn_prototype.py --queries all`. Experiment only; nothing
in `gms/` or `ui/` depends on it.

## Question

`gms/precedents.py` ranks a solvent by how often it is used in the reaction class. That ranking
is identical for every substrate in the class. Does ranking instead by the solvents of the
structurally nearest reactions do better?

## Method

Each reaction is described by two Morgan fingerprints (radius 2, 2048 bits), one of the product
and one of the reactants joined together. Similarity is the mean of the two Tanimoto
coefficients. The k nearest reactions of the same class vote for their solvents, weighted by
similarity.

- Data: `gms/data/precedent_reactions.jsonl.gz`, the 71,879 reactions that record a solvent
  (of 110,501), across 13,118 patents. All parsed; none skipped.
- Split: by patent, 85/15. A random split would leak, because one patent contributes many
  near-identical reactions.
- Hit: any solvent actually used appears in the top n.
- k = 50, chosen by a sweep over 10, 25, 50, 100, 200 on a 3,000-reaction sample.

## Result

10,459 held-out reactions.

| Ranking | top-1 | top-3 | top-5 | MRR |
|---|---|---|---|---|
| Class frequency (what the app does) | 41.0% | 70.5% | 80.7% | 0.587 |
| Nearest 50 reactions | **44.2%** | **72.8%** | **83.1%** | **0.609** |

The top-1 difference is +3.2 points, McNemar chi-squared 73.6, p = 9e-18 (915 reactions won by
retrieval against 582 lost). Small but not chance.

## The finding that matters

The gain is not spread evenly. It depends entirely on whether a close analogue exists:

| Nearest reaction | n | Class frequency | Retrieval | Difference |
|---|---|---|---|---|
| Tanimoto >= 0.8 | 799 | 41.7% | 49.3% | **+7.6** |
| 0.6 to 0.8 | 2,091 | 39.7% | 49.5% | **+9.8** |
| 0.4 to 0.6 | 4,935 | 42.8% | 44.2% | +1.4 |
| below 0.4 | 2,634 | — | — | falls back |

Above 0.6 similarity retrieval is worth about 10 points. Between 0.4 and 0.6 it is marginal.
Below 0.4 an earlier run showed it is actively **worse** than class frequency (-2.0 points in
the 0.3 to 0.4 band), so the prototype falls back to the class ranking there. That threshold
covers 25% of queries.

This is the useful result: **structural similarity is itself the confidence signal.** It maps
onto the high/moderate/low confidence levels the suggestion module already reports, and it is
honest about when the tool does not know.

## Worked example

`benchmarks/cases/amide-hatu-dmf.yaml`, run with `--demo`. Nearest reaction 0.589, so retrieval
is used.

| | Class frequency | Nearest reactions |
|---|---|---|
| 1 | dimethylformamide | dimethylformamide |
| 2 | dichloromethane | dichloromethane |
| 3 | water | **ethyl acetate** |
| 4 | ethyl acetate | tetrahydrofuran |
| 5 | tetrahydrofuran | water |

Ethyl acetate moves from 4 to 3 and water drops. Ethyl acetate is the literature-backed greener
replacement for DMF in this exact benchmark case (MacMillan et al., Green Chem. 2013, 15, 596),
which the app already finds; retrieval ranks it higher on the way there.

## Limitations

- **Ceiling.** Even perfect retrieval is limited by the data: DMF alone is 19,064 of the solvent
  entries. Reproducing patent practice is not the goal; the greenness re-rank afterwards is what
  turns this into a useful suggestion.
- **Not all entries are reaction solvents.** Water appears 17,230 times and sodium bicarbonate
  714 times; some of these are work-up washes captured as solvents when the precedent dataset was
  built. Cleaning this would likely improve both methods.
- **Mixtures are one key.** `C1CCOC1.CN(C)C=O` (THF/DMF) is a single entry, not two solvents, and
  has no CHEM21 name. A mixture-aware representation would be better.
- **The metric is weak.** "The patent used this solvent" is not "this solvent is best". It cannot
  distinguish a good suggestion from a conventional one. A benchmark of literature-backed
  substitutions, like `benchmarks/cases/`, would measure the thing that actually matters.
- **No conditions.** Temperature, concentration and stoichiometry are not in the fingerprint.

## Next

Retrieval is a better prior than class frequency when an analogue exists, worth about 10 points
where it does. It does not need training, and it reuses the dataset already in the repository.

If this is worth carrying into the app, the smallest useful change is to let
`gms/precedents.py` take the query structures and narrow its pool before counting, keeping the
0.4 fallback. Level 2 (a learned compatibility model that can score solvents absent from the
precedents) is the separate, larger piece of work.
