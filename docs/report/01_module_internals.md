# Green Metrics Studio: documentation report

## Part 1. Inner working of the modules

Version 1.0.0. This part explains what each module does, in which order the work happens, and
which rules and numbers each step uses. Part 2 explains how to read the values. Part 3 lists the
current limits.

All thresholds, weights and tolerances quoted here come from the files in `config/`. If you
change a file there, the behaviour changes without a code change, and this document must be
updated to match.

---

## 1. Overview

### 1.1 The idea in one paragraph

Every reaction, however it is entered, becomes one record: a list of materials, each with a
**role** (reactant, solvent, work-up material, product and so on), plus the conditions and the
work-up steps. One function, `score(reaction)`, turns that record into numbers with the published
formulas. Everything else either **builds** a record (manual entry, examples, PDF extraction) or
**reads** the result of `score`. The diagnosis and the suggestions make an edited copy of the
record and call `score` again, so every gain they report is a number from the same calculator.

### 1.2 Data flow

```
 Manual entry (gms/forms.py) ─────┐
 Example reactions (gms/examples.py) ┼─► Reaction record ─► amounts.complete ─► scoring.score ─► Score
 PDF extraction (gms/extraction/) ─┘   (gms/model.py)    (structures, masses)  (metrics, EcoScale,  │
                                                                                hazard, verdict)     │
        ┌───────────────────────────────────────┬─────────────────────────────────────┬─────────────┘
        ▼                                       ▼                                     ▼
 diagnosis.diagnose                     suggest.suggest                       report / feedback
 (fix a copy, score again)    (edit a copy, score again, no-regression       (PDF, CSV, JSON;
                               check, break-even yields, evidence)            SQLite store)
```

### 1.3 Layers and folders

| Layer | Folder or file | Job |
|---|---|---|
| Interface | `app.py`, `ui/` | Shows pages and collects input. Holds no chemistry and no thresholds. |
| Record | `gms/model.py` | The reaction record used everywhere. |
| Chemistry helpers | `gms/chem/` | Names → structures, units, densities, hazards, solvent ranking, reaction class. |
| Calculators | `gms/metrics/` | The literature formulas (mass metrics, EcoScale, life-cycle hazard ratios) and the metric registry. |
| Analysis | `gms/scoring.py`, `greenness.py`, `diagnosis.py`, `edits.py`, `suggest.py`, `regression.py`, `breakeven.py`, `precedents.py` | Score, verdict, diagnosis, alternatives, checks. |
| Output | `gms/report.py`, `gms/feedback.py` | Exports and the store of the chemist's decisions. |
| Extraction | `gms/extraction/` | Reads reactions from PDFs with the vision-language model. |
| Settings and data | `gms/settings.py`, `gms/config.py`, `config/`, `gms/data/` | Server settings, thresholds, packaged reference data. |
| Tools | `scripts/`, `tests/`, `benchmarks/` | Data builders, test suite, benchmark cases. |

---

## 2. The reaction record (`gms/model.py`)

### 2.1 Component

One material in the reaction.

| Field | Meaning |
|---|---|
| `name` | Name as entered or as printed in the paper. It identifies the row, so two rows cannot share a name. |
| `role` | One of 10 roles (table below). Any other value is refused. |
| `mass_g`, `moles`, `volume_ml`, `equiv` | Amounts. Any of them can be given; the others are computed where possible (section 4.4). |
| `mw`, `smiles`, `carbons` | Molecular weight, structure, carbon atoms per molecule. Computed from the structure if not given. |
| `coefficient` | Stoichiometric coefficient in the balanced equation (default 1). |
| `limiting` | True for the limiting reactant. |
| `benign` | Hudlicky's "benign" flag. Used only by the effective mass yield. |
| `stage` | `reaction`, `workup` or `purification`. Set from the role unless given. |
| `estimated` | True if the mass is an assumption and not a value from the procedure. |
| `note` | How the mass was obtained, e.g. "mass = volume x density (0.902 g/mL)". |

### 2.2 Roles

| Role | Counts as | Default stage |
|---|---|---|
| `reactant` | in the balanced equation (AE, RME, CE, ERF) | reaction |
| `reagent` | in the balanced equation (consumed, not incorporated) | reaction |
| `catalyst`, `base`, `additive` | auxiliary material | reaction |
| `reaction_solvent` | auxiliary material | reaction |
| `workup` | auxiliary material | workup |
| `purification` | auxiliary material | purification |
| `water` | water (counted in PMI, not in MI) | workup (can be set to reaction) |
| `product` | the isolated product | reaction |

Roles are never lost. This is why the app can compute, for example, which share of the PMI comes
from the reaction solvent and which from the chromatography.

### 2.3 Reaction

Holds the components and: `reported_yield_percent` (for cross-checking), `temperature_c`,
`time_h`, `reflux`, `atmosphere`, `activation`, `workup_steps` (EcoScale categories, one per
step), `extra_setups`, `price_category` (EcoScale; empty = not assessed), `reaction_class` and
`source` (manual, example, PDF with file and pages, or benchmark). `to_dict` and `from_dict`
convert the record to and from JSON, which is how reports can be loaded again.

---

## 3. Configuration and settings

### 3.1 Server settings (`gms/settings.py`)

Read from environment variables, or from Streamlit secrets when the app runs under Streamlit.
A visitor of the app cannot see or change them.

