# clinjudge

**An open-source Python toolkit for measuring how well LLM judges, and the rule-based checks in clinical AI
products, find errors in clinical AI outputs.**

Clinical AI products increasingly rely on automated checks: an LLM judge that reviews an AI scribe's notes, or
an app's own guardrails that screen a model's text before a patient sees it. Their safety numbers are only as
good as those checks. clinjudge measures the checks themselves: plant known errors in real or realistic
outputs, run the judges, and score them against an exact answer key with honest confidence intervals, then
let clinicians rate blind to validate both the answer key and the judges.

It started as [Judge the Judge](https://github.com/Boadiwaa/judge-the-judge), a study of LLM judges for
AI-written clinical notes. That study is now the first of several that plug into the same toolkit.

> Synthetic data only. Not a medical device. Clinical content is reviewed by a clinician before results are
> reported; drafts are labelled as drafts everywhere they appear.

## Studies

| Study | Source → output | Judges | Status |
| --- | --- | --- | --- |
| `clinical_notes` | 24 synthetic UK consultations → AI-style notes; 174 planted errors | J0 Naive, J1 Rubric, J2 Claim-check (Gemma 4 E2B) | Complete; clinician-reviewed answer key. Best judge (J1) caught 38/57 high-risk errors (67%, 95% CI 54–78%). |
| `lab_explanations` | 24 synthetic lab results → explanations Gemma 4 E2B wrote for patients in [Decode My Labs](#decode-my-labs); 97 planted errors | L0 the app's own checks, L1 Rubric, L2 Claim-check | Answer key awaiting clinician review. L0 caught 19/37 high-risk errors (51%, 95% CI 36–67%); LLM judges not yet run. |
| `example` | 3 one-line medicine summaries | X0 a 20-line rule | The tutorial's study. |

## What the toolkit gives you

- **A study interface** (`clinjudge.core.study.Study`): say what the source, the output and the error types are,
  which judges exist and how a finding matches a planted error. Everything else is shared.
- **LLM and deterministic judges, scored the same way.** An app's own rule-based checks become a judge you can
  compare with an LLM judge on the same planted errors.
- **Statistics implemented from first principles and cross-checked:** Wilson intervals, exact McNemar with Holm
  correction, weighted kappa, Gwet's AC1/AC2 (checked against `irrCAC`) and a case-level cluster bootstrap.
- **Reproducibility:** frozen prompt hashes, a cached and capped LLM client (local llama.cpp server or the
  Anthropic API), seeded decoding, and a golden test that rebuilds the published clinical-notes results exactly.
- **Blinded clinician rating** and flag adjudication in a web app (Flet), with agreement analysis that unlocks
  once two clinicians have each rated 20 outputs.
- **A web app per study:** explore each output in challenge mode or explain mode, see a scorecard where every
  number links to the cases behind it, and read a protocol generated from the code.

## Quick start

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt -e ".[dev]"
.venv/bin/python -m pytest -q             # ~150 tests, including the golden test
.venv/bin/clinjudge studies               # what's installed
.venv/bin/clinjudge score --study lab_explanations
.venv/bin/clinjudge serve                 # http://localhost:8080
```

Run a study's LLM judges against a local model (any OpenAI-compatible server):

```bash
llama-server -m gemma-4-E2B-it-Q4_0.gguf --alias gemma-4-E2B-it-Q4_0 --jinja -c 16384 --port 8081
clinjudge judge --study lab_explanations --judge all --dry-run --limit 1   # look at the prompts first
clinjudge judge --study lab_explanations --judge all
clinjudge score --study lab_explanations
```

or with the Anthropic API: `JUDGE_PROVIDER=anthropic ANTHROPIC_API_KEY=... clinjudge judge --study ...`.

## Add your own study

`docs/add-a-study.md` walks through `clinjudge/studies/example/study.py`, a complete study in about 100 lines.
A study can live in another package and register itself through the `clinjudge.studies` entry point.

## Decode My Labs

The `lab_explanations` study uses scenarios and real model output from Decode My Labs, a patient-facing app
that explains lab results with a model running on the phone, built for Ghanaian and African settings first. The
app's own checks are JavaScript; clinjudge runs them unchanged through a small Node bridge
(`studies/lab_explanations/bridge/`) instead of rewriting them in Python.

## Documentation

- `docs/index.md`: concepts and the pipeline
- `docs/add-a-study.md`: the tutorial
- `docs/studies/`: one page per study, with where its data came from and its limits
- `docs/statistics.md`, `docs/reproducibility.md`, `docs/deploy.md`
- `DECISIONS.md`: decisions made while building the toolkit; `docs/history/judge-the-judge-v1/` has the
  original study's records
- `REVIEW_QUEUE.md`: what needs the author or a clinician

## Licence and citation

Code: MIT (`LICENSE`). Datasets, answer keys, results and protocol text: CC BY 4.0 (`LICENSE-DATA.md`), except
raw model outputs and bundled fonts, which keep their own terms. `CITATION.cff` gives the citation.

Author: Dr Paulina Mensah · [github.com/Boadiwaa](https://github.com/Boadiwaa)
