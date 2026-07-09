import unittest

import book_pipeline as bp
from book_pipeline_core.sections.section3_conversion_exchange.chunk_selection import (
    ChunkSelectorTokenKind,
    normalize_chunk_ordinal,
    parse_chunk_selector,
    selection_filter_values,
    selection_has_unresolved_tokens,
)


class Section3ChunkSelectionTests(unittest.TestCase):
    def test_numeric_and_range_selectors_are_project_scoped_ordinals(self):
        selection = parse_chunk_selector("1,3,5-7")
        self.assertEqual(selection.ordinals, ("001", "003", "005", "006", "007"))
        self.assertIn("project_context_required_for_numeric_ordinals", selection.warnings)
        self.assertEqual(selection.as_filter_values(), ("001", "003", "005", "006", "007"))

    def test_numeric_selection_with_project_context_has_no_project_warning(self):
        selection = parse_chunk_selector("2 4", project_id="qedcalc")
        self.assertEqual(selection.ordinals, ("002", "004"))
        self.assertNotIn("project_context_required_for_numeric_ordinals", selection.warnings)

    def test_canonical_name_selection_detects_wrong_project(self):
        raw = "topology__chunk__003__p0081-p0120__api__r01.pdf"
        selection = parse_chunk_selector(raw, project_id="qedcalc")

        self.assertEqual(selection.ordinals, ("003",))
        self.assertEqual(selection.tokens[0].kind, ChunkSelectorTokenKind.CANONICAL_NAME)
        self.assertIn("wrong_project:topology", selection.warnings)

    def test_legacy_chunk_name_remains_accepted_alias(self):
        raw = "003__mineru_p0081-p0120__moderate.pdf"
        selection = parse_chunk_selector(raw, project_id="qedcalc")

        self.assertEqual(selection.ordinals, ("003",))
        self.assertEqual(selection.tokens[0].kind, ChunkSelectorTokenKind.LEGACY_CHUNK_ID)
        self.assertIn("legacy_alias_missing_project_identity", selection.warnings)
        self.assertIn("003__mineru_p0081-p0120__moderate", selection.chunk_refs)

    def test_state_derived_bulk_selectors_are_not_supported_yet(self):
        selection = parse_chunk_selector("all_failed", project_id="qedcalc")

        self.assertTrue(selection_has_unresolved_tokens("all_failed", project_id="qedcalc"))
        self.assertEqual(selection.unresolved, ("all_failed",))
        self.assertIn("state_derived_selector_requires_future_state_machine", selection.warnings)

    def test_book_pipeline_selector_wrappers_match_core(self):
        raw = "1,003__mineru_p0081-p0120__moderate.pdf"
        wrapper = bp.section3_parse_chunk_selector(raw, project_id="qedcalc")
        core = parse_chunk_selector(raw, project_id="qedcalc").as_dict()

        self.assertEqual(wrapper, core)
        self.assertEqual(
            bp.section3_chunk_selector_filter_values(raw, project_id="qedcalc"),
            selection_filter_values(raw, project_id="qedcalc"),
        )

    def test_ordinal_normalization(self):
        self.assertEqual(normalize_chunk_ordinal("7"), "007")
        self.assertEqual(normalize_chunk_ordinal("0003"), "003")
        self.assertEqual(normalize_chunk_ordinal("abc"), "")


if __name__ == "__main__":
    unittest.main()