| Setting | Purpose | Default |
|---|---|---|
| `GMS_VLM_BASE_URL`, `GMS_VLM_MODEL`, `GMS_VLM_API_KEY` | Extraction model server | empty (extraction off), Qwen2.5-VL-7B, "EMPTY" |
| `GMS_VLM_THINKING_OFF` | Ask a model with a "thinking" mode to answer directly | off |
| `GMS_DATA_DIR` | Feedback database and caches | `data/runtime` (`/data` in Docker) |
| `GMS_OFFLINE` | Never call PubChem | off |
| `GMS_MAX_UPLOAD_MB`, `GMS_MAX_PDF_PAGES` | Upload limits | 25 MB, 80 pages |
| `GMS_ADMIN_TOKEN` | Opens the feedback download page | empty (page off) |

### 3.2 Configuration files (`config/`, read by `gms/config.py`)

| File | Contents |
|---|---|
| `metrics.yaml` | Every metric: label, unit, better direction, colour thresholds, no-regression tolerance |
| `scoring.yaml` | Verdict: desirability limits and weights, thresholds, caps, sensitivity test, input checks |
| `hazard.yaml` | Choice of GHS source, H-statement scores, EcoScale symbol translation, "high hazard" limits |
| `diagnosis.yaml` | When each finding is raised and which idealised fix its gain refers to |
| `suggestions.yaml` | Confidence rules, built-in rules, checked metrics, cost and solvent-class tolerance |
| `prices.yaml` | Optional prices for the cost check (empty by default) |
| `extraction.yaml` | PDF page filter, chunk size, server concurrency, validation limits |

### 3.3 Packaged reference data (`gms/data/`)

| File | Contents | Source |
|---|---|---|
| `ghs_seed.json` | GHS hazard statements of 208 common compounds | PubChem (built by `scripts/build_hazard_seed.py`) |
| `chem21_solvents.csv` | 77 solvents: safety, health, environment scores and ranking | CHEM21 guide, Prat et al. 2016 |
| `chem21_scoring.yaml` | The CHEM21 rules that turn H-statements into scores | same |
| `substitutions.yaml` | 30 substitution rules, 73 replacements, with references | curated from the literature |
| `precedents.json` | Counts and ranges for the 3 reaction classes | 110,501 US patent reactions, Open Reaction Database |
| `precedent_reactions.jsonl.gz` | One compact record per patent reaction | same |
| `examples/*.yaml` | The 3 example reactions | written for this tool |
| `seed_compounds.yaml` | Extra compounds to include in the hazard seed | — |

---

## 4. Chemistry helpers (`gms/chem/`)

### 4.1 Names to structures (`names.py`, `structure.py`)

There is **one** resolver for the whole app (`names.RESOLVER`), with one cache. For a name it
tries, in this order, and stops at the first success:

1. **The cache** of earlier answers (kept on disk under `GMS_DATA_DIR/name_cache.json`).
2. **The abbreviation table** (197 entries such as DMF, EtOAc, HATU, Pd(PPh3)4, NaBH(OAc)3,
   K2CO3). Common reagents, salts and organometallics are here because name parsers cannot read them.
3. **OPSIN**, a name-to-structure parser that runs locally (needs Java).
4. **PubChem** name search (only when online).

Before steps 2–4, the name is cleaned: qualifiers such as "(product)", "(3a)", "(99.5%)", a CAS
number or a supplier name are removed, and "p-toluene…" is also tried as "4-methylbenzene…".
A definitive "not found" is cached. A failure caused by the network is not cached, so it is
tried again later.

`structure.py` uses RDKit to make a canonical SMILES (one spelling per structure), the average
molecular weight and the number of carbon atoms.

### 4.2 Units and densities (`units.py`)

`parse_qty` reads amounts as models and papers write them: "20 mg", "2 x 20 mL" (= 40 mL),
"20–25" (mean 22.5), "1,5" (decimal comma), Unicode subscripts and minus signs. Unit names are
normalised (mL, µL, mmol, equiv, mol% ...).

Densities, used to turn a volume into a mass:

- 55 liquids by structure (any name that resolves to the same structure gets the density);
- 10 by name for mixtures without one structure (hexanes 0.655, petroleum ether 0.65, brine 1.2 ...);
- water and aqueous solutions 1.0, brine 1.2.

`hours` converts "30 min", "2 d", "overnight" (= 16 h) into hours.

### 4.3 Hazard data (`pubchem.py`, `hazard.py`)

**Lookup order** for a material (`HazardStore.lookup`):

1. the bundled seed file, by canonical SMILES;
2. the local cache file (`GMS_DATA_DIR/ghs_cache.json`);
3. the bundled seed file, by name;
4. PubChem, only if online. The client asks for the compound by SMILES first and by name second,
   and uses the first record that has a "GHS Classification" section. It sends at most
   4 requests per second, and the host is fixed (the user cannot supply a URL).

A PubChem failure (timeout, server error) is not cached, and the same compound is not asked again
for 600 seconds (`config/hazard.yaml`), so one slow compound cannot block an analysis.

**Choosing one classification.** PubChem lists several sources. The app takes, in this order:

1. the EU harmonised classification (CLP Regulation, Annex VI);
2. the ECHA aggregated company notifications, keeping only statements that at least **50%** of
   the company reports contain. If ECHA says "Not Classified", that is respected;
3. any other source (for example NITE Japan).

**Status.** Every profile has one of four states, so missing data is never read as "safe":

| Status | Meaning |
|---|---|
| `classified` | hazard statements found |
| `not_classified` | data exists and lists no hazard |
| `no_data` | compound or classification not found |
| `unavailable` | lookup not possible now (offline or PubChem error) |

Water and aqueous solutions are always treated as non-hazardous.

**Scores (1 = low, 10 = severe).** Each material gets three scores: health, safety and
environment. Each is the **highest** score among its H-statements in that dimension; with data
but no statement, the score is 1. Sub-categories count as the parent code (H360D → H360).

