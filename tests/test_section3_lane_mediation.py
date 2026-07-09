import tempfile
import unittest
from pathlib import Path

import book_pipeline as bp
from book_pipeline_core.sections.section3_conversion_exchange.api_workflow_operations import ApiWorkflowOperation
from book_pipeline_core.sections.section3_conversion_exchange.lane_mediation import (
    Section3MediatingForm,
    lane_movement_contract_rows,
    lane_service_rows,
    mediating_form_contract_rows,
    movement_ids_for_operations,
    movements_for_operation,
)


class Section3LaneMediationTests(unittest.TestCase):
    def test_api_lane_records_repeatable_movement_not_label_only(self) -> None:
        rows = lane_movement_contract_rows("api")
        by_id = {row["movement_id"]: row for row in rows}

        self.assertIn("api_submit_selected", by_id)
        self.assertIn("api_accommodate_token_capacity", by_id)
        self.assertIn("api_prove_return_coverage", by_id)

        submit = by_id["api_submit_selected"]
        self.assertEqual(submit["stable_mediating_form"], "operation_handle_sequence")
        self.assertEqual(submit["operation_handles"], "submit_selected")
        self.assertEqual(submit["mutation_boundary"], "remote_api")
        self.assertEqual(submit["current_status"], "explicit_confirmation_required")
        self.assertIn("S3-LH-040", submit["handle_ids"])
        self.assertIn("ApiWorkflowOperation.SUBMIT_SELECTED", submit["repeatable_code_surface"])

        for row in rows:
            self.assertTrue(row["stable_mediating_form"], row)
            self.assertTrue(row["repeatable_code_surface"], row)
            self.assertTrue(row["obstruction_context"], row)

    def test_manual_lane_reuses_forms_without_api_token_spend(self) -> None:
        rows = lane_movement_contract_rows("manual")
        text = "\n".join(row["stable_mediating_form"] + " " + row["shared_service"] for row in rows)

        self.assertIn("page_range_partition", text)
        self.assertIn("normalization_contract", text)
        self.assertIn("coverage_interface", text)
        self.assertNotIn("token_budget_record", text)

    def test_orphan_adoption_lane_is_reserved_not_active_automation(self) -> None:
        rows = lane_movement_contract_rows("orphan")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["lane"], "external_adoption")
        self.assertEqual(rows[0]["stable_mediating_form"], "adoption_alias_record")
        self.assertEqual(rows[0]["current_status"], "postponed")

        active_only = lane_movement_contract_rows("orphan", include_postponed=False)
        self.assertEqual(active_only, [])

    def test_operation_to_movement_mapping_bridges_recovery_preview_operations(self) -> None:
        movements = movement_ids_for_operations("fetch_selected;normalize_selected")
        self.assertIn("api_acquire_return_artifacts", movements)
        self.assertIn("api_normalize_selected_returns", movements)
        self.assertIn("manual_normalize_and_prove", movements)

        submit_movements = movements_for_operation(ApiWorkflowOperation.SUBMIT_SELECTED)
        self.assertEqual([movement.movement_id for movement in submit_movements], ["api_submit_selected"])

    def test_form_and_service_rows_are_script_surfaces(self) -> None:
        forms = {row["form_id"]: row for row in mediating_form_contract_rows()}
        self.assertIn(Section3MediatingForm.RETURN_NOMENCLATURE_GATE.value, forms)
        self.assertIn("visible gate", forms["return_nomenclature_gate"]["variable_practice_note"])

        services = {row["shared_service"]: row for row in lane_service_rows()}
        self.assertIn("normalization", services)
        self.assertIn("api", services["normalization"]["lanes"])
        self.assertIn("manual", services["normalization"]["lanes"])

    def test_book_pipeline_wrapper_writes_mediation_reports(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "qedcalc"
            (project / "07_reports").mkdir(parents=True)

            summary = bp.section3_write_lane_mediation_map(project, lane="api", include_postponed=False)

            self.assertGreater(summary["movement_row_count"], 5)
            movement_rows = bp.read_csv(summary["movement_path"])
            self.assertTrue(all(row["lane"] == "api" for row in movement_rows))
            self.assertTrue(any(row["movement_id"] == "api_submit_selected" for row in movement_rows))

            form_rows = bp.read_csv(summary["forms_path"])
            service_rows = bp.read_csv(summary["services_path"])
            self.assertTrue(any(row["form_id"] == "operation_handle_sequence" for row in form_rows))
            self.assertTrue(any(row["shared_service"] == "coverage_interface" for row in service_rows))


if __name__ == "__main__":
    unittest.main()
