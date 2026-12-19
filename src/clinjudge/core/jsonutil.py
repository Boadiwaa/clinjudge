"""Getting validated JSON out of an LLM judge: one call, one retry, then a recorded parse failure."""
from __future__ import annotations

import json
import re
from typing import Any

from pydantic import BaseModel, ValidationError

from .llm import LLM

RETRY_MSG = "\n\nYour previous reply was not valid JSON matching the schema ({err}). Reply with ONLY the JSON object."


def extract_json(text: str) -> dict:
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fence:
        text = fence.group(1)
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < 0:
        raise ValueError("no JSON object found")
    return json.loads(text[start : end + 1])


def call_validated(llm: LLM, system: str, user: str, model_cls: type[BaseModel] | None,
                   schema: dict | None) -> tuple[Any, str | None, str | None]:
    """Returns (parsed output or None, raw text, error). error is None, "dry_run" or "parse_failure: ..."."""
    raw = llm.complete(system, user, schema=schema)
    if raw is None:
        return None, None, "dry_run"
    try:
        data = extract_json(raw)
        return (model_cls.model_validate(data) if model_cls else data), raw, None
    except (ValueError, ValidationError) as e:
        raw2 = llm.complete(system, user + RETRY_MSG.format(err=str(e)[:200]), schema=schema)
        try:
            data = extract_json(raw2 or "")
            return (model_cls.model_validate(data) if model_cls else data), raw2, None
        except (ValueError, ValidationError) as e2:
            return None, raw2, f"parse_failure: {str(e2)[:200]}"
