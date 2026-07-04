from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import book_pipeline as bp  # noqa: E402


UPLOAD_FIELDS = [
    "upload_index", "batch_id", "chunk_id", "unit_id", "title", "pdf_start", "pdf_end",
    "page_count", "quality", "expected_pdf_name", "process_status", "upload_method",
    "api_task_id", "api_state", "api_error", "return_path", "normalized_path",
]


def make_project() -> Path:
    project = Path(tempfile.mkdtemp(prefix="book_pipeline_identity_test_"))
    for folder in bp.PROJECT_FOLDERS:
        (project / folder).mkdir(parents=True, exist_ok=True)
    return project


def write_upload_manifest(project: Path) -> None:
    rows = [
        {
            "upload_index": "012",
            "batch_id": "batch_001",
            "chunk_id": "012__ch09_p0266-p0283__moderate",
            "unit_id": "ch09_p0266-p0283",
            "title": "Chapter 9",
            "pdf_start": "266",
            "pdf_end": "283",
            "page_count": "18",
            "quality": "moderate",
            "expected_pdf_name": "012__ch09_p0266-p0283__moderate.pdf",
            "process_status": "queued",
            "upload_method": "manual",
            "api_task_id": "",
            "api_state": "",
            "api_error": "",
            "return_path": "",
            "normalized_path": "",
        },
        {
            "upload_index": "020",
            "batch_id": "batch_001",
            "chunk_id": "020__references__p0444-p0449__moderate",
            "unit_id": "references__p0444-p0449",
            "title": "References",
            "pdf_start": "444",
            "pdf_end": "449",
            "page_count": "6",
            "quality": "moderate",
            "expected_pdf_name": "020__references__p0444-p0449__moderate.pdf",
            "process_status": "queued",
            "upload_method": "manual",
            "api_task_id": "",
            "api_state": "",
            "api_error": "",
            "return_path": "",
            "normalized_path": "",
        },
        {
            "upload_index": "004",
            "batch_id": "batch_001",
            "chunk_id": "004__pages_p0301-p0400__pristine",
            "unit_id": "pages_p0301-p0400",
            "title": "Pages 301-400",
            "pdf_start": "301",
            "pdf_end": "400",
            "page_count": "100",
            "quality": "pristine",
            "expected_pdf_name": "004__pages_p0301-p0400__pristine.pdf",
            "process_status": "queued",
            "upload_method": "manual",
            "api_task_id": "",
            "api_state": "",
            "api_error": "",
            "return_path": "",
            "normalized_path": "",
        },
        {
            "upload_index": "001",
            "batch_id": "batch_001",
            "chunk_id": "001__pages_p0001-p0200__pristine",
            "unit_id": "pages_p0001-p0200",
            "title": "Pages 1-200",
            "pdf_start": "1",
            "pdf_end": "200",
            "page_count": "200",
            "quality": "pristine",
            "expected_pdf_name": "001__pages_p0001-p0200__pristine.pdf",
            "process_status": "queued",
            "upload_method": "manual",
            "api_task_id": "",
            "api_state": "",
            "api_error": "",
            "return_path": "",
            "normalized_path": "",
        },
    ]
    bp.write_csv(project / "01_plan" / "upload_manifest.csv", rows, UPLOAD_FIELDS)


def make_chunk(project: Path, name: str, heading: str = "# Chunk") -> Path:
    chunk_dir = project / "04_normalized_mineru" / name
    chunk_dir.mkdir(parents=True, exist_ok=True)
    md = chunk_dir / f"{name}.md"
    bp.write_text_safely(md, f"{heading}\n\nbody\n")
    return md


