"""Pure Section 3 API upload workflow planning contracts.

Architecture.9 pins the relatively stable upload workflow before the more
volatile state-machine recommendation layer. These helpers describe upload
planning loops, lane collaboration, and continuation gates. They do not submit,
poll, fetch, retry, reupload, normalize, or mutate project files.

Handle provenance:
- S3-LH-026: batch-failure termination policy is undefined.
- S3-LH-027: token accommodation is upload planning, not recovery judgement.
- S3-LH-028: manual upload can share partition/batch planning without API tokens.
- S3-LH-029: one-button API means named workflow presets.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Iterable, Sequence

from .lanes import ConversionLane


class ApiUploadLoopRole(StrEnum):
    """Stable loop roles in the Section 3 upload workflow."""

    TOKEN_ALLOCATION_LOOP = "token_allocation_loop"
    REQUEST_BATCH_LOOP = "request_batch_loop"
    EXECUTION_PASS = "execution_pass"


class ApiUploadGate(StrEnum):
    """Non-mutating gate vocabulary for upload workflow planning."""

    READY_TO_PLAN = "ready_to_plan"
    READY_TO_SUBMIT = "ready_to_submit"
    DRY_RUN_ONLY = "dry_run_only"
    WAIT_FOR_POLL = "wait_for_poll"
    STOP_ON_SUBMIT_FAILURE = "stop_on_submit_failure"
    MANUAL_REVIEW_REQUIRED = "manual_review_required"
    TERMINATION_POLICY_MISSING = "termination_policy_missing"
    NO_CHUNKS_SELECTED = "no_chunks_selected"


class ApiUploadBatchRisk(StrEnum):
    """Compact risk labels for one API request batch."""

    SAFE = "safe"
    WARNING_NEAR_PAGE_TARGET = "warning_near_page_target"
    UNSAFE_EXCEEDS_FILE_LIMIT = "unsafe_exceeds_file_limit"
    UNSAFE_EXCEEDS_PAGE_TARGET = "unsafe_exceeds_page_target"


@dataclass(frozen=True)
class ApiUploadBatchingPolicy:
    """Pure request-batch planning limits."""

    max_files: int = 50
    target_pages: int = 200
    max_pages: int = 240
    max_pages_per_file: int = 200

    def normalized(self) -> "ApiUploadBatchingPolicy":
        """Return a safe normalized policy without mutating behavior."""
        max_files = max(1, min(50, int(self.max_files or 50)))
        target_pages = max(1, int(self.target_pages or 200))
        max_pages = max(target_pages, int(self.max_pages or 240))
        max_pages_per_file = max(1, int(self.max_pages_per_file or 200))
        return ApiUploadBatchingPolicy(
            max_files=max_files,
            target_pages=target_pages,
            max_pages=max_pages,
            max_pages_per_file=max_pages_per_file,
        )

    def as_contract_row(self) -> dict[str, str]:
        """Return a compact row for docs/tests/report previews."""
        policy = self.normalized()
        return {
            "max_files": str(policy.max_files),
            "target_pages": str(policy.target_pages),
            "max_pages": str(policy.max_pages),
            "max_pages_per_file": str(policy.max_pages_per_file),
            "notes_code": "api_upload_batching_policy_contract",
        }


@dataclass(frozen=True)
class UploadWorkflowChunk:
    """Project-local chunk metadata needed by upload planning."""

    chunk_id: str
    upload_index: str = ""
    page_count: int = 0
    pdf_size_bytes: int = 0
    source_page_start: str = ""
    source_page_end: str = ""
    lane: str = ConversionLane.API_MANAGED.value

    def as_assignment_input_row(self) -> dict[str, Any]:
        """Return a dict compatible with legacy token assignment helpers."""
        return {
            "chunk_id": self.chunk_id,
            "upload_index": self.upload_index,
            "page_count": self.page_count,
            "pdf_size_bytes": self.pdf_size_bytes,
            "source_page_start": self.source_page_start,
            "source_page_end": self.source_page_end,
            "lane": self.lane,
        }


@dataclass(frozen=True)
class ApiUploadWorkflowPlan:
    """Compact non-executing summary of one upload workflow plan."""

    source_scope: str
    lane: str
    selected_chunk_count: int
    assigned_chunk_count: int
    blocked_chunk_count: int
    request_batch_count: int
    token_count: int
    total_pages: int
    gate_status: ApiUploadGate
    notes_code: str = ""

    def as_summary_row(self) -> dict[str, str]:
        """Return a compact row for tests or future preview reports."""
        return {
            "source_scope": self.source_scope,
            "lane": self.lane,
            "selected_chunk_count": str(self.selected_chunk_count),
            "assigned_chunk_count": str(self.assigned_chunk_count),
            "blocked_chunk_count": str(self.blocked_chunk_count),
            "request_batch_count": str(self.request_batch_count),
            "token_count": str(self.token_count),
            "total_pages": str(self.total_pages),
            "gate_status": self.gate_status.value,
            "notes_code": self.notes_code,
        }


@dataclass(frozen=True)
class UploadLaneWorkflowContract:
    """How a lane participates in the fixed upload workflow."""

    lane: ConversionLane
    label: str
    uses_api_token_budget: bool
    can_share_partition_plan: bool
    can_share_request_batching: bool
    middle_state_owner: str
    notes_code: str
    handle_ids: tuple[str, ...] = ()

    def as_contract_row(self) -> dict[str, str]:
        """Return a compact contract row."""
        return {
            "lane": self.lane.value,
            "label": self.label,
            "uses_api_token_budget": yes_no(self.uses_api_token_budget),
            "can_share_partition_plan": yes_no(self.can_share_partition_plan),
            "can_share_request_batching": yes_no(self.can_share_request_batching),
            "middle_state_owner": self.middle_state_owner,
            "notes_code": self.notes_code,
            "handle_ids": ";".join(self.handle_ids),
        }


def yes_no(value: bool) -> str:
    """Return stable yes/no text for compact rows."""
    return "yes" if value else "no"


def safe_int(value: Any, default: int = 0) -> int:
    """Parse an integer while preserving legacy tolerance."""
    try:
        text = str(value).strip()
        if not text:
            return default
        return int(float(text))
    except Exception:
        return default


def first_nonempty(row: dict[str, Any], keys: Iterable[str], default: str = "") -> str:
    """Return the first non-empty value from a row."""
    for key in keys:
        value = str(row.get(key, "") or "").strip()
        if value:
            return value
    return default


def selected_page_count(row: dict[str, Any]) -> int:
    """Return the planning page count from legacy or canonical row fields."""
    for key in ("page_count", "expected_page_count"):
        pages = safe_int(row.get(key), 0)
        if pages:
            return pages

    start = safe_int(first_nonempty(row, ("pdf_start", "source_page_start", "page_start")), 0)
    end = safe_int(first_nonempty(row, ("pdf_end", "source_page_end", "page_end")), 0)
    if start and end >= start:
        return end - start + 1

    return 0


def chunk_identifier(row: dict[str, Any], fallback: str = "") -> str:
    """Return a stable project-local chunk identifier from a legacy row."""
    for key in ("chunk_id", "data_id", "expected_pdf_name", "file_name"):
        value = str(row.get(key, "") or "").strip()
        if value:
            if key in {"expected_pdf_name", "file_name"} and value.lower().endswith(".pdf"):
                value = value[:-4]
            return value
    return fallback


def chunk_from_upload_row(
    row: dict[str, Any],
    *,
    fallback: str = "",
    pdf_size_bytes: int = 0,
    lane: str = ConversionLane.API_MANAGED.value,
) -> UploadWorkflowChunk:
    """Create workflow chunk metadata from an existing upload row."""
    return UploadWorkflowChunk(
        chunk_id=chunk_identifier(row, fallback=fallback),
        upload_index=str(row.get("upload_index", "") or "").strip(),
        page_count=max(0, selected_page_count(row)),
        pdf_size_bytes=max(0, safe_int(row.get("pdf_size_bytes"), pdf_size_bytes)),
        source_page_start=first_nonempty(row, ("pdf_start", "source_page_start", "page_start")),
        source_page_end=first_nonempty(row, ("pdf_end", "source_page_end", "page_end")),
        lane=lane,
    )


def batch_risk_status(chunk_count: int, total_pages: int, policy: ApiUploadBatchingPolicy | None = None) -> ApiUploadBatchRisk:
    """Classify one planned request batch without changing execution policy."""
    p = (policy or ApiUploadBatchingPolicy()).normalized()
    if chunk_count > p.max_files:
        return ApiUploadBatchRisk.UNSAFE_EXCEEDS_FILE_LIMIT
    if total_pages > p.max_pages:
        return ApiUploadBatchRisk.UNSAFE_EXCEEDS_PAGE_TARGET
    if total_pages >= p.target_pages:
        return ApiUploadBatchRisk.WARNING_NEAR_PAGE_TARGET
    return ApiUploadBatchRisk.SAFE


def upload_loop_contract_rows() -> list[dict[str, str]]:
    """Return stable rows for the three upload workflow loops."""
    return [
        {
            "loop_role": ApiUploadLoopRole.TOKEN_ALLOCATION_LOOP.value,
            "less_changing_part": "token_capacity_and_chunk_page_counts",
            "more_changing_part": "recovery_state_judgement",
            "allowed_now": "plan_only",
            "handle_ids": "S3-LH-027",
            "notes_code": "capacity_accommodation_not_recovery_policy",
        },
        {
            "loop_role": ApiUploadLoopRole.REQUEST_BATCH_LOOP.value,
            "less_changing_part": "max_files_target_pages_max_pages",
            "more_changing_part": "batch_failure_termination_policy",
            "allowed_now": "plan_only",
            "handle_ids": "S3-LH-026;S3-LH-027",
            "notes_code": "batch_grouping_not_execution_policy",
        },
        {
            "loop_role": ApiUploadLoopRole.EXECUTION_PASS.value,
            "less_changing_part": "submit_poll_fetch_operation_order",
            "more_changing_part": "when_to_continue_or_stop",
            "allowed_now": "contract_only",
            "handle_ids": "S3-LH-026;S3-LH-029",
            "notes_code": "execution_route_needs_future_gate_policy",
        },
    ]


LANE_WORKFLOW_CONTRACTS: dict[ConversionLane, UploadLaneWorkflowContract] = {
    ConversionLane.API_MANAGED: UploadLaneWorkflowContract(
        lane=ConversionLane.API_MANAGED,
        label="API managed",
        uses_api_token_budget=True,
        can_share_partition_plan=True,
        can_share_request_batching=True,
        middle_state_owner="system",
        notes_code="api_lane_tracks_submit_poll_fetch_download",
        handle_ids=("S3-LH-021", "S3-LH-026", "S3-LH-027"),
    ),
    ConversionLane.PLANNED_MANUAL: UploadLaneWorkflowContract(
        lane=ConversionLane.PLANNED_MANUAL,
        label="Planned manual",
        uses_api_token_budget=False,
        can_share_partition_plan=True,
        can_share_request_batching=True,
        middle_state_owner="human",
        notes_code="manual_lane_shares_plan_not_api_token_state",
        handle_ids=("S3-LH-010", "S3-LH-019", "S3-LH-028"),
    ),
    ConversionLane.EXTERNAL_ADOPTION: UploadLaneWorkflowContract(
        lane=ConversionLane.EXTERNAL_ADOPTION,
        label="External adoption",
        uses_api_token_budget=False,
        can_share_partition_plan=False,
        can_share_request_batching=False,
        middle_state_owner="outside_pipeline",
        notes_code="external_lane_postponed_until_adoption_contract",
        handle_ids=("S3-LH-024", "S3-LH-028"),
    ),
}


def upload_lane_contract_rows() -> list[dict[str, str]]:
    """Return lane collaboration contracts for upload workflow planning."""
    return [LANE_WORKFLOW_CONTRACTS[lane].as_contract_row() for lane in ConversionLane]


def get_upload_lane_contract(lane: ConversionLane | str) -> UploadLaneWorkflowContract:
    """Return a lane workflow contract."""
    lane_value = lane if isinstance(lane, ConversionLane) else ConversionLane(str(lane))
    return LANE_WORKFLOW_CONTRACTS[lane_value]


def classify_batch_continuation_gate(
    batch_statuses: Sequence[str],
    *,
    remaining_batch_count: int = 0,
) -> ApiUploadGate:
    """Classify whether a multi-batch execution pass has an unresolved gate.

    This does not decide termination. It only prevents the architecture from
    pretending the old script has a complete policy.
    """
    normalized = [str(status or "").strip().lower() for status in batch_statuses]
    failure_values = {"failed", "error", "submit_failed", "download_failed"}
    active_values = {"submitted", "running", "pending", "waiting", "polling"}

    if any(status in failure_values for status in normalized) and remaining_batch_count > 0:
        # Legacy handle: S3-LH-026. Do not silently continue after batch failure.
        return ApiUploadGate.TERMINATION_POLICY_MISSING
    if any(status in active_values for status in normalized):
        return ApiUploadGate.WAIT_FOR_POLL
    if any(status in failure_values for status in normalized):
        return ApiUploadGate.STOP_ON_SUBMIT_FAILURE
    if not normalized:
        return ApiUploadGate.READY_TO_PLAN
    return ApiUploadGate.READY_TO_SUBMIT


def summarize_upload_workflow_plan(
    *,
    source_scope: str,
    lane: str,
    assignment_rows: Sequence[dict[str, Any]],
    request_batches: Sequence[Any],
    token_count: int = 0,
    gate_status: ApiUploadGate | str | None = None,
    notes_code: str = "",
) -> ApiUploadWorkflowPlan:
    """Build a compact non-executing upload workflow plan summary."""
    selected_count = len(assignment_rows)
    assigned = [row for row in assignment_rows if str(row.get("assignment_status", "")).lower() == "assigned"]
    blocked = [
        row for row in assignment_rows
        if str(row.get("assignment_status", "")).lower() in {"blocked", "deferred", "unassigned"}
    ]
    total_pages = sum(max(0, selected_page_count(row)) for row in assigned)
    if gate_status is None:
        if not assignment_rows:
            gate = ApiUploadGate.NO_CHUNKS_SELECTED
        elif blocked and not assigned:
            gate = ApiUploadGate.MANUAL_REVIEW_REQUIRED
        else:
            gate = ApiUploadGate.READY_TO_SUBMIT
    elif isinstance(gate_status, ApiUploadGate):
        gate = gate_status
    else:
        gate = ApiUploadGate(str(gate_status))

    return ApiUploadWorkflowPlan(
        source_scope=source_scope,
        lane=lane,
        selected_chunk_count=selected_count,
        assigned_chunk_count=len(assigned),
        blocked_chunk_count=len(blocked),
        request_batch_count=len(request_batches),
        token_count=max(0, int(token_count or 0)),
        total_pages=total_pages,
        gate_status=gate,
        notes_code=notes_code,
    )
