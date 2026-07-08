"""Pure Section 3 recovery policy helpers.

Architecture.6 exposes a testable RecoveryDecision model without moving any
report writer or command behavior.

Legacy handle: S3-LH-009. Old ``retry_reason_code`` values are overloaded as UI
text, command selectors, and recovery policy. This module keeps the policy
explicit while legacy fields remain compatibility outputs.
"""

from __future__ import annotations

from dataclasses import dataclass

from .coverage_state import enum_value
from .lanes import ConversionLane
from .lifecycle import ArtifactState, CoverageState, NormalizationState, RecoveryClass, TaskState


@dataclass(frozen=True)
class RecoveryDecision:
    """Pure recovery-policy result."""

    recovery_class: RecoveryClass
    next_action: str
    auto_action_allowed: str
    reason_code: str

    def as_report_values(self) -> dict[str, str]:
        """Return legacy-compatible report values."""
        return {
            "recovery_class": self.recovery_class.value,
            "next_action": self.next_action,
            "auto_action_allowed": self.auto_action_allowed,
            "reason_code": self.reason_code,
        }


def _to_task_state(value: TaskState | str) -> str:
    return enum_value(value)


def _to_artifact_state(value: ArtifactState | str) -> str:
    return enum_value(value)


def _to_coverage_state(value: CoverageState | str) -> str:
    return enum_value(value)


def _to_normalization_state(value: NormalizationState | str) -> str:
    return enum_value(value)


def classify_recovery_class(
    *,
    page_count: int = 0,
    task_state: TaskState | str = TaskState.UNKNOWN,
    artifact_state: ArtifactState | str = ArtifactState.NOT_AVAILABLE,
    coverage_state: CoverageState | str = CoverageState.UNKNOWN,
    normalization_state: NormalizationState | str = NormalizationState.NOT_STARTED,
    upload_pdf_available: bool = False,
    lane: ConversionLane | str = ConversionLane.API_MANAGED,
) -> RecoveryDecision:
    """Classify recovery decision from explicit state axes."""
    try:
        pages = int(page_count or 0)
    except Exception:
        pages = 0

    task = _to_task_state(task_state)
    artifact = _to_artifact_state(artifact_state)
    coverage = _to_coverage_state(coverage_state)
    normalization = _to_normalization_state(normalization_state)
    lane_value = enum_value(lane)

    if pages > 200:
        return RecoveryDecision(
            RecoveryClass.REPARTITION_REQUIRED,
            "inspect_source_pdf_and_downscale_partition",
            "manual_confirmation_required",
            "CHUNK_EXCEEDS_MINERU_PAGE_LIMIT",
        )

    if normalization == NormalizationState.EVIDENCE_READY.value:
        return RecoveryDecision(RecoveryClass.NONE, "none", "yes", "NONE")

    if normalization == NormalizationState.NORMALIZED.value and coverage == CoverageState.COMPLETE.value:
        return RecoveryDecision(RecoveryClass.NONE, "none", "yes", "NONE")

    if task == TaskState.FAILED.value:
        return RecoveryDecision(
            RecoveryClass.REPARTITION_REQUIRED,
            "inspect_source_pdf_and_downscale_partition",
            "manual_confirmation_required",
            "API_CONVERSION_FAILED_CHECK_BASE_FILE_DOWNSCALE_PARTITION",
        )

    if artifact in {
        ArtifactState.DOWNLOAD_PENDING.value,
        ArtifactState.URL_AVAILABLE.value,
        ArtifactState.DOWNLOAD_FAILED.value,
        ArtifactState.ZIP_INVALID.value,
        ArtifactState.REQUIRED_FILES_MISSING.value,
    } and task in {TaskState.DONE.value, TaskState.DONE_MISSING_RESULT_URL.value, TaskState.UNKNOWN.value}:
        reason = "API_DONE_MISSING_RESULT_URL" if task == TaskState.DONE_MISSING_RESULT_URL.value else "DOWNLOAD_TRANSPORT_FAILED_REFETCH_ZIP"
        return RecoveryDecision(
            RecoveryClass.DOWNLOAD_REFETCH,
            "clear_and_refetch_zip",
            "yes",
            reason,
        )

    if coverage in {CoverageState.TRUNCATED.value, CoverageState.PARTIAL.value}:
        return RecoveryDecision(
            RecoveryClass.REPARTITION_REQUIRED,
            "inspect_source_pdf_and_downscale_partition",
            "manual_confirmation_required",
            "COVERAGE_TRUNCATED_CHECK_SOURCE_OR_PARTITION",
        )

    if artifact == ArtifactState.ARTIFACT_VALID.value and normalization == NormalizationState.NOT_STARTED.value:
        return RecoveryDecision(
            RecoveryClass.NORMALIZE_PENDING,
            "normalize_available_return",
            "yes",
            "RETURN_AVAILABLE_NOT_NORMALIZED",
        )

    if coverage == CoverageState.MISSING.value and upload_pdf_available:
        return RecoveryDecision(
            RecoveryClass.API_RETRY_REQUIRES_CONFIRMATION,
            "resubmit_same_chunk",
            "manual_confirmation_required",
            "MISSING_RETURN_RETRY_CONSUMES_TOKEN",
        )

    if coverage == CoverageState.MISSING.value and lane_value == ConversionLane.PLANNED_MANUAL.value:
        return RecoveryDecision(
            RecoveryClass.MANUAL_REVIEW,
            "ask_user_to_deposit_or_describe_manual_return",
            "no",
            "MANUAL_RETURN_MISSING",
        )

    if coverage == CoverageState.MISSING.value:
        return RecoveryDecision(
            RecoveryClass.MANUAL_REVIEW,
            "restore_upload_pdf_or_review_return_slot",
            "no",
            "MISSING_RETURN_NO_UPLOAD_PDF",
        )

    return RecoveryDecision(RecoveryClass.NONE, "none", "yes", "NONE")
