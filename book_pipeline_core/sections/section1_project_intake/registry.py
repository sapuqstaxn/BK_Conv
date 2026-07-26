"""Workspace project-registry compatibility repository."""

from __future__ import annotations

import csv
import time
from pathlib import Path
from typing import Callable, Iterable, Mapping, Sequence

from .contracts import PROJECT_REGISTRY_FIELDS

RegistryRow = dict[str, str]
ReadRows = Callable[[Path], list[dict]]
WriteRows = Callable[[Path, list[dict], list[str]], None]
ReadRegistry = Callable[[Path], list[dict]]
WriteRegistry = Callable[[Path, list[dict]], None]
RegistryPathResolver = Callable[[Path], Path]
Clock = Callable[[], str]


def _read_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


def _write_rows(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def workspace_projects_csv(workspace: Path) -> Path:
    """Return the compatibility registry location."""

    return workspace / "projects.csv"


def read_project_registry(
    workspace: Path,
    *,
    read_rows: ReadRows = _read_rows,
    resolve_registry_path: RegistryPathResolver = workspace_projects_csv,
) -> list[dict]:
    """Read the workspace registry through an injectable path seam."""

    return read_rows(resolve_registry_path(workspace))


def write_project_registry(
    workspace: Path,
    rows: list[dict],
    *,
    write_rows: WriteRows = _write_rows,
    fieldnames: Sequence[str] = PROJECT_REGISTRY_FIELDS,
    resolve_registry_path: RegistryPathResolver = workspace_projects_csv,
) -> None:
    """Rewrite the registry through injectable path and storage seams."""

    write_rows(resolve_registry_path(workspace), rows, list(fieldnames))


def next_project_id(
    workspace: Path,
    *,
    read_registry: ReadRegistry | None = None,
) -> str:
    """Allocate the first unused legacy workspace id, b001, b002, and so on."""

    reader = read_registry or read_project_registry
    rows = reader(workspace)
    existing = {str(row.get("project_id", "")).strip() for row in rows}
    projects_root = workspace / "projects"
    project_dirs = projects_root.glob("b[0-9][0-9][0-9]") if projects_root.exists() else []
    for project_dir in project_dirs:
        existing.add(project_dir.name)

    index = 1
    while True:
        candidate = f"b{index:03d}"
        if candidate not in existing:
            return candidate
        index += 1


def upsert_project_registry(
    workspace: Path,
    row: Mapping[str, object],
    *,
    read_registry: ReadRegistry | None = None,
    write_registry: WriteRegistry | None = None,
    fieldnames: Sequence[str] = PROJECT_REGISTRY_FIELDS,
) -> None:
    """Replace the first matching project_id row or append a fixed-schema row."""

    reader = read_registry or read_project_registry
    writer = write_registry or write_project_registry
    rows = reader(workspace)
    key = str(row.get("project_id", "")).strip()
    fixed_row = {field: row.get(field, "") for field in fieldnames}

    replaced = False
    for index, old in enumerate(rows):
        if key and old.get("project_id") == key:
            rows[index] = {
                field: fixed_row.get(field, old.get(field, ""))
                for field in fieldnames
            }
            replaced = True
            break

    if not replaced:
        rows.append(fixed_row)
    writer(workspace, rows)


def _current_timestamp() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def project_registry_row(
    *,
    project: Path,
    workspace: Path,
    project_id: str,
    short_name: str,
    display_title: str,
    status: str = "active",
    last_stage: str = "created",
    notes: str = "",
    clock: Clock = _current_timestamp,
) -> RegistryRow:
    """Build one compatibility registry row."""

    try:
        project_dir = project.resolve().relative_to(workspace.resolve()).as_posix()
    except Exception:
        project_dir = str(project)

    return {
        "project_id": project_id,
        "short_name": short_name,
        "display_title": display_title,
        "project_dir": project_dir,
        "status": status,
        "created_at": clock(),
        "last_stage": last_stage,
        "notes": notes,
    }
