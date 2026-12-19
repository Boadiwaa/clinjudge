# Statistics

All in `src/clinjudge/core/stats.py`, implemented from first principles and tested in `tests/test_stats.py`.

| Measure | Used for | Notes |
| --- | --- | --- |
| Wilson score interval | Every sensitivity (k of n) | 95%; behaves at 0 and n, unlike the Wald interval |
| Exact McNemar | Two judges on the same planted errors | Binomial test on the discordant pairs |
| Holm correction | Several McNemar comparisons | Applied within each scope (high-risk errors; all errors) |
| Weighted kappa (quadratic) | Judge severity vs answer key, on detected errors | Cross-checked against scikit-learn where installed |
| Gwet's AC1 / AC2 | Presence (AC1) and ordinal tier or severity (AC2) agreement | Gwet (2014); matches `irrCAC` 0.4.4 to 1e-4, including missing ratings |
| Cluster bootstrap | Intervals for kappa and AC2 | Resamples whole items (2,000 times, fixed seed), since errors in one item are not independent |
| Sample size | Protocol | Errors needed for a ±5% half-width at 80% sensitivity |

Why AC1/AC2 next to kappa: when most ratings fall in one category (most errors detected, or most grades
"moderate"), kappa can be low even with high raw agreement. Gwet's coefficients are more stable there. Both
are reported.

Why the primary endpoint is high-risk sensitivity: a missed High or Very high risk error is the failure that
matters for patients; overall sensitivity is reported alongside.

## Agreement with clinicians

`clinjudge agree` reads the study's ratings database. It unlocks once two clinicians have each rated 20
outputs, and reports:

- clinician sensitivity against the answer key (a human baseline),
- inter-clinician agreement on presence (AC1) and risk tier (AC2),
- for each judge: agreement with clinicians on presence (AC1) and tier (AC2, bootstrap CI),
- the share of judge flags (findings that match no planted error) that clinicians call real errors.
