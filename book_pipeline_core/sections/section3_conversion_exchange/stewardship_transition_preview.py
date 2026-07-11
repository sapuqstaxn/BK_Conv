"""Registered stewardship-transition previews for Section 3.

Architecture.18 translates Architecture.14-17 report state into explicit,
non-mutating proposals.  Cleanup remains a family of distinct stewardship
movements.  Registered correspondence remains separate from evidence
recognition, coverage, normalization, and workflow re-entry.

This module consumes report rows only.  It does not scan, copy, move, rename,
delete, normalize, register, stage, apply, or spend tokens.
"""

from __future__ import annotations

import hashlib
import json
from enum import StrEnum
from typing import Iterable, Mapping, Sequence


STEWARDSHIP_TRANSITION_PREVIEW_SCHEMA_VERSION = (
    "section3.stewardship_transition_preview.v1"
)


class StewardshipMovementFamily(StrEnum):
    """Movement families visible in Architecture.18 previews."""

    CLEANUP = "cleanup"
    REGISTERED_ADOPTION = "registered_adoption"


class StewardshipPreviewState(StrEnum):
    """Proposal lifecycle without action authority."""

    OBSERVED = "observed"
    REVIEW_REQUIRED = "review_required"
    BLOCKED = "blocked"
    STALE = "stale"


PREVIEW_STATE_PRIORITY = {
    StewardshipPreviewState.OBSERVED.value: 0,
    StewardshipPreviewState.REVIEW_REQUIRED.value: 1,
    StewardshipPreviewState.BLOCKED.value: 2,
    StewardshipPreviewState.STALE.value: 3,
}


def _safe_text(row: Mapping[str, object] | None, key: str, default: str = "") -> str:
    if not row:
        return default
    return str(row.get(key, default) or "").strip()


def _lower(row: Mapping[str, object] | None, key: str) -> str:
    return _safe_text(row, key).lower().replace("-", "_").replace(" ", "_")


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
            if text not in seen:
                seen.add(text)
                out.append(text)
    return ";".join(out)


def _stable_hash(payload: object, length: int = 24) -> str:
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        default=str,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()[:length]


def _proposal_id(subject_ref: str, movement_code: str, registered_chunk_ref: str) -> str:
    return "STP" + _stable_hash(
        {
            "subject_ref": subject_ref,
            "movement_code": movement_code,
            "registered_chunk_ref": registered_chunk_ref,
        },
        12,
    ).upper()


def _debug_id(subject_ref: str, question_code: str, registered_chunk_ref: str) -> str:
    return "STD" + _stable_hash(
        {
            "subject_ref": subject_ref,
            "question_code": question_code,
            "registered_chunk_ref": registered_chunk_ref,
        },
        12,
    ).upper()


def _basis_fingerprint(
    *,
    subject_ref: str,
    current_role: str,
    source_refs: object,
    grounds: object,
    blocks: object,
    snapshot: Mapping[str, object] | None = None,
) -> str:
    return _stable_hash(
        {
            "subject_ref": subject_ref,
            "current_role": current_role,
            "source_refs": _split_values(source_refs),
            "grounds": _split_values(grounds),
            "blocks": _split_values(blocks),
            "snapshot": dict(snapshot or {}),
        },
        32,
    )


def _preview_state(
    *,
    drift_state: str,
    blocking_codes: object,
    requires_judgment: bool,
) -> StewardshipPreviewState:
    if drift_state != "current_at_generation":
        return StewardshipPreviewState.STALE
    if _split_values(blocking_codes):
        return StewardshipPreviewState.BLOCKED
    if requires_judgment:
        return StewardshipPreviewState.REVIEW_REQUIRED
    return StewardshipPreviewState.OBSERVED


def _proposal(
    *,
    subject_ref: str,
    subject_kind: str,
    project_ref: str,
    chunk_ref: str,
    current_role: str,
    movement_family: StewardshipMovementFamily,
    movement_code: str,
    supporting_ground_codes: object,
    supporting_source_refs: object,
    blocking_codes: object = "",
    preservation_obligations: object = "",
    required_judgment_code: str = "",
    judgment_question: str = "",
    visibility_effect: str = "unchanged_by_preview",
    authority_effect: str = "unchanged_by_preview",
    evidence_effect: str = "unchanged_by_preview",
    workflow_reentry_effect: str = "unchanged_by_preview",
    location_effect: str = "unchanged_by_preview",
    material_effect: str = "unchanged_by_preview",
    reversibility_class: str = "reconstruction_dependent",
    drift_state: str = "current_at_generation",
    handles: object = "",
    notes_code: str = "stewardship_transition_preview_only",
    snapshot: Mapping[str, object] | None = None,
    pipeline_version: str = "",
    generated_at: str = "",
) -> dict[str, str]:
    blocks = list(_split_values(blocking_codes))
    preservation = _join_values([preservation_obligations])
    requires_judgment = bool(required_judgment_code or judgment_question)

    if movement_family == StewardshipMovementFamily.REGISTERED_ADOPTION and not chunk_ref:
        blocks.append("registered_chunk_identity_missing")
    if material_effect == "future_material_removal_under_review" and not preservation:
        blocks.append("preservation_obligation_unknown")
    if not _split_values(supporting_ground_codes):
        blocks.append("supporting_ground_missing")

    blocking = _join_values(blocks)
    source_refs = _join_values([supporting_source_refs])
    grounds = _join_values([supporting_ground_codes])
    basis = _basis_fingerprint(
        subject_ref=subject_ref,
        current_role=current_role,
        source_refs=source_refs,
        grounds=grounds,
        blocks=blocking,
        snapshot=snapshot,
    )
    state = _preview_state(
        drift_state=drift_state,
        blocking_codes=blocking,
        requires_judgment=requires_judgment,
    )
    return {
        "schema_version": STEWARDSHIP_TRANSITION_PREVIEW_SCHEMA_VERSION,
        "pipeline_version": pipeline_version,
        "generated_at": generated_at,
        "proposal_id": _proposal_id(subject_ref, movement_code, chunk_ref),
        "subject_ref": subject_ref,
        "subject_kind": subject_kind,
        "registered_project_ref": project_ref,
        "registered_chunk_ref": chunk_ref,
        "current_role": current_role or "unknown_role",
        "movement_family": movement_family.value,
        "movement_code": movement_code,
        "visibility_effect": visibility_effect,
        "authority_effect": authority_effect,
        "evidence_effect": evidence_effect,
        "workflow_reentry_effect": workflow_reentry_effect,
        "location_effect": location_effect,
        "material_effect": material_effect,
        "supporting_ground_codes": grounds,
        "supporting_source_refs": source_refs,
        "blocking_codes": blocking,
        "preservation_obligations": preservation,
        "requires_human_or_assistant_judgment": "yes" if requires_judgment else "no",
        "required_judgment_code": required_judgment_code or "none_observation_only",
        "judgment_question": judgment_question,
        "reversibility_class": reversibility_class,
        "proposal_basis_fingerprint": basis,
        "drift_state": drift_state,
        "preview_state": state.value,
        "stage_family_supported": "no",
        "mutation_allowed": "no",
        "token_spend_allowed": "no",
        "apply_allowed": "no",
        "handles": _join_values([handles, "S3-LH-066", "S3-LH-067"]),
        "notes_code": notes_code,
    }


