
import argparse
import csv
import tempfile
import unittest
from pathlib import Path

import book_pipeline as bp


UPLOAD_FIELDS = [
    "upload_index", "batch_id", "chunk_id", "unit_id", "title", "pdf_start", "pdf_end",
    "page_count", "quality", "expected_pdf_name", "process_status", "upload_method",
    "api_task_id", "api_state", "api_error", "return_path", "normalized_path", "api_batch_id", "api_full_zip_url",
]


def make_project() -> Path:
    project = Path(tempfile.mkdtemp(prefix="book_pipeline_section3_partition_"))
    for folder in bp.PROJECT_FOLDERS:
        (project / folder).mkdir(parents=True, exist_ok=True)
    return project


def write_upload_rows(project: Path, page_counts: list[int]) -> list[dict]:
    rows = []
    start = 1
    for idx, pages in enumerate(page_counts, start=1):
        end = start + pages - 1
        chunk_id = f"{idx:03d}__mineru_p{start:04d}-p{end:04d}__moderate"
        batch_id = "batch_001"
        pdf_name = chunk_id + ".pdf"
        pdf_path = project / "02_upload_queue" / batch_id / pdf_name
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        pdf_path.write_bytes(b"%PDF-dummy")
        rows.append({
            "upload_index": f"{idx:03d}",
            "batch_id": batch_id,
            "chunk_id": chunk_id,
            "unit_id": chunk_id,
            "title": f"Chunk {idx}",
            "pdf_start": str(start),
            "pdf_end": str(end),
            "page_count": str(pages),
            "quality": "moderate",
            "expected_pdf_name": pdf_name,
            "process_status": "queued",
            "upload_method": "api",
            "api_task_id": "",
            "api_state": "",
            "api_error": "",
            "return_path": "",
            "normalized_path": "",
            "api_batch_id": "",
            "api_full_zip_url": "",
        })
        start = end + 1
    bp.write_csv(project / "01_plan" / "upload_manifest.csv", rows, UPLOAD_FIELDS)
    return rows


class Section3PartitionTokenRecoveryTests(unittest.TestCase):
    def test_api_request_batches_group_by_page_budget_not_just_file_count(self) -> None:
        project = make_project()
        write_upload_rows(project, [60, 70, 80, 30])
        args = argparse.Namespace(
            max_files=50,
            target_pages_per_api_batch=200,
            max_pages_per_api_batch=240,
            token_page_budget=0,
            token_label="tok",
            token_env="MINERU_API_TOKEN",
            run_mode="sequence",
        )
        selected = bp.selected_upload_rows_for_mineru_api(project, argparse.Namespace(**vars(args), limit=0, chunks="", start_index="", end_index="", only_missing=False, retry_failed=False))
        info = bp.section3_write_api_planning_reports(project, selected, args, run_scope="upload-queue", source_command="test")
        batches = bp.read_csv(bp.section3_api_request_batch_plan_path(project))
        self.assertEqual(len(info["groups"]), 2)
        self.assertEqual([r["total_pages"] for r in batches], ["210", "30"])
        self.assertTrue(all(int(r["chunk_count"]) <= 50 for r in batches))

    def test_token_page_budget_selects_only_chunks_that_fit_current_token(self) -> None:
        project = make_project()
        write_upload_rows(project, [100, 100, 100])
        args = argparse.Namespace(limit=0, chunks="", start_index="", end_index="", only_missing=False, retry_failed=False, token_page_budget=200)
        selected = bp.selected_upload_rows_for_mineru_api(project, args)
        self.assertEqual(len(selected), 2)
        self.assertEqual(sum(bp.section3_selected_page_count(row) for _i, row, _p, _d in selected), 200)

    def test_truncated_done_api_progress_becomes_download_refetch_not_token_retry(self) -> None:
        project = make_project()
        rows = write_upload_rows(project, [100])
        row = rows[0]
        bp.write_csv(project / "07_reports" / "mineru_api_results.csv", [{
            "api_batch_id": "batch_api",
            "file_name": row["expected_pdf_name"],
            "data_id": row["chunk_id"],
            "state": "done",
            "err_msg": "",
            "full_zip_url": "https://example.invalid/full.zip",
            "extracted_pages": "80",
            "total_pages": "100",
            "start_time": "",
            "poll_status": "ok",
            "trace_id": "",
            "result_json_path": "",
            "polled_at": "2026-07-06T00:00:00",
        }], bp.MINERU_API_RESULT_FIELDS)
        bp.section3_write_return_status_reports(project, source_command="test")
        recovery = bp.read_csv(bp.section3_api_recovery_classes_path(project))
        self.assertEqual(recovery[0]["coverage_status"], "truncated")
        self.assertEqual(recovery[0]["recovery_class"], "download_refetch")
        self.assertEqual(recovery[0]["next_action"], "clear_and_refetch_zip")
        self.assertEqual(recovery[0]["auto_action_allowed"], "yes")

    def test_submit_dry_run_caps_api_request_batches_at_50_files(self) -> None:
        project = make_project()
        write_upload_rows(project, [1] * 51)
        args = argparse.Namespace(
            project=str(project),
            token_env="MINERU_API_TOKEN",
            token_value="",
            token_file="",
            token_label="tok",
            token_page_limit=1000,
            token_page_budget=0,
            token_expires_on="",
            model_version="vlm",
            language="",
            is_ocr="auto",
            enable_formula="auto",
            enable_table="auto",
            extra_formats="",
            max_files=99,
            target_pages_per_api_batch=200,
            max_pages_per_api_batch=240,
            limit=0,
            start_index="",
            end_index="",
            only_missing=False,
            retry_failed=False,
            chunks="",
            dry_run=True,
            timeout=90,
            upload_timeout=900,
        )
        bp.command_mineru_api_submit(args)
        batches = bp.read_csv(bp.section3_api_request_batch_plan_path(project))
        self.assertEqual(len(batches), 2)
        self.assertEqual([r["chunk_count"] for r in batches], ["50", "1"])


if __name__ == "__main__":
    unittest.main()
