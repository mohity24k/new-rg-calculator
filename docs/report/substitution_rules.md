# Substitution rules

Generated from `gms/data/substitutions.yaml` by `python scripts/make_rules_table.py`. Do not edit by hand.

**30 rules, 73 replacements.** A rule applies when the reaction is of the listed class (or the class is "any") and a material with a matching role has the same structure as the target. Each replacement then becomes one candidate, which must still pass the no-regression check.

Evidence: **study on this class** = a published study tested this change on this reaction class; **general guide** = a solvent or reagent guide recommends it, not tested on this class; **single report** = one report with narrow scope. References: ✓ = content confirmed during curation, ✗ = the reference exists but its content was not confirmed.

## Amide coupling

| Rule | Kind | Replace | With | Amount | Adds | Evidence | References |
|---|---|---|---|---|---|---|---|
| amide-solvent-dmf | Reaction solvent | N,N-dimethylformamide | ethyl acetate | same volume | – | study on this class | D. S. MacMillan ✓; A. Jordan ✓; D. Prat ✓ |
|  |  |  | 2-methyltetrahydrofuran | same volume | – | study on this class | D. S. MacMillan ✓; A. Jordan ✓; D. Prat ✓ |
|  |  |  | dimethyl carbonate | same volume | – | study on this class | D. S. MacMillan ✓; A. Jordan ✓ |
| amide-solvent-dcm | Reaction solvent | dichloromethane | ethyl acetate | same volume | – | study on this class | D. S. MacMillan ✓; A. Jordan ✓; D. Prat ✓ |
|  |  |  | 2-methyltetrahydrofuran | same volume | – | study on this class | D. S. MacMillan ✓; A. Jordan ✓; D. Prat ✓ |
|  |  |  | dimethyl carbonate | same volume | – | study on this class | D. S. MacMillan ✓; A. Jordan ✓ |
| amide-solvent-nmp | Reaction solvent | N-methyl-2-pyrrolidone | ethyl acetate | same volume | – | general guide | D. S. MacMillan ✓; A. Jordan ✓; D. Prat ✓ |
|  |  |  | 2-methyltetrahydrofuran | same volume | – | general guide | D. S. MacMillan ✓; A. Jordan ✓; D. Prat ✓ |
|  |  |  | dimethyl carbonate | same volume | – | general guide | D. S. MacMillan ✓; A. Jordan ✓ |
| amide-solvent-dmac | Reaction solvent | N,N-dimethylacetamide | ethyl acetate | same volume | – | general guide | D. S. MacMillan ✓; A. Jordan ✓; D. Prat ✓ |
|  |  |  | 2-methyltetrahydrofuran | same volume | – | general guide | D. S. MacMillan ✓; A. Jordan ✓; D. Prat ✓ |
|  |  |  | dimethyl carbonate | same volume | – | general guide | D. S. MacMillan ✓; A. Jordan ✓ |
| amide-reagent-hatu | Reagent | HATU | propanephosphonic anhydride (T3P, supplied as a 50 wt% solution) | 1.5 equiv | pyridine (3.0 equiv) | study on this class | J. R. Dunetz ✓; D. S. MacMillan ✓; J. R. Dunetz ✗; J. B. Sperry et al. ✓; K. J. McKnelly ✓ |
|  |  |  | EDC hydrochloride (EDC.HCl) | 1.2 equiv | – | general guide | J. R. Dunetz ✗; J. B. Sperry et al. ✓; K. J. McKnelly ✓ |
|  |  |  | 1,1'-carbonyldiimidazole (CDI) | 1.1 equiv | – | general guide | J. R. Dunetz ✗; J. B. Sperry et al. ✓; K. J. McKnelly ✓ |
|  |  |  | boric acid (catalytic) | 10 mol% | – | single report | P. Tang ✗; M. T. Sabatini ✗; D. J. C. Constable ✓ |
| amide-reagent-hbtu | Reagent | HBTU | propanephosphonic anhydride (T3P, supplied as a 50 wt% solution) | 1.5 equiv | pyridine (3.0 equiv) | study on this class | J. R. Dunetz ✓; D. S. MacMillan ✓; J. R. Dunetz ✗; J. B. Sperry et al. ✓; K. J. McKnelly ✓ |
|  |  |  | EDC hydrochloride (EDC.HCl) | 1.2 equiv | – | general guide | J. R. Dunetz ✗; J. B. Sperry et al. ✓; K. J. McKnelly ✓ |
|  |  |  | 1,1'-carbonyldiimidazole (CDI) | 1.1 equiv | – | general guide | J. R. Dunetz ✗; J. B. Sperry et al. ✓; K. J. McKnelly ✓ |
|  |  |  | boric acid (catalytic) | 10 mol% | – | single report | P. Tang ✗; M. T. Sabatini ✗; D. J. C. Constable ✓ |
| amide-reagent-tbtu | Reagent | TBTU | propanephosphonic anhydride (T3P, supplied as a 50 wt% solution) | 1.5 equiv | pyridine (3.0 equiv) | study on this class | J. R. Dunetz ✓; D. S. MacMillan ✓; J. R. Dunetz ✗; J. B. Sperry et al. ✓; K. J. McKnelly ✓ |
|  |  |  | EDC hydrochloride (EDC.HCl) | 1.2 equiv | – | general guide | J. R. Dunetz ✗; J. B. Sperry et al. ✓; K. J. McKnelly ✓ |
|  |  |  | 1,1'-carbonyldiimidazole (CDI) | 1.1 equiv | – | general guide | J. R. Dunetz ✗; J. B. Sperry et al. ✓; K. J. McKnelly ✓ |
|  |  |  | boric acid (catalytic) | 10 mol% | – | single report | P. Tang ✗; M. T. Sabatini ✗; D. J. C. Constable ✓ |
| amide-reagent-pybop | Reagent | PyBOP | propanephosphonic anhydride (T3P, supplied as a 50 wt% solution) | 1.5 equiv | pyridine (3.0 equiv) | study on this class | J. R. Dunetz ✓; D. S. MacMillan ✓; J. R. Dunetz ✗; J. B. Sperry et al. ✓ |
|  |  |  | EDC hydrochloride (EDC.HCl) | 1.2 equiv | – | general guide | J. R. Dunetz ✗; J. B. Sperry et al. ✓ |
|  |  |  | 1,1'-carbonyldiimidazole (CDI) | 1.1 equiv | – | general guide | J. R. Dunetz ✗; J. B. Sperry et al. ✓ |
|  |  |  | boric acid (catalytic) | 10 mol% | – | single report | P. Tang ✗; M. T. Sabatini ✗; D. J. C. Constable ✓ |
| amide-reagent-bop | Reagent | BOP reagent | PyBOP | same equiv | – | study on this class | J. Coste ✓; J. B. Sperry et al. ✓ |
|  |  |  | propanephosphonic anhydride (T3P, supplied as a 50 wt% solution) | 1.5 equiv | pyridine (3.0 equiv) | study on this class | J. R. Dunetz ✓; D. S. MacMillan ✓; J. R. Dunetz ✗; J. Coste ✓ |
|  |  |  | EDC hydrochloride (EDC.HCl) | 1.2 equiv | – | general guide | J. R. Dunetz ✗; J. Coste ✓ |
|  |  |  | 1,1'-carbonyldiimidazole (CDI) | 1.1 equiv | – | general guide | J. R. Dunetz ✗; J. Coste ✓ |
|  |  |  | boric acid (catalytic) | 10 mol% | – | single report | P. Tang ✗; M. T. Sabatini ✗; D. J. C. Constable ✓ |
| amide-reagent-dcc | Reagent | N,N'-dicyclohexylcarbodiimide (DCC) | EDC hydrochloride (EDC.HCl) | same equiv | – | general guide | J. R. Dunetz ✗ |
|  |  |  | propanephosphonic anhydride (T3P, supplied as a 50 wt% solution) | 1.5 equiv | pyridine (3.0 equiv) | study on this class | J. R. Dunetz ✓; D. S. MacMillan ✓; J. R. Dunetz ✗ |
|  |  |  | boric acid (catalytic) | 10 mol% | – | single report | P. Tang ✗; M. T. Sabatini ✗; D. J. C. Constable ✓ |
| amide-additive-hobt | Additive | 1-hydroxybenzotriazole (HOBt) | ethyl cyano(hydroxyimino)acetate (Oxyma) | same equiv | – | study on this class | R. Subiros-Funosas ✓; K. D. Wehrstedt ✓; A. D. McFarland ✓ |
| amide-additive-hoat | Additive | 1-hydroxy-7-azabenzotriazole (HOAt) | ethyl cyano(hydroxyimino)acetate (Oxyma) | same equiv | – | study on this class | R. Subiros-Funosas ✓; A. D. McFarland ✓ |

