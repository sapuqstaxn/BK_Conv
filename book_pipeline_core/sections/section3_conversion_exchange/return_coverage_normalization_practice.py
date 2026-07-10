"""Section 3 return coverage and normalization practice reports.

Architecture.15 rehearses coverage proof and normalization decisions against
registered Section 3 state.  It consumes Architecture.14 stewardship/candidate
reports plus existing return-object, page-coverage, and artifact-audit reports.

The module is deliberately report-only.  A manual return deposit candidate is
treated as a possible future evidence source, never as deposited evidence.
Normalization rows describe input/output contracts and next safe movements; they
never copy, extract, rename, normalize, or mutate project files.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Iterable, Mapping, Sequence


RETURN_COVERAGE_NORMALIZATION_PRACTICE_SCHEMA_VERSION = (
    "section3.return_coverage_normalization_practice.v1"
)


class ReturnCoveragePracticeMode(StrEnum):
    """Whether a row follows a known pattern or needs situated debugging."""

    REHEARSAL = "rehearsal"
    DEBUGGING = "debugging"


class ReturnCoveragePracticeConfidence(StrEnum):
    """Confidence that the observed state fits a repeatable practice."""

    STABLE = "stable"
    PARTIAL = "partial"
    UNCLEAR = "unclear"
    CONTRADICTORY = "contradictory"


class CoverageProofState(StrEnum):
    """Combined registered-return and page-coverage practice states."""

    PROVEN = "coverage_proven"
    NEEDS_PAGE_PROOF = "coverage_needs_page_proof"
    PENDING_NORMALIZATION = "coverage_pending_normalization"
    BLOCKED_MISSING_RETURN = "coverage_blocked_missing_return"
    BLOCKED_FAILED_RETURN = "coverage_blocked_failed_return"
    BLOCKED_TRANSPORT_RETURN = "coverage_blocked_transport_return"
    BLOCKED_PARTIAL_RETURN = "coverage_blocked_partial_return"
    WAITING = "coverage_waiting"
    CONTRADICTORY = "coverage_contradictory"
    UNKNOWN = "coverage_unknown"


class NormalizationPracticeState(StrEnum):
    """Report-only normalization rehearsal states."""

    COMPLETE = "normalization_complete"
    READY_REGISTERED_RETURN = "normalization_ready_registered_return"
    CANDIDATE_AFTER_MANUAL_DEPOSIT = "normalization_candidate_after_manual_deposit"
    BLOCKED_MISSING_RETURN = "normalization_blocked_missing_return"
    BLOCKED_FAILED_RETURN = "normalization_blocked_failed_return"
    BLOCKED_WAITING_RETURN = "normalization_blocked_waiting_return"
    BLOCKED_TRANSPORT_RETURN = "normalization_blocked_transport_return"
    BLOCKED_PARTIAL_ARTIFACT = "normalization_blocked_partial_artifact"
    DEBUGGING_REQUIRED = "normalization_debugging_required"
    NOT_CLASSIFIED = "normalization_not_classified"


def _safe_text(row: Mapping[str, object] | None, key: str, default: str = "") -> str:
    if not row:
        return default
    return str(row.get(key, default) or "").strip()


def _lower(row: Mapping[str, object] | None, key: str) -> str:
    return _safe_text(row, key).lower().replace("-", "_").replace(" ", "_")


def _as_int(value: object, default: int = 0) -> int:
    try:
        text = str(value or "").strip()
        return int(float(text)) if text else default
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


def _index_by_chunk(
    rows: Sequence[Mapping[str, object]] | None,
) -> dict[str, Mapping[str, object]]:
    indexed: dict[str, Mapping[str, object]] = {}
    for row in rows or []:
        chunk_id = _safe_text(row, "chunk_id")
        if chunk_id and chunk_id not in indexed:
            indexed[chunk_id] = row
    return indexed


def _page_coverage_claim(row: Mapping[str, object] | None) -> tuple[str, int, int, str]:
    if not row:
        return "unknown", 0, 0, "no_page_coverage_row"

    expected = _as_int(row.get("expected_page_count", 0))
    observed = _as_int(row.get("observed_page_count", 0))
    status = _lower(row, "coverage_status")

    complete_values = {"complete", "covered", "pass", "passed", "ok"}
    truncated_values = {"truncated", "partial", "incomplete"}
    missing_values = {"missing", "none", "not_available"}

    if expected > 0 and observed >= expected:
        return "complete", expected, observed, "observed_pages_meet_expected_pages"
    if expected > 0 and observed > 0 and observed < expected:
        return "truncated", expected, observed, "observed_pages_below_expected_pages"
    if status in complete_values:
        return "complete", expected, observed, "page_coverage_status_complete"
    if status in truncated_values:
        return "truncated", expected, observed, "page_coverage_status_truncated"
    if status in missing_values:
        return "missing", expected, observed, "page_coverage_status_missing"
    return "unknown", expected, observed, "page_coverage_not_yet_proven"


def _artifact_claim(
    coverage_row: Mapping[str, object] | None,
    object_row: Mapping[str, object] | None,
    artifact_row: Mapping[str, object] | None,
) -> tuple[str, str]:
    current = _lower(coverage_row, "current_return_status")
    return_shape = _lower(coverage_row, "return_shape") or _lower(object_row, "return_shape")
    completeness = _lower(object_row, "return_completeness")
    audit_status = _lower(artifact_row, "artifact_status")
    required_files = (
        _lower(artifact_row, "required_files_status")
        or _lower(coverage_row, "api_zip_required_files_status")
        or _lower(object_row, "api_zip_required_files_status")
    )
    normalized = _lower(coverage_row, "normalized_status")
    evidence = _lower(coverage_row, "evidence_status")

    valid_values = {
        "artifact_valid",
        "valid",
        "complete",
        "available",
        "full",
        "full_evidence",
        "required_files_available",
        "required_files_present",
        "ok",
    }
    invalid_values = {
        "artifact_invalid",
        "invalid",
        "zip_invalid",
        "required_files_missing",
        "missing_required_files",
        "partial",
        "incomplete",
    }

    if normalized.startswith("normalized") or evidence in {"available", "ready", "complete", "ok"}:
        return "normalized_evidence_present", "normalized/evidence report fields are present"
    if audit_status in valid_values or required_files in valid_values:
        return "valid_registered_artifact", "artifact audit reports required files available"
    if current in {"return_transport_only", "api_zip_ready"}:
        return "transport_only", "transport artifact exists but fetch/extract/validation is incomplete"
    if current in {"return_available", "adopted_partial", "adopted_complete", "return_complete", "complete"}:
        return "registered_return_available", "registered coverage reports a return artifact"
    if return_shape == "full_evidence" or completeness == "complete":
        return "registered_return_available", "return object reports complete/full evidence"
    if (
        current in {"return_partial_api_artifact", "partial_json_only"}
        or current.startswith("partial")
        or completeness == "partial"
        or return_shape == "json_only"
        or required_files in invalid_values
        or audit_status in invalid_values
    ):
        return "partial_or_invalid", "artifact is partial, invalid, or missing required files"
    if current in {"failed", "api_failed"}:
        return "failed", "registered return path records failure"
    if current in {"running", "submitted", "processing"}:
        return "waiting", "registered return is still waiting"
    if current in {"missing", "missing_return_and_upload_pdf", ""}:
        return "missing", "no usable registered return artifact is visible"
    return "unknown", "artifact state does not fit a stable practice pattern"


def _contradiction_codes(
    stewardship_row: Mapping[str, object],
    coverage_row: Mapping[str, object] | None,
    *,
    page_claim: str,
    artifact_claim: str,
) -> tuple[str, ...]:
    contradictions: list[str] = []
    boundary = _lower(stewardship_row, "coverage_boundary")
    normalized_boundary = _lower(stewardship_row, "normalization_boundary")
    current = _lower(coverage_row, "current_return_status") or _lower(
        stewardship_row, "current_return_status"
    )
    normalized = _lower(coverage_row, "normalized_status") or _lower(
        stewardship_row, "normalized_status"
    )
    evidence = _lower(coverage_row, "evidence_status") or _lower(
        stewardship_row, "evidence_status"
    )

    if boundary == "coverage_proven" and page_claim in {"truncated", "missing"}:
        contradictions.append("registered_coverage_proven_but_page_coverage_incomplete")
    if normalized_boundary == "normalization_complete" and artifact_claim in {
        "missing",
        "failed",
        "partial_or_invalid",
    }:
        contradictions.append("normalization_complete_but_material_artifact_not_valid")
    if current in {"missing", "missing_return_and_upload_pdf", "failed"} and (
        normalized.startswith("normalized")
        or evidence in {"available", "ready", "complete", "ok"}
    ):
        contradictions.append("registered_return_status_conflicts_with_normalized_evidence")
    if page_claim == "complete" and artifact_claim in {"missing", "failed"}:
        contradictions.append("page_coverage_complete_without_material_return")
    return tuple(contradictions)


def _coverage_proof_state(
    stewardship_row: Mapping[str, object],
    *,
    page_claim: str,
    artifact_claim: str,
    contradictions: Sequence[str],
) -> CoverageProofState:
    if contradictions:
        return CoverageProofState.CONTRADICTORY

    boundary = _lower(stewardship_row, "coverage_boundary")
    current = _lower(stewardship_row, "current_return_status")

    if boundary == "coverage_proven" or artifact_claim == "normalized_evidence_present":
        if page_claim == "complete":
            return CoverageProofState.PROVEN
        return CoverageProofState.NEEDS_PAGE_PROOF
    if boundary in {"coverage_pending_normalization", "coverage_probable_evidence_missing"}:
        return CoverageProofState.PENDING_NORMALIZATION
    if artifact_claim in {"valid_registered_artifact", "registered_return_available"}:
        return CoverageProofState.PENDING_NORMALIZATION
    if boundary == "coverage_blocked_by_transport_return" or artifact_claim == "transport_only":
        return CoverageProofState.BLOCKED_TRANSPORT_RETURN
    if boundary == "coverage_blocked_by_partial_return" or artifact_claim == "partial_or_invalid":
        return CoverageProofState.BLOCKED_PARTIAL_RETURN
    if boundary == "coverage_blocked_by_failed_return" or artifact_claim == "failed":
        return CoverageProofState.BLOCKED_FAILED_RETURN
    if boundary.startswith("coverage_blocked_by_missing_return") or artifact_claim == "missing":
        return CoverageProofState.BLOCKED_MISSING_RETURN
    if boundary == "coverage_waiting_on_api_or_manual_return" or artifact_claim == "waiting":
        return CoverageProofState.WAITING
    if current in {"running", "submitted", "processing"}:
        return CoverageProofState.WAITING
    return CoverageProofState.UNKNOWN


def _normalization_practice_state(
    stewardship_row: Mapping[str, object],
    *,
    coverage_state: CoverageProofState,
    artifact_claim: str,
    has_manual_deposit_candidate: bool,
    contradictions: Sequence[str],
) -> NormalizationPracticeState:
    if contradictions:
        return NormalizationPracticeState.DEBUGGING_REQUIRED

    boundary = _lower(stewardship_row, "normalization_boundary")
    if boundary == "normalization_complete" or artifact_claim == "normalized_evidence_present":
        return NormalizationPracticeState.COMPLETE
    if artifact_claim in {"valid_registered_artifact", "registered_return_available"}:
        return NormalizationPracticeState.READY_REGISTERED_RETURN
    if has_manual_deposit_candidate and artifact_claim in {
        "missing",
        "failed",
        "partial_or_invalid",
    }:
        return NormalizationPracticeState.CANDIDATE_AFTER_MANUAL_DEPOSIT
    if coverage_state == CoverageProofState.BLOCKED_TRANSPORT_RETURN:
        return NormalizationPracticeState.BLOCKED_TRANSPORT_RETURN
    if coverage_state == CoverageProofState.BLOCKED_PARTIAL_RETURN:
        return NormalizationPracticeState.BLOCKED_PARTIAL_ARTIFACT
    if coverage_state == CoverageProofState.BLOCKED_FAILED_RETURN:
        return NormalizationPracticeState.BLOCKED_FAILED_RETURN
    if coverage_state == CoverageProofState.BLOCKED_MISSING_RETURN:
        return NormalizationPracticeState.BLOCKED_MISSING_RETURN
    if coverage_state == CoverageProofState.WAITING:
        return NormalizationPracticeState.BLOCKED_WAITING_RETURN
    if coverage_state == CoverageProofState.UNKNOWN:
        return NormalizationPracticeState.NOT_CLASSIFIED
    return NormalizationPracticeState.NOT_CLASSIFIED


def _practice_mode_and_confidence(
    coverage_state: CoverageProofState,
    normalization_state: NormalizationPracticeState,
    *,
    page_claim: str,
    contradictions: Sequence[str],
) -> tuple[ReturnCoveragePracticeMode, ReturnCoveragePracticeConfidence]:
    if contradictions:
        return (
            ReturnCoveragePracticeMode.DEBUGGING,
            ReturnCoveragePracticeConfidence.CONTRADICTORY,
        )
    if coverage_state == CoverageProofState.UNKNOWN or normalization_state in {
        NormalizationPracticeState.DEBUGGING_REQUIRED,
        NormalizationPracticeState.NOT_CLASSIFIED,
    }:
        return (
            ReturnCoveragePracticeMode.DEBUGGING,
            ReturnCoveragePracticeConfidence.UNCLEAR,
        )
    if coverage_state == CoverageProofState.PROVEN and normalization_state == NormalizationPracticeState.COMPLETE:
        return (
            ReturnCoveragePracticeMode.REHEARSAL,
            ReturnCoveragePracticeConfidence.STABLE,
        )
    if (
        coverage_state == CoverageProofState.NEEDS_PAGE_PROOF
        or page_claim == "unknown"
        or normalization_state == NormalizationPracticeState.CANDIDATE_AFTER_MANUAL_DEPOSIT
    ):
        return (
            ReturnCoveragePracticeMode.REHEARSAL,
            ReturnCoveragePracticeConfidence.PARTIAL,
        )
    return (
        ReturnCoveragePracticeMode.REHEARSAL,
        ReturnCoveragePracticeConfidence.STABLE,
    )


def _coverage_proof_gap(
    coverage_state: CoverageProofState,
    *,
    page_claim: str,
    artifact_claim: str,
    contradictions: Sequence[str],
) -> str:
    if contradictions:
        return _join_values(contradictions)
    if coverage_state == CoverageProofState.PROVEN:
        return ""
    if coverage_state == CoverageProofState.NEEDS_PAGE_PROOF:
        return "page_coverage_proof_missing_or_unknown"
    if coverage_state == CoverageProofState.PENDING_NORMALIZATION:
        return "registered_artifact_not_yet_normalized_into_coverage_evidence"
    if coverage_state == CoverageProofState.BLOCKED_MISSING_RETURN:
        return "registered_return_artifact_missing"
    if coverage_state == CoverageProofState.BLOCKED_FAILED_RETURN:
        return "registered_return_failed"
    if coverage_state == CoverageProofState.BLOCKED_TRANSPORT_RETURN:
        return "transport_artifact_not_fetched_extracted_or_validated"
    if coverage_state == CoverageProofState.BLOCKED_PARTIAL_RETURN:
        return "partial_or_invalid_return_cannot_prove_full_coverage"
    if coverage_state == CoverageProofState.WAITING:
        return "return_acquisition_still_waiting"
    return _join_values([f"page={page_claim}", f"artifact={artifact_claim}"])


def _normalization_input_contract(normalization_state: NormalizationPracticeState) -> str:
    base = "registered_chunk_identity;accepted_return_nomenclature;required_markdown_or_full_md;return_metadata_or_json"
    if normalization_state == NormalizationPracticeState.CANDIDATE_AFTER_MANUAL_DEPOSIT:
        return f"{base};manual_deposit_candidate_is_not_applied_evidence"
    if normalization_state == NormalizationPracticeState.COMPLETE:
        return f"{base};existing_normalized_output_and_evidence"
    return base


def _next_step(
    coverage_state: CoverageProofState,
    normalization_state: NormalizationPracticeState,
    *,
    mode: ReturnCoveragePracticeMode,
) -> str:
    if mode == ReturnCoveragePracticeMode.DEBUGGING:
        return "inspect_contradictory_or_unclassified_proof_before_fixing_route"
    if coverage_state == CoverageProofState.PROVEN and normalization_state == NormalizationPracticeState.COMPLETE:
        return "record_success_pattern_and_keep_outputs_read_only"
    if coverage_state == CoverageProofState.NEEDS_PAGE_PROOF:
        return "rehearse_page_coverage_validation_without_mutation"
    if normalization_state == NormalizationPracticeState.READY_REGISTERED_RETURN:
        return "rehearse_normalization_input_output_contract_without_execution"
    if normalization_state == NormalizationPracticeState.CANDIDATE_AFTER_MANUAL_DEPOSIT:
        return "review_manual_deposit_candidate_no_apply_then_refresh_stewardship"
    if normalization_state == NormalizationPracticeState.BLOCKED_TRANSPORT_RETURN:
        return "return_to_recovery_fetch_preview"
    if normalization_state == NormalizationPracticeState.BLOCKED_PARTIAL_ARTIFACT:
        return "inspect_partial_artifact_and_record_debug_evidence"
    if normalization_state == NormalizationPracticeState.BLOCKED_FAILED_RETURN:
        return "remain_in_patch_corridor_or_recovery_preview"
    if normalization_state == NormalizationPracticeState.BLOCKED_MISSING_RETURN:
        return "remain_in_manual_deposit_or_status_patch_corridor"
    if normalization_state == NormalizationPracticeState.BLOCKED_WAITING_RETURN:
        return "observe_waiting_state_without_timeout_enforcement"
    return "manual_debugging_required"


def _debug_question(
    *,
    mode: ReturnCoveragePracticeMode,
    coverage_state: CoverageProofState,
    normalization_state: NormalizationPracticeState,
    contradictions: Sequence[str],
    page_claim: str,
    artifact_claim: str,
) -> str:
    if mode != ReturnCoveragePracticeMode.DEBUGGING:
        return ""
    if contradictions:
        return (
            "Which source is stale or misclassified: registered return status, "
            "page coverage, artifact audit, or normalized evidence?"
        )
    if coverage_state == CoverageProofState.UNKNOWN:
        return (
            "What material return evidence and page-coverage observation are "
            "needed to classify this registered chunk?"
        )
    if normalization_state == NormalizationPracticeState.NOT_CLASSIFIED:
        return (
            "Which accepted return shape should satisfy the normalization input "
            "contract for this chunk?"
        )
    return f"Why does page={page_claim} and artifact={artifact_claim} resist the known practice pattern?"


def _pattern_codes(
    coverage_state: CoverageProofState,
    normalization_state: NormalizationPracticeState,
    *,
    mode: ReturnCoveragePracticeMode,
) -> tuple[str, str]:
    if mode == ReturnCoveragePracticeMode.DEBUGGING:
        return "", "debug_unclassified_or_contradictory_return_proof"
    if coverage_state == CoverageProofState.PROVEN and normalization_state == NormalizationPracticeState.COMPLETE:
        return "success_coverage_and_normalization_complete", ""
    if normalization_state == NormalizationPracticeState.READY_REGISTERED_RETURN:
        return "success_registered_return_ready_for_normalization_rehearsal", ""
    if normalization_state == NormalizationPracticeState.CANDIDATE_AFTER_MANUAL_DEPOSIT:
        return "", "failure_registered_return_requires_candidate_manual_deposit"
    failures = {
        CoverageProofState.NEEDS_PAGE_PROOF: "failure_page_coverage_proof_missing",
        CoverageProofState.BLOCKED_MISSING_RETURN: "failure_registered_return_missing",
        CoverageProofState.BLOCKED_FAILED_RETURN: "failure_registered_return_failed",
        CoverageProofState.BLOCKED_TRANSPORT_RETURN: "failure_transport_return_not_materialized",
        CoverageProofState.BLOCKED_PARTIAL_RETURN: "failure_partial_return_cannot_prove_coverage",
        CoverageProofState.WAITING: "failure_return_still_waiting",
        CoverageProofState.UNKNOWN: "failure_return_coverage_unknown",
        CoverageProofState.CONTRADICTORY: "debug_contradictory_return_proof",
    }
    return "", failures.get(coverage_state, "")


def build_return_coverage_normalization_practice_rows(
    stewardship_rows: Sequence[Mapping[str, object]],
    *,
    coverage_rows: Sequence[Mapping[str, object]] | None = None,
    object_rows: Sequence[Mapping[str, object]] | None = None,
    page_coverage_rows: Sequence[Mapping[str, object]] | None = None,
    artifact_audit_rows: Sequence[Mapping[str, object]] | None = None,
    manual_deposit_rows: Sequence[Mapping[str, object]] | None = None,
    patch_candidate_rows: Sequence[Mapping[str, object]] | None = None,
    project_id: str = "",
    pipeline_version: str = "",
    generated_at: str = "",
) -> list[dict[str, str]]:
    """Build one Arch.15 practice row per registered stewardship row."""
    coverage_by_chunk = _index_by_chunk(coverage_rows)
    object_by_chunk = _index_by_chunk(object_rows)
    page_by_chunk = _index_by_chunk(page_coverage_rows)
    artifact_by_chunk = _index_by_chunk(artifact_audit_rows)
    manual_by_chunk = _index_by_chunk(manual_deposit_rows)
    patch_by_chunk = _index_by_chunk(patch_candidate_rows)

    out: list[dict[str, str]] = []
    for index, stewardship_row in enumerate(stewardship_rows, start=1):
        chunk_id = _safe_text(stewardship_row, "chunk_id")
        coverage_row = coverage_by_chunk.get(chunk_id, {})
        object_row = object_by_chunk.get(chunk_id, {})
        page_row = page_by_chunk.get(chunk_id, {})
        artifact_row = artifact_by_chunk.get(chunk_id, {})
        manual_row = manual_by_chunk.get(chunk_id, {})
        patch_row = patch_by_chunk.get(chunk_id, {})

        page_claim, expected_pages, observed_pages, page_basis = _page_coverage_claim(page_row)
        artifact_claim, artifact_basis = _artifact_claim(
            coverage_row or stewardship_row,
            object_row,
            artifact_row,
        )
        contradictions = _contradiction_codes(
            stewardship_row,
            coverage_row,
            page_claim=page_claim,
            artifact_claim=artifact_claim,
        )
        coverage_state = _coverage_proof_state(
            stewardship_row,
            page_claim=page_claim,
            artifact_claim=artifact_claim,
            contradictions=contradictions,
        )
        normalization_state = _normalization_practice_state(
            stewardship_row,
            coverage_state=coverage_state,
            artifact_claim=artifact_claim,
            has_manual_deposit_candidate=bool(manual_row),
            contradictions=contradictions,
        )
        mode, confidence = _practice_mode_and_confidence(
            coverage_state,
            normalization_state,
            page_claim=page_claim,
            contradictions=contradictions,
        )
        success_code, failure_code = _pattern_codes(
            coverage_state,
            normalization_state,
            mode=mode,
        )
        debug_question = _debug_question(
            mode=mode,
            coverage_state=coverage_state,
            normalization_state=normalization_state,
            contradictions=contradictions,
            page_claim=page_claim,
            artifact_claim=artifact_claim,
        )
        handles = _join_values([
            _safe_text(stewardship_row, "handles"),
            _safe_text(manual_row, "handles"),
            _safe_text(patch_row, "handles"),
            "S3-LH-051",
            "S3-LH-052" if manual_row else "",
            "S3-LH-053",
            "S3-LH-054" if mode == ReturnCoveragePracticeMode.DEBUGGING else "",
            "S3-LH-055",
        ])

        out.append({
            "schema_version": RETURN_COVERAGE_NORMALIZATION_PRACTICE_SCHEMA_VERSION,
            "pipeline_version": pipeline_version or _safe_text(stewardship_row, "pipeline_version"),
            "generated_at": generated_at or _safe_text(stewardship_row, "generated_at"),
            "return_practice_row_id": f"RCNP{index:05d}",
            "project_id": project_id or _safe_text(stewardship_row, "project_id"),
            "chunk_id": chunk_id,
            "upload_index": _safe_text(stewardship_row, "upload_index"),
            "lane": _safe_text(stewardship_row, "lane", "api") or "api",
            "practice_mode": mode.value,
            "confidence": confidence.value,
            "registered_status": _safe_text(stewardship_row, "registered_status"),
            "current_return_status": (
                _safe_text(coverage_row, "current_return_status")
                or _safe_text(stewardship_row, "current_return_status")
            ),
            "return_shape": (
                _safe_text(coverage_row, "return_shape")
                or _safe_text(stewardship_row, "return_shape")
                or _safe_text(object_row, "return_shape")
            ),
            "artifact_claim": artifact_claim,
            "artifact_proof_basis": artifact_basis,
            "page_coverage_claim": page_claim,
            "expected_page_count": str(expected_pages),
            "observed_page_count": str(observed_pages),
            "page_coverage_proof_basis": page_basis,
            "coverage_proof_state": coverage_state.value,
            "coverage_proof_basis": _join_values([
                _safe_text(stewardship_row, "coverage_boundary"),
                artifact_claim,
                page_claim,
            ]),
            "coverage_proof_gap": _coverage_proof_gap(
                coverage_state,
                page_claim=page_claim,
                artifact_claim=artifact_claim,
                contradictions=contradictions,
            ),
            "normalization_practice_state": normalization_state.value,
            "normalization_input_contract": _normalization_input_contract(normalization_state),
            "normalization_output_contract": (
                "canonical_normalized_chunk;coverage_proof_report;evidence_manifest"
            ),
            "manual_deposit_candidate_id": _safe_text(manual_row, "deposit_candidate_id"),
            "manual_deposit_evidence_status": (
                "candidate_only_not_deposited_evidence" if manual_row else "no_candidate"
            ),
            "patch_candidate_id": _safe_text(patch_row, "patch_candidate_id"),
            "patch_candidate_type": _safe_text(patch_row, "patch_candidate_type"),
            "contradiction_codes": _join_values(contradictions),
            "success_pattern_code": success_code,
            "failure_pattern_code": failure_code,
            "next_rehearsal_step": _next_step(
                coverage_state,
                normalization_state,
                mode=mode,
            ),
            "next_debugging_question": debug_question,
            "rehearsal_feedback_target": "section3_api_lane_practice.csv",
            "logic_fix_feedback_target": "section3_return_coverage_normalization_practice.csv",
            "manual_confirmation_required": (
                "yes" if manual_row or patch_row or mode == ReturnCoveragePracticeMode.DEBUGGING else "no"
            ),
            "staging_allowed": "no",
            "mutation_allowed": "no",
            "token_spend_allowed": "no",
            "apply_allowed": "no",
            "handles": handles,
            "notes_code": (
                "return_coverage_normalization_debug_report_only"
                if mode == ReturnCoveragePracticeMode.DEBUGGING
                else "return_coverage_normalization_rehearsal_report_only"
            ),
        })
    return out


def build_return_coverage_proof_practice_rows(
    practice_rows: Sequence[Mapping[str, object]],
    *,
    pipeline_version: str = "",
    generated_at: str = "",
) -> list[dict[str, str]]:
    """Project coverage-proof axes without collapsing them into one status."""
    out: list[dict[str, str]] = []
    for row in practice_rows:
        out.append({
            "schema_version": RETURN_COVERAGE_NORMALIZATION_PRACTICE_SCHEMA_VERSION,
            "pipeline_version": pipeline_version or _safe_text(row, "pipeline_version"),
            "generated_at": generated_at or _safe_text(row, "generated_at"),
            "return_practice_row_id": _safe_text(row, "return_practice_row_id"),
            "project_id": _safe_text(row, "project_id"),
            "chunk_id": _safe_text(row, "chunk_id"),
            "upload_index": _safe_text(row, "upload_index"),
            "practice_mode": _safe_text(row, "practice_mode"),
            "confidence": _safe_text(row, "confidence"),
            "registered_status": _safe_text(row, "registered_status"),
            "artifact_claim": _safe_text(row, "artifact_claim"),
            "page_coverage_claim": _safe_text(row, "page_coverage_claim"),
            "expected_page_count": _safe_text(row, "expected_page_count"),
            "observed_page_count": _safe_text(row, "observed_page_count"),
            "coverage_proof_state": _safe_text(row, "coverage_proof_state"),
            "coverage_proof_basis": _safe_text(row, "coverage_proof_basis"),
            "coverage_proof_gap": _safe_text(row, "coverage_proof_gap"),
            "contradiction_codes": _safe_text(row, "contradiction_codes"),
            "success_pattern_code": _safe_text(row, "success_pattern_code"),
            "failure_pattern_code": _safe_text(row, "failure_pattern_code"),
            "mutation_allowed": "no",
            "apply_allowed": "no",
            "handles": _safe_text(row, "handles"),
            "notes_code": "coverage_proof_practice_report_only",
        })
    return out


def build_normalization_practice_rows(
    practice_rows: Sequence[Mapping[str, object]],
    *,
    pipeline_version: str = "",
    generated_at: str = "",
) -> list[dict[str, str]]:
    """Project normalization rehearsal/blocked rows without executing them."""
    out: list[dict[str, str]] = []
    for row in practice_rows:
        out.append({
            "schema_version": RETURN_COVERAGE_NORMALIZATION_PRACTICE_SCHEMA_VERSION,
            "pipeline_version": pipeline_version or _safe_text(row, "pipeline_version"),
            "generated_at": generated_at or _safe_text(row, "generated_at"),
            "return_practice_row_id": _safe_text(row, "return_practice_row_id"),
            "project_id": _safe_text(row, "project_id"),
            "chunk_id": _safe_text(row, "chunk_id"),
            "upload_index": _safe_text(row, "upload_index"),
            "practice_mode": _safe_text(row, "practice_mode"),
            "confidence": _safe_text(row, "confidence"),
            "artifact_claim": _safe_text(row, "artifact_claim"),
            "normalization_practice_state": _safe_text(row, "normalization_practice_state"),
            "normalization_input_contract": _safe_text(row, "normalization_input_contract"),
            "normalization_output_contract": _safe_text(row, "normalization_output_contract"),
            "manual_deposit_candidate_id": _safe_text(row, "manual_deposit_candidate_id"),
            "manual_deposit_evidence_status": _safe_text(row, "manual_deposit_evidence_status"),
            "patch_candidate_id": _safe_text(row, "patch_candidate_id"),
            "patch_candidate_type": _safe_text(row, "patch_candidate_type"),
            "next_rehearsal_step": _safe_text(row, "next_rehearsal_step"),
            "manual_confirmation_required": _safe_text(row, "manual_confirmation_required"),
            "staging_allowed": "no",
            "mutation_allowed": "no",
            "token_spend_allowed": "no",
            "apply_allowed": "no",
            "handles": _safe_text(row, "handles"),
            "notes_code": "normalization_practice_report_only",
        })
    return out


def build_return_practice_debug_question_rows(
    practice_rows: Sequence[Mapping[str, object]],
    *,
    pipeline_version: str = "",
    generated_at: str = "",
) -> list[dict[str, str]]:
    """Return only situated debugging questions from Arch.15 practice rows."""
    out: list[dict[str, str]] = []
    for row in practice_rows:
        if _safe_text(row, "practice_mode") != ReturnCoveragePracticeMode.DEBUGGING.value:
            continue
        out.append({
            "schema_version": RETURN_COVERAGE_NORMALIZATION_PRACTICE_SCHEMA_VERSION,
            "pipeline_version": pipeline_version or _safe_text(row, "pipeline_version"),
            "generated_at": generated_at or _safe_text(row, "generated_at"),
            "debug_row_id": f"RCND{len(out)+1:05d}",
            "return_practice_row_id": _safe_text(row, "return_practice_row_id"),
            "project_id": _safe_text(row, "project_id"),
            "chunk_id": _safe_text(row, "chunk_id"),
            "confidence": _safe_text(row, "confidence"),
            "coverage_proof_state": _safe_text(row, "coverage_proof_state"),
            "normalization_practice_state": _safe_text(row, "normalization_practice_state"),
            "contradiction_codes": _safe_text(row, "contradiction_codes"),
            "next_debugging_question": _safe_text(row, "next_debugging_question"),
            "evidence_to_inspect": (
                "section3_return_stewardship_map;section3_upload_coverage;"
                "section3_api_page_coverage;section3_api_artifact_audit;"
                "section3_return_objects"
            ),
            "mutation_allowed": "no",
            "apply_allowed": "no",
            "handles": _safe_text(row, "handles"),
            "notes_code": "situated_debugging_not_forced_rehearsal",
        })
    return out


def summarize_return_coverage_normalization_practice_rows(
    practice_rows: Sequence[Mapping[str, object]],
    *,
    pipeline_version: str = "",
    generated_at: str = "",
) -> list[dict[str, str]]:
    """Summarize Arch.15 practice modes, proof states, and patterns."""
    groups: dict[tuple[str, str], int] = {}

    def add(key: str, value: object) -> None:
        text = str(value or "").strip()
        if text:
            groups[(key, text)] = groups.get((key, text), 0) + 1

    for row in practice_rows:
        for key in (
            "practice_mode",
            "confidence",
            "artifact_claim",
            "page_coverage_claim",
            "coverage_proof_state",
            "normalization_practice_state",
            "manual_deposit_evidence_status",
            "success_pattern_code",
            "failure_pattern_code",
        ):
            add(key, row.get(key, ""))

    out: list[dict[str, str]] = []
    for (key, value), count in sorted(groups.items()):
        out.append({
            "schema_version": RETURN_COVERAGE_NORMALIZATION_PRACTICE_SCHEMA_VERSION,
            "pipeline_version": pipeline_version,
            "generated_at": generated_at,
            "summary_key": key,
            "summary_value": value,
            "row_count": str(count),
            "notes": "return_coverage_normalization_practice_summary",
        })
    return out


def build_return_coverage_normalization_report_set(
    stewardship_rows: Sequence[Mapping[str, object]],
    *,
    coverage_rows: Sequence[Mapping[str, object]] | None = None,
    object_rows: Sequence[Mapping[str, object]] | None = None,
    page_coverage_rows: Sequence[Mapping[str, object]] | None = None,
    artifact_audit_rows: Sequence[Mapping[str, object]] | None = None,
    manual_deposit_rows: Sequence[Mapping[str, object]] | None = None,
    patch_candidate_rows: Sequence[Mapping[str, object]] | None = None,
    project_id: str = "",
    pipeline_version: str = "",
    generated_at: str = "",
) -> dict[str, list[dict[str, str]]]:
    """Build all Architecture.15 report-only practice surfaces."""
    practice_rows = build_return_coverage_normalization_practice_rows(
        stewardship_rows,
        coverage_rows=coverage_rows,
        object_rows=object_rows,
        page_coverage_rows=page_coverage_rows,
        artifact_audit_rows=artifact_audit_rows,
        manual_deposit_rows=manual_deposit_rows,
        patch_candidate_rows=patch_candidate_rows,
        project_id=project_id,
        pipeline_version=pipeline_version,
        generated_at=generated_at,
    )
    coverage_practice_rows = build_return_coverage_proof_practice_rows(
        practice_rows,
        pipeline_version=pipeline_version,
        generated_at=generated_at,
    )
    normalization_rows = build_normalization_practice_rows(
        practice_rows,
        pipeline_version=pipeline_version,
        generated_at=generated_at,
    )
    debug_rows = build_return_practice_debug_question_rows(
        practice_rows,
        pipeline_version=pipeline_version,
        generated_at=generated_at,
    )
    summary_rows = summarize_return_coverage_normalization_practice_rows(
        practice_rows,
        pipeline_version=pipeline_version,
        generated_at=generated_at,
    )
    return {
        "practice": practice_rows,
        "coverage_proof": coverage_practice_rows,
        "normalization": normalization_rows,
        "debug_questions": debug_rows,
        "summary": summary_rows,
    }
