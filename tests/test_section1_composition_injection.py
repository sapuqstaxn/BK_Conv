"""Focused tests for application-seam-aware Section 1 composition."""

from __future__ import annotations

import inspect
import re
import tempfile
import unittest
from pathlib import Path

from book_pipeline_core.sections.section1_project_intake.manifest import (
    parse_simple_manifest,
    update_manifest_fields,
    write_manifest_data,
)
from book_pipeline_core.sections.section1_project_intake.registry import (
    next_project_id,
    read_project_registry,
    upsert_project_registry,
    write_project_registry,
)
from book_pipeline_core.sections.section1_project_intake.service import (
    ensure_minimal_manifest,
)


def sanitize_name(value: str) -> str:
    """Preserve the canonical test naming policy."""

    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", str(value).strip())
    return cleaned.strip("._-") or "book"


class RegistryCompositionInjectionTests(unittest.TestCase):
    def test_registry_read_and_write_use_injected_workspace_path(self) -> None:
        events: list[tuple[str, object]] = []
        workspace = Path("workspace")
        custom_path = workspace / "state" / "project-registry.csv"

        def resolve_registry_path(received: Path) -> Path:
            events.append(("path", received))
            return custom_path

        def read_rows(received: Path) -> list[dict]:
            events.append(("read", received))
            return [{"project_id": "b001"}]

        def write_rows(
            received: Path,
            rows: list[dict],
            fieldnames: list[str],
        ) -> None:
            events.append(("write", received, tuple(fieldnames), tuple(rows)))

        rows = read_project_registry(
            workspace,
            read_rows=read_rows,
            resolve_registry_path=resolve_registry_path,
        )
        write_project_registry(
            workspace,
            rows,
            write_rows=write_rows,
            fieldnames=("project_id",),
            resolve_registry_path=resolve_registry_path,
        )

        self.assertEqual(rows, [{"project_id": "b001"}])
        self.assertEqual(
            events,
            [
                ("path", workspace),
                ("read", custom_path),
                ("path", workspace),
                (
                    "write",
                    custom_path,
                    ("project_id",),
                    ({"project_id": "b001"},),
                ),
            ],
        )

    def test_nested_registry_composition_keeps_live_wrappers_visible(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            events: list[str] = []
            stored_rows = [{"project_id": "b001"}]

            def live_workspace_projects_csv(received: Path) -> Path:
                events.append("workspace_projects_csv")
                return received / "live" / "projects.csv"

            def live_read_registry(received: Path) -> list[dict]:
                events.append("read_project_registry")
                return read_project_registry(
                    received,
                    resolve_registry_path=live_workspace_projects_csv,
                    read_rows=lambda path: list(stored_rows),
                )

            def live_write_registry(
                received: Path,
                rows: list[dict],
            ) -> None:
                events.append("write_project_registry")
                write_project_registry(
                    received,
                    rows,
                    resolve_registry_path=live_workspace_projects_csv,
                    write_rows=lambda path, new_rows, fields: stored_rows.__setitem__(
                        slice(None),
                        list(new_rows),
                    ),
                )

            self.assertEqual(
                next_project_id(
                    workspace,
                    read_registry=live_read_registry,
                ),
                "b002",
            )
            upsert_project_registry(
                workspace,
                {
                    "project_id": "b002",
                    "short_name": "new",
                },
                read_registry=live_read_registry,
                write_registry=live_write_registry,
            )

            self.assertEqual(
                [row["project_id"] for row in stored_rows],
                ["b001", "b002"],
            )
            self.assertEqual(
                events,
                [
                    "read_project_registry",
                    "workspace_projects_csv",
                    "read_project_registry",
                    "workspace_projects_csv",
                    "write_project_registry",
                    "workspace_projects_csv",
                ],
            )


class ManifestCompositionInjectionTests(unittest.TestCase):
    def test_manifest_parse_and_write_use_injected_manifest_path(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary) / "project"
            custom_path = project / "live-plan" / "manifest.yaml"
            custom_path.parent.mkdir(parents=True)
            custom_path.write_text("placeholder", encoding="utf-8")
            events: list[tuple[str, object]] = []

            def resolve_manifest_path(received: Path) -> Path:
                events.append(("path", received))
                return custom_path

            parsed = parse_simple_manifest(
                project,
                resolve_manifest_path=resolve_manifest_path,
                read_text=lambda path: (
                    events.append(("read", path)) or "book_id: live-book\n"
                ),
            )
            write_manifest_data(
                project,
                parsed,
                resolve_manifest_path=resolve_manifest_path,
                write_text=lambda path, text: events.append(
                    ("write", path, text)
                ),
                field_order=("book_id",),
            )

            self.assertEqual(parsed, {"book_id": "live-book"})
            self.assertEqual(
                events[0:3],
                [
                    ("path", project),
                    ("read", custom_path),
                    ("path", project),
                ],
            )
            self.assertEqual(events[3][0:2], ("write", custom_path))

    def test_update_manifest_uses_all_injected_live_collaborators(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            custom_path = project / "live-plan" / "manifest.yaml"
            custom_path.parent.mkdir(parents=True)
            custom_path.write_text("placeholder", encoding="utf-8")
            events: list[str] = []
            written: dict[str, str] = {}

            def live_manifest_path(received: Path) -> Path:
                events.append("manifest_path")
                return custom_path

            def live_default_manifest(
                received: Path,
                book_id: str | None = None,
            ) -> dict[str, str]:
                events.append("default_manifest_data")
                return {
                    "schema_version": "2",
                    "book_id": book_id or "default",
                    "source_pdf": "",
                }

            def live_parse_manifest(received: Path) -> dict[str, str]:
                events.append("parse_simple_manifest")
                return {
                    "book_id": "existing",
                    "custom_key": "retained",
                    "source_pdf": "",
                }

            def live_write_manifest(
                received: Path,
                data: dict[str, object],
            ) -> None:
                events.append("write_manifest_data")
                written.update(
                    {str(key): str(value) for key, value in data.items()}
                )

            result = update_manifest_fields(
                project,
                {
                    "book_id": "requested",
                    "source_pdf": "00_source_pdf/source.pdf",
                },
                sanitize=sanitize_name,
                resolve_manifest_path=live_manifest_path,
                build_default_manifest=live_default_manifest,
                read_manifest=live_parse_manifest,
                persist_manifest=live_write_manifest,
            )

            self.assertEqual(result["book_id"], "existing")
            self.assertEqual(
                result["source_pdf"],
                "00_source_pdf/source.pdf",
            )
            self.assertEqual(result["custom_key"], "retained")
            self.assertEqual(written, result)
            self.assertEqual(
                events,
                [
                    "manifest_path",
                    "default_manifest_data",
                    "parse_simple_manifest",
                    "write_manifest_data",
                ],
            )

    def test_nested_ensure_manifest_composition_uses_live_seams(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary) / "Project"
            custom_path = project / "application-plan" / "manifest.yaml"
            events: list[str] = []
            persisted: dict[str, str] = {}

            def live_ensure_structure(received: Path) -> None:
                events.append("ensure_project_structure")
                received.mkdir(parents=True, exist_ok=True)
                custom_path.parent.mkdir(parents=True, exist_ok=True)

            def live_manifest_path(received: Path) -> Path:
                events.append("manifest_path")
                return custom_path

            def live_default_manifest(
                received: Path,
                book_id: str | None = None,
            ) -> dict[str, str]:
                events.append("default_manifest_data")
                return {
                    "schema_version": "2",
                    "project_id": "",
                    "book_id": book_id or "",
                    "short_name": "",
                    "display_title": "",
                    "source_pdf": "",
                    "original_pdf_name": "",
                }

            def live_parse_manifest(received: Path) -> dict[str, str]:
                events.append("parse_simple_manifest")
                return {}

            def live_write_manifest(
                received: Path,
                data: dict[str, object],
            ) -> None:
                events.append("write_manifest_data")
                persisted.update(
                    {str(key): str(value) for key, value in data.items()}
                )

            def live_update_manifest(
                received: Path,
                updates: dict[str, object],
                overwrite: bool = False,
            ) -> dict[str, str]:
                events.append("update_manifest_fields")
                return update_manifest_fields(
                    received,
                    updates,
                    overwrite=overwrite,
                    sanitize=sanitize_name,
                    resolve_manifest_path=live_manifest_path,
                    build_default_manifest=live_default_manifest,
                    read_manifest=live_parse_manifest,
                    persist_manifest=live_write_manifest,
                )

            result = ensure_minimal_manifest(
                project,
                book_id="BOOK A",
                source_pdf="00_source_pdf/source.pdf",
                original_pdf_name="Original.pdf",
                sanitize=sanitize_name,
                ensure_structure=live_ensure_structure,
                update_manifest=live_update_manifest,
            )

            self.assertEqual(result["project_id"], "book_a")
            self.assertEqual(result["book_id"], "book_a")
            self.assertEqual(
                result["source_pdf"],
                "00_source_pdf/source.pdf",
            )
            self.assertEqual(persisted, result)
            self.assertEqual(
                events,
                [
                    "ensure_project_structure",
                    "update_manifest_fields",
                    "manifest_path",
                    "default_manifest_data",
                    "write_manifest_data",
                ],
            )

    def test_existing_public_calls_remain_valid(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary) / "Project"
            data = ensure_minimal_manifest(
                project,
                book_id="BOOK A",
                sanitize=sanitize_name,
            )

            self.assertEqual(data["book_id"], "book_a")
            self.assertTrue(
                (project / "01_plan" / "book_manifest.yaml").is_file()
            )


class InjectionShapeTests(unittest.TestCase):
    def test_new_collaborators_are_keyword_only(self) -> None:
        expectations = {
            read_project_registry: {"resolve_registry_path"},
            write_project_registry: {"resolve_registry_path"},
            parse_simple_manifest: {"resolve_manifest_path"},
            write_manifest_data: {"resolve_manifest_path"},
            update_manifest_fields: {
                "resolve_manifest_path",
                "build_default_manifest",
                "read_manifest",
                "persist_manifest",
            },
            ensure_minimal_manifest: {
                "ensure_structure",
                "update_manifest",
            },
        }

        for function, names in expectations.items():
            signature = inspect.signature(function)
            for name in names:
                self.assertEqual(
                    signature.parameters[name].kind,
                    inspect.Parameter.KEYWORD_ONLY,
                )


if __name__ == "__main__":
    unittest.main()
