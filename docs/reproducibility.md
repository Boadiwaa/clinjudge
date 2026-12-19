# Reproducibility

| What | How it is pinned |
| --- | --- |
| Items and answer keys | JSON in `data/<study>/`, under version control; `clinjudge validate` checks every planted error applies exactly once |
| LLM prompts | Frozen before a scored run; a 12-character hash of each judge's prompt parts goes into `metrics.json` |
| LLM calls | Temperature 0, fixed seed, schema-constrained JSON on local servers, one retry on invalid JSON, then a recorded parse failure (counted as a miss) |
| LLM responses | Cached by a hash of (model, prompts, temperature, schema) in `<data root>/cache/`; re-runs cost nothing. A hard cap on calls survives restarts |
| Which model | Outputs are filed per model (`<judge>_<model>/`); the local client refuses to run if the server is serving a different model alias |
| Deterministic judges from other tools | Run unchanged (the Decode My Labs checks run through a Node bridge, not a Python rewrite); their raw answers are saved with each finding |
| Statistics | Seeded bootstrap; tests cross-check against `irrCAC` |
| Published results | `tests/golden/clinical_notes_v1/` holds the published clinical-notes results; `tests/test_golden.py` rebuilds them from the cached judge outputs and fails if any number changes. CI also runs it against the latest numpy and scipy |

To rebuild everything for a study from saved judge outputs:

```bash
clinjudge validate --study <study>
clinjudge score --study <study>
clinjudge protocol --study <study> -o protocol.md
```
