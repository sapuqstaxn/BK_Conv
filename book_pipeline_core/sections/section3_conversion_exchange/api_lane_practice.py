"""Section 3 API lane practice rows.

Architecture.13 turns the architecture.11 recovery preview and architecture.12
lane mediation map into a report-only practice surface.

Two modes are intentionally separate:

- rehearsal: a known preview route can be carried by fixed operation handles and
  mediating forms.
- debugging: the observed state is still situated, unclear, blocked, or manually
  investigated, so it must not be forced into a fixed route too early.

Pure contract/report module only: no submit, poll, fetch, retry, reupload,
normalize, evidence movement, report cleanup, timeout enforcement, or token
spend.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Iterable, Mapping, Sequence

from .api_workflow_operations import (
    ApiWorkflowOperation,
    normalize_api_workflow_operation,
    operation_is_token_spending,
)
from .lane_mediation import (
    LaneMovementContract,
    Section3MediatingForm,
    lane_movement_contracts,
)
from .lanes import ConversionLane


API_LANE_PRACTICE_SCHEMA_VERSION = "section3.api_lane_practice.v1"


class ApiLanePracticeMode(StrEnum):
    """Practice surfaces for Architecture.13."""

    REHEARSAL = "rehearsal"
    DEBUGGING = "debugging"


class ApiLanePracticeConfidence(StrEnum):
    """How safely the row fits a repeatable movement pattern."""

    STABLE = "stable"
    PARTIAL = "partial"
    UNCLEAR = "unclear"
    CONTRADICTORY = "contradictory"


@dataclass(frozen=True)
class ApiLanePracticeClassification:
    """Internal classification used to build row/report surfaces."""

    practice_mode: ApiLanePracticeMode
    confidence: ApiLanePracticeConfidence
    failure_pattern_code: str = ""
    success_pattern_code: str = ""
    next_debugging_question: str = ""
    question_code: str = ""
    blocking_field: str = ""
    suggested_observation_surface: str = ""
    notes_code: str = ""


def _split_values(value: object) -> tuple[str, ...]:
    """Split compact report cell values without losing order."""
    out: list[str] = []
    seen: set[str] = set()
    for part in str(value or "").replace("|", ";").replace(",", ";").split(";"):
        text = part.strip()
        if text and text not in seen:
            seen.add(text)
            out.append(text)
    return tuple(out)


def _join_values(values: Iterable[object]) -> str:
    """Join compact report values after de-duping empty cells.

    Input cells may already be semicolon/pipe/comma compact fields, especially
    handle columns inherited from preview rows.
    """
    out: list[str] = []
    seen: set[str] = set()
    for value in values:
        for text in _split_values(value):
            if text and text not in seen:
                seen.add(text)
                out.append(text)
    return ";".join(out)


def _safe_text(row: Mapping[str, object], key: str, default: str = "") -> str:
    """Return a stripped row value."""
    return str(row.get(key, default) or "").strip()


def _lower(row: Mapping[str, object], key: str) -> str:
    return _safe_text(row, key).lower()


def _yes(row: Mapping[str, object], key: str) -> bool:
    return _lower(row, key) in {"yes", "y", "true", "1"}


def _nomenclature_gate_is_stable(value: object) -> bool:
    text = str(value or "").strip().lower()
    return text in {"", "none", "ok", "canonical", "accepted", "canonical_target_available"}


def _normalize_lane(value: object) -> ConversionLane:
    text = str(value or "api").strip().lower().replace("-", "_")
    aliases = {
        "api": ConversionLane.API_MANAGED,
        "api_managed": ConversionLane.API_MANAGED,
        "manual": ConversionLane.PLANNED_MANUAL,
        "planned_manual": ConversionLane.PLANNED_MANUAL,
        "external": ConversionLane.EXTERNAL_ADOPTION,
        "external_adoption": ConversionLane.EXTERNAL_ADOPTION,
        "orphan": ConversionLane.EXTERNAL_ADOPTION,
        "adoption": ConversionLane.EXTERNAL_ADOPTION,
    }
    return aliases.get(text, ConversionLane.API_MANAGED)


def _normalized_operations(value: object) -> tuple[ApiWorkflowOperation, ...]:
    """Return known operations from a compact report cell."""
    out: list[ApiWorkflowOperation] = []
    seen: set[ApiWorkflowOperation] = set()
    for item in _split_values(value):
        try:
            operation = normalize_api_workflow_operation(item)
        except Exception:
            continue
        if operation not in seen:
            seen.add(operation)
            out.append(operation)
    return tuple(out)


def _operation_texts_unknown_to_contract(value: object) -> tuple[str, ...]:
    """Return operation-like cells that are not known operation handles."""
    unknown: list[str] = []
    for item in _split_values(value):
        try:
            normalize_api_workflow_operation(item)
        except Exception:
            unknown.append(item)
    return tuple(unknown)


def _movement_contracts_for_operations(
    operations: Sequence[ApiWorkflowOperation],
    *,
    lane: ConversionLane = ConversionLane.API_MANAGED,
) -> tuple[LaneMovementContract, ...]:
    """Return movement contracts carried by operations for the given lane."""
    rows: list[LaneMovementContract] = []
    seen: set[str] = set()
    lane_contracts = lane_movement_contracts(lane)
    for operation in operations:
        for contract in lane_contracts:
            if operation in contract.operation_handles and contract.movement_id not in seen:
                seen.add(contract.movement_id)
                rows.append(contract)
    return tuple(rows)


def _movement_ids(contracts: Sequence[LaneMovementContract]) -> str:
    return _join_values(contract.movement_id for contract in contracts)


def _mediating_forms(contracts: Sequence[LaneMovementContract]) -> tuple[Section3MediatingForm, ...]:
    out: list[Section3MediatingForm] = []
    seen: set[Section3MediatingForm] = set()
    for contract in contracts:
        form = contract.stable_mediating_form
        if form not in seen:
            seen.add(form)
            out.append(form)
    return tuple(out)


def _forms_text(forms: Iterable[Section3MediatingForm | str]) -> str:
    values: list[str] = []
    for form in forms:
        values.append(form.value if isinstance(form, Section3MediatingForm) else str(form))
    return _join_values(values)


def _observed_state(row: Mapping[str, object]) -> str:
    parts = [
        ("return_status", _safe_text(row, "current_return_status")),
        ("api_state", _safe_text(row, "api_state")),
        ("artifact_state", _safe_text(row, "artifact_state")),
        ("coverage_state", _safe_text(row, "coverage_state")),
        ("normalization_state", _safe_text(row, "normalization_state")),
        ("gate", _safe_text(row, "automation_gate")),
        ("nomenclature_gate", _safe_text(row, "nomenclature_gate")),
    ]
    return ";".join(f"{key}={value}" for key, value in parts if value)


def _has_complete_coverage(row: Mapping[str, object]) -> bool:
    coverage = _lower(row, "coverage_state")
    current = _lower(row, "current_return_status")
    normalized = _lower(row, "normalization_state")
    return coverage in {"complete", "satisfied", "covered"} or current in {
        "return_complete",
        "complete",
        "normalized_complete",
    } or normalized in {"normalized", "complete"}


def _debug_question_for(row: Mapping[str, object], operations: Sequence[ApiWorkflowOperation]) -> tuple[str, str, str, str]:
    """Return question_code, question, blocking_field, observation surface."""
    preview_status = _lower(row, "preview_action_status")
    gate = _lower(row, "automation_gate")
    nomenclature_gate = _lower(row, "nomenclature_gate")
    workflow_option = _lower(row, "workflow_option")
    artifact = _lower(row, "artifact_state")
    coverage = _lower(row, "coverage_state")
    api_state = _lower(row, "api_state")
    unknown_ops = _operation_texts_unknown_to_contract(_safe_text(row, "operations"))

    if unknown_ops:
        return (
            "debug_unknown_operation_handle",
            "Which fixed operation handle should carry this observed action?",
            "operations",
            "api_workflow_operations.operation_contract_rows",
        )
    if _yes(row, "preview_mutation_allowed") or _yes(row, "preview_token_spend_allowed"):
        return (
            "debug_preview_boundary_violation",
            "Why did a preview/practice row expose mutation or token spend permission?",
            "preview_mutation_allowed",
            "preview profile and package boundary",
        )
    if not operations and not workflow_option:
        return (
            "debug_route_hidden_or_missing",
            "Which operation handle would carry this state after observation?",
            "operations",
            "section3_api_recovery_workflow_preview.csv",
        )
    if "token" in gate or any(operation_is_token_spending(op) for op in operations):
        return (
            "debug_token_confirmation_needed",
            "Which project token budget can carry retry/reupload, and is explicit spend approval present?",
            "automation_gate",
            "section3_api_token_registry.csv",
        )
    if workflow_option == "policy_missing" or "policy_missing" in preview_status or "policy_missing" in gate:
        return (
            "debug_recovery_policy_missing",
            "Is this missing return a retry, reupload, manual deposit, or orphan/adoption case?",
            "workflow_option",
            "coverage/task/evidence reports",
        )
    if nomenclature_gate and not _nomenclature_gate_is_stable(nomenclature_gate):
        return (
            "debug_nomenclature_identity",
            "Which canonical return/evidence identity should own the observed artifact?",
            "nomenclature_gate",
            "return_nomenclature_gate target rows",
        )
    if artifact in {"zip_invalid", "artifact_invalid", "invalid", "partial"}:
        return (
            "debug_bad_or_partial_artifact",
            "Is the observed artifact a bad download, a transport artifact, or a usable extracted return?",
            "artifact_state",
            "return acquisition record and zip audit",
        )
    if coverage in {"missing", "partial", "not_available", "unknown"}:
        return (
            "debug_coverage_evidence",
            "Which return/evidence surface can prove this chunk is satisfied?",
            "coverage_state",
            "section3_upload_coverage.csv",
        )
    if api_state in {"failed", "error"}:
        return (
            "debug_failed_api_task",
            "Does the failed API task require retry, repartition, reupload, or manual conversion?",
            "api_state",
            "section3_api_task_state.csv",
        )
    return (
        "debug_manual_investigation",
        "What situated observation is missing before this row can become rehearsal?",
        "observed_state",
        "folder/report/manual debugger notes",
    )


def _missing_forms_for(
    row: Mapping[str, object],
    operations: Sequence[ApiWorkflowOperation],
    movement_contracts: Sequence[LaneMovementContract],
    *,
    practice_mode: ApiLanePracticeMode,
) -> tuple[Section3MediatingForm, ...]:
    """Return mediating forms not yet present enough to rehearse safely."""
    present = set(_mediating_forms(movement_contracts))
    missing: list[Section3MediatingForm] = []
    seen: set[Section3MediatingForm] = set()

    def add(form: Section3MediatingForm) -> None:
        if form not in seen and form not in present:
            seen.add(form)
            missing.append(form)

    if not movement_contracts:
        add(Section3MediatingForm.OPERATION_HANDLE_SEQUENCE)

    gate = _lower(row, "automation_gate")
    preview_status = _lower(row, "preview_action_status")
    workflow_option = _lower(row, "workflow_option")
    nomenclature_gate = _lower(row, "nomenclature_gate")
    artifact = _lower(row, "artifact_state")
    coverage = _lower(row, "coverage_state")
    normalization = _lower(row, "normalization_state")

    if "token" in gate or any(operation_is_token_spending(op) for op in operations):
        add(Section3MediatingForm.TOKEN_BUDGET_RECORD)
    if "policy_missing" in {workflow_option, preview_status} or "policy_missing" in gate:
        add(Section3MediatingForm.OPERATION_HANDLE_SEQUENCE)
    if nomenclature_gate and not _nomenclature_gate_is_stable(nomenclature_gate):
        add(Section3MediatingForm.RETURN_NOMENCLATURE_GATE)
        if "alias" in nomenclature_gate or "adoption" in nomenclature_gate:
            add(Section3MediatingForm.ADOPTION_ALIAS_RECORD)
    if artifact in {"not_available", "missing", "zip_invalid", "artifact_invalid", "invalid", "partial"}:
        add(Section3MediatingForm.RETURN_ACQUISITION_RECORD)
    if normalization in {"not_started", "missing", "unknown", "partial"} and any(
        op == ApiWorkflowOperation.NORMALIZE_SELECTED for op in operations
    ):
        add(Section3MediatingForm.NORMALIZATION_CONTRACT)
    if coverage in {"missing", "partial", "not_available", "unknown"}:
        add(Section3MediatingForm.COVERAGE_PROOF_REPORT)
    if practice_mode == ApiLanePracticeMode.DEBUGGING and not missing:
        add(Section3MediatingForm.PROJECT_SCOPE_IDENTITY)
    return tuple(missing)


def _success_pattern_code(row: Mapping[str, object], practice_mode: ApiLanePracticeMode) -> str:
    workflow = _lower(row, "workflow_option")
    if _has_complete_coverage(row):
        return "success_coverage_already_satisfied"
    if practice_mode == ApiLanePracticeMode.REHEARSAL and workflow:
        return f"success_rehearsal_ready_{workflow}"
    if practice_mode == ApiLanePracticeMode.REHEARSAL:
        return "success_rehearsal_ready_known_operations"
    return ""


def _failure_pattern_code(row: Mapping[str, object], practice_mode: ApiLanePracticeMode) -> str:
    if practice_mode == ApiLanePracticeMode.REHEARSAL:
        return ""
    preview_status = _lower(row, "preview_action_status")
    gate = _lower(row, "automation_gate")
    nomenclature_gate = _lower(row, "nomenclature_gate")
    workflow = _lower(row, "workflow_option")
    artifact = _lower(row, "artifact_state")
    coverage = _lower(row, "coverage_state")
    api_state = _lower(row, "api_state")

    if _yes(row, "preview_mutation_allowed") or _yes(row, "preview_token_spend_allowed"):
        return "failure_preview_boundary_violation"
    if workflow == "policy_missing" or "policy_missing" in preview_status or "policy_missing" in gate:
        return "failure_policy_missing"
    if gate and gate not in {"none", "ok"}:
        return f"failure_blocked_by_{gate}"
    if nomenclature_gate and not _nomenclature_gate_is_stable(nomenclature_gate):
        return f"failure_nomenclature_gate_{nomenclature_gate}"
    if artifact in {"zip_invalid", "artifact_invalid", "invalid", "partial"}:
        return f"failure_artifact_{artifact}"
    if coverage in {"missing", "partial", "not_available", "unknown"}:
        return f"failure_coverage_{coverage}"
    if api_state in {"failed", "error"}:
        return f"failure_api_task_{api_state}"
    if not _safe_text(row, "operations"):
        return "failure_no_rehearsable_operation"
    return "failure_manual_debug_needed"


def _classify_preview_row(
    row: Mapping[str, object],
    operations: Sequence[ApiWorkflowOperation],
    movement_contracts: Sequence[LaneMovementContract],
) -> ApiLanePracticeClassification:
    """Classify a recovery preview row as rehearsal or debugging."""
    preview_status = _lower(row, "preview_action_status")
    gate = _lower(row, "automation_gate")
    workflow = _lower(row, "workflow_option")
    nomenclature_gate = _lower(row, "nomenclature_gate")
    profile_mode = _lower(row, "profile_mode")
    unknown_ops = _operation_texts_unknown_to_contract(_safe_text(row, "operations"))

    boundary_violation = _yes(row, "preview_mutation_allowed") or _yes(row, "preview_token_spend_allowed")
    stable_gate = gate in {"", "none", "ok"}
    stable_nomenclature = _nomenclature_gate_is_stable(nomenclature_gate)
    has_known_route = bool(operations and movement_contracts)
    is_safe_preview = preview_status == "eligible_dry_run_only"
    policy_missing = workflow == "policy_missing" or "policy_missing" in preview_status or "policy_missing" in gate

    if boundary_violation or unknown_ops:
        question = _debug_question_for(row, operations)
        return ApiLanePracticeClassification(
            ApiLanePracticeMode.DEBUGGING,
            ApiLanePracticeConfidence.CONTRADICTORY,
            failure_pattern_code=_failure_pattern_code(row, ApiLanePracticeMode.DEBUGGING),
            next_debugging_question=question[1],
            question_code=question[0],
            blocking_field=question[2],
            suggested_observation_surface=question[3],
            notes_code="debug_boundary_or_unknown_operation",
        )

    if has_known_route and is_safe_preview and stable_gate and stable_nomenclature and profile_mode != "observe_only":
        return ApiLanePracticeClassification(
            ApiLanePracticeMode.REHEARSAL,
            ApiLanePracticeConfidence.STABLE,
            success_pattern_code=_success_pattern_code(row, ApiLanePracticeMode.REHEARSAL),
            notes_code="rehearsal_known_route_report_only",
        )

    question = _debug_question_for(row, operations)
    if not has_known_route and not workflow:
        confidence = ApiLanePracticeConfidence.UNCLEAR
    elif policy_missing or not stable_gate or not stable_nomenclature or profile_mode == "observe_only":
        confidence = ApiLanePracticeConfidence.PARTIAL
    else:
        confidence = ApiLanePracticeConfidence.UNCLEAR

    return ApiLanePracticeClassification(
        ApiLanePracticeMode.DEBUGGING,
        confidence,
        failure_pattern_code=_failure_pattern_code(row, ApiLanePracticeMode.DEBUGGING),
        success_pattern_code=_success_pattern_code(row, ApiLanePracticeMode.DEBUGGING),
        next_debugging_question=question[1],
        question_code=question[0],
        blocking_field=question[2],
        suggested_observation_surface=question[3],
        notes_code="debug_situated_investigation_report_only",
    )


def _obstruction_context(
    row: Mapping[str, object],
    movement_contracts: Sequence[LaneMovementContract],
    classification: ApiLanePracticeClassification,
) -> str:
    parts: list[str] = []
    parts.extend(contract.obstruction_context for contract in movement_contracts)
    for key in ("reason_code", "legacy_reason_code", "notes"):
        value = _safe_text(row, key)
        if value:
            parts.append(f"{key}={value}")
    if classification.failure_pattern_code:
        parts.append(classification.failure_pattern_code)
    return " | ".join(dict.fromkeys(parts))


def _next_safe_action(
    row: Mapping[str, object],
    classification: ApiLanePracticeClassification,
    operations: Sequence[ApiWorkflowOperation],
) -> str:
    """Return a non-executing continuation hint."""
    if classification.practice_mode == ApiLanePracticeMode.REHEARSAL:
        primary = _safe_text(row, "primary_operation")
        if primary:
            return f"rehearse_report_only:{primary}"
        if operations:
            return f"rehearse_report_only:{operations[0].value}"
        return "rehearse_report_only:known_route"
    if classification.question_code:
        return f"debug_report_only:{classification.question_code}"
    return "debug_report_only:manual_investigation"


def build_api_lane_practice_row(
    preview_row: Mapping[str, object],
    *,
    practice_row_number: int = 1,
    state_source: str = "section3_api_recovery_workflow_preview.csv",
    pipeline_version: str = "",
    generated_at: str = "",
) -> dict[str, str]:
    """Build one report-only API lane practice row from a recovery preview row."""
    lane = _normalize_lane(_safe_text(preview_row, "lane") or "api")
    operations = _normalized_operations(_safe_text(preview_row, "operations"))
    movement_contracts = _movement_contracts_for_operations(operations, lane=lane)
    classification = _classify_preview_row(preview_row, operations, movement_contracts)
    present_forms = _mediating_forms(movement_contracts)
    missing_forms = _missing_forms_for(
        preview_row,
        operations,
        movement_contracts,
        practice_mode=classification.practice_mode,
    )
    handles = _join_values(
        [
            _safe_text(preview_row, "handles"),
            "S3-LH-037",
            "S3-LH-040",
            "S3-LH-041",
            "S3-LH-042",
            "S3-LH-043" if classification.practice_mode == ApiLanePracticeMode.DEBUGGING else "",
            "S3-LH-044" if classification.practice_mode == ApiLanePracticeMode.DEBUGGING else "",
        ]
    )
    return {
        "schema_version": API_LANE_PRACTICE_SCHEMA_VERSION,
        "pipeline_version": pipeline_version or _safe_text(preview_row, "pipeline_version"),
        "generated_at": generated_at or _safe_text(preview_row, "generated_at"),
        "practice_row_id": f"APILP{practice_row_number:05d}",
        "preview_row_id": _safe_text(preview_row, "preview_row_id"),
        "profile_name": _safe_text(preview_row, "profile_name"),
        "project_id": _safe_text(preview_row, "project_id"),
        "chunk_id": _safe_text(preview_row, "chunk_id"),
        "upload_index": _safe_text(preview_row, "upload_index"),
        "selector_hint": _safe_text(preview_row, "selector_hint"),
        "lane": lane.value,
        "practice_mode": classification.practice_mode.value,
        "confidence": classification.confidence.value,
        "workflow_option": _safe_text(preview_row, "workflow_option"),
        "operations": ";".join(op.value for op in operations),
        "primary_operation": _safe_text(preview_row, "primary_operation"),
        "movement_ids": _movement_ids(movement_contracts),
        "mediating_forms_present": _forms_text(present_forms),
        "mediating_forms_missing": _forms_text(missing_forms),
        "state_source": state_source,
        "observed_state": _observed_state(preview_row),
        "failure_pattern_code": classification.failure_pattern_code,
        "success_pattern_code": classification.success_pattern_code,
        "obstruction_context": _obstruction_context(preview_row, movement_contracts, classification),
        "next_safe_action": _next_safe_action(preview_row, classification, operations),
        "next_debugging_question": classification.next_debugging_question,
        "automation_gate": _safe_text(preview_row, "automation_gate"),
        "preview_action_status": _safe_text(preview_row, "preview_action_status"),
        "nomenclature_gate": _safe_text(preview_row, "nomenclature_gate"),
        "mutation_allowed": "no",
        "token_spend_allowed": "no",
        "manual_review_required": "yes" if classification.practice_mode == ApiLanePracticeMode.DEBUGGING else "no",
        "handles": handles,
        "notes_code": classification.notes_code,
    }


def build_api_lane_practice_rows(
    preview_rows: Sequence[Mapping[str, object]],
    *,
    state_source: str = "section3_api_recovery_workflow_preview.csv",
    pipeline_version: str = "",
    generated_at: str = "",
) -> list[dict[str, str]]:
    """Build report-only practice rows from recovery preview rows."""
    return [
        build_api_lane_practice_row(
            row,
            practice_row_number=index,
            state_source=state_source,
            pipeline_version=pipeline_version,
            generated_at=generated_at,
        )
        for index, row in enumerate(preview_rows, start=1)
    ]


def summarize_api_lane_practice_rows(
    rows: Sequence[Mapping[str, object]],
    *,
    pipeline_version: str = "",
    generated_at: str = "",
) -> list[dict[str, str]]:
    """Return compact grouped summary rows for API lane practice output."""
    groups: dict[tuple[str, str], int] = {}
    for row in rows:
        for field in (
            "practice_mode",
            "confidence",
            "workflow_option",
            "failure_pattern_code",
            "success_pattern_code",
            "preview_action_status",
            "automation_gate",
        ):
            value = str(row.get(field, "") or "").strip()
            if value:
                groups[(field, value)] = groups.get((field, value), 0) + 1
        for form in _split_values(row.get("mediating_forms_missing", "")):
            groups[("mediating_forms_missing", form)] = groups.get(("mediating_forms_missing", form), 0) + 1

    out: list[dict[str, str]] = []
    for (field, value), count in sorted(groups.items()):
        out.append(
            {
                "schema_version": API_LANE_PRACTICE_SCHEMA_VERSION,
                "pipeline_version": pipeline_version,
                "generated_at": generated_at,
                "summary_key": field,
                "summary_value": value,
                "row_count": str(count),
                "notes": "api_lane_practice_summary",
            }
        )
    return out


def build_api_lane_debug_question_rows(
    rows: Sequence[Mapping[str, object]],
    *,
    pipeline_version: str = "",
    generated_at: str = "",
) -> list[dict[str, str]]:
    """Return one debugging-question row for each practice row in debugging mode."""
    out: list[dict[str, str]] = []
    for row in rows:
        if str(row.get("practice_mode", "") or "") != ApiLanePracticeMode.DEBUGGING.value:
            continue
        question = str(row.get("next_debugging_question", "") or "").strip()
        if not question:
            question = "What situated observation is missing before this row can become rehearsal?"
        failure = str(row.get("failure_pattern_code", "") or "").strip()
        if failure:
            question_code = failure.removeprefix("failure_")
        else:
            question_code = "manual_debug_needed"
        blocking_field = "observed_state"
        suggested_surface = "folder/report/manual debugger notes"
        if "token" in question_code:
            blocking_field = "automation_gate"
            suggested_surface = "section3_api_token_registry.csv"
        elif "nomenclature" in question_code or "alias" in question_code:
            blocking_field = "nomenclature_gate"
            suggested_surface = "return_nomenclature_gate target rows"
        elif "coverage" in question_code:
            blocking_field = "coverage_state"
            suggested_surface = "section3_upload_coverage.csv"
        elif "artifact" in question_code:
            blocking_field = "artifact_state"
            suggested_surface = "return acquisition record and zip audit"
        elif "policy" in question_code:
            blocking_field = "workflow_option"
            suggested_surface = "coverage/task/evidence reports"
        elif "operation" in question_code:
            blocking_field = "operations"
            suggested_surface = "api_workflow_operations.operation_contract_rows"
        out.append(
            {
                "schema_version": API_LANE_PRACTICE_SCHEMA_VERSION,
                "pipeline_version": pipeline_version or str(row.get("pipeline_version", "") or ""),
                "generated_at": generated_at or str(row.get("generated_at", "") or ""),
                "practice_row_id": str(row.get("practice_row_id", "") or ""),
                "preview_row_id": str(row.get("preview_row_id", "") or ""),
                "project_id": str(row.get("project_id", "") or ""),
                "chunk_id": str(row.get("chunk_id", "") or ""),
                "question_code": question_code,
                "question": question,
                "blocking_field": blocking_field,
                "suggested_observation_surface": suggested_surface,
                "handles": _join_values([row.get("handles", ""), "S3-LH-043", "S3-LH-044"]),
            }
        )
    return out
