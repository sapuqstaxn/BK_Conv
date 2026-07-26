"""Tests for the detached read-only source fingerprint dock."""

from __future__ import annotations

import csv
import re
import tempfile
import unittest
from pathlib import Path

from book_pipeline_core.sections.section1_project_intake.contracts import (
    PROJECT_REGISTRY_FIELDS,
)
from book_pipeline_core.sections.section1_project_intake.dock import (
    FileSystemSection1Dock,
)
from book_pipeline_core.sections.section1_project_intake.fingerprint import (
    find_exact_source_duplicates,
    fingerprint_source_file,
)
from book_pipeline_core.sections.section1_project_intake.manifest import (
    manifest_path,
)
from book_pipeline_core.sections.section1_project_intake.ports import (
    Section1ProjectIntakePort,
)
from book_pipeline_core.sections.section1_project_intake.registry import (
    workspace_projects_csv,
)


def sanitize_name(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", str(value).strip())
    return cleaned.strip("._-") or "book"


def write_registry(workspace: Path, rows: list[dict[str, str]]) -> None:
    path = workspace_projects_csv(workspace)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(PROJECT_REGISTRY_FIELDS))
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {field: row.get(field, "") for field in PROJECT_REGISTRY_FIELDS}
            )


def register_project_source(
    dock: FileSystemSection1Dock,
    workspace: Path,
    project_id: str,
    content: bytes,
) -> tuple[Path, Path]:
    project = workspace / "projects" / project_id
    incoming = workspace / f"{project_id}-incoming.pdf"
    incoming.write_bytes(content)
    source = dock.register_source(project, incoming)
    dock.ensure_manifest(
        project,
        book_id=project_id,
        project_id=project_id,
        source_pdf="00_source_pdf/source.pdf",
        original_pdf_name=incoming.name,
    )
    dock.upsert_registry(
        workspace,
        {
            "project_id": project_id,
            "short_name": project_id,
            "display_title": project_id,
            "project_dir": f"projects/{project_id}",
        },
    )
    return project, source


