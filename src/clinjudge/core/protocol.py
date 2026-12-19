"""A study's protocol as one Markdown document, generated from its code and data so it never drifts."""
from __future__ import annotations

from typing import Any

from .study import Study


def markdown(study: Study, items: list[Any]) -> str:
    md = [f"# {study.title}: protocol", ""]
    for title, body in study.protocol_sections(items):
        md += [f"## {title}", "", body, ""]
    prompts = study.judge_prompts()
    if prompts:
        md += ["## Appendix: judge prompts", ""]
        for j, parts in prompts.items():
            for label, text in parts:
                md += [f"### {j} · {label}", "", "```text", text, "```", ""]
    return "\n".join(md)
