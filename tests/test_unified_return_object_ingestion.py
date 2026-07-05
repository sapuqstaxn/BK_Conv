import argparse
import csv
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

import book_pipeline as bp


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fields})


def read_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


class UnifiedReturnObjectIngestionTests(unittest.TestCase):
    def make_project(self) -> Path:
        root = Path(tempfile.mkdtemp(prefix="book_pipeline_return_object_"))
        for rel in ["01_plan", "02_upload_queue", "03_return_inbox", "04_normalized_mineru", "07_reports"]:
            (root / rel).mkdir(parents=True, exist_ok=True)
        rows = [
            {
                "upload_index": "001",
                "chunk_id": "001__pages_p0001-p0010__pristine",
                "expected_pdf_name": "001__pages_p0001-p0010__pristine.pdf",
                "unit_id": "pages",
                "pdf_start": "1",
                "pdf_end": "10",
                "quality": "pristine",
                "process_status": "queued",
            },
            {
                "upload_index": "002",
                "chunk_id": "002__pages_p0011-p0020__pristine",
                "expected_pdf_name": "002__pages_p0011-p0020__pristine.pdf",
                "unit_id": "pages",
                "pdf_start": "11",
                "pdf_end": "20",
                "quality": "pristine",
                "process_status": "queued",
            },
        ]
        fields = [
            "upload_index", "chunk_id", "expected_pdf_name", "unit_id",
            "pdf_start", "pdf_end", "quality", "process_status",
        ]
        write_csv(root / "01_plan" / "upload_manifest.csv", rows, fields)
        return root

    def test_web_json_zip_is_member_level_partial_return(self) -> None:
        project = self.make_project()
        source_zip = project / "web_json_export.zip"
        member = "MinerU_markdown_001__pages_p0001-p0010__pristine_content_list.json"
        with zipfile.ZipFile(source_zip, "w") as zf:
            zf.writestr(member, json.dumps([{"type": "text", "text": "hello"}]))

        bp.command_ingest_returns(argparse.Namespace(
            project=str(project),
            source=str(source_zip),
            kind="auto",
            book_id=None,
            overwrite=True,
            normalize=False,
            copy_script=False,
        ))
        bp.command_section3_return_status(argparse.Namespace(project=str(project)))

        coverage = {r["chunk_id"]: r for r in read_csv(project / "07_reports" / "section3_upload_coverage.csv")}
        self.assertEqual(coverage["001__pages_p0001-p0010__pristine"]["return_shape"], "json_only")
        self.assertEqual(coverage["001__pages_p0001-p0010__pristine"]["retry_reason_code"], "WEB_JSON_WITHOUT_MD")
        self.assertEqual(coverage["001__pages_p0001-p0010__pristine"]["best_source_adapter"], "web")
        self.assertEqual(coverage["002__pages_p0011-p0020__pristine"]["current_return_status"], "missing_return_and_upload_pdf")

        groups = read_csv(project / "07_reports" / "section3_return_groups.csv")
        self.assertTrue(any(r["source_adapter"] == "web" and r["artifact_mode"] == "json" for r in groups))

    def test_client_pdf_suffix_folder_resolves_to_upload_scheme(self) -> None:
        project = self.make_project()
        folder = project / "03_return_inbox" / "client" / "001__pages_p0001-p0010__pristine.pdf-a60d25f8-f2c3-4db8-932b-bd4708d03239"
        (folder / "images").mkdir(parents=True, exist_ok=True)
        (folder / "full.md").write_text("# full\n", encoding="utf-8")
        (folder / "001_middle.json").write_text("{}", encoding="utf-8")

        bp.command_section3_return_status(argparse.Namespace(project=str(project)))

        coverage = {r["chunk_id"]: r for r in read_csv(project / "07_reports" / "section3_upload_coverage.csv")}
        row = coverage["001__pages_p0001-p0010__pristine"]
        self.assertEqual(row["best_source_adapter"], "client")
        self.assertEqual(row["return_shape"], "full_evidence")
        self.assertEqual(row["current_return_status"], "return_available")

    def test_api_retry_failed_and_chunks_selects_only_requested_failed_chunk(self) -> None:
        project = self.make_project()
        upload_dir = project / "02_upload_queue"
        (upload_dir / "001__pages_p0001-p0010__pristine.pdf").write_bytes(b"%PDF-1.4")
        (upload_dir / "002__pages_p0011-p0020__pristine.pdf").write_bytes(b"%PDF-1.4")
        rows = read_csv(project / "01_plan" / "upload_manifest.csv")
        rows[0]["api_state"] = "failed"
        rows[1]["api_state"] = "done"
        fields = list(rows[0].keys())
        write_csv(project / "01_plan" / "upload_manifest.csv", rows, fields)

        selected = bp.selected_upload_rows_for_mineru_api(project, argparse.Namespace(
            retry_failed=True,
            only_missing=False,
            chunks="001__pages_p0001-p0010__pristine",
            limit=0,
            start_index="",
            end_index="",
        ))
        self.assertEqual(len(selected), 1)
        self.assertEqual(selected[0][3], "001__pages_p0001-p0010__pristine")

    def test_cross_folder_incoming_client_folder_is_detected_by_content(self) -> None:
        project = self.make_project()
        folder = project / "03_return_inbox" / "incoming" / "001__pages_p0001-p0010__pristine.pdf-a60d25f8-f2c3-4db8-932b-bd4708d03239"
        (folder / "images").mkdir(parents=True, exist_ok=True)
        (folder / "full.md").write_text("# full\n", encoding="utf-8")
        (folder / "001_content_list.json").write_text("[]", encoding="utf-8")

        bp.command_section3_return_status(argparse.Namespace(project=str(project)))
        coverage = {r["chunk_id"]: r for r in read_csv(project / "07_reports" / "section3_upload_coverage.csv")}
        row = coverage["001__pages_p0001-p0010__pristine"]
        self.assertEqual(row["return_shape"], "full_evidence")
        self.assertEqual(row["best_source_adapter"], "client")
        self.assertEqual(row["current_return_status"], "return_available")

    def test_missing_return_without_section2_pdf_is_blocked_not_api_recommended(self) -> None:
        project = self.make_project()
        bp.command_section3_return_status(argparse.Namespace(project=str(project)))
        coverage = {r["chunk_id"]: r for r in read_csv(project / "07_reports" / "section3_upload_coverage.csv")}
        row = coverage["001__pages_p0001-p0010__pristine"]
        self.assertEqual(row["current_return_status"], "missing_return_and_upload_pdf")
        self.assertEqual(row["upload_pdf_status"], "missing")
        self.assertEqual(row["retry_status"], "blocked_missing_upload_pdf")

    def test_api_done_zip_missing_markdown_is_not_counted_as_passed(self) -> None:
        project = self.make_project()
        (project / "02_upload_queue" / "001__pages_p0001-p0010__pristine.pdf").write_bytes(b"%PDF-1.4")
        api_batch_id = "batch_bad"
        data_id = "001__pages_p0001-p0010__pristine"
        return_dir = project / "03_return_inbox" / "api" / api_batch_id / data_id
        return_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(return_dir / "original_return.zip", "w") as zf:
            zf.writestr("images/only.png", b"not a real png but enough for member inventory")
        bp.write_csv(project / "07_reports" / "mineru_api_results.csv", [{
            "api_batch_id": api_batch_id,
            "file_name": f"{data_id}.pdf",
            "data_id": data_id,
            "state": "done",
            "err_msg": "",
            "full_zip_url": "https://example.invalid/return.zip",
            "extracted_pages": "",
            "total_pages": "",
            "start_time": "",
            "poll_status": "ok",
            "trace_id": "",
            "result_json_path": "",
            "polled_at": "",
        }], bp.MINERU_API_RESULT_FIELDS)

        summary = bp.section3_write_return_status_reports(project, source_command="test")
        coverage = {r["chunk_id"]: r for r in read_csv(project / "07_reports" / "section3_upload_coverage.csv")}
        row = coverage[data_id]
        self.assertEqual(row["current_return_status"], "failed")
        self.assertEqual(row["api_zip_status"], "missing_markdown")
        self.assertEqual(row["api_zip_error_code"], "API_ZIP_MISSING_MARKDOWN")
        self.assertLess(int(summary["passed"]), int(summary["total"]))

        audit = read_csv(project / "07_reports" / "section3_api_artifact_audit.csv")
        self.assertTrue(any(r["chunk_id"] == data_id and r["artifact_status"] == "failed" for r in audit))

    def test_api_valid_zip_not_extracted_is_transport_only(self) -> None:
        project = self.make_project()
        (project / "02_upload_queue" / "001__pages_p0001-p0010__pristine.pdf").write_bytes(b"%PDF-1.4")
        api_batch_id = "batch_ready"
        data_id = "001__pages_p0001-p0010__pristine"
        return_dir = project / "03_return_inbox" / "api" / api_batch_id / data_id
        return_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(return_dir / "original_return.zip", "w") as zf:
            zf.writestr("full.md", "# ok\n")
            zf.writestr("middle.json", "{}")
        bp.write_csv(project / "07_reports" / "mineru_api_results.csv", [{
            "api_batch_id": api_batch_id,
            "file_name": f"{data_id}.pdf",
            "data_id": data_id,
            "state": "done",
            "err_msg": "",
            "full_zip_url": "https://example.invalid/return.zip",
            "extracted_pages": "",
            "total_pages": "",
            "start_time": "",
            "poll_status": "ok",
            "trace_id": "",
            "result_json_path": "",
            "polled_at": "",
        }], bp.MINERU_API_RESULT_FIELDS)

        bp.section3_write_return_status_reports(project, source_command="test")
        coverage = {r["chunk_id"]: r for r in read_csv(project / "07_reports" / "section3_upload_coverage.csv")}
        row = coverage[data_id]
        self.assertEqual(row["current_return_status"], "return_transport_only")
        self.assertEqual(row["api_zip_status"], "valid")
        self.assertEqual(row["api_zip_required_files_status"], "zip_valid_not_extracted")



    def test_api_zip_invalid_prefers_refetch_not_resubmit(self) -> None:
        project = self.make_project()
        data_id = "001__pages_p0001-p0010__pristine"
        (project / "02_upload_queue" / f"{data_id}.pdf").write_bytes(b"%PDF-1.4")
        source_zip = project / "_source_good.zip"
        with zipfile.ZipFile(source_zip, "w") as zf:
            zf.writestr("full.md", "# ok\n")
            zf.writestr("middle.json", "{}")
        rows = read_csv(project / "01_plan" / "upload_manifest.csv")
        rows[0]["api_state"] = "done"
        rows[0]["api_batch_id"] = "batch_manifest"
        rows[0]["api_full_zip_url"] = str(source_zip)
        fields = list(rows[0].keys())
        write_csv(project / "01_plan" / "upload_manifest.csv", rows, fields)

        bad_dir = project / "03_return_inbox" / "api" / "batch_manifest" / data_id
        bad_dir.mkdir(parents=True, exist_ok=True)
        (bad_dir / "original_return.zip").write_bytes(b"not a zip")

        bp.section3_write_return_status_reports(project, source_command="test")
        coverage = {r["chunk_id"]: r for r in read_csv(project / "07_reports" / "section3_upload_coverage.csv")}
        self.assertEqual(coverage[data_id]["current_return_status"], "failed")
        self.assertEqual(coverage[data_id]["retry_status"], "api_refetch_available")
        self.assertEqual(
            bp.section3_chunks_for_api_artifact_refetch(project, argparse.Namespace(chunks="", limit=0)),
            [data_id],
        )
        self.assertEqual(
            bp.section3_chunks_for_api_return_coverage(project, argparse.Namespace(chunks="", limit=0, retry_failed=False, only_missing=False)),
            [],
        )

    def test_api_fetch_can_refetch_from_manifest_url_and_clear_bad_zip(self) -> None:
        project = self.make_project()
        data_id = "001__pages_p0001-p0010__pristine"
        source_zip = project / "_source_good.zip"
        with zipfile.ZipFile(source_zip, "w") as zf:
            zf.writestr("full.md", "# ok\n")
            zf.writestr("middle.json", "{}")
        rows = read_csv(project / "01_plan" / "upload_manifest.csv")
        rows[0]["api_state"] = "done"
        rows[0]["api_batch_id"] = "batch_manifest"
        rows[0]["api_full_zip_url"] = str(source_zip)
        fields = list(rows[0].keys())
        write_csv(project / "01_plan" / "upload_manifest.csv", rows, fields)

        bad_dir = project / "03_return_inbox" / "api" / "batch_manifest" / data_id
        bad_dir.mkdir(parents=True, exist_ok=True)
        (bad_dir / "original_return.zip").write_bytes(b"not a zip")
        (bad_dir / "extracted").mkdir()

        bp.command_mineru_api_fetch(argparse.Namespace(
            project=str(project),
            results_csv="",
            include_not_done=False,
            overwrite=True,
            clear_degenerate=True,
            chunks=data_id,
            timeout=900,
        ))

        self.assertTrue((bad_dir / "extracted" / "full.md").exists())
        coverage = {r["chunk_id"]: r for r in read_csv(project / "07_reports" / "section3_upload_coverage.csv")}
        self.assertEqual(coverage[data_id]["current_return_status"], "return_available")
        self.assertEqual(coverage[data_id]["api_zip_required_files_status"], "complete")


if __name__ == "__main__":
    unittest.main()
