from book_pipeline_core.sections.section2_source_structure_inspection import (
    normalize_selected_ranges,
)


def test_selected_ranges_preserve_input_order():
    rows, warnings = normalize_selected_ranges(
        [
            {"page_start": 8, "page_end": 10},
            {"page_start": 2, "page_end": 4},
        ],
        source_ref="source.pdf",
        page_count=20,
    )
    assert warnings == ()
    assert [(row.page_start, row.page_end) for row in rows] == [(8, 10), (2, 4)]


def test_selected_range_supports_legacy_page_aliases():
    rows, warnings = normalize_selected_ranges(
        [{"pdf_start": "3", "pdf_end": "5"}],
        source_ref="source.pdf",
        page_count=10,
    )
    assert warnings == ()
    assert rows[0].page_start == 3
    assert rows[0].page_end == 5


def test_selected_range_reversal_is_normalized_and_reported():
    rows, warnings = normalize_selected_ranges(
        [{"page_start": 9, "page_end": 6}],
        source_ref="source.pdf",
        page_count=20,
    )
    assert (rows[0].page_start, rows[0].page_end) == (6, 9)
    assert warnings[0].code == "selected_range_reversed"


def test_selected_range_out_of_bounds_is_not_returned():
    rows, warnings = normalize_selected_ranges(
        [{"page_start": 0, "page_end": 3}],
        source_ref="source.pdf",
        page_count=20,
    )
    assert rows == ()
    assert warnings[0].code == "selected_range_out_of_bounds"


def test_selected_range_invalid_coordinate_is_reported():
    rows, warnings = normalize_selected_ranges(
        [{"page_start": "x", "page_end": 3}],
        source_ref="source.pdf",
        page_count=20,
    )
    assert rows == ()
    assert warnings[0].code == "selected_range_invalid_coordinate"


def test_selected_range_can_override_source_ref_without_mutation():
    input_row = {"page_start": 1, "page_end": 2, "source_ref": "front.pdf"}
    rows, _ = normalize_selected_ranges(
        [input_row],
        source_ref="source.pdf",
        page_count=20,
    )
    assert rows[0].source_ref == "front.pdf"
    assert input_row == {
        "page_start": 1,
        "page_end": 2,
        "source_ref": "front.pdf",
    }
