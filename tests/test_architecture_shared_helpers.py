from pathlib import Path
import json
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import book_pipeline as bp  # noqa: E402
from book_pipeline_core.shared import csv_io, json_io, naming, path_utils, text_io, time_utils  # noqa: E402


class ArchitectureSharedHelpersTests(unittest.TestCase):
    def test_csv_core_and_compat_wrappers_match(self) -> None:
        root = Path(tempfile.mkdtemp(prefix="book_pipeline_shared_csv_"))
        core_path = root / "core.csv"
        wrapper_path = root / "wrapper.csv"
        rows = [{"b": "2", "a": "1", "extra": "x"}]
        fields = ["a", "b"]

        csv_io.write_csv(core_path, rows, fields)
        bp.write_csv(wrapper_path, rows, fields)

        self.assertEqual(csv_io.read_csv(core_path), [{"a": "1", "b": "2"}])
        self.assertEqual(bp.read_csv(wrapper_path), csv_io.read_csv(core_path))

    def test_csv_preserve_fields_core_and_wrapper_match(self) -> None:
        root = Path(tempfile.mkdtemp(prefix="book_pipeline_shared_preserve_"))
        core_path = root / "core_preserve.csv"
        wrapper_path = root / "wrapper_preserve.csv"
        rows = [{"late": "z", "first": "a"}, {"second": "b", "first": "c"}]
        preferred = ["first"]

        csv_io.write_csv_preserve_fields(core_path, rows, preferred)
        bp.write_csv_preserve_fields(wrapper_path, rows, preferred)

        self.assertEqual(csv_io.read_csv(core_path), bp.read_csv(wrapper_path))
        self.assertEqual(list(csv_io.read_csv(core_path)[0].keys()), ["first", "late", "second"])

    def test_json_and_text_core_and_compat_wrappers_match(self) -> None:
        root = Path(tempfile.mkdtemp(prefix="book_pipeline_shared_json_"))
        text_path = root / "nested" / "text.txt"
        json_path = root / "nested" / "data.json"
        data = {"z": [3, 2, 1], "a": "alpha"}

        text_io.write_text_safely(text_path, "hello")
        self.assertEqual(bp.read_text_safely(text_path), "hello")

        bp.write_json_safely(json_path, data)
        self.assertEqual(json_io.read_json_safely(json_path), data)
        self.assertEqual(bp.read_json_safely(json_path), data)
        self.assertEqual(bp.read_json_safely(root / "missing.json", default={"ok": True}), {"ok": True})

    def test_naming_path_and_time_wrappers_match_core(self) -> None:
        root = Path(tempfile.mkdtemp(prefix="book_pipeline_shared_names_"))
        child = root / "a" / "b.txt"
        child.parent.mkdir(parents=True)
        child.write_text("x", encoding="utf-8")

        self.assertEqual(bp.sanitize_name("MinerU_markdown_A B.pdf"), naming.sanitize_name("MinerU_markdown_A B.pdf"))
        self.assertEqual(bp.natural_key("part10"), naming.natural_key("part10"))
        self.assertEqual(bp.rel_to_project(root, child), path_utils.rel_to_project(root, child))
        self.assertTrue(bp.path_is_inside(child, root))
        self.assertEqual(len(time_utils.current_timestamp()), len(bp.current_timestamp()))


if __name__ == "__main__":
    unittest.main()
