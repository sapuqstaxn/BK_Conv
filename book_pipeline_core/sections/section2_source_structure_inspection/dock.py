"""Pure detached dock for source-structure inspection."""

from __future__ import annotations

from typing import Sequence

from .contracts import (
    Section2SourceStructureInspectionPort,
    SourceInspectionReport,
)
from .detection import (
    detect_heading_observations,
    find_toc_candidates,
)
from .normalization import outline_items_to_observations
from .selected_ranges import normalize_selected_ranges


class PureSection2SourceInspectionDock(Section2SourceStructureInspectionPort):
    """Inspect supplied source observations without filesystem mutation."""

    def inspect(
        self,
        *,
        source_ref: str,
        page_count: int,
        outline_items: Sequence[Sequence[object]],
        page_texts: Sequence[str],
        selected_ranges: Sequence[dict[str, object]] = (),
        first_pages: int = 30,
        toc_score_threshold: int = 5,
        heading_max_pages: int | None = None,
    ) -> SourceInspectionReport:
        if page_count < 0:
            raise ValueError("page_count must be non-negative")
        if len(page_texts) > page_count:
            raise ValueError("page_texts cannot exceed page_count")

        outlines, outline_warnings = outline_items_to_observations(outline_items)
        toc_candidates = find_toc_candidates(
            page_texts,
            first_pages=first_pages,
            threshold=toc_score_threshold,
        )
        headings = detect_heading_observations(
            page_texts,
            max_pages=heading_max_pages,
        )
        ranges, range_warnings = normalize_selected_ranges(
            selected_ranges,
            source_ref=source_ref,
            page_count=page_count,
        )

        return SourceInspectionReport(
            source_ref=source_ref,
            page_count=page_count,
            outline_observations=outlines,
            toc_candidates=toc_candidates,
            heading_observations=headings,
            selected_ranges=ranges,
            warnings=outline_warnings + range_warnings,
        )
