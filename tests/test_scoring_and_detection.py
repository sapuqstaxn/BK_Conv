\
from book_pipeline_core.sections.section2_source_structure_inspection import (
    clean_page_text,
    detect_heading_observations,
    find_toc_candidates,
    score_toc_page,
)


def test_score_toc_page_matches_legacy_contents_weight():
    assert score_toc_page("Table of Contents") == 5


def test_score_toc_page_counts_dotted_entries_and_chapterish_lines():
    text = """Contents
Chapter 1 Foundations ........ 7
2 Applications ........ 19
"""
    assert score_toc_page(text) >= 8


def test_score_toc_page_caps_dotted_entries():
    text = "\n".join(f"Item {index} ........ {index}" for index in range(30))
    assert score_toc_page(text) == 10


def test_score_toc_page_adds_problem_repetition():
    assert score_toc_page("Problems\nProblems") == 2


def test_clean_page_text_removes_null_and_truncates():
    assert clean_page_text("ab\x00cdef", max_chars=4) == "abcd"


def test_find_toc_candidates_uses_one_based_pages_and_threshold():
    pages = ["Preface", "Contents\nChapter 1 ........ 7", "Chapter 1"]
    rows = find_toc_candidates(pages, first_pages=2, threshold=5)
    assert len(rows) == 1
    assert rows[0].pdf_page == 2
    assert rows[0].score >= 5


def test_find_toc_candidates_respects_first_pages():
    pages = ["Preface", "Preface", "Contents"]
    assert find_toc_candidates(pages, first_pages=2, threshold=5) == ()


def test_heading_detection_matches_chapter_pattern():
    rows = detect_heading_observations(["Chapter 12 Rings\nIntroduction"])
    assert len(rows) == 1
    assert rows[0].pdf_page == 1
    assert rows[0].title == "Chapter 12 Rings"
    assert rows[0].confidence == "medium"


def test_heading_detection_marks_toc_page_but_preserves_observation():
    text = "Contents\nChapter 1 Foundations ........ 7\nChapter 1 Foundations"
    rows = detect_heading_observations([text])
    assert len(rows) == 1
    assert rows[0].confidence == "low_toc_page"


def test_heading_detection_matches_numeric_heading_pattern():
    rows = detect_heading_observations(["2 Applications of Modules"])
    assert len(rows) == 1
    assert rows[0].title == "2 Applications of Modules"


def test_heading_detection_uses_first_twelve_lines_only():
    text = "\n".join(["noise"] * 12 + ["Chapter 3 Hidden"])
    assert detect_heading_observations([text]) == ()


def test_heading_detection_respects_page_limit():
    pages = ["Preface", "Chapter 1 Start"]
    assert detect_heading_observations(pages, max_pages=1) == ()
