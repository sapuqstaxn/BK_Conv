"""Path helpers for Book Pipeline."""

from __future__ import annotations

from pathlib import Path


def rel_to_project(project: Path, path: Path) -> str:
    """Return a project-relative POSIX path when possible."""
    try:
        return path.resolve().relative_to(project.resolve()).as_posix()
    except Exception:
        return path.as_posix()


def path_is_inside(path: Path, root: Path) -> bool:
    """Return True when path resolves under root."""
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except Exception:
        return False
