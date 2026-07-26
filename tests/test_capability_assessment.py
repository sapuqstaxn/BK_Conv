from book_pipeline_core.sections.section2_source_structure_inspection import (
    InspectionWarning,
    PdfSourceSnapshot,
    RenderProbe,
    assess_pdf_snapshot,
)


def snapshot(
    *,
    outline_items=(),
    page_texts=(),
    render_available=True,
    accessible=True,
    encrypted=False,
    warnings=(),
):
    return PdfSourceSnapshot(
        source_ref="source.pdf",
        page_count=max(len(page_texts), 10),
        encrypted=encrypted,
        accessible=accessible,
        outline_items=tuple(tuple(row) for row in outline_items),
        page_texts=tuple(page_texts),
        render_probe=RenderProbe(
            pdf_page=1 if render_available else None,
            available=render_available,
            pixel_width=612 if render_available else None,
            pixel_height=792 if render_available else None,
            message="rendered" if render_available else "not rendered",
        ),
        warnings=tuple(warnings),
    )


def route(assessment, route_id):
    return next(item for item in assessment.routes if item.route_id == route_id)


def test_missing_machine_clues_recommends_manual_printed_contents():
    assessment = assess_pdf_snapshot(
        snapshot(page_texts=["", "", ""], render_available=True)
    )

    assert assessment.outline.status == "absent"
    assert assessment.text_layer.status == "absent"
    assert assessment.rendering.status == "available"
    assert "manually_locate_printed_contents" in assessment.recommended_route_ids
    assert route(
        assessment,
        "prepare_external_ocr_handoff",
    ).disposition == "deferred"


def test_embedded_outline_is_present_but_unverified():
    assessment = assess_pdf_snapshot(
        snapshot(
            outline_items=[[1, "Chapter 1", 4], [2, "Section 1.1", 5]],
            page_texts=["Preface"],
        )
    )

    assert assessment.outline.status == "present_unverified"
    assert assessment.outline.valid_entry_count == 2
    assert "review_embedded_outline" in assessment.recommended_route_ids


def test_malformed_outline_is_preserved_as_warning():
    assessment = assess_pdf_snapshot(
        snapshot(
            outline_items=[[1, "Missing page"]],
            page_texts=["Preface"],
        )
    )

    assert assessment.outline.status == "absent"
    assert any(
        warning.code == "outline_item_incomplete"
        for warning in assessment.warnings
    )


def test_text_toc_candidates_are_observations_not_structure():
    assessment = assess_pdf_snapshot(
        snapshot(
            page_texts=[
                "Preface",
                "Contents\nChapter 1 Foundations ........ 7",
            ]
        )
    )

    assert assessment.text_layer.status == "searchable"
    assert assessment.text_layer.likely_toc_pages == (2,)
    assert (
        "review_text_layer_toc_candidates"
        in assessment.recommended_route_ids
    )


def test_partial_text_without_toc_is_available_but_not_confirmed():
    assessment = assess_pdf_snapshot(
        snapshot(
            page_texts=[
                "A substantial preface with enough extractable characters to inspect.",
                "",
                "",
            ]
        ),
        meaningful_character_threshold=20,
    )

    assert assessment.text_layer.status == "partial"
    assert route(
        assessment,
        "review_text_layer_toc_candidates",
    ).disposition == "available"


def test_inaccessible_encrypted_pdf_recommends_unlock_route_only():
    assessment = assess_pdf_snapshot(
        snapshot(
            accessible=False,
            encrypted=True,
            render_available=False,
            warnings=[
                InspectionWarning(
                    code="pdf_password_required",
                    message="Password required",
                    source_kind="pdf_adapter",
                )
            ],
        )
    )

    assert assessment.accessible is False
    assert assessment.recommended_route_ids == ("unlock_or_replace_source",)
    assert assessment.routes[0].route_id == "unlock_or_replace_source"


def test_rendering_failure_recommends_external_viewer():
    assessment = assess_pdf_snapshot(
        snapshot(page_texts=[""], render_available=False)
    )

    assert assessment.rendering.status == "unavailable"
    assert "inspect_source_in_external_viewer" in assessment.recommended_route_ids


def test_assessment_preserves_adapter_warnings():
    warning = InspectionWarning(
        code="page_text_extraction_failed",
        message="failed",
        source_kind="pdf_adapter",
        pdf_page=2,
    )
    assessment = assess_pdf_snapshot(snapshot(warnings=[warning]))
    assert warning in assessment.warnings


def test_invalid_thresholds_are_rejected():
    source = snapshot()
    for arguments in (
        {"toc_score_threshold": -1},
        {"meaningful_character_threshold": 0},
    ):
        try:
            assess_pdf_snapshot(source, **arguments)
        except ValueError:
            pass
        else:
            raise AssertionError("Expected ValueError")


def test_routes_never_claim_ocr_transport_execution():
    assessment = assess_pdf_snapshot(
        snapshot(page_texts=[""], render_available=True)
    )
    ocr_route = route(assessment, "prepare_external_ocr_handoff")
    assert ocr_route.operation_mode == "future_external"
    assert "not implemented" in ocr_route.rationale.lower()
