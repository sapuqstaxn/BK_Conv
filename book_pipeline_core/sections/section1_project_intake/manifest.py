"""Flat manifest compatibility reader and writer."""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Mapping, Sequence

from .contracts import MANIFEST_FIELD_ORDER, MANIFEST_SCHEMA_VERSION

NameSanitizer = Callable[[str], str]
ReadText = Callable[[Path], str]
WriteText = Callable[[Path, str], None]
ManifestPathResolver = Callable[[Path], Path]
DefaultManifestBuilder = Callable[[Path, str | None], Mapping[str, object]]
ManifestReader = Callable[[Path], Mapping[str, str]]
ManifestWriter = Callable[[Path, Mapping[str, object]], None]


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def manifest_path(project: Path) -> Path:
    """Return the stable compatibility manifest path."""

    return project / "01_plan" / "book_manifest.yaml"


def default_manifest_data(
    project: Path,
    book_id: str | None = None,
    *,
    sanitize: NameSanitizer,
) -> dict[str, str]:
    """Build the schema-2 defaults retained from the monolith."""

    safe = sanitize(book_id or project.name).lower()
    return {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "project_id": safe,
        "book_id": safe,
        "short_name": safe,
        "display_title": safe,
        "source_pdf": "",
        "original_pdf_name": "",
        "default_quality": "moderate",
        "noisy_max_pages": "20",
        "moderate_max_pages": "40",
        "pristine_max_pages": "200",
        "batch_size": "20",
        "upload_method_default": "manual",
    }


def parse_simple_manifest(
    project: Path,
    *,
    read_text: ReadText = _read_text,
    resolve_manifest_path: ManifestPathResolver = manifest_path,
) -> dict[str, str]:
    """Parse the flat manifest through injectable path and text seams."""

    path = resolve_manifest_path(project)
    data: dict[str, str] = {}
    if not path.exists():
        return data

    for line in read_text(path).splitlines():
        if ":" not in line or line.strip().startswith("#"):
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        data[key] = value
    return data


def write_manifest_data(
    project: Path,
    data: Mapping[str, object],
    *,
    write_text: WriteText = _write_text,
    field_order: Sequence[str] = MANIFEST_FIELD_ORDER,
    resolve_manifest_path: ManifestPathResolver = manifest_path,
) -> None:
    """Write manifest data through injectable path and text seams."""

    lines = [
        "# Book conversion manifest",
        "# Display names stay here; physical paths should remain short.",
    ]
    used: set[str] = set()

    for key in field_order:
        if key in data:
            lines.append(f"{key}: {data.get(key, '')}")
            used.add(key)

    for key in sorted(key for key in data if key not in used):
        lines.append(f"{key}: {data.get(key, '')}")

    write_text(
        resolve_manifest_path(project),
        "\n".join(lines).rstrip() + "\n",
    )


def update_manifest_fields(
    project: Path,
    updates: Mapping[str, object],
    *,
    overwrite: bool = False,
    sanitize: NameSanitizer,
    read_text: ReadText = _read_text,
    write_text: WriteText = _write_text,
    field_order: Sequence[str] = MANIFEST_FIELD_ORDER,
    resolve_manifest_path: ManifestPathResolver = manifest_path,
    build_default_manifest: DefaultManifestBuilder | None = None,
    read_manifest: ManifestReader | None = None,
    persist_manifest: ManifestWriter | None = None,
) -> dict[str, str]:
    """Compose manifest collaborators without bypassing application seams."""

    path = resolve_manifest_path(project)
    book_id_value = updates.get("book_id")
    book_id = None if book_id_value is None else str(book_id_value)

    if build_default_manifest is None:
        data = default_manifest_data(
            project,
            book_id,
            sanitize=sanitize,
        )
    else:
        data = {
            str(key): str(value)
            for key, value in build_default_manifest(project, book_id).items()
        }

    if path.exists():
        existing = (
            parse_simple_manifest(
                project,
                read_text=read_text,
                resolve_manifest_path=resolve_manifest_path,
            )
            if read_manifest is None
            else dict(read_manifest(project))
        )
        data.update(existing)

    changed = not path.exists()
    for key, value in updates.items():
        if value is None:
            continue
        text_value = str(value)
        if overwrite or not data.get(key):
            if data.get(key) != text_value:
                data[key] = text_value
                changed = True

    if not data.get("schema_version"):
        data["schema_version"] = MANIFEST_SCHEMA_VERSION
        changed = True

    if changed:
        if persist_manifest is None:
            write_manifest_data(
                project,
                data,
                write_text=write_text,
                field_order=field_order,
                resolve_manifest_path=resolve_manifest_path,
            )
        else:
            persist_manifest(project, data)
    return data
