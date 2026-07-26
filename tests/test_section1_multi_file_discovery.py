"""Tests for read-only multi-file discovery and order previews."""

from __future__ import annotations

import csv
import inspect
import json
import tempfile
import unittest
from pathlib import Path

from book_pipeline_core.sections.section1_project_intake.dock import (
    FileSystemSection1Dock,
)
from book_pipeline_core.sections.section1_project_intake.multi_file import (
    SourceOrderMode,
    discover_source_materials,
    inspect_selected_source_materials,
    ordered_paths,
    preview_source_order,
)
from book_pipeline_core.sections.section1_project_intake.multi_file_dock import (
    FileSystemSection1MultiFileDock,
)
from book_pipeline_core.sections.section1_project_intake.multi_file_ports import (
    Section1MultiFileDiscoveryPort,
)
from book_pipeline_core.sections.section1_project_intake.ports import (
    Section1ProjectIntakePort,
)


def page_count_from_name(path: Path) -> int:
    value = path.stem.rsplit("_", maxsplit=1)[-1]
    return int(value)


def make_pdf(path: Path, content: bytes = b"pdf") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


class MultiFileDiscoveryTests(unittest.TestCase):
    def test_selected_files_preserve_caller_order_and_record_source_facts(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            first = make_pdf(root / "Week 10_5.pdf", b"first")
            second = make_pdf(root / "Week 2_3.pdf", b"second")

            report = inspect_selected_source_materials(
                [first, second],
                root=root,
                page_counter=page_count_from_name,
            )

            self.assertEqual(
                [item.source_ref for item in report.materials],
                ["Week 10_5.pdf", "Week 2_3.pdf"],
            )
            self.assertEqual(
                [item.discovery_index for item in report.materials],
                [1, 2],
            )
            self.assertEqual([item.page_count for item in report.materials], [5, 3])
            self.assertEqual(report.materials[0].size_bytes, len(b"first"))
            self.assertEqual(report.rows()[0]["source_page_start"], 1)
            self.assertEqual(report.rows()[0]["source_page_end"], 5)

    def test_directory_discovery_filters_suffixes_and_supports_recursion(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            make_pdf(root / "top_1.pdf")
            make_pdf(root / "nested" / "inside_2.pdf")
            (root / "notes.txt").write_text("ignore", encoding="utf-8")

            shallow = discover_source_materials(
                root,
                page_counter=page_count_from_name,
            )
            recursive = discover_source_materials(
                root,
                recursive=True,
                page_counter=page_count_from_name,
            )

            self.assertEqual(
                {item.file_name for item in shallow.materials},
                {"top_1.pdf"},
            )
            self.assertEqual(
                {item.source_ref for item in recursive.materials},
                {"top_1.pdf", "nested/inside_2.pdf"},
            )

    def test_page_count_failure_is_reported_without_dropping_the_file(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = make_pdf(root / "broken.pdf")

            report = inspect_selected_source_materials(
                [source],
                root=root,
                page_counter=lambda _: (_ for _ in ()).throw(RuntimeError("bad PDF")),
            )

            self.assertEqual(len(report.materials), 1)
            self.assertIsNone(report.materials[0].page_count)
            self.assertEqual(report.issues[0].code, "page_count_unavailable")

    def test_optional_fingerprint_is_attached_without_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = make_pdf(root / "source.pdf", b"stable")

            before = source.read_bytes()
            report = inspect_selected_source_materials(
                [source],
                root=root,
                page_counter=None,
                include_fingerprints=True,
            )
            after = source.read_bytes()

            self.assertEqual(before, after)
            self.assertIsNotNone(report.materials[0].fingerprint)
            self.assertEqual(
                report.materials[0].as_dict()["source_sha256"],
                report.materials[0].fingerprint.digest,
            )

    def test_missing_directory_and_non_directory_inputs_fail_clearly(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = make_pdf(root / "source.pdf")

            with self.assertRaises(FileNotFoundError):
                discover_source_materials(root / "missing", page_counter=None)
            with self.assertRaises(NotADirectoryError):
                discover_source_materials(source, page_counter=None)

    def test_duplicate_selected_path_is_reported_once(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = make_pdf(root / "source.pdf")

            report = inspect_selected_source_materials(
                [source, source],
                root=root,
                page_counter=None,
            )

            self.assertEqual(len(report.materials), 1)
            self.assertEqual(report.issues[0].code, "duplicate_selection")

    def test_discovery_and_order_preview_do_not_write_project_state(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            first = make_pdf(root / "Week 1_2.pdf", b"one")
            second = make_pdf(root / "Week 2_3.pdf", b"two")
            order_csv = root / "order.csv"
            order_csv.write_text(
                "file_name,order\nWeek 2_3.pdf,1\nWeek 1_2.pdf,2\n",
                encoding="utf-8",
            )
            before = {
                path.relative_to(root).as_posix(): path.read_bytes()
                for path in root.rglob("*")
                if path.is_file()
            }

            report = inspect_selected_source_materials(
                [first, second],
                root=root,
                page_counter=page_count_from_name,
                include_fingerprints=True,
            )
            preview_source_order(
                report,
                SourceOrderMode.CSV,
                csv_path=order_csv,
            )

            after = {
                path.relative_to(root).as_posix(): path.read_bytes()
                for path in root.rglob("*")
                if path.is_file()
            }
            self.assertEqual(before, after)

    def test_relative_selected_paths_resolve_against_the_declared_root(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = make_pdf(root / "nested" / "lecture.pdf")

            report = inspect_selected_source_materials(
                [Path("nested/lecture.pdf")],
                root=root,
                page_counter=None,
            )

            self.assertEqual(report.materials[0].path, source.resolve())
            self.assertEqual(report.materials[0].source_ref, "nested/lecture.pdf")


class SourceOrderPreviewTests(unittest.TestCase):
    def _report(self, root: Path):
        paths = [
            make_pdf(root / "Week 10_2.pdf"),
            make_pdf(root / "Week 2_3.pdf"),
            make_pdf(root / "Week 1_4.pdf"),
        ]
        return inspect_selected_source_materials(
            paths,
            root=root,
            page_counter=page_count_from_name,
        )

    def test_discovery_name_and_windows_natural_orders_remain_distinct(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            report = self._report(Path(temporary))

            discovery = preview_source_order(report, SourceOrderMode.DISCOVERY)
            lexical = preview_source_order(report, SourceOrderMode.NAME)
            natural = preview_source_order(report, SourceOrderMode.WINDOWS_NATURAL)

            self.assertEqual(
                [item.file_name for item in discovery.materials],
                ["Week 10_2.pdf", "Week 2_3.pdf", "Week 1_4.pdf"],
            )
            self.assertEqual(
                [item.file_name for item in lexical.materials],
                ["Week 10_2.pdf", "Week 1_4.pdf", "Week 2_3.pdf"],
            )
            self.assertEqual(
                [item.file_name for item in natural.materials],
                ["Week 1_4.pdf", "Week 2_3.pdf", "Week 10_2.pdf"],
            )

    def test_order_rows_include_provisional_merged_page_ranges(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            report = self._report(Path(temporary))
            natural = preview_source_order(report, SourceOrderMode.WINDOWS_NATURAL)

            rows = natural.rows()

            self.assertEqual(
                [
                    (row["merged_page_start"], row["merged_page_end"])
                    for row in rows
                ],
                [(1, 4), (5, 7), (8, 9)],
            )

    def test_unknown_page_count_stops_later_merged_range_claims(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            paths = [
                make_pdf(root / "known.pdf"),
                make_pdf(root / "unknown.pdf"),
                make_pdf(root / "later.pdf"),
            ]
            counts = {"known.pdf": 2, "unknown.pdf": None, "later.pdf": 3}

            def count(path: Path) -> int:
                value = counts[path.name]
                if value is None:
                    raise RuntimeError("unknown")
                return value

            report = inspect_selected_source_materials(
                paths,
                root=root,
                page_counter=count,
            )
            rows = preview_source_order(report, SourceOrderMode.DISCOVERY).rows()

            self.assertEqual(
                (rows[0]["merged_page_start"], rows[0]["merged_page_end"]),
                (1, 2),
            )
            self.assertIsNone(rows[1]["merged_page_start"])
            self.assertIsNone(rows[2]["merged_page_start"])

    def test_csv_order_accepts_old_style_filename_and_numeric_order_columns(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            report = self._report(root)
            order_csv = root / "assembly_order.csv"
            with order_csv.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(
                    handle,
                    fieldnames=["file_name", "assembly_order"],
                )
                writer.writeheader()
                writer.writerow({"file_name": "Week 10_2.pdf", "assembly_order": "3"})
                writer.writerow({"file_name": "Week 2_3.pdf", "assembly_order": "2"})
                writer.writerow({"file_name": "Week 1_4.pdf", "assembly_order": "1"})

            preview = preview_source_order(
                report,
                SourceOrderMode.CSV,
                csv_path=order_csv,
            )

            self.assertEqual(preview.source_column, "file_name")
            self.assertEqual(preview.order_column, "assembly_order")
            self.assertEqual(
                [item.file_name for item in preview.materials],
                ["Week 1_4.pdf", "Week 2_3.pdf", "Week 10_2.pdf"],
            )
            self.assertEqual(preview.omitted_source_refs, ())

    def test_csv_order_accepts_windows_style_relative_paths(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            first = make_pdf(root / "week1" / "lecture.pdf")
            second = make_pdf(root / "week2" / "sheet.pdf")
            report = inspect_selected_source_materials(
                [first, second],
                root=root,
                page_counter=None,
            )
            order_csv = root / "order.csv"
            order_csv.write_text(
                "relative_path\nweek2\\sheet.pdf\nweek1\\lecture.pdf\n",
                encoding="utf-8",
            )

            preview = preview_source_order(
                report,
                SourceOrderMode.CSV,
                csv_path=order_csv,
            )

            self.assertEqual(
                [item.source_ref for item in preview.materials],
                ["week2/sheet.pdf", "week1/lecture.pdf"],
            )

    def test_csv_omissions_are_explicit_and_may_be_appended_only_by_request(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            report = self._report(root)
            order_csv = root / "order.csv"
            order_csv.write_text("file_name\nWeek 2_3.pdf\n", encoding="utf-8")

            strict = preview_source_order(
                report,
                SourceOrderMode.CSV,
                csv_path=order_csv,
            )
            complete = preview_source_order(
                report,
                SourceOrderMode.CSV,
                csv_path=order_csv,
                append_unlisted=True,
            )

            self.assertEqual(
                [item.file_name for item in strict.materials],
                ["Week 2_3.pdf"],
            )
            self.assertEqual(
                strict.omitted_source_refs,
                ("Week 10_2.pdf", "Week 1_4.pdf"),
            )
            self.assertEqual(
                [item.file_name for item in complete.materials],
                ["Week 2_3.pdf", "Week 10_2.pdf", "Week 1_4.pdf"],
            )
            self.assertTrue(complete.appended_unlisted)

    def test_csv_unknown_and_duplicate_sources_are_reported(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            report = self._report(root)
            order_csv = root / "order.csv"
            order_csv.write_text(
                "file_name\nmissing.pdf\nWeek 1_4.pdf\nWeek 1_4.pdf\n",
                encoding="utf-8",
            )

            preview = preview_source_order(
                report,
                SourceOrderMode.CSV,
                csv_path=order_csv,
            )

            self.assertEqual(
                [issue.code for issue in preview.issues],
                ["source_not_discovered", "duplicate_csv_source"],
            )

    def test_ordered_paths_is_a_legacy_friendly_adapter(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            report = self._report(Path(temporary))
            preview = preview_source_order(report, SourceOrderMode.WINDOWS_NATURAL)

            self.assertEqual(
                [path.name for path in ordered_paths(preview)],
                ["Week 1_4.pdf", "Week 2_3.pdf", "Week 10_2.pdf"],
            )


class MultiFileDockCompatibilityTests(unittest.TestCase):
    def test_existing_project_intake_port_remains_separate_and_unchanged(self) -> None:
        expected_methods = {
            "allocate_project_id",
            "ensure_layout",
            "ensure_manifest",
            "find_exact_source_duplicates",
            "fingerprint_source",
            "read_manifest",
            "read_registry",
            "register_source",
            "resolve_source",
            "upsert_registry",
        }
        actual_methods = {
            name
            for name, member in inspect.getmembers(
                Section1ProjectIntakePort,
                predicate=inspect.isfunction,
            )
            if not name.startswith("_")
        }

        self.assertEqual(actual_methods, expected_methods)
        self.assertNotIn("discover_source_materials", actual_methods)
        self.assertIsInstance(
            FileSystemSection1Dock(sanitize=lambda value: value),
            Section1ProjectIntakePort,
        )

    def test_multi_file_capability_is_an_additive_port(self) -> None:
        dock = FileSystemSection1MultiFileDock(page_counter=None)

        self.assertIsInstance(dock, Section1MultiFileDiscoveryPort)

    def test_protocol_compatibility_declaration_requires_no_consumer_migration(
        self,
    ) -> None:
        root = Path(__file__).resolve().parents[1]
        data = json.loads(
            (root / "integration" / "section1_protocol_compatibility.json").read_text(
                encoding="utf-8"
            )
        )

        self.assertEqual(data["compatibility"], "backward_compatible_additive")
        self.assertEqual(data["changed_existing_signatures"], [])
        self.assertFalse(data["dock_signout_required"])
        self.assertEqual(
            data["new_optional_port"],
            (
                "book_pipeline_core.sections.section1_project_intake."
                "multi_file_ports.Section1MultiFileDiscoveryPort"
            ),
        )


if __name__ == "__main__":
    unittest.main()
