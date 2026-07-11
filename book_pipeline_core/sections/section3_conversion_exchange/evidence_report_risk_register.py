"""Section 3 evidence and historical-report risk registers.

Architecture.16 classifies evidence and report lineage before any cleanup or
patch staging is allowed.  It separates content duplication from evidentiary
duplication, keeps historical reports immutable, and records missing lineage as
review/debugging work instead of inferring deletion safety.

The module is pure: callers provide inventory rows and receive report rows.  It
does not inspect, move, rename, delete, archive, rewrite, or otherwise mutate
project files.
"""

from __future__ import annotations

from enum import StrEnum
from itertools import combinations
from typing import Iterable, Mapping, Sequence


EVIDENCE_REPORT_RISK_SCHEMA_VERSION = "section3.evidence_report_risk_register.v1"


class EvidenceStewardshipState(StrEnum):
    """How an observed artifact currently participates in evidence stewardship."""

    ACTIVE = "active_evidence"
    SUPPORTING = "supporting_evidence"
    HISTORICAL = "historical_evidence"
    DUPLICATE_CANDIDATE = "duplicate_candidate"
    CONFLICTING = "conflicting_evidence"
    UNREGISTERED = "unregistered_evidence"
    MISSING_EXPECTED = "missing_expected_evidence"
    UNKNOWN = "unknown_role"


class ReportLineageState(StrEnum):
    """Lineage classification for a report without implying removal safety."""

    ACTIVE = "active"
    HISTORICAL = "historical"
    SUPERSEDED = "superseded"
    STALE_CANDIDATE = "stale_candidate"
    CONFLICTING = "conflicting"
    INCOMPLETE = "incomplete"
    UNKNOWN_PRODUCER = "unknown_producer"
    REGENERABLE = "regenerable"


class CleanupRiskState(StrEnum):
    """Review classifications only; Architecture.16 never authorizes cleanup."""

    LOW_INFORMATION_RISK = "low_information_risk"
    MODERATE_LINEAGE_RISK = "moderate_lineage_risk"
    HIGH_EVIDENCE_RISK = "high_evidence_risk"
    BLOCKED_UNKNOWN_AUTHORITY = "blocked_unknown_authority"


KNOWN_REPORT_INPUTS: dict[str, tuple[str, ...]] = {
    "section3-api-recovery-preview": (
        "section3_upload_coverage.csv",
        "section3_api_page_coverage.csv",
        "section3_api_task_state.csv",
    ),
    "section3-api-lane-practice": (
        "section3_api_recovery_workflow_preview.csv",
    ),
    "section3-return-stewardship": (
        "section3_upload_coverage.csv",
        "section3_return_objects.csv",
        "section3_reupload_queue.csv",
        "section3_api_lane_practice.csv",
        "section3_return_groups.csv",
        "section3_exceptions.csv",
    ),
    "section3-return-coverage-normalization-practice": (
        "section3_return_stewardship_map.csv",
        "section3_upload_coverage.csv",
        "section3_return_objects.csv",
        "section3_api_page_coverage.csv",
        "section3_api_artifact_audit.csv",
        "section3_manual_return_deposit_candidates.csv",
        "section3_patch_corridor_candidates.csv",
    ),
    "section3-evidence-report-risk-register": (
        "section3_return_coverage_normalization_practice.csv",
        "section3_return_stewardship_map.csv",
        "_report_registry.csv",
    ),
    "section3-stewardship-transition-preview": (
        "section3_evidence_risk_register.csv",
        "section3_evidence_relationships.csv",
        "section3_report_lineage_register.csv",
        "section3_report_conflict_register.csv",
        "section3_cleanup_risk_candidates.csv",
        "section3_return_coverage_normalization_practice.csv",
        "section3_manual_return_deposit_candidates.csv",
        "section3_patch_staging_register.csv",
        "section3_external_orphan_adoption_deferred.csv",
    ),
}


def _safe_text(row: Mapping[str, object] | None, key: str, default: str = "") -> str:
    if not row:
        return default
    return str(row.get(key, default) or "").strip()


def _lower(row: Mapping[str, object] | None, key: str) -> str:
    return _safe_text(row, key).lower().replace("-", "_").replace(" ", "_")


def _truthy(value: object) -> bool:
    return str(value or "").strip().lower() in {"1", "yes", "true", "y", "ok", "present"}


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


