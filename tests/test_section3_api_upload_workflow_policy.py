import unittest

import book_pipeline as bp
import section3_api_orchestration as legacy_orch
from book_pipeline_core.sections.section3_conversion_exchange.api_upload_workflow_policy import (
    allocate_chunks_to_tokens,
    group_assigned_chunks_by_token_into_requests,
    group_assigned_chunks_into_requests,
    normalise_token_pool_rows,
    request_batch_contract_rows,
)


class Section3ApiUploadWorkflowPolicyTests(unittest.TestCase):
    def test_zero_budget_token_is_disabled_and_next_token_receives_chunk(self):
        tokens = normalise_token_pool_rows([
            {"token_alias": "off", "token_env": "OFF", "enabled": "true", "page_limit": "1000", "page_budget_this_run": "0"},
            {"token_alias": "on", "token_env": "ON", "enabled": "true", "page_limit": "1000", "page_budget_this_run": "50"},
        ])
        assignments = allocate_chunks_to_tokens([
            {"chunk_id": "001__mineru_p0001-p0040__moderate", "page_count": "40"},
        ], tokens)

        self.assertEqual("on", assignments[0]["token_alias"])
        self.assertEqual("fits_token_budget", assignments[0]["reason_code"])

    def test_big_loop_assigns_chunks_until_token_capacity_is_exhausted(self):
        tokens = normalise_token_pool_rows([
            {"token_alias": "tok_a", "token_env": "TOK_A", "enabled": "true", "page_limit": "1000", "page_budget_this_run": "100"},
            {"token_alias": "tok_b", "token_env": "TOK_B", "enabled": "true", "page_limit": "1000", "page_budget_this_run": "400"},
        ])
        chunks = [
            {"chunk_id": "001", "page_count": "80"},
            {"chunk_id": "002", "page_count": "20"},
            {"chunk_id": "003", "page_count": "60"},
            {"chunk_id": "004", "page_count": "140"},
            {"chunk_id": "005", "page_count": "200"},
        ]

        assignments = allocate_chunks_to_tokens(chunks, tokens)

        assigned = [row for row in assignments if row["assignment_status"] == "assigned"]
        self.assertEqual(["tok_a", "tok_a", "tok_b", "tok_b", "tok_b"], [row["token_alias"] for row in assigned])
        self.assertEqual(["20", "0", "340", "200", "0"], [str(row["remaining_pages_after_assignment"]) for row in assigned])

    def test_unfit_chunks_are_blocked_not_silently_dropped(self):
        tokens = normalise_token_pool_rows([
            {"token_alias": "tok", "token_env": "TOK", "enabled": "true", "page_limit": "1000", "page_budget_this_run": "100"},
        ])
        assignments = allocate_chunks_to_tokens([
            {"chunk_id": "too_big_for_file", "page_count": "260"},
            {"chunk_id": "too_big_for_token", "page_count": "120"},
        ], tokens)

        self.assertEqual(["blocked", "blocked"], [row["assignment_status"] for row in assignments])
        self.assertEqual("blocked_needs_smaller_partition", assignments[0]["reason_code"])
        self.assertEqual("blocked_needs_smaller_partition", assignments[1]["reason_code"])

    def test_small_loop_request_batches_respect_page_and_file_limits(self):
        chunks = [{"chunk_id": f"{i:03d}", "page_count": "1"} for i in range(1, 52)]
        groups = group_assigned_chunks_into_requests(chunks, max_files=50, target_pages=200, max_pages=240)

        self.assertEqual([50, 1], [group["chunk_count"] for group in groups])

        larger = [
            {"chunk_id": "001", "page_count": "80", "token_alias": "tok_a", "assignment_status": "assigned"},
            {"chunk_id": "002", "page_count": "20", "token_alias": "tok_a", "assignment_status": "assigned"},
            {"chunk_id": "003", "page_count": "60", "token_alias": "tok_b", "assignment_status": "assigned"},
            {"chunk_id": "004", "page_count": "140", "token_alias": "tok_b", "assignment_status": "assigned"},
            {"chunk_id": "005", "page_count": "200", "token_alias": "tok_b", "assignment_status": "assigned"},
        ]
        grouped = group_assigned_chunks_by_token_into_requests(larger, max_files=50, target_pages=200, max_pages=240)
        self.assertEqual([100, 200, 200], [group["total_pages"] for group in grouped])
        self.assertEqual(["tok_a", "tok_b", "tok_b"], [group["token_alias"] for group in grouped])
        self.assertEqual(
            [100, 200, 200],
            [group["total_pages"] for group in bp.section3_api_group_assigned_chunks_by_token_into_requests(larger)],
        )

    def test_request_batch_contract_rows_are_compact_and_non_executing(self):
        rows = request_batch_contract_rows(
            [
                {"chunk_id": "001", "page_count": "80"},
                {"chunk_id": "002", "page_count": "20"},
            ],
            target_pages=200,
            max_pages=240,
        )

        self.assertEqual(rows[0]["request_batch_id"], "REQ001")
        self.assertEqual(rows[0]["chunk_count"], "2")
        self.assertEqual(rows[0]["total_pages"], "100")
        self.assertEqual(rows[0]["notes_code"], "api_request_batch_contract")
        self.assertEqual(bp.section3_api_request_batch_contract_rows([
            {"chunk_id": "001", "page_count": "80"}
        ])[0]["request_batch_id"], "REQ001")

    def test_core_policy_matches_legacy_orchestration_helper_outputs(self):
        token_rows = [
            {"token_alias": "tok_a", "token_env": "TOK_A", "enabled": "true", "page_limit": "1000", "page_budget_this_run": "100"},
            {"token_alias": "tok_b", "token_env": "TOK_B", "enabled": "true", "page_limit": "1000", "page_budget_this_run": "400"},
        ]
        chunks = [
            {"chunk_id": "001", "page_count": "80"},
            {"chunk_id": "002", "page_count": "20"},
            {"chunk_id": "003", "page_count": "60"},
            {"chunk_id": "004", "page_count": "140"},
            {"chunk_id": "005", "page_count": "200"},
        ]

        core_assignments = allocate_chunks_to_tokens(chunks, normalise_token_pool_rows(token_rows))
        legacy_assignments = legacy_orch.allocate_chunks_to_tokens(chunks, legacy_orch.normalise_token_pool_rows(token_rows))

        self.assertEqual(core_assignments, legacy_assignments)
        self.assertEqual(
            group_assigned_chunks_into_requests(core_assignments),
            legacy_orch.group_assigned_chunks_into_requests(legacy_assignments),
        )


if __name__ == "__main__":
    unittest.main()
