"""Finding studies by id.

Built-in studies are listed here by import path (so the core never imports a study module directly).
Other packages can add studies through the `clinjudge.studies` entry-point group, for example in their
pyproject.toml:

    [project.entry-points."clinjudge.studies"]
    discharge_letters = "my_package.study:STUDY"
"""
from __future__ import annotations

import importlib
from functools import cache
from importlib.metadata import entry_points

from .study import Study

BUILTIN = {
    "clinical_notes": "clinjudge.studies.clinical_notes.study:STUDY",
    "lab_explanations": "clinjudge.studies.lab_explanations.study:STUDY",
    "example": "clinjudge.studies.example.study:STUDY",
}
DEFAULT = "clinical_notes"


def _load(target: str) -> Study:
    module, _, attr = target.partition(":")
    study = getattr(importlib.import_module(module), attr)
    if not isinstance(study, Study):
        raise TypeError(f"{target} is not a clinjudge Study")
    return study


@cache
def available() -> dict[str, str]:
    found = dict(BUILTIN)
    for ep in entry_points(group="clinjudge.studies"):
        found.setdefault(ep.name, ep.value)
    return found


def get(study_id: str) -> Study:
    try:
        return _load(available()[study_id])
    except KeyError:
        raise KeyError(f"unknown study {study_id!r}; available: {', '.join(available())}") from None
