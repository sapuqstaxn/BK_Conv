from book_pipeline_core.sections.section2_source_structure_inspection import (
    normalize_heading_rows,
    normalize_outline_rows,
    outline_items_to_observations,
)


def test_outline_items_preserve_order_and_coordinates():
    rows, warnings = outline_items_to_observations(
        [[1, "Chapter 1", 4], [2, "Section 1.1", 5]]
    )
    assert warnings == ()
    assert [(row.index, row.level, row.title, row.pdf_page) for row in rows] == [
        (1, 1, "Chapter 1", 4),
        (2, 2, "Section 1.1", 5),
    ]


def test_outline_items_report_incomplete_rows():
    rows, warnings = outline_items_to_observations([[1, "Missing page"]])
    assert rows == ()
    assert warnings[0].code == "outline_item_incomplete"


def test_outline_items_report_invalid_coordinates():
    rows, warnings = outline_items_to_observations([["x", "Bad", "p4"]])
    assert rows == ()
    assert warnings[0].code == "outline_item_invalid_coordinate"


def test_outline_items_use_display_fallback_for_empty_title():
    rows, warnings = outline_items_to_observations([[1, "", 3]])
    assert rows[0].title == "Outline row 1"
    assert warnings[0].code == "outline_title_missing"


def test_outline_items_reject_non_positive_page():
    rows, warnings = outline_items_to_observations([[1, "Bad", 0]])
    assert rows == ()
    assert warnings[0].code == "outline_page_out_of_range"


def test_normalize_outline_rows_supports_legacy_aliases():
    rows, warnings = normalize_outline_rows(
        [{"toc_level": "2", "title": "Part A", "source_pdf_page": "9"}]
    )
    assert warnings == ()
    assert rows[0].level == 2
    assert rows[0].pdf_page == 9


def test_normalize_outline_rows_sorts_but_does_not_dedupe():
    rows, _ = normalize_outline_rows(
        [
            {"index": 2, "level": 2, "title": "Child", "pdf_page": 4},
            {"index": 1, "level": 1, "title": "Parent", "pdf_page": 4},
        ]
    )
    assert len(rows) == 2
    assert [row.title for row in rows] == ["Parent", "Child"]


def test_normalize_outline_rows_reports_missing_page():
    rows, warnings = normalize_outline_rows([{"title": "No page"}])
    assert rows == ()
    assert warnings[0].code == "outline_row_missing_page"


def test_normalize_outline_rows_uses_default_level_with_warning():
    rows, warnings = normalize_outline_rows(
        [{"title": "A", "pdf_page": 2, "level": "bad"}],
        default_level=3,
    )
    assert rows[0].level == 3
    assert warnings[0].code == "outline_row_invalid_level"


def test_normalize_heading_rows_preserves_low_toc_page():
    rows, warnings = normalize_heading_rows(
        [{
            "pdf_page": 2,
            "detected_title": "Chapter 1 ........ 8",
            "confidence": "low_toc_page",
            "first_text": "Contents",
        }]
    )
    assert warnings == ()
    assert rows[0].confidence == "low_toc_page"


def test_normalize_heading_rows_reports_missing_page():
    rows, warnings = normalize_heading_rows([{"detected_title": "Chapter"}])
    assert rows == ()
    assert warnings[0].code == "heading_row_missing_page"


def test_normalize_heading_rows_uses_title_fallback():
    rows, warnings = normalize_heading_rows([{"pdf_page": 3}])
    assert rows[0].title == "Detected heading 1"
    assert warnings[0].code == "heading_title_missing"
