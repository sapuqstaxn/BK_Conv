import tempfile
import unittest
from pathlib import Path

import book_pipeline as bp
from book_pipeline_core.sections.section3_conversion_exchange.patch_staging import (
    PatchStageState,
    PatchStageValidationState,
    build_candidate_index,
    build_patch_staging_report_set,
    build_stage_event_row,
)


def patch_candidate(**overrides):
    row = {
        "schema_version": "test",
        "pipeline_version": "test",
        "generated_at": "now",
        "patch_candidate_id": "PC00001",
        "stewardship_row_id": "RS00001",
        "project_id": "qedcalc",
        "chunk_id": "003__mineru_p0081-p0120__moderate",
        "upload_index": "3",
        "patch_corridor_state": "candidate",
        "patch_candidate_type": "status_override_candidate",
        "target_report_or_form": "patch_override_ledger",
        "current_obstruction": "coverage_blocked_by_failed_return",
        "proposed_reentry_chain": "stage_status_override_then_refresh_recovery_preview",
        "evidence_required": "old status; reason; confirmation; re-entry chain",
        "danger_level": "high",
        "manual_confirmation_required": "yes",
        "mutation_allowed": "no",
        "token_spend_allowed": "no",
        "apply_allowed": "no",
        "rehearsal_feedback_target": "section3_api_lane_practice.csv",
        "handles": "S3-LH-047",
        "notes_code": "candidate_only",
    }
    row.update(overrides)
    return row


def manual_candidate(**overrides):
    row = {
        "schema_version": "test",
        "pipeline_version": "test",
        "generated_at": "now",
        "deposit_candidate_id": "MD00001",
        "project_id": "qedcalc",
        "chunk_id": "004__mineru_p0121-p0160__moderate",
        "upload_index": "4",
        "registered_status": "registered_missing_return",
        "current_return_status": "missing",
        "expected_chunk_identity": "004__mineru_p0121-p0160__moderate",
        "expected_deposit_surface": "manual_return_deposit_ledger",
        "evidence_required": "registered chunk id; return artifact; source note",
        "proposed_reentry_chain": "manual_deposit_then_refresh_return_status",
        "danger_level": "medium",
        "manual_confirmation_required": "yes",
        "mutation_allowed": "no",
        "token_spend_allowed": "no",
        "apply_allowed": "no",
        "handles": "S3-LH-048",
        "notes_code": "candidate_only",
    }
    row.update(overrides)
    return row


