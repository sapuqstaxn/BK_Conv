from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import book_pipeline as bp  # noqa: E402
from book_pipeline_core.sections.section3_conversion_exchange import report_policy  # noqa: E402
from book_pipeline_core.sections.section3_conversion_exchange import report_rows  # noqa: E402


class Section3ReportPolicyTests(unittest.TestCase):
    def test_truncate_preview_is_deterministic_and_compact(self) -> None:
        values = ["b", "a", "b", "", "c", "d"]
        self.assertEqual(report_policy.truncate_preview(values, limit=2), "b;a;...(+2 more)")
        self.assertEqual(bp.section3_truncate_preview(values, limit=2), "b;a;...(+2 more)")

    def test_status_counts_match_wrapper(self) -> None:
        rows = [{"status": "ok"}, {"status": "ok"}, {"status": "bad"}, {"status": ""}]
        self.assertEqual(report_policy.status_count(rows, "status", "ok"), 2)
        self.assertEqual(bp.section3_status_count(rows, "status", "bad"), 1)
        self.assertEqual(report_policy.grouped_status_counts(rows, "status"), {"": 1, "bad": 1, "ok": 2})
        self.assertEqual(bp.section3_grouped_status_counts(rows, "status"), {"": 1, "bad": 1, "ok": 2})

    def test_compact_path_reference_rejects_absolute_path_identity(self) -> None:
        blocked = report_policy.compact_path_reference("C:/BookPipelineRepo/07_reports", "x.csv")
        self.assertEqual(blocked["path_reference_status"], "blocked_absolute_path")
        ok = bp.section3_compact_path_reference("REPORTS", "section3/audit.csv")
        self.assertEqual(ok["path_reference_status"], "ok")
        self.assertTrue(bp.section3_require_no_absolute_path("REPORTS/section3/audit.csv"))
        self.assertFalse(bp.section3_require_no_absolute_path("/tmp/book_pipeline/audit.csv"))

    def test_report_rows_keep_identity_compact(self) -> None:
        row = report_rows.make_legacy_assumption_handle_row(
            handle_id="S3-LH-007",
            name="report CSV as implicit identity registry",
            current_status="tolerated_old_reporting_behavior",
            risk="turns_csv_files_into_identity_authority",
            future_action="keep_reports_compact",
        )
        self.assertEqual(row["handle_id"], "S3-LH-007")
        wrapped = bp.section3_make_legacy_assumption_handle_row(**row)
        self.assertEqual(wrapped, row)

    def test_nomenclature_mismatch_row_detects_wrong_project_lane_and_kind(self) -> None:
        row = report_rows.make_nomenclature_mismatch_row(
            expected_project_id="qed_calc",
            observed_name="topology__return_index.md",
            expected_lane="api",
            observed_lane="manual",
            expected_object_kind="return",
            observed_object_kind="chunk",
        )
        self.assertIn("wrong_project", row["status"])
        self.assertIn("wrong_lane", row["status"])
        self.assertIn("wrong_object_kind", row["status"])
        wrapped = bp.section3_make_nomenclature_mismatch_row(
            expected_project_id="qed_calc",
            observed_name="qed_calc__return_index.md",
        )
        self.assertEqual(wrapped["status"], "ok")


if __name__ == "__main__":
    unittest.main()
