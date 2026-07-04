from pathlib import Path
import argparse
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import book_pipeline as bp  # noqa: E402


def make_project() -> Path:
    project = Path(tempfile.mkdtemp(prefix="book_pipeline_storage_test_"))
    for folder in bp.PROJECT_FOLDERS:
        (project / folder).mkdir(parents=True, exist_ok=True)
    return project


class ChapterSourceAndStorageCleanupTests(unittest.TestCase):
    def test_auto_chapter_source_does_not_let_quick_start_fallback_mask_detected_rows(self) -> None:
        project = make_project()
        bp.write_csv(project / "01_plan" / "chapter_plan.csv", [{
            "unit_id": "whole_book",
            "title": "Fallback Book",
            "pdf_start": "1",
            "pdf_end": "100",
            "printed_start": "",
            "printed_end": "",
            "process_now": "yes",
            "quality": "moderate",
            "notes": "quick-start fallback; no chapter detection used",
            "detection_source": "quick_start_fallback",
            "confidence": "low",
        }], bp.CHAPTER_PLAN_FIELDS)
        bp.write_csv(project / "01_plan" / "chapter_candidates.csv", [
            {"pdf_page": "1", "detected_title": "Chapter 1", "confidence": "medium", "first_text": "Chapter 1"},
            {"pdf_page": "51", "detected_title": "Chapter 2", "confidence": "medium", "first_text": "Chapter 2"},
        ], ["pdf_page", "detected_title", "confidence", "first_text"])

        plan, preview_rows, chosen = bp.build_chapter_plan_from_source(
            project=project,
            source="auto",
            page_count=100,
            quality="moderate",
        )

        self.assertEqual(chosen, "auto_detected")
        self.assertEqual([row["title"] for row in plan], ["Chapter 1", "Chapter 2"])
        self.assertEqual([row["pdf_start"] for row in plan], [1, 51])
        self.assertEqual(len(preview_rows), 2)

    def test_cleanup_client_returns_preserves_evidence_by_default_and_can_remove_when_explicit(self) -> None:
        project = make_project()
        folder = project / "03_return_inbox" / "client" / "001__pages_p0001-p0010__moderate"
        images = folder / "images"
        images.mkdir(parents=True, exist_ok=True)
        bp.write_text_safely(folder / "full.md", "# Unit\n\n![](images/keep.png)\n")
        (images / "keep.png").write_bytes(b"keep")
        (images / "noise.png").write_bytes(b"noise")
        (folder / "source.pdf").write_bytes(b"%PDF-deadweight")
        bp.write_text_safely(folder / "middle.json", '{"dead": true}')

        args = argparse.Namespace(
            project=str(project),
            in_dir="03_return_inbox/client",
            reports_dir="07_reports",
            apply=False,
            remove_pdf_json=False,
            keep_pdf_json=False,
            keep_unreferenced_images=False,
        )
        bp.command_cleanup_client_returns(args)

        self.assertTrue((images / "keep.png").exists())
        self.assertTrue((images / "noise.png").exists())
        self.assertTrue((folder / "source.pdf").exists())
        self.assertTrue((folder / "middle.json").exists())

        dry_rows = bp.read_csv(project / "07_reports" / "client_return_storage_cleanup_report.csv")
        self.assertEqual({row["status"] for row in dry_rows}, {"would_delete"})
        self.assertEqual({row["category"] for row in dry_rows}, {"unreferenced_image"})

        args.apply = True
        bp.command_cleanup_client_returns(args)

        self.assertTrue((images / "keep.png").exists())
        self.assertFalse((images / "noise.png").exists())
        self.assertTrue((folder / "source.pdf").exists())
        self.assertTrue((folder / "middle.json").exists())

        applied_rows = bp.read_csv(project / "07_reports" / "client_return_storage_cleanup_report.csv")
        self.assertEqual({row["status"] for row in applied_rows}, {"deleted"})
        self.assertEqual(len(applied_rows), 1)

        args.remove_pdf_json = True
        args.keep_unreferenced_images = True
        bp.command_cleanup_client_returns(args)

        self.assertFalse((folder / "source.pdf").exists())
        self.assertFalse((folder / "middle.json").exists())
        evidence_rows = bp.read_csv(project / "07_reports" / "client_return_storage_cleanup_report.csv")
        self.assertEqual({row["category"] for row in evidence_rows}, {"evidence_pdf", "evidence_json"})


if __name__ == "__main__":
    unittest.main()
