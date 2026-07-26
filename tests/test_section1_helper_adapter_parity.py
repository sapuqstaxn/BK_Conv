"""Characterize the monolith-to-Section-1 helper adapters."""

from __future__ import annotations

import inspect
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import book_pipeline


class Section1HelperAdapterParityTests(unittest.TestCase):
    def test_public_wrapper_signatures_remain_legacy_shapes(self) -> None:
        expected = {
            "workspace_projects_csv": ("workspace",),
            "read_project_registry": ("workspace",),
            "write_project_registry": ("workspace", "rows"),
            "next_project_id": ("workspace",),
            "upsert_project_registry": ("workspace", "row"),
            "project_registry_row": (
                "project",
                "workspace",
                "project_id",
                "short_name",
                "display_title",
                "status",
                "last_stage",
                "notes",
            ),
            "default_manifest_data": ("project", "book_id"),
            "manifest_path": ("project",),
            "parse_simple_manifest": ("project",),
            "write_manifest_data": ("project", "data"),
            "update_manifest_fields": ("project", "updates", "overwrite"),
            "ensure_project_structure": ("project",),
            "copy_uploaded_or_local_pdf_to_project": ("project", "pdf", "overwrite"),
            "get_source_pdf": ("project", "pdf_arg"),
            "ensure_minimal_manifest": (
                "project",
                "book_id",
                "source_pdf",
                "project_id",
                "short_name",
                "display_title",
                "original_pdf_name",
                "overwrite",
            ),
        }
        for name, parameter_names in expected.items():
            self.assertEqual(
                tuple(inspect.signature(getattr(book_pipeline, name)).parameters),
                parameter_names,
                name,
            )

    def test_registry_helpers_preserve_legacy_workspace_seam(self) -> None:
        workspace = Path("workspace")
        project = workspace / "projects" / "b001"
        with (
            patch.object(book_pipeline, "workspace_projects_csv", return_value=Path("sentinel.csv")) as workspace_csv,
            patch.object(book_pipeline, "read_csv", return_value=[{"project_id": "b001"}]) as read_csv,
            patch.object(book_pipeline, "write_csv") as write_csv,
            patch.object(
                book_pipeline,
                "section1_next_project_id",
                return_value="b002",
            ) as next_id,
            patch.object(book_pipeline, "section1_upsert_project_registry") as upsert,
            patch.object(
                book_pipeline,
                "section1_project_registry_row",
                return_value={"project_id": "b001"},
            ) as registry_row,
        ):
            self.assertEqual(book_pipeline.read_project_registry(workspace), [{"project_id": "b001"}])
            book_pipeline.write_project_registry(workspace, [{"project_id": "b001"}])
            self.assertEqual(book_pipeline.next_project_id(workspace), "b002")
            book_pipeline.upsert_project_registry(workspace, {"project_id": "b001"})
            self.assertEqual(
                book_pipeline.project_registry_row(project, workspace, "b001", "one", "One"),
                {"project_id": "b001"},
            )

        self.assertEqual(workspace_csv.call_count, 2)
        read_csv.assert_called_once_with(Path("sentinel.csv"))
        write_csv.assert_called_once_with(
            Path("sentinel.csv"),
            [{"project_id": "b001"}],
            book_pipeline.PROJECTS_CSV_FIELDS,
        )
        self.assertIs(next_id.call_args.kwargs["read_registry"], book_pipeline.read_project_registry)
        self.assertIs(upsert.call_args.kwargs["read_registry"], book_pipeline.read_project_registry)
        self.assertIs(upsert.call_args.kwargs["write_registry"], book_pipeline.write_project_registry)
        self.assertEqual(
            upsert.call_args.kwargs["fieldnames"],
            book_pipeline.PROJECTS_CSV_FIELDS,
        )
        self.assertIs(registry_row.call_args.kwargs["clock"], book_pipeline.current_timestamp)

    def test_manifest_leaves_inject_sanitizer_and_preserve_legacy_seams(self) -> None:
        project = Path("project")
        data = {"book_id": "one"}
        with (
            patch.object(
                book_pipeline,
                "section1_default_manifest_data",
                return_value=data,
            ) as default_data,
            patch.object(book_pipeline, "section1_manifest_path", return_value=Path("candidate.yaml")) as candidate_manifest_path,
        ):
            self.assertIs(book_pipeline.default_manifest_data(project, "One"), data)
            self.assertEqual(book_pipeline.manifest_path(project), Path("candidate.yaml"))

        self.assertIs(default_data.call_args.kwargs["sanitize"], book_pipeline.sanitize_name)
        candidate_manifest_path.assert_called_once_with(project)

        manifest = Mock()
        manifest.exists.return_value = True
        with (
            patch.object(book_pipeline, "manifest_path", return_value=manifest) as manifest_path,
            patch.object(book_pipeline, "read_text_safely", return_value="title: One\n") as read_text,
            patch.object(book_pipeline, "write_text_safely") as write_text,
        ):
            self.assertEqual(book_pipeline.parse_simple_manifest(project), {"title": "One"})
            book_pipeline.write_manifest_data(project, {"title": "One"})

        self.assertEqual(manifest_path.call_count, 2)
        read_text.assert_called_once_with(manifest)
        write_text.assert_called_once()

        prior = {"existing": "value"}
        with (
            patch.object(book_pipeline, "manifest_path", return_value=manifest),
            patch.object(book_pipeline, "default_manifest_data", return_value={"schema_version": ""}) as default_manifest,
            patch.object(book_pipeline, "parse_simple_manifest", return_value=prior) as parse_manifest,
            patch.object(book_pipeline, "write_manifest_data") as write_manifest,
        ):
            result = book_pipeline.update_manifest_fields(project, {"new": "value"})

        self.assertIs(default_manifest.call_args.args[0], project)
        parse_manifest.assert_called_once_with(project)
        write_manifest.assert_called_once_with(project, result)
        self.assertEqual(result, {"schema_version": "2", "existing": "value", "new": "value"})

    def test_wrappers_preserve_existing_file_behavior(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            project = workspace / "projects" / "b001"
            initial = book_pipeline.update_manifest_fields(
                project,
                {"book_id": "My Book", "unknown": "retained"},
            )
            self.assertEqual(initial["book_id"], "my_book")
            self.assertEqual(book_pipeline.parse_simple_manifest(project)["unknown"], "retained")

            book_pipeline.upsert_project_registry(
                workspace,
                {"project_id": "b001", "short_name": "one"},
            )
            self.assertEqual(book_pipeline.next_project_id(workspace), "b002")
            self.assertEqual(book_pipeline.read_project_registry(workspace)[0]["short_name"], "one")

    def test_source_and_layout_adapters_inject_legacy_helpers(self) -> None:
        project = Path("project")
        pdf = Path("incoming.pdf")
        source = Path("source.pdf")
        with (
            patch.object(book_pipeline, "section1_ensure_project_structure") as ensure_structure,
            patch.object(
                book_pipeline,
                "section1_copy_uploaded_or_local_pdf_to_project",
                return_value=source,
            ) as copy_source,
            patch.object(
                book_pipeline,
                "section1_get_source_pdf",
                return_value=source,
            ) as get_source,
        ):
            book_pipeline.ensure_project_structure(project)
            self.assertEqual(
                book_pipeline.copy_uploaded_or_local_pdf_to_project(project, pdf, True),
                source,
            )
            self.assertEqual(book_pipeline.get_source_pdf(project, "given.pdf"), source)

        ensure_structure.assert_called_once_with(project, folders=book_pipeline.PROJECT_FOLDERS)
        self.assertIs(copy_source.call_args.kwargs["ensure_structure"], book_pipeline.ensure_project_structure)
        self.assertIs(copy_source.call_args.kwargs["copy_file"], book_pipeline.copy_file_safely)
        self.assertIs(get_source.call_args.kwargs["parse_manifest"], book_pipeline.parse_simple_manifest)

    def test_ensure_minimal_manifest_keeps_main_dynamic_composition(self) -> None:
        project = Path("project")
        returned = {"project_id": "changed"}
        with (
            patch.object(book_pipeline, "ensure_project_structure") as ensure_structure,
            patch.object(book_pipeline, "update_manifest_fields", return_value=returned) as update_manifest,
        ):
            self.assertIs(
                book_pipeline.ensure_minimal_manifest(
                    project,
                    book_id="Book",
                    project_id="P1",
                    short_name="Short",
                    display_title="Title",
                    overwrite=True,
                ),
                returned,
            )

        ensure_structure.assert_called_once_with(project)
        self.assertEqual(update_manifest.call_args.args[0], project)
        self.assertEqual(update_manifest.call_args.kwargs["overwrite"], True)
        self.assertEqual(
            update_manifest.call_args.args[1],
            {
                "schema_version": "2",
                "project_id": "p1",
                "book_id": "book",
                "short_name": "short",
                "display_title": "Title",
                "source_pdf": "",
                "original_pdf_name": "",
            },
        )

    def test_composed_wrappers_inject_live_main_collaborators(self) -> None:
        workspace = Path("workspace")
        project = Path("project")
        with (
            patch.object(book_pipeline, "section1_read_project_registry", return_value=[]) as read_registry,
            patch.object(book_pipeline, "section1_write_project_registry") as write_registry,
            patch.object(book_pipeline, "section1_parse_simple_manifest", return_value={}) as parse_manifest,
            patch.object(book_pipeline, "section1_write_manifest_data") as write_manifest,
            patch.object(book_pipeline, "section1_update_manifest_fields", return_value={}) as update_manifest,
            patch.object(book_pipeline, "section1_ensure_minimal_manifest", return_value={}) as ensure_manifest,
        ):
            book_pipeline.read_project_registry(workspace)
            book_pipeline.write_project_registry(workspace, [])
            book_pipeline.parse_simple_manifest(project)
            book_pipeline.write_manifest_data(project, {})
            book_pipeline.update_manifest_fields(project, {})
            book_pipeline.ensure_minimal_manifest(project)

        self.assertIs(read_registry.call_args.kwargs["resolve_registry_path"], book_pipeline.workspace_projects_csv)
        self.assertIs(write_registry.call_args.kwargs["resolve_registry_path"], book_pipeline.workspace_projects_csv)
        self.assertIs(parse_manifest.call_args.kwargs["resolve_manifest_path"], book_pipeline.manifest_path)
        self.assertIs(write_manifest.call_args.kwargs["resolve_manifest_path"], book_pipeline.manifest_path)
        self.assertIs(update_manifest.call_args.kwargs["resolve_manifest_path"], book_pipeline.manifest_path)
        self.assertIs(update_manifest.call_args.kwargs["build_default_manifest"], book_pipeline.default_manifest_data)
        self.assertIs(update_manifest.call_args.kwargs["read_manifest"], book_pipeline.parse_simple_manifest)
        self.assertIs(update_manifest.call_args.kwargs["persist_manifest"], book_pipeline.write_manifest_data)
        self.assertIs(ensure_manifest.call_args.kwargs["ensure_structure"], book_pipeline.ensure_project_structure)
        self.assertIs(ensure_manifest.call_args.kwargs["update_manifest"], book_pipeline.update_manifest_fields)


if __name__ == "__main__":
    unittest.main()
