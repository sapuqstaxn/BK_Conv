import unittest

import book_pipeline as bp
from book_pipeline_core.sections.section3_conversion_exchange import (
    ReturnNomenclatureGate,
    ReturnNomenclatureState,
    classify_return_nomenclature,
    return_nomenclature_target_row,
)


class Section3ReturnNomenclatureGateTests(unittest.TestCase):
    def test_canonical_return_name_passes_without_rename(self):
        check = classify_return_nomenclature(
            "qedcalc__return__003__p0081-p0120__api__r01.zip",
            project_id="qedcalc",
            expected_object_kind="return",
        )

        self.assertEqual(ReturnNomenclatureState.CANONICAL, check.state)
        self.assertEqual(ReturnNomenclatureGate.NONE, check.gate)
        self.assertEqual("CANONICAL_RETURN_NOMENCLATURE", check.reason_code)

    def test_empty_name_can_still_derive_canonical_target_without_renaming(self):
        row = bp.section3_classify_return_nomenclature(
            "",
            project_id="qedcalc",
            expected_object_kind="return",
            ordinal="003",
            page_range="p0081-p0120",
            lane="api",
            revision="r01",
        )

        self.assertEqual("unknown", row["state"])
        self.assertEqual("canonical_target_available", row["gate"])
        self.assertEqual("qedcalc__return__003__p0081-p0120__api__r01", row["expected_canonical_stem"])
        self.assertIn("S3-LH-036", row["handles"])

    def test_legacy_alias_is_accepted_but_requires_alias_record(self):
        check = classify_return_nomenclature(
            "003__mineru_p0081-p0120__moderate.pdf",
            project_id="qedcalc",
            expected_object_kind="return",
        )

        self.assertEqual(ReturnNomenclatureState.LEGACY_ALIAS, check.state)
        self.assertEqual(ReturnNomenclatureGate.ALIAS_RECORD_REQUIRED, check.gate)
        self.assertIn("S3-LH-033", check.handles)

    def test_retry_revision_ambiguous_blocks_automation(self):
        check = classify_return_nomenclature(
            "qedcalc__return__003__p0081-p0120__api__r01.zip",
            project_id="qedcalc",
            expected_object_kind="return",
            retry_or_repartition=True,
            revision="r02",
        )

        self.assertEqual(ReturnNomenclatureState.RETRY_REVISION_AMBIGUOUS, check.state)
        self.assertEqual(ReturnNomenclatureGate.NOMENCLATURE_REVIEW_REQUIRED, check.gate)
        self.assertTrue(check.automation_blocked)
        self.assertIn("S3-LH-034", check.handles)

    def test_target_row_records_chunk_return_and_evidence_proposal(self):
        row = return_nomenclature_target_row(
            project_id="qedcalc",
            ordinal="3",
            page_range="p0081-p0120",
            lane="api",
            revision="r01",
        )

        self.assertEqual("qedcalc__chunk__003__p0081-p0120__api__r01.pdf", row["chunk_pdf"])
        self.assertEqual("qedcalc__return__003__p0081-p0120__api__r01.zip", row["return_zip"])
        self.assertEqual("qedcalc__evidence__003__p0081-p0120__api__r01", row["evidence_folder"])
        self.assertEqual("proposal_only_no_rename", row["status"])


if __name__ == "__main__":
    unittest.main()
