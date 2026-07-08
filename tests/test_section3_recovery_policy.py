from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import book_pipeline as bp  # noqa: E402
from book_pipeline_core.sections.section3_conversion_exchange import recovery_policy  # noqa: E402
from book_pipeline_core.sections.section3_conversion_exchange.lanes import ConversionLane  # noqa: E402
from book_pipeline_core.sections.section3_conversion_exchange.lifecycle import (  # noqa: E402
    ArtifactState,
    CoverageState,
    NormalizationState,
    RecoveryClass,
    TaskState,
)


class Section3RecoveryPolicyTests(unittest.TestCase):
    def test_done_with_bad_zip_classifies_download_refetch_not_token_retry(self) -> None:
        decision = recovery_policy.classify_recovery_class(
            page_count=80,
            task_state=TaskState.DONE,
            artifact_state=ArtifactState.ZIP_INVALID,
            coverage_state=CoverageState.UNKNOWN,
            normalization_state=NormalizationState.NOT_STARTED,
            upload_pdf_available=True,
        )
        self.assertEqual(decision.recovery_class, RecoveryClass.DOWNLOAD_REFETCH)
        self.assertEqual(decision.next_action, "clear_and_refetch_zip")
        self.assertEqual(decision.auto_action_allowed, "yes")
        self.assertEqual(
            bp.section3_classify_recovery_decision(
                page_count=80,
                task_state="done",
                artifact_state="zip_invalid",
                coverage_state="unknown",
                normalization_state="not_started",
                upload_pdf_available=True,
            )["recovery_class"],
            "download_refetch",
        )

    def test_failed_task_classifies_repartition_required_not_auto_retry(self) -> None:
        decision = recovery_policy.classify_recovery_class(
            page_count=80,
            task_state=TaskState.FAILED,
            artifact_state=ArtifactState.NOT_AVAILABLE,
            coverage_state=CoverageState.MISSING,
            normalization_state=NormalizationState.NOT_STARTED,
            upload_pdf_available=True,
        )
        self.assertEqual(decision.recovery_class, RecoveryClass.REPARTITION_REQUIRED)
        self.assertEqual(decision.next_action, "inspect_source_pdf_and_downscale_partition")
        self.assertEqual(decision.auto_action_allowed, "manual_confirmation_required")

    def test_missing_return_with_upload_pdf_requires_token_retry_confirmation(self) -> None:
        decision = recovery_policy.classify_recovery_class(
            page_count=80,
            task_state=TaskState.UNKNOWN,
            artifact_state=ArtifactState.NOT_AVAILABLE,
            coverage_state=CoverageState.MISSING,
            normalization_state=NormalizationState.NOT_STARTED,
            upload_pdf_available=True,
        )
        self.assertEqual(decision.recovery_class, RecoveryClass.API_RETRY_REQUIRES_CONFIRMATION)
        self.assertEqual(decision.reason_code, "MISSING_RETURN_RETRY_CONSUMES_TOKEN")

    def test_truncated_coverage_is_not_same_chunk_retry(self) -> None:
        decision = recovery_policy.classify_recovery_class(
            page_count=80,
            task_state=TaskState.DONE,
            artifact_state=ArtifactState.ARTIFACT_VALID,
            coverage_state=CoverageState.TRUNCATED,
            normalization_state=NormalizationState.NOT_STARTED,
            upload_pdf_available=True,
        )
        self.assertEqual(decision.recovery_class, RecoveryClass.REPARTITION_REQUIRED)
        self.assertNotEqual(decision.recovery_class.value, "api_retry_same_chunk")

    def test_complete_artifact_evidence_ready_returns_none(self) -> None:
        decision = recovery_policy.classify_recovery_class(
            page_count=80,
            task_state=TaskState.DONE,
            artifact_state=ArtifactState.ARTIFACT_VALID,
            coverage_state=CoverageState.COMPLETE,
            normalization_state=NormalizationState.EVIDENCE_READY,
            upload_pdf_available=True,
        )
        self.assertEqual(decision.recovery_class, RecoveryClass.NONE)
        self.assertEqual(decision.next_action, "none")

    def test_manual_missing_lane_does_not_expect_api_task_middle_states(self) -> None:
        decision = recovery_policy.classify_recovery_class(
            page_count=80,
            task_state=TaskState.UNKNOWN,
            artifact_state=ArtifactState.NOT_AVAILABLE,
            coverage_state=CoverageState.MISSING,
            normalization_state=NormalizationState.NOT_STARTED,
            upload_pdf_available=False,
            lane=ConversionLane.PLANNED_MANUAL,
        )
        self.assertEqual(decision.recovery_class, RecoveryClass.MANUAL_REVIEW)
        self.assertEqual(decision.reason_code, "MANUAL_RETURN_MISSING")


if __name__ == "__main__":
    unittest.main()
