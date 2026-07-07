from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import book_pipeline as bp  # noqa: E402
from book_pipeline_core.sections.section3_conversion_exchange import naming  # noqa: E402
from book_pipeline_core.sections.section3_conversion_exchange.lanes import ConversionLane  # noqa: E402
from book_pipeline_core.sections.section3_conversion_exchange.lifecycle import (  # noqa: E402
    ArtifactState,
    ManualAcquisitionState,
    RecoveryClass,
    TaskState,
)
from book_pipeline_core.sections.section3_conversion_exchange.models import (  # noqa: E402
    ConversionObjectIdentity,
    PageRange,
    ProjectIdentity,
)
from book_pipeline_core.sections.section3_conversion_exchange import report_schemas  # noqa: E402


class Section3ConversionExchangeModelTests(unittest.TestCase):
    def test_page_range_handle_is_authoritative_locator_not_whole_identity(self) -> None:
        page_range = PageRange(81, 120)
        self.assertEqual(page_range.count, 40)
        self.assertEqual(page_range.handle, "p0081-p0120")

        identity = ConversionObjectIdentity(
            project_id="qedcalc",
            object_kind="chunk",
            ordinal="003",
            page_range=page_range,
            lane=ConversionLane.API_MANAGED,
            revision="r01",
            chunk_id="003__mineru_p0081-p0120__moderate",
        )
        self.assertEqual(identity.page_range.handle, "p0081-p0120")
        self.assertEqual(identity.chunk_id, "003__mineru_p0081-p0120__moderate")

    def test_canonical_conversion_name_roundtrip_and_wrong_project_detection(self) -> None:
        stem = naming.format_canonical_conversion_stem(
            project_id="Qed Calc",
            object_kind="return",
            ordinal="003",
            page_range=PageRange(81, 120),
            lane=ConversionLane.API_MANAGED,
            revision="r01",
        )
        self.assertEqual(stem, "qed_calc__return__003__p0081-p0120__api__r01")

        parsed = naming.parse_canonical_conversion_stem(stem + ".zip")
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed.project_id, "qed_calc")
        self.assertEqual(parsed.object_kind, "return")
        self.assertEqual(parsed.page_range, PageRange(81, 120))
        self.assertEqual(parsed.lane, "api")
        self.assertEqual(parsed.extension, ".zip")

        ok = naming.check_expected_project(stem + ".zip", "qed_calc")
        self.assertEqual(ok.status, "ok")

        wrong = naming.check_expected_project(stem + ".zip", "other_project")
        self.assertEqual(wrong.status, "wrong_project")
        self.assertEqual(wrong.reason_code, "CANONICAL_NAME_PROJECT_MISMATCH")

    def test_project_scoped_directory_and_filename_contracts(self) -> None:
        self.assertEqual(naming.format_project_scoped_dir("01_plan", "Qed Calc"), "01_plan_qed_calc")
        dir_info = naming.parse_project_scoped_dir("01_plan_qed_calc")
        self.assertEqual(dir_info["status"], "ok")
        self.assertEqual(dir_info["role_prefix"], "01_plan")
        self.assertEqual(dir_info["project_id"], "qed_calc")

        filename = naming.format_project_scoped_filename("Qed Calc", "nomenclature", "md")
        self.assertEqual(filename, "qed_calc__nomenclature.md")
        file_info = naming.parse_project_scoped_filename(filename)
        self.assertEqual(file_info["status"], "ok")
        self.assertEqual(file_info["project_id"], "qed_calc")
        self.assertEqual(file_info["descriptor"], "nomenclature")
        self.assertEqual(file_info["extension"], ".md")

        loose = naming.parse_project_scoped_filename("qed_calc_nomenclature.md")
        self.assertEqual(loose["status"], "ambiguous_legacy")

        wrong = naming.check_expected_project("other_project__nomenclature.md", "qed_calc")
        self.assertEqual(wrong.status, "wrong_project")
        self.assertEqual(wrong.reason_code, "PROJECT_SCOPED_FILE_MISMATCH")

    def test_legacy_chunk_name_remains_accepted_alias_with_missing_project_warning(self) -> None:
        parsed = naming.parse_legacy_chunk_name("003__mineru_p0081-p0120__moderate.pdf")
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed.object_kind, "chunk")
        self.assertEqual(parsed.ordinal, "003")
        self.assertEqual(parsed.page_range, PageRange(81, 120))
        self.assertIn("p0081-p0120", naming.build_identity_aliases(parsed))

        check = naming.check_expected_project("003__mineru_p0081-p0120__moderate.pdf", "qed_calc")
        self.assertEqual(check.status, "missing_project")
        self.assertEqual(check.reason_code, "LEGACY_NAME_HAS_NO_PROJECT_ID")

    def test_lane_and_lifecycle_vocabularies_are_importable_without_legacy_behavior(self) -> None:
        self.assertEqual(ConversionLane.API_MANAGED.value, "api")
        self.assertEqual(TaskState.DONE.value, "done")
        self.assertEqual(ArtifactState.DOWNLOAD_FAILED.value, "download_failed")
        self.assertEqual(RecoveryClass.REPARTITION_REQUIRED.value, "repartition_required")
        self.assertEqual(ManualAcquisitionState.RETURN_DEPOSITED_IN_INBOX.value, "return_deposited_in_inbox")

    def test_report_schema_constants_are_extracted_without_changing_compatibility_names(self) -> None:
        self.assertEqual(bp.SECTION3_UPLOAD_COVERAGE_FIELDS, report_schemas.SECTION3_UPLOAD_COVERAGE_FIELDS)
        self.assertEqual(bp.SECTION3_API_RUN_PREVIEW_FIELDS, report_schemas.SECTION3_API_RUN_PREVIEW_FIELDS)
        self.assertIn("chunk_id", report_schemas.SECTION3_UPLOAD_PARTITION_FIELDS)
        self.assertIn("api_state", report_schemas.SECTION3_API_RECOVERY_CLASS_FIELDS)


if __name__ == "__main__":
    unittest.main()
