"""Generic naming helpers for Book Pipeline."""

from __future__ import annotations

import re


def sanitize_name(name: str) -> str:
    """Normalize a user/file/task-derived name into a stable local identifier."""
    name = name.strip()
    name = re.sub(r"\.pdf$", "", name, flags=re.IGNORECASE)
    name = re.sub(r"\.md$", "", name, flags=re.IGNORECASE)
    name = re.sub(r"^MinerU_markdown_", "", name, flags=re.IGNORECASE)
    name = re.sub(r"[_-]\d{10,}$", "", name)
    name = name.replace(" ", "_")
    name = re.sub(r"[^A-Za-z0-9._=-]+", "_", name)
    name = re.sub(r"_+", "_", name).strip("._- ")
    return name or "unnamed_chunk"


def natural_key(value: str):
    """Return a natural-sort key compatible with the legacy helper."""
    return [int(token) if token.isdigit() else token.lower() for token in re.split(r"(\d+)", str(value))]
