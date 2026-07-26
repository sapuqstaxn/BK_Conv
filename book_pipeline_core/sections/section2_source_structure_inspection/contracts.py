"""Contracts for read-only pre-conversion source-structure inspection."""

from __future__ import annotations

from dataclasses import dataclass
from os import PathLike
from typing import Protocol, Sequence, runtime_checkable


@dataclass(frozen=True, slots=True)
class InspectionWarning:
    """A non-fatal ambiguity or invalid source observation."""

    code: str
    message: str
    source_kind: str
    row_index: int | None = None
    pdf_page: int | None = None


@dataclass(frozen=True, slots=True)
class OutlineObservation:
    """A normalized embedded-outline observation."""

    index: int
    level: int
    title: str
    pdf_page: int
    source: str = "embedded"
    confidence: str = ""


@dataclass(frozen=True, slots=True)
class TocPageCandidate:
    """A page whose extracted text resembles a table of contents."""

    pdf_page: int
    score: int
    text_preview: str


@dataclass(frozen=True, slots=True)
class HeadingObservation:
    """A heading-like source-text observation."""

    pdf_page: int
    title: str
    confidence: str
    first_text: str


@dataclass(frozen=True, slots=True)
class SelectedSourceRange:
    """A manually selected source range without structural authority."""

    source_ref: str
    page_start: int
    page_end: int
    purpose: str = "toc_or_front_matter"
    notes: str = ""


@dataclass(frozen=True, slots=True)
class SourceInspectionReport:
    """Read-only pre-conversion inspection result."""

    source_ref: str
    page_count: int
    outline_observations: tuple[OutlineObservation, ...]
    toc_candidates: tuple[TocPageCandidate, ...]
    heading_observations: tuple[HeadingObservation, ...]
    selected_ranges: tuple[SelectedSourceRange, ...]
    warnings: tuple[InspectionWarning, ...]


@runtime_checkable
class Section2SourceStructureInspectionPort(Protocol):
    """Additive detached port for pre-conversion inspection."""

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
        """Inspect already supplied source observations without writing files."""


@dataclass(frozen=True, slots=True)
class RenderProbe:
    """In-memory proof that a source page can be rendered."""

    pdf_page: int | None
    available: bool
    pixel_width: int | None = None
    pixel_height: int | None = None
    message: str = ""


@dataclass(frozen=True, slots=True)
class PdfSourceSnapshot:
    """Read-only source facts collected by a PDF adapter."""

    source_ref: str
    page_count: int
    encrypted: bool
    accessible: bool
    outline_items: tuple[tuple[object, ...], ...]
    page_texts: tuple[str, ...]
    render_probe: RenderProbe
    warnings: tuple[InspectionWarning, ...] = ()


@dataclass(frozen=True, slots=True)
class EmbeddedOutlineCapability:
    """Availability summary for embedded PDF outline observations."""

    status: str
    entry_count: int
    valid_entry_count: int
    maximum_level: int
    front_matter_entry_count: int
    message: str


@dataclass(frozen=True, slots=True)
class TextLayerCapability:
    """Availability summary for extractable front-matter text."""

    status: str
    sampled_page_count: int
    nonempty_page_count: int
    meaningful_page_count: int
    median_non_whitespace_characters: int
    likely_toc_pages: tuple[int, ...]
    heading_observation_count: int
    message: str


@dataclass(frozen=True, slots=True)
class RenderingCapability:
    """Availability summary for manual visual source-page review."""

    status: str
    checked_page: int | None
    pixel_width: int | None
    pixel_height: int | None
    message: str


@dataclass(frozen=True, slots=True)
class RecoveryRoute:
    """A possible structure-recovery route, not an execution command."""

    route_id: str
    disposition: str
    operation_mode: str
    priority: int
    rationale: str
    next_actions: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class PdfCapabilityAssessment:
    """Read-only assessment of which structure-recovery routes are viable."""

    source_ref: str
    page_count: int
    encrypted: bool
    accessible: bool
    outline: EmbeddedOutlineCapability
    text_layer: TextLayerCapability
    rendering: RenderingCapability
    routes: tuple[RecoveryRoute, ...]
    recommended_route_ids: tuple[str, ...]
    warnings: tuple[InspectionWarning, ...]


@runtime_checkable
class Section2PdfCapabilityAssessmentPort(Protocol):
    """Additive port for assessing a real PDF without modifying it."""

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
        """Assess available recovery channels without detecting a chapter plan."""
