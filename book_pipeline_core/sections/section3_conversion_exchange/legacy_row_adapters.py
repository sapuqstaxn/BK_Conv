"""Adapters from legacy Section 3 dict rows to explicit state classifiers.

Architecture.7 uses these adapters to wire architecture.6 classifiers into
existing report builders without moving report builders or changing command
behavior.

Legacy handles:
- S3-LH-011: inline report-builder classification logic.
- S3-LH-012: external CSV labels differ from internal enum names.
- S3-LH-013: refetch/retry predicates are behavior gates.
- S3-LH-014: pending API/download states do not yet have timeout policy.
- S3-LH-015: missing return does not yet have a full reupload-then-download plan.
"""

from __future__ import annotations

from dataclasses import dataclass

from .coverage_state import (
    classify_artifact_state,
    classify_normalization_state,
    classify_page_coverage,
    classify_task_state,
    enum_value,
    normalize_state_text,
)
from .lanes import ConversionLane
from .lifecycle import ArtifactState, CoverageState, NormalizationState, RecoveryClass, TaskState
from .recovery_policy import RecoveryDecision, classify_recovery_class


@dataclass(frozen=True)
class LegacyStateAxes:
    """Explicit state axes derived from old compact report rows."""

    task_state: TaskState
    artifact_state: ArtifactState
    coverage_state: CoverageState
    normalization_state: NormalizationState
    upload_pdf_available: bool
    lane: str = ConversionLane.API_MANAGED.value


LEGACY_RECOVERY_CLASS_BY_CORE = {
    RecoveryClass.NONE.value: "none",
    RecoveryClass.NORMALIZE_PENDING.value: "normalize_pending",
    RecoveryClass.DOWNLOAD_REFETCH.value: "download_refetch",
    RecoveryClass.API_RETRY_REQUIRES_CONFIRMATION.value: "api_retry_same_chunk",
    RecoveryClass.REPARTITION_REQUIRED.value: "section3_repartition_required",
    RecoveryClass.MANUAL_REVIEW.value: "manual_review",
}

LEGACY_RECOVERY_PRIORITY = {
    "split_required": 10,
    "section3_repartition_required": 20,
    "download_refetch": 30,
    "api_retry_same_chunk": 40,
    "section3_upload_pdf_rebuild_required": 50,
    "normalize_pending": 60,
    "manual_review": 70,
    "none": 99,
}


def legacy_task_state_status(api_state: object = "", *, full_zip_url: object = "", has_result_url: bool | None = None) -> str:
    """Map explicit task state back to existing task-state report labels."""
    has_url = bool(str(full_zip_url or "").strip()) if has_result_url is None else bool(has_result_url)
    task = classify_task_state(api_state, has_result_url=has_url)
    if task == TaskState.DONE:
        return "done_has_result_url"
    if task == TaskState.DONE_MISSING_RESULT_URL:
        return "done_missing_result_url"
    if task == TaskState.FAILED:
        return "failed_retryable"
    if task in {TaskState.SUBMITTED, TaskState.UPLOADED, TaskState.WAITING, TaskState.RUNNING}:
        return "active"
    if task == TaskState.NOT_SUBMITTED:
        return "not_submitted"
    return "unknown"


def legacy_page_coverage_status_label(
    *,
    result_exists: bool,
    coverage_state: CoverageState | str,
    expected_pages: int = 0,
    observed_pages: int = 0,
) -> str:
    """Return legacy-compatible page-coverage CSV labels.

    Internal ``CoverageState.MISSING`` is deliberately mapped to ``unknown``
    when an API result row exists because older reports used that label.
    """
    if not result_exists:
        return "not_available"
    value = enum_value(coverage_state)
    if value == CoverageState.COMPLETE.value:
        return "complete"
    if value == CoverageState.TRUNCATED.value:
        return "truncated"
    if value == CoverageState.PARTIAL.value:
        return "partial"
    return "unknown"


def legacy_missing_page_estimate(
    *,
    result_exists: bool,
    coverage_state: CoverageState | str,
    expected_pages: int = 0,
    observed_pages: int = 0,
) -> int | str:
    """Return old missing-page estimate semantics for page coverage rows."""
    if not result_exists:
        return int(expected_pages or 0)
    value = enum_value(coverage_state)
    if value == CoverageState.COMPLETE.value:
        return 0
    if value in {CoverageState.TRUNCATED.value, CoverageState.PARTIAL.value}:
        return max(0, int(expected_pages or 0) - int(observed_pages or 0))
    return ""


