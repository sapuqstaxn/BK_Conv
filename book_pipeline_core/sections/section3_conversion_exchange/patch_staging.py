"""Section 3 append-only patch staging contracts.

Architecture.17 records user-assistant patch intentions without applying them.
Status overrides and manual return deposits remain separate patch families.  The
durable event ledger is append-only: abandoning a stage adds an event rather
than deleting or rewriting the original staged intention.

This module is pure.  Callers provide candidate rows, stage events, and current
source observations.  It derives current staging, validation, re-entry-preview,
and summary rows without changing project status, evidence, generated reports,
or API state.
"""

from __future__ import annotations

from enum import StrEnum
import hashlib
import json
from typing import Iterable, Mapping, Sequence


PATCH_STAGING_SCHEMA_VERSION = "section3.patch_staging.v1"


class PatchStageEventType(StrEnum):
    """Append-only events supported by Architecture.17."""

    STAGED = "staged"
    ABANDONED = "abandoned"


class PatchStageState(StrEnum):
    """Derived current state of a staged patch intention."""

    STAGED = "staged"
    ABANDONED = "abandoned"
    BLOCKED = "blocked"


class PatchStageValidationState(StrEnum):
    """Whether a stage remains coherent enough for future apply design review."""

    READY_FOR_FUTURE_APPLY_REVIEW = "ready_for_future_apply_review"
    ABANDONED = "abandoned"
    CANDIDATE_MISSING = "candidate_missing"
    CANDIDATE_CHANGED = "candidate_changed"
    SOURCE_MISSING = "source_missing"
    SOURCE_CHANGED = "source_changed"
    SOURCE_UNVERIFIABLE = "source_unverifiable"
    REQUIRED_FIELD_MISSING = "required_field_missing"
    UNSUPPORTED_PATCH_TYPE = "unsupported_patch_type"
    INVALID_ROLLBACK = "invalid_rollback"


STATUS_OVERRIDE_CANDIDATE = "status_override_candidate"
MANUAL_RETURN_DEPOSIT_CANDIDATE = "manual_return_deposit_candidate"
ELIGIBLE_PATCH_TYPES = {
    STATUS_OVERRIDE_CANDIDATE,
    MANUAL_RETURN_DEPOSIT_CANDIDATE,
}


def _safe_text(row: Mapping[str, object] | None, key: str, default: str = "") -> str:
    if not row:
        return default
    return str(row.get(key, default) or "").strip()


def _split_values(value: object) -> tuple[str, ...]:
    out: list[str] = []
    seen: set[str] = set()
    for part in str(value or "").replace("|", ";").replace(",", ";").split(";"):
        text = part.strip()
        if text and text not in seen:
            seen.add(text)
            out.append(text)
    return tuple(out)


def _join_values(values: Iterable[object]) -> str:
    out: list[str] = []
    seen: set[str] = set()
    for value in values:
        for text in _split_values(value):
            if text and text not in seen:
                seen.add(text)
                out.append(text)
    return ";".join(out)


def normalize_candidate_row(
    row: Mapping[str, object],
    *,
    candidate_source: str = "",
) -> dict[str, str]:
    """Return a stable candidate representation shared by both Arch.14 reports."""
    candidate_id = (
        _safe_text(row, "patch_candidate_id")
        or _safe_text(row, "deposit_candidate_id")
        or _safe_text(row, "candidate_id")
        or _safe_text(row, "conflict_id")
        or _safe_text(row, "cleanup_candidate_id")
    )
    patch_type = _safe_text(row, "patch_candidate_type") or _safe_text(row, "patch_type")
    source = candidate_source
    if not source:
        if _safe_text(row, "deposit_candidate_id"):
            source = "manual_return_deposit_candidates"
        elif _safe_text(row, "patch_candidate_id"):
            source = "patch_corridor_candidates"
        elif _safe_text(row, "conflict_id"):
            source = "report_conflict_register"
        elif _safe_text(row, "cleanup_candidate_id"):
            source = "cleanup_risk_candidates"
    if source == "manual_return_deposit_candidates" and not patch_type:
        patch_type = MANUAL_RETURN_DEPOSIT_CANDIDATE

    target_surface = (
        _safe_text(row, "target_report_or_form")
        or _safe_text(row, "expected_deposit_surface")
        or _safe_text(row, "target_surface")
        or _safe_text(row, "subject_path")
    )
    return {
        "candidate_source": source,
        "candidate_id": candidate_id,
        "project_id": _safe_text(row, "project_id"),
        "chunk_id": _safe_text(row, "chunk_id"),
        "upload_index": _safe_text(row, "upload_index"),
        "patch_type": patch_type,
        "target_surface": target_surface,
        "current_obstruction": (
            _safe_text(row, "current_obstruction")
            or _safe_text(row, "classification")
            or _safe_text(row, "conflict_basis")
        ),
        "proposed_reentry_chain": _safe_text(row, "proposed_reentry_chain"),
        "evidence_required": (
            _safe_text(row, "evidence_required")
            or _safe_text(row, "prerequisite_proof")
        ),
        "danger_level": _safe_text(row, "danger_level"),
        "current_observed_value": _safe_text(row, "current_observed_value"),
        "manual_confirmation_required": (
            _safe_text(row, "manual_confirmation_required") or "yes"
        ),
        "handles": _safe_text(row, "handles"),
    }


