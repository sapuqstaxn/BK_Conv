import unittest

import book_pipeline as bp
from book_pipeline_core.sections.section3_conversion_exchange import (
    ApiRecoveryAutomationGate,
    ApiRecoveryWorkflowOption,
    recommend_api_recovery_workflow,
)
from book_pipeline_core.sections.section3_conversion_exchange.lifecycle import (
    ArtifactState,
    CoverageState,
    NormalizationState,
    TaskState,
)


class Section3ApiRecoveryWorkflowRoutingTests(unittest.TestCase):
    def test_done_with_result_url_routes_to_fetch_and_normalize(self):
        recommendation = recommend_api_recovery_workflow(
            task_state=TaskState.DONE,
            artifact_state=ArtifactState.URL_AVAILABLE,
            coverage_state=CoverageState.UNKNOWN,
            normalization_state=NormalizationState.NOT_STARTED,
            project_id="qedcalc",
            ordinal="003",
            page_range="p0081-p0120",
        )

        self.assertEqual(ApiRecoveryWorkflowOption.FETCH_AND_NORMALIZE_SELECTED, recommendation.workflow_option)
        self.assertEqual(ApiRecoveryAutomationGate.NONE, recommendation.gate)
        self.assertEqual("fetch_selected", recommendation.primary_operation)
        self.assertIn("S3-LH-032", recommendation.as_report_row()["handles"])

    def test_bad_zip_routes_to_refresh_download_without_token_retry(self):
        row = bp.section3_recommend_api_recovery_workflow(
            task_state="done",
            artifact_state="zip_invalid",
            coverage_state="unknown",
            normalization_state="not_started",
            project_id="qedcalc",
            ordinal="003",
            page_range="p0081-p0120",
        )

        self.assertEqual("refresh_downloads_selected", row["workflow_option"])
        self.assertEqual("refetch_selected", row["primary_operation"])
        self.assertEqual("none", row["gate"])
        self.assertEqual("yes", row["automation_allowed"])
        self.assertIn("S3-LH-017", row["handles"])

    def test_failed_task_routes_to_retry_with_token_confirmation_gate(self):
        recommendation = recommend_api_recovery_workflow(
            task_state=TaskState.FAILED,
            artifact_state=ArtifactState.NOT_AVAILABLE,
            coverage_state=CoverageState.MISSING,
            normalization_state=NormalizationState.NOT_STARTED,
            upload_pdf_available=True,
            project_id="qedcalc",
            ordinal="003",
            page_range="p0081-p0120",
            retry_or_repartition=True,
            revision="r02",
        )

        self.assertEqual(ApiRecoveryWorkflowOption.RETRY_CONVERSIONS_SELECTED, recommendation.workflow_option)
        self.assertEqual(ApiRecoveryAutomationGate.TOKEN_CONFIRMATION_REQUIRED, recommendation.gate)
        self.assertFalse(recommendation.automation_allowed)
        self.assertIn("retry_selected", recommendation.as_report_row()["operations"])

    def test_pending_forever_flags_timeout_policy_missing_not_terminal(self):
        row = bp.section3_recommend_api_recovery_workflow(
            task_state="running",
            artifact_state="not_available",
            coverage_state="unknown",
            normalization_state="not_started",
            active_task_age_hours=999.0,
            timeout_policy_defined=False,
        )

        self.assertEqual("poll_selected", row["workflow_option"])
        self.assertEqual("timeout_policy_missing", row["gate"])
        self.assertEqual("ACTIVE_TASK_TIMEOUT_POLICY_MISSING", row["reason_code"])
        self.assertIn("S3-LH-014", row["handles"])

    def test_missing_return_with_upload_pdf_keeps_recovery_route_missing(self):
        row = bp.section3_recommend_api_recovery_workflow(
            task_state="unknown",
            artifact_state="not_available",
            coverage_state="missing",
            normalization_state="not_started",
            upload_pdf_available=True,
            project_id="qedcalc",
            ordinal="003",
            page_range="p0081-p0120",
        )

        self.assertEqual("policy_missing", row["workflow_option"])
        self.assertEqual("recovery_route_missing", row["gate"])
        self.assertIn("reupload_selected", row["operations"])
        self.assertIn("retry_selected", row["operations"])
        self.assertIn("S3-LH-015", row["handles"])

    def test_manual_return_can_normalize_without_api_task_lineage(self):
        row = bp.section3_recommend_api_recovery_workflow(
            task_state="unknown",
            artifact_state="artifact_valid",
            coverage_state="unknown",
            normalization_state="not_started",
            lane="manual",
            observed_return_name="003__mineru_p0081-p0120__moderate.pdf",
            project_id="qedcalc",
        )

        self.assertEqual("normalize_selected", row["workflow_option"])
        self.assertEqual("normalize_selected", row["primary_operation"])
        self.assertEqual("alias_record_required", row["nomenclature_gate"])
        self.assertIn("S3-LH-019", row["handles"])

    def test_recovery_vocabulary_wrappers_are_available(self):
        options = {row["workflow_option"] for row in bp.section3_api_recovery_workflow_option_rows()}
        gates = {row["gate"] for row in bp.section3_api_recovery_automation_gate_rows()}

        self.assertIn("fetch_and_normalize_selected", options)
        self.assertIn("policy_missing", options)
        self.assertIn("timeout_policy_missing", gates)
        self.assertIn("nomenclature_review_required", gates)


if __name__ == "__main__":
    unittest.main()
