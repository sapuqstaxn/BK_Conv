"""Pure Section 3 identity matching helpers.

This module compares names/rows only. It does not read/write project files and
does not treat CSV as identity authority.

Legacy handle: S3-LH-001. upload_manifest.csv remains a compatibility surface
until Section 3 partition-plan authority is fully adopted.
"""

from __future__ import annotations

from pathlib import Path

from book_pipeline_core.shared.naming import sanitize_name

from .legacy_dialects import (
    extract_page_range,
    extract_quality_from_text,
    extract_upload_index,
    return_identity_candidate_names,
    upload_manifest_aliases,
)


def to_int_or_none(value) -> int | None:
    """Return int-like values or None."""
    try:
        text = str(value).strip()
        if not text:
            return None
        return int(float(text))
    except Exception:
        return None


def normalized_quality(value: str) -> str:
    """Normalize legacy quality fields."""
    return str(value or "").strip().lower()


def upload_row_primary_name(row: dict) -> str:
    """Return the primary legacy upload row identity name."""
    return sanitize_name(row.get("chunk_id", "") or row.get("expected_pdf_name", "") or row.get("unit_id", ""))


def upload_row_page_range(row: dict) -> tuple[int, int] | None:
    """Return old upload row PDF page range."""
    start = to_int_or_none(row.get("pdf_start", ""))
    end = to_int_or_none(row.get("pdf_end", ""))
    if start is None or end is None or start > end:
        return None
    return start, end


def identity_row_page_range(row: dict) -> tuple[int, int] | None:
    """Return return-identity row page range."""
    start = to_int_or_none(row.get("page_start", ""))
    end = to_int_or_none(row.get("page_end", ""))
    if start is None or end is None or start > end:
        return None
    return start, end


def upload_row_candidate_names(row: dict) -> list[str]:
    """Return compact candidate names from an upload row."""
    return [
        str(row.get("chunk_id", "")),
        str(row.get("expected_pdf_name", "")),
        str(row.get("unit_id", "")),
        str(row.get("title", "")),
        upload_row_primary_name(row),
    ]


def identity_row_candidate_names(row: dict) -> list[str]:
    """Return compact candidate names from a return identity row."""
    return [
        str(row.get("upload_name", "")),
        str(row.get("return_name", "")),
        str(row.get("return_container", "")),
        str(row.get("inner_name", "")),
        str(row.get("source_path", "")),
        str(row.get("working_name", "")),
        str(row.get("normalized_name", "")),
        str(row.get("return_id", "")),
    ]


def score_identity_against_upload(identity_row: dict, upload_row: dict) -> tuple[int, str]:
    """Score a return identity row against an upload row."""
    aliases = return_identity_candidate_names(*identity_row_candidate_names(identity_row))
    upload_aliases = return_identity_candidate_names(*upload_row_candidate_names(upload_row))
    score = 0
    reasons: list[str] = []
    if aliases & upload_aliases:
        score += 800
        reasons.append("alias")
    identity_upload_index = to_int_or_none(identity_row.get("upload_index", ""))
    upload_index = to_int_or_none(upload_row.get("upload_index", ""))
    if identity_upload_index is not None and upload_index is not None and identity_upload_index == upload_index:
        score += 500
        reasons.append("upload_index")
    identity_range = identity_row_page_range(identity_row)
    upload_range = upload_row_page_range(upload_row)
    if identity_range is not None and upload_range is not None:
        if identity_range == upload_range:
            score += 450
            reasons.append("page_range_exact")
        elif identity_range[0] == upload_range[0]:
            score += 150
            reasons.append("page_start")
    identity_quality = normalized_quality(identity_row.get("quality", ""))
    upload_quality = normalized_quality(upload_row.get("quality", ""))
    if identity_quality and upload_quality and identity_quality == upload_quality:
        score += 80
        reasons.append("quality")
    identity_unit = sanitize_name(identity_row.get("unit_id", "")).lower()
    upload_unit = sanitize_name(upload_row.get("unit_id", "")).lower()
    if identity_unit and upload_unit and (identity_unit == upload_unit or identity_unit in upload_unit or upload_unit in identity_unit):
        score += 120
        reasons.append("unit_id")
    return score, "+".join(reasons) if reasons else "no_match"