- Health and environment use the CHEM21 values (e.g. H340/H350/H360 = 9, H300/H310/H330 = 9,
  H314 = 7, H301/H311/H331 = 6, H302/H312/H332 = 2; H420 = 10, H400/H410/H411 = 7, H412/H413 = 5).
- Safety uses this tool's scale, aligned with CHEM21's flash-point scores (H200–H203 and H240 = 10,
  H224 = 7, H225 = 5, H226 = 3 ...).

**High hazard.** A material is "high hazard" if health ≥ 6, or safety ≥ 7, or environment ≥ 7.

**EcoScale symbols.** The EcoScale uses the old EU symbols. They are derived from the H-statements:

| Symbol | Penalty | From |
|---|---|---|
| T+ (extremely toxic) | 10 | H300, H310, H330 |
| T (toxic) | 5 | H301, H311, H331, H340, H350, H360, H370, H372 |
| F+ (extremely flammable) | 10 | H220, H222, H224 |
| F (highly flammable) | 5 | H225, H228, H250, H260 |
| E (explosive) | 10 | H200–H205, H240, H241 |
| N (dangerous to the environment) | 5 | H400, H410, H411 |

For one compound, T+ replaces T and F+ replaces F, so the same hazard is not counted twice.

### 4.4 Completing the amounts (`amounts.py`)

`complete(reaction)` fills in what can be computed. Each step is a conversion, not an estimate,
except the last one.

1. **Structure, MW and carbon count** for every component (water only if a SMILES is given).
2. **Volume → mass** with the density. The note records the density used. If no density is
   known, the app asks the user for the mass.
3. **Mass ↔ moles** with the molecular weight.
4. **Equivalents → moles.** One equivalent is the amount (in moles) of the limiting reactant.
   mol% is equivalents ÷ 100.
5. **Limiting reactant.** The one ticked by the user, otherwise the reactant with the fewest moles
   per coefficient. It is then marked as limiting.
6. **Equivalents for rows without them** = moles ÷ moles of the limiting reactant.
7. **Product mass from the reported yield** (only if the product has no amount but a reported
   yield exists). This mass is marked as an **estimate**.

It returns plain-language notes: a structure not recognised, a volume without a known density,
a material without an amount ("not counted in the mass metrics").

`excess_factor` = equivalents × coefficient of the limiting reactant ÷ coefficient of the
material. It is 1 when the material is charged exactly in stoichiometric amount.

### 4.5 Conditions (`conditions.py`)

Turns the conditions into EcoScale categories.

| Condition | Category (penalty) |
|---|---|
| temperature below 0 °C | Cooling, < 0 °C (5) |
| 0–5 °C | Cooling to 0 °C (4) |
| above 35 °C, or reflux | Heating, < 1 h (2) if time < 1 h, else Heating, > 1 h (3) |
| otherwise | Room temperature, < 1 h (0) if time < 1 h, else < 24 h (1) |

An unknown temperature counts as room temperature; an unknown time counts as "not short"
(the more cautious choice). Nitrogen or argon gives "Inert gas atmosphere" (1); a glove box gives
"Glove box" (3); light, microwave, ultrasound or electrochemistry gives "Unconventional
activation" (2). For extracted text, work-up words map to steps: "column/chromatography" →
Classical chromatography, "extract/wash" → Liquid-liquid extraction, "crystal" →
Crystallization, "filter" → Simple filtration, and so on.

### 4.6 CHEM21 solvent table (`solvents.py`)

Looks up a solvent by canonical SMILES and returns its CHEM21 scores, the ranking after
discussion (recommended, problematic, hazardous, highly hazardous), its density and water
miscibility. The ranking is turned into a class from 1 (recommended) to 4 (highly hazardous).

### 4.7 Reaction class (`classify.py`)

The class decides which substitution rules apply. It is recognised from the structures of the
reactants and the product, with substructure patterns:

| Class | Rule |
|---|---|
| Suzuki–Miyaura coupling | a boronic acid/ester (or trifluoroborate) and an aryl or vinyl halide (or triflate); the product contains no boron |
| Amide coupling | a carboxylic acid and a primary or secondary amine; the product has more amide bonds than the reactants |
| Reductive amination | an aldehyde or ketone and an amine; the product has one carbonyl less, contains an amine, and no new amide |

If the structures are not all known, a weaker rule uses the reagent names (for example HATU or
EDC plus an amine gives amide coupling). The result then says it was found "from reagents", not
"from structure". The user can always set the class by hand.

`is_partner` says whether a compound is one of the two coupling partners of the class. It is used
when the patent data is imported (section 11).

### 4.8 Stoichiometric coefficients (`stoich.py`)

Finds the smallest whole-number coefficients (1 to 3) for the reactants so that they supply at
least as many carbon atoms as the product. If no combination covers the product, a reactant is
probably missing. The result is only shown as a suggestion; it is never applied by itself.

---

## 5. The calculators (`gms/metrics/`)

These files hold the literature formulas. They are unchanged from before version 1, and a test
fails if any output changes (`tests/golden/metrics_baseline.json`).

### 5.1 Mass metrics (`mass.py`; Tamargo et al. 2024)

In the formulas, "reactants" are all components with role reactant or reagent; "auxiliaries" are
catalyst, base, additive, reaction solvent, work-up and purification materials; water is separate.

