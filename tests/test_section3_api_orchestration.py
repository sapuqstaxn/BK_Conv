
import argparse
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import book_pipeline as bp  # noqa: E402
import section3_api_orchestration as orch  # noqa: E402


UPLOAD_FIELDS = [
    "upload_index", "batch_id", "chunk_id", "unit_id", "title", "pdf_start", "pdf_end",
    "page_count", "quality", "expected_pdf_name", "process_status", "upload_method",
    "api_task_id", "api_state", "api_error", "return_path", "normalized_path",
    "api_batch_id", "api_full_zip_url",
]


def make_project() -> Path:
    project = Path(tempfile.mkdtemp(prefix="book_pipeline_section3_api_orch_"))
    for folder in bp.PROJECT_FOLDERS:
        (project / folder).mkdir(parents=True, exist_ok=True)
    return project


def write_upload_rows(project: Path, page_counts: list[int]) -> list[dict]:
    rows = []
    start = 1
    for idx, pages in enumerate(page_counts, start=1):
        end = start + pages - 1
        chunk_id = f"{idx:03d}__mineru_p{start:04d}-p{end:04d}__moderate"
        batch_id = "batch_001"
        pdf_name = chunk_id + ".pdf"
        pdf_path = project / "02_upload_queue" / batch_id / pdf_name
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        pdf_path.write_bytes(b"%PDF-" + str(idx).encode("ascii"))
        rows.append({
            "upload_index": f"{idx:03d}",
            "batch_id": batch_id,
            "chunk_id": chunk_id,
            "unit_id": chunk_id,
            "title": chunk_id,
            "pdf_start": str(start),
            "pdf_end": str(end),
            "page_count": str(pages),
            "quality": "moderate",
            "expected_pdf_name": pdf_name,
            "process_status": "queued",
            "upload_method": "api",
            "api_task_id": "",
            "api_state": "",
            "api_error": "",
            "return_path": "",
            "normalized_path": "",
            "api_batch_id": "",
            "api_full_zip_url": "",
        })
        start = end + 1
    bp.write_csv(project / "01_plan" / "upload_manifest.csv", rows, UPLOAD_FIELDS)
    return rows


def write_token_pool(project: Path) -> None:
    rows = [
        {
            "schema_version": "section3.api_token_pool.v1",
            "pipeline_version": bp.pipeline_version(),
            "created_at": "",
            "token_alias": "tok_a",
            "token_env": "MINERU_TOKEN_A",
            "token_label": "tok_a",
            "enabled": "true",
            "page_limit": "1000",
            "page_budget_this_run": "100",
            "tracked_pages_used": "",
            "effective_page_budget": "",
            "estimated_remaining_pages": "",
            "expires_on": "",
            "notes_code": "",
        },
        {
            "schema_version": "section3.api_token_pool.v1",
            "pipeline_version": bp.pipeline_version(),
            "created_at": "",
            "token_alias": "tok_b",
            "token_env": "MINERU_TOKEN_B",
            "token_label": "tok_b",
            "enabled": "true",
            "page_limit": "1000",
            "page_budget_this_run": "400",
            "tracked_pages_used": "",
            "effective_page_budget": "",
            "estimated_remaining_pages": "",
            "expires_on": "",
            "notes_code": "",
        },
    ]
    bp.write_csv(project / "01_plan" / "section3_api_token_pool.csv", rows, bp.SECTION3_API_TOKEN_POOL_FIELDS)


def plan_args(project: Path) -> argparse.Namespace:
    return argparse.Namespace(
        project=str(project),
        scope="upload-queue",
        run_mode="sequence",
        token_env="MINERU_API_TOKEN",
        token_label="",
        token_page_limit=1000,
        token_page_budget=0,
        token_expires_on="",
        token_pool="01_plan/section3_api_token_pool.csv",
        use_token_pool=True,
        max_files=50,
        target_pages_per_api_batch=200,
        max_pages_per_api_batch=240,
        trial_target_pages=80,
        limit=0,
        start_index="",
        end_index="",
        only_missing=False,
        retry_failed=False,
        chunks="",
    )


