# Data licence: CC BY 4.0

Copyright (c) 2026 Paulina Mensah

The study datasets in this repository are licensed under the
[Creative Commons Attribution 4.0 International licence (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/).
Full legal text: https://creativecommons.org/licenses/by/4.0/legalcode

## What this covers

- `data/clinical_notes/cases/`: the 24 synthetic consultations, planted errors and answer key
- `data/lab_explanations/items/`: the 24 lab-result scenarios, planted errors and answer key (the scenario
  inputs come from the author's Decode My Labs benchmark)
- `src/clinjudge/studies/example/data/`: the tutorial's three examples
- `data/*/results/`: the computed metrics, matches and flags
- The study protocol texts (the Protocol page and its Markdown downloads)

## What it does not cover

- **Code** (`src/`, `scripts/`, `tests/`, `Dockerfile`): MIT, see `LICENSE`.
- **Model-generated text**: the reference explanations in `data/lab_explanations/` (and the selection file in
  `data/lab_explanations/source/`) and the raw judge outputs in `data/*/judge_outputs/` were written by models
  and are shared for reproducibility. Gemma 4 is released under Apache 2.0.
- **Fonts** in `src/clinjudge/app/assets/fonts/`: SIL Open Font License 1.1, see the `OFL-*.txt` files there.

## How to credit

You may share and adapt this material for any purpose, including commercially, if you give appropriate
credit, link to the licence and indicate if you made changes. `CITATION.cff` has the citation.

All consultations and lab scenarios are synthetic. They are not real patient data and are not clinical
guidance.
