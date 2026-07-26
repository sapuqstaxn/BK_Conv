from book_pipeline_core.sections.section2_source_structure_inspection import (
    HeadingObservation,
    OutlineObservation,
    TocPageCandidate,
    heading_observations_to_rows,
    make_pdf_info_text,
    make_toc_pages_text,
    outline_observations_to_rows,
    toc_candidates_to_rows,
)


def test_outline_projection_matches_legacy_columns():
    rows = outline_observations_to_rows(
        [OutlineObservation(1, 2, "A", 4)]
    )
    assert rows == [{"index": 1, "level": 2, "title": "A", "pdf_page": 4}]


def test_toc_projection_matches_legacy_columns():
    rows = toc_candidates_to_rows([TocPageCandidate(2, 7, "Contents")])
    assert rows == [{"pdf_page": 2, "score": 7, "text_preview": "Contents"}]


def test_heading_projection_matches_legacy_columns():
    rows = heading_observations_to_rows(
        [HeadingObservation(5, "Chapter 1", "medium", "Chapter 1 / Start")]
    )
    assert rows == [{
        "pdf_page": 5,
        "detected_title": "Chapter 1",
        "confidence": "medium",
        "first_text": "Chapter 1 / Start",
    }]


def test_pdf_info_projection_matches_legacy_flat_shape():
    text = make_pdf_info_text(
        source_ref="00_source_pdf/source.pdf",
        page_count=100,
        outline_entry_count=12,
    )
    assert text == (
        "source_pdf: 00_source_pdf/source.pdf\n"
        "physical_page_count: 100\n"
        "outline_entries: 12\n"
    )


def test_toc_text_projection_contains_only_candidate_pages():
    text = make_toc_pages_text(
        source_name="source.pdf",
        page_texts=["Preface", "Contents text", "Chapter"],
        candidates=[TocPageCandidate(2, 5, "Contents text")],
    )
    assert "Physical PDF page 2" in text
    assert "Contents text" in text
    assert "Physical PDF page 1" not in text
