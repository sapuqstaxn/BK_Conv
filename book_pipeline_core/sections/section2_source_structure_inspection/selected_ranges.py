"""Validation of manually selected source ranges without extraction or transport."""

from __future__ import annotations

from typing import Mapping, Sequence

from .contracts import InspectionWarning, SelectedSourceRange


def normalize_selected_ranges(
    rows: Sequence[Mapping[str, object]],
    *,
    source_ref: str,
    page_count: int,
) -> tuple[tuple[SelectedSourceRange, ...], tuple[InspectionWarning, ...]]:
    """Validate selected ranges and preserve their input order."""

    ranges: list[SelectedSourceRange] = []
    warnings: list[InspectionWarning] = []

    for index, row in enumerate(rows, start=1):
        raw_start = row.get("page_start", row.get("pdf_start", ""))
        raw_end = row.get("page_end", row.get("pdf_end", raw_start))
        try:
            start = int(raw_start)
            end = int(raw_end)
        except (TypeError, ValueError):
            warnings.append(
                InspectionWarning(
                    code="selected_range_invalid_coordinate",
                    message="Selected source range has invalid page coordinates.",
                    source_kind="manual_source_range",
                    row_index=index,
                )
            )
            continue

        if start > end:
            start, end = end, start
            warnings.append(
                InspectionWarning(
                    code="selected_range_reversed",
                    message="Selected source range was normalized to ascending order.",
                    source_kind="manual_source_range",
                    row_index=index,
                    pdf_page=start,
                )
            )

        if start < 1 or end > page_count:
            warnings.append(
                InspectionWarning(
                    code="selected_range_out_of_bounds",
                    message="Selected source range falls outside the source page count.",
                    source_kind="manual_source_range",
                    row_index=index,
                    pdf_page=start,
                )
            )
            continue

        ranges.append(
            SelectedSourceRange(
                source_ref=str(row.get("source_ref", "")).strip() or source_ref,
                page_start=start,
                page_end=end,
                purpose=str(row.get("purpose", "")).strip()
                or "toc_or_front_matter",
                notes=str(row.get("notes", "")).strip(),
            )
        )

    return tuple(ranges), tuple(warnings)
