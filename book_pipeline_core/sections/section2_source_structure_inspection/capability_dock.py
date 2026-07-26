"""Read-only dock for real-PDF capability assessment."""

from __future__ import annotations

from os import PathLike

from .capability_assessment import assess_pdf_snapshot
from .contracts import (
    PdfCapabilityAssessment,
    Section2PdfCapabilityAssessmentPort,
)
from .source_adapter import PyMuPdfSourceAdapter


class PyMuPdfCapabilityAssessmentDock(Section2PdfCapabilityAssessmentPort):
    """Assess a PDF through a bounded, read-only PyMuPDF snapshot."""

    def __init__(self, adapter: PyMuPdfSourceAdapter | None = None) -> None:
        self._adapter = adapter or PyMuPdfSourceAdapter()

    def assess_pdf(
        self,
        source_path: str | PathLike[str],
        *,
        password: str | None = None,
        front_matter_pages: int = 30,
        toc_score_threshold: int = 5,
        meaningful_character_threshold: int = 40,
        render_probe_page: int = 1,
    ) -> PdfCapabilityAssessment:
        """Return a route assessment without writing files or producing structure."""

        snapshot = self._adapter.snapshot(
            source_path,
            password=password,
            front_matter_pages=front_matter_pages,
            render_probe_page=render_probe_page,
        )
        return assess_pdf_snapshot(
            snapshot,
            toc_score_threshold=toc_score_threshold,
            meaningful_character_threshold=meaningful_character_threshold,
        )
