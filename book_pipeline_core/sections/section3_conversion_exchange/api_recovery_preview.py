"""Dry-run API recovery workflow preview rows for Section 3.

Architecture.11 turns architecture.10 recommendations into advisory preview rows.
It does not execute commands, rename files, mutate project state, enforce
timeouts, or spend tokens.

Legacy handles:
- S3-LH-037: dry-run preview is advisory, not a command queue.
- S3-LH-038: state-decision presentation must remain profile-switchable.
- S3-LH-039: workflow routing profiles are prototype surfaces.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping, Sequence

from .api_recovery_preview_profiles import (
    ApiRecoveryPreviewMode,
    ApiRecoveryPreviewProfile,
    get_api_recovery_preview_profile,
    preview_profile_from_mapping,
)
from .api_recovery_workflow import (
    ApiRecoveryAutomationGate,
    ApiRecoveryWorkflowOption,
    ApiRecoveryWorkflowRecommendation,
    recommend_api_recovery_workflow_from_legacy_rows,
)
from .coverage_state import enum_value
from .legacy_row_adapters import legacy_state_axes_from_rows
from .models import PageRange
from .naming import parse_canonical_conversion_stem, parse_legacy_chunk_name, parse_page_range_handle
from .report_schemas import (
    SECTION3_API_RECOVERY_WORKFLOW_PREVIEW_FIELDS,
    SECTION3_API_RECOVERY_WORKFLOW_PREVIEW_SUMMARY_FIELDS,
)


API_RECOVERY_PREVIEW_SCHEMA_VERSION = "section3.api_recovery_workflow_preview.v1"


@dataclass(frozen=True)
class ApiRecoveryPreviewRow:
    """Advisory dry-run row for a single Section 3 conversion slot."""

    preview_row_id: str
    recommendation: ApiRecoveryWorkflowRecommendation
    profile: ApiRecoveryPreviewProfile
    project_id: str = ""
    chunk_id: str = ""
    upload_index: str = ""
    selector_hint: str = ""
    lane: str = "api"
    source_page_start: str = ""
    source_page_end: str = ""
    current_return_status: str = ""
    api_state: str = ""
    artifact_state: str = ""
    coverage_state: str = ""
    normalization_state: str = ""
    legacy_reason_code: str = ""
    pipeline_version: str = ""
    generated_at: str = ""

    @property
    def preview_action_status(self) -> str:
        """Return the profile-aware dry-run action status."""
        if self.profile.mode == ApiRecoveryPreviewMode.OBSERVE_ONLY:
            return "observed_only"
        if self.recommendation.workflow_option == ApiRecoveryWorkflowOption.POLICY_MISSING:
            return "policy_missing"
        if self.recommendation.gate != ApiRecoveryAutomationGate.NONE:
            return f"blocked_by_{self.recommendation.gate.value}"
        if not self.recommendation.automation_allowed:
            return "blocked_by_nomenclature_gate"
        if self.profile.mode == ApiRecoveryPreviewMode.ROUTING_EXPERIMENT:
            return "routing_experiment_dry_run_only"
        return "eligible_dry_run_only"

    def as_report_row(self) -> dict[str, str]:
        """Return a compact preview report row."""
        recommendation_row = self.recommendation.as_report_row()
        operations = recommendation_row["operations"] if self.profile.show_operations else ""
        primary_operation = recommendation_row["primary_operation"] if self.profile.show_operations else ""
        nomenclature_state = recommendation_row["nomenclature_state"] if self.profile.show_nomenclature_gate else ""
        nomenclature_gate = recommendation_row["nomenclature_gate"] if self.profile.show_nomenclature_gate else ""
        expected_stem = recommendation_row["expected_canonical_stem"] if self.profile.show_nomenclature_gate else ""
        handles = _dedupe_texts([
            recommendation_row.get("handles", ""),
            ";".join(self.profile.handles),
            "S3-LH-037;S3-LH-038",
        ])
        return {
            "schema_version": API_RECOVERY_PREVIEW_SCHEMA_VERSION,
            "pipeline_version": self.pipeline_version,
            "generated_at": self.generated_at,
            "preview_row_id": self.preview_row_id,
            "profile_name": self.profile.name,
            "profile_version": self.profile.version,
            "profile_status": self.profile.status,
            "profile_mode": self.profile.mode.value,
            "state_decision_authority": self.profile.state_decision_authority,
            "project_id": self.project_id,
            "chunk_id": self.chunk_id,
            "upload_index": self.upload_index,
            "selector_hint": self.selector_hint,
            "lane": self.lane,
            "source_page_start": self.source_page_start,
            "source_page_end": self.source_page_end,
            "current_return_status": self.current_return_status,
            "api_state": self.api_state,
            "artifact_state": self.artifact_state,
            "coverage_state": self.coverage_state,
            "normalization_state": self.normalization_state,
            "workflow_option": "" if self.profile.mode == ApiRecoveryPreviewMode.OBSERVE_ONLY else recommendation_row["workflow_option"],
            "operations": operations,
            "primary_operation": primary_operation,
            "automation_gate": recommendation_row["gate"],
            "automation_allowed_by_contract": recommendation_row["automation_allowed"],
            "preview_action_status": self.preview_action_status,
            "preview_mutation_allowed": "yes" if self.profile.permits_mutation else "no",
            "preview_token_spend_allowed": "yes" if self.profile.permits_token_spend else "no",
            "nomenclature_state": nomenclature_state,
            "nomenclature_gate": nomenclature_gate,
            "expected_canonical_stem": expected_stem,
            "reason_code": recommendation_row["reason_code"],
            "legacy_reason_code": self.legacy_reason_code,
            "handles": ";".join(handles),
            "profile_handles": ";".join(self.profile.handles),
            "notes": _join_notes(self.profile.notes, recommendation_row.get("notes", "")),
        }


def _join_notes(*values: object) -> str:
    """Join compact note strings."""
    return " | ".join(str(value).strip() for value in values if str(value or "").strip())


def _dedupe_texts(values: Iterable[object]) -> tuple[str, ...]:
    """Dedupe semicolon/pipe separated handles without changing order."""
    out: list[str] = []
    seen: set[str] = set()
    for value in values:
        for part in str(value or "").replace("|", ";").split(";"):
            text = part.strip()
            if text and text not in seen:
                seen.add(text)
                out.append(text)
    return tuple(out)


def _coerce_profile(profile: ApiRecoveryPreviewProfile | Mapping[str, object] | str | None) -> ApiRecoveryPreviewProfile:
    """Return a preview profile from a profile object, mapping, or name."""
    if isinstance(profile, ApiRecoveryPreviewProfile):
        return profile
    if isinstance(profile, Mapping):
        return preview_profile_from_mapping(profile)
    return get_api_recovery_preview_profile(str(profile or "prototype_safe"))


def _safe_text(row: Mapping[str, object], *keys: str) -> str:
    """Return the first non-empty row value."""
    for key in keys:
        value = str(row.get(key, "") or "").strip()
        if value:
            return value
    return ""


def _page_range_from_rows(coverage_row: Mapping[str, object], page_row: Mapping[str, object] | None = None) -> PageRange | None:
    """Derive a page range from compact Section 3 report rows."""
    page_row = page_row or {}
    start_text = _safe_text(coverage_row, "page_start", "source_page_start") or _safe_text(page_row, "source_page_start")
    end_text = _safe_text(coverage_row, "page_end", "source_page_end") or _safe_text(page_row, "source_page_end")
    try:
        start = int(start_text)
        end = int(end_text)
        return PageRange(start, end)
    except Exception:
        pass
    for key in ("chunk_id", "expected_pdf_suffix", "upload_pdf_suffix"):
        parsed = parse_page_range_handle(str(coverage_row.get(key, "") or ""))
        if parsed is not None:
            return parsed
    return None


def _ordinal_from_rows(coverage_row: Mapping[str, object]) -> str:
    """Derive a project-local ordinal from upload_index or chunk_id."""
    upload_index = _safe_text(coverage_row, "upload_index")
    if upload_index:
        return upload_index.zfill(3) if upload_index.isdigit() else upload_index
    chunk_id = _safe_text(coverage_row, "chunk_id")
    canonical = parse_canonical_conversion_stem(chunk_id)
    if canonical is not None and canonical.ordinal:
        return canonical.ordinal
    legacy = parse_legacy_chunk_name(chunk_id)
    if legacy is not None and legacy.ordinal:
        return legacy.ordinal
    prefix = chunk_id.split("__", 1)[0].strip()
    return prefix.zfill(3) if prefix.isdigit() else prefix


def _observed_return_name(coverage_row: Mapping[str, object]) -> str:
    """Return a real observed return/download hint when legacy rows expose one."""
    current = str(coverage_row.get("current_return_status", "") or "").strip().lower()
    if current in {"missing", "missing_return_and_upload_pdf", "running"}:
        return ""
    return _safe_text(
        coverage_row,
        "return_name",
        "return_dir",
        "api_zip_path",
        "normalized_path",
        "selected_return_name",
        "selected_source_adapter",
    )


def _selector_hint(chunk_id: str, upload_index: str) -> str:
    """Return the most compact project-local selector hint."""
    if upload_index:
        return upload_index
    return chunk_id


def build_api_recovery_preview_row(
    coverage_row: Mapping[str, object],
    page_row: Mapping[str, object] | None = None,
    task_row: Mapping[str, object] | None = None,
    *,
    profile: ApiRecoveryPreviewProfile | Mapping[str, object] | str | None = None,
    project_id: str = "",
    lane: str = "api",
    preview_row_number: int = 1,
    pipeline_version: str = "",
    generated_at: str = "",
) -> dict[str, str]:
    """Build one dry-run recovery preview row from existing report rows."""
    coverage = dict(coverage_row)
    page = dict(page_row or {})
    task = dict(task_row or {})
    active_profile = _coerce_profile(profile)
    chunk_id = _safe_text(coverage, "chunk_id")
    upload_index = _safe_text(coverage, "upload_index")
    page_range = _page_range_from_rows(coverage, page)
    ordinal = _ordinal_from_rows(coverage)
    axes = legacy_state_axes_from_rows(coverage, page, task, lane=lane)
    recommendation = recommend_api_recovery_workflow_from_legacy_rows(
        coverage,
        page,
        task,
        lane=lane,
        observed_return_name=_observed_return_name(coverage),
        project_id=project_id,
        ordinal=ordinal,
        page_range=page_range,
        revision="r01",
        retry_or_repartition="retry" in str(coverage.get("retry_status", "") or "").lower()
        or "retry" in str(coverage.get("retry_reason_code", "") or "").lower(),
    )
    preview = ApiRecoveryPreviewRow(
        preview_row_id=f"APIRP{preview_row_number:05d}",
        recommendation=recommendation,
        profile=active_profile,
        project_id=project_id,
        chunk_id=chunk_id,
        upload_index=upload_index,
        selector_hint=_selector_hint(chunk_id, upload_index),
        lane=lane,
        source_page_start=_safe_text(coverage, "page_start", "source_page_start"),
        source_page_end=_safe_text(coverage, "page_end", "source_page_end"),
        current_return_status=_safe_text(coverage, "current_return_status"),
        api_state=_safe_text(coverage, "api_task_status") or _safe_text(task, "api_state"),
        artifact_state=enum_value(axes.artifact_state),
        coverage_state=enum_value(axes.coverage_state),
        normalization_state=enum_value(axes.normalization_state),
        legacy_reason_code=_safe_text(coverage, "retry_reason_code"),
        pipeline_version=pipeline_version,
        generated_at=generated_at,
    )
    return preview.as_report_row()


def build_api_recovery_preview_rows(
    coverage_rows: Sequence[Mapping[str, object]],
    page_coverage_rows: Sequence[Mapping[str, object]] | None = None,
    task_state_rows: Sequence[Mapping[str, object]] | None = None,
    *,
    profile: ApiRecoveryPreviewProfile | Mapping[str, object] | str | None = None,
    project_id: str = "",
    lane: str = "api",
    pipeline_version: str = "",
    generated_at: str = "",
) -> list[dict[str, str]]:
    """Build dry-run recovery preview rows from existing Section 3 reports."""
    page_by_chunk = {str(row.get("chunk_id", "") or ""): row for row in page_coverage_rows or []}
    task_by_chunk = {str(row.get("chunk_id", "") or ""): row for row in task_state_rows or []}
    rows: list[dict[str, str]] = []
    for index, coverage_row in enumerate(coverage_rows, start=1):
        chunk_id = str(coverage_row.get("chunk_id", "") or "")
        rows.append(
            build_api_recovery_preview_row(
                coverage_row,
                page_by_chunk.get(chunk_id, {}),
                task_by_chunk.get(chunk_id, {}),
                profile=profile,
                project_id=project_id,
                lane=lane,
                preview_row_number=index,
                pipeline_version=pipeline_version,
                generated_at=generated_at,
            )
        )
    return rows


def summarize_api_recovery_preview_rows(
    rows: Sequence[Mapping[str, object]],
    *,
    profile_name: str = "",
    pipeline_version: str = "",
    generated_at: str = "",
) -> list[dict[str, str]]:
    """Return compact grouped summary rows for preview output."""
    groups: dict[tuple[str, str], int] = {}
    for row in rows:
        for field in ("workflow_option", "automation_gate", "preview_action_status", "nomenclature_gate"):
            value = str(row.get(field, "") or "").strip()
            if value:
                groups[(field, value)] = groups.get((field, value), 0) + 1
    summary: list[dict[str, str]] = []
    for (field, value), count in sorted(groups.items()):
        summary.append(
            {
                "schema_version": API_RECOVERY_PREVIEW_SCHEMA_VERSION,
                "pipeline_version": pipeline_version,
                "generated_at": generated_at,
                "profile_name": profile_name,
                "summary_key": field,
                "summary_value": value,
                "row_count": str(count),
                "notes": "dry_run_preview_summary",
            }
        )
    return summary


def api_recovery_preview_schema_rows() -> list[dict[str, str]]:
    """Return the preview field contract as compact rows."""
    return [
        {
            "schema_version": API_RECOVERY_PREVIEW_SCHEMA_VERSION,
            "field_name": field,
            "field_order": str(index),
            "status": "active",
        }
        for index, field in enumerate(SECTION3_API_RECOVERY_WORKFLOW_PREVIEW_FIELDS, start=1)
    ]
