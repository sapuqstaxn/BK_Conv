from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import launcher  # noqa: E402


class LauncherTests(unittest.TestCase):
    def test_infer_version_from_patch_name(self) -> None:
        self.assertEqual(
            launcher.infer_version_from_name("book_pipeline_milestone3_4_6_git_aware_launcher_patch.zip"),
            "3.4.6",
        )

    def test_find_update_root_handles_nested_zip_shape(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            nested = root / "book_pipeline_milestone3_4_6"
            nested.mkdir()
            (nested / "book_pipeline.py").write_text("# backend\n", encoding="utf-8")
            found = launcher.find_update_root(root)
            self.assertEqual(found, nested)

    def test_copy_candidate_filters_runtime_outputs(self) -> None:
        self.assertTrue(launcher.is_copy_candidate("book_pipeline.py"))
        self.assertTrue(launcher.is_copy_candidate("tests/test_launcher.py"))
        self.assertTrue(launcher.is_copy_candidate("README_GIT_AWARE_LAUNCHER_PATCH.md"))
        self.assertFalse(launcher.is_copy_candidate("__pycache__/x.pyc"))
        self.assertFalse(launcher.is_copy_candidate("07_reports/output.csv"))
        self.assertFalse(launcher.is_copy_candidate("03_return_inbox/api/raw.zip"))


if __name__ == "__main__":
    unittest.main()
