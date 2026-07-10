import tempfile
import unittest
from pathlib import Path

import book_pipeline as bp
from book_pipeline_core.sections.section3_conversion_exchange.return_stewardship import (
    PatchCandidateType,
    PatchCorridorState,
    build_external_orphan_adoption_deferred_rows,
    build_patch_corridor_candidate_rows,
    build_return_stewardship_report_set,
    build_return_stewardship_rows,
)


def coverage_row(**overrides):
    row = {
        "schema_version": "test",
        "pipeline_version": "test",
        "generated_at": "now",
        "chunk_id": "003__mineru_p0081-p0120__moderate",
        "upload_index": "003",
        "page_start": "81",
        "page_end": "120",
        "quality": "moderate",
        "upload_pdf_status": "available",
        "current_return_status": "missing",
        "return_shape": "none",
        "normalized_status": "missing",
        "evidence_status": "missing",
        "recommended_action": "api_submit_missing",
        "retry_status": "retry_needed",
        "retry_reason_code": "MISSING_RETURN",
        "exception_count": "0",
    }
    row.update(overrides)
    return row


def object_row(**overrides):
    row = {
        "chunk_id": "003__mineru_p0081-p0120__moderate",
        "return_completeness": "missing",
        "selected_observation_count": "0",
    }
    row.update(overrides)
    return row


