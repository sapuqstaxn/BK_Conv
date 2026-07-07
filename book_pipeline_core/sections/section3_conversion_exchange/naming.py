"""Section 3 nomenclature contracts.

Architecture.3 defines naming parsers/formatters only. It does not rename any
existing project files. Legacy names remain accepted aliases.
"""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any

from book_pipeline_core.shared.naming import sanitize_name

from .lanes import ConversionLane
from .models import FileNomenclature, NomenclatureCheck, PageRange


PAGE_RANGE_HANDLE_RE = re.compile(r"(?<![A-Za-z0-9])p(?P<start>\d{4})-p(?P<end>\d{4})(?!\d)")
REVISION_RE = re.compile(r"^r\d{2,}$", re.IGNORECASE)
KNOWN_PROJECT_ROLE_PREFIXES = (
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



def normalize_project_id(value: str) -> str:
    """Normalize a project id for canonical filenames."""
    return sanitize_name(str(value or "")).lower()


def normalize_object_kind(value: str) -> str:
    """Normalize an object/file kind for canonical filenames."""
    return sanitize_name(str(value or "object")).lower()


def normalize_revision(value: str = "r01") -> str:
    """Normalize revision labels such as r01/r02."""
    text = str(value or "r01").strip().lower()
    if not REVISION_RE.fullmatch(text):
        text = "r01"
    return text


def format_page_range_handle(page_range: PageRange | tuple[int, int]) -> str:
    """Return the canonical p0001-p0040 page range handle."""
    if isinstance(page_range, PageRange):
        return page_range.handle
    return PageRange(int(page_range[0]), int(page_range[1])).handle


def parse_page_range_handle(text: str) -> PageRange | None:
    """Extract the first p0001-p0040 handle from text."""
    match = PAGE_RANGE_HANDLE_RE.search(str(text or ""))
    if not match:
        return None
    start = int(match.group("start"))
    end = int(match.group("end"))
    try:
        return PageRange(start, end)
    except ValueError:
        return None


def strip_known_suffix(name: str) -> tuple[str, str]:
    """Return stem and suffix while preserving folder-name support."""
    path = Path(str(name or ""))
    suffix = path.suffix
    stem = path.name[:-len(suffix)] if suffix else path.name
    return stem, suffix


def format_project_scoped_dir(role_prefix: str, project_id: str) -> str:
    """Format a project-scoped directory name such as 01_plan_qedcalc."""
    role = sanitize_name(str(role_prefix or "role")).lower()
    return f"{role}_{normalize_project_id(project_id)}"


def parse_project_scoped_dir(name: str) -> dict[str, str]:
    """Parse project-scoped directory names such as 01_plan_qedcalc."""
    text = str(name or "").strip().strip("/\\")
    base = Path(text).name
    for role_prefix in sorted(KNOWN_PROJECT_ROLE_PREFIXES, key=len, reverse=True):
        marker = role_prefix + "_"
        if base.startswith(marker) and len(base) > len(marker):
            return {"status": "ok", "role_prefix": role_prefix, "project_id": base[len(marker):]}
    return {"status": "unrecognized", "role_prefix": "", "project_id": ""}


def format_project_scoped_filename(project_id: str, descriptor: str, extension: str = "") -> str:
    """Format a project-scoped filename such as qedcalc__nomenclature.md.

    Double underscore is used so project ids may safely contain single
    underscores without making parsing ambiguous.
    """
    ext = str(extension or "")
    if ext and not ext.startswith("."):
        ext = "." + ext
    return f"{normalize_project_id(project_id)}__{sanitize_name(str(descriptor or 'file')).lower()}{ext}"


def parse_project_scoped_filename(name: str) -> dict[str, str]:
    """Parse project-scoped filenames such as qedcalc__nomenclature.md."""
    stem, suffix = strip_known_suffix(name)
    if "__" in stem:
        project_id, descriptor = stem.split("__", 1)
        status = "ok"
    elif "_" in stem:
        # Legacy/loose form is accepted as ambiguous because project ids may contain underscores.
        project_id, descriptor = stem.split("_", 1)
        status = "ambiguous_legacy"
    else:
        return {"status": "unrecognized", "project_id": "", "descriptor": "", "extension": suffix}
    if not project_id or not descriptor:
        return {"status": "unrecognized", "project_id": "", "descriptor": descriptor, "extension": suffix}
    return {"status": status, "project_id": project_id, "descriptor": descriptor, "extension": suffix}


def format_canonical_conversion_stem(
    *,
    project_id: str,
    object_kind: str,
    ordinal: str,
    page_range: PageRange | tuple[int, int],
    lane: ConversionLane | str,
    revision: str = "r01",
) -> str:
    """Format canonical conversion object stem.

    Pattern:
        {project_id}__{object_kind}__{ordinal}__p0001-p0040__{lane}__r01
    """
    lane_value = str(lane.value if isinstance(lane, ConversionLane) else lane or ConversionLane.API_MANAGED)
    ordinal_value = sanitize_name(str(ordinal or "000")).lower()
    return "__".join([
        normalize_project_id(project_id),
        normalize_object_kind(object_kind),
        ordinal_value,
        format_page_range_handle(page_range),
        sanitize_name(lane_value).lower(),
        normalize_revision(revision),
    ])


def parse_canonical_conversion_stem(name: str) -> FileNomenclature | None:
    """Parse the canonical Section 3 conversion filename/folder stem."""
    stem, suffix = strip_known_suffix(name)
    parts = stem.split("__")
    if len(parts) != 6:
        return None
    project_id, object_kind, ordinal, handle, lane, revision = parts
    page_range = parse_page_range_handle(handle)
    if page_range is None:
        return None
    return FileNomenclature(
        canonical_stem=stem,
        project_id=project_id,
        object_kind=object_kind,
        ordinal=ordinal,
        page_range=page_range,
        lane=lane,
        revision=revision,
        extension=suffix,
    )


def parse_legacy_chunk_name(name: str) -> FileNomenclature | None:
    """Parse legacy chunk names such as 003__mineru_p0081-p0120__moderate.pdf."""
    stem, suffix = strip_known_suffix(name)
    parts = stem.split("__")
    if len(parts) < 3:
        return None
    ordinal = parts[0]
    page_range = parse_page_range_handle(stem)
    if page_range is None:
        return None
    quality_or_profile = parts[-1]
    return FileNomenclature(
        canonical_stem=stem,
        object_kind="chunk",
        ordinal=ordinal,
        page_range=page_range,
        lane="",
        revision="",
        extension=suffix,
        legacy_aliases=(stem, f"{stem}{suffix}" if suffix else stem, quality_or_profile),
    )


def parse_any_section3_name(name: str) -> FileNomenclature | None:
    """Parse canonical names first, then accepted legacy Section 3 chunk names."""
    return parse_canonical_conversion_stem(name) or parse_legacy_chunk_name(name)


def build_identity_aliases(nomenclature: FileNomenclature) -> tuple[str, ...]:
    """Build compact aliases without recording deep absolute paths."""
    aliases: list[str] = [nomenclature.canonical_stem]
    if nomenclature.page_range:
        aliases.append(nomenclature.page_range.handle)
    if nomenclature.ordinal:
        aliases.append(str(nomenclature.ordinal))
    aliases.extend(nomenclature.legacy_aliases)
    out: list[str] = []
    seen: set[str] = set()
    for alias in aliases:
        alias = str(alias or "").strip()
        if alias and alias not in seen:
            seen.add(alias)
            out.append(alias)
    return tuple(out)


def check_expected_project(name: str, expected_project_id: str) -> NomenclatureCheck:
    """Detect whether a canonical/project-scoped name belongs to another project."""
    expected = normalize_project_id(expected_project_id)
    parsed = parse_canonical_conversion_stem(name)
    if parsed and parsed.project_id:
        if parsed.project_id == expected:
            return NomenclatureCheck("ok", observed_project_id=parsed.project_id, expected_project_id=expected)
        return NomenclatureCheck("wrong_project", observed_project_id=parsed.project_id, expected_project_id=expected, reason_code="CANONICAL_NAME_PROJECT_MISMATCH")

    legacy = parse_legacy_chunk_name(name)
    if legacy is not None:
        return NomenclatureCheck("missing_project", expected_project_id=expected, reason_code="LEGACY_NAME_HAS_NO_PROJECT_ID")

    dir_info = parse_project_scoped_dir(name)
    if dir_info.get("status") == "ok":
        observed = str(dir_info.get("project_id", ""))
        if observed == expected:
            return NomenclatureCheck("ok", observed_project_id=observed, expected_project_id=expected)
        return NomenclatureCheck("wrong_project", observed_project_id=observed, expected_project_id=expected, reason_code="PROJECT_SCOPED_DIR_MISMATCH")

    file_info = parse_project_scoped_filename(name)
    if file_info.get("status") in {"ok", "ambiguous_legacy"}:
        observed = str(file_info.get("project_id", ""))
        if observed == expected:
            return NomenclatureCheck("ok", observed_project_id=observed, expected_project_id=expected)
        reason = "PROJECT_SCOPED_FILE_MISMATCH" if file_info.get("status") == "ok" else "AMBIGUOUS_PROJECT_SCOPED_FILE"
        return NomenclatureCheck("wrong_project", observed_project_id=observed, expected_project_id=expected, reason_code=reason)

    return NomenclatureCheck("unrecognized", expected_project_id=expected, reason_code="UNRECOGNIZED_NOMENCLATURE")


def identity_summary(nomenclature: FileNomenclature) -> dict[str, Any]:
    """Return a compact, CSV-friendly identity summary if a report needs it."""
    return {
        "canonical_stem": nomenclature.canonical_stem,
        "project_id": nomenclature.project_id,
        "object_kind": nomenclature.object_kind,
        "ordinal": nomenclature.ordinal,
        "page_range_handle": nomenclature.page_range.handle if nomenclature.page_range else "",
        "lane": str(nomenclature.lane or ""),
        "revision": nomenclature.revision,
        "extension": nomenclature.extension,
        "aliases": ";".join(build_identity_aliases(nomenclature)),
    }
