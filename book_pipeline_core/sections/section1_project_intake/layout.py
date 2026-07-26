"""Initial project-layout materialization."""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

from .contracts import DEFAULT_PROJECT_FOLDERS


def ensure_project_structure(
    project: Path,
    *,
    folders: Sequence[str] = DEFAULT_PROJECT_FOLDERS,
) -> None:
    """Create the shared project skeleton without claiming downstream ownership."""

    project.mkdir(parents=True, exist_ok=True)
    for folder in folders:
        (project / folder).mkdir(parents=True, exist_ok=True)
