import tempfile
import unittest
from pathlib import Path

import book_pipeline as bp
from book_pipeline_core.sections.section3_conversion_exchange.evidence_report_risk_register import (
    EvidenceStewardshipState,
    ReportLineageState,
    build_evidence_relationship_rows,
    build_evidence_report_risk_report_set,
    build_evidence_risk_register_rows,
    build_report_conflict_rows,
    build_report_lineage_rows,
)


def evidence_inventory(**overrides):
    row = {
        "project_id": "qedcalc",
        "chunk_id": "003__mineru_p0081-p0120__moderate",
        "artifact_path": "04_normalized_mineru/003/evidence/model.json",
        "artifact_name": "model.json",
        "artifact_type": "json",
        "evidence_role": "structured_json",
        "source_surface": "active_normalized",
        "source_workflow": "normalization",
        "file_count": "1",
        "total_bytes": "100",
        "content_fingerprint": "sha256:abc",
        "fingerprint_status": "available",
        "manifest_path": "04_normalized_mineru/003/evidence/evidence_manifest.json",
        "manifest_status": "available",
        "coverage_role": "coverage_support",
        "normalization_role": "normalization_evidence",
        "report_dependencies": "section3_return_stewardship_map.csv",
        "status": "observed",
    }
    row.update(overrides)
    return row


def report_inventory(name, **overrides):
    row = {
        "project_id": "qedcalc",
        "report_path": f"07_reports/{name}",
        "report_name": name,
        "row_count": "1",
        "content_fingerprint": f"sha256:{name}",
        "source_command": "",
        "producer_version": "test",
        "registry_status": "current",
        "input_state_hash": "",
        "supersedes": "",
        "path_reference_count": "0",
        "missing_path_reference_count": "0",
        "legacy_source_reference_count": "0",
        "stale": "no",
    }
    row.update(overrides)
    return row