def _evidence_state(row: Mapping[str, object]) -> EvidenceStewardshipState:
    category = _lower(row, "category")
    source_surface = _lower(row, "source_surface")
    evidence_role = _lower(row, "evidence_role")
    status = _lower(row, "status")

    if status in {"missing", "missing_expected"}:
        return EvidenceStewardshipState.MISSING_EXPECTED
    if "conflict" in category or "conflict" in status:
        return EvidenceStewardshipState.CONFLICTING
    if "backup_duplicate" in category or category == "duplicate_candidate":
        return EvidenceStewardshipState.DUPLICATE_CANDIDATE
    if source_surface == "active_normalized" or evidence_role in {
        "manifest",
        "normalized_markdown",
        "coverage_proof",
        "original_return_checkpoint",
    }:
        return EvidenceStewardshipState.ACTIVE
    if source_surface in {"api_return_source", "client_return_source", "manual_return_source"}:
        return EvidenceStewardshipState.SUPPORTING
    if source_surface in {"legacy_normalized", "historical_snapshot"} or category in {
        "old_original_return_dir",
        "historical_snapshot",
        "legacy_report_evidence",
    }:
        return EvidenceStewardshipState.HISTORICAL
    if not _safe_text(row, "chunk_id"):
        return EvidenceStewardshipState.UNREGISTERED
    if evidence_role:
        return EvidenceStewardshipState.SUPPORTING
    return EvidenceStewardshipState.UNKNOWN


def _retention_value(state: EvidenceStewardshipState, role: str) -> str:
    if state in {EvidenceStewardshipState.ACTIVE, EvidenceStewardshipState.CONFLICTING}:
        return "high"
    if role in {"manifest", "original_return_checkpoint", "coverage_proof"}:
        return "high"
    if state in {
        EvidenceStewardshipState.SUPPORTING,
        EvidenceStewardshipState.HISTORICAL,
        EvidenceStewardshipState.UNREGISTERED,
    }:
        return "review"
    if state == EvidenceStewardshipState.DUPLICATE_CANDIDATE:
        return "unknown_until_role_and_lineage_proven"
    return "unknown"


def _mutation_danger(state: EvidenceStewardshipState) -> str:
    if state in {
        EvidenceStewardshipState.ACTIVE,
        EvidenceStewardshipState.CONFLICTING,
        EvidenceStewardshipState.UNREGISTERED,
        EvidenceStewardshipState.UNKNOWN,
        EvidenceStewardshipState.MISSING_EXPECTED,
    }:
        return "high"
    if state in {EvidenceStewardshipState.SUPPORTING, EvidenceStewardshipState.HISTORICAL}:
        return "moderate"
    return "review_required"


