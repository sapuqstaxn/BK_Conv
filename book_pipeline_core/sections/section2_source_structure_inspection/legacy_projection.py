"""Compatibility projections for legacy pre-conversion inspection artifacts."""

from __future__ import annotations

from typing import Sequence

from .contracts import (
    HeadingObservation,
    OutlineObservation,
    TocPageCandidate,
)


def legacy_outline_to_rows(toc: list[list]) -> list[dict]:
    """Return the exact legacy ``outline_to_rows`` row construction.

    This compatibility seam intentionally performs no validation, coercion,
    trimming, fallback-title generation, filtering, or warning collection.
    Canonical source inspection should use ``outline_items_to_observations``.
    """

    rows = []
    for index, item in enumerate(toc, start=1):
        level = item[0] if len(item) > 0 else ""
        title = item[1] if len(item) > 1 else ""
        page = item[2] if len(item) > 2 else ""
        rows.append(
            {
                "index": index,
                "level": level,
                "title": title,
                "pdf_page": page,
            }
        )
    return rows


def outline_observations_to_rows(
    observations: Sequence[OutlineObservation],
) -> list[dict[str, object]]:
    """Return rows compatible with legacy pdf_outline.csv."""

    return [
        {
            "index": item.index,
            "level": item.level,
            "title": item.title,
            "pdf_page": item.pdf_page,
        }
        for item in observations
    ]


def toc_candidates_to_rows(
    candidates: Sequence[TocPageCandidate],
) -> list[dict[str, object]]:
    """Return rows compatible with legacy possible_toc_pages.csv."""

    return [
        {
            "pdf_page": item.pdf_page,
            "score": item.score,
            "text_preview": item.text_preview,
        }
        for item in candidates
    ]


def heading_observations_to_rows(
    observations: Sequence[HeadingObservation],
) -> list[dict[str, object]]:
    """Return rows compatible with legacy chapter_candidates.csv."""

    return [
        {
            "pdf_page": item.pdf_page,
            "detected_title": item.title,
            "confidence": item.confidence,
            "first_text": item.first_text,
        }
        for item in observations
    ]


def make_pdf_info_text(
    *,
    source_ref: str,
    page_count: int,
    outline_entry_count: int,
) -> str:
    """Return the legacy flat pdf_info.txt representation."""

    return "\n".join(
        [
            f"source_pdf: {source_ref}",
            f"physical_page_count: {page_count}",
            f"outline_entries: {outline_entry_count}",
            "",
        ]
    )


def make_toc_pages_text(
    *,
    source_name: str,
    page_texts: Sequence[str],
    candidates: Sequence[TocPageCandidate],
    max_chars_per_page: int = 5000,
) -> str:
    """Return the legacy-style human review Markdown without writing it."""

    parts = [f"# Possible TOC / front-matter text\n\nPDF: `{source_name}`\n"]
    for candidate in candidates:
        page_index = candidate.pdf_page - 1
        text = page_texts[page_index] if 0 <= page_index < len(page_texts) else ""
        parts.append(
            f"\n\n## Physical PDF page {candidate.pdf_page} "
            f"(TOC score {candidate.score})\n\n"
            f"```text\n{text[:max_chars_per_page]}\n```\n"
        )
    return "\n".join(parts)