def candidate_fingerprint(row: Mapping[str, object]) -> str:
    """Fingerprint stable candidate meaning, excluding timestamps and row order."""
    normalized = normalize_candidate_row(
        row,
        candidate_source=_safe_text(row, "candidate_source"),
    )
    payload = {
        key: normalized[key]
        for key in (
            "candidate_source",
            "candidate_id",
            "project_id",
            "chunk_id",
            "upload_index",
            "patch_type",
            "target_surface",
            "current_obstruction",
            "proposed_reentry_chain",
            "evidence_required",
            "current_observed_value",
        )
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return f"sha256:{hashlib.sha256(encoded).hexdigest()}"


def build_candidate_index(
    patch_candidate_rows: Sequence[Mapping[str, object]] | None = None,
    manual_deposit_rows: Sequence[Mapping[str, object]] | None = None,
    report_conflict_rows: Sequence[Mapping[str, object]] | None = None,
    cleanup_candidate_rows: Sequence[Mapping[str, object]] | None = None,
) -> dict[str, dict[str, str]]:
    """Index current candidate rows, including unsupported types for clear blocking."""
    indexed: dict[str, dict[str, str]] = {}
    sources = (
        ("patch_corridor_candidates", patch_candidate_rows or ()),
        ("manual_return_deposit_candidates", manual_deposit_rows or ()),
        ("report_conflict_register", report_conflict_rows or ()),
        ("cleanup_risk_candidates", cleanup_candidate_rows or ()),
    )
    for source, rows in sources:
        for raw in rows:
            row = normalize_candidate_row(raw, candidate_source=source)
            candidate_id = row["candidate_id"]
            if candidate_id and candidate_id not in indexed:
                row["candidate_fingerprint"] = candidate_fingerprint(row)
                indexed[candidate_id] = row
    return indexed


def build_stage_event_row(
    candidate: Mapping[str, object],
    *,
    stage_id: str,
    event_id: str,
    recorded_at: str,
    pipeline_version: str = "",
    target_field: str = "",
    observed_value: str = "",
    proposed_value: str = "",
    rollback_value: str = "",
    source_reference_kind: str = "",
    source_reference: str = "",
    source_reference_hash: str = "",
    source_fingerprint: str = "",
    source_fingerprint_status: str = "",
    reason_code: str = "",
    reason_note: str = "",
    requested_by: str = "user_assistant",
    confirmation_state: str = "confirmed",
) -> dict[str, str]:
    """Build one staged-intention event.  It never represents an applied patch."""
    normalized = normalize_candidate_row(
        candidate,
        candidate_source=_safe_text(candidate, "candidate_source"),
    )
    patch_type = normalized["patch_type"]
    return {
        "schema_version": PATCH_STAGING_SCHEMA_VERSION,
        "pipeline_version": pipeline_version,
        "recorded_at": recorded_at,
        "stage_event_id": event_id,
        "stage_id": stage_id,
        "event_type": PatchStageEventType.STAGED.value,
        "project_id": normalized["project_id"],
        "candidate_source": normalized["candidate_source"],
        "candidate_id": normalized["candidate_id"],
        "candidate_fingerprint": (
            _safe_text(candidate, "candidate_fingerprint")
            or candidate_fingerprint(normalized)
        ),
        "patch_type": patch_type,
        "chunk_id": normalized["chunk_id"],
        "upload_index": normalized["upload_index"],
        "target_surface": normalized["target_surface"],
        "target_field": target_field,
        "observed_value": observed_value,
        "proposed_value": proposed_value,
        "rollback_value": rollback_value,
        "source_reference_kind": source_reference_kind,
        "source_reference": source_reference,
        "source_reference_hash": source_reference_hash,
        "source_fingerprint": source_fingerprint,
        "source_fingerprint_status": source_fingerprint_status,
        "reason_code": reason_code,
        "reason_note": reason_note,
        "requested_by": requested_by,
        "confirmation_state": confirmation_state,
        "previous_stage_state": "candidate",
        "resulting_stage_state": PatchStageState.STAGED.value,
        "ledger_write_allowed": "yes",
        "project_state_mutation_allowed": "no",
        "token_spend_allowed": "no",
        "apply_allowed": "no",
        "handles": _join_values([normalized["handles"], "S3-LH-061", "S3-LH-063"]),
        "notes_code": "staged_intention_only_no_status_or_file_mutation",
    }


def build_abandon_event_row(
    stage_row: Mapping[str, object],
    *,
    event_id: str,
    recorded_at: str,
    pipeline_version: str = "",
    reason_code: str = "",
    reason_note: str = "",
    requested_by: str = "user_assistant",
    confirmation_state: str = "confirmed",
) -> dict[str, str]:
    """Append abandonment without deleting or editing the staged event."""
    return {
        "schema_version": PATCH_STAGING_SCHEMA_VERSION,
        "pipeline_version": pipeline_version or _safe_text(stage_row, "pipeline_version"),
        "recorded_at": recorded_at,
        "stage_event_id": event_id,
        "stage_id": _safe_text(stage_row, "stage_id"),
        "event_type": PatchStageEventType.ABANDONED.value,
        "project_id": _safe_text(stage_row, "project_id"),
        "candidate_source": _safe_text(stage_row, "candidate_source"),
        "candidate_id": _safe_text(stage_row, "candidate_id"),
        "candidate_fingerprint": _safe_text(stage_row, "candidate_recorded_fingerprint"),
        "patch_type": _safe_text(stage_row, "patch_type"),
        "chunk_id": _safe_text(stage_row, "chunk_id"),
        "upload_index": _safe_text(stage_row, "upload_index"),
        "target_surface": _safe_text(stage_row, "target_surface"),
        "target_field": _safe_text(stage_row, "target_field"),
        "observed_value": _safe_text(stage_row, "observed_value"),
        "proposed_value": _safe_text(stage_row, "proposed_value"),
        "rollback_value": _safe_text(stage_row, "rollback_value"),
        "source_reference_kind": _safe_text(stage_row, "source_reference_kind"),
        "source_reference": _safe_text(stage_row, "source_reference"),
        "source_reference_hash": _safe_text(stage_row, "source_reference_hash"),
        "source_fingerprint": _safe_text(stage_row, "source_recorded_fingerprint"),
        "source_fingerprint_status": _safe_text(stage_row, "source_recorded_status"),
        "reason_code": reason_code,
        "reason_note": reason_note,
        "requested_by": requested_by,
        "confirmation_state": confirmation_state,
        "previous_stage_state": _safe_text(stage_row, "stage_state") or PatchStageState.STAGED.value,
        "resulting_stage_state": PatchStageState.ABANDONED.value,
        "ledger_write_allowed": "yes",
        "project_state_mutation_allowed": "no",
        "token_spend_allowed": "no",
        "apply_allowed": "no",
        "handles": _join_values([_safe_text(stage_row, "handles"), "S3-LH-062"]),
        "notes_code": "abandonment_appended_original_stage_retained",
    }


def _group_events(
    event_rows: Sequence[Mapping[str, object]],
) -> dict[str, list[Mapping[str, object]]]:
    grouped: dict[str, list[Mapping[str, object]]] = {}
    for row in event_rows:
        stage_id = _safe_text(row, "stage_id")
        if stage_id:
            grouped.setdefault(stage_id, []).append(row)
    return grouped


def _validate_stage(
    first: Mapping[str, object],
    last: Mapping[str, object],
    candidate: Mapping[str, object] | None,
    source_observation: Mapping[str, object] | None,
) -> tuple[PatchStageState, PatchStageValidationState, tuple[str, ...]]:
    event_type = _safe_text(last, "event_type")
    if event_type == PatchStageEventType.ABANDONED.value:
        return (
            PatchStageState.ABANDONED,
            PatchStageValidationState.ABANDONED,
            ("stage_abandoned_append_only",),
        )

    patch_type = _safe_text(first, "patch_type")
    if patch_type not in ELIGIBLE_PATCH_TYPES:
        return (
            PatchStageState.BLOCKED,
            PatchStageValidationState.UNSUPPORTED_PATCH_TYPE,
            ("patch_type_not_enabled_in_architecture17",),
        )

    if not candidate:
        return (
            PatchStageState.BLOCKED,
            PatchStageValidationState.CANDIDATE_MISSING,
            ("current_candidate_row_missing",),
        )
    recorded_candidate = _safe_text(first, "candidate_fingerprint")
    current_candidate = _safe_text(candidate, "candidate_fingerprint")
    if not recorded_candidate or recorded_candidate != current_candidate:
        return (
            PatchStageState.BLOCKED,
            PatchStageValidationState.CANDIDATE_CHANGED,
            ("candidate_snapshot_drift",),
        )

    if patch_type == STATUS_OVERRIDE_CANDIDATE:
        required = (
            _safe_text(first, "target_field"),
            _safe_text(first, "observed_value"),
            _safe_text(first, "proposed_value"),
            _safe_text(first, "rollback_value"),
            _safe_text(first, "reason_code"),
        )
        if not all(required):
            return (
                PatchStageState.BLOCKED,
                PatchStageValidationState.REQUIRED_FIELD_MISSING,
                ("status_override_fields_incomplete",),
            )
        if _safe_text(first, "rollback_value") != _safe_text(first, "observed_value"):
            return (
                PatchStageState.BLOCKED,
                PatchStageValidationState.INVALID_ROLLBACK,
                ("rollback_value_must_equal_observed_value",),
            )

    if patch_type == MANUAL_RETURN_DEPOSIT_CANDIDATE:
        if not _safe_text(first, "source_reference") or not _safe_text(first, "reason_code"):
            return (
                PatchStageState.BLOCKED,
                PatchStageValidationState.REQUIRED_FIELD_MISSING,
                ("manual_deposit_source_or_reason_missing",),
            )
        status = _safe_text(source_observation, "source_status")
        if status == "missing":
            return (
                PatchStageState.BLOCKED,
                PatchStageValidationState.SOURCE_MISSING,
                ("manual_deposit_source_missing",),
            )
        if status in {"fingerprint_error", "unavailable"}:
            return (
                PatchStageState.BLOCKED,
                PatchStageValidationState.SOURCE_UNVERIFIABLE,
                ("manual_deposit_source_unverifiable",),
            )
        recorded_source = _safe_text(first, "source_fingerprint")
        current_source = _safe_text(source_observation, "source_current_fingerprint")
        if recorded_source and current_source and recorded_source != current_source:
            return (
                PatchStageState.BLOCKED,
                PatchStageValidationState.SOURCE_CHANGED,
                ("manual_deposit_source_fingerprint_changed",),
            )
        if not current_source and status not in {
            "not_hashed_large_file",
            "not_hashed_large_directory",
        }:
            return (
                PatchStageState.BLOCKED,
                PatchStageValidationState.SOURCE_UNVERIFIABLE,
                ("manual_deposit_source_has_no_current_proof",),
            )

    return (
        PatchStageState.STAGED,
        PatchStageValidationState.READY_FOR_FUTURE_APPLY_REVIEW,
        ("stage_intent_current_but_apply_not_implemented",),
    )


def build_patch_staging_register_rows(
    event_rows: Sequence[Mapping[str, object]],
    *,
    candidate_index: Mapping[str, Mapping[str, object]] | None = None,
    source_observations: Mapping[str, Mapping[str, object]] | None = None,
    pipeline_version: str = "",
    generated_at: str = "",
) -> list[dict[str, str]]:
    """Derive one current row per stage from append-only events."""
    candidates = candidate_index or {}
    observations = source_observations or {}
    out: list[dict[str, str]] = []

    for stage_id, events in sorted(_group_events(event_rows).items()):
        first = events[0]
        last = events[-1]
        candidate = candidates.get(_safe_text(first, "candidate_id"))
        source_observation = observations.get(stage_id)
        stage_state, validation_state, blocking_codes = _validate_stage(
            first, last, candidate, source_observation
        )
        patch_type = _safe_text(first, "patch_type")
        if patch_type == STATUS_OVERRIDE_CANDIDATE:
            rollback_plan = (
                f"future_apply_must_restore:{_safe_text(first, 'target_field')}="
                f"{_safe_text(first, 'rollback_value')}"
            )
        elif patch_type == MANUAL_RETURN_DEPOSIT_CANDIDATE:
            rollback_plan = (
                "future_apply_must_remove_only_deposited_copy_and_refresh_reports;"
                "never_delete_source_artifact"
            )
        else:
            rollback_plan = "no_architecture17_apply_family"

        out.append({
            "schema_version": PATCH_STAGING_SCHEMA_VERSION,
            "pipeline_version": pipeline_version or _safe_text(first, "pipeline_version"),
            "generated_at": generated_at,
            "stage_id": stage_id,
            "project_id": _safe_text(first, "project_id"),
            "candidate_source": _safe_text(first, "candidate_source"),
            "candidate_id": _safe_text(first, "candidate_id"),
            "patch_type": patch_type,
            "chunk_id": _safe_text(first, "chunk_id"),
            "upload_index": _safe_text(first, "upload_index"),
            "stage_state": stage_state.value,
            "validation_state": validation_state.value,
            "blocking_codes": _join_values(blocking_codes),
            "candidate_recorded_fingerprint": _safe_text(first, "candidate_fingerprint"),
            "candidate_current_fingerprint": _safe_text(candidate, "candidate_fingerprint"),
            "source_validation_state": (
                _safe_text(source_observation, "source_status")
                if patch_type == MANUAL_RETURN_DEPOSIT_CANDIDATE
                else "not_applicable"
            ),
            "target_surface": _safe_text(first, "target_surface"),
            "target_field": _safe_text(first, "target_field"),
            "observed_value": _safe_text(first, "observed_value"),
            "proposed_value": _safe_text(first, "proposed_value"),
            "rollback_value": _safe_text(first, "rollback_value"),
            "source_reference_kind": _safe_text(first, "source_reference_kind"),
            "source_reference": _safe_text(first, "source_reference"),
            "source_reference_hash": _safe_text(first, "source_reference_hash"),
            "source_recorded_fingerprint": _safe_text(first, "source_fingerprint"),
            "source_recorded_status": _safe_text(first, "source_fingerprint_status"),
            "source_current_fingerprint": _safe_text(source_observation, "source_current_fingerprint"),
            "reason_code": _safe_text(first, "reason_code"),
            "reason_note": _safe_text(first, "reason_note"),
            "requested_by": _safe_text(first, "requested_by"),
            "staged_at": _safe_text(first, "recorded_at"),
            "last_event_at": _safe_text(last, "recorded_at"),
            "proposed_reentry_chain": _safe_text(candidate, "proposed_reentry_chain"),
            "rollback_plan": rollback_plan,
            "manual_confirmation_required": "yes",
            "ledger_write_allowed": "yes",
            "project_state_mutation_allowed": "no",
            "token_spend_allowed": "no",
            "apply_allowed": "no",
            "review_required": "yes",
            "handles": _join_values([
                _safe_text(first, "handles"),
                "S3-LH-061",
                "S3-LH-062",
                "S3-LH-063",
                "S3-LH-064",
            ]),
            "notes_code": (
                "stage_current_for_future_apply_design_review"
                if validation_state == PatchStageValidationState.READY_FOR_FUTURE_APPLY_REVIEW
                else "stage_blocked_or_abandoned_no_apply"
            ),
        })
    return out


def build_patch_stage_validation_rows(
    stage_rows: Sequence[Mapping[str, object]],
    *,
    pipeline_version: str = "",
    generated_at: str = "",
) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for index, row in enumerate(stage_rows, start=1):
        ready = (
            _safe_text(row, "validation_state")
            == PatchStageValidationState.READY_FOR_FUTURE_APPLY_REVIEW.value
        )
        next_step = (
            "review_future_narrow_apply_contract_without_execution"
            if ready
            else (
                "retain_history_no_further_action"
                if _safe_text(row, "stage_state") == PatchStageState.ABANDONED.value
                else "return_to_candidate_or_debugging_surface_and_restaged_if_needed"
            )
        )
        out.append({
            "schema_version": PATCH_STAGING_SCHEMA_VERSION,
            "pipeline_version": pipeline_version or _safe_text(row, "pipeline_version"),
            "generated_at": generated_at,
            "validation_id": f"PV{index:05d}",
            "stage_id": _safe_text(row, "stage_id"),
            "project_id": _safe_text(row, "project_id"),
            "candidate_id": _safe_text(row, "candidate_id"),
            "patch_type": _safe_text(row, "patch_type"),
            "chunk_id": _safe_text(row, "chunk_id"),
            "stage_state": _safe_text(row, "stage_state"),
            "validation_state": _safe_text(row, "validation_state"),
            "blocking_codes": _safe_text(row, "blocking_codes"),
            "candidate_snapshot_state": (
                "current"
                if _safe_text(row, "candidate_recorded_fingerprint")
                and _safe_text(row, "candidate_recorded_fingerprint")
                == _safe_text(row, "candidate_current_fingerprint")
                else "missing_or_changed"
            ),
            "source_snapshot_state": _safe_text(row, "source_validation_state"),
            "rollback_contract_state": (
                "recorded"
                if _safe_text(row, "rollback_plan")
                else "missing"
            ),
            "next_review_step": next_step,
            "rehearsal_feedback_target": (
                "section3_return_coverage_normalization_practice.csv"
            ),
            "logic_fix_feedback_target": (
                "tests_and_section3_patch_candidate_classification"
            ),
            "project_state_mutation_allowed": "no",
            "apply_allowed": "no",
            "handles": _join_values([_safe_text(row, "handles"), "S3-LH-064", "S3-LH-065"]),
            "notes_code": "validation_only_no_patch_apply",
        })
    return out


def build_patch_reentry_preview_rows(
    stage_rows: Sequence[Mapping[str, object]],
    *,
    pipeline_version: str = "",
    generated_at: str = "",
) -> list[dict[str, str]]:
    """Preview future re-entry families while keeping every apply gate closed."""
    out: list[dict[str, str]] = []
    for index, row in enumerate(stage_rows, start=1):
        patch_type = _safe_text(row, "patch_type")
        if patch_type == STATUS_OVERRIDE_CANDIDATE:
            apply_family = "future_status_override_apply_not_implemented"
            preconditions = (
                "candidate_current;observed_value_rechecked;target_state_validated;"
                "rollback_value_recorded;explicit_apply_confirmation"
            )
        elif patch_type == MANUAL_RETURN_DEPOSIT_CANDIDATE:
            apply_family = "future_manual_return_deposit_apply_not_implemented"
            preconditions = (
                "candidate_current;source_unchanged;registered_chunk_identity_current;"
                "nomenclature_gate_passed;destination_collision_checked;"
                "rollback_copy_plan_recorded;explicit_apply_confirmation"
            )
        else:
            apply_family = "unsupported_apply_family"
            preconditions = "return_to_debugging_and_classification"
        out.append({
            "schema_version": PATCH_STAGING_SCHEMA_VERSION,
            "pipeline_version": pipeline_version or _safe_text(row, "pipeline_version"),
            "generated_at": generated_at,
            "reentry_preview_id": f"PR{index:05d}",
            "stage_id": _safe_text(row, "stage_id"),
            "project_id": _safe_text(row, "project_id"),
            "candidate_id": _safe_text(row, "candidate_id"),
            "patch_type": patch_type,
            "chunk_id": _safe_text(row, "chunk_id"),
            "stage_state": _safe_text(row, "stage_state"),
            "validation_state": _safe_text(row, "validation_state"),
            "future_apply_family": apply_family,
            "future_apply_command": "not_implemented",
            "preconditions": preconditions,
            "proposed_reentry_chain": _safe_text(row, "proposed_reentry_chain"),
            "rollback_plan": _safe_text(row, "rollback_plan"),
            "manual_confirmation_required": "yes",
            "project_state_mutation_allowed": "no",
            "token_spend_allowed": "no",
            "apply_allowed": "no",
            "handles": _join_values([_safe_text(row, "handles"), "S3-LH-061", "S3-LH-063"]),
            "notes_code": "preview_only_future_apply_family_not_implemented",
        })
    return out


def summarize_patch_staging_rows(
    stage_rows: Sequence[Mapping[str, object]],
    *,
    pipeline_version: str = "",
    generated_at: str = "",
) -> list[dict[str, str]]:
    counts: dict[str, int] = {
        "stage_total": len(stage_rows),
        "stage_staged": 0,
        "stage_abandoned": 0,
        "stage_blocked": 0,
        "status_override_stage": 0,
        "manual_return_deposit_stage": 0,
        "ready_for_future_apply_review": 0,
        "apply_allowed": 0,
    }
    for row in stage_rows:
        state = _safe_text(row, "stage_state")
        patch_type = _safe_text(row, "patch_type")
        validation = _safe_text(row, "validation_state")
        if state == PatchStageState.STAGED.value:
            counts["stage_staged"] += 1
        elif state == PatchStageState.ABANDONED.value:
            counts["stage_abandoned"] += 1
        else:
            counts["stage_blocked"] += 1
        if patch_type == STATUS_OVERRIDE_CANDIDATE:
            counts["status_override_stage"] += 1
        elif patch_type == MANUAL_RETURN_DEPOSIT_CANDIDATE:
            counts["manual_return_deposit_stage"] += 1
        if validation == PatchStageValidationState.READY_FOR_FUTURE_APPLY_REVIEW.value:
            counts["ready_for_future_apply_review"] += 1
        if _safe_text(row, "apply_allowed") == "yes":
            counts["apply_allowed"] += 1

    return [
        {
            "schema_version": PATCH_STAGING_SCHEMA_VERSION,
            "pipeline_version": pipeline_version,
            "generated_at": generated_at,
            "summary_key": key,
            "summary_value": str(value),
            "row_count": str(len(stage_rows)),
            "notes": (
                "append_only_ledger_stage_intentions_no_project_state_apply"
            ),
        }
        for key, value in counts.items()
    ]


def build_patch_staging_report_set(
    event_rows: Sequence[Mapping[str, object]],
    *,
    patch_candidate_rows: Sequence[Mapping[str, object]] | None = None,
    manual_deposit_rows: Sequence[Mapping[str, object]] | None = None,
    report_conflict_rows: Sequence[Mapping[str, object]] | None = None,
    cleanup_candidate_rows: Sequence[Mapping[str, object]] | None = None,
    source_observations: Mapping[str, Mapping[str, object]] | None = None,
    pipeline_version: str = "",
    generated_at: str = "",
) -> dict[str, list[dict[str, str]]]:
    candidates = build_candidate_index(
        patch_candidate_rows,
        manual_deposit_rows,
        report_conflict_rows,
        cleanup_candidate_rows,
    )
    stages = build_patch_staging_register_rows(
        event_rows,
        candidate_index=candidates,
        source_observations=source_observations,
        pipeline_version=pipeline_version,
        generated_at=generated_at,
    )
    return {
        "staging_register": stages,
        "validation": build_patch_stage_validation_rows(
            stages,
            pipeline_version=pipeline_version,
            generated_at=generated_at,
        ),
        "reentry_preview": build_patch_reentry_preview_rows(
            stages,
            pipeline_version=pipeline_version,
            generated_at=generated_at,
        ),
        "summary": summarize_patch_staging_rows(
            stages,
            pipeline_version=pipeline_version,
            generated_at=generated_at,
        ),
    }
