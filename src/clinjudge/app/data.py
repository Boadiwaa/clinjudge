"""Read-only data for the app, per study: items, output variants, answer key and (if present) results.

The app never calls an LLM. Results are only treated as headline-ready when metrics.json says
status == "complete"; a partial run is shown as pending on the Overview.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

from ..core import registry
from ..core.study import Study
from ..core.variants import Span, sentences


@dataclass
class AppData:
    study: Study
    items: list[Any]
    outputs: dict[str, dict[str, str]]  # variant_id -> part -> text
    summary: dict
    metrics: dict | None = None
    matches: dict = field(default_factory=dict)
    flags: list = field(default_factory=list)
    agreement: dict | None = None

    @property
    def status(self) -> str:
        return (self.metrics or {}).get("status", "pending")

    @property
    def complete(self) -> bool:
        return self.status == "complete"

    @property
    def has_any_results(self) -> bool:
        return bool(self.metrics and self.metrics.get("per_judge"))

    @property
    def all_reviewed(self) -> bool:
        return self.summary["all_reviewed"]

    @property
    def judges(self) -> dict[str, str]:
        return self.study.judge_labels

    def item(self, item_id: str) -> Any:
        return next(c for c in self.items if c.item_id == item_id)

    def variant(self, variant_id: str) -> tuple[Any, Any]:
        it = self.item(variant_id.rsplit("_", 1)[0])
        return it, next(v for v in it.variants if v.variant_id == variant_id)

    def mutation(self, error_id: str) -> tuple[Any, Any, Any]:
        it, v = self.variant(error_id.rsplit("_", 1)[0])
        return it, v, next(m for m in v.mutations if m.error_id == error_id)

    def verdict(self, judge: str, error_id: str) -> dict | None:
        """Matcher result for one judge and planted error, or None if that output was not judged."""
        return self.matches.get(judge, {}).get(error_id)

    def flags_for(self, judge: str, variant_id: str) -> list[dict]:
        return [f for f in self.flags if f["judge"] == judge and f["variant_id"] == variant_id]

    def spans(self, variant_id: str, part: str) -> list[Span]:
        """Locate each planted error inside one part of a variant."""
        it, _ = self.variant(variant_id)
        return self.study.spans(it, variant_id, part, self.outputs[variant_id][part])


def _load_json(study: Study, name: str):
    p = study.results_dir / name
    return json.loads(p.read_text()) if p.exists() else None


@lru_cache(maxsize=None)
def load(study_id: str = registry.DEFAULT) -> AppData:
    study = registry.get(study_id)
    items = study.load_items()
    outputs: dict[str, dict[str, str]] = {}
    for it in items:
        outputs.update(study.outputs(it))
    d = AppData(study=study, items=items, outputs=outputs, summary=study.answer_key_summary(items))
    try:
        d.metrics = _load_json(study, "metrics.json")
        d.matches = _load_json(study, "matches.json") or {}
        d.flags = _load_json(study, "flags.json") or []
        d.agreement = _load_json(study, "agreement.json")
    except (json.JSONDecodeError, OSError):
        d.metrics, d.matches, d.flags, d.agreement = None, {}, [], None  # never show a stack trace; fall back to pending
    return d


def studies_with_data() -> list[str]:
    """Studies offered in the app (show_in_app) that have items, in registry order."""
    out = []
    for sid in registry.available():
        try:
            st = registry.get(sid)
            if st.show_in_app and st.load_items():
                out.append(sid)
        except (ImportError, OSError, ValueError):
            continue
    return out


__all__ = ["AppData", "Span", "load", "sentences", "studies_with_data"]
