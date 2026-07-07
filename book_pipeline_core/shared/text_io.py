"""Text file IO helpers for Book Pipeline.

These helpers are intentionally dependency-light so any section can import them
without pulling in CLI, UI, or section behavior.
"""

from __future__ import annotations

from pathlib import Path


def read_text_safely(path: Path) -> str:
    """Read text with the legacy fallback order used by the monolith."""
    for encoding in ("utf-8", "utf-8-sig", "cp1252"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return path.read_text(encoding="utf-8", errors="replace")


def write_text_safely(path: Path, text: str) -> None:
    """Write UTF-8 text and create parent directories."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