## Suzuki–Miyaura

| Rule | Kind | Replace | With | Amount | Adds | Evidence | References |
|---|---|---|---|---|---|---|---|
| suzuki-solvent-dioxane | Reaction solvent | 1,4-dioxane | isopropanol/water (3:1 v/v) | same volume | – | study on this class | J. Sherwood ✓; J. Sherwood ✓; D. Prat ✓ |
|  |  |  | 2-methyltetrahydrofuran/water (3:1 v/v) | same volume | – | study on this class | J. Sherwood ✓; A. Jordan ✓; D. Prat ✓ |
|  |  |  | water containing 2 wt% TPGS-750-M surfactant (micellar) | same volume | – | study on this class | B. H. Lipshutz ✓ |
| suzuki-solvent-dme | Reaction solvent | 1,2-dimethoxyethane | isopropanol/water (3:1 v/v) | same volume | – | study on this class | J. Sherwood ✓; J. Sherwood ✓; D. Prat ✓ |
|  |  |  | 2-methyltetrahydrofuran/water (3:1 v/v) | same volume | – | study on this class | J. Sherwood ✓; A. Jordan ✓; D. Prat ✓ |
|  |  |  | water containing 2 wt% TPGS-750-M surfactant (micellar) | same volume | – | study on this class | B. H. Lipshutz ✓ |
| suzuki-solvent-dmf | Reaction solvent | N,N-dimethylformamide | isopropanol/water (3:1 v/v) | same volume | – | study on this class | J. Sherwood ✓; J. Sherwood ✓; D. Prat ✓ |
|  |  |  | 2-methyltetrahydrofuran/water (3:1 v/v) | same volume | – | study on this class | J. Sherwood ✓; A. Jordan ✓; D. Prat ✓ |
|  |  |  | water containing 2 wt% TPGS-750-M surfactant (micellar) | same volume | – | study on this class | B. H. Lipshutz ✓ |
| suzuki-solvent-toluene | Reaction solvent | toluene | isopropanol/water (3:1 v/v) | same volume | – | study on this class | J. Sherwood ✓; J. Sherwood ✓; D. Prat ✓ |
|  |  |  | water containing 2 wt% TPGS-750-M surfactant (micellar) | same volume | – | study on this class | B. H. Lipshutz ✓ |
| suzuki-solvent-thf | Reaction solvent | tetrahydrofuran | 2-methyltetrahydrofuran/water (3:1 v/v) | same volume | – | study on this class | J. Sherwood ✓; A. Jordan ✓; D. Prat ✓; D. F. Aycock ✓ |
|  |  |  | isopropanol/water (3:1 v/v) | same volume | – | study on this class | J. Sherwood ✓; J. Sherwood ✓; D. Prat ✓ |
| suzuki-catalyst-pd-pph3-4 | Catalyst | tetrakis(triphenylphosphine)palladium(0) | palladium(II) acetate with SPhos ligand | 1 mol% | SPhos (2-dicyclohexylphosphino-2',6'-dimethoxybiphenyl) (0.02 equiv) | study on this class | T. E. Barder ✓ |
|  |  |  | palladium on carbon (Pd/C) | same moles | – | study on this class | T. Maegawa ✓; F.-X. Felpin ✓ |
| suzuki-base-cs2co3 | Base | caesium carbonate | potassium carbonate | same equiv | – | general guide | ACS GCI Pharmaceutical Roundtable ✓ |
|  |  |  | tripotassium phosphate | same equiv | – | general guide | ACS GCI Pharmaceutical Roundtable ✓ |

