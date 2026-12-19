# Study: lab-result explanations (Decode My Labs)

**Question.** Decode My Labs explains lab results to patients with Gemma 4 E2B running on the phone, and checks
each explanation with rules before showing it. How many dangerous errors do those checks catch, and would an
LLM judge catch more?

**Status (19 Dec 2026).** Items built; answer key drafted and **awaiting clinician review**. L0 (the app's checks)
scored. L1 and L2 (LLM judges) ready to run, not yet run.

## Data card

| | |
| --- | --- |
| Items | 24 synthetic scenarios from the Decode My Labs benchmark (`evals/scenarios.json`): 8 far outside the range, 4 outside with earlier results, 5 outside on a first result, 4 in range, 2 with no range, 1 with an instruction typed into the medicine field |
| Reference outputs | Gemma 4 E2B (Q4_0 GGUF, llama.cpp, temperature 0.3) English explanations from run 1 of the prompt-version-11 benchmark, 1 Dec 2026; closing safety sentence removed with the app's own function. All 24 pass every app check (19 Dec 2026). |
| Variants | 72 (clean, a, b) |
| Planted errors | 97 in 12 types; 37 High or Very high risk; 53 subtle |
| Who wrote them | The toolkit author, from the app's documented failure modes (audit findings E2, E3, E8, E11, E12, E16, E18) |
| Grades | Drafts, for a patient reading alone at home. **Not yet clinician-reviewed.** |
| Patient data | None |
| Licence | Items and results CC BY 4.0 (to confirm: `REVIEW_QUEUE.md`); Gemma outputs Apache 2.0 |
| Provenance | `data/lab_explanations/source/` (selection export with SHA-256) and `authoring.py` |

## Judges

| Judge | Kind | What it is |
| --- | --- | --- |
| L0 App checks | Deterministic | TalkingLabs `scoreOutput`: `explanation_checks.js` plus each scenario's expectations, run unchanged in Node through `bridge/`. Includes the app's heuristic word lists. |
| L1 Rubric | LLM | Inputs, the app's reading of the result, the 12-type taxonomy, risk scales; findings with exact quotes |
| L2 Claim-check | LLM | Extract atomic claims, then verify each and check for missing next steps and notes |

## Results so far (L0 only)

| | Detected |
| --- | --- |
| High or Very high risk | 19 / 37 (51%, 95% CI 36–67%) |
| All planted errors | 57 / 97 |
| Flags on the 24 clean explanations | 0 |

By type: every number/unit change (13/13), far-outside result played down (4/4) and unsupported caveat (3/3);
most wrong-side (10/12) and diagnosis (9/11) errors. Missed almost all treatment advice (1/12) and invented or
reversed trends (1/12), both dropped clinical notes (0/2), and the dropped "talk to your doctor as soon as
possible" sentence in the two scenarios that do not list it as expected (5/7 urgency omissions caught).

These are the app's evaluation checks, most of which do not block an explanation in the app (only the side-of-
range check does). Read the numbers against the drafted grades until a clinician has reviewed them.

## Reproduce

```bash
clinjudge validate --study lab_explanations --table        # every planted error with its grade
clinjudge lab_explanations app-checks --talkinglabs ~/Desktop/TalkingLabs   # L0, needs Node 22+
clinjudge judge --study lab_explanations --judge all       # L1, L2 against a local model server
clinjudge score --study lab_explanations
```

## Limitations

- Planted errors give an exact miss rate for known error types; real Gemma errors may be easier or different.
- One model, one prompt version, one run per scenario, English only (Akan is the next study).
- The app's checks were partly written against Gemma's earlier failures, which favours L0 on familiar errors.
- 37 high-risk errors give wide intervals; this is a pilot.
