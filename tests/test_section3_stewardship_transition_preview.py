import tempfile
import unittest
from pathlib import Path

import book_pipeline as bp
from book_pipeline_core.sections.section3_conversion_exchange.stewardship_transition_preview import (
    StewardshipMovementFamily,
    StewardshipPreviewState,
    build_evidence_transition_proposals,
    build_registered_return_transition_proposals,
    build_report_transition_proposals,
    build_stewardship_transition_report_set,
)


def evidence_row(**overrides):
    row = {
        "schema_version": "test",
        "pipeline_version": "test",
        "generated_at": "now",
        "evidence_row_id": "ERR00001",
        "project_id": "qedcalc",
        "chunk_id": "003__mineru_p0081-p0120__moderate",
        "artifact_path": "04_normalized_mineru/chunk003/evidence/original_return.zip",
        "artifact_name": "original_return.zip",
        "artifact_type": "zip",
        "evidence_role": "original_return_checkpoint",
        "source_surface": "active_normalized",
        "source_workflow": "normalization",
        "content_fingerprint": "same-content",
        "fingerprint_status": "available",
        "report_dependencies": "section3_return_stewardship_map.csv",
        "stewardship_state": "historical_evidence",
        "duplicate_classification": "content_duplicate_candidate",
        "conflict_state": "no_conflict_observed",
        "retention_value": "high",
        "regenerable_state": "not_proven",
        "mutation_danger": "moderate",
        "review_required": "yes",
        "cleanup_allowed": "no",
        "mutation_allowed": "no",
        "apply_allowed": "no",
        "handles": "S3-LH-057",
    }
    row.update(overrides)
    return row


def relationship_row(**overrides):
    row = {
        "relationship_id": "ERL00001",
        "project_id": "qedcalc",
        "chunk_id": "003__mineru_p0081-p0120__moderate",
        "left_evidence_row_id": "ERR00001",
        "left_path": "04_normalized_mineru/chunk003/evidence/original_return.zip",
        "right_evidence_row_id": "ERR00002",
        "right_path": "03_return_inbox/api/chunk003.zip",
        "relationship_type": "content_match_role_difference",
        "content_match": "yes",
        "evidence_role_match": "no",
        "authority_state": "unresolved",
        "review_required": "yes",
        "cleanup_allowed": "no",
        "mutation_allowed": "no",
        "apply_allowed": "no",
    }
    row.update(overrides)
    return row


def report_row(**overrides):
    row = {
        "schema_version": "test",
        "pipeline_version": "test",
        "generated_at": "now",
        "report_row_id": "RLR00001",
        "project_id": "qedcalc",
        "report_path": "07_reports/old_report.csv",
        "report_name": "old_report.csv",
        "producer_command": "section3-return-status",
        "producer_version": "3.4.8.9-architecture.12",
        "input_surfaces": "section3_upload_coverage.csv",
        "missing_input_surfaces": "",
        "downstream_consumers": "section3_return_stewardship_map.csv",
        "registry_status": "registered",
        "freshness_state": "stale_candidate",
        "row_count": "1",
        "content_fingerprint": "report-fingerprint",
        "path_reference_count": "1",
        "missing_path_reference_count": "0",
        "legacy_source_reference_count": "1",
        "lineage_state": "superseded",
        "supersedes": "",
        "superseded_by": "07_reports/new_report.csv",
        "information_equivalence": "not_proven",
        "regenerable_state": "producer_known_inputs_present",
        "retention_value": "review",
        "conflict_state": "no_conflict_observed",
        "mutation_danger": "moderate",
        "review_required": "yes",
        "cleanup_allowed": "no",
        "mutation_allowed": "no",
        "apply_allowed": "no",
        "handles": "S3-LH-058;S3-LH-059",
    }
    row.update(overrides)
    return row


def cleanup_row(**overrides):
    row = {
        "cleanup_candidate_id": "CRC00001",
        "subject_kind": "report",
        "subject_id": "RLR00001",
        "project_id": "qedcalc",
        "chunk_id": "",
        "subject_path": "07_reports/old_report.csv",
        "classification": "superseded",
        "cleanup_risk_state": "moderate_lineage_risk",
        "prerequisite_proof": "prove lineage and equivalence",
        "recommended_next_step": "preserve_immutable_report_and_review_lineage",
        "candidate_state": "review_required",
        "cleanup_allowed": "no",
        "mutation_allowed": "no",
        "apply_allowed": "no",
        "handles": "S3-LH-058",
    }
    row.update(overrides)
    return row


