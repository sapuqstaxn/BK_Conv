import tempfile
import unittest
from pathlib import Path

import book_pipeline as bp
from book_pipeline_core.sections.section3_conversion_exchange.return_coverage_normalization_practice import (
    CoverageProofState,
    NormalizationPracticeState,
    ReturnCoveragePracticeConfidence,
    ReturnCoveragePracticeMode,
    build_return_coverage_normalization_practice_rows,
    build_return_coverage_normalization_report_set,
)


def stewardship_row(**overrides):
    row = {
        "schema_version": "test",
        "pipeline_version": "test",
        "generated_at": "now",
        "stewardship_row_id": "RS00001",
        "project_id": "qedcalc",
        "chunk_id": "003__mineru_p0081-p0120__moderate",
        "upload_index": "003",
        "lane": "api",
        "registered_status": "registered_return_complete",
        "current_return_status": "adopted_complete",
        "return_shape": "full_evidence",
        "normalized_status": "normalized",
        "evidence_status": "available",
        "coverage_boundary": "coverage_proven",
        "normalization_boundary": "normalization_complete",
        "evidence_boundary": "evidence_available",
        "patch_corridor_state": "observed",
        "handles": "S3-LH-046",
    }
    row.update(overrides)
    return row


def coverage_row(**overrides):
    row = {
        "schema_version": "test",
        "pipeline_version": "test",
        "generated_at": "now",
        "chunk_id": "003__mineru_p0081-p0120__moderate",
        "upload_index": "003",
        "current_return_status": "adopted_complete",
        "return_shape": "full_evidence",
        "normalized_status": "normalized",
        "evidence_status": "available",
        "api_zip_required_files_status": "available",
    }
    row.update(overrides)
    return row


def object_row(**overrides):
    row = {
        "chunk_id": "003__mineru_p0081-p0120__moderate",
        "return_completeness": "complete",
        "return_shape": "full_evidence",
        "api_zip_required_files_status": "available",
    }
    row.update(overrides)
    return row


def page_row(**overrides):
    row = {
        "chunk_id": "003__mineru_p0081-p0120__moderate",
        "expected_page_count": "40",
        "observed_page_count": "40",
        "coverage_status": "complete",
    }
    row.update(overrides)
    return row


def artifact_row(**overrides):
    row = {
        "chunk_id": "003__mineru_p0081-p0120__moderate",
        "artifact_status": "artifact_valid",
        "required_files_status": "available",
    }
    row.update(overrides)
    return row


