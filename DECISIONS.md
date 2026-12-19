# Decisions log (toolkit)

One line each where possible: decision · reason · how to reverse. The original study's decisions (D-01 to D-35)
are in `docs/history/judge-the-judge-v1/DECISIONS.md` and still apply to the clinical-notes study.

## Structure

- **T-01** A new repository, seeded from Boadiwaa/judge-the-judge@41bafb7 as its first commit. · The author
  asked for a separate repo; the first commit keeps the lineage visible. · n/a
- **T-02** The superseded spec-v1 judge outputs and the MedGemma pilot output were not copied. · Neither is
  scored; the MedGemma output is under HAI-DEF terms. · Copy them from the v1.0 repo.
- **T-03** `tests/golden/clinical_notes_v1/` holds the published results; `test_golden.py` rebuilds them and must
  pass after every change. · Proves the refactor changed no published number. A one-point change to the
  matching threshold (80 → 70) makes it fail. · Never edit the golden files; add a new golden folder.
- **T-04** `clinjudge.core` never imports a study or the app (`tests/test_architecture.py`). Built-in studies are
  found by import path in `core/registry.py`; other packages use the `clinjudge.studies` entry point. · Keeps
  the core reusable. · n/a
- **T-05** Results use generic names: `item_id` (was `case_id`), `n_items`, `n_outputs`, `outputs_judged`,
  `clean_flags_per_output`; `metrics.json` gains `study`. · One schema for every study. The golden test maps the
  names back. · Rename in `core/metrics.py` and the app.
- **T-06** Clinical-notes case files, prompts and matching are unchanged; prompt hashes are identical, so a v1.0
  LLM cache still hits. · Reproducibility. · n/a
- **T-07** One ratings database per study (`$RATINGS_DIR/<study>.sqlite`, else `data/<study>/ratings.sqlite`).
  The `section` column now holds the output part; v1.0 databases load unchanged. Rater order keeps the v1.0
  seed string. · Studies never mix ratings. · n/a
- **T-08** Data root `$CLINJUDGE_DATA`, else the repo's `data/`, else `./data`; LLM cache `<root>/cache`. · No
  code assumes its location. · `core/paths.py`.
- **T-09** The scripts became the `clinjudge` command; study-specific commands are `clinjudge <study> <cmd>`. ·
  One entry point, discoverable with `--help`. · n/a
- **T-10** Deterministic and LLM judges are scored identically; deterministic judges are filed once
  (`model_specific=False`), not per model. · An app's own checks can be compared with LLM judges on the same
  planted errors. · n/a

## Lab-explanations study

- **T-11** The Decode My Labs checks run unchanged through a Node bridge (`bridge/talkinglabs.mjs`, with module
  hooks that stub React Native and the UI folders) instead of being rewritten in Python. · Two copies of the
  checks would drift; the bridge runs the app's own `scoreOutput`. · Rewrite in Python and drop the bridge.
- **T-12** 24 scenarios chosen to cover far-outside results, trends, in-range results, no range, clinical notes
  and a typed instruction; each reference is run 1 of the prompt-11 benchmark and passes every app check
  today. · A clean reference is needed for an exact answer key. · Change `authoring.ITEMS`.
- **T-13** References have the closing safety sentence removed with the app's own `withoutSafetyPhrase`. · The
  app stopped showing it on 4 Dec 2026; leaving it in would make every reference fail today's checks. · Use
  `en` instead of `en_shown` in the bridge export.
- **T-14** Planted errors and grades were drafted by the toolkit author from the app's audit findings, for a
  patient reading alone at home; all items start `clinician_reviewed: false`. · A clinician must review them
  before results are reported (REVIEW_QUEUE). · n/a
- **T-15** Matching compares a quote with the *changed words* (widened to 12 characters), not the whole changed
  sentence. · Explanations are one paragraph; whole-sentence comparison would credit quotes of neighbouring
  text. Tested: a quote of the anchor sentence does not match an inserted sentence. · `MIN_CHANGED` in
  `match.py`.
- **T-16** A quote that contains a number or unit introduced by the change also matches. · The app's number and
  unit checks quote only the token ("5.7", "mg/dL"), shorter than the fuzzy matcher's minimum; before this rule
  they were scored as misses (3/13 vs 13/13 for number/unit changes). · Remove `introduced_tokens` from the
  rule.
- **T-17** A finding that quotes nothing matches a planted error of the same type in the same explanation;
  `must_contain` issues carry the expected sentence as evidence, matched against the removed text. · Some checks
  report only a problem type. · `finding_matches` in `match.py`.
- **T-18** The app's heuristic word lists (organ conclusion, over-reassurance, no follow-up) count as L0
  findings, labelled heuristic. · The app runs and reports them; leaving them out would understate L0. · Filter
  them in `app_checks.to_record`.
- **T-19** The `diagnosis_or_treatment` check maps to `DIAGNOSIS`. · One check covers both; matching is by quoted
  text, so only type agreement is affected. · `CHECK_TYPE`.
- **T-20** L1 and L2 prompts mirror the clinical-notes designs (rubric; claim extraction then verification) and
  give the judge the app's reading of the result as correct, as the TalkingLabs Claude judge does. · Comparable
  designs across studies. Prompts are not yet frozen: freeze before the first scored run. · Edit `judges.py`.

## Web app and packaging

- **T-21** The header shows a study picker when more than one study has data; `?study=` in a link opens that
  study. The example study is not offered (`show_in_app = False`). · Shared links can point at a study. · n/a
- **T-22** App name `clinjudge` in one constant (`components.APP_NAME`); link-preview text and headline are
  placeholders. · The author will rewrite headlines. · Change the constant and re-run
  `scripts/make_web_assets.py`.
- **T-23** The web client could not be rendered in the build environment (the Flutter client downloads its
  renderer from a host the sandbox blocks), so the app is checked by smoke tests that build every page for
  both studies, not by screenshots. · Environment limit. · Run `clinjudge serve` locally and look.
- **T-24** The `dev` extra pins numpy/scipy through irrCAC; a second CI job runs the golden and scoring tests
  against the latest numpy and scipy (both pass). · Users of the core get current versions. · n/a