class Section3ReturnStewardshipTests(unittest.TestCase):
    def test_registered_missing_return_becomes_manual_deposit_candidate_without_apply(self):
        rows = build_return_stewardship_rows(
            [coverage_row()],
            object_rows=[object_row()],
            project_id="qedcalc",
            pipeline_version="test",
            generated_at="now",
        )

        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["registered_status"], "registered_missing_return")
        self.assertEqual(row["stewardship_surface"], "manual_return_deposit")
        self.assertEqual(row["patch_corridor_state"], PatchCorridorState.CANDIDATE.value)
        self.assertEqual(row["patch_candidate_type"], PatchCandidateType.MANUAL_RETURN_DEPOSIT_CANDIDATE.value)
        self.assertIn("manual_deposit", row["proposed_reentry_chain"])
        self.assertEqual(row["manual_confirmation_required"], "yes")
        self.assertEqual(row["mutation_allowed"], "no")
        self.assertEqual(row["token_spend_allowed"], "no")
        self.assertEqual(row["apply_allowed"], "no")
        self.assertIn("S3-LH-047", row["handles"])
        self.assertIn("S3-LH-048", row["handles"])

    def test_failed_registered_return_uses_status_patch_corridor_not_external_orphan(self):
        rows = build_return_stewardship_rows(
            [
                coverage_row(
                    current_return_status="failed",
                    return_shape="failed",
                    normalized_status="missing",
                    evidence_status="missing",
                    recommended_action="api_retry_failed",
                    retry_status="retry_needed",
                    retry_reason_code="API_FAILED",
                )
            ],
            object_rows=[object_row(return_completeness="partial", selected_observation_count="1")],
            practice_rows=[
                {
                    "chunk_id": "003__mineru_p0081-p0120__moderate",
                    "practice_row_id": "APILP00001",
                    "practice_mode": "debugging",
                    "confidence": "partial",
                    "failure_pattern_code": "failure_api_task_failed",
                    "handles": "S3-LH-043",
                }
            ],
            project_id="qedcalc",
        )

        row = rows[0]
        self.assertEqual(row["patch_candidate_type"], PatchCandidateType.STATUS_OVERRIDE_CANDIDATE.value)
        self.assertIn("stage_status_override", row["proposed_reentry_chain"])
        self.assertEqual(row["external_orphan_policy"], "registered_queue_artifact_not_external_orphan")
        self.assertEqual(row["danger_level"], "medium")
        self.assertIn("APILP00001", row["practice_row_id"])
        self.assertEqual(row["apply_allowed"], "no")

    def test_patch_corridor_candidates_are_filtered_and_candidate_only(self):
        stewardship_rows = build_return_stewardship_rows(
            [
                coverage_row(),
                coverage_row(
                    chunk_id="004__mineru_p0121-p0160__moderate",
                    upload_index="004",
                    current_return_status="adopted_complete",
                    return_shape="full_evidence",
                    normalized_status="normalized",
                    evidence_status="available",
                    recommended_action="none",
                    retry_status="none",
                    retry_reason_code="",
                ),
            ],
            project_id="qedcalc",
        )
        patch_rows = build_patch_corridor_candidate_rows(stewardship_rows)

        self.assertEqual(len(patch_rows), 1)
        patch = patch_rows[0]
        self.assertEqual(patch["patch_corridor_state"], "candidate")
        self.assertEqual(patch["mutation_allowed"], "no")
        self.assertEqual(patch["apply_allowed"], "no")
        self.assertEqual(patch["rehearsal_feedback_target"], "section3_api_lane_practice.csv")

    def test_external_orphan_adoption_is_deferred_outside_registered_patch_corridor(self):
        rows = build_external_orphan_adoption_deferred_rows(
            [
                {
                    "source_group": "03_return_inbox/raw",
                    "source_adapter": "manual_drop",
                    "artifact_mode": "zip",
                    "identity_match_status": "unmatched",
                    "status": "available",
                    "chunk_count": "0",
                    "file_count": "2",
                    "total_bytes": "2048",
                    "notes_code": "unmatched_name",
                }
            ],
            project_id="qedcalc",
            pipeline_version="test",
            generated_at="now",
        )

        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["adoption_boundary"], "external_orphan_adoption_postponed")
        self.assertIn("canonical_chunk_registration", row["required_future_forms"])
        self.assertEqual(row["mutation_allowed"], "no")
        self.assertEqual(row["apply_allowed"], "no")
        self.assertIn("S3-LH-050", row["handles"])

    def test_report_set_and_cli_writer_emit_all_arch14_surfaces(self):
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
                reports / "section3_return_objects.csv",
                [object_row()],
                bp.SECTION3_RETURN_OBJECT_FIELDS,
            )
            bp.write_csv(
                reports / "section3_reupload_queue.csv",
                [
                    {
                        "chunk_id": "003__mineru_p0081-p0120__moderate",
                        "recommended_command": "python book_pipeline.py mineru-api-run --chunks 003",
                        "notes_code": "api_submit_missing",
                    }
                ],
                bp.SECTION3_REUPLOAD_QUEUE_FIELDS,
            )
            bp.write_csv(
                reports / "section3_return_groups.csv",
                [
                    {
                        "source_group": "03_return_inbox/raw",
                        "source_adapter": "manual_drop",
                        "artifact_mode": "zip",
                        "identity_match_status": "unmatched",
                        "status": "available",
                        "chunk_count": "0",
                        "file_count": "1",
                        "total_bytes": "100",
                        "notes_code": "unmatched_name",
                    }
                ],
                bp.SECTION3_RETURN_GROUP_FIELDS,
            )

            summary = bp.section3_write_return_stewardship(project)

            self.assertEqual(summary["row_count"], 1)
            self.assertEqual(summary["patch_candidate_count"], 1)
            self.assertEqual(summary["manual_deposit_candidate_count"], 1)
            self.assertEqual(summary["external_orphan_deferred_count"], 1)
            self.assertTrue(summary["stewardship_path"].exists())
            self.assertTrue(summary["patch_path"].exists())
            self.assertTrue(summary["manual_path"].exists())
            self.assertTrue(summary["orphan_path"].exists())

            patch_rows = bp.read_csv(summary["patch_path"])
            self.assertEqual(patch_rows[0]["patch_candidate_type"], "manual_return_deposit_candidate")
            self.assertEqual(patch_rows[0]["apply_allowed"], "no")

            # Direct report-set call remains pure and mirrors the writer's row families.
            report_set = build_return_stewardship_report_set(
                [coverage_row()],
                object_rows=[object_row()],
                return_group_rows=bp.read_csv(reports / "section3_return_groups.csv"),
                project_id="qedcalc",
            )
            self.assertEqual(len(report_set["stewardship"]), 1)
            self.assertEqual(len(report_set["patch_candidates"]), 1)
            self.assertEqual(len(report_set["external_orphan_deferred"]), 1)


if __name__ == "__main__":
    unittest.main()