def build_evidence_risk_register_rows(
    inventory_rows: Sequence[Mapping[str, object]],
    *,
    practice_rows: Sequence[Mapping[str, object]] | None = None,
    project_id: str = "",
    pipeline_version: str = "",
    generated_at: str = "",
) -> list[dict[str, str]]:
    """Classify evidence inventory without converting candidates into cleanup approval."""
    practice_by_chunk = {
        _safe_text(row, "chunk_id"): row
        for row in practice_rows or []
        if _safe_text(row, "chunk_id")
    }
    fingerprint_counts: dict[str, int] = {}
    for row in inventory_rows:
        fingerprint = _safe_text(row, "content_fingerprint")
        if fingerprint:
            fingerprint_counts[fingerprint] = fingerprint_counts.get(fingerprint, 0) + 1

    out: list[dict[str, str]] = []
    for index, source in enumerate(inventory_rows, start=1):
        state = _evidence_state(source)
        role = _safe_text(source, "evidence_role") or "unknown"
        fingerprint = _safe_text(source, "content_fingerprint")
        content_duplicate = fingerprint_counts.get(fingerprint, 0) > 1 if fingerprint else False
        explicit_duplicate = state == EvidenceStewardshipState.DUPLICATE_CANDIDATE
        duplicate_classification = (
            "content_duplicate_candidate"
            if content_duplicate
            else "legacy_duplicate_candidate"
            if explicit_duplicate
            else "not_content_duplicate_observed"
        )
        chunk_id = _safe_text(source, "chunk_id")
        practice = practice_by_chunk.get(chunk_id, {})
        conflict_state = (
            "evidence_conflict_observed"
            if state == EvidenceStewardshipState.CONFLICTING
            else "practice_proof_contradiction"
            if _safe_text(practice, "practice_mode") == "debugging"
            else "no_conflict_observed"
        )
        review_required = (
            state != EvidenceStewardshipState.ACTIVE
            or duplicate_classification != "not_content_duplicate_observed"
            or conflict_state != "no_conflict_observed"
        )
        handles = _join_values([
            _safe_text(source, "handles"),
            _safe_text(practice, "handles"),
            "S3-LH-056",
            "S3-LH-057" if explicit_duplicate or content_duplicate else "",
            "S3-LH-060" if conflict_state != "no_conflict_observed" else "",
        ])
        out.append({
            "schema_version": EVIDENCE_REPORT_RISK_SCHEMA_VERSION,
            "pipeline_version": pipeline_version or _safe_text(source, "pipeline_version"),
            "generated_at": generated_at or _safe_text(source, "generated_at"),
            "evidence_row_id": f"ERR{index:05d}",
            "project_id": project_id or _safe_text(source, "project_id"),
            "chunk_id": chunk_id,
            "artifact_path": _safe_text(source, "artifact_path") or _safe_text(source, "rel_path"),
            "artifact_name": _safe_text(source, "artifact_name"),
            "artifact_type": _safe_text(source, "artifact_type") or _safe_text(source, "item_kind"),
            "evidence_role": role,
            "source_surface": _safe_text(source, "source_surface"),
            "source_workflow": _safe_text(source, "source_workflow"),
            "file_count": _safe_text(source, "file_count", "1"),
            "total_bytes": _safe_text(source, "total_bytes") or _safe_text(source, "size_bytes"),
            "content_fingerprint": fingerprint,
            "fingerprint_status": _safe_text(source, "fingerprint_status") or (
                "available" if fingerprint else "not_available"
            ),
            "manifest_path": _safe_text(source, "manifest_path"),
            "manifest_status": _safe_text(source, "manifest_status"),
            "coverage_role": _safe_text(source, "coverage_role"),
            "normalization_role": _safe_text(source, "normalization_role"),
            "report_dependencies": _safe_text(source, "report_dependencies"),
            "stewardship_state": state.value,
            "duplicate_classification": duplicate_classification,
            "conflict_state": conflict_state,
            "retention_value": _retention_value(state, role),
            "regenerable_state": _safe_text(source, "regenerable_state") or "not_proven",
            "mutation_danger": _mutation_danger(state),
            "review_required": "yes" if review_required else "no",
            "cleanup_allowed": "no",
            "mutation_allowed": "no",
            "apply_allowed": "no",
            "handles": handles,
            "notes_code": "evidence_risk_classification_report_only",
        })
    return out


def build_evidence_relationship_rows(
    evidence_rows: Sequence[Mapping[str, object]],
    *,
    pipeline_version: str = "",
    generated_at: str = "",
) -> list[dict[str, str]]:
    """Relate content matches while preserving differences in evidentiary role."""
    by_fingerprint: dict[str, list[Mapping[str, object]]] = {}
    for row in evidence_rows:
        fingerprint = _safe_text(row, "content_fingerprint")
        if fingerprint:
            by_fingerprint.setdefault(fingerprint, []).append(row)

    out: list[dict[str, str]] = []
    for fingerprint, rows in sorted(by_fingerprint.items()):
        if len(rows) < 2:
            continue
        for left, right in combinations(rows, 2):
            role_match = _safe_text(left, "evidence_role") == _safe_text(right, "evidence_role")
            relationship_type = (
                "same_content_same_evidentiary_role_duplicate_candidate"
                if role_match
                else "same_content_different_evidentiary_role"
            )
            out.append({
                "schema_version": EVIDENCE_REPORT_RISK_SCHEMA_VERSION,
                "pipeline_version": pipeline_version or _safe_text(left, "pipeline_version"),
                "generated_at": generated_at or _safe_text(left, "generated_at"),
                "relationship_id": f"ERL{len(out)+1:05d}",
                "project_id": _safe_text(left, "project_id") or _safe_text(right, "project_id"),
                "chunk_id": _safe_text(left, "chunk_id") or _safe_text(right, "chunk_id"),
                "left_evidence_row_id": _safe_text(left, "evidence_row_id"),
                "left_path": _safe_text(left, "artifact_path"),
                "right_evidence_row_id": _safe_text(right, "evidence_row_id"),
                "right_path": _safe_text(right, "artifact_path"),
                "relationship_type": relationship_type,
                "content_match": "yes",
                "evidence_role_match": "yes" if role_match else "no",
                "authority_state": (
                    "duplicate_authority_unresolved"
                    if role_match
                    else "content_match_does_not_collapse_evidence_roles"
                ),
                "review_required": "yes",
                "cleanup_allowed": "no",
                "mutation_allowed": "no",
                "apply_allowed": "no",
                "handles": _join_values([
                    _safe_text(left, "handles"),
                    _safe_text(right, "handles"),
                    "S3-LH-057",
                ]),
                "notes_code": f"content_fingerprint_match:{fingerprint[:24]}",
            })
    return out