class Section3ApiOrchestrationTests(unittest.TestCase):
    def test_token_pool_plan_uses_remaining_tail_and_200_page_batches(self) -> None:
        project = make_project()
        write_upload_rows(project, [80, 20, 60, 140, 200])
        write_token_pool(project)

        bp.command_section3_api_plan(plan_args(project))

        assignments = bp.read_csv(project / "01_plan" / "section3_token_chunk_assignments.csv")
        batches = bp.read_csv(project / "01_plan" / "section3_api_request_batch_plan.csv")

        assigned = [row for row in assignments if row["assignment_status"] == "assigned"]
        self.assertEqual(["tok_a", "tok_a", "tok_b", "tok_b", "tok_b"], [row["token_alias"] for row in assigned])
        self.assertEqual(["100", "200", "200"], [row["total_pages"] for row in batches])
        self.assertEqual(3, len(batches))

    def test_zero_budget_pool_row_is_disabled(self) -> None:
        tokens = orch.normalise_token_pool_rows([
            {"token_alias": "off", "token_env": "OFF", "enabled": "true", "page_limit": "1000", "page_budget_this_run": "0"},
            {"token_alias": "on", "token_env": "ON", "enabled": "true", "page_limit": "1000", "page_budget_this_run": "50"},
        ])
        assignments = orch.allocate_chunks_to_tokens([
            {"chunk_id": "001__mineru_p0001-p0040__moderate", "page_count": "40"},
        ], tokens)
        self.assertEqual("on", assignments[0]["token_alias"])
        self.assertEqual("fits_token_budget", assignments[0]["reason_code"])

    def test_page_range_handles_are_written_for_future_legacy_adoption(self) -> None:
        project = make_project()
        write_upload_rows(project, [40])
        write_token_pool(project)

        bp.command_section3_api_plan(plan_args(project))

        handles = bp.read_csv(project / "07_reports" / "section3_chunk_page_range_handles.csv")
        self.assertEqual(1, len(handles))
        self.assertEqual("p0001-p0040", handles[0]["page_range_handle"])
        self.assertEqual("ok", handles[0]["handle_status"])
        self.assertEqual("legacy_adoption_handle_only", handles[0]["notes_code"])

    def test_refetch_plan_halves_candidates_and_blocks_single_failed_twice(self) -> None:
        recovery_rows = [
            {"chunk_id": "a", "page_count": "80", "recovery_class": "download_refetch", "reason_code": "API_ZIP_INVALID"},
            {"chunk_id": "b", "page_count": "120", "recovery_class": "download_refetch", "reason_code": "API_ZIP_INVALID"},
            {"chunk_id": "c", "page_count": "100", "recovery_class": "download_refetch", "reason_code": "API_ZIP_INVALID"},
        ]
        rows = orch.build_refetch_plan_rows(
            recovery_rows,
            schema_version="test",
            pipeline_version="test",
            generated_at="now",
            half_candidate_pages=True,
            max_refetch_attempts=2,
        )
        selected = [row for row in rows if row["selected_for_refetch"] == "yes"]
        self.assertEqual(["a", "b"], [row["chunk_id"] for row in selected])
        self.assertEqual("half_candidate_pages_deferred", rows[2]["notes_code"])

        blocked = orch.build_refetch_plan_rows(
            [{"chunk_id": "solo", "page_count": "40", "recovery_class": "download_refetch", "reason_code": "API_ZIP_INVALID"}],
            previous_fetch_rows=[
                {"data_id": "solo", "status": "error"},
                {"data_id": "solo", "status": "missing_full_md"},
            ],
            schema_version="test",
            pipeline_version="test",
            generated_at="now",
            half_candidate_pages=True,
            max_refetch_attempts=2,
        )
        self.assertEqual("no", blocked[0]["selected_for_refetch"])
        self.assertEqual("yes", blocked[0]["manual_review_required"])


if __name__ == "__main__":
    unittest.main()
