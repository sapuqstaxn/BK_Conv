import tempfile
import unittest
from pathlib import Path

import book_pipeline as bp
from book_pipeline_core.sections.section3_conversion_exchange.api_recovery_preview import (
    build_api_recovery_preview_rows,
    summarize_api_recovery_preview_rows,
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


class Section3ApiRecoveryPreviewTests(unittest.TestCase):
    def test_done_with_url_preview_recommends_fetch_dry_run_only(self):
        rows = build_api_recovery_preview_rows(
            [coverage_row()],
            page_coverage_rows=[{"chunk_id": "003__mineru_p0081-p0120__moderate", "coverage_status": "not_available"}],
            task_state_rows=[{"chunk_id": "003__mineru_p0081-p0120__moderate", "api_state": "done", "full_zip_url_status": "available"}],
            project_id="qedcalc",
        )

        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["workflow_option"], "fetch_and_normalize_selected")
        self.assertEqual(row["primary_operation"], "fetch_selected")
        self.assertEqual(row["preview_action_status"], "eligible_dry_run_only")
        self.assertEqual(row["preview_mutation_allowed"], "no")
        self.assertEqual(row["preview_token_spend_allowed"], "no")
        self.assertIn("qedcalc__return__003__p0081-p0120__api__r01", row["expected_canonical_stem"])

    def test_bad_zip_preview_routes_to_refresh_downloads_without_token_spend(self):
        rows = build_api_recovery_preview_rows(
            [
                coverage_row(
                    current_return_status="return_partial_api_artifact",
                    api_zip_status="invalid",
                    api_zip_required_files_status="missing",
                    api_task_status="done",
                )
            ],
            page_coverage_rows=[{"chunk_id": "003__mineru_p0081-p0120__moderate", "coverage_status": "partial"}],
            task_state_rows=[{"chunk_id": "003__mineru_p0081-p0120__moderate", "api_state": "done", "full_zip_url_status": "available"}],
            project_id="qedcalc",
        )

        row = rows[0]
        self.assertEqual(row["workflow_option"], "refresh_downloads_selected")
        self.assertIn("refetch_selected", row["operations"])
        self.assertEqual(row["preview_token_spend_allowed"], "no")
        self.assertIn("S3-LH-017", row["handles"])

    def test_observe_only_profile_hides_actionable_operations(self):
        rows = build_api_recovery_preview_rows(
            [coverage_row()],
            profile="observe_only",
            project_id="qedcalc",
        )

        row = rows[0]
        self.assertEqual(row["profile_mode"], "observe_only")
        self.assertEqual(row["workflow_option"], "")
        self.assertEqual(row["operations"], "")
        self.assertEqual(row["preview_action_status"], "observed_only")

    def test_summary_groups_preview_statuses(self):
        rows = build_api_recovery_preview_rows(
            [coverage_row(), coverage_row(chunk_id="004__mineru_p0121-p0160__moderate", upload_index="004", page_start="121", page_end="160")],
            project_id="qedcalc",
        )
        summary = summarize_api_recovery_preview_rows(rows, profile_name="prototype_safe")

        grouped = {(row["summary_key"], row["summary_value"]): row["row_count"] for row in summary}
        self.assertEqual(grouped[("workflow_option", "fetch_and_normalize_selected")], "2")
        self.assertEqual(grouped[("preview_action_status", "eligible_dry_run_only")], "2")

    def test_book_pipeline_wrapper_writes_dry_run_preview_report(self):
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

            summary = bp.section3_write_api_recovery_workflow_preview(project)

            self.assertEqual(summary["row_count"], 1)
            preview_rows = bp.read_csv(summary["preview_path"])
            self.assertEqual(preview_rows[0]["workflow_option"], "fetch_and_normalize_selected")
            self.assertEqual(preview_rows[0]["profile_name"], "prototype_safe")


if __name__ == "__main__":
    unittest.main()