def _report_consumers(producer_command: str) -> tuple[str, ...]:
    consumers: list[str] = []
    produced_inputs = set(KNOWN_REPORT_INPUTS.get(producer_command, ()))
    if not produced_inputs:
        return ()
    # This helper is intentionally conservative. Consumer lineage is attached by
    # report name in build_report_lineage_rows where the full inventory is known.
    return tuple(consumers)


def build_report_lineage_rows(
    report_inventory_rows: Sequence[Mapping[str, object]],
    *,
    project_id: str = "",
    pipeline_version: str = "",
    generated_at: str = "",
) -> list[dict[str, str]]:
    """Classify report lineage, regeneration contracts, and information risk."""
    names = {_safe_text(row, "report_name") for row in report_inventory_rows}
    producers_by_input: dict[str, list[str]] = {}
    for command, inputs in KNOWN_REPORT_INPUTS.items():
        for input_name in inputs:
            producers_by_input.setdefault(input_name, []).append(command)

    superseded_by: dict[str, list[str]] = {}
    for row in report_inventory_rows:
        target = _safe_text(row, "supersedes")
        if target:
            superseded_by.setdefault(target, []).append(_safe_text(row, "report_path"))

    out: list[dict[str, str]] = []
    for index, source in enumerate(report_inventory_rows, start=1):
        report_name = _safe_text(source, "report_name")
        report_path = _safe_text(source, "report_path")
        producer = _safe_text(source, "source_command") or _safe_text(source, "producer_command")
        registry_status = _lower(source, "registry_status") or _lower(source, "status")
        stale = _truthy(source.get("stale")) or _lower(source, "freshness_state") in {
            "stale",
            "stale_candidate",
        }
        missing_refs = _as_int(source.get("missing_path_reference_count", 0))
        input_names = KNOWN_REPORT_INPUTS.get(producer, ())
        missing_inputs = [name for name in input_names if name not in names]
        input_hash = _safe_text(source, "input_state_hash")
        supersedes = _safe_text(source, "supersedes")
        is_superseded = bool(superseded_by.get(report_path) or superseded_by.get(report_name))

        if registry_status in {"conflict", "conflicting"}:
            lineage_state = ReportLineageState.CONFLICTING
        elif is_superseded:
            lineage_state = ReportLineageState.SUPERSEDED
        elif stale or missing_refs:
            lineage_state = ReportLineageState.STALE_CANDIDATE
        elif not producer:
            lineage_state = ReportLineageState.UNKNOWN_PRODUCER
        elif input_names and missing_inputs:
            lineage_state = ReportLineageState.INCOMPLETE
        elif input_names:
            lineage_state = ReportLineageState.REGENERABLE
        elif registry_status in {"historical", "archived"}:
            lineage_state = ReportLineageState.HISTORICAL
        else:
            lineage_state = ReportLineageState.ACTIVE

        if not producer:
            regenerable_state = "not_proven_unknown_producer"
        elif not input_names:
            regenerable_state = "not_proven_unknown_input_contract"
        elif missing_inputs:
            regenerable_state = "blocked_missing_declared_inputs"
        elif input_hash:
            regenerable_state = "regenerable_with_input_state_hash"
        else:
            regenerable_state = "regenerable_contract_known_equivalence_unproven"

        information_equivalence = (
            "input_state_hash_recorded_but_output_equivalence_not_auto_authorized"
            if input_hash
            else "not_proven"
        )
        conflict_state = (
            "stale_or_missing_path_reference"
            if stale or missing_refs
            else "missing_declared_input"
            if missing_inputs
            else "unknown_producer"
            if not producer
            else "no_conflict_observed"
        )
        retention_value = (
            "high"
            if lineage_state in {
                ReportLineageState.CONFLICTING,
                ReportLineageState.UNKNOWN_PRODUCER,
                ReportLineageState.INCOMPLETE,
            }
            else "historical"
            if lineage_state in {ReportLineageState.HISTORICAL, ReportLineageState.SUPERSEDED}
            else "active"
        )
        review_required = lineage_state != ReportLineageState.ACTIVE
        handles = _join_values([
            _safe_text(source, "handles"),
            "S3-LH-056",
            "S3-LH-058",
            "S3-LH-059" if review_required else "",
            "S3-LH-060" if conflict_state != "no_conflict_observed" else "",
        ])
        out.append({
            "schema_version": EVIDENCE_REPORT_RISK_SCHEMA_VERSION,
            "pipeline_version": pipeline_version or _safe_text(source, "pipeline_version"),
            "generated_at": generated_at or _safe_text(source, "generated_at"),
            "report_row_id": f"RLR{index:05d}",
            "project_id": project_id or _safe_text(source, "project_id"),
            "report_path": report_path,
            "report_name": report_name,
            "producer_command": producer,
            "producer_version": _safe_text(source, "producer_version") or _safe_text(source, "pipeline_version"),
            "input_surfaces": _join_values(input_names),
            "missing_input_surfaces": _join_values(missing_inputs),
            "downstream_consumers": _join_values(producers_by_input.get(report_name, ())),
            "registry_status": registry_status or "unregistered",
            "freshness_state": "stale_candidate" if stale or missing_refs else "no_staleness_observed",
            "row_count": _safe_text(source, "row_count"),
            "content_fingerprint": _safe_text(source, "content_fingerprint"),
            "path_reference_count": _safe_text(source, "path_reference_count"),
            "missing_path_reference_count": _safe_text(source, "missing_path_reference_count"),
            "legacy_source_reference_count": _safe_text(source, "legacy_source_reference_count"),
            "lineage_state": lineage_state.value,
            "supersedes": supersedes,
            "superseded_by": _join_values(superseded_by.get(report_path, ()) + superseded_by.get(report_name, ())),
            "information_equivalence": information_equivalence,
            "regenerable_state": regenerable_state,
            "retention_value": retention_value,
            "conflict_state": conflict_state,
            "mutation_danger": "high" if review_required else "moderate",
            "review_required": "yes" if review_required else "no",
            "cleanup_allowed": "no",
            "mutation_allowed": "no",
            "apply_allowed": "no",
            "handles": handles,
            "notes_code": "report_lineage_classification_report_only",
        })
    return out


