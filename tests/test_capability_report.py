from book_pipeline_core.sections.section2_source_structure_inspection import (
    PdfSourceSnapshot,
    RenderProbe,
    assess_pdf_snapshot,
    render_capability_report_html,
    render_capability_report_markdown,
)


def assessment():
    return assess_pdf_snapshot(
        PdfSourceSnapshot(
            source_ref="a&b.pdf",
            page_count=2,
            encrypted=False,
            accessible=True,
            outline_items=(),
            page_texts=(
                "Contents\nChapter 1 ........ 2",
                "Chapter 1",
            ),
            render_probe=RenderProbe(
                pdf_page=1,
                available=True,
                pixel_width=600,
                pixel_height=800,
                message="rendered",
            ),
        )
    )


def test_markdown_report_exposes_routes_and_boundary():
    report = render_capability_report_markdown(assessment())
    assert "PDF Structure-Recovery Capability Assessment" in report
    assert "review_text_layer_toc_candidates" in report
    assert "does not create a chapter plan" in report


def test_html_report_escapes_source_and_exposes_boundary():
    report = render_capability_report_html(assessment())
    assert "a&amp;b.pdf" in report
    assert "review_text_layer_toc_candidates" in report
    assert "does not create a chapter plan" in report


def test_renderers_return_strings_only():
    result = assessment()
    assert isinstance(render_capability_report_markdown(result), str)
    assert isinstance(render_capability_report_html(result), str)
