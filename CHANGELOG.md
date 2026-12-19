# Changelog

## 0.1.0 (19 Dec 2026)

First release of the toolkit.

- A study interface and a study-independent core (answer key, matching, scoring, statistics, clinician agreement,
  ratings, cached LLM client, protocol generation).
- `clinical_notes`: Judge the Judge v1.0 moved onto the interface; every published number reproduced
  (golden test).
- `lab_explanations`: Decode My Labs explanations with 97 planted errors; the app's own checks (L0) scored
  through a Node bridge; two LLM judge designs ready to run. Answer key awaiting clinician review.
- `example`: the tutorial's study.
- The `clinjudge` command, a multi-study web app with a study picker, docs and CI (ruff, mypy, pytest, docs,
  package build, latest-numerics job).
