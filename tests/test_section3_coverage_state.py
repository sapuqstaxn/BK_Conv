from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import book_pipeline as bp  # noqa: E402
from book_pipeline_core.sections.section3_conversion_exchange import coverage_state, recovery_policy  # noqa: E402
from book_pipeline_core.sections.section3_conversion_exchange.lanes import ConversionLane  # noqa: E402
from book_pipeline_core.sections.section3_conversion_exchange.lifecycle import (  # noqa: E402
    ArtifactState,
    CoverageState,
    NormalizationState,
    RecoveryClass,
    TaskState,
)


class Section3CoverageStateClassifierTests(unittest.TestCase):
    def test_task_state_done_without_result_url_is_explicit_middle_state(self) -> None:
        self.assertEqual(
            coverage_state.classify_task_state("done", has_result_url=False),
            TaskState.DONE_MISSING_RESULT_URL,
        )
        self.assertEqual(bp.section3_classify_task_state("done", has_result_url=False), "done_missing_result_url")
        self.assertEqual(bp.section3_classify_task_state("done", has_result_url=True), "done")
        self.assertEqual(bp.section3_classify_task_state("failed"), "failed")

    def test_artifact_state_distinguishes_download_and_required_file_failures(self) -> None:
        self.assertEqual(
            coverage_state.classify_artifact_state(zip_status="not_fetched", has_result_url=True),
            ArtifactState.DOWNLOAD_PENDING,
        )
        self.assertEqual(
            coverage_state.classify_artifact_state(zip_status="invalid"),
            ArtifactState.ZIP_INVALID,
        )
        self.assertEqual(
            bp.section3_classify_artifact_state(required_files_status="missing_required_files"),
            "required_files_missing",
        )
        self.assertEqual(
            bp.section3_classify_artifact_state(full_md_found=True),
            "artifact_valid",
        )

    def test_page_coverage_classifier_is_pure_and_wrapper_matches(self) -> None:
        self.assertEqual(
            coverage_state.classify_page_coverage(expected_pages=100, observed_pages=100),
            CoverageState.COMPLETE,
        )
        self.assertEqual(
            coverage_state.classify_page_coverage(expected_pages=100, observed_pages=80),
            CoverageState.TRUNCATED,
        )
        self.assertEqual(
            bp.section3_classify_page_coverage(expected_pages=100, observed_pages=0, task_state="done"),
            "missing",
        )
        self.assertEqual(
            bp.section3_classify_page_coverage(expected_pages=0, observed_pages=10),
            "unknown",
        )

    def test_normalization_state_classifier_is_independent_from_artifact_state(self) -> None:
        self.assertEqual(
            coverage_state.classify_normalization_state(evidence_status="ready"),
            NormalizationState.EVIDENCE_READY,
        )
        self.assertEqual(
            bp.section3_classify_normalization_state(normalized_path="04_normalized_mineru/chunk/full.md"),
            "normalized",
        )
        self.assertEqual(
            bp.section3_classify_normalization_state(normalized_status="failed"),
            "failed",
        )

    def test_manual_lane_missing_middle_states_do_not_require_api_task_state(self) -> None:
        self.assertFalse(coverage_state.lane_tracks_api_middle_states(ConversionLane.PLANNED_MANUAL))
        self.assertFalse(bp.section3_lane_tracks_api_middle_states("manual"))
        self.assertEqual(
            coverage_state.classify_manual_acquisition_state(deposited=True),
            coverage_state.ManualAcquisitionState.RETURN_DEPOSITED_IN_INBOX,
        )
        self.assertEqual(
            bp.section3_classify_manual_acquisition_state(artifact_state="artifact_valid"),
            "artifact_valid",
        )


if __name__ == "__main__":
    unittest.main()
