# clinjudge

clinjudge measures how well automated judges find errors in clinical AI outputs. A judge can be an LLM asked
to review a text, or a set of rules that a product runs before showing a model's text to someone. Either way,
its safety numbers are only as good as its ability to find the errors that matter, and that ability has to be
measured rather than assumed.

## The idea in one paragraph

Take an output whose content you know is right (a reference). Plant known errors in copies of it: change a
dose, flip a negation, drop the urgent advice. Grade each planted error for clinical risk. Give every copy,
including the clean one, to each judge. Because you planted the errors, you know exactly which ones each judge
caught and which it missed; anything else it flags is a candidate false alarm for a clinician to adjudicate.
Then ask clinicians to rate the same outputs blind, to check the answer key and to measure how far the judges
agree with them.

## Concepts

| Term | Meaning | Clinical notes | Lab explanations |
| --- | --- | --- | --- |
| **Study** | One evaluation: its data, error types, judges and matching rule | `clinical_notes` | `lab_explanations` |
| **Item** | One source with its reference output | A consultation | A lab result with its context |
| **Source** | The truth the output must agree with, shown as rows | Transcript turns | Inputs and the app's reading |
| **Output** | What is judged, in one or more parts | A note (7 sections) | An explanation (one part) |
| **Variant** | The reference, or the reference with errors planted | `case_07_clean`, `_a`, `_b` | `lab_01_clean`, `_a`, `_b` |
| **Planted error** | One exact change, graded severity × likelihood | `penicillin` → `penicillamine` | `well above` → `slightly above` |
| **Judge** | Anything that returns findings: an LLM prompt or a rule set | J0, J1, J2 | L0 (the app's checks), L1, L2 |
| **Finding** | A judge's claim: a type, a quote, a grade | | |
| **Matching rule** | Deterministic: does this finding identify this planted error? | Fuzzy overlap with the change, or the transcript evidence for an omission | Overlap with the changed words, or the number/unit the change introduced |

## The pipeline

```
items (JSON, reviewed by a clinician)
   │   clinjudge validate
   ▼
variants  ──── clinjudge judge (LLM: cached, frozen prompts)  ───┐
   │      ──── deterministic judges (Python, or another tool) ───┤
   │                                                              ▼
   │                                            judge_outputs/<judge>[_<model>]/<variant>.json
   │                                                              │  clinjudge score
   ▼                                                              ▼
clinicians rate blind (web app) ──── clinjudge agree ────►  results/ metrics, matches, flags, agreement
                                                                  │
                                                                  ▼
                                                        clinjudge serve (web app), protocol
```

## What is measured

- **Primary:** sensitivity for planted errors graded High or Very high risk, with Wilson 95% intervals.
- By error type, risk tier and subtlety (subtle errors only show against the source).
- Paired comparisons between judges on the same errors (exact McNemar, Holm-corrected).
- Severity agreement with the answer key on detected errors (quadratic-weighted kappa and Gwet's AC2, with
  case-level bootstrap intervals).
- Flags on clean outputs: candidate false alarms.
- Once two clinicians have each rated 20 outputs: clinician sensitivity, inter-clinician agreement and
  clinician–judge agreement (Gwet's AC1 and AC2), and the share of judge flags clinicians call real.

See `statistics.md` for the formulas and `reproducibility.md` for what is frozen and cached.

## Layout

```
src/clinjudge/core/        study interface, answer key, matching, scoring, statistics, ratings, LLM client
src/clinjudge/studies/     one package per study (clinical_notes, lab_explanations, example)
src/clinjudge/app/         the web app (Flet)
src/clinjudge/cli.py       the clinjudge command
data/<study>/              items, judge outputs, results (and ratings, not committed)
tests/                     including tests/golden/: the published clinical-notes results
```
