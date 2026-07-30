from pathlib import Path
import argparse
import hashlib
import json
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import book_pipeline as bp  # noqa: E402
from book_pipeline_core.sections.section3_conversion_exchange.downstream_artifact_dock import (  # noqa: E402
    EvidenceJsonObservation,
    Section3IdentityAuthority,
    Section3MaterialObservation,
    project_downstream_artifact_dock,
)


UPLOAD_FIELDS = [
    "upload_index", "batch_id", "chunk_id", "unit_id", "title", "pdf_start", "pdf_end",
    "page_count", "quality", "expected_pdf_name", "process_status", "upload_method",
    "api_task_id", "api_state", "api_error", "return_path", "normalized_path",
]


def make_project() -> Path:
    project = Path(tempfile.mkdtemp(prefix="book_pipeline_api_test_"))
    for folder in bp.PROJECT_FOLDERS:
        (project / folder).mkdir(parents=True, exist_ok=True)
    return project


def write_upload_manifest(project: Path) -> None:
    bp.write_csv(project / "01_plan" / "upload_manifest.csv", [{
        "upload_index": "001",
        "batch_id": "batch_001",
        "chunk_id": "001__pages_p0001-p0010__moderate",
        "unit_id": "pages",
        "title": "Pages",
        "pdf_start": "1",
        "pdf_end": "10",
        "page_count": "10",
        "quality": "moderate",
        "expected_pdf_name": "001__pages_p0001-p0010__moderate.pdf",
        "process_status": "queued",
        "upload_method": "api",
        "api_task_id": "",
        "api_state": "",
        "api_error": "",
        "return_path": "",
        "normalized_path": "",
    }], UPLOAD_FIELDS)