| Metric | Formula |
|---|---|
| Atom economy (AE) | 100 × ν(P) × MW(product) ÷ Σ ν(i) × MW(i) over the reactants |
| Theoretical yield | moles(limiting) ÷ ν(limiting) × ν(P) × MW(product) |
| Yield | 100 × product mass ÷ theoretical yield |
| Reaction mass efficiency (RME) | 100 × product mass ÷ Σ mass of reactants |
| Process mass intensity (PMI) | (reactants + auxiliaries + water) ÷ product mass |
| Mass intensity (MI) | (reactants + auxiliaries) ÷ product mass |
| E-factor | PMI − 1 |
| Mass productivity (MP) | 100 ÷ MI |
| Effective mass yield (EMY) | 100 × product mass ÷ mass of non-benign inputs (water is benign) |
| Excess reactant factor (ERF) | (stoichiometric mass + excess mass) ÷ stoichiometric mass |
| Carbon efficiency (CE) | 100 × carbon mass in product ÷ carbon mass in reactants |

`validate_inputs` adds plain warnings: mass and moles that disagree (mg typed as g), a reactant
that runs out before the ticked limiting one, a product heavier than all reactants together.

### 5.2 EcoScale (`ecoscale.py`; Van Aken et al. 2006)

EcoScale = 100 − sum of penalties, never below 0.

| Category | Penalty |
|---|---|
| Yield | (100 − yield %) ÷ 2 |
| Price (for 10 mmol of product) | inexpensive 0, expensive 3, very expensive 5 |
| Safety | per compound and symbol (section 4.3) |
| Technical set-up | common 0; controlled addition 1; special glassware 1; inert gas 1; unconventional activation 2; pressure 3; glove box 3 |
| Temperature and time | section 4.5 (0 to 5) |
| Work-up and purification, per step | filtration, solvent removal (bp < 150 °C) 0; crystallisation 1; solvent removal (bp > 150 °C) 2; solid-phase extraction 2; distillation 3; sublimation 3; liquid–liquid extraction 3; classical chromatography 10 |

### 5.3 Life-cycle hazard ratios (`hazard_ratios.py`)

Y = target ÷ actual for acidification, ozone depletion, smog, global warming, abiotic
depletion, air toxicity and water ecotoxicity, as printed in Tamargo et al. Also ingestion and
inhalation toxicity potentials, bioaccumulation class from log Kow, environmental persistence and
the Boethling index. These need life-cycle data and are entered by hand on a separate reference
page. They are not part of the score.

### 5.4 Metric registry (`registry.py`, `config/metrics.yaml`)

Defines each metric once. The interface, the reports, the diagnosis and the no-regression check
all read it. Results are stored under these short keys, never under display labels.

| Metric | Key | Unit | Better | "Good" if | "Moderate" if | Check tolerance (relative / absolute) |
|---|---|---|---|---|---|---|
| Atom economy | `ae` | % | higher | ≥ 80 | ≥ 60 | 0% / 0.5 |
| Reaction mass efficiency | `rme` | % | higher | ≥ 70 | ≥ 50 | 2% / 0.5 |
| Process mass intensity | `pmi` | kg/kg | lower | ≤ 5 | ≤ 20 | 5% / 0.05 |
| Mass intensity (without water) | `mi` | kg/kg | lower | ≤ 5 | ≤ 20 | 5% / 0.05 |
| E-factor | `e_factor` | kg/kg | lower | ≤ 5 | ≤ 20 | 5% / 0.05 |
| Mass productivity | `mp` | % | higher | ≥ 20 | ≥ 5 | 5% / 0.05 |
| Effective mass yield | `emy` | % | higher | ≥ 50 | ≥ 20 | 5% / 0.05 |
| Excess reactant factor | `erf` | – | lower | ≤ 1.1 | ≤ 1.5 | 0% / 0.01 |
| Yield | `yield` | % | higher | ≥ 80 | ≥ 50 | 0 |
| Carbon efficiency | `ce` | % | higher | ≥ 80 | ≥ 60 | 2% / 0.5 |
| EcoScale | `ecoscale` | points | higher | ≥ 75 | ≥ 50 | 0% / 5 |
| High-hazard mass intensity | `hazmat` | kg/kg | lower | ≤ 0.5 | ≤ 5 | 5% / 0.01 |

Anything worse than "moderate" is "poor". The tolerance is the larger of
(relative tolerance × |original value|) and the absolute tolerance.

---

## 6. Scoring (`gms/scoring.py`)

`prepare_and_score(reaction)` copies the reaction, completes it (section 4.4) and calls
`score`. `score` runs these steps:

1. **Mass metrics.** Calls the unchanged formulas (section 5.1) and stores the results under the
   registry keys.
2. **Blank what cannot be computed.** The formulas return 0, or quietly drop a term, when a
   molecular weight or a mass is missing. A 0 would look like a result, so these metrics are set
   to "not available" instead:

   | Missing | Set to "not available" |
   |---|---|
   | no reactant or reagent | AE, RME, CE, ERF, yield |
   | MW of the product or of any reactant/reagent | AE, CE |
   | mass of any reactant/reagent | RME, CE, ERF |
   | moles of any reactant/reagent | CE, ERF |
   | no theoretical yield (product MW or limiting amount missing) | yield, CE |
   | no product amount | all yield-dependent metrics |
   | no input mass at all | PMI, MI, E-factor, MP, EMY |

   A product mass that the user entered as 0 is kept and scored.
3. **Hazard rows.** For each input material: status, H-statements, the three scores, the worst
   score, "high hazard", EcoScale symbols, and the CHEM21 ranking for solvents.
4. **Hazard summary.** The worst score in each dimension; the worst overall score and its
   material (ignoring materials below 0.1% of the input mass); the mass of high-hazard materials;
   the materials without data; the **mass-weighted solvent class** (Σ class × mass ÷ Σ mass over
   solvents found in the CHEM21 table); the worst solvent; solvents not in the guide.