def manual_row(**overrides):
    row = {
        "deposit_candidate_id": "MD00001",
        "project_id": "qedcalc",
        "chunk_id": "003__mineru_p0081-p0120__moderate",
        "upload_index": "3",
        "registered_status": "registered_missing_return",
        "current_return_status": "missing",
        "expected_chunk_identity": "003__mineru_p0081-p0120__moderate",
        "expected_deposit_surface": "03_return_inbox/client",
        "evidence_required": "source provenance;required files;page range",
        "proposed_reentry_chain": "manual_deposit_then_normalization_practice",
        "danger_level": "high",
        "manual_confirmation_required": "yes",
        "mutation_allowed": "no",
        "token_spend_allowed": "no",
        "apply_allowed": "no",
        "handles": "S3-LH-048",
    }
    row.update(overrides)
    return row


def practice_row(**overrides):
    row = {
        "return_practice_row_id": "RCP00001",
        "project_id": "qedcalc",
        "chunk_id": "003__mineru_p0081-p0120__moderate",
        "upload_index": "3",
        "lane": "api",
        "practice_mode": "rehearsal",
        "confidence": "stable",
        "registered_status": "registered_return_complete",
        "current_return_status": "return_complete",
        "artifact_claim": "normalized_evidence_present",
        "artifact_proof_basis": "normalized/evidence report fields are present",
        "page_coverage_claim": "complete",
        "expected_page_count": "40",
        "observed_page_count": "40",
        "coverage_proof_state": "coverage_proven",
        "coverage_proof_basis": "page coverage complete",
        "coverage_proof_gap": "",
        "normalization_practice_state": "normalization_complete",
        "normalization_input_contract": "registered identity;raw return;required markdown",
        "normalization_output_contract": "canonical normalized chunk;evidence manifest",
        "manual_deposit_candidate_id": "",
        "manual_deposit_evidence_status": "not_applicable",
        "patch_candidate_id": "",
        "patch_candidate_type": "",
        "contradiction_codes": "",
        "next_debugging_question": "",
        "handles": "S3-LH-051;S3-LH-053",
    }
    row.update(overrides)
    return row


def staging_row(**overrides):
    row = {
        "stage_id": "PS00001",
        "project_id": "qedcalc",
        "candidate_source": "manual_return_deposit_candidates",
        "candidate_id": "MD00001",
        "patch_type": "manual_return_deposit_candidate",
        "chunk_id": "003__mineru_p0081-p0120__moderate",
        "upload_index": "3",
        "stage_state": "staged",
        "validation_state": "ready_for_future_apply_review",
        "blocking_codes": "",
        "source_validation_state": "source_current",
        "source_reference": "/tmp/manual_return.zip",
        "source_recorded_fingerprint": "source-fingerprint",
        "source_current_fingerprint": "source-fingerprint",
        "project_state_mutation_allowed": "no",
        "apply_allowed": "no",
        "handles": "S3-LH-061;S3-LH-064",
    }
    row.update(overrides)
    return row