class Section3PatchStagingTests(unittest.TestCase):
    def _write_candidate_reports(self, project: Path) -> None:
        reports = project / "07_reports"
        reports.mkdir(parents=True, exist_ok=True)
        bp.write_csv(
            reports / "section3_patch_corridor_candidates.csv",
            [patch_candidate()],
            bp.SECTION3_PATCH_CORRIDOR_CANDIDATE_FIELDS,
        )
        bp.write_csv(
            reports / "section3_manual_return_deposit_candidates.csv",
            [manual_candidate()],
            bp.SECTION3_MANUAL_RETURN_DEPOSIT_CANDIDATE_FIELDS,
        )
        bp.write_csv(
            reports / "section3_report_conflict_register.csv",
            [],
            bp.SECTION3_REPORT_CONFLICT_REGISTER_FIELDS,
        )
        bp.write_csv(
            reports / "section3_cleanup_risk_candidates.csv",
            [],
            bp.SECTION3_CLEANUP_RISK_CANDIDATE_FIELDS,
        )
        bp.write_csv(
            reports / "section3_return_stewardship_map.csv",
            [
                {
                    "stewardship_row_id": "RS00001",
                    "project_id": "qedcalc",
                    "chunk_id": "003__mineru_p0081-p0120__moderate",
                    "upload_index": "3",
                    "current_return_status": "failed",
                    "handles": "S3-LH-047",
                }
            ],
            bp.SECTION3_RETURN_STEWARDSHIP_MAP_FIELDS,
        )

    def test_status_override_stage_records_rollback_without_apply(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "qedcalc"
            self._write_candidate_reports(project)

            summary = bp.section3_stage_patch_intent(
                project,
                candidate_id="PC00001",
                proposed_value="missing",
                reason_code="manual_debug_reclassifies_failed_as_missing",
                confirm_stage=True,
            )

            self.assertEqual(summary["patch_type"], "status_override_candidate")
            events = bp.section3_read_patch_stage_events(project)
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0]["observed_value"], "failed")
            self.assertEqual(events[0]["proposed_value"], "missing")
            self.assertEqual(events[0]["rollback_value"], "failed")
            self.assertEqual(events[0]["project_state_mutation_allowed"], "no")
            self.assertEqual(events[0]["apply_allowed"], "no")

            register = bp.read_csv(summary["register_path"])
            self.assertEqual(register[0]["stage_state"], PatchStageState.STAGED.value)
            self.assertEqual(
                register[0]["validation_state"],
                PatchStageValidationState.READY_FOR_FUTURE_APPLY_REVIEW.value,
            )
            self.assertEqual(register[0]["apply_allowed"], "no")
            self.assertIn("S3-LH-061", register[0]["handles"])
            self.assertIn("S3-LH-063", register[0]["handles"])

    def test_manual_deposit_stage_fingerprints_source_without_copying_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "qedcalc"
            self._write_candidate_reports(project)
            source = Path(tmp) / "manual_return.zip"
            source.write_bytes(b"registered return fixture")
            before = source.read_bytes()

            summary = bp.section3_stage_patch_intent(
                project,
                candidate_id="MD00001",
                source_artifact=str(source),
                reason_code="user_supplied_missing_registered_return",
                confirm_stage=True,
            )

            self.assertEqual(source.read_bytes(), before)
            self.assertFalse((project / "03_return_inbox" / source.name).exists())
            events = bp.section3_read_patch_stage_events(project)
            self.assertTrue(events[0]["source_fingerprint"])
            self.assertEqual(events[0]["patch_type"], "manual_return_deposit_candidate")
            register = bp.read_csv(summary["register_path"])
            self.assertEqual(register[0]["stage_state"], "staged")
            self.assertEqual(register[0]["validation_state"], "ready_for_future_apply_review")
            self.assertEqual(register[0]["project_state_mutation_allowed"], "no")
            self.assertEqual(register[0]["apply_allowed"], "no")

    def test_abandonment_appends_event_and_retains_original_stage(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "qedcalc"
            self._write_candidate_reports(project)
            staged = bp.section3_stage_patch_intent(
                project,
                candidate_id="PC00001",
                proposed_value="missing",
                reason_code="temporary_debug_patch",
                confirm_stage=True,
            )
            abandoned = bp.section3_abandon_patch_stage(
                project,
                stage_id=staged["stage_id"],
                reason_code="logic_fixed_upstream",
                confirm_abandon=True,
            )

            events = bp.section3_read_patch_stage_events(project)
            self.assertEqual(len(events), 2)
            self.assertEqual(events[0]["event_type"], "staged")
            self.assertEqual(events[1]["event_type"], "abandoned")
            register = bp.read_csv(abandoned["register_path"])
            self.assertEqual(register[0]["stage_state"], "abandoned")
            self.assertEqual(register[0]["validation_state"], "abandoned")
            self.assertIn("S3-LH-062", register[0]["handles"])

    def test_candidate_drift_blocks_stage_instead_of_rebinding_silently(self):
        index = build_candidate_index([patch_candidate()])
        candidate = index["PC00001"]
        event = build_stage_event_row(
            candidate,
            stage_id="PS00001",
            event_id="PSE000001",
            recorded_at="now",
            target_field="current_return_status",
            observed_value="failed",
            proposed_value="missing",
            rollback_value="failed",
            reason_code="debug_reclassification",
        )
        changed = patch_candidate(
            current_obstruction="coverage_blocked_by_missing_return",
            proposed_reentry_chain="different_chain",
        )
        report_set = build_patch_staging_report_set(
            [event],
            patch_candidate_rows=[changed],
            generated_at="later",
        )
        row = report_set["staging_register"][0]
        self.assertEqual(row["stage_state"], "blocked")
        self.assertEqual(row["validation_state"], "candidate_changed")
        self.assertEqual(row["apply_allowed"], "no")
        self.assertIn("S3-LH-064", row["handles"])

    def test_status_observation_drift_blocks_future_apply_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "qedcalc"
            self._write_candidate_reports(project)
            staged = bp.section3_stage_patch_intent(
                project,
                candidate_id="PC00001",
                proposed_value="missing",
                reason_code="temporary_debug_patch",
                confirm_stage=True,
            )
            reports = project / "07_reports"
            bp.write_csv(
                reports / "section3_return_stewardship_map.csv",
                [
                    {
                        "stewardship_row_id": "RS00001",
                        "project_id": "qedcalc",
                        "chunk_id": "003__mineru_p0081-p0120__moderate",
                        "upload_index": "3",
                        "current_return_status": "running",
                        "handles": "S3-LH-047",
                    }
                ],
                bp.SECTION3_RETURN_STEWARDSHIP_MAP_FIELDS,
            )
            refreshed = bp.section3_write_patch_staging_ledger(project)
            register = bp.read_csv(refreshed["register_path"])
            self.assertEqual(register[0]["stage_id"], staged["stage_id"])
            self.assertEqual(register[0]["stage_state"], "blocked")
            self.assertEqual(register[0]["validation_state"], "candidate_changed")

    def test_stage_requires_explicit_confirmation(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "qedcalc"
            self._write_candidate_reports(project)
            with self.assertRaises(ValueError):
                bp.section3_stage_patch_intent(
                    project,
                    candidate_id="PC00001",
                    proposed_value="missing",
                    reason_code="debug_reclassification",
                    confirm_stage=False,
                )
            self.assertFalse(bp.section3_patch_stage_events_path(project).exists())

    def test_arch17_writer_emits_derived_reports_with_no_apply_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "qedcalc"
            self._write_candidate_reports(project)
            summary = bp.section3_write_patch_staging_ledger(project)
            self.assertEqual(summary["event_count"], 0)
            self.assertTrue(summary["register_path"].exists())
            self.assertTrue(summary["validation_path"].exists())
            self.assertTrue(summary["reentry_path"].exists())
            self.assertTrue(summary["summary_path"].exists())
            preview_rows = bp.read_csv(summary["reentry_path"])
            self.assertEqual(preview_rows, [])


if __name__ == "__main__":
    unittest.main()
