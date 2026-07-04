from pathlib import Path
import argparse
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import book_pipeline as bp  # noqa: E402


UPLOAD_FIELDS = [
    "upload_index", "batch_id", "chunk_id", "unit_id", "title", "pdf_start", "pdf_end",
    "page_count", "quality", "expected_pdf_name", "process_status", "upload_method",
    "api_task_id", "api_state", "api_error", "return_path", "normalized_path",
]


def make_project() -> Path:
    project = Path(tempfile.mkdtemp(prefix="book_pipeline_api_test_"))
    for folder in bp.PROJECT_FOLDERS:
        (project / folder).mkdir(parents=True, exist_ok=True)
    return project


def write_upload_manifest(project: Path) -> None:
    bp.write_csv(project / "01_plan" / "upload_manifest.csv", [{
        "upload_index": "001",
        "batch_id": "batch_001",
        "chunk_id": "001__pages_p0001-p0010__moderate",
        "unit_id": "pages",
        "title": "Pages",
        "pdf_start": "1",
        "pdf_end": "10",
        "page_count": "10",
        "quality": "moderate",
        "expected_pdf_name": "001__pages_p0001-p0010__moderate.pdf",
        "process_status": "queued",
        "upload_method": "api",
        "api_task_id": "",
        "api_state": "",
        "api_error": "",
        "return_path": "",
        "normalized_path": "",
    }], UPLOAD_FIELDS)


class MineruApiEvidenceTests(unittest.TestCase):
    def test_data_id_preserves_upload_identity_dialect(self) -> None:
        row = {"chunk_id": "020__references__p0444-p0449__moderate"}
        self.assertEqual(bp.mineru_data_id_from_upload_row(row), "020__references__p0444-p0449__moderate")

    def test_fetch_local_zip_normalize_and_index_evidence(self) -> None:
        project = make_project()
        write_upload_manifest(project)

        zip_source_dir = project / "_fixture_zip_source"
        (zip_source_dir / "images").mkdir(parents=True)
        bp.write_text_safely(zip_source_dir / "full.md", "# Unit\n\n![](images/keep.png)\n")
        (zip_source_dir / "images" / "keep.png").write_bytes(b"keep")
        (zip_source_dir / "images" / "noise.png").write_bytes(b"noise")
        bp.write_text_safely(zip_source_dir / "001_model.json", '[{"label":"text"}]')
        bp.write_text_safely(zip_source_dir / "001_middle.json", '{"pdf_info": []}')
        bp.write_text_safely(
            zip_source_dir / "001_content_list.json",
            '[{"type":"text","text":"Heading","text_level":1,"page_idx":0},'
            '{"type":"image","img_path":"images/keep.png","page_idx":1}]'
        )
        (zip_source_dir / "001_layout.pdf").write_bytes(b"%PDF-layout")
        (zip_source_dir / "001_span.pdf").write_bytes(b"%PDF-span")

        zip_path = project / "_fixture_return.zip"
        with zipfile.ZipFile(zip_path, "w") as z:
            for item in zip_source_dir.rglob("*"):
                if item.is_file():
                    z.write(item, item.relative_to(zip_source_dir).as_posix())

        bp.write_csv(project / "07_reports" / "mineru_api_results.csv", [{
            "api_batch_id": "api_batch_001",
            "file_name": "001__pages_p0001-p0010__moderate.pdf",
            "data_id": "001__pages_p0001-p0010__moderate",
            "state": "done",
            "err_msg": "",
            "full_zip_url": str(zip_path),
            "extracted_pages": "",
            "total_pages": "",
            "start_time": "",
            "poll_status": "ok",
            "trace_id": "",
            "result_json_path": "",
            "polled_at": "",
        }], bp.MINERU_API_RESULT_FIELDS)

        bp.command_mineru_api_fetch(argparse.Namespace(
            project=str(project),
            results_csv="",
            include_not_done=False,
            overwrite=True,
            timeout=30,
        ))

        fetch_rows = bp.read_csv(project / "07_reports" / "mineru_api_fetch_report.csv")
        self.assertEqual(fetch_rows[0]["status"], "ok")
        self.assertTrue((project / fetch_rows[0]["full_md_path"]).exists())

        bp.command_normalize_api_returns(argparse.Namespace(
            project=str(project),
            in_dir="03_return_inbox/api",
            out_dir="04_normalized_mineru",
            reports_dir="07_reports",
            overwrite=True,
        ))

        normalized = project / "04_normalized_mineru" / "001__pages_p0001-p0010__moderate"
        self.assertTrue((normalized / "001__pages_p0001-p0010__moderate.md").exists())
        self.assertTrue((normalized / "_mineru_evidence.json").exists())
        self.assertTrue(any((normalized / "images").iterdir()))

        bp.command_index_mineru_evidence(argparse.Namespace(
            project=str(project),
            in_dir="03_return_inbox/api",
            reports_dir="07_reports",
            include_client=False,
        ))

        evidence_rows = bp.read_csv(project / "07_reports" / "mineru_evidence_index.csv")
        self.assertEqual(evidence_rows[0]["data_id"], "001__pages_p0001-p0010__moderate")
        self.assertTrue(evidence_rows[0]["content_list_json"].endswith("001_content_list.json"))

        block_rows = bp.read_csv(project / "07_reports" / "mineru_page_block_inventory.csv")
        self.assertTrue(any(row["type"] == "image" and row["img_path"] == "images/keep.png" for row in block_rows))

        image_rows = bp.read_csv(project / "07_reports" / "mineru_image_inventory.csv")
        statuses = {row["status"] for row in image_rows}
        self.assertIn("referenced", statuses)
        self.assertIn("unreferenced_by_md_or_json", statuses)


if __name__ == "__main__":
    unittest.main()