5. **High-hazard mass intensity** = mass of high-hazard materials ÷ product mass.
6. **EcoScale.** Uses the computed yield; if it is not available, the reported yield. If neither
   exists, the EcoScale is not computed. Safety penalties come from the hazard rows, set-up and
   temperature from the conditions, work-up from the listed steps. Price "not assessed" counts 0
   and is listed as an assumption.
7. **Contributions.** For every input: mass, share of the total input, and its part of the PMI
   (mass ÷ product mass). The parts add up to the PMI.
8. **Estimates.** Every component marked as estimated is listed, and the metrics it affects are
   recorded (`estimated_metrics`): an estimated product affects all yield-dependent metrics; an
   estimated reactant affects RME, CE, ERF, yield, EcoScale and the mass intensities; an
   estimated auxiliary affects PMI, MI, E-factor, MP, EMY and high-hazard mass intensity.
   Unknown hazards and an unassessed price are also listed.
9. **Warnings.** Input checks in plain language, including a computed yield above 100.5% and a
   reported yield that differs from the computed one by more than 5 percentage points.
10. **Verdict** (section 7).

`with_yield(reaction, y)` returns a copy whose product mass equals y × theoretical yield. It is
used for yield scenarios and break-even yields. `measured_only` removes the estimated materials.

---

## 7. The combined verdict (`gms/greenness.py`, `config/scoring.yaml`)

### 7.1 Desirabilities

Six values are each turned into a desirability between 0 (poor) and 1 (target reached).

| Part | Value used | Poor at (0) | Target (1) | Scale | Weight |
|---|---|---|---|---|---|
| Atom economy | AE | 40% | 90% | linear | 1 |
| Reaction mass efficiency | RME | 20% | 80% | linear | 1 |
| Process mass intensity | PMI | 500 | 10 | logarithmic | 2 |
| EcoScale | EcoScale | 30 | 80 | linear | 2 |
| Hazard | worst hazard score | 9 | 3 | linear | 2 |
| Solvents | mass-weighted CHEM21 class | 4 | 1 | linear | 1 |

Between the two limits the desirability changes linearly. For PMI the scale is logarithmic: each
halving of the PMI raises the desirability by the same amount (about 0.18), whether it goes from
400 to 200 or from 40 to 20. Beyond the limits the desirability stays at 0 or 1.

### 7.2 Score and verdict

- **Combined score** = weighted mean of the available desirabilities. A missing value is left out
  and named in the notes.
- PMI **and** EcoScale must both be available; otherwise the verdict is "Not enough data".
- **Green** if score ≥ 0.70; **Borderline** if ≥ 0.45; otherwise **Not green**.
- **Caps.** The verdict cannot be "Green" (it becomes "Borderline") if any material has a hazard
  score ≥ 9, or a solvent is ranked "highly hazardous" by CHEM21. The reason is shown.
- **Reasons.** Parts with desirability below 0.5 are listed as "reasons against", largest weighted
  shortfall first. Parts at 0.8 or above are listed "in favour".

### 7.3 Robustness test

`sensitivity` multiplies each weight by a random factor between 0.5 and 1.5, 500 times, with a
fixed seed (so the result is the same every time). It reports how often the verdict stays the
same and the range in which 90% of the scores fall.

---

## 8. Edits (`gms/edits.py`)

An edit is a small, explicit change. The diagnosis and the suggestions both use edits, then
complete and score the edited copy. The original record is never changed.

| Edit | What it does |
|---|---|
| `scale_mass` | Multiplies mass, moles, volume and equivalents of one material by a factor |
| `set_equiv` | Scales one material to a new number of equivalents |
| `remove` | Removes one material |
| `remove_stage` | Removes all materials of a stage (e.g. purification), never the product |
| `add` | Adds a material, with its amount from equivalents, mass or volume; marked as an estimate |
| `replace` | Replaces one material by another (below) |
| `replace_step` | Replaces one work-up step by another |
| `set` | Changes a condition (temperature, time, atmosphere ...) |

**Replace** sets the amount of the new material in one of these ways, and marks it as an
estimate with a note:

- `same_volume`: same volume as the old material, times the new density (CHEM21 density first,
  then the density table). For a mixture such as "isopropanol/water (3:1 v/v)", the volume is
  split by the ratio in the name; water becomes a water row.
- `same_moles` / `same_equiv`: same number of moles.
- a number of equivalents or mol%: taken from the cited procedure.

If the new name is already used, the role is added to it ("ethyl acetate (reaction solvent)").
If the amount cannot be computed (no density, no limiting amount), the edit is refused with a
reason, and the candidate is listed as "not computed".

---

## 9. Diagnosis (`gms/diagnosis.py`, `config/diagnosis.yaml`)

Each finding names a cause and an **idealised fix**. The fix is applied to a copy, the copy is
scored, and the difference is the gain. The fixes show where the leverage is; they are not
suggestions.

| Finding | Raised when | Idealised fix used for the gain |
|---|---|---|
| Mass hotspot | a material is ≥ 20% of the input mass (largest 3) | half the amount of that material |
| Work-up share | work-up + purification ≥ 50% of the input mass | half of every work-up and purification material |
| Dilute reaction | > 10 mL reaction solvent per mmol of limiting reactant | 5 mL per mmol (0.2 M) |
| Excess reagent | a reactant or reagent at ≥ 1.5 × its stoichiometric amount | 1.1 × stoichiometric amount |
| Low yield | yield < 70% | the same inputs at 90% yield |
| Wasteful reagent | AE < 60% and a stoichiometric reagent is present | the heaviest reagent removed (a catalytic method) |
| Hazardous material | a material is high hazard | same mass of a material with no hazard statements |
| Chromatography | "Classical chromatography" is a work-up step | crystallisation instead, without the purification materials |
| Harsh conditions | temperature/time penalty ≥ 3 | 22 °C, 0.5 h |
| Special set-up | set-up penalty ≥ 3 | common set-up under air |

