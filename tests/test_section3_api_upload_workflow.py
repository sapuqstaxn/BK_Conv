import unittest

import book_pipeline as bp
from book_pipeline_core.sections.section3_conversion_exchange import (
    ApiUploadBatchingPolicy,
    ApiUploadGate,
    ApiUploadLoopRole,
    batch_risk_status,
    classify_batch_continuation_gate,
    summarize_upload_workflow_plan,
    upload_lane_contract_rows,
    upload_loop_contract_rows,
)


class Section3ApiUploadWorkflowTests(unittest.TestCase):
    def test_loop_contract_keeps_big_small_execution_layers_separate(self):
        rows = upload_loop_contract_rows()
        roles = [row["loop_role"] for row in rows]

        self.assertEqual(
            [
                ApiUploadLoopRole.TOKEN_ALLOCATION_LOOP.value,
                ApiUploadLoopRole.REQUEST_BATCH_LOOP.value,
                ApiUploadLoopRole.EXECUTION_PASS.value,
            ],
            roles,
        )
        self.assertEqual("capacity_accommodation_not_recovery_policy", rows[0]["notes_code"])
        self.assertIn("S3-LH-026", rows[1]["handle_ids"])
        self.assertIn("execution_route_needs_future_gate_policy", rows[2]["notes_code"])

    def test_lane_contract_allows_manual_plan_without_api_token_state(self):
        rows = {row["lane"]: row for row in upload_lane_contract_rows()}

        self.assertEqual("yes", rows["api"]["uses_api_token_budget"])
        self.assertEqual("system", rows["api"]["middle_state_owner"])

        self.assertEqual("no", rows["manual"]["uses_api_token_budget"])
        self.assertEqual("yes", rows["manual"]["can_share_partition_plan"])
        self.assertEqual("yes", rows["manual"]["can_share_request_batching"])
        self.assertEqual("human", rows["manual"]["middle_state_owner"])
        self.assertIn("S3-LH-028", rows["manual"]["handle_ids"])

    def test_batch_continuation_gate_does_not_silently_continue_after_failure(self):
        self.assertEqual(
            classify_batch_continuation_gate(["done", "failed"], remaining_batch_count=2),
            ApiUploadGate.TERMINATION_POLICY_MISSING,
        )
        self.assertEqual(
            bp.section3_api_upload_batch_continuation_gate(["done", "failed"], remaining_batch_count=1),
            "termination_policy_missing",
        )
        self.assertEqual(
            classify_batch_continuation_gate(["pending"], remaining_batch_count=1),
            ApiUploadGate.WAIT_FOR_POLL,
        )
        self.assertEqual(
            classify_batch_continuation_gate(["failed"], remaining_batch_count=0),
            ApiUploadGate.STOP_ON_SUBMIT_FAILURE,
        )

    def test_batch_risk_status_respects_200_240_50_policy(self):
        policy = ApiUploadBatchingPolicy(max_files=50, target_pages=200, max_pages=240)

        self.assertEqual(batch_risk_status(1, 100, policy).value, "safe")
        self.assertEqual(batch_risk_status(2, 200, policy).value, "warning_near_page_target")
        self.assertEqual(batch_risk_status(2, 241, policy).value, "unsafe_exceeds_page_target")
        self.assertEqual(batch_risk_status(51, 51, policy).value, "unsafe_exceeds_file_limit")
        self.assertEqual(bp.section3_api_upload_batch_risk_status(2, 200), "warning_near_page_target")

    def test_plan_summary_counts_assigned_blocked_and_tokens_without_execution(self):
        assignments = [
            {"chunk_id": "001", "page_count": "80", "assignment_status": "assigned"},
            {"chunk_id": "002", "page_count": "20", "assignment_status": "assigned"},
            {"chunk_id": "003", "page_count": "260", "assignment_status": "blocked"},
        ]
        batches = [{"chunks": assignments[:2], "chunk_count": 2, "total_pages": 100}]

        plan = summarize_upload_workflow_plan(
            source_scope="upload-queue",
            lane="api",
            assignment_rows=assignments,
            request_batches=batches,
            token_count=2,
        )

        self.assertEqual(plan.gate_status, ApiUploadGate.READY_TO_SUBMIT)
        self.assertEqual(plan.assigned_chunk_count, 2)
        self.assertEqual(plan.blocked_chunk_count, 1)
        self.assertEqual(plan.total_pages, 100)

        self.assertEqual(
            bp.section3_api_upload_plan_summary_row(
                "upload-queue",
                "api",
                assignments,
                batches,
                token_count=2,
            )["assigned_chunk_count"],
            "2",
        )

    def test_book_pipeline_wrappers_match_core_rows(self):
        self.assertEqual(bp.section3_api_upload_loop_contract_rows(), upload_loop_contract_rows())
        self.assertEqual(bp.section3_api_upload_lane_contract_rows(), upload_lane_contract_rows())
        self.assertEqual(
            bp.section3_api_upload_batching_policy_row(max_files=99, target_pages=200, max_pages=240)["max_files"],
            "50",
        )


if __name__ == "__main__":
    unittest.main()
