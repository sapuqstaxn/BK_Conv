"""Pure identity derivation for Section 1 compatibility paths."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

NameSanitizer = Callable[[str], str]


@dataclass(frozen=True)
class ProjectIdentity:
    """Bootstrap identity values persisted by Section 1."""

    project_id: str
    book_id: str
    short_name: str
    display_title: str


def derive_minimal_identity(
    *,
    project_name: str,
    book_id: str | None,
    project_id: str | None,
    short_name: str | None,
    display_title: str | None,
    sanitize: NameSanitizer,
) -> ProjectIdentity:
    """Preserve the identity fallback chain used by ensure_minimal_manifest."""

    resolved_book_id = sanitize(book_id or short_name or project_name).lower()
    resolved_short_name = sanitize(short_name or resolved_book_id).lower()
    resolved_project_id = sanitize(project_id or resolved_book_id).lower()
    resolved_display_title = display_title or resolved_short_name
    return ProjectIdentity(
        project_id=resolved_project_id,
        book_id=resolved_book_id,
        short_name=resolved_short_name,
        display_title=resolved_display_title,
    )


def derive_legacy_init_identity(
    *,
    project_name: str,
    pdf_arg: str | None,
    book_id: str | None,
    project_id: str | None,
    short_name: str | None,
    display_title: str | None,
    sanitize: NameSanitizer,
) -> ProjectIdentity:
    """Preserve the legacy init command's distinct identity defaults."""

    pdf_stem = Path(pdf_arg).stem if pdf_arg else ""
    identity_source = book_id or short_name or (
        pdf_stem if pdf_arg else project_name
    )
    resolved_book_id = sanitize(identity_source).lower()
    resolved_project_id = sanitize(project_id or resolved_book_id).lower()
    resolved_short_name = sanitize(short_name or resolved_book_id).lower()
    resolved_display_title = display_title or (
        pdf_stem if pdf_arg else resolved_short_name
    )
    return ProjectIdentity(
        project_id=resolved_project_id,
        book_id=resolved_book_id,
        short_name=resolved_short_name,
        display_title=resolved_display_title,
    )