def build_report_conflict_rows(
    report_rows: Sequence[Mapping[str, object]],
    *,
    pipeline_version: str = "",
    generated_at: str = "",
) -> list[dict[str, str]]:
    """Project lineage uncertainty into immutable report-conflict review rows."""
    out: list[dict[str, str]] = []
    for row in report_rows:
        conflict_state = _safe_text(row, "conflict_state")
        lineage_state = _safe_text(row, "lineage_state")
        if conflict_state == "no_conflict_observed" and lineage_state not in {
            ReportLineageState.SUPERSEDED.value,
            ReportLineageState.HISTORICAL.value,
        }:
            continue
        conflict_type = (
            "historical_or_superseded_report"
            if lineage_state in {
                ReportLineageState.SUPERSEDED.value,
                ReportLineageState.HISTORICAL.value,
            }
            else conflict_state
        )
        out.append({
            "schema_version": EVIDENCE_REPORT_RISK_SCHEMA_VERSION,
            "pipeline_version": pipeline_version or _safe_text(row, "pipeline_version"),
            "generated_at": generated_at or _safe_text(row, "generated_at"),
            "conflict_id": f"RCR{len(out)+1:05d}",
            "report_row_id": _safe_text(row, "report_row_id"),
            "project_id": _safe_text(row, "project_id"),
            "report_path": _safe_text(row, "report_path"),
            "report_name": _safe_text(row, "report_name"),
            "conflict_type": conflict_type,
            "conflict_basis": _join_values([
                _safe_text(row, "freshness_state"),
                _safe_text(row, "missing_input_surfaces"),
                _safe_text(row, "supersedes"),
                _safe_text(row, "superseded_by"),
            ]),
            "authority_question": (
                "Which immutable report/lineage record should downstream readers treat as authoritative?"
            ),
            "patch_candidate_type": "report_conflict_review_candidate",
            "rehearsal_feedback_target": "section3_return_coverage_normalization_practice.csv",
            "logic_fix_feedback_target": "section3_report_lineage_register.csv",
            "review_required": "yes",
            "cleanup_allowed": "no",
            "mutation_allowed": "no",
            "apply_allowed": "no",
            "handles": _join_values([_safe_text(row, "handles"), "S3-LH-059", "S3-LH-060"]),
            "notes_code": "historical_report_immutable_conflict_review",
        })
    return out


