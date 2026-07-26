"""Pure capability assessment and recovery-route planning."""

from __future__ import annotations

from statistics import median

from .contracts import (
    EmbeddedOutlineCapability,
    InspectionWarning,
    PdfCapabilityAssessment,
    PdfSourceSnapshot,
    RecoveryRoute,
    RenderingCapability,
    TextLayerCapability,
)
from .detection import detect_heading_observations, find_toc_candidates
from .normalization import outline_items_to_observations


def _non_whitespace_character_count(text: str) -> int:
    return sum(1 for character in text if not character.isspace())


def assess_pdf_snapshot(
    snapshot: PdfSourceSnapshot,
    *,
    toc_score_threshold: int = 5,
    meaningful_character_threshold: int = 40,
) -> PdfCapabilityAssessment:
    """Assess recovery channels exposed by a read-only PDF snapshot."""

    if toc_score_threshold < 0:
        raise ValueError("toc_score_threshold must be non-negative")
    if meaningful_character_threshold < 1:
        raise ValueError("meaningful_character_threshold must be positive")

    warnings = list(snapshot.warnings)

    if not snapshot.accessible:
        outline = EmbeddedOutlineCapability(
            status="unavailable",
            entry_count=0,
            valid_entry_count=0,
            maximum_level=0,
            front_matter_entry_count=0,
            message="Embedded outline was not inspected because the PDF is inaccessible.",
        )
        text_layer = TextLayerCapability(
            status="unavailable",
            sampled_page_count=0,
            nonempty_page_count=0,
            meaningful_page_count=0,
            median_non_whitespace_characters=0,
            likely_toc_pages=(),
            heading_observation_count=0,
            message="Text extraction was not inspected because the PDF is inaccessible.",
        )
        rendering = RenderingCapability(
            status="unavailable",
            checked_page=None,
            pixel_width=None,
            pixel_height=None,
            message=snapshot.render_probe.message,
        )
        route = RecoveryRoute(
            route_id="unlock_or_replace_source",
            disposition="recommended",
            operation_mode="manual_review",
            priority=1,
            rationale="The PDF must be made readable before any structure-recovery route can be assessed.",
            next_actions=(
                "Supply the correct password through an approved local interface.",
                "Or replace the source with an accessible copy.",
                "Rerun the read-only capability assessment.",
            ),
        )
        return PdfCapabilityAssessment(
            source_ref=snapshot.source_ref,
            page_count=snapshot.page_count,
            encrypted=snapshot.encrypted,
            accessible=False,
            outline=outline,
            text_layer=text_layer,
            rendering=rendering,
            routes=(route,),
            recommended_route_ids=(route.route_id,),
            warnings=tuple(warnings),
        )

    outline_observations, outline_warnings = outline_items_to_observations(
        snapshot.outline_items
    )
    warnings.extend(outline_warnings)

    outline_entry_count = len(snapshot.outline_items)
    valid_outline_count = len(outline_observations)
    maximum_level = max(
        (observation.level for observation in outline_observations),
        default=0,
    )
    front_limit = max(12, min(30, snapshot.page_count))
    front_matter_outline_count = sum(
        1
        for observation in outline_observations
        if observation.pdf_page <= front_limit
    )

    if valid_outline_count == 0:
        outline_status = "absent"
        outline_message = "No usable embedded outline entries were observed."
    elif outline_warnings:
        outline_status = "present_with_warnings"
        outline_message = (
            "Embedded outline entries exist, but malformed or incomplete rows "
            "require review."
        )
    else:
        outline_status = "present_unverified"
        outline_message = (
            "Embedded outline entries exist, but completeness and semantic "
            "quality remain unverified."
        )

    outline = EmbeddedOutlineCapability(
        status=outline_status,
        entry_count=outline_entry_count,
        valid_entry_count=valid_outline_count,
        maximum_level=maximum_level,
        front_matter_entry_count=front_matter_outline_count,
        message=outline_message,
    )

    character_counts = [
        _non_whitespace_character_count(text)
        for text in snapshot.page_texts
    ]
    nonempty_page_count = sum(count > 0 for count in character_counts)
    meaningful_page_count = sum(
        count >= meaningful_character_threshold
        for count in character_counts
    )
    median_characters = int(median(character_counts)) if character_counts else 0

    toc_candidates = find_toc_candidates(
        snapshot.page_texts,
        first_pages=len(snapshot.page_texts),
        threshold=toc_score_threshold,
    )
    headings = detect_heading_observations(snapshot.page_texts)

    sampled_count = len(snapshot.page_texts)
    if sampled_count == 0:
        text_status = "not_sampled"
        text_message = "No front-matter pages were sampled for text extraction."
    elif nonempty_page_count == 0:
        text_status = "absent"
        text_message = "The sampled pages exposed no extractable text."
    elif toc_candidates:
        text_status = "searchable"
        text_message = (
            "Extracted text contains TOC-like candidates; these remain "
            "observations rather than chapter boundaries."
        )
    elif meaningful_page_count == 0:
        text_status = "poor"
        text_message = (
            "Some text was extracted, but sampled pages did not meet the "
            "configured meaningful-text threshold."
        )
    elif meaningful_page_count / sampled_count >= 0.5:
        text_status = "searchable"
        text_message = (
            "A substantial portion of sampled front matter contains searchable "
            "text, but no TOC page was confirmed."
        )
    else:
        text_status = "partial"
        text_message = (
            "Only part of the sampled front matter contains meaningful "
            "extractable text."
        )

    text_layer = TextLayerCapability(
        status=text_status,
        sampled_page_count=sampled_count,
        nonempty_page_count=nonempty_page_count,
        meaningful_page_count=meaningful_page_count,
        median_non_whitespace_characters=median_characters,
        likely_toc_pages=tuple(candidate.pdf_page for candidate in toc_candidates),
        heading_observation_count=len(headings),
        message=text_message,
    )

    if snapshot.render_probe.available:
        rendering = RenderingCapability(
            status="available",
            checked_page=snapshot.render_probe.pdf_page,
            pixel_width=snapshot.render_probe.pixel_width,
            pixel_height=snapshot.render_probe.pixel_height,
            message=snapshot.render_probe.message,
        )
    else:
        rendering = RenderingCapability(
            status="unavailable",
            checked_page=snapshot.render_probe.pdf_page,
            pixel_width=None,
            pixel_height=None,
            message=snapshot.render_probe.message,
        )

    routes, recommended = _build_recovery_routes(
        outline=outline,
        text_layer=text_layer,
        rendering=rendering,
    )

    return PdfCapabilityAssessment(
        source_ref=snapshot.source_ref,
        page_count=snapshot.page_count,
        encrypted=snapshot.encrypted,
        accessible=True,
        outline=outline,
        text_layer=text_layer,
        rendering=rendering,
        routes=routes,
        recommended_route_ids=recommended,
        warnings=tuple(warnings),
    )


