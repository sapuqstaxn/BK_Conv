"""System-wide nomenclature helpers.

These helpers define project-scoped names without making CSV reports the
identity authority. CSVs may summarize these identities; names should carry the
basic project/role/descriptor evidence themselves.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from .naming import sanitize_name


DEFAULT_PROJECT_ROLE_PREFIXES = (
    "00_source_pdf",
    "01_plan",
    "02_upload_queue",
    "03_return_inbox",
    "04_normalized_mineru",
    "04_marked_md",
    "05_review",
    "06_assembled",
    "07_reports",
    "08_deferred_scope",
    "99_import_buffer",
)


@dataclass(frozen=True)
class ProjectScopedName:
    """Parsed project-scoped directory/file naming evidence."""

    status: Literal[
        "ok",
        "ambiguous_legacy",
        "wrong_project",
        "missing_project",
        "unrecognized",
    ]
    project_id: str = ""
    role_prefix: str = ""
    descriptor: str = ""
    extension: str = ""
    observed_project_id: str = ""
    expected_project_id: str = ""
    reason_code: str = ""


def normalize_project_id(value: str) -> str:
    """Normalize a project id for canonical cross-project filenames."""
    return sanitize_name(str(value or "")).lower()


def normalize_descriptor(value: str, default: str = "file") -> str:
    """Normalize a project-scoped filename descriptor."""
    return sanitize_name(str(value or default)).lower()


def normalize_extension(extension: str = "") -> str:
    """Normalize extension strings while accepting extension without dot."""
    ext = str(extension or "").strip()
    if ext and not ext.startswith("."):
        ext = "." + ext
    return ext.lower()


def format_project_scoped_dir(role_prefix: str, project_id: str) -> str:
    """Format a project-scoped directory name, e.g. 01_plan_qedcalc."""
    role = sanitize_name(str(role_prefix or "role")).lower()
    return f"{role}_{normalize_project_id(project_id)}"


def parse_project_scoped_dir(
    name: str,
    *,
    known_role_prefixes: tuple[str, ...] = DEFAULT_PROJECT_ROLE_PREFIXES,
) -> ProjectScopedName:
    """Parse project-scoped directory names such as 01_plan_qedcalc."""
    text = str(name or "").strip().strip("/\\")
    base = Path(text).name
    for role_prefix in sorted(known_role_prefixes, key=len, reverse=True):
        marker = role_prefix + "_"
        if base.startswith(marker) and len(base) > len(marker):
            return ProjectScopedName(
                status="ok",
                role_prefix=role_prefix,
                project_id=base[len(marker):],
            )
    return ProjectScopedName(status="unrecognized")


def format_project_scoped_filename(project_id: str, descriptor: str, extension: str = "") -> str:
    """Format a project-scoped filename such as qedcalc__nomenclature.md.

    Double underscore separates semantic fields. Single underscores may appear
    inside project ids or descriptors.
    """
    return f"{normalize_project_id(project_id)}__{normalize_descriptor(descriptor)}{normalize_extension(extension)}"


def parse_project_scoped_filename(name: str) -> ProjectScopedName:
    """Parse project-scoped filenames such as qedcalc__nomenclature.md."""
    path = Path(str(name or ""))
    suffix = path.suffix
    stem = path.name[:-len(suffix)] if suffix else path.name
    if "__" in stem:
        project_id, descriptor = stem.split("__", 1)
        status = "ok"
    elif "_" in stem:
        project_id, descriptor = stem.split("_", 1)
        status = "ambiguous_legacy"
    else:
        return ProjectScopedName(status="unrecognized", extension=suffix)
    if not project_id or not descriptor:
        return ProjectScopedName(status="unrecognized", project_id=project_id, descriptor=descriptor, extension=suffix)
    return ProjectScopedName(status=status, project_id=project_id, descriptor=descriptor, extension=suffix)


def classify_project_mismatch(expected_project_id: str, observed_name: str) -> ProjectScopedName:
    """Classify whether an observed project-scoped name belongs elsewhere."""
    expected = normalize_project_id(expected_project_id)
    dir_info = parse_project_scoped_dir(observed_name)
    if dir_info.status == "ok":
        observed = normalize_project_id(dir_info.project_id)
        if observed == expected:
            return ProjectScopedName(
                status="ok",
                project_id=observed,
                role_prefix=dir_info.role_prefix,
                observed_project_id=observed,
                expected_project_id=expected,
                reason_code="PROJECT_SCOPED_DIR_MATCH",
            )
        return ProjectScopedName(
            status="wrong_project",
            project_id=dir_info.project_id,
            role_prefix=dir_info.role_prefix,
            observed_project_id=observed,
            expected_project_id=expected,
            reason_code="PROJECT_SCOPED_DIR_MISMATCH",
        )

    file_info = parse_project_scoped_filename(observed_name)
    if file_info.status in {"ok", "ambiguous_legacy"}:
        observed = normalize_project_id(file_info.project_id)
        if observed == expected:
            return ProjectScopedName(
                status=file_info.status,
                project_id=observed,
                descriptor=file_info.descriptor,
                extension=file_info.extension,
                observed_project_id=observed,
                expected_project_id=expected,
                reason_code="PROJECT_SCOPED_FILE_MATCH" if file_info.status == "ok" else "AMBIGUOUS_PROJECT_SCOPED_FILE_MATCH",
            )
        return ProjectScopedName(
            status="wrong_project",
            project_id=file_info.project_id,
            descriptor=file_info.descriptor,
            extension=file_info.extension,
            observed_project_id=observed,
            expected_project_id=expected,
            reason_code="PROJECT_SCOPED_FILE_MISMATCH" if file_info.status == "ok" else "AMBIGUOUS_PROJECT_SCOPED_FILE",
        )
    return ProjectScopedName(
        status="unrecognized",
        expected_project_id=expected,
        reason_code="UNRECOGNIZED_PROJECT_SCOPED_NAME",
    )


def project_scoped_name_to_dict(value: ProjectScopedName) -> dict[str, str]:
    """Return a compact report row without full-path mediation."""
    return {
        "status": value.status,
        "project_id": value.project_id,
        "role_prefix": value.role_prefix,
        "descriptor": value.descriptor,
        "extension": value.extension,
        "observed_project_id": value.observed_project_id,
        "expected_project_id": value.expected_project_id,
        "reason_code": value.reason_code,
    }