class SourceFingerprintTests(unittest.TestCase):
    def test_fingerprint_is_content_based_and_records_size(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            first = root / "first.pdf"
            second = root / "renamed.pdf"
            first.write_bytes(b"same-content")
            second.write_bytes(b"same-content")

            left = fingerprint_source_file(first, chunk_size=3)
            right = fingerprint_source_file(second, chunk_size=2)

            self.assertEqual(left.algorithm, "sha256")
            self.assertEqual(left.digest, right.digest)
            self.assertEqual(left.size_bytes, len(b"same-content"))
            self.assertNotEqual(left.path, right.path)

    def test_fingerprint_rejects_missing_or_invalid_inputs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source.pdf"
            source.write_bytes(b"content")

            with self.assertRaises(FileNotFoundError):
                fingerprint_source_file(root / "missing.pdf")
            with self.assertRaises(IsADirectoryError):
                fingerprint_source_file(root)
            with self.assertRaisesRegex(ValueError, "chunk_size"):
                fingerprint_source_file(source, chunk_size=0)
            with self.assertRaisesRegex(ValueError, "Unsupported hash algorithm"):
                fingerprint_source_file(source, algorithm="not-a-hash")


class ExactDuplicateDiscoveryTests(unittest.TestCase):
    def test_same_content_with_different_filename_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            dock = FileSystemSection1Dock(sanitize=sanitize_name)
            project, source = register_project_source(
                dock,
                workspace,
                "b001",
                b"identical-pdf-bytes",
            )
            candidate = workspace / "completely-different-name.pdf"
            candidate.write_bytes(b"identical-pdf-bytes")

            report = dock.find_exact_source_duplicates(workspace, candidate)

            self.assertTrue(report.has_matches)
            self.assertEqual(len(report.matches), 1)
            self.assertEqual(report.matches[0].project_id, "b001")
            self.assertEqual(report.matches[0].project_root, project.resolve())
            self.assertEqual(report.matches[0].source_pdf, source.resolve())
            self.assertFalse(report.matches[0].same_physical_file)
            self.assertEqual(report.registry_rows, 1)
            self.assertEqual(report.resolved_sources, 1)
            self.assertEqual(report.hashed_sources, 1)
            self.assertEqual(report.size_filtered_sources, 0)

    def test_different_size_is_filtered_before_registered_hashing(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            dock = FileSystemSection1Dock(sanitize=sanitize_name)
            register_project_source(dock, workspace, "b001", b"short")
            candidate = workspace / "candidate.pdf"
            candidate.write_bytes(b"considerably-longer")

            report = dock.find_exact_source_duplicates(workspace, candidate)

            self.assertFalse(report.has_matches)
            self.assertEqual(report.resolved_sources, 1)
            self.assertEqual(report.hashed_sources, 0)
            self.assertEqual(report.size_filtered_sources, 1)

    def test_same_size_different_content_is_hashed_but_not_reported(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            dock = FileSystemSection1Dock(sanitize=sanitize_name)
            register_project_source(dock, workspace, "b001", b"AAAA")
            candidate = workspace / "candidate.pdf"
            candidate.write_bytes(b"BBBB")

            report = dock.find_exact_source_duplicates(workspace, candidate)

            self.assertFalse(report.has_matches)
            self.assertEqual(report.hashed_sources, 1)
            self.assertEqual(report.size_filtered_sources, 0)

    def test_candidate_may_match_its_already_registered_physical_file(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            dock = FileSystemSection1Dock(sanitize=sanitize_name)
            _, source = register_project_source(
                dock,
                workspace,
                "b001",
                b"registered-content",
            )

            report = dock.find_exact_source_duplicates(workspace, source)

            self.assertTrue(report.has_matches)
            self.assertTrue(report.matches[0].same_physical_file)
            self.assertEqual(
                report.candidate.digest,
                report.matches[0].fingerprint.digest,
            )

    def test_registry_project_id_fallback_and_single_pdf_fallback_are_supported(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            project = workspace / "projects" / "b007"
            source_dir = project / "00_source_pdf"
            source_dir.mkdir(parents=True)
            source = source_dir / "legacy-name.pdf"
            source.write_bytes(b"legacy-source")
            write_registry(workspace, [{"project_id": "b007"}])
            candidate = workspace / "candidate.pdf"
            candidate.write_bytes(b"legacy-source")

            report = find_exact_source_duplicates(workspace, candidate)

            self.assertTrue(report.has_matches)
            self.assertEqual(report.matches[0].project_root, project.resolve())
            self.assertEqual(report.matches[0].source_pdf, source.resolve())

    def test_scan_issues_are_reported_without_aborting_other_projects(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            valid = workspace / "projects" / "valid"
            valid_source_dir = valid / "00_source_pdf"
            valid_source_dir.mkdir(parents=True)
            (valid_source_dir / "source.pdf").write_bytes(b"candidate")

            empty = workspace / "projects" / "empty"
            (empty / "00_source_pdf").mkdir(parents=True)

            ambiguous = workspace / "projects" / "ambiguous"
            ambiguous_source_dir = ambiguous / "00_source_pdf"
            ambiguous_source_dir.mkdir(parents=True)
            (ambiguous_source_dir / "a.pdf").write_bytes(b"a")
            (ambiguous_source_dir / "b.pdf").write_bytes(b"b")

            write_registry(
                workspace,
                [
                    {"project_id": "missing", "project_dir": "projects/missing"},
                    {"project_id": "empty", "project_dir": "projects/empty"},
                    {
                        "project_id": "ambiguous",
                        "project_dir": "projects/ambiguous",
                    },
                    {"project_id": "valid", "project_dir": "projects/valid"},
                ],
            )
            candidate = workspace / "candidate.pdf"
            candidate.write_bytes(b"candidate")

            report = find_exact_source_duplicates(workspace, candidate)

            self.assertTrue(report.has_matches)
            self.assertEqual(report.matches[0].project_id, "valid")
            self.assertEqual(
                [issue.code for issue in report.issues],
                ["project_not_found", "source_not_found", "source_ambiguous"],
            )

    def test_scan_does_not_change_registry_manifest_or_registered_source(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            dock = FileSystemSection1Dock(sanitize=sanitize_name)
            project, source = register_project_source(
                dock,
                workspace,
                "b001",
                b"stable-source",
            )
            candidate = workspace / "candidate.pdf"
            candidate.write_bytes(b"stable-source")

            registry = workspace_projects_csv(workspace)
            manifest = manifest_path(project)
            before = {
                "registry": registry.read_bytes(),
                "manifest": manifest.read_bytes(),
                "source": source.read_bytes(),
            }

            report = dock.find_exact_source_duplicates(workspace, candidate)

            after = {
                "registry": registry.read_bytes(),
                "manifest": manifest.read_bytes(),
                "source": source.read_bytes(),
            }
            self.assertTrue(report.has_matches)
            self.assertEqual(before, after)

    def test_report_rows_are_serialization_safe(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            dock = FileSystemSection1Dock(sanitize=sanitize_name)
            register_project_source(dock, workspace, "b001", b"same")
            candidate = workspace / "candidate.pdf"
            candidate.write_bytes(b"same")

            report = dock.find_exact_source_duplicates(workspace, candidate)
            row = report.match_rows()[0]

            self.assertEqual(row["project_id"], "b001")
            self.assertEqual(row["algorithm"], "sha256")
            self.assertEqual(row["source_sha256"], report.candidate.digest)
            self.assertIsInstance(row["source_pdf"], str)


class SourceFingerprintDockTests(unittest.TestCase):
    def test_filesystem_dock_still_satisfies_the_expanded_port(self) -> None:
        dock = FileSystemSection1Dock(sanitize=sanitize_name)

        self.assertIsInstance(dock, Section1ProjectIntakePort)


if __name__ == "__main__":
    unittest.main()
