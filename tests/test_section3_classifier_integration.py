from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import book_pipeline as bp  # noqa: E402
from book_pipeline_core.sections.section3_conversion_exchange import legacy_row_adapters  # noqa: E402


UPLOAD_FIELDS = [
    "upload_index", "batch_id", "chunk_id", "unit_id", "title", "pdf_start", "pdf_end",
    "page_count", "quality", "expected_pdf_name", "process_status", "upload_method",
    "api_task_id", "api_state", "api_error", "return_path", "normalized_path",
    "api_batch_id", "api_full_zip_url",
]


def make_project() -> Path:
    project = Path(tempfile.mkdtemp(prefix="book_pipeline_section3_classifier_integration_"))
    for folder in bp.PROJECT_FOLDERS:
        (project / folder).mkdir(parents=True, exist_ok=True)
    return project


def write_upload_row(project: Path, *, page_count: int = 100, upload_pdf: bool = True) -> dict:
    chunk_id = f"001__mineru_p0001-p{page_count:04d}__moderate"
    pdf_name = chunk_id + ".pdf"
    row = {
        "upload_index": "001",
        "batch_id": "batch_001",
        "chunk_id": chunk_id,
        "unit_id": chunk_id,
        "title": "Chunk 1",
        "pdf_start": "1",
        "pdf_end": str(page_count),
        "page_count": str(page_count),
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
    }
    bp.write_csv(project / "01_plan" / "upload_manifest.csv", [row], UPLOAD_FIELDS)
    if upload_pdf:
        pdf_path = project / "02_upload_queue" / "batch_001" / pdf_name
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        pdf_path.write_bytes(b"%PDF-dummy")
    return row


class Section3ClassifierIntegrationTests(unittest.TestCase):
    def test_task_state_report_surfaces_done_missing_result_url_middle_state(self) -> None:
        project = make_project()
        row = write_upload_row(project)
        bp.write_csv(project / "07_reports" / "mineru_api_results.csv", [{
            "api_batch_id": "api_batch",
            "file_name": row["expected_pdf_name"],
            "data_id": row["chunk_id"],
            "state": "done",
            "err_msg": "",
            "full_zip_url": "",
            "extracted_pages": "",
            "total_pages": "100",
            "start_time": "",
            "poll_status": "ok",
            "trace_id": "",
            "result_json_path": "",
            "polled_at": "2026-07-09T00:00:00",
        }], bp.MINERU_API_RESULT_FIELDS)

        rows = bp.section3_write_api_task_state_report(project)

        self.assertEqual(rows[0]["task_state_status"], "done_missing_result_url")
        self.assertEqual(bp.section3_legacy_task_state_status("done", full_zip_url=""), "done_missing_result_url")

    def test_page_coverage_report_uses_classifier_but_preserves_legacy_labels(self) -> None:
        project = make_project()
        row = write_upload_row(project)
        bp.write_csv(project / "07_reports" / "mineru_api_results.csv", [{
            "api_batch_id": "api_batch",
            "file_name": row["expected_pdf_name"],
            "data_id": row["chunk_id"],
            "state": "done",
            "err_msg": "",
            "full_zip_url": "https://example.invalid/full.zip",
            "extracted_pages": "0",
            "total_pages": "",
            "start_time": "",
            "poll_status": "ok",
            "trace_id": "",
            "result_json_path": "",
            "polled_at": "2026-07-09T00:00:00",
        }], bp.MINERU_API_RESULT_FIELDS)

        rows = bp.section3_write_api_page_coverage_report(project)

        self.assertEqual(rows[0]["coverage_status"], "unknown")
        self.assertEqual(rows[0]["missing_page_count_estimate"], "")

    def test_done_with_url_and_unfetched_truncated_progress_still_refetches_not_retry(self) -> None:
        project = make_project()
        row = write_upload_row(project)
        bp.write_csv(project / "07_reports" / "mineru_api_results.csv", [{
            "api_batch_id": "api_batch",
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
            "polled_at": "2026-07-09T00:00:00",
        }], bp.MINERU_API_RESULT_FIELDS)

        bp.section3_write_return_status_reports(project, source_command="test")
        recovery = bp.read_csv(bp.section3_api_recovery_classes_path(project))

        self.assertEqual(recovery[0]["coverage_status"], "truncated")
        self.assertEqual(recovery[0]["recovery_class"], "download_refetch")
        self.assertEqual(recovery[0]["next_action"], "clear_and_refetch_zip")

    def test_valid_artifact_with_truncated_coverage_is_not_blind_download_logic(self) -> None:
        coverage_row = {
            "chunk_id": "001__mineru_p0001-p0100__moderate",
            "page_start": "1",
            "page_end": "100",
            "page_count": "100",
            "upload_pdf_status": "available",
            "current_return_status": "return_available",
            "return_shape": "full_evidence",
            "api_task_status": "done",
            "api_result_url_status": "available",
            "api_zip_status": "ok",
            "api_zip_required_files_status": "ok",
            "normalized_status": "missing",
            "evidence_status": "missing",
            "retry_status": "",
            "retry_reason_code": "",
        }
        page_row = {
            "chunk_id": coverage_row["chunk_id"],
            "coverage_status": "truncated",
            "expected_page_count": "100",
            "observed_page_count": "80",
        }

        values = bp.section3_legacy_recovery_report_values(coverage_row, page_row)

        self.assertEqual(values["recovery_class"], "section3_repartition_required")
        self.assertEqual(values["auto_action_allowed"], "manual_confirmation_required")

    def test_gap_codes_leave_handles_for_unfinished_api_one_button_states(self) -> None:
        active_row = {"api_task_status": "running", "api_result_url_status": "", "upload_pdf_status": "available"}
        missing_row = {
            "current_return_status": "missing",
            "upload_pdf_status": "available",
            "page_count": "100",
        }

        self.assertEqual(
            legacy_row_adapters.legacy_api_state_gap_code(active_row),
            "S3-LH-014:active_api_state_without_timeout_policy",
        )
        self.assertEqual(
            bp.section3_legacy_api_state_gap_code(missing_row),
            "S3-LH-015:missing_return_needs_reupload_then_download_plan",
        )


if __name__ == "__main__":
    unittest.main()
