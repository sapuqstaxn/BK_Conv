\
"""Pure scoring mechanics characterized from Architecture.18."""

from __future__ import annotations

import re


def score_toc_page(text: str) -> int:
    """Return the legacy heuristic score for TOC-like extracted text."""

    lower = text.lower()
    score = 0
    if "contents" in lower or "table of contents" in lower:
        score += 5

    dotted = len(
        re.findall(
            r"\.{3,}\s*\d+\s*$",
            text,
            flags=re.MULTILINE,
        )
    )
    score += min(dotted, 10)

    chapterish = len(
        re.findall(
            r"^\s*(chapter\s+\d+|\d{1,2}\s+[A-Z][^\n]{3,})"
            r"[^\n]*\s+\d+\s*$",
            text,
            flags=re.MULTILINE | re.IGNORECASE,
        )
    )
    score += min(chapterish, 10)

    if lower.count("problems") >= 2:
        score += 2
    return score
