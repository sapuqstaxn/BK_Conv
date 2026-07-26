"""Characterization tests for the first Section 1 extraction boundary."""

from __future__ import annotations

import csv
import re
import tempfile
import unittest
from pathlib import Path

from book_pipeline_core.sections.section1_project_intake.contracts import (
    DEFAULT_PROJECT_FOLDERS,
    MANIFEST_FIELD_ORDER,
    PROJECT_REGISTRY_FIELDS,
)
from book_pipeline_core.sections.section1_project_intake.dock import FileSystemSection1Dock
from book_pipeline_core.sections.section1_project_intake.ports import (
    Section1ProjectIntakePort,
)
from book_pipeline_core.sections.section1_project_intake.identity import (
    derive_legacy_init_identity,
    derive_minimal_identity,
)
from book_pipeline_core.sections.section1_project_intake.layout import (
    ensure_project_structure,
)
from book_pipeline_core.sections.section1_project_intake.manifest import (
    manifest_path,
    parse_simple_manifest,
    update_manifest_fields,
)
from book_pipeline_core.sections.section1_project_intake.registry import (
    next_project_id,
    project_registry_row,
    read_project_registry,
    upsert_project_registry,
    workspace_projects_csv,
)
from book_pipeline_core.sections.section1_project_intake.service import (
    ensure_minimal_manifest,
)
from book_pipeline_core.sections.section1_project_intake.source_intake import (
    copy_uploaded_or_local_pdf_to_project,
    get_source_pdf,
)


