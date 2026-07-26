\
"""Read-only TOC and heading observation generation from supplied page text."""

from __future__ import annotations

import re
from typing import Sequence

from .contracts import HeadingObservation, TocPageCandidate
from .scoring import score_toc_page

CHAPTER_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"^\s*Chapter\s+(\d{1,3}|[IVXLCDM]+)\b\s*(.*)$",
        re.IGNORECASE | re.MULTILINE,
    ),
    re.compile(
        r"^\s*(\d{1,3})\s+([A-Z][^\n]{4,120})$",
        re.MULTILINE,
    ),
)


def clean_page_text(text: str, max_chars: int | None = None) -> str:
    """Remove null characters and optionally truncate extracted source text."""

    cleaned = text.replace("\x00", "")
    if max_chars is not None:
        return cleaned[:max_chars]
    return cleaned


def find_toc_candidates(
    page_texts: Sequence[str],
    *,
    first_pages: int = 30,
    threshold: int = 5,
) -> tuple[TocPageCandidate, ...]:
    """Return TOC-like source-page observations."""

    limit = min(len(page_texts), max(0, int(first_pages)))
    candidates: list[TocPageCandidate] = []

    for page_index in range(limit):
        text = clean_page_text(page_texts[page_index])
        score = score_toc_page(text)
        if score < threshold:
            continue
        candidates.append(
            TocPageCandidate(
                pdf_page=page_index + 1,
                score=score,
                text_preview=" / ".join(text.splitlines()[:8])[:300],
            )
        )
    return tuple(candidates)


def detect_heading_observations(
    page_texts: Sequence[str],
    *,
    max_pages: int | None = None,
) -> tuple[HeadingObservation, ...]:
    """Apply the legacy heading heuristic without promoting observations."""

    page_count = len(page_texts)
    limit = min(page_count, max_pages or page_count)
    observations: list[HeadingObservation] = []

    for page_index in range(limit):
        text = clean_page_text(page_texts[page_index], max_chars=2000)
        first_lines = "\n".join(text.splitlines()[:12])

        for pattern in CHAPTER_PATTERNS:
            match = pattern.search(first_lines)
            if match is None:
                continue

            title = match.group(0).strip()
            if len(title) > 160:
                title = title[:160]

            confidence = "medium"
            if page_index < 12 and score_toc_page(text) >= 5:
                confidence = "low_toc_page"

            observations.append(
                HeadingObservation(
                    pdf_page=page_index + 1,
                    title=title,
                    confidence=confidence,
                    first_text=first_lines.replace("\n", " / ")[:250],
                )
            )
            break

    return tuple(observations)
