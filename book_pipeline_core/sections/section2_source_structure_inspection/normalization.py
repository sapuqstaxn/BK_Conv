"""Normalization of source observations without authority or deduplication."""

from __future__ import annotations

from typing import Mapping, Sequence

from .contracts import (
    HeadingObservation,
    InspectionWarning,
    OutlineObservation,
)


def outline_items_to_observations(
    toc: Sequence[Sequence[object]],
) -> tuple[tuple[OutlineObservation, ...], tuple[InspectionWarning, ...]]:
    """Normalize PyMuPDF-like TOC items while reporting malformed rows."""

    observations: list[OutlineObservation] = []
    warnings: list[InspectionWarning] = []

    for index, item in enumerate(toc, start=1):
        if len(item) < 3:
            warnings.append(
                InspectionWarning(
                    code="outline_item_incomplete",
                    message="Outline item does not contain level, title, and page.",
                    source_kind="embedded_outline",
                    row_index=index,
                )
            )
            continue

        try:
            level = int(item[0])
            page = int(item[2])
        except (TypeError, ValueError):
            warnings.append(
                InspectionWarning(
                    code="outline_item_invalid_coordinate",
                    message="Outline level or page is not an integer.",
                    source_kind="embedded_outline",
                    row_index=index,
                )
            )
            continue

        title = str(item[1]).strip()
        if not title:
            title = f"Outline row {index}"
            warnings.append(
                InspectionWarning(
                    code="outline_title_missing",
                    message="Outline title was empty; a local display fallback was used.",
                    source_kind="embedded_outline",
                    row_index=index,
                    pdf_page=page,
                )
            )

        if page < 1:
            warnings.append(
                InspectionWarning(
                    code="outline_page_out_of_range",
                    message="Outline page is below the 1-based source coordinate range.",
                    source_kind="embedded_outline",
                    row_index=index,
                    pdf_page=page,
                )
            )
            continue

        observations.append(
            OutlineObservation(
                index=index,
                level=level,
                title=title,
                pdf_page=page,
            )
        )

    return tuple(observations), tuple(warnings)


def normalize_outline_rows(
    rows: Sequence[Mapping[str, object]],
    *,
    source_name: str = "embedded",
    default_level: int = 1,
) -> tuple[tuple[OutlineObservation, ...], tuple[InspectionWarning, ...]]:
    """Normalize legacy outline-like rows without filtering or deduplication."""

    observations: list[OutlineObservation] = []
    warnings: list[InspectionWarning] = []

    for fallback_index, row in enumerate(rows, start=1):
        raw_page = row.get(
            "pdf_page",
            row.get("source_pdf_page", row.get("page", "")),
        )
        try:
            page = int(raw_page)
        except (TypeError, ValueError):
            warnings.append(
                InspectionWarning(
                    code="outline_row_missing_page",
                    message="Outline-like row has no valid source page.",
                    source_kind=source_name,
                    row_index=fallback_index,
                )
            )
            continue

        raw_level = row.get(
            "level",
            row.get("toc_level", default_level),
        )
        try:
            level = int(raw_level or default_level)
        except (TypeError, ValueError):
            level = int(default_level)
            warnings.append(
                InspectionWarning(
                    code="outline_row_invalid_level",
                    message="Outline-like row used the configured default level.",
                    source_kind=source_name,
                    row_index=fallback_index,
                    pdf_page=page,
                )
            )

        title = (
            str(row.get("title", "")).strip()
            or str(row.get("detected_title", "")).strip()
            or str(row.get("unit_id", "")).strip()
            or f"{source_name} row {fallback_index}"
        )
        try:
            index = int(row.get("index", fallback_index) or fallback_index)
        except (TypeError, ValueError):
            index = fallback_index
            warnings.append(
                InspectionWarning(
                    code="outline_row_invalid_index",
                    message="Outline-like row used its input position as index.",
                    source_kind=source_name,
                    row_index=fallback_index,
                    pdf_page=page,
                )
            )

        observations.append(
            OutlineObservation(
                index=index,
                level=level,
                title=title,
                pdf_page=page,
                source=source_name,
                confidence=str(row.get("confidence", "")).strip(),
            )
        )

    observations.sort(
        key=lambda item: (item.pdf_page, item.level, item.index)
    )
    return tuple(observations), tuple(warnings)


def normalize_heading_rows(
    rows: Sequence[Mapping[str, object]],
) -> tuple[tuple[HeadingObservation, ...], tuple[InspectionWarning, ...]]:
    """Normalize legacy heading candidates while preserving low-confidence rows."""

    observations: list[HeadingObservation] = []
    warnings: list[InspectionWarning] = []

    for index, row in enumerate(rows, start=1):
        try:
            page = int(row.get("pdf_page", row.get("page", "")))
        except (TypeError, ValueError):
            warnings.append(
                InspectionWarning(
                    code="heading_row_missing_page",
                    message="Detected-heading row has no valid source page.",
                    source_kind="detected_heading",
                    row_index=index,
                )
            )
            continue

        title = str(row.get("detected_title", "")).strip()
        if not title:
            title = f"Detected heading {index}"
            warnings.append(
                InspectionWarning(
                    code="heading_title_missing",
                    message="Detected heading used a local display fallback.",
                    source_kind="detected_heading",
                    row_index=index,
                    pdf_page=page,
                )
            )

        observations.append(
            HeadingObservation(
                pdf_page=page,
                title=title,
                confidence=str(row.get("confidence", "")).strip() or "medium",
                first_text=str(row.get("first_text", "")).strip(),
            )
        )

    observations.sort(key=lambda item: item.pdf_page)
    return tuple(observations), tuple(warnings)
