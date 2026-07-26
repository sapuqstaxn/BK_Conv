"""Section 1 compatibility application services."""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Mapping, Sequence

from .contracts import DEFAULT_PROJECT_FOLDERS, MANIFEST_FIELD_ORDER
from .identity import derive_minimal_identity
from .layout import ensure_project_structure
from .manifest import update_manifest_fields

NameSanitizer = Callable[[str], str]
ReadText = Callable[[Path], str]
WriteText = Callable[[Path, str], None]
EnsureStructure = Callable[[Path], None]
UpdateManifest = Callable[..., dict[str, str]]


def ensure_minimal_manifest(
    project: Path,
    *,
    book_id: str | None = None,
    source_pdf: str = "",
    project_id: str | None = None,
    short_name: str | None = None,
    display_title: str | None = None,
    original_pdf_name: str = "",
    overwrite: bool = False,
    sanitize: NameSanitizer,
    folders: Sequence[str] = DEFAULT_PROJECT_FOLDERS,
    read_text: ReadText | None = None,
    write_text: WriteText | None = None,
    field_order: Sequence[str] = MANIFEST_FIELD_ORDER,
    ensure_structure: EnsureStructure | None = None,
    update_manifest: UpdateManifest | None = None,
) -> dict[str, str]:
    """Compose layout and manifest seams inside the reusable Section 1 service."""

    if ensure_structure is None:
        ensure_project_structure(project, folders=folders)
    else:
        ensure_structure(project)

    identity = derive_minimal_identity(
        project_name=project.name,
        book_id=book_id,
        project_id=project_id,
        short_name=short_name,
        display_title=display_title,
        sanitize=sanitize,
    )
    updates: Mapping[str, object] = {
        "schema_version": "2",
        "project_id": identity.project_id,
        "book_id": identity.book_id,
        "short_name": identity.short_name,
        "display_title": identity.display_title,
        "source_pdf": source_pdf,
        "original_pdf_name": original_pdf_name,
    }

    if update_manifest is not None:
        return update_manifest(
            project,
            updates,
            overwrite=overwrite,
        )

    kwargs: dict[str, object] = {
        "overwrite": overwrite,
        "sanitize": sanitize,
        "field_order": field_order,
    }
    if read_text is not None:
        kwargs["read_text"] = read_text
    if write_text is not None:
        kwargs["write_text"] = write_text

    return update_manifest_fields(
        project,
        updates,
        **kwargs,
    )
