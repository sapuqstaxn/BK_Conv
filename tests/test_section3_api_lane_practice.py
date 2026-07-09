import tempfile
import unittest
from pathlib import Path

import book_pipeline as bp
from book_pipeline_core.sections.section3_conversion_exchange.api_lane_practice import (
    ApiLanePracticeConfidence,
    ApiLanePracticeMode,
    build_api_lane_debug_question_rows,
    build_api_lane_practice_rows,
    summarize_api_lane_practice_rows,
)
from book_pipeline_core.sections.section3_conversion_exchange.api_recovery_preview import (
    build_api_recovery_preview_rows,
)


def coverage_row(**overrides):
    row = {
        "chunk_id": "003__mineru_p0081-p0120__moderate",
        "upload_index": "003",
        "page_start": "81",
        "page_end": "120",
        "upload_pdf_status": "available",
        "current_return_status": "return_transport_only",
        "api_task_status": "done",
        "api_result_url_status": "available",
        "api_zip_status": "not_fetched",
        "api_zip_required_files_status": "",
        "normalized_status": "",
        "evidence_status": "",
        "retry_status": "",
        "retry_reason_code": "",
    }
    row.update(overrides)
    return row


class Section3ApiLanePracticeTests(unittest.TestCase):
    def test_rehearsal_row_records_known_movement_without_apply(self):
        preview_rows = build_api_recovery_preview_rows(
            [coverage_row()],
            page_coverage_rows=[{"chunk_id": "003__mineru_p0081-p0120__moderate", "coverage_status": "not_available"}],
            task_state_rows=[{"chunk_id": "003__mineru_p0081-p0120__moderate", "api_state": "done", "full_zip_url_status": "available"}],
            project_id="qedcalc",
        )

        rows = build_api_lane_practice_rows(preview_rows, pipeline_version="test", generated_at="now")
        self.assertEqual(len(rows), 1)
        row = rows[0]

        self.assertEqual(row["practice_mode"], ApiLanePracticeMode.REHEARSAL.value)
        self.assertEqual(row["confidence"], ApiLanePracticeConfidence.STABLE.value)
        self.assertIn("api_acquire_return_artifacts", row["movement_ids"])
        self.assertIn("api_normalize_selected_returns", row["movement_ids"])
        self.assertIn("return_acquisition_record", row["mediating_forms_present"])
        self.assertIn("coverage_proof_report", row["mediating_forms_missing"])
        self.assertEqual(row["mutation_allowed"], "no")
        self.assertEqual(row["token_spend_allowed"], "no")
        self.assertEqual(row["manual_review_required"], "no")
        self.assertIn("success_rehearsal_ready_fetch_and_normalize_selected", row["success_pattern_code"])
        self.assertIn("S3-LH-042", row["handles"])

    def test_debug_row_protects_token_confirmation_from_premature_rehearsal(self):
        preview_rows = build_api_recovery_preview_rows(
            [
                coverage_row(
                    current_return_status="missing_return_and_upload_pdf",
                    api_task_status="failed",
                    api_result_url_status="missing",
                    api_zip_status="missing",
                    retry_status="retry_needed",
                    retry_reason_code="api_task_failed",
                )
            ],
            page_coverage_rows=[{"chunk_id": "003__mineru_p0081-p0120__moderate", "coverage_status": "missing"}],
            task_state_rows=[{"chunk_id": "003__mineru_p0081-p0120__moderate", "api_state": "failed"}],
            project_id="qedcalc",
        )

        row = build_api_lane_practice_rows(preview_rows)[0]

        self.assertEqual(row["practice_mode"], ApiLanePracticeMode.DEBUGGING.value)
        self.assertEqual(row["confidence"], ApiLanePracticeConfidence.PARTIAL.value)
        self.assertIn("token_budget_record", row["mediating_forms_missing"])
        self.assertIn("token", row["next_debugging_question"])
        self.assertEqual(row["manual_review_required"], "yes")
        self.assertEqual(row["mutation_allowed"], "no")
        self.assertEqual(row["token_spend_allowed"], "no")
        self.assertIn("S3-LH-043", row["handles"])
        self.assertIn("S3-LH-044", row["handles"])

    def test_observe_only_preview_becomes_debugging_not_forced_route(self):
        preview_rows = build_api_recovery_preview_rows(
            [coverage_row()],
            profile="observe_only",
            project_id="qedcalc",
        )

        row = build_api_lane_practice_rows(preview_rows)[0]

        self.assertEqual(row["practice_mode"], "debugging")
        self.assertIn(row["confidence"], {"partial", "unclear"})
        self.assertEqual(row["operations"], "")
        self.assertIn("operation_handle_sequence", row["mediating_forms_missing"])
        self.assertIn("Which operation handle", row["next_debugging_question"])

    def test_summary_and_debug_questions_are_separate_surfaces(self):
        preview_rows = build_api_recovery_preview_rows(
            [
                coverage_row(),
                coverage_row(
                    chunk_id="004__mineru_p0121-p0160__moderate",
                    upload_index="004",
                    page_start="121",
                    page_end="160",
                    current_return_status="missing_return_and_upload_pdf",
                    api_task_status="failed",
                    retry_status="retry_needed",
                    retry_reason_code="api_task_failed",
                ),
            ],
            page_coverage_rows=[
                {"chunk_id": "003__mineru_p0081-p0120__moderate", "coverage_status": "not_available"},
                {"chunk_id": "004__mineru_p0121-p0160__moderate", "coverage_status": "missing"},
            ],
            task_state_rows=[
                {"chunk_id": "003__mineru_p0081-p0120__moderate", "api_state": "done", "full_zip_url_status": "available"},
                {"chunk_id": "004__mineru_p0121-p0160__moderate", "api_state": "failed"},
            ],
            project_id="qedcalc",
        )
        practice_rows = build_api_lane_practice_rows(preview_rows, pipeline_version="test", generated_at="now")
        summary_rows = summarize_api_lane_practice_rows(practice_rows, pipeline_version="test", generated_at="now")
        debug_rows = build_api_lane_debug_question_rows(practice_rows, pipeline_version="test", generated_at="now")

        grouped = {(row["summary_key"], row["summary_value"]): row["row_count"] for row in summary_rows}
        self.assertEqual(grouped[("practice_mode", "rehearsal")], "1")
        self.assertEqual(grouped[("practice_mode", "debugging")], "1")
        self.assertEqual(len(debug_rows), 1)
        self.assertEqual(debug_rows[0]["blocking_field"], "automation_gate")
        self.assertIn("S3-LH-044", debug_rows[0]["handles"])

    def test_book_pipeline_wrapper_writes_practice_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "qedcalc"
            reports = project / "07_reports"
            reports.mkdir(parents=True)
            bp.write_csv(
                reports / "section3_upload_coverage.csv",
                [coverage_row()],
                bp.SECTION3_UPLOAD_COVERAGE_FIELDS,
            )
            bp.write_csv(
                reports / "section3_api_page_coverage.csv",
                [{"chunk_id": "003__mineru_p0081-p0120__moderate", "coverage_status": "not_available"}],
                bp.SECTION3_API_PAGE_COVERAGE_FIELDS,
            )
            bp.write_csv(
                reports / "section3_api_task_state.csv",
                [{"chunk_id": "003__mineru_p0081-p0120__moderate", "api_state": "done", "full_zip_url_status": "available"}],
                bp.SECTION3_API_TASK_STATE_FIELDS,
            )

            summary = bp.section3_write_api_lane_practice(project, refresh_preview=True)

            self.assertEqual(summary["row_count"], 1)
            self.assertEqual(summary["rehearsal_count"], 1)
            practice_rows = bp.read_csv(summary["practice_path"])
            debug_rows = bp.read_csv(summary["debug_path"])
            self.assertEqual(practice_rows[0]["practice_mode"], "rehearsal")
            self.assertEqual(debug_rows, [])
            self.assertTrue(summary["summary_path"].exists())


if __name__ == "__main__":
    unittest.main()