class Section3ReturnCoverageNormalizationPracticeTests(unittest.TestCase):
    def test_complete_material_and_page_coverage_rehearses_success_without_apply(self):
        rows = build_return_coverage_normalization_practice_rows(
            [stewardship_row()],
            coverage_rows=[coverage_row()],
            object_rows=[object_row()],
            page_coverage_rows=[page_row()],
            artifact_audit_rows=[artifact_row()],
            project_id="qedcalc",
            pipeline_version="test",
            generated_at="now",
        )

        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["practice_mode"], ReturnCoveragePracticeMode.REHEARSAL.value)
        self.assertEqual(row["confidence"], ReturnCoveragePracticeConfidence.STABLE.value)
        self.assertEqual(row["coverage_proof_state"], CoverageProofState.PROVEN.value)
        self.assertEqual(
            row["normalization_practice_state"],
            NormalizationPracticeState.COMPLETE.value,
        )
        self.assertEqual(
            row["success_pattern_code"],
            "success_coverage_and_normalization_complete",
        )
        self.assertEqual(row["staging_allowed"], "no")
        self.assertEqual(row["mutation_allowed"], "no")
        self.assertEqual(row["apply_allowed"], "no")
        self.assertIn("S3-LH-051", row["handles"])
        self.assertIn("S3-LH-053", row["handles"])

    def test_registered_return_can_rehearse_normalization_before_apply(self):
        rows = build_return_coverage_normalization_practice_rows(
            [
                stewardship_row(
                    registered_status="registered_return_available",
                    current_return_status="return_available",
                    normalized_status="missing",
                    evidence_status="missing",
                    coverage_boundary="coverage_pending_normalization",
                    normalization_boundary="normalization_candidate_registered_return",
                    evidence_boundary="evidence_single_observation_pending_stewardship",
                )
            ],
            coverage_rows=[
                coverage_row(
                    current_return_status="return_available",
                    normalized_status="missing",
                    evidence_status="missing",
                )
            ],
            object_rows=[object_row()],
            page_coverage_rows=[page_row()],
            artifact_audit_rows=[artifact_row()],
        )

        row = rows[0]
        self.assertEqual(row["practice_mode"], "rehearsal")
        self.assertEqual(
            row["coverage_proof_state"],
            CoverageProofState.PENDING_NORMALIZATION.value,
        )
        self.assertEqual(
            row["normalization_practice_state"],
            NormalizationPracticeState.READY_REGISTERED_RETURN.value,
        )
        self.assertEqual(
            row["next_rehearsal_step"],
            "rehearse_normalization_input_output_contract_without_execution",
        )
        self.assertEqual(
            row["success_pattern_code"],
            "success_registered_return_ready_for_normalization_rehearsal",
        )

    def test_manual_deposit_candidate_is_not_treated_as_deposited_evidence(self):
        rows = build_return_coverage_normalization_practice_rows(
            [
                stewardship_row(
                    registered_status="registered_missing_return",
                    current_return_status="missing",
                    return_shape="none",
                    normalized_status="missing",
                    evidence_status="missing",
                    coverage_boundary="coverage_blocked_by_missing_return",
                    normalization_boundary="normalization_blocked_by_return_state",
                    patch_corridor_state="candidate",
                    patch_candidate_type="manual_return_deposit_candidate",
                )
            ],
            coverage_rows=[
                coverage_row(
                    current_return_status="missing",
                    return_shape="none",
                    normalized_status="missing",
                    evidence_status="missing",
                    api_zip_required_files_status="missing",
                )
            ],
            object_rows=[
                object_row(
                    return_completeness="missing",
                    return_shape="none",
                    api_zip_required_files_status="missing",
                )
            ],
            manual_deposit_rows=[
                {
                    "deposit_candidate_id": "MD00001",
                    "chunk_id": "003__mineru_p0081-p0120__moderate",
                    "handles": "S3-LH-048",
                }
            ],
            patch_candidate_rows=[
                {
                    "patch_candidate_id": "PC00001",
                    "chunk_id": "003__mineru_p0081-p0120__moderate",
                    "patch_candidate_type": "manual_return_deposit_candidate",
                }
            ],
        )

        row = rows[0]
        self.assertEqual(
            row["normalization_practice_state"],
            NormalizationPracticeState.CANDIDATE_AFTER_MANUAL_DEPOSIT.value,
        )
        self.assertEqual(
            row["manual_deposit_evidence_status"],
            "candidate_only_not_deposited_evidence",
        )
        self.assertEqual(row["manual_deposit_candidate_id"], "MD00001")
        self.assertEqual(row["coverage_proof_state"], "coverage_blocked_missing_return")
        self.assertEqual(row["apply_allowed"], "no")
        self.assertIn("S3-LH-052", row["handles"])

    def test_contradictory_page_proof_enters_debugging_not_fixed_rehearsal(self):
        rows = build_return_coverage_normalization_practice_rows(
            [stewardship_row()],
            coverage_rows=[coverage_row()],
            object_rows=[object_row()],
            page_coverage_rows=[
                page_row(observed_page_count="20", coverage_status="truncated")
            ],
            artifact_audit_rows=[artifact_row()],
        )

        row = rows[0]
        self.assertEqual(row["practice_mode"], "debugging")
        self.assertEqual(row["confidence"], "contradictory")
        self.assertEqual(row["coverage_proof_state"], "coverage_contradictory")
        self.assertIn(
            "registered_coverage_proven_but_page_coverage_incomplete",
            row["contradiction_codes"],
        )
        self.assertTrue(row["next_debugging_question"])
        self.assertIn("S3-LH-054", row["handles"])

    def test_report_set_and_cli_writer_emit_arch15_surfaces(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "qedcalc"
            reports = project / "07_reports"
            reports.mkdir(parents=True)

            bp.write_csv(
                reports / "section3_return_stewardship_map.csv",
                [stewardship_row()],
                bp.SECTION3_RETURN_STEWARDSHIP_MAP_FIELDS,
            )
            bp.write_csv(
                reports / "section3_upload_coverage.csv",
                [coverage_row()],
                bp.SECTION3_UPLOAD_COVERAGE_FIELDS,
            )
            bp.write_csv(
                reports / "section3_return_objects.csv",
                [object_row()],
                bp.SECTION3_RETURN_OBJECT_FIELDS,
            )
            bp.write_csv(
                reports / "section3_api_page_coverage.csv",
                [page_row()],
                bp.SECTION3_API_PAGE_COVERAGE_FIELDS,
            )
            bp.write_csv(
                reports / "section3_api_artifact_audit.csv",
                [artifact_row()],
                bp.SECTION3_API_ARTIFACT_AUDIT_FIELDS,
            )
            bp.write_csv(
                reports / "section3_manual_return_deposit_candidates.csv",
                [],
                bp.SECTION3_MANUAL_RETURN_DEPOSIT_CANDIDATE_FIELDS,
            )
            bp.write_csv(
                reports / "section3_patch_corridor_candidates.csv",
                [],
                bp.SECTION3_PATCH_CORRIDOR_CANDIDATE_FIELDS,
            )

            summary = bp.section3_write_return_coverage_normalization_practice(project)

            self.assertEqual(summary["row_count"], 1)
            self.assertEqual(summary["rehearsal_count"], 1)
            self.assertEqual(summary["debugging_count"], 0)
            self.assertTrue(summary["practice_path"].exists())
            self.assertTrue(summary["coverage_proof_path"].exists())
            self.assertTrue(summary["normalization_path"].exists())
            self.assertTrue(summary["debug_path"].exists())
            self.assertTrue(summary["summary_path"].exists())

            written = bp.read_csv(summary["practice_path"])
            self.assertEqual(written[0]["coverage_proof_state"], "coverage_proven")
            self.assertEqual(written[0]["apply_allowed"], "no")

            report_set = build_return_coverage_normalization_report_set(
                [stewardship_row()],
                coverage_rows=[coverage_row()],
                object_rows=[object_row()],
                page_coverage_rows=[page_row()],
                artifact_audit_rows=[artifact_row()],
                project_id="qedcalc",
            )
            self.assertEqual(len(report_set["practice"]), 1)
            self.assertEqual(len(report_set["coverage_proof"]), 1)
            self.assertEqual(len(report_set["normalization"]), 1)
            self.assertEqual(len(report_set["debug_questions"]), 0)


if __name__ == "__main__":
    unittest.main()
