"""Detached Section 2 pre-conversion source-structure inspection."""

from .capability_assessment import assess_pdf_snapshot
from .capability_dock import PyMuPdfCapabilityAssessmentDock
from .contracts import (
    EmbeddedOutlineCapability,
    HeadingObservation,
    InspectionWarning,
    OutlineObservation,
    PdfCapabilityAssessment,
    PdfSourceSnapshot,
    RecoveryRoute,
    RenderProbe,
    RenderingCapability,
    Section2PdfCapabilityAssessmentPort,
    Section2SourceStructureInspectionPort,
    SelectedSourceRange,
    SourceInspectionReport,
    TextLayerCapability,
    TocPageCandidate,
)
from .detection import (
    clean_page_text,
    detect_heading_observations,
    find_toc_candidates,
)
from .dock import PureSection2SourceInspectionDock
from .legacy_projection import (
    heading_observations_to_rows,
    legacy_outline_to_rows,
    make_pdf_info_text,
    make_toc_pages_text,
    outline_observations_to_rows,
    toc_candidates_to_rows,
)
from .normalization import (
    normalize_heading_rows,
    normalize_outline_rows,
    outline_items_to_observations,
)
from .report_rendering import (
    render_capability_report_html,
    render_capability_report_markdown,
)
from .scoring import score_toc_page
from .selected_ranges import normalize_selected_ranges
from .source_adapter import PyMuPdfSourceAdapter

__all__ = [
    "EmbeddedOutlineCapability",
    "HeadingObservation",
    "InspectionWarning",
    "OutlineObservation",
    "PdfCapabilityAssessment",
    "PdfSourceSnapshot",
    "PureSection2SourceInspectionDock",
    "PyMuPdfCapabilityAssessmentDock",
    "PyMuPdfSourceAdapter",
    "RecoveryRoute",
    "RenderProbe",
    "RenderingCapability",
    "Section2PdfCapabilityAssessmentPort",
    "Section2SourceStructureInspectionPort",
    "SelectedSourceRange",
    "SourceInspectionReport",
    "TextLayerCapability",
    "TocPageCandidate",
    "assess_pdf_snapshot",
    "clean_page_text",
    "detect_heading_observations",
    "find_toc_candidates",
    "heading_observations_to_rows",
    "legacy_outline_to_rows",
    "make_pdf_info_text",
    "make_toc_pages_text",
    "normalize_heading_rows",
    "normalize_outline_rows",
    "normalize_selected_ranges",
    "outline_items_to_observations",
    "outline_observations_to_rows",
    "render_capability_report_html",
    "render_capability_report_markdown",
    "score_toc_page",
    "toc_candidates_to_rows",
]
