from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import book_pipeline as bp  # noqa: E402
from book_pipeline_core.sections.section3_conversion_exchange import identity_matching, legacy_dialects  # noqa: E402


UPLOAD_FIELDS = [
    "upload_index", "batch_id", "chunk_id", "unit_id", "title", "pdf_start", "pdf_end",
    "page_count", "quality", "expected_pdf_name", "process_status", "upload_method",
    "api_task_id", "api_state", "api_error", "return_path", "normalized_path",
]


def make_project() -> Path:
    project = Path(tempfile.mkdtemp(prefix="book_pipeline_section3_identity_helpers_"))
    for folder in bp.PROJECT_FOLDERS:
        (project / folder).mkdir(parents=True, exist_ok=True)
    return project


def upload_rows() -> list[dict]:
    return [{
        "upload_index": "003",
        "batch_id": "batch_001",
        "chunk_id": "003__mineru_p0081-p0120__moderate",
        "unit_id": "mineru_p0081-p0120",
        "title": "Pages 81-120",
        "pdf_start": "81",
        "pdf_end": "120",
        "page_count": "40",
        "quality": "moderate",
        "expected_pdf_name": "003__mineru_p0081-p0120__moderate.pdf",
        "process_status": "queued",
        "upload_method": "api",
        "api_task_id": "",
        "api_state": "",
        "api_error": "",
        "return_path": "",
        "normalized_path": "",
    }]


class Section3IdentityHelperTests(unittest.TestCase):
    def test_legacy_client_suffix_strips_to_upload_stem(self) -> None:
        value = legacy_dialects.strip_client_task_suffix(
            "003__mineru_p0081-p0120__moderate.pdf-abcdef123456"
        )
        self.assertEqual(value, "003__mineru_p0081-p0120__moderate")
        self.assertEqual(
            bp.section3_client_folder_upload_stem("003__mineru_p0081-p0120__moderate.pdf-abcdef123456"),
            value,
        )

    def test_legacy_dialect_aliases_match_book_pipeline_wrapper(self) -> None:
        name = "003_mineru_p0081-p0120_moderate"
        self.assertIn("003__mineru_p0081-p0120__moderate", legacy_dialects.upload_name_dialect_aliases(name))
        self.assertEqual(bp.upload_name_dialect_aliases(name), legacy_dialects.upload_name_dialect_aliases(name))

    def test_best_upload_manifest_match_wrapper_matches_core_helper(self) -> None:
        project = make_project()
        rows = upload_rows()
        bp.write_csv(project / "01_plan" / "upload_manifest.csv", rows, UPLOAD_FIELDS)
        md_path = project / "03_return_inbox" / "api" / "batch" / "003__mineru_p0081-p0120__moderate" / "full.md"
        md_path.parent.mkdir(parents=True)
        md_path.write_text("# test", encoding="utf-8")

        wrapper = bp.best_upload_manifest_match(project, "003__mineru_p0081-p0120__moderate", md_path)
        core = identity_matching.best_upload_manifest_match(rows, "003__mineru_p0081-p0120__moderate", md_path)
        self.assertEqual(wrapper, core)
        self.assertEqual(wrapper[0], 0)
        self.assertGreaterEqual(wrapper[1], 400)

    def test_best_upload_manifest_match_from_names_wrapper_matches_core_helper(self) -> None:
        project = make_project()
        rows = upload_rows()
        bp.write_csv(project / "01_plan" / "upload_manifest.csv", rows, UPLOAD_FIELDS)
        names = ["MinerU_Batch_Export_0003_003_mineru_p0081-p0120_moderate"]

        wrapper = bp.best_upload_manifest_match_from_names(project, names)
        core = identity_matching.best_upload_manifest_match_from_names(rows, names)
        self.assertEqual(wrapper, core)
        self.assertEqual(wrapper[0], 0)
        self.assertGreaterEqual(wrapper[1], 400)

    def test_score_identity_against_upload_wrapper_matches_core_helper(self) -> None:
        upload_row = upload_rows()[0]
        identity_row = {
            "upload_name": "003__mineru_p0081-p0120__moderate",
            "return_name": "003__mineru_p0081-p0120__moderate",
            "upload_index": "003",
            "page_start": "81",
            "page_end": "120",
            "quality": "moderate",
            "unit_id": "mineru_p0081-p0120",
        }
        self.assertEqual(
            bp.score_identity_against_upload(identity_row, upload_row),
            identity_matching.score_identity_against_upload(identity_row, upload_row),
        )


if __name__ == "__main__":
    unittest.main()