def task_state_from_task_report_row(row: dict) -> TaskState:
    """Classify a task state report row."""
    return classify_task_state(
        row.get("api_state", ""),
        has_result_url=normalize_state_text(row.get("full_zip_url_status", "")) == "available",
    )


def task_state_from_coverage_row(row: dict, task_row: dict | None = None) -> TaskState:
    """Classify task state using coverage row, then task report row fallback."""
    task_row = task_row or {}
    api_state = row.get("api_task_status") or task_row.get("api_state", "")
    has_url = normalize_state_text(row.get("api_result_url_status", "")) == "available"
    if not has_url:
        has_url = normalize_state_text(task_row.get("full_zip_url_status", "")) == "available"
    return classify_task_state(api_state, has_result_url=has_url)


def artifact_state_from_coverage_row(row: dict) -> ArtifactState:
    """Classify local artifact/download state from a Section 3 coverage row."""
    current = normalize_state_text(row.get("current_return_status", ""))
    if current in {"return_available", "adopted_complete", "adopted_partial"}:
        return ArtifactState.ARTIFACT_VALID
    if current in {"return_transport_only"}:
        return classify_artifact_state(
            zip_status=row.get("api_zip_status", ""),
            required_files_status=row.get("api_zip_required_files_status", ""),
            has_result_url=normalize_state_text(row.get("api_result_url_status", "")) == "available",
        )
    if current in {"return_partial_api_artifact"}:
        return ArtifactState.REQUIRED_FILES_MISSING
    return classify_artifact_state(
        zip_status=row.get("api_zip_status", ""),
        required_files_status=row.get("api_zip_required_files_status", ""),
        artifact_mode=row.get("return_shape", ""),
        has_result_url=normalize_state_text(row.get("api_result_url_status", "")) == "available",
    )


def coverage_state_from_page_row(page_row: dict, coverage_row: dict | None = None, task_state: TaskState | str | None = None) -> CoverageState:
    """Classify page coverage from page-coverage report fields."""
    coverage_row = coverage_row or {}
    text = normalize_state_text(page_row.get("coverage_status", ""))
    if text == "not_available":
        current = normalize_state_text(coverage_row.get("current_return_status", ""))
        if current in {"missing", "missing_return_and_upload_pdf"}:
            return CoverageState.MISSING
        return CoverageState.UNKNOWN
    if text == "complete":
        return CoverageState.COMPLETE
    if text == "truncated":
        return CoverageState.TRUNCATED
    if text == "partial":
        return CoverageState.PARTIAL
    return classify_page_coverage(
        expected_pages=int(page_row.get("expected_page_count") or coverage_row.get("page_count") or 0),
        observed_pages=int(page_row.get("observed_page_count") or 0),
        task_state=task_state,
    )


def normalization_state_from_coverage_row(row: dict) -> NormalizationState:
    """Classify normalization/evidence state from a coverage row."""
    return classify_normalization_state(
        normalized_status=row.get("normalized_status", ""),
        normalized_path=row.get("normalized_path", ""),
        evidence_status=row.get("evidence_status", ""),
    )


def legacy_state_axes_from_rows(coverage_row: dict, page_row: dict | None = None, task_row: dict | None = None, *, lane: str = ConversionLane.API_MANAGED.value) -> LegacyStateAxes:
    """Build explicit state axes from old report rows."""
    page_row = page_row or {}
    task_row = task_row or {}
    task = task_state_from_coverage_row(coverage_row, task_row)
    artifact = artifact_state_from_coverage_row(coverage_row)
    coverage = coverage_state_from_page_row(page_row, coverage_row, task)
    normalization = normalization_state_from_coverage_row(coverage_row)
    upload_pdf = normalize_state_text(coverage_row.get("upload_pdf_status", "")) == "available"
    return LegacyStateAxes(
        task_state=task,
        artifact_state=artifact,
        coverage_state=coverage,
        normalization_state=normalization,
        upload_pdf_available=upload_pdf,
        lane=lane,
    )


def _legacy_forced_refetch_signal(row: dict) -> bool:
    current = normalize_state_text(row.get("current_return_status", ""))
    reason = str(row.get("retry_reason_code", "") or "").upper()
    retry = normalize_state_text(row.get("retry_status", ""))
    return (
        "refetch" in retry
        or current in {"return_transport_only", "return_partial_api_artifact"}
        or reason.startswith("API_ZIP_")
    )