Each finding reports the change in PMI, E-factor, RME, AE, EcoScale and high-hazard mass
intensity, the value after the fix, the change in the combined score and the verdict after the
fix. Findings are sorted by the gain in the combined score, then by the PMI gain.
`stage_breakdown` sums the input mass and PMI by stage and by role for the charts.

---

## 10. Greener alternatives (`gms/suggest.py`)

### 10.1 Where candidates come from

**1. The substitution table** (`gms/data/substitutions.yaml`). A rule applies if its class list
contains the reaction class or "any". It applies to a material when the material's role fits the
rule kind and its canonical structure equals the rule's target structure.

| Rule kind | Matches materials with role |
|---|---|
| reaction solvent | reaction_solvent |
| work-up solvent | workup |
| purification solvent | purification |
| reagent | reagent, reactant, additive |
| catalyst | catalyst |
| base | base |
| additive | additive, reagent, catalyst |
| purification method | a work-up step (e.g. Classical chromatography) |

Each replacement becomes one candidate with these edits: the replacement itself; materials the
replacement needs (`adds`, e.g. pyridine with T3P; skipped if already present); materials it makes
unnecessary (`removes`). A replacement can change the role (boric acid at 10 mol% becomes a
catalyst). For "crystallisation instead of chromatography", the purification materials are
removed and ethanol at 10 mL per gram of product is added as an assumed crystallisation solvent.

**2. Two built-in rules.**

- **Less excess:** for a reactant or reagent at ≥ 1.5 × its stoichiometric amount. The target is
  1.2 equivalents, or the median of the reaction class in the patent data if at least 20
  precedents exist and the median is lower (never below the stoichiometric amount).
- **Higher concentration:** if the reaction uses > 10 mL solvent per mmol, the target is 5 mL per
  mmol, or the class median (at least 1 mL/mmol) when the patent data has enough precedents.

### 10.2 How each candidate is evaluated

1. Apply the edits to a copy (section 8). If this is not possible, the candidate is "not computed".
2. Score the copy **at the original yield**. The product mass is not changed: this is a reference
   point, not a claim that the yield stays the same.
3. Run the no-regression check (section 12).
4. Compute the break-even yields (section 13).
5. Record the change of every metric, the change of the combined score, and the estimated amounts.
6. Status: **passed** if the check passes and at least one comparison is better; **rejected** if
   the check fails or nothing improves (the reason is kept); **not computed** if the edits failed.

### 10.3 Evidence and confidence

Each candidate carries: the rule id, the problem statement, scope, caveats, the references (each
with a "verified" flag), the evidence level, and the precedent count.

| Evidence level | Meaning |
|---|---|
| class-specific study | a published study tested this change on this reaction class |
| general guide | a selection guide recommends it; not tested on this class |
| single report | one report, narrow scope |
| built-in | a general principle (less excess, higher concentration) |

| Confidence | Rule |
|---|---|
| High | class-specific study with a verified reference **and** ≥ 20 precedents |
| Moderate | class-specific study with a verified reference, **or** ≥ 5 precedents (not for a single report) |
| Low | everything else |

For solvents, the precedent count used is the number of patent reactions where this solvent is
the **only** listed solvent, because the patent data sometimes lists extraction solvents as
reaction solvents. Micellar water is not searched, because the data cannot tell it apart from
water used as a co-solvent.

### 10.4 Order

Passed candidates first, sorted by the gain in the combined score; then rejected ones; then
those not computed.

---

## 11. Precedents (`gms/precedents.py`, `scripts/build_precedents.py`)

**Import (done once, offline):** the script reads the "uspto-grants" datasets of the Open Reaction
Database (patents granted 2006–2016), classifies each reaction from structure (section 4.7),
separates the two coupling partners from reagents (patents label most reagents as reactants),
removes duplicates, and stores per class: number of reactions and patents; for each solvent and
each reagent/catalyst/base, how many reactions use it, the reported-yield quartiles, the
equivalent quartiles and 5 example ids; and typical ranges (deciles) of yield, solvent volume per
mmol, excess of the coupling partner, reaction-stage PMI and temperature.

Result: amide coupling 53,332 reactions (7,836 patents), Suzuki–Miyaura 36,173 (5,730), reductive
amination 20,996 (5,076).

**Use in the app:** `support` returns how often a material is used in the class (with reported
yields of those reactions as a range); `typical` returns the quartiles of a quantity;
`percentile` places a value among the class precedents.

---

## 12. The no-regression check (`gms/regression.py`)

The check compares the candidate with the original and returns every comparison as a row, so the
user sees what was compared. A single failed row rejects the candidate.

| Group | Comparison | Fails when |
|---|---|---|
| Product | same product (canonical structure, or name if no structure) | the product differs |
| Hazard | hazard data exists for every new material | any new material has no data |
| Hazard | worst score of the new materials vs. the replaced ones | it is higher |
| Hazard | worst score of any material in the reaction | it is higher |
| Hazard | worst health, safety and environment score, each | never: shown as a trade-off |
| Hazard | mass-weighted CHEM21 solvent class | it rises by more than 0.01 |
| Metrics | AE, RME, CE, ERF, PMI, MI, E-factor, MP, EMY, EcoScale, high-hazard mass intensity | worse by more than the tolerance (section 5.4) |
| Cost | material cost from `config/prices.yaml` | it is higher (compared only when every material has a price) |

