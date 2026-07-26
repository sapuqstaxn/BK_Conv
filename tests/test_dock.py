from book_pipeline_core.sections.section2_source_structure_inspection import (
    PureSection2SourceInspectionDock,
    Section2SourceStructureInspectionPort,
)


def test_dock_implements_port_and_is_read_only():
    dock = PureSection2SourceInspectionDock()
    assert isinstance(dock, Section2SourceStructureInspectionPort)

    outline = [[1, "Chapter 1", 3]]
    page_texts = ["Preface", "Contents", "Chapter 1 Start"]
    selected = [{"page_start": 1, "page_end": 2}]

    report = dock.inspect(
        source_ref="source.pdf",
        page_count=3,
        outline_items=outline,
        page_texts=page_texts,
        selected_ranges=selected,
    )

    assert report.source_ref == "source.pdf"
    assert report.outline_observations[0].title == "Chapter 1"
    assert report.heading_observations[0].pdf_page == 3
    assert report.selected_ranges[0].page_end == 2
    assert outline == [[1, "Chapter 1", 3]]
    assert selected == [{"page_start": 1, "page_end": 2}]


def test_dock_allows_partial_page_text_collection():
    report = PureSection2SourceInspectionDock().inspect(
        source_ref="source.pdf",
        page_count=100,
        outline_items=[],
        page_texts=["Contents"],
    )
    assert report.page_count == 100
    assert report.toc_candidates[0].pdf_page == 1


def test_dock_rejects_more_page_texts_than_source_pages():
    try:
        PureSection2SourceInspectionDock().inspect(
            source_ref="source.pdf",
            page_count=1,
            outline_items=[],
            page_texts=["one", "two"],
        )
    except ValueError as exc:
        assert "page_texts cannot exceed page_count" in str(exc)
    else:
        raise AssertionError("Expected ValueError")


def test_dock_rejects_negative_page_count():
    try:
        PureSection2SourceInspectionDock().inspect(
            source_ref="source.pdf",
            page_count=-1,
            outline_items=[],
            page_texts=[],
        )
    except ValueError as exc:
        assert "page_count must be non-negative" in str(exc)
    else:
        raise AssertionError("Expected ValueError")