class Section3EvidenceReportRiskRegisterTests(unittest.TestCase):
    def test_historical_evidence_is_not_disposable_by_age_or_location(self):
        rows = build_evidence_risk_register_rows(
            [
                evidence_inventory(
                    artifact_path="04_normalized_mineru/003/original_return",
                    artifact_type="directory",
                    evidence_role="legacy_original_return_snapshot",
                    source_surface="legacy_normalized",
                    category="old_original_return_dir",
                    content_fingerprint="",
                    fingerprint_status="not_hashed_large_directory",
                )
            ],
            project_id="qedcalc",
            pipeline_version="test",
            generated_at="now",
        )
        row = rows[0]
        self.assertEqual(
            row["stewardship_state"],
            EvidenceStewardshipState.HISTORICAL.value,
        )
        self.assertEqual(row["cleanup_allowed"], "no")
        self.assertEqual(row["mutation_allowed"], "no")
        self.assertIn("S3-LH-056", row["handles"])

    def test_same_content_different_roles_stays_distinct_evidence(self):
        risk_rows = build_evidence_risk_register_rows(
            [
                evidence_inventory(
                    artifact_path="04_normalized_mineru/003/evidence/original_return.zip",
                    artifact_name="original_return.zip",
                    artifact_type="zip",
                    evidence_role="original_return_checkpoint",
                    content_fingerprint="sha256:same",
                ),
                evidence_inventory(
                    artifact_path="03_return_inbox/api/003/result.zip",
                    artifact_name="result.zip",
                    artifact_type="zip",
                    evidence_role="api_return_transport",
                    source_surface="api_return_source",
                    content_fingerprint="sha256:same",
                ),
            ]
        )
        relationships = build_evidence_relationship_rows(risk_rows)
        self.assertEqual(len(relationships), 1)
        self.assertEqual(
            relationships[0]["relationship_type"],
            "same_content_different_evidentiary_role",
        )
        self.assertEqual(relationships[0]["cleanup_allowed"], "no")
        self.assertIn("S3-LH-057", relationships[0]["handles"])

    def test_regeneration_contract_does_not_prove_information_equivalence(self):
        inputs = [
            "section3_return_stewardship_map.csv",
            "section3_upload_coverage.csv",
            "section3_return_objects.csv",
            "section3_api_page_coverage.csv",
            "section3_api_artifact_audit.csv",
            "section3_manual_return_deposit_candidates.csv",
            "section3_patch_corridor_candidates.csv",
        ]
        inventory = [report_inventory(name, source_command="fixture-input") for name in inputs]
        inventory.append(
            report_inventory(
                "section3_return_coverage_normalization_practice.csv",
                source_command="section3-return-coverage-normalization-practice",
                input_state_hash="",
            )
        )
        rows = build_report_lineage_rows(inventory)
        target = next(
            row
            for row in rows
            if row["report_name"] == "section3_return_coverage_normalization_practice.csv"
        )
        self.assertEqual(target["lineage_state"], ReportLineageState.REGENERABLE.value)
        self.assertEqual(
            target["regenerable_state"],
            "regenerable_contract_known_equivalence_unproven",
        )
        self.assertEqual(target["information_equivalence"], "not_proven")
        self.assertEqual(target["cleanup_allowed"], "no")
        self.assertIn("S3-LH-058", target["handles"])

    def test_unknown_or_stale_report_enters_immutable_conflict_review(self):
        lineage = build_report_lineage_rows(
            [
                report_inventory(
                    "legacy.csv",
                    source_command="",
                    stale="yes",
                    missing_path_reference_count="2",
                )
            ]
        )
        conflicts = build_report_conflict_rows(lineage)
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(
            conflicts[0]["patch_candidate_type"],
            "report_conflict_review_candidate",
        )
        self.assertEqual(conflicts[0]["mutation_allowed"], "no")
        self.assertIn("S3-LH-059", conflicts[0]["handles"])

    def test_report_set_keeps_cleanup_candidates_blocked(self):
        report_set = build_evidence_report_risk_report_set(
            [
                evidence_inventory(
                    category="json_backup_duplicate",
                    source_surface="legacy_normalized",
                )
            ],
            [report_inventory("legacy.csv", source_command="", stale="yes")],
            project_id="qedcalc",
            pipeline_version="test",
            generated_at="now",
        )
        self.assertTrue(report_set["cleanup_risk_candidates"])
        self.assertTrue(
            all(
                row["cleanup_allowed"] == "no"
                and row["mutation_allowed"] == "no"
                and row["apply_allowed"] == "no"
                for row in report_set["cleanup_risk_candidates"]
            )
        )

    def test_cli_writer_emits_all_arch16_surfaces(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "qedcalc"
            chunk = project / "04_normalized_mineru" / "003__mineru_p0081-p0120__moderate"
            evidence = chunk / "evidence"
            reports = project / "07_reports"
            evidence.mkdir(parents=True)
            reports.mkdir(parents=True)
            (chunk / "003__mineru_p0081-p0120__moderate.md").write_text("# return\n")
            (evidence / "model.json").write_text('{"ok": true}\n')
            (evidence / "evidence_manifest.json").write_text('{"schema_version": "test"}\n')

            bp.write_csv(
                reports / "section3_return_coverage_normalization_practice.csv",
                [
                    {
                        "chunk_id": "003__mineru_p0081-p0120__moderate",
                        "practice_mode": "rehearsal",
                        "handles": "S3-LH-055",
                    }
                ],
                bp.SECTION3_RETURN_COVERAGE_NORMALIZATION_PRACTICE_FIELDS,
            )
            bp.write_csv(
                reports / "_report_registry.csv",
                [
                    {
                        "schema_version": "test",
                        "pipeline_version": "test",
                        "generated_at": "now",
                        "report_path": "07_reports/section3_return_coverage_normalization_practice.csv",
                        "report_name": "section3_return_coverage_normalization_practice.csv",
                        "report_version": "test",
                        "source_command": "section3-return-coverage-normalization-practice",
                        "scope": "section3",
                        "row_granularity": "grouped",
                        "input_state_hash": "",
                        "status": "current",
                        "supersedes": "",
                        "notes_code": "test",
                    }
                ],
                [
                    "schema_version",
                    "pipeline_version",
                    "generated_at",
                    "report_path",
                    "report_name",
                    "report_version",
                    "source_command",
                    "scope",
                    "row_granularity",
                    "input_state_hash",
                    "status",
                    "supersedes",
                    "notes_code",
                ],
            )

            summary = bp.section3_write_evidence_report_risk_register(project)

            self.assertGreaterEqual(summary["evidence_row_count"], 3)
            self.assertGreaterEqual(summary["report_row_count"], 2)
            self.assertTrue(summary["evidence_path"].exists())
            self.assertTrue(summary["relationships_path"].exists())
            self.assertTrue(summary["lineage_path"].exists())
            self.assertTrue(summary["conflicts_path"].exists())
            self.assertTrue(summary["cleanup_path"].exists())
            self.assertTrue(summary["summary_path"].exists())

            cleanup_rows = bp.read_csv(summary["cleanup_path"])
            self.assertTrue(
                all(row["cleanup_allowed"] == "no" for row in cleanup_rows)
            )


if __name__ == "__main__":
    unittest.main()
