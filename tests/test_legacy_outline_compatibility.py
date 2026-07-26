import inspect

import pytest

from book_pipeline_core.sections.section2_source_structure_inspection import (
    legacy_outline_to_rows,
    outline_items_to_observations,
)


def test_legacy_outline_to_rows_matches_valid_legacy_shape():
    assert legacy_outline_to_rows(
        [[1, "Chapter 1", 4], [2, "Section 1.1", 5]]
    ) == [
        {"index": 1, "level": 1, "title": "Chapter 1", "pdf_page": 4},
        {"index": 2, "level": 2, "title": "Section 1.1", "pdf_page": 5},
    ]


def test_legacy_outline_to_rows_pads_incomplete_rows_with_empty_strings():
    assert legacy_outline_to_rows([[], [1], [2, "Title"]]) == [
        {"index": 1, "level": "", "title": "", "pdf_page": ""},
        {"index": 2, "level": 1, "title": "", "pdf_page": ""},
        {"index": 3, "level": 2, "title": "Title", "pdf_page": ""},
    ]


def test_legacy_outline_to_rows_preserves_raw_malformed_values():
    marker = object()
    rows = legacy_outline_to_rows(
        [["not-an-int", "", -7], [marker, None, "p4"]]
    )

    assert rows[0] == {
        "index": 1,
        "level": "not-an-int",
        "title": "",
        "pdf_page": -7,
    }
    assert rows[1]["level"] is marker
    assert rows[1]["title"] is None
    assert rows[1]["pdf_page"] == "p4"


def test_legacy_outline_to_rows_ignores_trailing_values():
    assert legacy_outline_to_rows([[1, "A", 3, "ignored"]]) == [
        {"index": 1, "level": 1, "title": "A", "pdf_page": 3}
    ]


def test_legacy_outline_to_rows_preserves_non_sequence_failure():
    with pytest.raises(TypeError):
        legacy_outline_to_rows([None])


def test_canonical_outline_normalization_remains_strict_and_separate():
    rows, warnings = outline_items_to_observations(
        [
            [1, "", 3],
            ["bad-level", "Bad", "p4"],
            [1, "Negative", -2],
            [1, "Incomplete"],
        ]
    )

    assert [(row.title, row.pdf_page) for row in rows] == [
        ("Outline row 1", 3)
    ]
    assert [warning.code for warning in warnings] == [
        "outline_title_missing",
        "outline_item_invalid_coordinate",
        "outline_page_out_of_range",
        "outline_item_incomplete",
    ]


def test_legacy_outline_to_rows_signature_is_single_positional_toc():
    signature = inspect.signature(legacy_outline_to_rows)
    assert list(signature.parameters) == ["toc"]