class IdentityAuthorityTests(unittest.TestCase):
    def test_real_return_wrapper_names_resolve_to_upload_rows(self) -> None:
        project = make_project()
        write_upload_manifest(project)
        cases = {
            "web_MinerU_markdown_012_ch09_p0266-p0283_moderate": "012__ch09_p0266-p0283__moderate",
            "MinerU_markdown_020__references__p0444-p0449__moderate_2060645307516727315": "020__references__p0444-p0449__moderate",
            "MinerU_Batch_Export_0002_004_pages_p0301-p0400_pristine": "004__pages_p0301-p0400__pristine",
            "001__pages_p0001-p0200__pristine.pdf-c63eac22-93b6-4242-a791-8a160e4c241d": "001__pages_p0001-p0200__pristine",
        }
        for wrapper, expected_upload_name in cases.items():
            with self.subTest(wrapper=wrapper):
                row = bp.make_return_identity_row(
                    project,
                    candidate_names=[wrapper],
                    return_kind="test",
                    source_path=wrapper,
                    return_name=wrapper,
                    status="seen",
                )
                self.assertEqual(row["upload_name"], expected_upload_name)
                self.assertGreaterEqual(int(row["confidence"]), 500)

    def test_find_normalized_candidate_uses_identity_before_physical_name(self) -> None:
        project = make_project()
        write_upload_manifest(project)
        md = make_chunk(project, "compact_store_a", "# Chapter 9")
        identity_row = bp.make_return_identity_row(
            project,
            candidate_names=["012__ch09_p0266-p0283__moderate", "compact_store_a"],
            return_kind="normalized_chunk",
            source_path=str(md),
            working_name="compact_store_a",
            normalized_name="compact_store_a",
            status="normalized_seen",
        )
        bp.write_return_identity_rows(project, [identity_row])
        upload_row = bp.read_csv(project / "01_plan" / "upload_manifest.csv")[0]
        status, path = bp.find_normalized_candidate(project, upload_row)
        self.assertEqual(status, "found")
        self.assertEqual(path, "04_normalized_mineru/compact_store_a")

    def test_assembly_order_init_prefers_identity_upload_index(self) -> None:
        project = make_project()
        write_upload_manifest(project)
        md_20 = make_chunk(project, "aaa_compacted_references", "# References")
        md_12 = make_chunk(project, "zzz_compacted_ch09", "# Chapter 9")
        rows = [
            bp.make_return_identity_row(
                project,
                candidate_names=["020__references__p0444-p0449__moderate", "aaa_compacted_references"],
                return_kind="normalized_chunk",
                source_path=str(md_20),
                working_name="aaa_compacted_references",
                normalized_name="aaa_compacted_references",
                status="normalized_seen",
            ),
            bp.make_return_identity_row(
                project,
                candidate_names=["012__ch09_p0266-p0283__moderate", "zzz_compacted_ch09"],
                return_kind="normalized_chunk",
                source_path=str(md_12),
                working_name="zzz_compacted_ch09",
                normalized_name="zzz_compacted_ch09",
                status="normalized_seen",
            ),
        ]
        bp.write_return_identity_rows(project, rows)
        order_rows = bp.infer_assembly_order_rows(project)
        self.assertEqual([r["chunk_name"] for r in order_rows], ["zzz_compacted_ch09", "aaa_compacted_references"])
        self.assertTrue(all(r["evidence"].startswith("return_identity:") for r in order_rows))

    def test_skip_existing_uses_identity_mapping(self) -> None:
        project = make_project()
        write_upload_manifest(project)
        md = make_chunk(project, "short_normalized_name", "# Chapter 9")
        wrapper_source = project / "external_returns" / "web_MinerU_markdown_012_ch09_p0266-p0283_moderate.md"
        wrapper_source.parent.mkdir(parents=True, exist_ok=True)
        bp.write_text_safely(wrapper_source, "# Chapter 9\n")
        identity_row = bp.make_return_identity_row(
            project,
            candidate_names=["012__ch09_p0266-p0283__moderate", wrapper_source.name, "short_normalized_name"],
            return_kind="web_normalized",
            source_path=str(wrapper_source),
            return_name=wrapper_source.name,
            working_name="short_normalized_name",
            normalized_name="short_normalized_name",
            status="normalized_seen",
        )
        bp.write_return_identity_rows(project, [identity_row])
        found = bp.existing_normalized_for_return_source(project, wrapper_source)
        self.assertIsNotNone(found)
        self.assertEqual(bp.rel_to_project(project, found), "04_normalized_mineru/short_normalized_name")


if __name__ == "__main__":
    unittest.main()
