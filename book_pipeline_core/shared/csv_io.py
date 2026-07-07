"""CSV IO helpers for Book Pipeline.

The field-preserving behavior mirrors the legacy book_pipeline.py helpers.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    """Write dictionaries to CSV using an explicit field order."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def read_csv(path: Path) -> list[dict]:
    """Read a UTF-8-sig CSV into dictionaries; missing files return an empty list."""
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv_preserve_fields(
    path: Path,
    rows: list[dict],
    preferred_fields: list[str] | None = None,
) -> None:
    """Write CSV preserving preferred fields first, then row-discovered fields."""
    fields: list[str] = []
    for field in preferred_fields or []:
        if field not in fields:
            fields.append(field)
    for row in rows:
        for field in row.keys():
            if field not in fields:
                fields.append(field)
    write_csv(path, rows, fields)