class Section3StewardshipTransitionPreviewTests(unittest.TestCase):
    def test_same_content_different_provenance_remains_two_subjects(self):
        left = evidence_row()
        right = evidence_row(
            evidence_row_id="ERR00002",
            artifact_path="03_return_inbox/api/chunk003.zip",
            evidence_role="api_return_transport",
            source_surface="api_return_source",
            source_workflow="mineru_api_fetch",
            stewardship_state="duplicate_candidate",
            retention_value="unknown_until_role_and_lineage_proven",
        )
        proposals, debug = build_evidence_transition_proposals(
            [left, right],
            relationship_rows=[relationship_row()],
            generated_at="now",
        )

        subject_refs = {row["subject_ref"] for row in proposals}
        self.assertIn(left["artifact_path"], subject_refs)
        self.assertIn(right["artifact_path"], subject_refs)
        ids_by_subject = {
            row["subject_ref"]: row["proposal_id"]
            for row in proposals
            if row["movement_code"] == "preserve_as_history"
        }
        self.assertNotEqual(ids_by_subject[left["artifact_path"]], ids_by_subject[right["artifact_path"]])
        self.assertEqual(debug, [])

    def test_superseded_report_can_carry_multiple_movements(self):
        proposals, _ = build_report_transition_proposals([report_row()])
        movements = {row["movement_code"] for row in proposals}
        self.assertIn("record_supersession", movements)
        self.assertIn("preserve_as_history", movements)
        self.assertIn("suppress_default_routing", movements)

    def test_report_material_removal_review_is_blocked_without_equivalence(self):
        proposals, _ = build_report_transition_proposals(
            [report_row()],
            cleanup_rows=[cleanup_row()],
        )
        removal = next(row for row in proposals if row["movement_code"] == "review_material_removal")
        self.assertEqual(removal["preview_state"], StewardshipPreviewState.BLOCKED.value)
        self.assertIn("information_equivalence_not_proven", removal["blocking_codes"])
        self.assertTrue(removal["preservation_obligations"])
        self.assertEqual(removal["material_effect"], "future_material_removal_under_review")
        self.assertEqual(removal["apply_allowed"], "no")

    def test_manual_candidate_only_proves_registered_correspondence(self):
        proposals, debug = build_registered_return_transition_proposals(
            [],
            manual_deposit_rows=[manual_row()],
        )
        movements = {row["movement_code"] for row in proposals}
        self.assertEqual(movements, {"recognize_registered_correspondence"})
        self.assertNotIn("recognize_as_evidence", movements)
        self.assertEqual(debug[0]["question_code"], "registered_correspondence_content_unverified")
        self.assertIn("candidate_only_not_deposited_evidence", debug[0]["blocking_codes"])

    def test_staged_manual_source_attaches_provenance_without_recognizing_evidence(self):
        proposals, _ = build_registered_return_transition_proposals(
            [],
            manual_deposit_rows=[manual_row()],
            patch_staging_rows=[staging_row()],
        )
        by_movement = {row["movement_code"]: row for row in proposals}
        self.assertIn("attach_provenance", by_movement)
        self.assertNotIn("recognize_as_evidence", by_movement)
        self.assertEqual(
            by_movement["attach_provenance"]["evidence_effect"],
            "provenance_reference_only_no_evidence_recognition",
        )
        self.assertEqual(by_movement["attach_provenance"]["location_effect"], "no_deposit_performed")

    def test_contradictory_page_proof_routes_to_debugging_not_coverage_transition(self):
        row = practice_row(
            practice_mode="debugging",
            confidence="contradictory",
            page_coverage_claim="truncated",
            observed_page_count="20",
            coverage_proof_state="coverage_contradictory",
            contradiction_codes="registered_coverage_proven_but_page_coverage_incomplete",
            normalization_practice_state="normalization_debugging_required",
            next_debugging_question="Which page proof is authoritative?",
        )
        proposals, debug = build_registered_return_transition_proposals([row])
        self.assertTrue(any(item["movement_code"] == "recognize_as_evidence" for item in proposals))
        self.assertFalse(any(item["movement_code"] == "consider_for_coverage" for item in proposals))
        self.assertEqual(debug[0]["question_code"], "coverage_and_normalization_contradiction")
        evidence_proposal = next(
            item for item in proposals if item["movement_code"] == "recognize_as_evidence"
        )
        self.assertEqual(evidence_proposal["preview_state"], "blocked")

    def test_ready_registered_state_separates_evidence_coverage_normalization_and_reentry(self):
        proposals, debug = build_registered_return_transition_proposals([practice_row()])
        self.assertEqual(debug, [])
        movements = {row["movement_code"] for row in proposals}
        self.assertEqual(
            movements,
            {
                "recognize_as_evidence",
                "consider_for_coverage",
                "consider_for_normalization",
                "consider_workflow_reentry",
            },
        )
        self.assertTrue(all(row["movement_family"] == StewardshipMovementFamily.REGISTERED_ADOPTION.value for row in proposals))
        self.assertTrue(all(row["mutation_allowed"] == "no" for row in proposals))
        self.assertTrue(all(row["apply_allowed"] == "no" for row in proposals))

    def test_status_stage_cannot_impersonate_workflow_reentry(self):
        status_stage = staging_row(
            candidate_id="PC00001",
            patch_type="status_override_candidate",
            source_reference="",
            source_validation_state="not_applicable",
        )
        row = practice_row(
            coverage_proof_state="coverage_pending_normalization",
            normalization_practice_state="normalization_ready_registered_return",
        )
        proposals, _ = build_registered_return_transition_proposals(
            [row],
            patch_staging_rows=[status_stage],
        )
        reentry = next(row for row in proposals if row["movement_code"] == "consider_workflow_reentry")
        self.assertEqual(reentry["preview_state"], "blocked")
        self.assertIn("staged_intention_not_applied", reentry["blocking_codes"])
        self.assertEqual(reentry["authority_effect"], "no_status_change_by_preview")

    def test_unknown_and_outside_register_material_enters_debugging(self):
        proposals, debug = build_evidence_transition_proposals(
            [
                evidence_row(
                    chunk_id="",
                    stewardship_state="unregistered_evidence",
                    artifact_path="03_return_inbox/loose/unknown.zip",
                )
            ]
        )
        self.assertEqual(proposals, [])
        self.assertEqual(debug[0]["question_code"], "outside_register_orphan_deferred")
        self.assertEqual(debug[0]["mutation_allowed"], "no")

    def test_proposal_ids_are_deterministic_and_basis_changes_with_source_state(self):
        first, _ = build_report_transition_proposals([report_row()])
        second, _ = build_report_transition_proposals([report_row()])
        self.assertEqual(
            [(row["proposal_id"], row["proposal_basis_fingerprint"]) for row in first],
            [(row["proposal_id"], row["proposal_basis_fingerprint"]) for row in second],
        )
        changed, _ = build_report_transition_proposals(
            [report_row(content_fingerprint="changed-report-fingerprint")]
        )
        first_by_movement = {row["movement_code"]: row for row in first}
        changed_by_movement = {row["movement_code"]: row for row in changed}
        self.assertEqual(
            first_by_movement["preserve_as_history"]["proposal_id"],
            changed_by_movement["preserve_as_history"]["proposal_id"],
        )
        self.assertNotEqual(
            first_by_movement["preserve_as_history"]["proposal_basis_fingerprint"],
            changed_by_movement["preserve_as_history"]["proposal_basis_fingerprint"],
        )

    def test_empty_report_set_is_valid_and_contains_summary(self):
        report_set = build_stewardship_transition_report_set()
        self.assertEqual(report_set["transition_preview"], [])
        self.assertEqual(report_set["debug_questions"], [])
        summary = {row["summary_key"]: row["summary_value"] for row in report_set["summary"]}
        self.assertEqual(summary["proposal_total"], "0")
        self.assertEqual(summary["debug_question_total"], "0")

    def test_writer_emits_arch18_surfaces_without_apply_authority(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "qedcalc"
            reports = project / "07_reports"
            reports.mkdir(parents=True)

            bp.write_csv(
                reports / "section3_evidence_risk_register.csv",
                [evidence_row()],
                bp.SECTION3_EVIDENCE_RISK_REGISTER_FIELDS,
            )
            bp.write_csv(
                reports / "section3_evidence_relationships.csv",
                [],
                bp.SECTION3_EVIDENCE_RELATIONSHIP_FIELDS,
            )
            bp.write_csv(
                reports / "section3_report_lineage_register.csv",
                [report_row()],
                bp.SECTION3_REPORT_LINEAGE_REGISTER_FIELDS,
            )
            bp.write_csv(
                reports / "section3_report_conflict_register.csv",
                [],
                bp.SECTION3_REPORT_CONFLICT_REGISTER_FIELDS,
            )
            bp.write_csv(
                reports / "section3_cleanup_risk_candidates.csv",
                [cleanup_row()],
                bp.SECTION3_CLEANUP_RISK_CANDIDATE_FIELDS,
            )
            bp.write_csv(
                reports / "section3_return_coverage_normalization_practice.csv",
                [practice_row()],
                bp.SECTION3_RETURN_COVERAGE_NORMALIZATION_PRACTICE_FIELDS,
            )
            bp.write_csv(
                reports / "section3_manual_return_deposit_candidates.csv",
                [manual_row()],
                bp.SECTION3_MANUAL_RETURN_DEPOSIT_CANDIDATE_FIELDS,
            )
            bp.write_csv(
                reports / "section3_patch_staging_register.csv",
                [staging_row()],
                bp.SECTION3_PATCH_STAGING_REGISTER_FIELDS,
            )
            bp.write_csv(
                reports / "section3_external_orphan_adoption_deferred.csv",
                [],
                bp.SECTION3_EXTERNAL_ORPHAN_ADOPTION_DEFERRED_FIELDS,
            )

            summary = bp.section3_write_stewardship_transition_preview(project)

            self.assertGreater(summary["proposal_count"], 0)
            self.assertTrue(summary["preview_path"].exists())
            self.assertTrue(summary["debug_path"].exists())
            self.assertTrue(summary["summary_path"].exists())
            written = bp.read_csv(summary["preview_path"])
            self.assertTrue(all(row["stage_family_supported"] == "no" for row in written))
            self.assertTrue(all(row["mutation_allowed"] == "no" for row in written))
            self.assertTrue(all(row["token_spend_allowed"] == "no" for row in written))
            self.assertTrue(all(row["apply_allowed"] == "no" for row in written))
            forbidden_exact_values = {"safe", "disposable", "approved", "adopted"}
            self.assertFalse(
                forbidden_exact_values
                & {
                    str(value).strip().lower()
                    for row in written
                    for value in row.values()
                }
            )


if __name__ == "__main__":
    unittest.main()