def write_augmented_authority_fixture(project: Path) -> None:
    """Add strict-shaped authority observations without changing legacy rows."""

    bp.write_text_safely(
        project / "01_plan" / "book_manifest.yaml",
        "schema_version: book.manifest.fixture.v0\n"
        "project_id: fixture-book\n"
        "book_id: fixture-book\n"
        "source_pdf: fixture-source.pdf\n",
    )
    bp.write_csv(project / "01_plan" / "section3_upload_partition_plan.csv", [{
        "schema_version": "section3.upload_partition_plan.fixture.v0",
        "pipeline_version": "fixture",
        "generated_at": "",
        "partition_id": "partition-001",
        "chunk_id": "001__pages_p0001-p0010__moderate",
        "source_pdf": "fixture-source.pdf",
        "source_page_start": "1",
        "source_page_end": "10",
        "page_count": "10",
        "quality_tier": "moderate",
        "target_pages_per_chunk": "10",
        "max_pages_per_chunk": "10",
        "pdf_output_suffix": "",
        "pdf_exists": "yes",
        "pdf_size_bytes": "0",
        "partition_reason": "fixture",
        "section2_start_unit_id": "",
        "section2_end_unit_id": "",
        "crosses_section2_boundary": "no",
        "nearest_section2_boundary": "",
        "risk_status": "",
        "risk_reason_code": "",
        "status": "ready",
    }], bp.SECTION3_UPLOAD_PARTITION_FIELDS)
    bp.write_json_safely(
        project / "01_plan" / "project_storage_layout.json",
        bp.default_project_storage_layout(),
    )


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class MineruApiEvidenceTests(unittest.TestCase):
    def test_data_id_preserves_upload_identity_dialect(self) -> None:
        row = {"chunk_id": "020__references__p0444-p0449__moderate"}
        self.assertEqual(bp.mineru_data_id_from_upload_row(row), "020__references__p0444-p0449__moderate")

    def test_fetch_local_zip_normalize_and_index_evidence(self) -> None:
        project = make_project()
        write_upload_manifest(project)
        write_augmented_authority_fixture(project)

        zip_source_dir = project / "_fixture_zip_source"
        (zip_source_dir / "images").mkdir(parents=True)
        bp.write_text_safely(zip_source_dir / "full.md", "# Unit\n\n![](images/keep.png)\n")
        (zip_source_dir / "images" / "keep.png").write_bytes(b"keep")
        (zip_source_dir / "images" / "noise.png").write_bytes(b"noise")
        bp.write_text_safely(zip_source_dir / "001_model.json", '[{"label":"text"}]')
        bp.write_text_safely(zip_source_dir / "001_middle.json", '{"pdf_info": []}')
        bp.write_text_safely(
            zip_source_dir / "001_content_list.json",
            '[{"type":"text","text":"Heading","text_level":1,"page_idx":0},'
            '{"type":"image","img_path":"images/keep.png","page_idx":1}]'
        )
        (zip_source_dir / "001_layout.pdf").write_bytes(b"%PDF-layout")
        (zip_source_dir / "001_span.pdf").write_bytes(b"%PDF-span")

        zip_path = project / "_fixture_return.zip"
        with zipfile.ZipFile(zip_path, "w") as z:
            for item in zip_source_dir.rglob("*"):
                if item.is_file():
                    z.write(item, item.relative_to(zip_source_dir).as_posix())

        bp.write_csv(project / "07_reports" / "mineru_api_results.csv", [{
            "api_batch_id": "api_batch_001",
            "file_name": "001__pages_p0001-p0010__moderate.pdf",
            "data_id": "001__pages_p0001-p0010__moderate",
            "state": "done",
            "err_msg": "",
            "full_zip_url": str(zip_path),
            "extracted_pages": "",
            "total_pages": "",
            "start_time": "",
            "poll_status": "ok",
            "trace_id": "",
            "result_json_path": "",
            "polled_at": "",
        }], bp.MINERU_API_RESULT_FIELDS)

        bp.command_mineru_api_fetch(argparse.Namespace(
            project=str(project),
            results_csv="",
            include_not_done=False,
            overwrite=True,
            timeout=30,
        ))

        fetch_rows = bp.read_csv(project / "07_reports" / "mineru_api_fetch_report.csv")
        self.assertEqual(fetch_rows[0]["status"], "ok")
        self.assertTrue((project / fetch_rows[0]["full_md_path"]).exists())

        bp.command_normalize_api_returns(argparse.Namespace(
            project=str(project),
            in_dir="03_return_inbox/api",
            out_dir="04_normalized_mineru",
            reports_dir="07_reports",
            overwrite=True,
        ))

        normalized = project / "04_normalized_mineru" / "001__pages_p0001-p0010__moderate"
        self.assertTrue((normalized / "001__pages_p0001-p0010__moderate.md").exists())
        self.assertTrue((normalized / "_mineru_evidence.json").exists())
        self.assertTrue(any((normalized / "images").iterdir()))

        # The augmented mechanics fixture now crosses the pure Section 3
        # acceptance seam, but remains explicitly test-only.  Main-like test
        # setup supplies the observations; the projector performs no reads or
        # writes and does not invoke Section 4.
        markdown = normalized / "001__pages_p0001-p0010__moderate.md"
        evidence_manifest = normalized / "evidence" / "evidence_manifest.json"
        content_json = normalized / "evidence" / "json" / "001_content_list.json"
        self.assertTrue(evidence_manifest.exists())
        self.assertTrue(content_json.exists())
        manifest = json.loads(evidence_manifest.read_text(encoding="utf-8"))
        before_tree = sorted(str(path.relative_to(project)) for path in project.rglob("*"))
        projection = project_downstream_artifact_dock(
            identity=Section3IdentityAuthority(
                project_id="fixture-book",
                book_id="fixture-book",
                chunk_id="001__pages_p0001-p0010__moderate",
                source_page_start=1,
                source_page_end=10,
                source_page_base=1,
                lane="api",
                revision=None,
                authority_sources=(
                    "01_plan/book_manifest.yaml",
                    "01_plan/section3_upload_partition_plan.csv",
                ),
            ),
            material=Section3MaterialObservation(
                project_root=str(project),
                normalized_chunk_path=str(normalized.relative_to(project)),
                markdown_path=str(markdown.relative_to(project)),
                markdown_sha256=sha256_file(markdown),
                markdown_encoding="utf-8",
                evidence_manifest_path=str(evidence_manifest.relative_to(project)),
                evidence_manifest_sha256=sha256_file(evidence_manifest),
                evidence_manifest_schema=str(manifest.get("schema_version", "")),
            ),
            evidence_candidates=(EvidenceJsonObservation(
                path=str(content_json.relative_to(project)),
                sha256=sha256_file(content_json),
                filename_role=bp.mineru_json_role_from_file(content_json),
                structural_role=bp.json_role_for_file(content_json),
                structure_kind="flat_list",
                page_index_field="page_idx",
                page_index_values=(0, 1),
                # This assertion is local to the mechanics fixture.  It is
                # not a global MinerU page-base claim.
                page_index_basis="fixture_declared_zero_based",
                coordinate_declaration=None,
                normalized_basename=content_json.name.lower(),
            ), EvidenceJsonObservation(
                path=str((normalized / "evidence" / "json" / "001_model.json").relative_to(project)),
                sha256=sha256_file(normalized / "evidence" / "json" / "001_model.json"),
                filename_role="model",
                structural_role="model",
                structure_kind="list",
                normalized_basename="001_model.json",
            )),
        )
        self.assertTrue(projection.accepted)
        self.assertEqual(projection.dock["fixture_kind"], "connector_mechanics")
        self.assertFalse(projection.dock["workflow_evidence"])
        self.assertEqual(projection.dock["authority_scope"], "test_only")
        self.assertEqual(projection.dock["evidence_json"][0]["include_in_index"], True)
        after_tree = sorted(str(path.relative_to(project)) for path in project.rglob("*"))
        self.assertEqual(before_tree, after_tree)

        bp.command_index_mineru_evidence(argparse.Namespace(
            project=str(project),
            in_dir="03_return_inbox/api",
            reports_dir="07_reports",
            include_client=False,
        ))

        evidence_rows = bp.read_csv(project / "07_reports" / "mineru_evidence_index.csv")
        self.assertEqual(evidence_rows[0]["data_id"], "001__pages_p0001-p0010__moderate")
        self.assertTrue(evidence_rows[0]["content_list_json"].endswith("001_content_list.json"))

        block_rows = bp.read_csv(project / "07_reports" / "mineru_page_block_inventory.csv")
        self.assertTrue(any(row["type"] == "image" and row["img_path"] == "images/keep.png" for row in block_rows))

        image_rows = bp.read_csv(project / "07_reports" / "mineru_image_inventory.csv")
        statuses = {row["status"] for row in image_rows}
        self.assertIn("referenced", statuses)
        self.assertIn("unreferenced_by_md_or_json", statuses)


if __name__ == "__main__":
    unittest.main()