def build_cleanup_risk_candidate_rows(
    evidence_rows: Sequence[Mapping[str, object]],
    report_rows: Sequence[Mapping[str, object]],
    *,
    pipeline_version: str = "",
    generated_at: str = "",
) -> list[dict[str, str]]:
    """Emit review candidates without granting deletion/archive authority."""
    out: list[dict[str, str]] = []

    for row in evidence_rows:
        state = _safe_text(row, "stewardship_state")
        duplicate = _safe_text(row, "duplicate_classification")
        if state not in {
            EvidenceStewardshipState.HISTORICAL.value,
            EvidenceStewardshipState.DUPLICATE_CANDIDATE.value,
            EvidenceStewardshipState.UNKNOWN.value,
            EvidenceStewardshipState.UNREGISTERED.value,
        } and duplicate == "not_content_duplicate_observed":
            continue
        risk = (
            CleanupRiskState.HIGH_EVIDENCE_RISK
            if _safe_text(row, "retention_value") in {"high", "unknown_until_role_and_lineage_proven"}
            else CleanupRiskState.BLOCKED_UNKNOWN_AUTHORITY
            if state in {EvidenceStewardshipState.UNKNOWN.value, EvidenceStewardshipState.UNREGISTERED.value}
            else CleanupRiskState.MODERATE_LINEAGE_RISK
        )
        out.append({
            "schema_version": EVIDENCE_REPORT_RISK_SCHEMA_VERSION,
            "pipeline_version": pipeline_version or _safe_text(row, "pipeline_version"),
            "generated_at": generated_at or _safe_text(row, "generated_at"),
            "cleanup_candidate_id": f"CRC{len(out)+1:05d}",
            "subject_kind": "evidence",
            "subject_id": _safe_text(row, "evidence_row_id"),
            "project_id": _safe_text(row, "project_id"),
            "chunk_id": _safe_text(row, "chunk_id"),
            "subject_path": _safe_text(row, "artifact_path"),
            "classification": _join_values([state, duplicate]),
            "cleanup_risk_state": risk.value,
            "prerequisite_proof": (
                "prove evidentiary role, authority, downstream dependencies, and reversible retention"
            ),
            "recommended_next_step": "review_in_future_cleanup_preview",
            "candidate_state": "review_required",
            "cleanup_allowed": "no",
            "mutation_allowed": "no",
            "apply_allowed": "no",
            "handles": _join_values([_safe_text(row, "handles"), "S3-LH-056", "S3-LH-057"]),
            "notes_code": "cleanup_risk_candidate_evidence_only",
        })

    for row in report_rows:
        lineage = _safe_text(row, "lineage_state")
        if lineage not in {
            ReportLineageState.HISTORICAL.value,
            ReportLineageState.SUPERSEDED.value,
            ReportLineageState.STALE_CANDIDATE.value,
            ReportLineageState.CONFLICTING.value,
            ReportLineageState.INCOMPLETE.value,
            ReportLineageState.UNKNOWN_PRODUCER.value,
            ReportLineageState.REGENERABLE.value,
        }:
            continue
        risk = (
            CleanupRiskState.HIGH_EVIDENCE_RISK
            if lineage in {
                ReportLineageState.CONFLICTING.value,
                ReportLineageState.UNKNOWN_PRODUCER.value,
                ReportLineageState.INCOMPLETE.value,
            }
            else CleanupRiskState.MODERATE_LINEAGE_RISK
        )
        out.append({
            "schema_version": EVIDENCE_REPORT_RISK_SCHEMA_VERSION,
            "pipeline_version": pipeline_version or _safe_text(row, "pipeline_version"),
            "generated_at": generated_at or _safe_text(row, "generated_at"),
            "cleanup_candidate_id": f"CRC{len(out)+1:05d}",
            "subject_kind": "report",
            "subject_id": _safe_text(row, "report_row_id"),
            "project_id": _safe_text(row, "project_id"),
            "chunk_id": "",
            "subject_path": _safe_text(row, "report_path"),
            "classification": lineage,
            "cleanup_risk_state": risk.value,
            "prerequisite_proof": (
                "prove producer, exact inputs, downstream consumers, and information equivalence"
            ),
            "recommended_next_step": "preserve_immutable_report_and_review_lineage",
            "candidate_state": "review_required",
            "cleanup_allowed": "no",
            "mutation_allowed": "no",
            "apply_allowed": "no",
            "handles": _join_values([_safe_text(row, "handles"), "S3-LH-058", "S3-LH-059"]),
            "notes_code": "cleanup_risk_candidate_report_only",
        })
    return out