def legacy_recovery_decision_from_rows(coverage_row: dict, page_row: dict | None = None, task_row: dict | None = None, *, lane: str = ConversionLane.API_MANAGED.value) -> RecoveryDecision:
    """Classify a recovery decision from legacy report rows.

    This keeps known legacy overrides explicit instead of hiding them inside the
    report builder.
    """
    axes = legacy_state_axes_from_rows(coverage_row, page_row, task_row, lane=lane)
    page_count = int(coverage_row.get("page_count") or coverage_row.get("page_end") or 0)
    if not page_count:
        try:
            page_count = int(coverage_row.get("page_end", 0)) - int(coverage_row.get("page_start", 0)) + 1
        except Exception:
            page_count = 0

    if _legacy_forced_refetch_signal(coverage_row):
        reason = str(coverage_row.get("retry_reason_code", "") or "").upper()
        return RecoveryDecision(
            RecoveryClass.DOWNLOAD_REFETCH,
            "clear_and_refetch_zip",
            "yes",
            reason or "DOWNLOAD_TRANSPORT_FAILED_REFETCH_ZIP",
        )

    return classify_recovery_class(
        page_count=page_count,
        task_state=axes.task_state,
        artifact_state=axes.artifact_state,
        coverage_state=axes.coverage_state,
        normalization_state=axes.normalization_state,
        upload_pdf_available=axes.upload_pdf_available,
        lane=axes.lane,
    )


def legacy_recovery_report_values(decision: RecoveryDecision, coverage_row: dict) -> dict[str, str | int]:
    """Map explicit recovery decision to current legacy report fields."""
    current = normalize_state_text(coverage_row.get("current_return_status", ""))
    api_state = normalize_state_text(coverage_row.get("api_task_status", ""))
    upload_pdf_available = normalize_state_text(coverage_row.get("upload_pdf_status", "")) == "available"
    core_class = decision.recovery_class.value

    recovery_class = LEGACY_RECOVERY_CLASS_BY_CORE.get(core_class, core_class)
    next_action = decision.next_action
    auto_action_allowed = decision.auto_action_allowed
    reason_code = decision.reason_code

    if core_class == RecoveryClass.REPARTITION_REQUIRED.value and not upload_pdf_available and (api_state == "failed" or "failed" in current):
        recovery_class = "section3_upload_pdf_rebuild_required"
        next_action = "rebuild_section3_upload_pdf"
        auto_action_allowed = "no"
        reason_code = "UPLOAD_PDF_MISSING_AFTER_API_FAILED"
    elif core_class == RecoveryClass.MANUAL_REVIEW.value and not upload_pdf_available and current in {"missing", "missing_return_and_upload_pdf"}:
        recovery_class = "section3_upload_pdf_rebuild_required"
        next_action = "rebuild_section3_upload_pdf"
        auto_action_allowed = "no"
        reason_code = "UPLOAD_PDF_MISSING"

    return {
        "recovery_class": recovery_class,
        "recovery_priority": LEGACY_RECOVERY_PRIORITY.get(recovery_class, 99),
        "next_action": next_action,
        "auto_action_allowed": auto_action_allowed,
        "reason_code": reason_code,
    }


def legacy_api_state_gap_code(coverage_row: dict, page_row: dict | None = None, task_row: dict | None = None) -> str:
    """Return a non-behavioral investigation code for unsupported middle states."""
    axes = legacy_state_axes_from_rows(coverage_row, page_row, task_row)
    current = normalize_state_text(coverage_row.get("current_return_status", ""))
    if axes.task_state in {TaskState.WAITING, TaskState.RUNNING, TaskState.SUBMITTED, TaskState.UPLOADED}:
        return "S3-LH-014:active_api_state_without_timeout_policy"
    if axes.artifact_state == ArtifactState.DOWNLOAD_PENDING:
        return "S3-LH-014:download_pending_without_timeout_policy"
    if axes.task_state == TaskState.DONE_MISSING_RESULT_URL:
        return "S3-LH-014:done_missing_result_url_without_refetch_url"
    if (axes.coverage_state == CoverageState.MISSING or current == "missing") and axes.upload_pdf_available:
        return "S3-LH-015:missing_return_needs_reupload_then_download_plan"
    return ""
