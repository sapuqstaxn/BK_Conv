"""API recovery workflow routing contracts for Section 3.

Architecture.10 maps explicit state axes to fixed architecture.8 operation
handles. It recommends workflow options, gates, and nomenclature checks without
executing commands, renaming files, retrying conversions, or enforcing timeout
policy.

Legacy handles:
- S3-LH-014: active/pending API states lack timeout policy.
- S3-LH-015: missing return lacks reupload-then-download orchestration plan.
- S3-LH-021: stable operations must stay separate from state judgement.
- S3-LH-026: batch-failure termination policy is undefined.
- S3-LH-032..S3-LH-036: return/download nomenclature gates.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Iterable

from .api_workflow_operations import ApiWorkflowOperation, ApiWorkflowPreset
from .coverage_state import enum_value
from .lanes import ConversionLane
from .legacy_row_adapters import legacy_state_axes_from_rows
from .lifecycle import ArtifactState, CoverageState, NormalizationState, TaskState
from .return_nomenclature_gate import (
    ReturnNomenclatureCheck,
    ReturnNomenclatureGate,
    ReturnNomenclatureState,
    classify_return_nomenclature,
)


class ApiRecoveryWorkflowOption(StrEnum):
    """Named recovery workflow options.

    Options route to existing operation handles. They do not execute anything.
    """

    STATUS_ONLY = "status_only"
    CONTINUE_UPLOAD_SELECTED = "continue_upload_selected"
    POLL_SELECTED = "poll_selected"
    FETCH_AND_NORMALIZE_SELECTED = "fetch_and_normalize_selected"
    REFRESH_DOWNLOADS_SELECTED = "refresh_downloads_selected"
    RETRY_CONVERSIONS_SELECTED = "retry_conversions_selected"
    REUPLOAD_SELECTED = "reupload_selected"
    NORMALIZE_SELECTED = "normalize_selected"
    MANUAL_REVIEW_SELECTED = "manual_review_selected"
    POLICY_MISSING = "policy_missing"


class ApiRecoveryAutomationGate(StrEnum):
    """Automation gate for a recommended workflow option."""

    NONE = "none"
    MANUAL_REVIEW_REQUIRED = "manual_review_required"
    TOKEN_CONFIRMATION_REQUIRED = "token_confirmation_required"
    TIMEOUT_POLICY_MISSING = "timeout_policy_missing"
    SOURCE_PDF_REQUIRED = "source_pdf_required"
    RECOVERY_ROUTE_MISSING = "recovery_route_missing"
    NOMENCLATURE_REVIEW_REQUIRED = "nomenclature_review_required"


@dataclass(frozen=True)
class ApiRecoveryWorkflowRecommendation:
    """Pure state-to-workflow recommendation."""

    workflow_option: ApiRecoveryWorkflowOption
    operations: tuple[ApiWorkflowOperation, ...]
    gate: ApiRecoveryAutomationGate
    reason_code: str
    nomenclature_check: ReturnNomenclatureCheck
    preset: ApiWorkflowPreset | str = ""
    handles: tuple[str, ...] = ()
    notes: str = ""

    @property
    def automation_allowed(self) -> bool:
        """Return whether the route has no blocking gate."""
        return (
            self.gate == ApiRecoveryAutomationGate.NONE
            and self.nomenclature_check.gate
            in {
                ReturnNomenclatureGate.NONE,
                ReturnNomenclatureGate.CANONICAL_TARGET_AVAILABLE,
                ReturnNomenclatureGate.ALIAS_RECORD_REQUIRED,
            }
        )

    @property
    def primary_operation(self) -> str:
        """Return the first operation handle."""
        return self.operations[0].value if self.operations else ""

    def as_report_row(self) -> dict[str, str]:
        """Return compact values for future preview reports."""
        return {
            "workflow_option": self.workflow_option.value,
            "preset": str(self.preset.value if hasattr(self.preset, "value") else self.preset or ""),
            "operations": ";".join(operation.value for operation in self.operations),
            "primary_operation": self.primary_operation,
            "gate": self.gate.value,
            "automation_allowed": "yes" if self.automation_allowed else "no",
            "reason_code": self.reason_code,
            "nomenclature_state": self.nomenclature_check.state.value,
            "nomenclature_gate": self.nomenclature_check.gate.value,
            "expected_canonical_stem": self.nomenclature_check.expected_canonical_stem,
            "handles": ";".join(_dedupe([*self.handles, *self.nomenclature_check.handles])),
            "notes": self.notes,
        }


def _dedupe(values: Iterable[str]) -> tuple[str, ...]:
    """Dedupe non-empty strings without changing order."""
    out: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = str(value or "").strip()
        if text and text not in seen:
            seen.add(text)
            out.append(text)
    return tuple(out)


def _task(value: TaskState | str) -> str:
    return enum_value(value)


def _artifact(value: ArtifactState | str) -> str:
    return enum_value(value)


def _coverage(value: CoverageState | str) -> str:
    return enum_value(value)


def _normalization(value: NormalizationState | str) -> str:
    return enum_value(value)


def _lane(value: ConversionLane | str) -> str:
    return enum_value(value)


def _nomenclature_gate_to_workflow_gate(gate: ReturnNomenclatureGate) -> ApiRecoveryAutomationGate | None:
    if gate in {
        ReturnNomenclatureGate.NOMENCLATURE_REVIEW_REQUIRED,
        ReturnNomenclatureGate.CANONICAL_TARGET_MISSING,
    }:
        return ApiRecoveryAutomationGate.NOMENCLATURE_REVIEW_REQUIRED
    return None


def _recommend(
    *,
    workflow_option: ApiRecoveryWorkflowOption,
    operations: tuple[ApiWorkflowOperation, ...],
    gate: ApiRecoveryAutomationGate,
    reason_code: str,
    nomenclature_check: ReturnNomenclatureCheck,
    preset: ApiWorkflowPreset | str = "",
    handles: tuple[str, ...] = (),
    notes: str = "",
    allow_nomenclature_gate_override: bool = True,
) -> ApiRecoveryWorkflowRecommendation:
    effective_gate = gate
    nomenclature_gate = _nomenclature_gate_to_workflow_gate(nomenclature_check.gate)
    if allow_nomenclature_gate_override and gate == ApiRecoveryAutomationGate.NONE and nomenclature_gate is not None:
        effective_gate = nomenclature_gate
    return ApiRecoveryWorkflowRecommendation(
        workflow_option=workflow_option,
        operations=operations,
        gate=effective_gate,
        reason_code=reason_code,
        nomenclature_check=nomenclature_check,
        preset=preset,
        handles=handles,
        notes=notes,
    )


def recommend_api_recovery_workflow(
    *,
    task_state: TaskState | str = TaskState.UNKNOWN,
    artifact_state: ArtifactState | str = ArtifactState.NOT_AVAILABLE,
    coverage_state: CoverageState | str = CoverageState.UNKNOWN,
    normalization_state: NormalizationState | str = NormalizationState.NOT_STARTED,
    upload_pdf_available: bool = False,
    lane: ConversionLane | str = ConversionLane.API_MANAGED,
    observed_return_name: str = "",
    project_id: str = "",
    ordinal: str = "",
    page_range: object = None,
    revision: str = "r01",
    retry_or_repartition: bool = False,
    active_task_age_hours: float | None = None,
    timeout_policy_defined: bool = False,
) -> ApiRecoveryWorkflowRecommendation:
    """Recommend a fixed workflow option from explicit state axes.

    This function is intentionally non-mutating. It returns a route and gates
    automation when old policy is incomplete.
    """
    task = _task(task_state)
    artifact = _artifact(artifact_state)
    coverage = _coverage(coverage_state)
    normalization = _normalization(normalization_state)
    lane_value = _lane(lane)

    nomenclature_check = classify_return_nomenclature(
        observed_return_name,
        project_id=project_id,
        expected_object_kind="return",
        ordinal=ordinal,
        page_range=page_range,
        lane=lane,
        revision=revision,
        retry_or_repartition=retry_or_repartition,
    )

    if normalization == NormalizationState.EVIDENCE_READY.value:
        return _recommend(
            workflow_option=ApiRecoveryWorkflowOption.STATUS_ONLY,
            operations=(ApiWorkflowOperation.STATUS,),
            gate=ApiRecoveryAutomationGate.NONE,
            reason_code="EVIDENCE_READY",
            nomenclature_check=nomenclature_check,
            preset=ApiWorkflowPreset.STATUS_ONLY,
            handles=("S3-LH-011",),
            notes="No recovery workflow is needed.",
            allow_nomenclature_gate_override=False,
        )

    if normalization == NormalizationState.NORMALIZED.value and coverage == CoverageState.COMPLETE.value:
        return _recommend(
            workflow_option=ApiRecoveryWorkflowOption.STATUS_ONLY,
            operations=(ApiWorkflowOperation.STATUS,),
            gate=ApiRecoveryAutomationGate.NONE,
            reason_code="NORMALIZED_COMPLETE",
            nomenclature_check=nomenclature_check,
            preset=ApiWorkflowPreset.STATUS_ONLY,
            handles=("S3-LH-011",),
            notes="No recovery workflow is needed.",
            allow_nomenclature_gate_override=False,
        )

    if lane_value == ConversionLane.PLANNED_MANUAL.value:
        if artifact == ArtifactState.ARTIFACT_VALID.value and normalization == NormalizationState.NOT_STARTED.value:
            return _recommend(
                workflow_option=ApiRecoveryWorkflowOption.NORMALIZE_SELECTED,
                operations=(ApiWorkflowOperation.NORMALIZE_SELECTED,),
                gate=ApiRecoveryAutomationGate.NONE,
                reason_code="MANUAL_RETURN_DEPOSITED_NORMALIZE",
                nomenclature_check=nomenclature_check,
                handles=("S3-LH-019", "S3-LH-028", "S3-LH-033"),
            )
        return _recommend(
            workflow_option=ApiRecoveryWorkflowOption.MANUAL_REVIEW_SELECTED,
            operations=(ApiWorkflowOperation.STATUS,),
            gate=ApiRecoveryAutomationGate.MANUAL_REVIEW_REQUIRED,
            reason_code="MANUAL_LANE_HUMAN_MIDDLE_STATES_REQUIRED",
            nomenclature_check=nomenclature_check,
            handles=("S3-LH-019", "S3-LH-028"),
            allow_nomenclature_gate_override=False,
        )

    if artifact == ArtifactState.ARTIFACT_VALID.value and normalization == NormalizationState.NOT_STARTED.value:
        return _recommend(
            workflow_option=ApiRecoveryWorkflowOption.NORMALIZE_SELECTED,
            operations=(ApiWorkflowOperation.NORMALIZE_SELECTED,),
            gate=ApiRecoveryAutomationGate.NONE,
            reason_code="RETURN_ARTIFACT_VALID_NORMALIZE_PENDING",
            nomenclature_check=nomenclature_check,
            handles=("S3-LH-016", "S3-LH-032", "S3-LH-033"),
        )

    if task in {
        TaskState.SUBMITTED.value,
        TaskState.UPLOADED.value,
        TaskState.WAITING.value,
        TaskState.RUNNING.value,
    }:
        if active_task_age_hours is not None and not timeout_policy_defined:
            return _recommend(
                workflow_option=ApiRecoveryWorkflowOption.POLL_SELECTED,
                operations=(ApiWorkflowOperation.POLL_SELECTED,),
                gate=ApiRecoveryAutomationGate.TIMEOUT_POLICY_MISSING,
                reason_code="ACTIVE_TASK_TIMEOUT_POLICY_MISSING",
                nomenclature_check=nomenclature_check,
                handles=("S3-LH-014", "S3-LH-020", "S3-LH-021"),
                allow_nomenclature_gate_override=False,
            )
        return _recommend(
            workflow_option=ApiRecoveryWorkflowOption.POLL_SELECTED,
            operations=(ApiWorkflowOperation.POLL_SELECTED,),
            gate=ApiRecoveryAutomationGate.NONE,
            reason_code="ACTIVE_TASK_POLL_SELECTED",
            nomenclature_check=nomenclature_check,
            handles=("S3-LH-014", "S3-LH-021"),
            allow_nomenclature_gate_override=False,
        )

    if task == TaskState.DONE.value and artifact in {
        ArtifactState.URL_AVAILABLE.value,
        ArtifactState.DOWNLOAD_PENDING.value,
        ArtifactState.NOT_AVAILABLE.value,
    }:
        return _recommend(
            workflow_option=ApiRecoveryWorkflowOption.FETCH_AND_NORMALIZE_SELECTED,
            operations=(ApiWorkflowOperation.FETCH_SELECTED, ApiWorkflowOperation.NORMALIZE_SELECTED),
            gate=ApiRecoveryAutomationGate.NONE,
            reason_code="API_DONE_RESULT_URL_FETCH_AND_NORMALIZE",
            nomenclature_check=nomenclature_check,
            preset=ApiWorkflowPreset.FETCH_AND_NORMALIZE_SELECTED,
            handles=("S3-LH-016", "S3-LH-017", "S3-LH-032", "S3-LH-036"),
        )

    if task == TaskState.DONE_MISSING_RESULT_URL.value:
        return _recommend(
            workflow_option=ApiRecoveryWorkflowOption.MANUAL_REVIEW_SELECTED,
            operations=(ApiWorkflowOperation.STATUS,),
            gate=ApiRecoveryAutomationGate.RECOVERY_ROUTE_MISSING,
            reason_code="API_DONE_MISSING_RESULT_URL_RECOVERY_ROUTE_MISSING",
            nomenclature_check=nomenclature_check,
            handles=("S3-LH-015", "S3-LH-016", "S3-LH-032"),
            allow_nomenclature_gate_override=False,
        )

    if task == TaskState.FAILED.value:
        return _recommend(
            workflow_option=ApiRecoveryWorkflowOption.RETRY_CONVERSIONS_SELECTED,
            operations=(ApiWorkflowOperation.RETRY_SELECTED, ApiWorkflowOperation.FETCH_SELECTED, ApiWorkflowOperation.NORMALIZE_SELECTED),
            gate=ApiRecoveryAutomationGate.TOKEN_CONFIRMATION_REQUIRED,
            reason_code="API_TASK_FAILED_RETRY_REQUIRES_CONFIRMATION",
            nomenclature_check=nomenclature_check,
            preset=ApiWorkflowPreset.RETRY_CONVERSIONS_SELECTED,
            handles=("S3-LH-013", "S3-LH-018", "S3-LH-021", "S3-LH-034"),
            allow_nomenclature_gate_override=False,
        )

    if artifact in {
        ArtifactState.DOWNLOAD_FAILED.value,
        ArtifactState.ZIP_INVALID.value,
        ArtifactState.REQUIRED_FILES_MISSING.value,
    }:
        return _recommend(
            workflow_option=ApiRecoveryWorkflowOption.REFRESH_DOWNLOADS_SELECTED,
            operations=(ApiWorkflowOperation.REFETCH_SELECTED, ApiWorkflowOperation.NORMALIZE_SELECTED),
            gate=ApiRecoveryAutomationGate.NONE,
            reason_code="LOCAL_DOWNLOAD_OR_ARTIFACT_BAD_REFETCH_NO_TOKEN",
            nomenclature_check=nomenclature_check,
            preset=ApiWorkflowPreset.REFRESH_DOWNLOADS_SELECTED,
            handles=("S3-LH-013", "S3-LH-017", "S3-LH-032", "S3-LH-036"),
        )

    if coverage in {CoverageState.TRUNCATED.value, CoverageState.PARTIAL.value}:
        return _recommend(
            workflow_option=ApiRecoveryWorkflowOption.MANUAL_REVIEW_SELECTED,
            operations=(ApiWorkflowOperation.STATUS,),
            gate=ApiRecoveryAutomationGate.MANUAL_REVIEW_REQUIRED,
            reason_code="COVERAGE_INCOMPLETE_REPARTITION_REVIEW_REQUIRED",
            nomenclature_check=nomenclature_check,
            handles=("S3-LH-018", "S3-LH-034"),
            allow_nomenclature_gate_override=False,
        )

    if coverage == CoverageState.MISSING.value and upload_pdf_available:
        return _recommend(
            workflow_option=ApiRecoveryWorkflowOption.POLICY_MISSING,
            operations=(ApiWorkflowOperation.BUILD_REUPLOAD_QUEUE, ApiWorkflowOperation.REUPLOAD_SELECTED, ApiWorkflowOperation.RETRY_SELECTED),
            gate=ApiRecoveryAutomationGate.RECOVERY_ROUTE_MISSING,
            reason_code="MISSING_RETURN_REUPLOAD_OR_RETRY_ROUTE_MISSING",
            nomenclature_check=nomenclature_check,
            handles=("S3-LH-015", "S3-LH-021", "S3-LH-029", "S3-LH-034"),
            allow_nomenclature_gate_override=False,
        )

    if coverage == CoverageState.MISSING.value:
        return _recommend(
            workflow_option=ApiRecoveryWorkflowOption.MANUAL_REVIEW_SELECTED,
            operations=(ApiWorkflowOperation.STATUS,),
            gate=ApiRecoveryAutomationGate.SOURCE_PDF_REQUIRED,
            reason_code="MISSING_RETURN_SOURCE_PDF_REQUIRED",
            nomenclature_check=nomenclature_check,
            handles=("S3-LH-015", "S3-LH-022"),
            allow_nomenclature_gate_override=False,
        )

    if task == TaskState.NOT_SUBMITTED.value:
        if not upload_pdf_available:
            return _recommend(
                workflow_option=ApiRecoveryWorkflowOption.MANUAL_REVIEW_SELECTED,
                operations=(ApiWorkflowOperation.STATUS,),
                gate=ApiRecoveryAutomationGate.SOURCE_PDF_REQUIRED,
                reason_code="NOT_SUBMITTED_UPLOAD_PDF_REQUIRED",
                nomenclature_check=nomenclature_check,
                handles=("S3-LH-022",),
                allow_nomenclature_gate_override=False,
            )
        return _recommend(
            workflow_option=ApiRecoveryWorkflowOption.CONTINUE_UPLOAD_SELECTED,
            operations=(ApiWorkflowOperation.SUBMIT_SELECTED,),
            gate=ApiRecoveryAutomationGate.TOKEN_CONFIRMATION_REQUIRED,
            reason_code="NOT_SUBMITTED_CONTINUE_UPLOAD_REQUIRES_CONFIRMATION",
            nomenclature_check=nomenclature_check,
            handles=("S3-LH-021", "S3-LH-022", "S3-LH-027"),
            allow_nomenclature_gate_override=False,
        )

    if normalization == NormalizationState.FAILED.value:
        return _recommend(
            workflow_option=ApiRecoveryWorkflowOption.MANUAL_REVIEW_SELECTED,
            operations=(ApiWorkflowOperation.STATUS,),
            gate=ApiRecoveryAutomationGate.MANUAL_REVIEW_REQUIRED,
            reason_code="NORMALIZATION_FAILED_MANUAL_REVIEW_REQUIRED",
            nomenclature_check=nomenclature_check,
            handles=("S3-LH-033", "S3-LH-036"),
            allow_nomenclature_gate_override=False,
        )

    return _recommend(
        workflow_option=ApiRecoveryWorkflowOption.STATUS_ONLY,
        operations=(ApiWorkflowOperation.STATUS,),
        gate=ApiRecoveryAutomationGate.NONE,
        reason_code="NO_RECOVERY_ROUTE_MATCHED_STATUS_ONLY",
        nomenclature_check=nomenclature_check,
        preset=ApiWorkflowPreset.STATUS_ONLY,
        handles=("S3-LH-011", "S3-LH-021"),
        allow_nomenclature_gate_override=False,
    )


def recommend_api_recovery_workflow_from_legacy_rows(
    coverage_row: dict,
    page_row: dict | None = None,
    task_row: dict | None = None,
    *,
    lane: str = ConversionLane.API_MANAGED.value,
    observed_return_name: str = "",
    project_id: str = "",
    ordinal: str = "",
    page_range: object = None,
    revision: str = "r01",
    retry_or_repartition: bool = False,
) -> ApiRecoveryWorkflowRecommendation:
    """Recommend from old Section 3 report rows without changing old reports."""
    axes = legacy_state_axes_from_rows(coverage_row, page_row, task_row, lane=lane)
    name = (
        observed_return_name
        or str(coverage_row.get("return_name") or "")
        or str(coverage_row.get("return_dir") or "")
        or str(coverage_row.get("api_zip_path") or "")
        or str(coverage_row.get("normalized_path") or "")
    )
    return recommend_api_recovery_workflow(
        task_state=axes.task_state,
        artifact_state=axes.artifact_state,
        coverage_state=axes.coverage_state,
        normalization_state=axes.normalization_state,
        upload_pdf_available=axes.upload_pdf_available,
        lane=axes.lane,
        observed_return_name=name,
        project_id=project_id,
        ordinal=ordinal,
        page_range=page_range,
        revision=revision,
        retry_or_repartition=retry_or_repartition,
    )


def api_recovery_workflow_option_rows() -> list[dict[str, str]]:
    """Return workflow option vocabulary rows."""
    descriptions = {
        ApiRecoveryWorkflowOption.STATUS_ONLY: "Refresh or read status without recovery action.",
        ApiRecoveryWorkflowOption.CONTINUE_UPLOAD_SELECTED: "Submit selected not-yet-submitted chunks through the fixed upload workflow.",
        ApiRecoveryWorkflowOption.POLL_SELECTED: "Poll active selected API tasks.",
        ApiRecoveryWorkflowOption.FETCH_AND_NORMALIZE_SELECTED: "Fetch available result URLs and normalize valid returns.",
        ApiRecoveryWorkflowOption.REFRESH_DOWNLOADS_SELECTED: "Refetch local bad/missing downloads without token spend, then normalize.",
        ApiRecoveryWorkflowOption.RETRY_CONVERSIONS_SELECTED: "Retry failed conversions with explicit token confirmation.",
        ApiRecoveryWorkflowOption.REUPLOAD_SELECTED: "Reupload selected source chunks after explicit recovery decision.",
        ApiRecoveryWorkflowOption.NORMALIZE_SELECTED: "Normalize valid deposited/downloaded returns.",
        ApiRecoveryWorkflowOption.MANUAL_REVIEW_SELECTED: "Stop and ask for human review.",
        ApiRecoveryWorkflowOption.POLICY_MISSING: "No automatic route is safe until a missing policy is defined.",
    }
    return [{"workflow_option": option.value, "description": descriptions[option]} for option in ApiRecoveryWorkflowOption]


def api_recovery_automation_gate_rows() -> list[dict[str, str]]:
    """Return automation gate vocabulary rows."""
    descriptions = {
        ApiRecoveryAutomationGate.NONE: "No routing gate blocks this recommendation.",
        ApiRecoveryAutomationGate.MANUAL_REVIEW_REQUIRED: "Human review is required before recovery.",
        ApiRecoveryAutomationGate.TOKEN_CONFIRMATION_REQUIRED: "Operation may spend token quota and requires explicit confirmation.",
        ApiRecoveryAutomationGate.TIMEOUT_POLICY_MISSING: "Active/pending task age is known but timeout policy is not defined.",
        ApiRecoveryAutomationGate.SOURCE_PDF_REQUIRED: "Source/upload PDF is required before recovery.",
        ApiRecoveryAutomationGate.RECOVERY_ROUTE_MISSING: "Missing return has multiple possible routes and no safe automatic choice.",
        ApiRecoveryAutomationGate.NOMENCLATURE_REVIEW_REQUIRED: "Observed return/download naming is ambiguous.",
    }
    return [{"gate": gate.value, "description": descriptions[gate]} for gate in ApiRecoveryAutomationGate]