## Reductive amination

| Rule | Kind | Replace | With | Amount | Adds | Evidence | References |
|---|---|---|---|---|---|---|---|
| redam-solvent-dce | Reaction solvent | 1,2-dichloroethane | ethyl acetate | same volume | – | study on this class | F. I. McGonagle ✓; A. F. Abdel-Magid ✓; D. Prat ✓ |
|  |  |  | dimethyl carbonate | same volume | – | study on this class | F. I. McGonagle ✗; A. F. Abdel-Magid ✓ |
| redam-solvent-dcm | Reaction solvent | dichloromethane | ethyl acetate | same volume | – | study on this class | F. I. McGonagle ✓; A. F. Abdel-Magid ✓; D. Prat ✓ |
|  |  |  | dimethyl carbonate | same volume | – | study on this class | F. I. McGonagle ✗; A. F. Abdel-Magid ✓ |
| redam-reagent-nabh3cn | Reagent | sodium cyanoborohydride | sodium triacetoxyborohydride | 1.4 equiv | – | study on this class | A. F. Abdel-Magid ✓; F. I. McGonagle ✓ |
|  |  |  | 2-picoline borane | 1 equiv | – | study on this class | S. Sato ✓ |

## Any reaction

| Rule | Kind | Replace | With | Amount | Adds | Evidence | References |
|---|---|---|---|---|---|---|---|
| workup-dcm | Work-up solvent | dichloromethane | ethyl acetate | same volume | – | general guide | D. Prat ✓ |
|  |  |  | 2-methyltetrahydrofuran | same volume | – | general guide | D. F. Aycock ✓; D. Prat ✓ |
| workup-diethyl-ether | Work-up solvent | diethyl ether | 2-methyltetrahydrofuran | same volume | – | general guide | D. Prat ✓; D. F. Aycock ✓ |
|  |  |  | methyl tert-butyl ether | same volume | – | general guide | D. Prat ✓ |
| workup-hexane | Work-up solvent | n-hexane | n-heptane | same volume | – | general guide | D. Prat ✓; D. Prat ✓ |
| workup-chloroform | Work-up solvent | chloroform | ethyl acetate | same volume | – | general guide | D. Prat ✓ |
|  |  |  | 2-methyltetrahydrofuran | same volume | – | general guide | D. Prat ✓ |
| workup-benzene | Work-up solvent | benzene | toluene | same volume | – | general guide | D. Prat ✓; D. Prat ✓ |
| chrom-dcm | Chromatography solvent | dichloromethane | ethyl acetate/ethanol (3:1 v/v) in heptane | same volume | – | study on this class | J. P. Taygerly ✓; D. S. MacMillan ✓ |
|  |  |  | isopropanol in heptane | same volume | – | study on this class | J. P. Taygerly ✓ |
| chrom-hexane | Chromatography solvent | n-hexane | n-heptane | same volume | – | general guide | D. Prat ✓; D. Prat ✓; J. P. Taygerly ✓ |
| purif-chromatography-to-crystallisation | Purification method | Classical chromatography | Crystallization and filtration | – | – | general guide | K. Van Aken ✓ |