def _debug_question(
    *,
    subject_ref: str,
    subject_kind: str,
    project_ref: str,
    chunk_ref: str,
    current_role: str,
    question_code: str,
    question: str,
    source_refs: object,
    blocking_codes: object,
    unresolved_relation: str,
    suggested_inspection: str,
    handles: object = "",
    snapshot: Mapping[str, object] | None = None,
    pipeline_version: str = "",
    generated_at: str = "",
) -> dict[str, str]:
    basis = _basis_fingerprint(
        subject_ref=subject_ref,
        current_role=current_role,
        source_refs=source_refs,
        grounds=question_code,
        blocks=blocking_codes,
        snapshot=snapshot,
    )
    return {
        "schema_version": STEWARDSHIP_TRANSITION_PREVIEW_SCHEMA_VERSION,
        "pipeline_version": pipeline_version,
        "generated_at": generated_at,
        "debug_row_id": _debug_id(subject_ref, question_code, chunk_ref),
        "subject_ref": subject_ref,
        "subject_kind": subject_kind,
        "registered_project_ref": project_ref,
        "registered_chunk_ref": chunk_ref,
        "current_role": current_role or "unknown_role",
        "question_code": question_code,
        "question": question,
        "supporting_source_refs": _join_values([source_refs]),
        "blocking_codes": _join_values([blocking_codes]),
        "unresolved_relation": unresolved_relation,
        "suggested_inspection": suggested_inspection,
        "proposal_basis_fingerprint": basis,
        "mutation_allowed": "no",
        "token_spend_allowed": "no",
        "apply_allowed": "no",
        "handles": _join_values([handles, "S3-LH-070"]),
        "notes_code": "stewardship_transition_debug_question",
    }


def _merge_proposals(rows: Sequence[Mapping[str, object]]) -> list[dict[str, str]]:
    """Merge repeated grounds for the same subject/movement without collapsing subjects."""
    merged: dict[str, dict[str, str]] = {}
    for source in rows:
        proposal_id = _safe_text(source, "proposal_id")
        if proposal_id not in merged:
            merged[proposal_id] = {key: str(value or "") for key, value in source.items()}
            continue
        target = merged[proposal_id]
        for field in (
            "supporting_ground_codes",
            "supporting_source_refs",
            "blocking_codes",
            "preservation_obligations",
            "handles",
        ):
            target[field] = _join_values([target.get(field, ""), _safe_text(source, field)])
        if _safe_text(source, "requires_human_or_assistant_judgment") == "yes":
            target["requires_human_or_assistant_judgment"] = "yes"
            target["required_judgment_code"] = _join_values([
                target.get("required_judgment_code", ""),
                _safe_text(source, "required_judgment_code"),
            ])
            target["judgment_question"] = _join_values([
                target.get("judgment_question", ""),
                _safe_text(source, "judgment_question"),
            ])
        if PREVIEW_STATE_PRIORITY.get(_safe_text(source, "preview_state"), 0) > PREVIEW_STATE_PRIORITY.get(
            target.get("preview_state", ""), 0
        ):
            target["preview_state"] = _safe_text(source, "preview_state")
        target["proposal_basis_fingerprint"] = _basis_fingerprint(
            subject_ref=target.get("subject_ref", ""),
            current_role=target.get("current_role", ""),
            source_refs=target.get("supporting_source_refs", ""),
            grounds=target.get("supporting_ground_codes", ""),
            blocks=target.get("blocking_codes", ""),
            snapshot={
                "movement_code": target.get("movement_code", ""),
                "preview_state": target.get("preview_state", ""),
            },
        )
    return sorted(
        merged.values(),
        key=lambda row: (
            _safe_text(row, "subject_kind"),
            _safe_text(row, "subject_ref"),
            _safe_text(row, "movement_code"),
        ),
    )


