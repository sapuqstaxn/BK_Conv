import unittest

import book_pipeline as bp
from book_pipeline_core.sections.section3_conversion_exchange import (
    ApiWorkflowOperation,
    ApiWorkflowPreset,
    get_api_operation_descriptor,
    get_api_workflow_preset_descriptor,
    legacy_cli_hint_row,
    list_api_workflow_operations,
    list_api_workflow_presets,
    operation_is_token_spending,
    operation_requires_confirmation,
    operations_for_legacy_command,
)


class Section3ApiWorkflowOperationsTests(unittest.TestCase):
    def test_operation_descriptors_separate_refetch_from_retry(self):
        refetch = get_api_operation_descriptor(ApiWorkflowOperation.REFETCH_SELECTED)
        retry = get_api_operation_descriptor(ApiWorkflowOperation.RETRY_SELECTED)

        self.assertFalse(refetch.spends_token)
        self.assertEqual(refetch.mutation_level.value, "local_files")
        self.assertIn("S3-LH-017", refetch.danger_zone_handles)

        self.assertTrue(retry.spends_token)
        self.assertTrue(retry.requires_token_confirmation)
        self.assertEqual(retry.mutation_level.value, "local_and_remote")
        self.assertIn("S3-LH-018", retry.danger_zone_handles)

    def test_submit_reupload_and_retry_require_explicit_selection(self):
        for operation in (
            ApiWorkflowOperation.SUBMIT_SELECTED,
            ApiWorkflowOperation.REUPLOAD_SELECTED,
            ApiWorkflowOperation.RETRY_SELECTED,
        ):
            descriptor = get_api_operation_descriptor(operation)
            self.assertTrue(descriptor.requires_selected_chunks)
            self.assertTrue(descriptor.requires_source_pdf)
            self.assertTrue(operation_requires_confirmation(operation))

    def test_one_button_surface_is_named_preset_not_universal_button(self):
        presets = list_api_workflow_presets()
        self.assertIn("status_only", presets)
        self.assertIn("refresh_downloads_selected", presets)
        self.assertIn("retry_conversions_selected", presets)

        refresh = get_api_workflow_preset_descriptor(ApiWorkflowPreset.REFRESH_DOWNLOADS_SELECTED)
        self.assertEqual(
            tuple(operation.value for operation in refresh.operations),
            ("refetch_selected", "normalize_selected"),
        )
        self.assertFalse(refresh.requires_confirmation)

        retry = get_api_workflow_preset_descriptor("retry_conversions_selected")
        self.assertTrue(retry.requires_confirmation)
        self.assertTrue(retry.requires_selected_chunks)

    def test_legacy_command_mapping_is_non_executing_contract(self):
        self.assertIn("refetch_selected", operations_for_legacy_command("section3-api-refetch-downloads"))
        self.assertIn("fetch_selected", operations_for_legacy_command("mineru-api-fetch"))
        self.assertIn("retry_selected", operations_for_legacy_command("section3-api-retry-conversions"))

        row = legacy_cli_hint_row(ApiWorkflowOperation.RETRY_SELECTED)
        self.assertEqual(row["primary_legacy_command"], "section3-api-retry-conversions")
        self.assertEqual(row["confirmation_flag"], "--confirm-conversion-retry")

    def test_book_pipeline_wrappers_match_core_contracts(self):
        self.assertIn("retry_selected", bp.section3_api_workflow_operation_values())
        self.assertIn("status_only", bp.section3_api_workflow_preset_values())
        self.assertTrue(bp.section3_api_operation_is_token_spending("retry_selected"))
        self.assertFalse(bp.section3_api_operation_is_token_spending("refetch_selected"))

        core_row = get_api_operation_descriptor("refetch_selected").as_contract_row()
        wrapper_row = bp.section3_api_workflow_operation_row("refetch_selected")
        self.assertEqual(wrapper_row, core_row)

        hint = bp.section3_api_legacy_cli_hint_row("retry_selected")
        self.assertEqual(hint["primary_legacy_command"], "section3-api-retry-conversions")

    def test_operations_are_stable_handles_not_state_recommendations(self):
        operations = set(list_api_workflow_operations())
        self.assertEqual(
            {
                "status",
                "submit_selected",
                "poll_selected",
                "fetch_selected",
                "refetch_selected",
                "retry_selected",
                "reupload_selected",
                "normalize_selected",
                "build_reupload_queue",
            },
            operations,
        )
        self.assertTrue(operation_is_token_spending("submit_selected"))


if __name__ == "__main__":
    unittest.main()