Result words: **pass** / **fail**; **better**; **same**; **tolerated** (worse, but within the
tolerance); **trade-off**; **not compared** (a value is missing).

---

## 13. Yield scenarios and break-even (`gms/breakeven.py`)

The app never predicts the yield of a change. The candidate is scored at the original yield, and
the break-even yield is the lowest yield at which the candidate is still at least as good as the
original. Yields are fractions (0.32 = 32%). "Max product" is the theoretical yield of the
candidate.

| Metric | Break-even yield |
|---|---|
| PMI | candidate input mass ÷ (max product × original PMI) |
| RME | original RME/100 × candidate reactant mass ÷ max product |
| EcoScale | 1 − (100 − other penalties of the candidate − original EcoScale) ÷ 50 |
| Combined score | found numerically (bisection between 0 and 100%, to 0.1%) |

Worked check from the project brief: inputs 40 g, max product 8 g, original PMI 15.625 →
40 ÷ (8 × 15.625) = 0.32.

The result is one of: **at** a yield; **always** (better at any yield); **never** (not reached
even at 100%); **unknown**. `scenario(candidate, y)` scores the candidate at the yield set on
the slider.

---

## 14. Output

### 14.1 Reports (`gms/report.py`)

`build` assembles one analysis: app version and time, disclaimer, the full reaction record,
every metric with rating, "estimated" flag and formula source, totals, verdict with reasons,
EcoScale breakdown, hazard rows and summary, mass contributions, warnings, estimates, diagnosis,
alternatives (with evidence, check, break-even, decision, chosen scenario) and rejected
candidates with reasons, and provenance (formula sources, hazard data date, solvent guide,
precedent data and licence, and the full configuration used).

- **JSON:** the whole structure; infinity and "not a number" are written as text.
- **CSV:** one row per metric, one column per alternative, with an "estimated" column beside each.
- **PDF:** a readable report (ReportLab) with the same sections.

### 14.2 Feedback store (`gms/feedback.py`)

One SQLite file, `GMS_DATA_DIR/feedback.db`. Each accept, reject or comment stores: time, app
version, a random session id, a fingerprint of the reaction, the reaction class, the suggestion
id, rule id, kind, title, status, confidence, decision, comment (max 2,000 characters), the score
gain, and the full reaction and suggestion as JSON. No name, e-mail or IP address is stored.
`to_csv` exports it (also from the **Feedback data** page with the admin token, or with
`scripts/export_feedback.py`).

### 14.3 Benchmarks (`gms/benchmarks.py`, `benchmarks/`)

Each case file holds a reaction (with its source) and the greener alternatives known from the
literature. The runner scores the reaction, runs the suggestion engine and reports for each known
alternative: **suggested** (with its rank), **rejected** (with the reason) or **not generated**.
One case checks atom economy on the ibuprofen routes (Boots 40%, BHC 77%). The result file
`benchmarks/RESULTS.md` is checked by a test so it cannot go out of date.

---

## 15. PDF extraction (`gms/extraction/`)

### 15.1 Service used by the app (`service.py`)

- **`status`** asks `GET <server>/models` with a 4-second limit, at most every 30 seconds. It
  returns "not set up" (no address), "online", "offline" (no answer or server error) or
  "refused" (wrong key). The messages never contain the address or the key.
- **`check_upload`** refuses files over the size limit, files that are not PDFs, PDFs that
  cannot be opened, and empty PDFs. Ranges above the page limit are refused.
- **`extract`** runs the pipeline below on the chosen pages and returns the reaction records,
  optimisation tables, page labels, the time taken and failed requests.
- **`to_reaction`** turns an extracted record into a reaction record, keeping the roles, the
  source file and pages, the validation flags, and the work-up steps.

Uploaded PDFs stay in memory and are not written to disk.

### 15.2 Pipeline (`pages.py`, `engines.py`, `schema.py`, `pipeline.py`, `enrich.py`)

1. **Page filter** (`pages.py`). Each page is labelled from its text layer, without the model:
   *procedure* (at least 3 of 13 procedure clues such as "mmol", "mL", "equiv", "was added",
   "purified", "white solid"), *spectrum* (NMR/IR pages with few words), *references* (many
   journal or DOI patterns), *scanned* (little text, mostly image), *other*. Only procedure and
   scanned pages are sent. A page that mentions an optimisation or screening table is also sent
   as an image with the table prompt.
2. **Chunks.** Text of consecutive procedure pages is joined and cut into chunks of about 6,000
   characters, preferably just before a new procedure ("General procedure A", "Synthesis of",
   "3a:"), so a procedure split over two pages stays together. Text is sent as text (exact numbers,
   fewer tokens); scanned pages are sent as images (1,280 px).
3. **Requests** (`engines.py`). Up to 32 requests run at once (the server batches them). Each asks
   for JSON in a fixed schema. For an image, the page image comes before the instruction text (the order
   Gemma 4 recommends). With `GMS_VLM_THINKING_OFF`, the request also asks the model not to think first;
   a server that refuses this option gets the request again without it. If the server does not support the schema option, the engine
   switches it off once and repairs the JSON instead. Network errors and server errors are retried
   twice. If no request reaches the server, the whole run stops with "server unavailable".
4. **Normalisation** (`schema.py`). Each reaction becomes a record: label (e.g. "3b"), components
   with role and stage, amounts (mol% → equivalents), conditions, work-up steps, purification.
   Water and aqueous solutions get role water; silica gets purification; drying agents get work-up.
   Generic names ("aryl bromide", "3a", "title compound") are marked as generic. The answer format
   requires a separate `product` field (name, isolated amount), written before the components; it is
   merged into the components, so the product is not lost when the model names it only in a heading.