def build_report_transition_proposals(
    report_rows: Sequence[Mapping[str, object]],
    *,
    conflict_rows: Sequence[Mapping[str, object]] | None = None,
    cleanup_rows: Sequence[Mapping[str, object]] | None = None,
    pipeline_version: str = "",
    generated_at: str = "",
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Derive report stewardship proposals while preserving historical outputs."""
    conflicts_by_id: dict[str, list[Mapping[str, object]]] = {}
    conflicts_by_path: dict[str, list[Mapping[str, object]]] = {}
    for row in conflict_rows or []:
        conflicts_by_id.setdefault(_safe_text(row, "report_row_id"), []).append(row)
        conflicts_by_path.setdefault(_safe_text(row, "report_path"), []).append(row)

    cleanup_by_id = {
        _safe_text(row, "subject_id"): row
        for row in cleanup_rows or []
        if _safe_text(row, "subject_kind") == "report"
    }
    cleanup_by_path = {
        _safe_text(row, "subject_path"): row
        for row in cleanup_rows or []
        if _safe_text(row, "subject_kind") == "report"
    }

    proposals: list[dict[str, str]] = []
    debug: list[dict[str, str]] = []
    for row in report_rows:
        report_id = _safe_text(row, "report_row_id")
        subject_ref = _safe_text(row, "report_path") or _safe_text(row, "report_name")
        if not subject_ref:
            continue
        project_ref = _safe_text(row, "project_id")
        lineage = _safe_text(row, "lineage_state") or "unknown_producer"
        conflicts = conflicts_by_id.get(report_id, []) + conflicts_by_path.get(subject_ref, [])
        cleanup = cleanup_by_id.get(report_id) or cleanup_by_path.get(subject_ref) or {}
        superseded_by = _safe_text(row, "superseded_by")
        supersedes = _safe_text(row, "supersedes")
        missing_refs = _safe_text(row, "missing_path_reference_count")
        legacy_refs = _safe_text(row, "legacy_source_reference_count")
        retention = _safe_text(row, "retention_value")
        source_refs = _join_values([
            report_id,
            subject_ref,
            *(_safe_text(item, "conflict_id") for item in conflicts),
            _safe_text(cleanup, "cleanup_candidate_id"),
        ])
        snapshot = {
            "lineage_state": lineage,
            "superseded_by": superseded_by,
            "supersedes": supersedes,
            "retention_value": retention,
            "information_equivalence": _safe_text(row, "information_equivalence"),
            "regenerable_state": _safe_text(row, "regenerable_state"),
            "missing_path_reference_count": missing_refs,
            "legacy_source_reference_count": legacy_refs,
            "content_fingerprint": _safe_text(row, "content_fingerprint"),
        }

        if superseded_by or supersedes or lineage == "superseded":
            proposals.append(_proposal(
                subject_ref=subject_ref,
                subject_kind="report",
                project_ref=project_ref,
                chunk_ref="",
                current_role=lineage,
                movement_family=StewardshipMovementFamily.CLEANUP,
                movement_code="record_supersession",
                supporting_ground_codes=_join_values([
                    "report_lineage_relation_observed",
                    "superseded_by_present" if superseded_by else "",
                    "supersedes_present" if supersedes else "",
                    "lineage_state_superseded" if lineage == "superseded" else "",
                ]),
                supporting_source_refs=source_refs,
                preservation_obligations="retain_immutable_report;retain_producer_and_input_lineage",
                authority_effect="record_successor_relation_without_retirement",
                visibility_effect="retain_with_successor_context",
                material_effect="preserve_current_material",
                reversibility_class="reconstruction_dependent",
                handles=_join_values([_safe_text(row, "handles"), "S3-LH-059"]),
                snapshot=snapshot,
                pipeline_version=pipeline_version,
                generated_at=generated_at,
            ))

        if lineage in {"historical", "superseded"} or retention in {
            "high",
            "review",
            "unknown_until_role_and_lineage_proven",
        }:
            proposals.append(_proposal(
                subject_ref=subject_ref,
                subject_kind="report",
                project_ref=project_ref,
                chunk_ref="",
                current_role=lineage,
                movement_family=StewardshipMovementFamily.CLEANUP,
                movement_code="preserve_as_history",
                supporting_ground_codes=_join_values([
                    f"lineage_state_{lineage}",
                    f"retention_value_{retention}" if retention else "",
                ]),
                supporting_source_refs=source_refs,
                preservation_obligations="retain_report_bytes;retain_registry_lineage;retain_patch_references",
                visibility_effect="historical_route_not_default_authority",
                authority_effect="historical_role_only",
                material_effect="preserve_current_material",
                reversibility_class="reconstruction_dependent",
                handles=_join_values([_safe_text(row, "handles"), "S3-LH-056", "S3-LH-059"]),
                snapshot=snapshot,
                pipeline_version=pipeline_version,
                generated_at=generated_at,
            ))

        stale_like = (
            lineage in {"stale_candidate", "incomplete", "unknown_producer", "historical", "superseded"}
            or missing_refs not in {"", "0"}
            or legacy_refs not in {"", "0"}
        )
        if stale_like:
            blocks = []
            if lineage in {"unknown_producer", "incomplete"}:
                blocks.append("report_authority_or_producer_unresolved")
            if conflicts:
                blocks.append("conflicting_authority_requires_resolution")
            proposals.append(_proposal(
                subject_ref=subject_ref,
                subject_kind="report",
                project_ref=project_ref,
                chunk_ref="",
                current_role=lineage,
                movement_family=StewardshipMovementFamily.CLEANUP,
                movement_code="suppress_default_routing",
                supporting_ground_codes=_join_values([
                    f"lineage_state_{lineage}",
                    "missing_path_references_observed" if missing_refs not in {"", "0"} else "",
                    "legacy_path_references_observed" if legacy_refs not in {"", "0"} else "",
                ]),
                supporting_source_refs=source_refs,
                blocking_codes=blocks,
                preservation_obligations="retain_report_bytes;retain_lineage;retain_current_authority_until_decision",
                required_judgment_code="judge_default_routing_role",
                judgment_question="Should this report leave default routing while remaining available for history and challenge?",
                visibility_effect="candidate_suppression_from_default_routing",
                authority_effect="unchanged_until_judgment",
                material_effect="preserve_current_material",
                reversibility_class="reversible_if_routing_and_lineage_record_preserved",
                handles=_join_values([_safe_text(row, "handles"), "S3-LH-058", "S3-LH-059"]),
                snapshot=snapshot,
                pipeline_version=pipeline_version,
                generated_at=generated_at,
            ))

        if conflicts or lineage == "conflicting":
            conflict_types = _join_values(_safe_text(item, "conflict_type") for item in conflicts)
            proposals.append(_proposal(
                subject_ref=subject_ref,
                subject_kind="report",
                project_ref=project_ref,
                chunk_ref="",
                current_role=lineage,
                movement_family=StewardshipMovementFamily.CLEANUP,
                movement_code="retire_authority",
                supporting_ground_codes=_join_values([
                    "report_conflict_observed",
                    conflict_types,
                ]),
                supporting_source_refs=source_refs,
                blocking_codes="conflicting_authority_requires_resolution",
                preservation_obligations="retain_conflicting_reports;retain_conflict_record;record_successor_or_unresolved_authority",
                required_judgment_code="resolve_report_authority_conflict",
                judgment_question="Which report, if any, should remain authoritative, and what evidence supports that decision?",
                authority_effect="candidate_authority_retirement",
                visibility_effect="retain_conflict_visibility",
                material_effect="preserve_current_material",
                reversibility_class="reversible_if_previous_authority_and_lineage_preserved",
                handles=_join_values([_safe_text(row, "handles"), "S3-LH-059"]),
                snapshot=snapshot,
                pipeline_version=pipeline_version,
                generated_at=generated_at,
            ))

        if cleanup:
            blocks = []
            if _safe_text(row, "information_equivalence") not in {
                "proven",
                "equivalent_proven",
            }:
                blocks.append("information_equivalence_not_proven")
            if _safe_text(row, "downstream_consumers"):
                blocks.append("downstream_consumers_require_review")
            if lineage in {"conflicting", "unknown_producer", "incomplete"}:
                blocks.append("report_authority_or_lineage_unresolved")
            proposals.append(_proposal(
                subject_ref=subject_ref,
                subject_kind="report",
                project_ref=project_ref,
                chunk_ref="",
                current_role=lineage,
                movement_family=StewardshipMovementFamily.CLEANUP,
                movement_code="review_material_removal",
                supporting_ground_codes=_join_values([
                    "architecture16_cleanup_risk_candidate",
                    _safe_text(cleanup, "classification"),
                    _safe_text(cleanup, "cleanup_risk_state"),
                ]),
                supporting_source_refs=source_refs,
                blocking_codes=blocks,
                preservation_obligations="retain_exact_lineage;retain_authority_decision;verify_reconstruction_equivalence_before_any_future_removal",
                required_judgment_code="judge_report_retention_and_reconstruction",
                judgment_question="Would future removal preserve equivalent information, authority history, and all required dependencies?",
                visibility_effect="unchanged_by_preview",
                authority_effect="unchanged_by_preview",
                material_effect="future_material_removal_under_review",
                reversibility_class="irreversible_or_unknown",
                handles=_join_values([_safe_text(row, "handles"), _safe_text(cleanup, "handles"), "S3-LH-058"]),
                snapshot=snapshot,
                pipeline_version=pipeline_version,
                generated_at=generated_at,
            ))

        subject_has_proposal = any(
            _safe_text(item, "subject_ref") == subject_ref for item in proposals
        )
        if lineage == "unknown_producer" and not subject_has_proposal:
            debug.append(_debug_question(
                subject_ref=subject_ref,
                subject_kind="report",
                project_ref=project_ref,
                chunk_ref="",
                current_role=lineage,
                question_code="source_report_relation_incomplete",
                question="Which command/version produced this report, and which exact inputs made it authoritative?",
                source_refs=source_refs,
                blocking_codes="producer_or_input_lineage_missing",
                unresolved_relation="report_to_producer_and_input_lineage",
                suggested_inspection="inspect_report_registry_version_notes_and_input_surfaces",
                handles=_safe_text(row, "handles"),
                snapshot=snapshot,
                pipeline_version=pipeline_version,
                generated_at=generated_at,
            ))

    return _merge_proposals(proposals), debug


def build_evidence_transition_proposals(
    evidence_rows: Sequence[Mapping[str, object]],
    *,
    relationship_rows: Sequence[Mapping[str, object]] | None = None,
    cleanup_rows: Sequence[Mapping[str, object]] | None = None,
    pipeline_version: str = "",
    generated_at: str = "",
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Derive evidence stewardship proposals without hash-based identity collapse."""
    relationships_by_id: dict[str, list[Mapping[str, object]]] = {}
    for row in relationship_rows or []:
        relationships_by_id.setdefault(_safe_text(row, "left_evidence_row_id"), []).append(row)
        relationships_by_id.setdefault(_safe_text(row, "right_evidence_row_id"), []).append(row)
    cleanup_by_id = {
        _safe_text(row, "subject_id"): row
        for row in cleanup_rows or []
        if _safe_text(row, "subject_kind") == "evidence"
    }
    cleanup_by_path = {
        _safe_text(row, "subject_path"): row
        for row in cleanup_rows or []
        if _safe_text(row, "subject_kind") == "evidence"
    }

    proposals: list[dict[str, str]] = []
    debug: list[dict[str, str]] = []
    for row in evidence_rows:
        evidence_id = _safe_text(row, "evidence_row_id")
        subject_ref = _safe_text(row, "artifact_path") or evidence_id
        if not subject_ref:
            continue
        project_ref = _safe_text(row, "project_id")
        chunk_ref = _safe_text(row, "chunk_id")
        role = _safe_text(row, "stewardship_state") or _safe_text(row, "evidence_role")
        relationships = relationships_by_id.get(evidence_id, [])
        cleanup = cleanup_by_id.get(evidence_id) or cleanup_by_path.get(subject_ref) or {}
        source_refs = _join_values([
            evidence_id,
            subject_ref,
            *(_safe_text(item, "relationship_id") for item in relationships),
            _safe_text(cleanup, "cleanup_candidate_id"),
        ])
        snapshot = {
            "stewardship_state": _safe_text(row, "stewardship_state"),
            "evidence_role": _safe_text(row, "evidence_role"),
            "duplicate_classification": _safe_text(row, "duplicate_classification"),
            "conflict_state": _safe_text(row, "conflict_state"),
            "retention_value": _safe_text(row, "retention_value"),
            "content_fingerprint": _safe_text(row, "content_fingerprint"),
            "source_workflow": _safe_text(row, "source_workflow"),
        }

        if role in {"unregistered_evidence", "unknown_role"}:
            debug.append(_debug_question(
                subject_ref=subject_ref,
                subject_kind="evidence",
                project_ref=project_ref,
                chunk_ref=chunk_ref,
                current_role=role,
                question_code=(
                    "outside_register_orphan_deferred"
                    if role == "unregistered_evidence"
                    else "unknown_current_role"
                ),
                question=(
                    "Which registered project/chunk, if any, owns this artifact, and what provenance supports that relation?"
                    if role == "unregistered_evidence"
                    else "What evidentiary role does this artifact carry, and which report or practice depends on it?"
                ),
                source_refs=source_refs,
                blocking_codes="registered_identity_or_evidence_role_unresolved",
                unresolved_relation="artifact_to_registered_identity_and_evidence_role",
                suggested_inspection="inspect_nomenclature_source_workflow_manifest_and_report_references",
                handles=_join_values([_safe_text(row, "handles"), "S3-LH-069"]),
                snapshot=snapshot,
                pipeline_version=pipeline_version,
                generated_at=generated_at,
            ))
            continue

        if role in {"historical_evidence", "duplicate_candidate"} or _safe_text(
            row, "retention_value"
        ) in {"high", "review", "unknown_until_role_and_lineage_proven"}:
            proposals.append(_proposal(
                subject_ref=subject_ref,
                subject_kind="evidence",
                project_ref=project_ref,
                chunk_ref=chunk_ref,
                current_role=role,
                movement_family=StewardshipMovementFamily.CLEANUP,
                movement_code="preserve_as_history",
                supporting_ground_codes=_join_values([
                    f"stewardship_state_{role}",
                    f"retention_value_{_safe_text(row, 'retention_value')}",
                    "content_match_does_not_define_identity" if relationships else "",
                ]),
                supporting_source_refs=source_refs,
                preservation_obligations="retain_provenance;retain_evidence_role;retain_source_workflow_and_report_dependencies",
                visibility_effect="historical_or_supporting_route_only",
                authority_effect="unchanged_by_preview",
                evidence_effect="preserve_evidentiary_context",
                material_effect="preserve_current_material",
                reversibility_class="reconstruction_dependent",
                handles=_join_values([_safe_text(row, "handles"), "S3-LH-056", "S3-LH-057", "S3-LH-069"]),
                snapshot=snapshot,
                pipeline_version=pipeline_version,
                generated_at=generated_at,
            ))

        duplicate_like = (
            role == "duplicate_candidate"
            or _safe_text(row, "duplicate_classification")
            not in {"", "not_content_duplicate_observed"}
        )
        if duplicate_like:
            role_mismatch = any(
                _safe_text(item, "evidence_role_match") not in {"yes", "same", "match"}
                for item in relationships
            )
            blocks = ["evidentiary_role_not_proven_equivalent"] if role_mismatch else []
            proposals.append(_proposal(
                subject_ref=subject_ref,
                subject_kind="evidence",
                project_ref=project_ref,
                chunk_ref=chunk_ref,
                current_role=role,
                movement_family=StewardshipMovementFamily.CLEANUP,
                movement_code="suppress_default_routing",
                supporting_ground_codes=_join_values([
                    "duplicate_relationship_requires_role_review",
                    _safe_text(row, "duplicate_classification"),
                ]),
                supporting_source_refs=source_refs,
                blocking_codes=blocks,
                preservation_obligations="retain_each_provenance_chain;retain_at_least_one_authoritative_route;retain_relationship_record",
                required_judgment_code="judge_duplicate_evidentiary_role",
                judgment_question="Do these artifacts perform the same evidentiary role, or only share content?",
                visibility_effect="candidate_suppression_from_default_routing",
                authority_effect="unchanged_until_role_judgment",
                evidence_effect="preserve_distinct_provenance",
                material_effect="preserve_current_material",
                reversibility_class="reversible_if_routing_and_provenance_preserved",
                handles=_join_values([_safe_text(row, "handles"), "S3-LH-057", "S3-LH-069"]),
                snapshot=snapshot,
                pipeline_version=pipeline_version,
                generated_at=generated_at,
            ))

        if role == "conflicting_evidence" or _safe_text(row, "conflict_state") not in {
            "",
            "no_conflict_observed",
        }:
            proposals.append(_proposal(
                subject_ref=subject_ref,
                subject_kind="evidence",
                project_ref=project_ref,
                chunk_ref=chunk_ref,
                current_role=role,
                movement_family=StewardshipMovementFamily.CLEANUP,
                movement_code="retire_authority",
                supporting_ground_codes=_join_values([
                    "evidence_conflict_observed",
                    _safe_text(row, "conflict_state"),
                ]),
                supporting_source_refs=source_refs,
                blocking_codes="conflicting_evidence_requires_resolution",
                preservation_obligations="retain_all_conflicting_artifacts;retain_conflict_basis;record_any_future_authority_decision",
                required_judgment_code="resolve_evidence_authority_conflict",
                judgment_question="Which evidentiary claim is supportable, and what should remain visible for later challenge?",
                authority_effect="candidate_authority_retirement",
                evidence_effect="retain_conflict_visibility",
                material_effect="preserve_current_material",
                reversibility_class="reversible_if_previous_authority_and_provenance_preserved",
                handles=_join_values([_safe_text(row, "handles"), "S3-LH-057"]),
                snapshot=snapshot,
                pipeline_version=pipeline_version,
                generated_at=generated_at,
            ))

        if cleanup:
            blocks = []
            if _safe_text(row, "retention_value") in {
                "high",
                "unknown_until_role_and_lineage_proven",
            }:
                blocks.append("high_or_unresolved_retention_value")
            if _safe_text(row, "report_dependencies"):
                blocks.append("report_dependencies_require_review")
            if role in {"active_evidence", "conflicting_evidence"}:
                blocks.append("active_or_conflicting_evidence_role")
            proposals.append(_proposal(
                subject_ref=subject_ref,
                subject_kind="evidence",
                project_ref=project_ref,
                chunk_ref=chunk_ref,
                current_role=role,
                movement_family=StewardshipMovementFamily.CLEANUP,
                movement_code="review_material_removal",
                supporting_ground_codes=_join_values([
                    "architecture16_cleanup_risk_candidate",
                    _safe_text(cleanup, "classification"),
                    _safe_text(cleanup, "cleanup_risk_state"),
                ]),
                supporting_source_refs=source_refs,
                blocking_codes=blocks,
                preservation_obligations="retain_provenance_and_event_history;retain_required_report_dependencies;verify_reconstruction_before_any_future_removal",
                required_judgment_code="judge_evidence_retention_and_reconstruction",
                judgment_question="Would future removal preserve the artifact's evidentiary role, provenance, and recovery value?",
                evidence_effect="unchanged_until_judgment",
                material_effect="future_material_removal_under_review",
                reversibility_class="irreversible_or_unknown",
                handles=_join_values([_safe_text(row, "handles"), _safe_text(cleanup, "handles"), "S3-LH-056", "S3-LH-057"]),
                snapshot=snapshot,
                pipeline_version=pipeline_version,
                generated_at=generated_at,
            ))

    return _merge_proposals(proposals), debug


def build_registered_return_transition_proposals(
    practice_rows: Sequence[Mapping[str, object]],
    *,
    manual_deposit_rows: Sequence[Mapping[str, object]] | None = None,
    patch_staging_rows: Sequence[Mapping[str, object]] | None = None,
    external_orphan_rows: Sequence[Mapping[str, object]] | None = None,
    pipeline_version: str = "",
    generated_at: str = "",
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Preview registered correspondence/evidence/coverage/normalization separately."""
    manual_by_chunk = {
        _safe_text(row, "chunk_id"): row
        for row in manual_deposit_rows or []
        if _safe_text(row, "chunk_id")
    }
    manual_by_id = {
        _safe_text(row, "deposit_candidate_id"): row
        for row in manual_deposit_rows or []
        if _safe_text(row, "deposit_candidate_id")
    }
    stages_by_candidate: dict[str, list[Mapping[str, object]]] = {}
    stages_by_chunk: dict[str, list[Mapping[str, object]]] = {}
    for row in patch_staging_rows or []:
        stages_by_candidate.setdefault(_safe_text(row, "candidate_id"), []).append(row)
        stages_by_chunk.setdefault(_safe_text(row, "chunk_id"), []).append(row)

    proposals: list[dict[str, str]] = []
    debug: list[dict[str, str]] = []

    for manual in manual_deposit_rows or []:
        candidate_id = _safe_text(manual, "deposit_candidate_id")
        chunk_ref = _safe_text(manual, "chunk_id")
        project_ref = _safe_text(manual, "project_id")
        subject_ref = f"manual-deposit-candidate:{candidate_id or chunk_ref}"
        source_refs = _join_values([candidate_id, _safe_text(manual, "expected_deposit_surface")])
        snapshot = {
            "registered_status": _safe_text(manual, "registered_status"),
            "current_return_status": _safe_text(manual, "current_return_status"),
            "expected_chunk_identity": _safe_text(manual, "expected_chunk_identity"),
            "expected_deposit_surface": _safe_text(manual, "expected_deposit_surface"),
        }
        proposals.append(_proposal(
            subject_ref=subject_ref,
            subject_kind="registered_return_candidate",
            project_ref=project_ref,
            chunk_ref=chunk_ref,
            current_role="registered_manual_deposit_candidate",
            movement_family=StewardshipMovementFamily.REGISTERED_ADOPTION,
            movement_code="recognize_registered_correspondence",
            supporting_ground_codes="registered_candidate_identity_and_expected_deposit_surface",
            supporting_source_refs=source_refs,
            blocking_codes=(
                "registered_chunk_identity_missing" if not chunk_ref else ""
            ),
            preservation_obligations="retain_candidate_record;retain_source_provenance_when_supplied",
            required_judgment_code="verify_candidate_content_correspondence",
            judgment_question="Does the supplied material actually correspond to this registered chunk, beyond its name or queue identity?",
            evidence_effect="correspondence_only_no_evidence_recognition",
            workflow_reentry_effect="not_available_until_material_and_content_validation",
            location_effect="no_deposit_performed",
            material_effect="no_material_change",
            reversibility_class="reconstruction_dependent",
            handles=_join_values([_safe_text(manual, "handles"), "S3-LH-068"]),
            snapshot=snapshot,
            pipeline_version=pipeline_version,
            generated_at=generated_at,
        ))
        debug.append(_debug_question(
            subject_ref=subject_ref,
            subject_kind="registered_return_candidate",
            project_ref=project_ref,
            chunk_ref=chunk_ref,
            current_role="registered_manual_deposit_candidate",
            question_code="registered_correspondence_content_unverified",
            question="Which content, page-range, and provenance observations would verify this candidate without treating its name as proof?",
            source_refs=source_refs,
            blocking_codes="candidate_only_not_deposited_evidence",
            unresolved_relation="registered_correspondence_to_material_content",
            suggested_inspection="inspect_source_artifact_page_range_required_files_and_provenance",
            handles=_join_values([_safe_text(manual, "handles"), "S3-LH-068"]),
            snapshot=snapshot,
            pipeline_version=pipeline_version,
            generated_at=generated_at,
        ))

        for stage in stages_by_candidate.get(candidate_id, []):
            if _safe_text(stage, "patch_type") != "manual_return_deposit_candidate":
                continue
            stage_state = _safe_text(stage, "stage_state")
            validation = _safe_text(stage, "validation_state")
            blocks = []
            if stage_state != "staged":
                blocks.append("manual_deposit_stage_not_active")
            if validation != "ready_for_future_apply_review":
                blocks.append("manual_deposit_source_not_current_for_review")
            proposals.append(_proposal(
                subject_ref=subject_ref,
                subject_kind="registered_return_candidate",
                project_ref=project_ref or _safe_text(stage, "project_id"),
                chunk_ref=chunk_ref or _safe_text(stage, "chunk_id"),
                current_role="staged_manual_source_reference",
                movement_family=StewardshipMovementFamily.REGISTERED_ADOPTION,
                movement_code="attach_provenance",
                supporting_ground_codes=_join_values([
                    "append_only_patch_stage_source_reference",
                    _safe_text(stage, "source_validation_state"),
                ]),
                supporting_source_refs=_join_values([
                    source_refs,
                    _safe_text(stage, "stage_id"),
                    _safe_text(stage, "source_reference"),
                ]),
                blocking_codes=blocks,
                preservation_obligations="retain_stage_event;retain_source_reference_and_fingerprint;retain_candidate_identity",
                required_judgment_code="verify_source_provenance_scope",
                judgment_question="Is this source provenance sufficient for later material validation and deposit review?",
                evidence_effect="provenance_reference_only_no_evidence_recognition",
                workflow_reentry_effect="not_available_until_future_apply_and_validation",
                location_effect="no_deposit_performed",
                material_effect="no_material_change",
                reversibility_class="reconstruction_dependent",
                handles=_join_values([_safe_text(stage, "handles"), "S3-LH-061", "S3-LH-064", "S3-LH-068"]),
                snapshot={
                    **snapshot,
                    "stage_id": _safe_text(stage, "stage_id"),
                    "stage_state": stage_state,
                    "validation_state": validation,
                    "source_recorded_fingerprint": _safe_text(stage, "source_recorded_fingerprint"),
                    "source_current_fingerprint": _safe_text(stage, "source_current_fingerprint"),
                },
                pipeline_version=pipeline_version,
                generated_at=generated_at,
            ))

    for row in practice_rows:
        chunk_ref = _safe_text(row, "chunk_id")
        project_ref = _safe_text(row, "project_id")
        subject_ref = f"registered-chunk:{chunk_ref}" if chunk_ref else "registered-chunk:unknown"
        artifact_claim = _safe_text(row, "artifact_claim")
        coverage_state = _safe_text(row, "coverage_proof_state")
        normalization_state = _safe_text(row, "normalization_practice_state")
        contradictions = _safe_text(row, "contradiction_codes")
        practice_mode = _safe_text(row, "practice_mode")
        source_refs = _join_values([
            _safe_text(row, "return_practice_row_id"),
            _safe_text(row, "manual_deposit_candidate_id"),
            _safe_text(row, "patch_candidate_id"),
            *(_safe_text(stage, "stage_id") for stage in stages_by_chunk.get(chunk_ref, [])),
        ])
        snapshot = {
            "artifact_claim": artifact_claim,
            "coverage_proof_state": coverage_state,
            "normalization_practice_state": normalization_state,
            "contradiction_codes": contradictions,
            "manual_deposit_evidence_status": _safe_text(row, "manual_deposit_evidence_status"),
            "practice_mode": practice_mode,
            "confidence": _safe_text(row, "confidence"),
        }

        if not chunk_ref:
            debug.append(_debug_question(
                subject_ref=subject_ref,
                subject_kind="registered_return",
                project_ref=project_ref,
                chunk_ref="",
                current_role=artifact_claim or "unknown_role",
                question_code="registered_chunk_identity_missing",
                question="Which registered chunk owns this return-practice observation?",
                source_refs=source_refs,
                blocking_codes="registered_chunk_identity_missing",
                unresolved_relation="practice_row_to_registered_chunk",
                suggested_inspection="inspect_return_stewardship_and_nomenclature_reports",
                handles=_safe_text(row, "handles"),
                snapshot=snapshot,
                pipeline_version=pipeline_version,
                generated_at=generated_at,
            ))
            continue

        if contradictions or practice_mode == "debugging":
            debug.append(_debug_question(
                subject_ref=subject_ref,
                subject_kind="registered_return",
                project_ref=project_ref,
                chunk_ref=chunk_ref,
                current_role=artifact_claim or "unknown_role",
                question_code="coverage_and_normalization_contradiction",
                question=_safe_text(row, "next_debugging_question") or (
                    "Which material, page-coverage, or normalization observation contradicts the current registered claim?"
                ),
                source_refs=source_refs,
                blocking_codes=_join_values([contradictions, "practice_debugging_required"]),
                unresolved_relation="material_return_to_coverage_and_normalization_proof",
                suggested_inspection="inspect_return_practice_coverage_proof_and_normalization_inputs",
                handles=_join_values([_safe_text(row, "handles"), "S3-LH-054", "S3-LH-070"]),
                snapshot=snapshot,
                pipeline_version=pipeline_version,
                generated_at=generated_at,
            ))

        material_claims = {
            "normalized_evidence_present",
            "valid_registered_artifact",
            "registered_return_available",
        }
        material_present = artifact_claim in material_claims
        candidate_only = _safe_text(row, "manual_deposit_evidence_status") == (
            "candidate_only_not_deposited_evidence"
        )
        common_blocks = _join_values([
            contradictions,
            "candidate_only_not_deposited_evidence" if candidate_only and not material_present else "",
        ])

        if material_present:
            proposals.append(_proposal(
                subject_ref=subject_ref,
                subject_kind="registered_return",
                project_ref=project_ref,
                chunk_ref=chunk_ref,
                current_role=artifact_claim,
                movement_family=StewardshipMovementFamily.REGISTERED_ADOPTION,
                movement_code="recognize_as_evidence",
                supporting_ground_codes=_join_values([
                    f"artifact_claim_{artifact_claim}",
                    _safe_text(row, "artifact_proof_basis"),
                ]),
                supporting_source_refs=source_refs,
                blocking_codes=common_blocks,
                preservation_obligations="retain_material_return_provenance;retain_validation_basis;retain_prior_evidence_state",
                required_judgment_code="judge_registered_evidence_recognition",
                judgment_question="Does the observed artifact carry sufficient identity, content, and provenance proof to be recognized as evidence?",
                evidence_effect="candidate_registered_evidence_recognition",
                workflow_reentry_effect="separate_coverage_and_normalization_review_required",
                location_effect="no_material_move",
                material_effect="preserve_current_material",
                reversibility_class="reversible_if_provenance_and_previous_claim_preserved",
                handles=_join_values([_safe_text(row, "handles"), "S3-LH-068"]),
                snapshot=snapshot,
                pipeline_version=pipeline_version,
                generated_at=generated_at,
            ))

        if coverage_state in {
            "coverage_proven",
            "coverage_pending_normalization",
            "coverage_needs_page_proof",
        }:
            blocks = [common_blocks]
            if coverage_state != "coverage_proven":
                blocks.append("coverage_proof_not_complete")
            proposals.append(_proposal(
                subject_ref=subject_ref,
                subject_kind="registered_return",
                project_ref=project_ref,
                chunk_ref=chunk_ref,
                current_role=coverage_state,
                movement_family=StewardshipMovementFamily.REGISTERED_ADOPTION,
                movement_code="consider_for_coverage",
                supporting_ground_codes=_join_values([
                    f"coverage_state_{coverage_state}",
                    _safe_text(row, "coverage_proof_basis"),
                ]),
                supporting_source_refs=source_refs,
                blocking_codes=blocks,
                preservation_obligations="retain_page_coverage_basis;retain_material_evidence_reference;retain_contradiction_history",
                required_judgment_code="judge_coverage_claim_scope",
                judgment_question="Does the available page and material proof justify this exact coverage claim?",
                evidence_effect="coverage_consideration_only",
                workflow_reentry_effect="no_reentry_implied",
                material_effect="preserve_current_material",
                reversibility_class="reversible_if_claim_basis_and_previous_state_preserved",
                handles=_join_values([_safe_text(row, "handles"), "S3-LH-051", "S3-LH-068"]),
                snapshot=snapshot,
                pipeline_version=pipeline_version,
                generated_at=generated_at,
            ))

        if normalization_state in {
            "normalization_ready_registered_return",
            "normalization_complete",
        }:
            blocks = [common_blocks]
            if normalization_state != "normalization_complete" and not _safe_text(
                row, "normalization_input_contract"
            ):
                blocks.append("normalization_input_contract_missing")
            proposals.append(_proposal(
                subject_ref=subject_ref,
                subject_kind="registered_return",
                project_ref=project_ref,
                chunk_ref=chunk_ref,
                current_role=normalization_state,
                movement_family=StewardshipMovementFamily.REGISTERED_ADOPTION,
                movement_code="consider_for_normalization",
                supporting_ground_codes=_join_values([
                    f"normalization_state_{normalization_state}",
                    _safe_text(row, "normalization_input_contract"),
                    _safe_text(row, "normalization_output_contract"),
                ]),
                supporting_source_refs=source_refs,
                blocking_codes=blocks,
                preservation_obligations="retain_raw_return;retain_normalization_contract;retain_prior_normalized_outputs_and_evidence",
                required_judgment_code="judge_normalization_entry",
                judgment_question="Are the declared inputs and preservation obligations sufficient for a later normalization movement?",
                evidence_effect="normalization_consideration_only",
                workflow_reentry_effect="no_reentry_implied",
                location_effect="no_normalization_or_move_performed",
                material_effect="preserve_current_material",
                reversibility_class="reversible_if_raw_return_and_previous_outputs_preserved",
                handles=_join_values([_safe_text(row, "handles"), "S3-LH-053", "S3-LH-068"]),
                snapshot=snapshot,
                pipeline_version=pipeline_version,
                generated_at=generated_at,
            ))

        ready_for_reentry = (
            coverage_state == "coverage_proven"
            and normalization_state == "normalization_complete"
            and not contradictions
        )
        staged_status_rows = [
            stage
            for stage in stages_by_chunk.get(chunk_ref, [])
            if _safe_text(stage, "patch_type") == "status_override_candidate"
        ]
        if ready_for_reentry or staged_status_rows:
            blocks = []
            if not ready_for_reentry:
                blocks.append("coverage_or_normalization_not_complete")
            if staged_status_rows:
                blocks.append("staged_intention_not_applied")
            proposals.append(_proposal(
                subject_ref=subject_ref,
                subject_kind="registered_return",
                project_ref=project_ref,
                chunk_ref=chunk_ref,
                current_role=_join_values([coverage_state, normalization_state]),
                movement_family=StewardshipMovementFamily.REGISTERED_ADOPTION,
                movement_code="consider_workflow_reentry",
                supporting_ground_codes=_join_values([
                    "coverage_and_normalization_complete" if ready_for_reentry else "",
                    "status_patch_stage_reference_present" if staged_status_rows else "",
                ]),
                supporting_source_refs=_join_values([
                    source_refs,
                    *(_safe_text(stage, "stage_id") for stage in staged_status_rows),
                ]),
                blocking_codes=blocks,
                preservation_obligations="retain_previous_status;retain_patch_stage_history;retain_coverage_and_normalization_basis",
                required_judgment_code="judge_workflow_reentry",
                judgment_question="Should this registered chunk re-enter the automatic chain under the current proof and patch history?",
                workflow_reentry_effect="candidate_future_workflow_reentry",
                authority_effect="no_status_change_by_preview",
                material_effect="preserve_current_material",
                reversibility_class="reversible_if_previous_status_and_basis_preserved",
                handles=_join_values([_safe_text(row, "handles"), "S3-LH-061", "S3-LH-063", "S3-LH-068"]),
                snapshot=snapshot,
                pipeline_version=pipeline_version,
                generated_at=generated_at,
            ))

    for row in external_orphan_rows or []:
        subject_ref = _safe_text(row, "source_group") or _safe_text(row, "deferred_row_id")
        debug.append(_debug_question(
            subject_ref=subject_ref,
            subject_kind="outside_register_artifact_group",
            project_ref=_safe_text(row, "project_id"),
            chunk_ref="",
            current_role="outside_register_adoption_deferred",
            question_code="outside_register_orphan_deferred",
            question="How could this outside-register material be identified, named, registered, and related to reports without guessing ownership?",
            source_refs=_join_values([
                _safe_text(row, "deferred_row_id"),
                _safe_text(row, "source_group"),
            ]),
            blocking_codes="outside_register_identity_and_report_registration_unresolved",
            unresolved_relation="outside_artifact_to_project_chunk_and_report_registration",
            suggested_inspection="defer_until_port_detection_nomenclature_and_registration_contract_exist",
            handles=_join_values([_safe_text(row, "handles"), "S3-LH-050", "S3-LH-070"]),
            snapshot={
                "identity_match_status": _safe_text(row, "identity_match_status"),
                "adoption_boundary": _safe_text(row, "adoption_boundary"),
                "required_future_forms": _safe_text(row, "required_future_forms"),
            },
            pipeline_version=pipeline_version,
            generated_at=generated_at,
        ))

    return _merge_proposals(proposals), debug


def build_stewardship_transition_debug_rows(
    debug_rows: Sequence[Mapping[str, object]],
) -> list[dict[str, str]]:
    """Deduplicate identical questions without merging distinct subject identities."""
    out: dict[str, dict[str, str]] = {}
    for row in debug_rows:
        row_id = _safe_text(row, "debug_row_id")
        if row_id not in out:
            out[row_id] = {key: str(value or "") for key, value in row.items()}
            continue
        current = out[row_id]
        current["supporting_source_refs"] = _join_values([
            current.get("supporting_source_refs", ""),
            _safe_text(row, "supporting_source_refs"),
        ])
        current["blocking_codes"] = _join_values([
            current.get("blocking_codes", ""),
            _safe_text(row, "blocking_codes"),
        ])
        current["handles"] = _join_values([
            current.get("handles", ""),
            _safe_text(row, "handles"),
        ])
    return sorted(
        out.values(),
        key=lambda row: (
            _safe_text(row, "subject_kind"),
            _safe_text(row, "subject_ref"),
            _safe_text(row, "question_code"),
        ),
    )


def summarize_stewardship_transition_rows(
    proposal_rows: Sequence[Mapping[str, object]],
    debug_rows: Sequence[Mapping[str, object]],
    *,
    pipeline_version: str = "",
    generated_at: str = "",
) -> list[dict[str, str]]:
    counts: dict[str, int] = {
        "proposal_total": len(proposal_rows),
        "debug_question_total": len(debug_rows),
    }
    for row in proposal_rows:
        for key in (
            f"movement:{_safe_text(row, 'movement_code')}",
            f"family:{_safe_text(row, 'movement_family')}",
            f"preview_state:{_safe_text(row, 'preview_state')}",
            f"subject_kind:{_safe_text(row, 'subject_kind')}",
        ):
            counts[key] = counts.get(key, 0) + 1
    for row in debug_rows:
        key = f"debug:{_safe_text(row, 'question_code')}"
        counts[key] = counts.get(key, 0) + 1

    return [
        {
            "schema_version": STEWARDSHIP_TRANSITION_PREVIEW_SCHEMA_VERSION,
            "pipeline_version": pipeline_version,
            "generated_at": generated_at,
            "summary_key": key,
            "summary_value": str(value),
            "row_count": str(value),
            "notes": "registered_stewardship_transition_preview_report_only",
        }
        for key, value in sorted(counts.items())
    ]


def build_stewardship_transition_report_set(
    *,
    evidence_rows: Sequence[Mapping[str, object]] | None = None,
    relationship_rows: Sequence[Mapping[str, object]] | None = None,
    report_rows: Sequence[Mapping[str, object]] | None = None,
    conflict_rows: Sequence[Mapping[str, object]] | None = None,
    cleanup_rows: Sequence[Mapping[str, object]] | None = None,
    practice_rows: Sequence[Mapping[str, object]] | None = None,
    manual_deposit_rows: Sequence[Mapping[str, object]] | None = None,
    patch_staging_rows: Sequence[Mapping[str, object]] | None = None,
    external_orphan_rows: Sequence[Mapping[str, object]] | None = None,
    pipeline_version: str = "",
    generated_at: str = "",
) -> dict[str, list[dict[str, str]]]:
    """Build all Architecture.18 outputs from Architecture.14-17 report rows."""
    report_proposals, report_debug = build_report_transition_proposals(
        report_rows or [],
        conflict_rows=conflict_rows or [],
        cleanup_rows=cleanup_rows or [],
        pipeline_version=pipeline_version,
        generated_at=generated_at,
    )
    evidence_proposals, evidence_debug = build_evidence_transition_proposals(
        evidence_rows or [],
        relationship_rows=relationship_rows or [],
        cleanup_rows=cleanup_rows or [],
        pipeline_version=pipeline_version,
        generated_at=generated_at,
    )
    registered_proposals, registered_debug = build_registered_return_transition_proposals(
        practice_rows or [],
        manual_deposit_rows=manual_deposit_rows or [],
        patch_staging_rows=patch_staging_rows or [],
        external_orphan_rows=external_orphan_rows or [],
        pipeline_version=pipeline_version,
        generated_at=generated_at,
    )
    proposals = _merge_proposals([
        *report_proposals,
        *evidence_proposals,
        *registered_proposals,
    ])
    debug = build_stewardship_transition_debug_rows([
        *report_debug,
        *evidence_debug,
        *registered_debug,
    ])
    return {
        "transition_preview": proposals,
        "debug_questions": debug,
        "summary": summarize_stewardship_transition_rows(
            proposals,
            debug,
            pipeline_version=pipeline_version,
            generated_at=generated_at,
        ),
    }