def best_upload_manifest_match_for_text(
    rows: list[dict],
    *,
    chunk_name: str,
    md_name: str = "",
    parent_name: str = "",
) -> tuple[int | None, int, str]:
    """Return best legacy upload manifest match for text-derived names."""
    if not rows:
        return None, 0, "no_upload_manifest"
    text = " ".join([chunk_name, md_name, parent_name])
    aliases = return_identity_candidate_names(chunk_name, md_name, parent_name)
    page_range = extract_page_range(text)
    upload_index = extract_upload_index(text)
    best: tuple[int | None, int, str] = (None, 0, "no_match")
    for idx, row in enumerate(rows):
        score = 0
        reasons: list[str] = []
        row_aliases = upload_manifest_aliases(row)
        if aliases & row_aliases:
            score += 400
            reasons.append("alias")
        row_upload_index = to_int_or_none(row.get("upload_index", ""))
        if upload_index is not None and row_upload_index is not None and upload_index == row_upload_index:
            score += 500
            reasons.append("upload_index")
        row_range = upload_row_page_range(row)
        if page_range is not None and row_range is not None:
            if row_range == page_range:
                score += 350
                reasons.append("page_range_exact")
            elif row_range[0] == page_range[0]:
                score += 160
                reasons.append("page_start")
        expected = sanitize_name(row.get("expected_pdf_name", ""))
        if expected and any(expected.startswith(alias[:20]) or alias.startswith(expected[:20]) for alias in aliases if len(alias) >= 20):
            score += 120
            reasons.append("prefix")
        if score > best[1]:
            best = (idx, score, "+".join(reasons) if reasons else "score")
    return best


def best_upload_manifest_match_from_names_for_rows(rows: list[dict], names: list[str]) -> tuple[int | None, int, str, set[str]]:
    """Return best legacy upload manifest match from multiple candidate names."""
    candidates = return_identity_candidate_names(*names)
    if not rows:
        return None, 0, "no_upload_manifest", candidates
    text = " ".join(sorted(candidates))
    page_range = extract_page_range(text)
    upload_index = extract_upload_index(text)
    quality = extract_quality_from_text(text)
    best: tuple[int | None, int, str, set[str]] = (None, 0, "no_match", candidates)
    for idx, row in enumerate(rows):
        score = 0
        reasons: list[str] = []
        row_aliases = upload_manifest_aliases(row)
        if candidates & row_aliases:
            score += 700
            reasons.append("alias")
        row_upload_index = to_int_or_none(row.get("upload_index", ""))
        if upload_index is not None and row_upload_index is not None and upload_index == row_upload_index:
            score += 500
            reasons.append("upload_index")
        row_range = upload_row_page_range(row)
        if page_range is not None and row_range is not None:
            if row_range == page_range:
                score += 450
                reasons.append("page_range_exact")
            elif row_range[0] == page_range[0]:
                score += 150
                reasons.append("page_start")
        row_quality = str(row.get("quality", "")).strip().lower()
        if quality and row_quality and quality == row_quality:
            score += 80
            reasons.append("quality")
        unit_id = sanitize_name(row.get("unit_id", ""))
        if unit_id and any(unit_id in candidate for candidate in candidates):
            score += 200
            reasons.append("unit_id")
        if score > best[1]:
            best = (idx, score, "+".join(reasons) if reasons else "score", candidates)
    return best


def best_upload_manifest_match(rows: list[dict], chunk_name: str, md_path: Path | str) -> tuple[int | None, int, str]:
    """Compatibility-friendly pure matcher using a Markdown path/name."""
    path = Path(str(md_path))
    return best_upload_manifest_match_for_text(
        rows,
        chunk_name=chunk_name,
        md_name=path.name,
        parent_name=path.parent.name,
    )


def best_upload_manifest_match_from_names(rows: list[dict], names: list[str]) -> tuple[int | None, int, str, set[str]]:
    """Compatibility-friendly pure matcher using candidate names."""
    return best_upload_manifest_match_from_names_for_rows(rows, names)
