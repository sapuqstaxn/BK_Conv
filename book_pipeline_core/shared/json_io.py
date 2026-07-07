"""JSON IO helpers for Book Pipeline."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .text_io import read_text_safely


def read_json_safely(path: Path, default: Any = None) -> Any:
    """Read JSON, returning default for missing or invalid files."""
    if not path.exists():
        return default
    try:
        return json.loads(read_text_safely(path))
    except Exception:
        return default


def write_json_safely(path: Path, data: Any) -> None:
    """Write stable, pretty UTF-8 JSON and create parent directories."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
