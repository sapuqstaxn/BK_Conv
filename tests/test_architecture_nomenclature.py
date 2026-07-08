from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from book_pipeline_core.shared import nomenclature  # noqa: E402
from book_pipeline_core.sections.section3_conversion_exchange import naming as section3_naming  # noqa: E402
from book_pipeline_core.sections.section3_conversion_exchange.models import PageRange  # noqa: E402
from book_pipeline_core.sections.section3_conversion_exchange.lanes import ConversionLane  # noqa: E402


class ArchitectureNomenclatureTests(unittest.TestCase):
    def test_project_scoped_dir_and_file_roundtrip(self) -> None:
        directory = nomenclature.format_project_scoped_dir("01_plan", "Qed Calc")
        self.assertEqual(directory, "01_plan_qed_calc")
        parsed_dir = nomenclature.parse_project_scoped_dir(directory)
        self.assertEqual(parsed_dir.status, "ok")
        self.assertEqual(parsed_dir.role_prefix, "01_plan")
        self.assertEqual(parsed_dir.project_id, "qed_calc")

        filename = nomenclature.format_project_scoped_filename("Qed Calc", "conversion_manifest", "json")
        self.assertEqual(filename, "qed_calc__conversion_manifest.json")
        parsed_file = nomenclature.parse_project_scoped_filename(filename)
        self.assertEqual(parsed_file.status, "ok")
        self.assertEqual(parsed_file.project_id, "qed_calc")
        self.assertEqual(parsed_file.descriptor, "conversion_manifest")
        self.assertEqual(parsed_file.extension, ".json")

    def test_double_underscore_keeps_project_ids_with_underscores_unambiguous(self) -> None:
        parsed = nomenclature.parse_project_scoped_filename("qed_calc__nomenclature.md")
        self.assertEqual(parsed.status, "ok")
        self.assertEqual(parsed.project_id, "qed_calc")
        self.assertEqual(parsed.descriptor, "nomenclature")

        loose = nomenclature.parse_project_scoped_filename("qed_calc_nomenclature.md")
        self.assertEqual(loose.status, "ambiguous_legacy")

    def test_project_mismatch_is_detectable_from_name_without_csv(self) -> None:
        wrong_file = nomenclature.classify_project_mismatch("qed_calc", "topology__nomenclature.md")
        self.assertEqual(wrong_file.status, "wrong_project")
        self.assertEqual(wrong_file.reason_code, "PROJECT_SCOPED_FILE_MISMATCH")

        wrong_dir = nomenclature.classify_project_mismatch("qed_calc", "01_plan_topology")
        self.assertEqual(wrong_dir.status, "wrong_project")
        self.assertEqual(wrong_dir.reason_code, "PROJECT_SCOPED_DIR_MISMATCH")

    def test_section3_project_scoped_wrappers_still_match_shared_contract(self) -> None:
        self.assertEqual(
            section3_naming.format_project_scoped_filename("Qed Calc", "nomenclature", "md"),
            nomenclature.format_project_scoped_filename("Qed Calc", "nomenclature", "md"),
        )
        self.assertEqual(
            section3_naming.parse_project_scoped_filename("qed_calc__nomenclature.md")["project_id"],
            "qed_calc",
        )

    def test_canonical_section3_name_carries_project_lane_revision_and_range(self) -> None:
        stem = section3_naming.format_canonical_conversion_stem(
            project_id="Qed Calc",
            object_kind="return",
            ordinal="003",
            page_range=PageRange(81, 120),
            lane=ConversionLane.API_MANAGED,
            revision="r02",
        )
        self.assertEqual(stem, "qed_calc__return__003__p0081-p0120__api__r02")
        parsed = section3_naming.parse_canonical_conversion_stem(stem + ".zip")
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed.project_id, "qed_calc")
        self.assertEqual(parsed.page_range, PageRange(81, 120))
        self.assertEqual(parsed.lane, "api")
        self.assertEqual(parsed.revision, "r02")


if __name__ == "__main__":
    unittest.main()
