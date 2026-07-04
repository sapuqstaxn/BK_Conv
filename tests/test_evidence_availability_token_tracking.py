from pathlib import Path
import argparse
import csv
import os
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import book_pipeline as bp  # noqa: E402


def make_project() -> Path:
    project = Path(tempfile.mkdtemp(prefix="book_pipeline_345_test_"))
    for folder in bp.PROJECT_FOLDERS:
        (project / folder).mkdir(parents=True, exist_ok=True)
    return project


def write_upload_manifest(project: Path, page_count: str = "10") -> None:
    fields = [
        "upload_index", "batch_id", "chunk_id", "unit_id", "title", "pdf_start", "pdf_end",
        "page_count", "quality", "expected_pdf_name", "process_status", "upload_method",
        "api_task_id", "api_state", "api_error", "return_path", "normalized_path",
    ]
    row = {
        "upload_index": "001",
        "batch_id": "batch_001",
        "chunk_id": "001__pages_p0001-p0010__moderate",
        "unit_id": "pages",
        "title": "Pages",
        "pdf_start": "1",
        "pdf_end": "10",
        "page_count": page_count,
        "quality": "moderate",
        "expected_pdf_name": "001__pages_p0001-p0010__moderate.pdf",
        "process_status": "queued",
        "upload_method": "api",
        "api_task_id": "",
        "api_state": "",
        "api_error": "",
        "return_path": "",
        "normalized_path": "",
    }
    bp.write_csv(project / "01_plan" / "upload_manifest.csv", [row], fields)
    batch = project / "02_upload_queue" / "batch_001"
    batch.mkdir(parents=True, exist_ok=True)
    (batch / row["expected_pdf_name"]).write_bytes(b"%PDF trial")


class EvidenceAvailabilityAndTokenTrackingTests(unittest.TestCase):
    def test_evidence_availability_reports_roles(self) -> None:
        project = make_project()
        source = project / "fixture"
        (source / "images").mkdir(parents=True)
        bp.write_text_safely(source / "full.md", "# Unit\n\nHello\n")
        bp.write_text_safely(source / "content_list.json", '[{"type":"text","text":"Hello","page_idx":0,"bbox":[1,2,3,4]}]')
        bp.write_text_safely(source / "content_list_v2.json", '[]')
        bp.write_text_safely(source / "model.json", '[]')
        bp.write_text_safely(source / "layout.json", '[]')
        bp.write_text_safely(source / "block_list.json", '[]')
        (source / "origin.pdf").write_bytes(b"%PDF")
        (source / "layout.pdf").write_bytes(b"%PDF")
        (source / "span.pdf").write_bytes(b"%PDF")
        (source / "origin_file.html").write_text("<html></html>", encoding="utf-8")
        (source / "images" / "img.jpg").write_bytes(b"jpg")

        row = bp.evidence_availability_row(project, "fixture", source, source / "full.md", source / "origin.pdf")
        self.assertEqual(row["has_markdown"], "yes")
        self.assertEqual(row["has_content_list_json"], "yes")
        self.assertEqual(row["has_content_list_v2_json"], "yes")
        self.assertEqual(row["has_model_json"], "yes")
        self.assertEqual(row["has_layout_json"], "yes")
        self.assertEqual(row["has_block_list_json"], "yes")
        self.assertEqual(row["has_source_pdf"], "yes")
        self.assertEqual(row["has_layout_pdf"], "yes")
        self.assertEqual(row["has_span_pdf"], "yes")
        self.assertEqual(row["has_origin_html"], "yes")
        self.assertEqual(row["evidence_strength"], "markdown_json_pdf")

    def test_token_env_misuse_error_is_clear(self) -> None:
        args = argparse.Namespace(token_env="x" * 60 + ".token", token_value="", token_file="")
        with self.assertRaises(SystemExit) as cm:
            bp.require_mineru_token(args)
        self.assertIn("token value was entered", str(cm.exception))

    def test_token_usage_tracking_is_non_secret_and_counts_pages(self) -> None:
        project = make_project()
        args = argparse.Namespace(
            token_label="test_token",
            token_env="MINERU_API_TOKEN",
            token_value="",
            token_file="",
            token_page_limit=100,
            token_expires_on="2026-12-31",
        )
        token = "secret-token-value"
        rows = [
            {"submit_status": "submitted", "upload_status": "uploaded", "estimated_pages": "12"},
            {"submit_status": "submitted", "upload_status": "uploaded", "estimated_pages": "8"},
        ]
        bp.write_token_usage_row(project, args, token, rows)
        usage = bp.read_csv(project / "07_reports" / "mineru_token_usage.csv")
        self.assertEqual(len(usage), 1)
        self.assertEqual(usage[0]["token_label"], "test_token")
        self.assertEqual(usage[0]["submitted_pages"], "20")
        self.assertNotIn(token, str(usage[0]))

        status = bp.read_csv(project / "07_reports" / "mineru_token_status.csv")
        self.assertEqual(status[0]["tracked_pages_used"], "20")
        self.assertEqual(status[0]["estimated_remaining_pages"], "80")


if __name__ == "__main__":
    unittest.main()
