import unittest

from book_pipeline_core.sections.section3_conversion_exchange.api_recovery_preview_profiles import (
    ApiRecoveryPreviewMode,
    api_recovery_preview_profile_rows,
    get_api_recovery_preview_profile,
    preview_profile_from_mapping,
)


class Section3ApiRecoveryPreviewProfileTests(unittest.TestCase):
    def test_builtin_profiles_are_switchable_and_report_only(self):
        rows = api_recovery_preview_profile_rows()
        names = {row["profile_name"] for row in rows}

        self.assertIn("prototype_safe", names)
        self.assertIn("observe_only", names)
        self.assertIn("routing_experiment", names)

        safe = get_api_recovery_preview_profile("prototype_safe")
        self.assertFalse(safe.emits_command_queue)
        self.assertFalse(safe.permits_mutation)
        self.assertFalse(safe.permits_token_spend)
        self.assertEqual(safe.state_decision_authority, "prototype_only")

    def test_mapping_profile_can_patch_preview_presentation_without_core_rewrite(self):
        profile = preview_profile_from_mapping(
            {
                "name": "local_observe",
                "extends": "prototype_safe",
                "mode": "observe_only",
                "show_operations": "no",
                "handles": ["S3-LH-037", "S3-LH-038", "LOCAL-HANDLE"],
            }
        )

        self.assertEqual(profile.name, "local_observe")
        self.assertEqual(profile.mode, ApiRecoveryPreviewMode.OBSERVE_ONLY)
        self.assertFalse(profile.show_operations)
        self.assertIn("LOCAL-HANDLE", profile.handles)


if __name__ == "__main__":
    unittest.main()