def summarize_evidence_report_risk_rows(
    evidence_rows: Sequence[Mapping[str, object]],
    report_rows: Sequence[Mapping[str, object]],
    cleanup_rows: Sequence[Mapping[str, object]],
    *,
    pipeline_version: str = "",
    generated_at: str = "",
) -> list[dict[str, str]]:
    """Summarize classifications without collapsing evidence and report axes."""
    groups: dict[tuple[str, str], int] = {}

    def add(key: str, value: object) -> None:
        text = str(value or "").strip()
        if text:
            groups[(key, text)] = groups.get((key, text), 0) + 1

    for row in evidence_rows:
        for key in (
            "stewardship_state",
            "duplicate_classification",
            "conflict_state",
            "mutation_danger",
            "review_required",
        ):
            add(f"evidence.{key}", row.get(key, ""))
    for row in report_rows:
        for key in (
            "lineage_state",
            "regenerable_state",
            "conflict_state",
            "review_required",
        ):
            add(f"report.{key}", row.get(key, ""))
    for row in cleanup_rows:
        add("cleanup.cleanup_risk_state", row.get("cleanup_risk_state", ""))

    return [
        {
            "schema_version": EVIDENCE_REPORT_RISK_SCHEMA_VERSION,
            "pipeline_version": pipeline_version,
            "generated_at": generated_at,
            "summary_key": key,
            "summary_value": value,
            "row_count": str(count),
            "notes": "evidence_report_risk_summary_report_only",
        }
        for (key, value), count in sorted(groups.items())
    ]


def build_evidence_report_risk_report_set(
    evidence_inventory_rows: Sequence[Mapping[str, object]],
    report_inventory_rows: Sequence[Mapping[str, object]],
    *,
    practice_rows: Sequence[Mapping[str, object]] | None = None,
    project_id: str = "",
    pipeline_version: str = "",
    generated_at: str = "",
) -> dict[str, list[dict[str, str]]]:
    """Build all Architecture.16 report-only risk and lineage surfaces."""
    evidence_rows = build_evidence_risk_register_rows(
        evidence_inventory_rows,
        practice_rows=practice_rows,
        project_id=project_id,
        pipeline_version=pipeline_version,
        generated_at=generated_at,
    )
    relationship_rows = build_evidence_relationship_rows(
        evidence_rows,
        pipeline_version=pipeline_version,
        generated_at=generated_at,
    )
    report_rows = build_report_lineage_rows(
        report_inventory_rows,
        project_id=project_id,
        pipeline_version=pipeline_version,
        generated_at=generated_at,
    )
    conflict_rows = build_report_conflict_rows(
        report_rows,
        pipeline_version=pipeline_version,
        generated_at=generated_at,
    )
    cleanup_rows = build_cleanup_risk_candidate_rows(
        evidence_rows,
        report_rows,
        pipeline_version=pipeline_version,
        generated_at=generated_at,
    )
    summary_rows = summarize_evidence_report_risk_rows(
        evidence_rows,
        report_rows,
        cleanup_rows,
        pipeline_version=pipeline_version,
        generated_at=generated_at,
    )
    return {
        "evidence_risk": evidence_rows,
        "evidence_relationships": relationship_rows,
        "report_lineage": report_rows,
        "report_conflicts": conflict_rows,
        "cleanup_risk_candidates": cleanup_rows,
        "summary": summary_rows,
    }