5. **General procedures.** A reaction that says "following General Procedure A" inherits the
   amounts, solvent, conditions and work-up it does not state, with a flag.
   A missing general procedure is also flagged.
6. **Duplicates** (main text and SI, overlapping chunks) are merged, keeping the most complete copy.
7. **Enrichment** (`enrich.py`). Structures, molecular weights, masses (volume × density), moles
   and moles from equivalents are added, and validation flags are attached (thresholds in
   `config/extraction.yaml`): no reactant or product, unresolved structure, printed mmol vs.
   mass/MW differing by > 5%, missing amounts, missing work-up amounts, reported vs. computed yield
   differing by > 5 points, product above the theoretical maximum by > 2%, equivalents outside
   0–20, a "catalyst" above 0.5 equivalent, temperature outside −100 to 300 °C, time outside
   0–336 h, solvent volume outside 0.05–100 mL per mmol, chromatography without eluent amounts.
   Nothing is dropped; problems become flags shown in the review step.

### 15.3 Batch use (`pipeline.run_corpus`, `scripts/build_dataset.py`)

For a folder of papers: results are written after each paper (papers, reactions, tables, and every
raw model answer), so a run can stop and continue later; `reparse` rebuilds the records from the
raw answers after a parser fix without the GPU; `enrich` and `stats` work on CPU.

### 15.4 Older single-reaction pipeline (`classic.py`)

Sends every page as an image and merges all components into one reaction. It is not used by the
app any more; it remains for `scripts/benchmark_extraction.py`, which compares the speed of the
two pipelines. It also contains the JSON repair used by both.

---

## 16. The interface (`app.py`, `ui/`)

### 16.1 Structure

`app.py` sets up the page, the sidebar (current reaction, verdict, extraction status, version) and
the navigation. `ui/state.py` holds the session state and computes the analysis **once per
reaction**: completion, score, reaction class (detected if not set), diagnosis and suggestions.
The result is cached in the session under a fingerprint of the reaction; any change of the
reaction triggers a new analysis. If the diagnosis or the suggestions fail, the score card is
still shown and the problem is logged. `ui/components.py` holds the metric cards, the verdict
banner and the escaping functions: all text from the user or from a paper is escaped before it is
displayed, so it cannot inject HTML, links or images.

### 16.2 Pages

| Page | What it does |
|---|---|
| 1. Reaction | Load an example, a saved JSON report or a PDF extraction; edit the materials table and conditions; validate (`gms/forms.py`); **Analyse**; review what the app understood (structures, masses and how they were obtained, class, warnings, suggested coefficients) |
| 2. Score card | Verdict and reasons, robustness, all metric cards with "estimate" marks, list of estimates, comparison with similar patent reactions, EcoScale breakdown, hazard table |
| 3. Diagnosis | Mass by material and stage, findings with computed gains |
| 4. Greener alternatives | Passed candidates with evidence, check table, break-even yields, yield slider, accept/reject/comment; rejected and not computed candidates with reasons; general comment |
| 5. Compare and export | Original and chosen alternatives side by side (at the yields set on the slider), radar chart of the desirabilities, PDF/CSV/JSON download |
| Life-cycle hazard ratios | Manual calculator for the ratios of section 5.3 |
| Methods and limitations | How the numbers are made, limits, data sources and licences, privacy |
| Feedback data | CSV download, protected by the admin token (at most 5 wrong attempts per session) |

### 16.3 Entry validation (`gms/forms.py`)

Each row needs a name (≤ 200 characters), a valid role and, if an amount is given, a valid unit
and a non-negative number. The table needs exactly one product, at least one reactant, at most one
limiting reactant, unique names and at most 60 rows. Blank rows are ignored; text in a number cell
is treated as missing. The messages say which row is wrong and how to fix it.

---

## 17. Scripts (`scripts/`)

| Script | Purpose |
|---|---|
| `build_hazard_seed.py` | Rebuilds `ghs_seed.json` from PubChem |
| `build_precedents.py` | Downloads the ORD files and rebuilds the precedent data (`download`, `build`, `aggregate`) |
| `ord_case.py` | Turns an ORD reaction into a draft benchmark case |
| `run_benchmarks.py` | Runs the benchmark and writes `benchmarks/RESULTS.md` |
| `build_dataset.py` | Extracts a folder of PDFs into a dataset (`extract`, `enrich`, `stats`, `reparse`) |
| `benchmark_extraction.py` | Measures extraction speed and, with a gold file, accuracy |
| `export_feedback.py` | Writes the stored feedback to CSV |

---

## 18. Tests (`tests/`)

167 tests, run on every push by CI. No test uses the network: PubChem is blocked and the
extraction server is replaced by a local stub.

| Area | What is tested |
|---|---|
| Regression lock | every metric output recorded before version 1 is reproduced exactly |
| Formulas | the chapter's worked examples (AE 88%, RME 72%, MI 23.2, MP 4.3%, CE 83.7%, EcoScale examples) and edge cases |
| Scoring | amount completion, estimates, "not available" for missing inputs, verdict and caps |
| Hazard | PubChem parsing, choice of source, scores, cache, outage handling |
| Diagnosis and edits | every gain equals a fresh calculation |
| Suggestions and check | evidence, rejections with reasons, cost check, mixtures, catalytic replacement |
| Break-even | formulas and that the candidate equals the original at the break-even yield |
| Reports and feedback | JSON/CSV/PDF content, estimate marks, storage |
| Extraction | page filter, chunks, schema, general procedures, server stub, offline states, upload limits |
| Interface | every page, the full flow for each reaction class, invalid input, no endpoint or key visible, escaping |
| Benchmarks | the outcomes and that `RESULTS.md` is current |
