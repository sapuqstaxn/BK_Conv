"""Characterize the repository-specific Section 2 helper adapters."""

from __future__ import annotations

import importlib
import inspect
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import book_pipeline


class _FakeDoc:
    def __init__(self, page_count: int) -> None:
        self.pages = [object() for _ in range(page_count)]

    def __len__(self) -> int:
        return len(self.pages)

    def __getitem__(self, index: int):
        return self.pages[index]


class Section2HelperAdapterParityTests(unittest.TestCase):
    def test_public_wrapper_signatures_remain_legacy_shapes(self) -> None:
        expected = {
            "score_toc_page": ("text",),
            "outline_to_rows": ("toc",),
            "heuristic_chapter_candidates": ("doc", "max_pages"),
        }
        for name, parameter_names in expected.items():
            self.assertEqual(
                tuple(inspect.signature(getattr(book_pipeline, name)).parameters),
                parameter_names,
                name,
            )

        self.assertEqual(
            str(inspect.signature(book_pipeline.score_toc_page)),
            "(text: 'str') -> 'int'",
        )
        self.assertEqual(
            str(inspect.signature(book_pipeline.outline_to_rows)),
            "(toc: 'list[list]') -> 'list[dict]'",
        )
        self.assertEqual(
            str(inspect.signature(book_pipeline.heuristic_chapter_candidates)),
            "(doc, max_pages: 'int | None' = None) -> 'list[dict]'",
        )

    def test_scalar_and_outline_wrappers_delegate_to_canonical_aliases(self) -> None:
        with patch.object(book_pipeline, "section2_score_toc_page", return_value=17) as score:
            self.assertEqual(book_pipeline.score_toc_page("contents"), 17)
        score.assert_called_once_with("contents")

        with patch.object(
            book_pipeline,
            "section2_legacy_outline_to_rows",
            return_value=[{"sentinel": True}],
        ) as outline:
            self.assertEqual(book_pipeline.outline_to_rows([[1, "Chapter", 3]]), [{"sentinel": True}])
        outline.assert_called_once_with([[1, "Chapter", 3]])

    def test_outline_wrapper_preserves_malformed_legacy_values(self) -> None:
        marker = object()
        rows = book_pipeline.outline_to_rows(
            [["not-an-int", "", -7], [marker, None, "p4", "ignored"], []]
        )
        self.assertEqual(
            rows,
            [
                {"index": 1, "level": "not-an-int", "title": "", "pdf_page": -7},
                {"index": 2, "level": marker, "title": None, "pdf_page": "p4"},
                {"index": 3, "level": "", "title": "", "pdf_page": ""},
            ],
        )

    def test_heuristic_adapter_limits_page_text_and_projects_canonical_rows(self) -> None:
        doc = _FakeDoc(4)
        page_texts = [
            "Chapter 1 Alpha\nBody",
            "2 Applications of Rings\nBody",
            "Chapter 3 Ignored",
            "Chapter 4 Also Ignored",
        ]
        calls = []

        def fake_get_page_text(received_doc, page_index, max_chars=None):
            calls.append((received_doc, page_index, max_chars))
            return page_texts[page_index]

        with patch.object(book_pipeline, "get_page_text", side_effect=fake_get_page_text):
            rows = book_pipeline.heuristic_chapter_candidates(doc, max_pages=2)

        self.assertEqual(calls, [(doc, 0, 2000), (doc, 1, 2000)])
        self.assertEqual(
            rows,
            [
                {
                    "pdf_page": 1,
                    "detected_title": "Chapter 1 Alpha",
                    "confidence": "medium",
                    "first_text": "Chapter 1 Alpha / Body",
                },
                {
                    "pdf_page": 2,
                    "detected_title": "2 Applications of Rings",
                    "confidence": "medium",
                    "first_text": "2 Applications of Rings / Body",
                },
            ],
        )

    def test_heuristic_adapter_delegates_detection_and_projection_aliases(self) -> None:
        doc = _FakeDoc(3)
        observations = (object(),)
        projected = [{"projected": True}]
        with (
            patch.object(book_pipeline, "get_page_text", return_value="page") as get_text,
            patch.object(
                book_pipeline,
                "section2_detect_heading_observations",
                return_value=observations,
            ) as detect,
            patch.object(
                book_pipeline,
                "section2_heading_observations_to_rows",
                return_value=projected,
            ) as project,
        ):
            self.assertIs(book_pipeline.heuristic_chapter_candidates(doc, max_pages=1), projected)

        get_text.assert_called_once_with(doc, 0, max_chars=2000)
        detect.assert_called_once_with(["page"])
        project.assert_called_once_with(observations)

    def test_section2_imports_do_not_require_optional_pymupdf(self) -> None:
        module_name = "book_pipeline_core.sections.section2_source_structure_inspection.source_adapter"
        source_adapter = importlib.import_module(module_name)
        with patch.dict(sys.modules, {"pymupdf": None, "fitz": None}):
            reloaded = importlib.reload(source_adapter)
        self.assertTrue(hasattr(reloaded, "PyMuPdfSourceAdapter"))

    def test_old_section2_structure_path_is_an_inert_tombstone(self) -> None:
        tombstone = importlib.import_module("book_pipeline_core.sections.section2_structure")
        for name in (
            "score_toc_page",
            "outline_to_rows",
            "heuristic_chapter_candidates",
            "detect_heading_observations",
            "heading_observations_to_rows",
        ):
            self.assertNotIn(name, vars(tombstone))

        package_dir = Path(book_pipeline.__file__).resolve().parent / "book_pipeline_core" / "sections" / "section2_structure"
        init_text = (package_dir / "__init__.py").read_text(encoding="utf-8")
        contract_text = (package_dir / "CONTRACT.md").read_text(encoding="utf-8")
        for text in (init_text, contract_text):
            self.assertIn("superseded_inert", text)
            self.assertIn("active", text.lower())
            self.assertIn("none", text.lower())
            self.assertIn("section2_source_structure_inspection", text)
        self.assertIn("aliases, re-exports, and integration surface", contract_text.lower())


if __name__ == "__main__":
    unittest.main()
