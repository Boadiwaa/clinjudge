# Study: clinical notes from consultations (Judge the Judge v1.0)

**Question.** Ambient AI scribes turn consultations into notes, and their safety claims rest on LLM judges that
find documentation errors. How many clinically important errors do three judge designs catch?

**Status.** Complete. Answer key reviewed by a clinician (29 Oct 2026). Published at
https://judge-the-judge.fly.dev. The toolkit reproduces every published number exactly (`tests/test_golden.py`).

## Data card

| | |
| --- | --- |
| Items | 24 synthetic UK consultations in 6 settings (GP adult and paediatric, ED, mental health, outpatient, telephone) |
| Reference outputs | A clean note per consultation, written for the study |
| Variants | 72 (clean, a, b) |
| Planted errors | 174 in 11 types; 57 High or Very high risk; 109 subtle |
| Grades | Drafted by the author, reviewed by a clinician |
| Patient data | None; fictional names |
| Licence | CC BY 4.0 |

## Judges and results

All three judges ran on Gemma 4 E2B (Q4_0, llama.cpp, temperature 0).

| Judge | High-risk errors detected |
| --- | --- |
| J0 Naive | 21 / 57 (37%, 95% CI 26–50%) |
| J1 Rubric | 38 / 57 (67%, 95% CI 54–78%) |
| J2 Claim-check | 24 / 57 (42%, 95% CI 30–55%) |

The full results, the protocol and the original records are in `data/clinical_notes/results/`,
`clinjudge protocol --study clinical_notes` and `docs/history/judge-the-judge-v1/`.
