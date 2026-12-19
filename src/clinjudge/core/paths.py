"""Where data lives. Code never assumes its own location beyond the default below.

The data root is `$CLINJUDGE_DATA` if set; otherwise the repository's `data/` folder when running from a
checkout; otherwise `./data`. Each study keeps its files in `<data root>/<study id>/`, and LLM responses
are cached in `<data root>/cache/`.
"""
from __future__ import annotations

import os
from pathlib import Path


def data_root() -> Path:
    env = os.environ.get("CLINJUDGE_DATA")
    if env:
        return Path(env)
    repo = Path(__file__).resolve().parents[3] / "data"  # src/clinjudge/core/paths.py -> <repo>/data
    return repo if repo.is_dir() else Path.cwd() / "data"


def cache_dir() -> Path:
    return Path(os.environ.get("CLINJUDGE_CACHE") or data_root() / "cache")