## Why each target is replaced

| Rule | Problem with the target |
|---|---|
| amide-solvent-dmf | Reprotoxic (H360D). Ranked hazardous in CHEM21. High boiling point (153 degC) makes removal slow and energy-intensive; usually removed by repeated aqueous washes. |
| amide-solvent-dcm | Suspected carcinogen (H351). Very volatile (bp 40 degC), so losses to air are high. Ranked hazardous in CHEM21 (final ranking). Gives a chlorinated waste stream. |
| amide-solvent-nmp | Reprotoxic (H360D). Ranked hazardous in CHEM21. Boiling point about 202 degC; cannot be removed on a rotary evaporator. |
| amide-solvent-dmac | Reprotoxic (H360D). Ranked hazardous in CHEM21. Boiling point about 165 degC; hard to remove. |
| amide-reagent-hatu | Flagged as potentially explosive in thermal stability screening (Sperry et al. 2018). Immune sensitiser; a case of anaphylaxis after repeated exposure is documented (McKnelly et al. 2020). High molecular weight (380) for one amide bond; leaves HOAt, tetramethylurea and hexafluorophosphate in the waste. |
| amide-reagent-hbtu | Flagged as potentially explosive in thermal stability screening (Sperry et al. 2018). Immune sensitiser (McKnelly et al. 2020). High molecular weight (379) for one amide bond; leaves HOBt, tetramethylurea and hexafluorophosphate in the waste. |
| amide-reagent-tbtu | Reported as potentially shock-sensitive in the Sperry et al. 2018 thermal stability study. Same uronium cation as HBTU, for which immune sensitisation is documented (McKnelly et al. 2020). Leaves HOBt, tetramethylurea and tetrafluoroborate in the waste. |
| amide-reagent-pybop | Flagged as potentially explosive in thermal stability screening (Sperry et al. 2018). High molecular weight (520) for one amide bond; leaves HOBt, tris(pyrrolidino)phosphine oxide and hexafluorophosphate in the waste, and the phosphine oxide can be hard to separate from the product. |
| amide-reagent-bop | Releases one equivalent of hexamethylphosphoramide (HMPA), a carcinogen, as by-product. Also leaves HOBt and hexafluorophosphate in the waste. |
| amide-reagent-dcc | Potent skin sensitiser and toxic in contact with skin. The dicyclohexylurea by-product is poorly soluble and traces are hard to remove completely, even by chromatography. |
| amide-additive-hobt | Explosive properties when heated under confinement or under mechanical stimulus (Wehrstedt et al. 2005); anhydrous HOBt is subject to transport restrictions. |
| amide-additive-hoat | Benzotriazole-type additive; calorimetry showed a decomposition profile consistent with its reported explosivity (Subiros-Funosas et al. 2009). Expensive. |
| suzuki-solvent-dioxane | Carcinogen classification (H350 or H351, depending on the date of the safety data sheet). Forms peroxides. Fully miscible with water, so it ends up in the aqueous waste. Ranked hazardous in CHEM21. |
| suzuki-solvent-dme | Reprotoxic (H360FD). Forms peroxides. Ranked hazardous in CHEM21. |
| suzuki-solvent-dmf | Reprotoxic (H360D). Ranked hazardous in CHEM21. High boiling point (153 degC) makes removal slow. |
| suzuki-solvent-toluene | Suspected of damaging the unborn child (H361d). Ranked problematic in CHEM21. 2-MeTHF sits in the same CHEM21 band, so it is not offered here as an improvement. |
| suzuki-solvent-thf | Suspected carcinogen (H351). Forms peroxides. Miscible with water, so an extra extraction solvent is needed at workup. Ranked problematic in CHEM21. |
| suzuki-catalyst-pd-pph3-4 | Air- and light-sensitive, so often used at 3-5 mol%. Only about 9% palladium by mass; the rest is triphenylphosphine, which ends up as triphenylphosphine oxide and can be hard to separate from the product. |
| suzuki-base-cs2co3 | Caesium is a scarce element and the salt is expensive. High formula mass (326 g/mol against 138 for potassium carbonate) raises the mass intensity. The ACS GCI Pharmaceutical Roundtable Suzuki-Miyaura reagent guide says it should be substituted where possible. |
| redam-solvent-dce | Carcinogen (H350), toxic and highly flammable. Ranked highly hazardous in CHEM21. |
| redam-solvent-dcm | Suspected carcinogen (H351). Very volatile (bp 40 degC), so losses to air are high. Ranked hazardous in CHEM21 (final ranking). Gives a chlorinated waste stream. |
| redam-reagent-nabh3cn | Highly toxic. Releases hydrogen cyanide on contact with acid, leaves cyanide in the aqueous waste and can contaminate the product with cyanide. |
| workup-dcm | Suspected carcinogen (H351). Very volatile (bp 40 degC), so losses to air are high. Ranked hazardous in CHEM21 (final ranking). Gives a chlorinated waste stream. |
| workup-diethyl-ether | Extremely flammable, with a very low flash point and low autoignition temperature. Forms explosive peroxides. Boils at 35 degC, so losses to air are high. Ranked highly hazardous in CHEM21. |
| workup-hexane | n-Hexane is neurotoxic on repeated exposure and suspected of damaging fertility (H361f). Ranked hazardous in CHEM21. |
| workup-chloroform | Suspected carcinogen (H351), toxic if inhaled and damages liver and kidneys on repeated exposure. Ranked highly hazardous in CHEM21. |
| workup-benzene | Human carcinogen (H350) and mutagen (H340). Ranked highly hazardous in CHEM21. |
| chrom-dcm | Chromatography is one of the largest sources of chlorinated solvent waste in medicinal chemistry (Taygerly et al. 2012). Dichloromethane (typically as dichloromethane/methanol) is a suspected carcinogen (H351) and is ranked hazardous in CHEM21 (final ranking). |
| chrom-hexane | n-Hexane is neurotoxic on repeated exposure and suspected of damaging fertility (H361f). Ranked hazardous in CHEM21. Column chromatography uses it in large volumes. |
| purif-chromatography-to-crystallisation | Uses a large volume of solvent and silica per gram of product. EcoScale gives classical chromatography 10 penalty points against 1 for crystallisation and filtration. |

The scope (where the change has worked) and the caveats (where it may fail) of every replacement are shown in the app with each suggestion, and are in the YAML file.