def sanitize_name(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", str(value).strip())
    return cleaned.strip("._-") or "book"


class Section1ContractTests(unittest.TestCase):
    def test_contract_constants_preserve_legacy_values(self) -> None:
        self.assertEqual(DEFAULT_PROJECT_FOLDERS[0], "00_source_pdf")
        self.assertIn("03_return_inbox/client", DEFAULT_PROJECT_FOLDERS)
        self.assertEqual(PROJECT_REGISTRY_FIELDS[0], "project_id")
        self.assertEqual(PROJECT_REGISTRY_FIELDS[-1], "notes")
        self.assertEqual(MANIFEST_FIELD_ORDER[0], "schema_version")
        self.assertEqual(MANIFEST_FIELD_ORDER[-1], "upload_method_default")


class Section1IdentityCharacterizationTests(unittest.TestCase):
    def test_legacy_init_defaults_project_id_to_book_id(self) -> None:
        identity = derive_legacy_init_identity(
            project_name="project-folder",
            pdf_arg="Lecture Notes.pdf",
            book_id=None,
            project_id=None,
            short_name=None,
            display_title=None,
            sanitize=sanitize_name,
        )

        self.assertEqual(identity.book_id, "lecture_notes")
        self.assertEqual(identity.project_id, "lecture_notes")
        self.assertEqual(identity.short_name, "lecture_notes")
        self.assertEqual(identity.display_title, "Lecture Notes")

    def test_minimal_manifest_defaults_project_id_to_book_id(self) -> None:
        identity = derive_minimal_identity(
            project_name="Project Folder",
            book_id="Book Code",
            project_id=None,
            short_name=None,
            display_title=None,
            sanitize=sanitize_name,
        )

        self.assertEqual(identity.project_id, "book_code")
        self.assertEqual(identity.book_id, "book_code")
        self.assertEqual(identity.short_name, "book_code")
        self.assertEqual(identity.display_title, "book_code")

    def test_explicit_identity_values_remain_explicit_after_sanitizing(self) -> None:
        identity = derive_minimal_identity(
            project_name="ignored",
            book_id="BOOK 9",
            project_id="PRJ 7",
            short_name="Short Name",
            display_title="Human Title",
            sanitize=sanitize_name,
        )

        self.assertEqual(
            identity,
            type(identity)(
                project_id="prj_7",
                book_id="book_9",
                short_name="short_name",
                display_title="Human Title",
            ),
        )


class Section1RegistryCharacterizationTests(unittest.TestCase):
    def test_workspace_registry_location_is_stable(self) -> None:
        workspace = Path("workspace")
        self.assertEqual(workspace_projects_csv(workspace), workspace / "projects.csv")

    def test_next_project_id_observes_csv_and_project_directories(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            workspace.mkdir(exist_ok=True)
            with workspace_projects_csv(workspace).open(
                "w", encoding="utf-8", newline=""
            ) as handle:
                writer = csv.DictWriter(handle, fieldnames=list(PROJECT_REGISTRY_FIELDS))
                writer.writeheader()
                writer.writerow({"project_id": "b001"})
            (workspace / "projects" / "b002").mkdir(parents=True)

            self.assertEqual(next_project_id(workspace), "b003")

    def test_register_default_and_init_default_remain_distinct_legacy_paths(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            init_identity = derive_legacy_init_identity(
                project_name="Fokas",
                pdf_arg=None,
                book_id=None,
                project_id=None,
                short_name=None,
                display_title=None,
                sanitize=sanitize_name,
            )

            self.assertEqual(init_identity.project_id, "fokas")
            self.assertEqual(next_project_id(workspace), "b001")

    def test_upsert_replaces_first_matching_row_and_keeps_fixed_schema(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            upsert_project_registry(
                workspace,
                {
                    "project_id": "b001",
                    "short_name": "old",
                    "display_title": "Old",
                    "unknown": "discarded",
                },
            )
            upsert_project_registry(
                workspace,
                {
                    "project_id": "b001",
                    "short_name": "new",
                    "display_title": "New",
                    "notes": "updated",
                },
            )

            rows = read_project_registry(workspace)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["short_name"], "new")
            self.assertEqual(rows[0]["display_title"], "New")
            self.assertEqual(rows[0]["notes"], "updated")
            self.assertNotIn("unknown", rows[0])

    def test_registry_row_prefers_workspace_relative_project_path(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            project = workspace / "projects" / "b001"
            project.mkdir(parents=True)

            row = project_registry_row(
                project=project,
                workspace=workspace,
                project_id="b001",
                short_name="book",
                display_title="Book",
                clock=lambda: "2026-07-12 10:00:00",
            )

            self.assertEqual(row["project_dir"], "projects/b001")
            self.assertEqual(row["created_at"], "2026-07-12 10:00:00")

    def test_registry_row_uses_original_path_outside_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as left, tempfile.TemporaryDirectory() as right:
            workspace = Path(left)
            project = Path(right) / "outside"
            project.mkdir()

            row = project_registry_row(
                project=project,
                workspace=workspace,
                project_id="external",
                short_name="outside",
                display_title="Outside",
                clock=lambda: "now",
            )

            self.assertEqual(row["project_dir"], str(project))


class Section1ManifestCharacterizationTests(unittest.TestCase):
    def test_simple_manifest_parser_accepts_only_flat_key_value_lines(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            path = manifest_path(project)
            path.parent.mkdir(parents=True)
            path.write_text(
                "# comment\n"
                "book_id: \"fokas\"\n"
                "display_title: 'Functional Analysis: Notes'\n"
                "line without separator\n",
                encoding="utf-8",
            )

            data = parse_simple_manifest(project)

            self.assertEqual(data["book_id"], "fokas")
            self.assertEqual(data["display_title"], "Functional Analysis: Notes")
            self.assertNotIn("line without separator", data)

    def test_update_fills_empty_fields_without_overwriting_nonempty_fields(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            path = manifest_path(project)
            path.parent.mkdir(parents=True)
            path.write_text(
                "# legacy\n"
                "schema_version: \n"
                "project_id: existing-project\n"
                "book_id: existing-book\n"
                "source_pdf: \n"
                "custom_key: retained\n",
                encoding="utf-8",
            )

            data = update_manifest_fields(
                project,
                {
                    "project_id": "requested-project",
                    "source_pdf": "00_source_pdf/source.pdf",
                },
                sanitize=sanitize_name,
            )

            self.assertEqual(data["schema_version"], "2")
            self.assertEqual(data["project_id"], "existing-project")
            self.assertEqual(data["source_pdf"], "00_source_pdf/source.pdf")
            self.assertEqual(data["custom_key"], "retained")

    def test_overwrite_replaces_requested_fields_and_preserves_unknown_keys(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            path = manifest_path(project)
            path.parent.mkdir(parents=True)
            path.write_text(
                "project_id: old\nbook_id: old-book\ncustom_key: retained\n",
                encoding="utf-8",
            )

            data = update_manifest_fields(
                project,
                {"project_id": "new", "book_id": "new-book"},
                overwrite=True,
                sanitize=sanitize_name,
            )
            written = path.read_text(encoding="utf-8")

            self.assertEqual(data["project_id"], "new")
            self.assertEqual(data["book_id"], "new-book")
            self.assertEqual(data["custom_key"], "retained")
            self.assertIn("custom_key: retained", written)

    def test_ensure_minimal_manifest_materializes_layout_and_identity(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary) / "My Project"

            data = ensure_minimal_manifest(
                project,
                book_id="BOOK A",
                source_pdf="00_source_pdf/source.pdf",
                original_pdf_name="Original Long Name.pdf",
                sanitize=sanitize_name,
            )

            self.assertTrue((project / "00_source_pdf").is_dir())
            self.assertTrue((project / "06_assembled").is_dir())
            self.assertEqual(data["project_id"], "book_a")
            self.assertEqual(data["book_id"], "book_a")
            self.assertEqual(data["source_pdf"], "00_source_pdf/source.pdf")
            self.assertEqual(data["original_pdf_name"], "Original Long Name.pdf")


class Section1SourceCharacterizationTests(unittest.TestCase):
    def test_copy_uses_controlled_source_name_and_respects_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            project = root / "project"
            first = root / "First Long Name.pdf"
            second = root / "Second.pdf"
            first.write_bytes(b"first")
            second.write_bytes(b"second")

            target = copy_uploaded_or_local_pdf_to_project(project, first)
            retained = copy_uploaded_or_local_pdf_to_project(project, second)
            replaced = copy_uploaded_or_local_pdf_to_project(
                project, second, overwrite=True
            )

            self.assertEqual(target, project / "00_source_pdf" / "source.pdf")
            self.assertEqual(retained.read_bytes(), b"second")
            self.assertEqual(replaced.read_bytes(), b"second")

    def test_copy_without_overwrite_retains_existing_source(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            project = root / "project"
            first = root / "first.pdf"
            second = root / "second.pdf"
            first.write_bytes(b"first")
            second.write_bytes(b"second")

            target = copy_uploaded_or_local_pdf_to_project(project, first)
            copy_uploaded_or_local_pdf_to_project(project, second, overwrite=False)

            self.assertEqual(target.read_bytes(), b"first")

    def test_copy_same_registered_file_is_safe(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            ensure_project_structure(project)
            target = project / "00_source_pdf" / "source.pdf"
            target.write_bytes(b"source")

            result = copy_uploaded_or_local_pdf_to_project(project, target)

            self.assertEqual(result, target)
            self.assertEqual(target.read_bytes(), b"source")

    def test_missing_copy_source_fails_clearly(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary) / "project"
            with self.assertRaisesRegex(SystemExit, "PDF not found"):
                copy_uploaded_or_local_pdf_to_project(
                    project, Path(temporary) / "missing.pdf"
                )

    def test_source_resolution_precedence_is_explicit_manifest_single_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            ensure_project_structure(project)
            explicit = project / "explicit.pdf"
            registered = project / "00_source_pdf" / "registered.pdf"
            fallback = project / "00_source_pdf" / "fallback.pdf"
            explicit.write_bytes(b"explicit")
            registered.write_bytes(b"registered")

            self.assertEqual(
                get_source_pdf(
                    project,
                    "explicit.pdf",
                    parse_manifest=lambda _: {
                        "source_pdf": "00_source_pdf/registered.pdf"
                    },
                ),
                explicit.resolve(),
            )
            self.assertEqual(
                get_source_pdf(
                    project,
                    parse_manifest=lambda _: {
                        "source_pdf": "00_source_pdf/registered.pdf"
                    },
                ),
                registered.resolve(),
            )

            registered.unlink()
            fallback.write_bytes(b"fallback")
            self.assertEqual(
                get_source_pdf(project, parse_manifest=lambda _: {}),
                fallback,
            )

    def test_source_resolution_rejects_zero_or_multiple_fallback_pdfs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            ensure_project_structure(project)

            with self.assertRaisesRegex(SystemExit, "No PDF found"):
                get_source_pdf(project, parse_manifest=lambda _: {})

            (project / "00_source_pdf" / "a.pdf").write_bytes(b"a")
            (project / "00_source_pdf" / "b.pdf").write_bytes(b"b")
            with self.assertRaisesRegex(SystemExit, "Multiple PDFs found"):
                get_source_pdf(project, parse_manifest=lambda _: {})




class Section1ReservedDockTests(unittest.TestCase):
    def test_filesystem_dock_satisfies_reserved_port(self) -> None:
        dock = FileSystemSection1Dock(sanitize=sanitize_name)

        self.assertIsInstance(dock, Section1ProjectIntakePort)

    def test_dock_materializes_manifest_and_resolves_registered_source(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            project = root / "project"
            source = root / "Original Notes.pdf"
            source.write_bytes(b"pdf")

            dock = FileSystemSection1Dock(sanitize=sanitize_name)
            registered = dock.register_source(project, source)
            manifest = dock.ensure_manifest(
                project,
                book_id="BOOK A",
                source_pdf="00_source_pdf/source.pdf",
                original_pdf_name=source.name,
            )

            self.assertEqual(registered, project / "00_source_pdf" / "source.pdf")
            self.assertEqual(dock.resolve_source(project), registered.resolve())
            self.assertEqual(manifest["book_id"], "book_a")
            self.assertEqual(manifest["original_pdf_name"], source.name)

    def test_dock_registry_operations_remain_standalone(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            dock = FileSystemSection1Dock(sanitize=sanitize_name)

            self.assertEqual(dock.allocate_project_id(workspace), "b001")
            dock.upsert_registry(
                workspace,
                {
                    "project_id": "b001",
                    "short_name": "book",
                    "display_title": "Book",
                },
            )

            rows = dock.read_registry(workspace)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["project_id"], "b001")

if __name__ == "__main__":
    unittest.main()