def _build_recovery_routes(
    *,
    outline: EmbeddedOutlineCapability,
    text_layer: TextLayerCapability,
    rendering: RenderingCapability,
) -> tuple[tuple[RecoveryRoute, ...], tuple[str, ...]]:
    """Build an explicit recovery-route report without executing any route."""

    routes: list[RecoveryRoute] = []
    recommended: list[str] = []

    outline_usable = outline.valid_entry_count > 0
    text_candidates = bool(text_layer.likely_toc_pages)
    text_searchable = text_layer.status in {"searchable", "partial"}
    rendering_available = rendering.status == "available"

    if outline_usable:
        disposition = "recommended"
        recommended.append("review_embedded_outline")
    else:
        disposition = "unavailable"
    routes.append(
        RecoveryRoute(
            route_id="review_embedded_outline",
            disposition=disposition,
            operation_mode="read_only_local",
            priority=1,
            rationale=(
                "Review embedded bookmarks as fallible structure clues."
                if outline_usable
                else "No usable embedded outline entries were observed."
            ),
            next_actions=(
                "Inspect titles, hierarchy levels, and source-page coordinates.",
                "Mark omissions or malformed entries without promoting them to authority.",
            ) if outline_usable else (),
        )
    )

    if text_candidates:
        disposition = "recommended"
        recommended.append("review_text_layer_toc_candidates")
    elif text_searchable:
        disposition = "available"
    else:
        disposition = "unavailable"
    routes.append(
        RecoveryRoute(
            route_id="review_text_layer_toc_candidates",
            disposition=disposition,
            operation_mode="read_only_local",
            priority=2,
            rationale=(
                "Review TOC-like pages found in the extractable front-matter text."
                if text_candidates
                else (
                    "Searchable text exists, but no TOC-like page was identified."
                    if text_searchable
                    else "The sampled text layer is absent or too weak for this route."
                )
            ),
            next_actions=(
                "Open the reported candidate pages in a PDF viewer.",
                "Compare extracted text with the printed contents.",
                "Record a manual source-page range when needed.",
            ) if disposition != "unavailable" else (),
        )
    )

    no_machine_clue = not outline_usable and not text_candidates
    if rendering_available:
        disposition = "recommended" if no_machine_clue else "available"
        if disposition == "recommended":
            recommended.append("manually_locate_printed_contents")
    else:
        disposition = "unavailable"
    routes.append(
        RecoveryRoute(
            route_id="manually_locate_printed_contents",
            disposition=disposition,
            operation_mode="manual_review",
            priority=3,
            rationale=(
                "Rendered pages are available for manually locating printed contents."
                if rendering_available
                else "The local adapter could not render a page for visual review."
            ),
            next_actions=(
                "Inspect front matter near the preface and before the first chapter.",
                "Record the physical PDF page range containing the printed contents.",
                "Do not infer chapter boundaries from the range alone.",
            ) if rendering_available else (),
        )
    )

    ocr_needed = rendering_available and (
        text_layer.status in {"absent", "poor", "not_sampled"}
        or no_machine_clue
    )
    routes.append(
        RecoveryRoute(
            route_id="prepare_external_ocr_handoff",
            disposition="deferred",
            operation_mode="future_external",
            priority=4,
            rationale=(
                "Printed contents may require OCR after a user selects the source range. "
                "Transport and assistant-to-assistant communication are not implemented."
                if ocr_needed
                else "External OCR remains an optional later fallback after manual range selection."
            ),
            next_actions=(
                "Preserve the selected physical source-page range.",
                "Use a future CLI or approved inter-assistant adapter to extract and submit pages.",
                "Import any returned structure as a proposal, not as approved structure.",
            ) if rendering_available else (),
        )
    )

    if not rendering_available:
        recommended.append("inspect_source_in_external_viewer")
        routes.append(
            RecoveryRoute(
                route_id="inspect_source_in_external_viewer",
                disposition="recommended",
                operation_mode="manual_review",
                priority=5,
                rationale=(
                    "Local rendering is unavailable; use an external PDF viewer to "
                    "locate printed contents or obtain an accessible source copy."
                ),
                next_actions=(
                    "Open the source in a trusted external viewer.",
                    "Record likely contents-page ranges manually.",
                    "Reassess after replacing or repairing the source when appropriate.",
                ),
            )
        )

    routes.sort(key=lambda route: route.priority)
    return tuple(routes), tuple(recommended)
