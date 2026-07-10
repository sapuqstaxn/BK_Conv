"""Section 3 return stewardship and patch-corridor reports.

Architecture.14 sits after API lane practice and before any apply command.  It
classifies registered Section 3 return states into report-only stewardship
surfaces and exposes candidate patch corridors for user-assistant interventions.

Patch corridors are deliberately non-mutating: they do not change chunk status,
move/deposit files, edit generated reports, clean evidence, adopt orphans, or
spend API tokens.  A candidate row only records the obstruction, evidence needed,
and the chain that a later explicit/staged patch could re-enter.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Iterable, Mapping, Sequence


RETURN_STEWARDSHIP_SCHEMA_VERSION = "section3.return_stewardship.v1"


class ReturnStewardshipSurface(StrEnum):
    """Stable surfaces that carry post-upload return work."""

    RETURN_COVERAGE = "return_coverage"
    NORMALIZATION_BOUNDARY = "normalization_boundary"
    MANUAL_RETURN_DEPOSIT = "manual_return_deposit"
    STATUS_PATCH_CORRIDOR = "status_patch_corridor"
    EVIDENCE_STEWARDSHIP = "evidence_stewardship"
    OLD_REPORT_STEWARDSHIP = "old_report_stewardship"
    REGISTERED_QUEUE_RECOVERY = "registered_queue_recovery"
    EXTERNAL_ORPHAN_ADOPTION_DEFERRED = "external_orphan_adoption_deferred"


class PatchCandidateType(StrEnum):
    """Report-only candidate types for the Arch.14 patch corridor."""

    STATUS_OVERRIDE_CANDIDATE = "status_override_candidate"
    MANUAL_RETURN_DEPOSIT_CANDIDATE = "manual_return_deposit_candidate"
    COVERAGE_PROOF_REVIEW_CANDIDATE = "coverage_proof_review_candidate"
    NORMALIZATION_RETRY_CANDIDATE = "normalization_retry_candidate"
    REPORT_CONFLICT_REVIEW_CANDIDATE = "report_conflict_review_candidate"
    EVIDENCE_DUPLICATE_REVIEW_CANDIDATE = "evidence_duplicate_review_candidate"
    EXTERNAL_ORPHAN_ADOPTION_DEFERRED = "external_orphan_adoption_deferred"


class PatchCorridorState(StrEnum):
    """Patch-corridor lifecycle states.  Arch.14 only emits observed/candidate."""

    OBSERVED = "observed"
    CANDIDATE = "candidate"
    STAGED = "staged"
    APPLIED = "applied"
    VERIFIED = "verified"
    PROMOTED_TO_LOGIC_FIX = "promoted_to_logic_fix"
    ABANDONED = "abandoned"


def _safe_text(row: Mapping[str, object], key: str, default: str = "") -> str:
    return str(row.get(key, default) or "").strip()


def _lower(row: Mapping[str, object], key: str) -> str:
    return _safe_text(row, key).lower()


def _as_int(value: object, default: int = 0) -> int:
    try:
        text = str(value or "").strip()
        if not text:
            return default
        return int(float(text))
    except (TypeError, ValueError):
        return default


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


def _index_by_chunk(rows: Sequence[Mapping[str, object]]) -> dict[str, Mapping[str, object]]:
    indexed: dict[str, Mapping[str, object]] = {}
    for row in rows:
        chunk_id = _safe_text(row, "chunk_id")
        if chunk_id and chunk_id not in indexed:
            indexed[chunk_id] = row
    return indexed


def _index_queue_by_chunk(rows: Sequence[Mapping[str, object]]) -> dict[str, Mapping[str, object]]:
    indexed: dict[str, Mapping[str, object]] = {}
    for row in rows:
        chunk_id = _safe_text(row, "chunk_id")
        if not chunk_id:
            continue
        existing = indexed.get(chunk_id)
        if existing is None:
            indexed[chunk_id] = row
            continue
        # Prefer a row with a concrete recommended command/action.
        if not _safe_text(existing, "recommended_command") and _safe_text(row, "recommended_command"):
            indexed[chunk_id] = row
    return indexed


def _index_practice_by_chunk(rows: Sequence[Mapping[str, object]]) -> dict[str, Mapping[str, object]]:
    indexed: dict[str, Mapping[str, object]] = {}
    for row in rows:
        chunk_id = _safe_text(row, "chunk_id")
        if not chunk_id:
            continue
        existing = indexed.get(chunk_id)
        if existing is None:
            indexed[chunk_id] = row
            continue
        # Debugging rows carry patch learning signal, so keep them over rehearsal.
        if _safe_text(row, "practice_mode") == "debugging" and _safe_text(existing, "practice_mode") != "debugging":
            indexed[chunk_id] = row
    return indexed


def _registered_status(current_return_status: str) -> str:
    current = current_return_status.lower()
    if current in {"missing", "missing_return_and_upload_pdf"}:
        return "registered_missing_return"
    if current in {"failed", "api_failed"}:
        return "registered_failed_return"
    if current in {"running", "submitted", "processing"}:
        return "registered_waiting_return"
    if current in {"return_transport_only", "api_zip_ready"}:
        return "registered_transport_return"
    if current in {"return_partial_api_artifact", "partial_json_only"} or current.startswith("partial"):
        return "registered_partial_return"
    if current in {"return_available", "adopted_partial"}:
        return "registered_return_available"
    if current in {"adopted_complete", "return_complete", "complete"}:
        return "registered_return_complete"
    if not current:
        return "registered_status_unknown"
    return f"registered_{current}"


def _coverage_boundary(row: Mapping[str, object], object_row: Mapping[str, object] | None = None) -> tuple[str, str]:
    current = _lower(row, "current_return_status")
    upload_pdf = _lower(row, "upload_pdf_status")
    retry = _lower(row, "retry_status")
    return_shape = _lower(row, "return_shape")
    normalized = _lower(row, "normalized_status")
    evidence = _lower(row, "evidence_status")
    object_row = object_row or {}
    completeness = _lower(object_row, "return_completeness")

    if current == "adopted_complete" or (normalized.startswith("normalized") and evidence == "available"):
        return "coverage_proven", "registered return is normalized with evidence"
    if normalized.startswith("normalized"):
        return "coverage_probable_evidence_missing", "normalized output exists but evidence package is incomplete"
    if current == "return_available" or return_shape in {"full_evidence", "api_zip_ready"}:
        return "coverage_pending_normalization", "return artifact exists but normalized proof is not complete"
    if current == "return_transport_only":
        return "coverage_blocked_by_transport_return", "API transport artifact exists but fetch/extract/validation is not complete"
    if current == "return_partial_api_artifact" or current.startswith("partial") or return_shape == "json_only" or completeness == "partial":
        return "coverage_blocked_by_partial_return", "only partial return evidence is visible"
    if current == "missing":
        return "coverage_blocked_by_missing_return", "registered chunk has no usable return artifact"
    if current == "missing_return_and_upload_pdf" or upload_pdf == "missing":
        return "coverage_blocked_by_missing_return_and_upload_pdf", "registered chunk lacks both return and retryable upload PDF"
    if current == "failed" or "failed" in retry:
        return "coverage_blocked_by_failed_return", "registered return path records failed API/manual work"
    if current == "running":
        return "coverage_waiting_on_api_or_manual_return", "registered return is still in a waiting state"
    return "coverage_unclassified", "registered return state needs manual interpretation"


def _normalization_boundary(row: Mapping[str, object]) -> str:
    current = _lower(row, "current_return_status")
    normalized = _lower(row, "normalized_status")
    api_required = _lower(row, "api_zip_required_files_status")
    if normalized.startswith("normalized"):
        return "normalization_complete"
    if current in {"return_available", "adopted_partial"}:
        return "normalization_candidate_registered_return"
    if current == "return_transport_only":
        return "normalization_blocked_by_transport_fetch_or_validation"
    if current == "return_partial_api_artifact" or current.startswith("partial") or api_required in {"missing", "partial", "invalid"}:
        return "normalization_blocked_by_partial_artifact"
    if current in {"missing", "missing_return_and_upload_pdf", "failed", "running"}:
        return "normalization_blocked_by_return_state"
    return "normalization_not_classified"


def _evidence_boundary(row: Mapping[str, object], object_row: Mapping[str, object] | None = None) -> str:
    evidence = _lower(row, "evidence_status")
    normalized = _lower(row, "normalized_status")
    object_row = object_row or {}
    selected_count = _as_int(object_row.get("selected_observation_count", 0))
    if evidence == "available":
        return "evidence_available"
    if normalized.startswith("normalized"):
        return "evidence_missing_after_normalization"
    if selected_count > 1:
        return "evidence_multiple_observations_review"
    if selected_count == 1:
        return "evidence_single_observation_pending_stewardship"
    return "evidence_not_available"


def _old_report_boundary(
    row: Mapping[str, object],
    practice_row: Mapping[str, object] | None = None,
) -> str:
    exception_count = _as_int(row.get("exception_count", 0))
    practice_row = practice_row or {}
    practice_failure = _safe_text(practice_row, "failure_pattern_code")
    practice_mode = _safe_text(practice_row, "practice_mode")
    if exception_count:
        return "old_report_has_open_exception_review_only"
    current = _lower(row, "current_return_status")
    attention_states = {
        "missing",
        "missing_return_and_upload_pdf",
        "failed",
        "running",
        "return_transport_only",
        "return_partial_api_artifact",
        "partial_json_only",
    }
    if practice_mode == "debugging" and practice_failure and current not in attention_states:
        return "old_report_conflict_or_gap_review_only"
    return "historical_reports_read_only_do_not_edit_in_place"


def _surface_for(
    row: Mapping[str, object],
    *,
    coverage_boundary: str,
    normalization_boundary: str,
    evidence_boundary: str,
    old_report_boundary: str,
) -> ReturnStewardshipSurface:
    current = _lower(row, "current_return_status")
    recommended = _lower(row, "recommended_action")
    if old_report_boundary in {"old_report_has_open_exception_review_only", "old_report_conflict_or_gap_review_only"}:
        return ReturnStewardshipSurface.OLD_REPORT_STEWARDSHIP
    if current in {"missing", "missing_return_and_upload_pdf"}:
        return ReturnStewardshipSurface.MANUAL_RETURN_DEPOSIT
    if current in {"failed", "running"} or recommended.startswith("api_") or recommended in {"fetch_api_result", "wait_for_api"}:
        return ReturnStewardshipSurface.REGISTERED_QUEUE_RECOVERY
    if normalization_boundary.startswith("normalization_") and normalization_boundary != "normalization_complete":
        return ReturnStewardshipSurface.NORMALIZATION_BOUNDARY
    if evidence_boundary != "evidence_available" and "evidence" in evidence_boundary:
        return ReturnStewardshipSurface.EVIDENCE_STEWARDSHIP
    if coverage_boundary != "coverage_proven":
        return ReturnStewardshipSurface.RETURN_COVERAGE
    return ReturnStewardshipSurface.RETURN_COVERAGE


def _patch_candidate_type(
    row: Mapping[str, object],
    *,
    coverage_boundary: str,
    normalization_boundary: str,
    evidence_boundary: str,
    old_report_boundary: str,
    practice_row: Mapping[str, object] | None = None,
) -> str:
    current = _lower(row, "current_return_status")
    recommended = _lower(row, "recommended_action")
    retry = _lower(row, "retry_status")
    practice_row = practice_row or {}
    practice_failure = _safe_text(practice_row, "failure_pattern_code")

    if old_report_boundary in {"old_report_has_open_exception_review_only", "old_report_conflict_or_gap_review_only"}:
        return PatchCandidateType.REPORT_CONFLICT_REVIEW_CANDIDATE.value
    if evidence_boundary in {"evidence_missing_after_normalization", "evidence_multiple_observations_review"}:
        return PatchCandidateType.EVIDENCE_DUPLICATE_REVIEW_CANDIDATE.value
    if current in {"missing", "missing_return_and_upload_pdf"}:
        return PatchCandidateType.MANUAL_RETURN_DEPOSIT_CANDIDATE.value
    if current == "failed" or "failed" in retry or recommended == "api_retry_failed":
        return PatchCandidateType.STATUS_OVERRIDE_CANDIDATE.value
    if current == "running" or recommended == "wait_for_api":
        return PatchCandidateType.STATUS_OVERRIDE_CANDIDATE.value
    if current == "return_transport_only" or recommended in {"fetch_api_result", "api_refetch_artifact"}:
        return PatchCandidateType.NORMALIZATION_RETRY_CANDIDATE.value
    if "partial" in current or "partial" in coverage_boundary:
        return PatchCandidateType.COVERAGE_PROOF_REVIEW_CANDIDATE.value
    if normalization_boundary in {
        "normalization_candidate_registered_return",
        "normalization_blocked_by_transport_fetch_or_validation",
        "normalization_blocked_by_partial_artifact",
    }:
        return PatchCandidateType.NORMALIZATION_RETRY_CANDIDATE.value
    if practice_failure:
        return PatchCandidateType.REPORT_CONFLICT_REVIEW_CANDIDATE.value
    return ""


def _danger_level(candidate_type: str) -> str:
    if candidate_type in {
        PatchCandidateType.EXTERNAL_ORPHAN_ADOPTION_DEFERRED.value,
    }:
        return "deferred"
    if candidate_type in {
        PatchCandidateType.EVIDENCE_DUPLICATE_REVIEW_CANDIDATE.value,
        PatchCandidateType.REPORT_CONFLICT_REVIEW_CANDIDATE.value,
    }:
        return "high"
    if candidate_type in {
        PatchCandidateType.STATUS_OVERRIDE_CANDIDATE.value,
        PatchCandidateType.MANUAL_RETURN_DEPOSIT_CANDIDATE.value,
    }:
        return "medium"
    if candidate_type:
        return "low"
    return "none"


def _target_report_or_form(candidate_type: str) -> str:
    return {
        PatchCandidateType.STATUS_OVERRIDE_CANDIDATE.value: "patch_override_ledger",
        PatchCandidateType.MANUAL_RETURN_DEPOSIT_CANDIDATE.value: "manual_return_deposit_ledger",
        PatchCandidateType.COVERAGE_PROOF_REVIEW_CANDIDATE.value: "coverage_proof_report",
        PatchCandidateType.NORMALIZATION_RETRY_CANDIDATE.value: "normalization_contract",
        PatchCandidateType.REPORT_CONFLICT_REVIEW_CANDIDATE.value: "old_report_stewardship_register",
        PatchCandidateType.EVIDENCE_DUPLICATE_REVIEW_CANDIDATE.value: "evidence_stewardship_register",
        PatchCandidateType.EXTERNAL_ORPHAN_ADOPTION_DEFERRED.value: "external_orphan_adoption_register",
    }.get(candidate_type, "")


def _proposed_reentry_chain(row: Mapping[str, object], candidate_type: str) -> str:
    action = _safe_text(row, "recommended_action")
    if candidate_type == PatchCandidateType.MANUAL_RETURN_DEPOSIT_CANDIDATE.value:
        return "manual_deposit_then_refresh_return_status_then_api_lane_practice"
    if candidate_type == PatchCandidateType.STATUS_OVERRIDE_CANDIDATE.value:
        if action and action != "none":
            return f"stage_status_override_then_reenter_existing_chain:{action}"
        return "stage_status_override_then_refresh_recovery_preview_then_api_lane_practice"
    if action and action != "none":
        return f"reenter_existing_chain:{action}"
    if candidate_type == PatchCandidateType.NORMALIZATION_RETRY_CANDIDATE.value:
        return "validate_registered_return_then_normalization_practice"
    if candidate_type == PatchCandidateType.COVERAGE_PROOF_REVIEW_CANDIDATE.value:
        return "inspect_return_evidence_then_refresh_coverage_report"
    if candidate_type == PatchCandidateType.REPORT_CONFLICT_REVIEW_CANDIDATE.value:
        return "record_report_override_then_regenerate_reports_without_editing_old_report"
    if candidate_type == PatchCandidateType.EVIDENCE_DUPLICATE_REVIEW_CANDIDATE.value:
        return "record_evidence_review_then_wait_for_cleanup_preview"
    return "observe_only_no_reentry"


def _evidence_required(candidate_type: str) -> str:
    return {
        PatchCandidateType.STATUS_OVERRIDE_CANDIDATE.value:
            "old status row; reversible override reason; operator confirmation; target re-entry chain",
        PatchCandidateType.MANUAL_RETURN_DEPOSIT_CANDIDATE.value:
            "registered chunk id; canonical/legacy return artifact; source note; no generated report edit",
        PatchCandidateType.COVERAGE_PROOF_REVIEW_CANDIDATE.value:
            "return object row; full.md/json evidence or normalized output; coverage explanation",
        PatchCandidateType.NORMALIZATION_RETRY_CANDIDATE.value:
            "valid return artifact; accepted nomenclature gate; normalization contract",
        PatchCandidateType.REPORT_CONFLICT_REVIEW_CANDIDATE.value:
            "old report path/row id; newer generated report path; override note; no in-place edit",
        PatchCandidateType.EVIDENCE_DUPLICATE_REVIEW_CANDIDATE.value:
            "candidate evidence paths; digest/size comparison; active evidence decision",
        PatchCandidateType.EXTERNAL_ORPHAN_ADOPTION_DEFERRED.value:
            "project identity; canonical chunk registration; adoption alias; report registration plan",
    }.get(candidate_type, "")


def _practice_linkage(practice_row: Mapping[str, object] | None) -> tuple[str, str, str, str]:
    if not practice_row:
        return "", "", "", ""
    return (
        _safe_text(practice_row, "practice_row_id"),
        _safe_text(practice_row, "practice_mode"),
        _safe_text(practice_row, "confidence"),
        _join_values([
            _safe_text(practice_row, "failure_pattern_code"),
            _safe_text(practice_row, "success_pattern_code"),
        ]),
    )


def build_return_stewardship_rows(
    coverage_rows: Sequence[Mapping[str, object]],
    *,
    object_rows: Sequence[Mapping[str, object]] | None = None,
    queue_rows: Sequence[Mapping[str, object]] | None = None,
    practice_rows: Sequence[Mapping[str, object]] | None = None,
    project_id: str = "",
    pipeline_version: str = "",
    generated_at: str = "",
) -> list[dict[str, str]]:
    """Build one report-only stewardship row per registered coverage row."""
    object_by_chunk = _index_by_chunk(object_rows or [])
    queue_by_chunk = _index_queue_by_chunk(queue_rows or [])
    practice_by_chunk = _index_practice_by_chunk(practice_rows or [])
    out: list[dict[str, str]] = []

    for index, row in enumerate(coverage_rows, start=1):
        chunk_id = _safe_text(row, "chunk_id")
        object_row = object_by_chunk.get(chunk_id, {})
        queue_row = queue_by_chunk.get(chunk_id, {})
        practice_row = practice_by_chunk.get(chunk_id, {})
        coverage_boundary, coverage_note = _coverage_boundary(row, object_row)
        normalization_boundary = _normalization_boundary(row)
        evidence_boundary = _evidence_boundary(row, object_row)
        old_report_boundary = _old_report_boundary(row, practice_row)
        surface = _surface_for(
            row,
            coverage_boundary=coverage_boundary,
            normalization_boundary=normalization_boundary,
            evidence_boundary=evidence_boundary,
            old_report_boundary=old_report_boundary,
        )
        candidate_type = _patch_candidate_type(
            row,
            coverage_boundary=coverage_boundary,
            normalization_boundary=normalization_boundary,
            evidence_boundary=evidence_boundary,
            old_report_boundary=old_report_boundary,
            practice_row=practice_row,
        )
        corridor_state = PatchCorridorState.CANDIDATE.value if candidate_type else PatchCorridorState.OBSERVED.value
        practice_id, practice_mode, practice_confidence, practice_pattern = _practice_linkage(practice_row)
        handles = _join_values([
            _safe_text(practice_row, "handles"),
            "S3-LH-046",
            "S3-LH-047" if candidate_type else "",
            "S3-LH-048" if surface == ReturnStewardshipSurface.MANUAL_RETURN_DEPOSIT else "",
            "S3-LH-049" if surface == ReturnStewardshipSurface.OLD_REPORT_STEWARDSHIP else "",
            "S3-LH-050",
        ])
        notes = "patch_corridor_candidate_report_only" if candidate_type else "stewardship_observed_report_only"
        if queue_row:
            notes = _join_values([notes, f"queue_action={_safe_text(queue_row, 'notes_code') or _safe_text(queue_row, 'reason_code')}"])
        out.append({
            "schema_version": RETURN_STEWARDSHIP_SCHEMA_VERSION,
            "pipeline_version": pipeline_version or _safe_text(row, "pipeline_version"),
            "generated_at": generated_at or _safe_text(row, "generated_at"),
            "stewardship_row_id": f"RS{index:05d}",
            "project_id": project_id or _safe_text(row, "project_id"),
            "chunk_id": chunk_id,
            "upload_index": _safe_text(row, "upload_index"),
            "lane": "api",
            "registered_scope": "registered_upload_queue_chunk",
            "registered_status": _registered_status(_safe_text(row, "current_return_status")),
            "current_return_status": _safe_text(row, "current_return_status"),
            "upload_pdf_status": _safe_text(row, "upload_pdf_status"),
            "return_shape": _safe_text(row, "return_shape"),
            "normalized_status": _safe_text(row, "normalized_status"),
            "evidence_status": _safe_text(row, "evidence_status"),
            "recommended_action": _safe_text(row, "recommended_action"),
            "retry_status": _safe_text(row, "retry_status"),
            "retry_reason_code": _safe_text(row, "retry_reason_code"),
            "stewardship_surface": surface.value,
            "coverage_boundary": coverage_boundary,
            "coverage_note": coverage_note,
            "normalization_boundary": normalization_boundary,
            "evidence_boundary": evidence_boundary,
            "old_report_boundary": old_report_boundary,
            "practice_row_id": practice_id,
            "practice_mode": practice_mode,
            "practice_confidence": practice_confidence,
            "practice_pattern_code": practice_pattern,
            "patch_corridor_state": corridor_state,
            "patch_candidate_type": candidate_type,
            "target_report_or_form": _target_report_or_form(candidate_type),
            "proposed_reentry_chain": _proposed_reentry_chain(row, candidate_type),
            "evidence_required": _evidence_required(candidate_type),
            "danger_level": _danger_level(candidate_type),
            "manual_confirmation_required": "yes" if candidate_type else "no",
            "mutation_allowed": "no",
            "token_spend_allowed": "no",
            "apply_allowed": "no",
            "external_orphan_policy": "registered_queue_artifact_not_external_orphan",
            "handles": handles,
            "notes_code": notes,
        })
    return out


def build_registered_return_coverage_rows(
    stewardship_rows: Sequence[Mapping[str, object]],
    *,
    pipeline_version: str = "",
    generated_at: str = "",
) -> list[dict[str, str]]:
    """Project a compact registered-return coverage boundary report."""
    out: list[dict[str, str]] = []
    for row in stewardship_rows:
        out.append({
            "schema_version": RETURN_STEWARDSHIP_SCHEMA_VERSION,
            "pipeline_version": pipeline_version or _safe_text(row, "pipeline_version"),
            "generated_at": generated_at or _safe_text(row, "generated_at"),
            "project_id": _safe_text(row, "project_id"),
            "chunk_id": _safe_text(row, "chunk_id"),
            "upload_index": _safe_text(row, "upload_index"),
            "registered_status": _safe_text(row, "registered_status"),
            "current_return_status": _safe_text(row, "current_return_status"),
            "upload_pdf_status": _safe_text(row, "upload_pdf_status"),
            "coverage_boundary": _safe_text(row, "coverage_boundary"),
            "normalization_boundary": _safe_text(row, "normalization_boundary"),
            "evidence_boundary": _safe_text(row, "evidence_boundary"),
            "patch_candidate_type": _safe_text(row, "patch_candidate_type"),
            "proposed_reentry_chain": _safe_text(row, "proposed_reentry_chain"),
            "handles": _safe_text(row, "handles"),
            "notes_code": _safe_text(row, "notes_code"),
        })
    return out


def build_patch_corridor_candidate_rows(
    stewardship_rows: Sequence[Mapping[str, object]],
    *,
    pipeline_version: str = "",
    generated_at: str = "",
) -> list[dict[str, str]]:
    """Return candidate-only rows for the Arch.14 patch corridor."""
    out: list[dict[str, str]] = []
    for index, row in enumerate(
        [r for r in stewardship_rows if _safe_text(r, "patch_corridor_state") == PatchCorridorState.CANDIDATE.value],
        start=1,
    ):
        current_obstruction = _join_values([
            _safe_text(row, "coverage_boundary"),
            _safe_text(row, "normalization_boundary"),
            _safe_text(row, "evidence_boundary"),
            _safe_text(row, "old_report_boundary"),
            _safe_text(row, "practice_pattern_code"),
        ])
        out.append({
            "schema_version": RETURN_STEWARDSHIP_SCHEMA_VERSION,
            "pipeline_version": pipeline_version or _safe_text(row, "pipeline_version"),
            "generated_at": generated_at or _safe_text(row, "generated_at"),
            "patch_candidate_id": f"PC{index:05d}",
            "stewardship_row_id": _safe_text(row, "stewardship_row_id"),
            "project_id": _safe_text(row, "project_id"),
            "chunk_id": _safe_text(row, "chunk_id"),
            "upload_index": _safe_text(row, "upload_index"),
            "patch_corridor_state": _safe_text(row, "patch_corridor_state"),
            "patch_candidate_type": _safe_text(row, "patch_candidate_type"),
            "target_report_or_form": _safe_text(row, "target_report_or_form"),
            "current_obstruction": current_obstruction,
            "proposed_reentry_chain": _safe_text(row, "proposed_reentry_chain"),
            "evidence_required": _safe_text(row, "evidence_required"),
            "danger_level": _safe_text(row, "danger_level"),
            "manual_confirmation_required": _safe_text(row, "manual_confirmation_required"),
            "mutation_allowed": "no",
            "token_spend_allowed": "no",
            "apply_allowed": "no",
            "rehearsal_feedback_target": "section3_api_lane_practice.csv",
            "handles": _safe_text(row, "handles"),
            "notes_code": "candidate_only_no_report_or_status_mutation",
        })
    return out


def build_manual_return_deposit_candidate_rows(
    stewardship_rows: Sequence[Mapping[str, object]],
    *,
    pipeline_version: str = "",
    generated_at: str = "",
) -> list[dict[str, str]]:
    """Return registered chunks where a manual return deposit could unblock coverage."""
    candidate_types = {
        PatchCandidateType.MANUAL_RETURN_DEPOSIT_CANDIDATE.value,
        PatchCandidateType.STATUS_OVERRIDE_CANDIDATE.value,
    }
    deposit_statuses = {
        "registered_missing_return",
        "registered_failed_return",
        "registered_partial_return",
        "registered_transport_return",
    }
    out: list[dict[str, str]] = []
    for row in stewardship_rows:
        if _safe_text(row, "patch_candidate_type") not in candidate_types and _safe_text(row, "registered_status") not in deposit_statuses:
            continue
        out.append({
            "schema_version": RETURN_STEWARDSHIP_SCHEMA_VERSION,
            "pipeline_version": pipeline_version or _safe_text(row, "pipeline_version"),
            "generated_at": generated_at or _safe_text(row, "generated_at"),
            "deposit_candidate_id": f"MD{len(out)+1:05d}",
            "project_id": _safe_text(row, "project_id"),
            "chunk_id": _safe_text(row, "chunk_id"),
            "upload_index": _safe_text(row, "upload_index"),
            "registered_status": _safe_text(row, "registered_status"),
            "current_return_status": _safe_text(row, "current_return_status"),
            "expected_chunk_identity": _safe_text(row, "chunk_id"),
            "expected_deposit_surface": "manual_return_deposit_ledger",
            "evidence_required": "registered chunk id; return artifact; source note; canonical/accepted legacy name",
            "proposed_reentry_chain": "manual_deposit_then_refresh_return_status_then_api_lane_practice",
            "danger_level": "medium",
            "manual_confirmation_required": "yes",
            "mutation_allowed": "no",
            "token_spend_allowed": "no",
            "apply_allowed": "no",
            "handles": _join_values([_safe_text(row, "handles"), "S3-LH-048"]),
            "notes_code": "manual_deposit_candidate_registered_chunk_only",
        })
    return out


def build_external_orphan_adoption_deferred_rows(
    return_group_rows: Sequence[Mapping[str, object]] | None = None,
    exception_rows: Sequence[Mapping[str, object]] | None = None,
    *,
    project_id: str = "",
    pipeline_version: str = "",
    generated_at: str = "",
) -> list[dict[str, str]]:
    """Return external/ad-hoc artifacts that must not enter Arch.14 patching.

    These rows are intentionally deferred because outside-register orphan
    adoption needs naming, identity, report registration, and evidence policy.
    """
    out: list[dict[str, str]] = []
    seen: set[tuple[str, str, str, str, str]] = set()

    for row in return_group_rows or []:
        identity_status = _safe_text(row, "identity_match_status")
        status = identity_status.lower()
        chunk_count = _as_int(row.get("chunk_count", 0))
        file_count = _as_int(row.get("file_count", 0))
        if status in {"", "matched", "no_upload_scheme"}:
            continue
        if chunk_count > 0 and status == "matched":
            continue
        key = (
            _safe_text(row, "source_group"),
            _safe_text(row, "source_adapter"),
            _safe_text(row, "artifact_mode"),
            identity_status,
            _safe_text(row, "notes_code"),
        )
        if key in seen:
            continue
        seen.add(key)
        out.append({
            "schema_version": RETURN_STEWARDSHIP_SCHEMA_VERSION,
            "pipeline_version": pipeline_version or _safe_text(row, "pipeline_version"),
            "generated_at": generated_at or _safe_text(row, "generated_at"),
            "deferred_row_id": f"EO{len(out)+1:05d}",
            "project_id": project_id or _safe_text(row, "project_id"),
            "source_group": key[0],
            "source_adapter": key[1],
            "artifact_mode": key[2],
            "identity_match_status": identity_status,
            "status": _safe_text(row, "status"),
            "chunk_count": str(chunk_count),
            "file_count": str(file_count),
            "total_bytes": _safe_text(row, "total_bytes"),
            "deferred_reason": "outside_registered_queue_or_ambiguous_identity",
            "adoption_boundary": "external_orphan_adoption_postponed",
            "required_future_forms": "project_scope_identity;canonical_chunk_registration;adoption_alias_record;report_registration_plan",
            "mutation_allowed": "no",
            "token_spend_allowed": "no",
            "apply_allowed": "no",
            "handles": "S3-LH-046;S3-LH-050",
            "notes_code": "external_orphan_deferred_not_registered_patch_corridor",
        })

    for row in exception_rows or []:
        if _safe_text(row, "phase") != "return_discovery":
            continue
        key = (
            _safe_text(row, "location_group"),
            "",
            _safe_text(row, "item_kind"),
            _safe_text(row, "reason_code"),
            _safe_text(row, "relative_path"),
        )
        if key in seen:
            continue
        seen.add(key)
        out.append({
            "schema_version": RETURN_STEWARDSHIP_SCHEMA_VERSION,
            "pipeline_version": pipeline_version or _safe_text(row, "pipeline_version"),
            "generated_at": generated_at or _safe_text(row, "generated_at"),
            "deferred_row_id": f"EO{len(out)+1:05d}",
            "project_id": project_id or _safe_text(row, "project_id"),
            "source_group": _safe_text(row, "location_group"),
            "source_adapter": "",
            "artifact_mode": _safe_text(row, "item_kind"),
            "identity_match_status": _safe_text(row, "reason_code"),
            "status": _safe_text(row, "status"),
            "chunk_count": "0",
            "file_count": "1",
            "total_bytes": "",
            "deferred_reason": "return_discovery_exception_outside_registered_patch_corridor",
            "adoption_boundary": "external_orphan_adoption_postponed",
            "required_future_forms": "project_scope_identity;canonical_chunk_registration;adoption_alias_record;report_registration_plan",
            "mutation_allowed": "no",
            "token_spend_allowed": "no",
            "apply_allowed": "no",
            "handles": "S3-LH-046;S3-LH-050",
            "notes_code": "external_orphan_deferred_from_exception",
        })

    return out


def summarize_return_stewardship_rows(
    stewardship_rows: Sequence[Mapping[str, object]],
    patch_rows: Sequence[Mapping[str, object]] | None = None,
    manual_deposit_rows: Sequence[Mapping[str, object]] | None = None,
    external_orphan_rows: Sequence[Mapping[str, object]] | None = None,
    *,
    pipeline_version: str = "",
    generated_at: str = "",
) -> list[dict[str, str]]:
    """Return compact counts across stewardship surfaces and danger levels."""
    groups: dict[tuple[str, str], int] = {}

    def add(key: str, value: object, count: int = 1) -> None:
        text = str(value or "").strip()
        if text:
            groups[(key, text)] = groups.get((key, text), 0) + count

    for row in stewardship_rows:
        for key in (
            "registered_status",
            "stewardship_surface",
            "coverage_boundary",
            "normalization_boundary",
            "evidence_boundary",
            "old_report_boundary",
            "patch_corridor_state",
            "patch_candidate_type",
            "danger_level",
        ):
            add(key, row.get(key, ""))
    add("patch_corridor_candidate_count", "candidate", len(patch_rows or []))
    add("manual_deposit_candidate_count", "candidate", len(manual_deposit_rows or []))
    add("external_orphan_deferred_count", "deferred", len(external_orphan_rows or []))

    out: list[dict[str, str]] = []
    for (key, value), count in sorted(groups.items()):
        out.append({
            "schema_version": RETURN_STEWARDSHIP_SCHEMA_VERSION,
            "pipeline_version": pipeline_version,
            "generated_at": generated_at,
            "summary_key": key,
            "summary_value": value,
            "row_count": str(count),
            "notes": "return_stewardship_summary",
        })
    return out


def build_return_stewardship_report_set(
    coverage_rows: Sequence[Mapping[str, object]],
    *,
    object_rows: Sequence[Mapping[str, object]] | None = None,
    queue_rows: Sequence[Mapping[str, object]] | None = None,
    practice_rows: Sequence[Mapping[str, object]] | None = None,
    return_group_rows: Sequence[Mapping[str, object]] | None = None,
    exception_rows: Sequence[Mapping[str, object]] | None = None,
    project_id: str = "",
    pipeline_version: str = "",
    generated_at: str = "",
) -> dict[str, list[dict[str, str]]]:
    """Build all Arch.14 report-only surfaces from existing Section 3 reports."""
    stewardship_rows = build_return_stewardship_rows(
        coverage_rows,
        object_rows=object_rows,
        queue_rows=queue_rows,
        practice_rows=practice_rows,
        project_id=project_id,
        pipeline_version=pipeline_version,
        generated_at=generated_at,
    )
    registered_rows = build_registered_return_coverage_rows(
        stewardship_rows,
        pipeline_version=pipeline_version,
        generated_at=generated_at,
    )
    patch_rows = build_patch_corridor_candidate_rows(
        stewardship_rows,
        pipeline_version=pipeline_version,
        generated_at=generated_at,
    )
    manual_rows = build_manual_return_deposit_candidate_rows(
        stewardship_rows,
        pipeline_version=pipeline_version,
        generated_at=generated_at,
    )
    external_rows = build_external_orphan_adoption_deferred_rows(
        return_group_rows,
        exception_rows,
        project_id=project_id,
        pipeline_version=pipeline_version,
        generated_at=generated_at,
    )
    summary_rows = summarize_return_stewardship_rows(
        stewardship_rows,
        patch_rows,
        manual_rows,
        external_rows,
        pipeline_version=pipeline_version,
        generated_at=generated_at,
    )
    return {
        "stewardship": stewardship_rows,
        "registered_coverage": registered_rows,
        "patch_candidates": patch_rows,
        "manual_deposit_candidates": manual_rows,
        "external_orphan_deferred": external_rows,
        "summary": summary_rows,
    }
