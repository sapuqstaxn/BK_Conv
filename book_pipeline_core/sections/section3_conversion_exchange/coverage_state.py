"""Pure Section 3 state classifiers.

Architecture.6 makes the missing Section 3 state diagram explicit without moving
report writers, commands, API calls, or normalization behavior.

Legacy handle: S3-LH-008. Old ``current_return_status`` strings mix task,
artifact, coverage, and normalization state. These helpers expose separate
state axes while old reports remain compatible.
"""

from __future__ import annotations

from .lanes import ConversionLane
from .lifecycle import (
    ArtifactState,
    CoverageState,
    ManualAcquisitionState,
    NormalizationState,
    TaskState,
)


def normalize_state_text(value: object) -> str:
    """Normalize legacy/API state text for classifier comparisons."""
    return str(value or "").strip().lower().replace("-", "_").replace(" ", "_")


def enum_value(value: object) -> str:
    """Return enum .value or normalized text."""
    if hasattr(value, "value"):
        return str(getattr(value, "value"))
    return normalize_state_text(value)


def classify_task_state(api_state: object = "", *, has_result_url: bool = False) -> TaskState:
    """Classify API task state without reading reports or project files."""
    state = normalize_state_text(api_state)
    if state in {"", "none", "unknown"}:
        return TaskState.UNKNOWN
    if state in {"not_submitted", "queued"}:
        return TaskState.NOT_SUBMITTED
    if state in {"submitted", "api_submitted"}:
        return TaskState.SUBMITTED
    if state in {"uploaded", "waiting_file", "waiting_for_file"}:
        return TaskState.UPLOADED
    if state in {"waiting", "pending"}:
        return TaskState.WAITING
    if state in {"running", "converting", "processing", "extracting"}:
        return TaskState.RUNNING
    if state in {"failed", "error", "api_failed", "task_failed", "poll_failed"}:
        return TaskState.FAILED
    if state in {"done", "success", "completed", "complete"}:
        return TaskState.DONE if has_result_url else TaskState.DONE_MISSING_RESULT_URL
    return TaskState.UNKNOWN


def classify_artifact_state(
    *,
    zip_status: object = "",
    required_files_status: object = "",
    full_md_found: bool = False,
    artifact_mode: object = "",
    has_result_url: bool = False,
) -> ArtifactState:
    """Classify local return artifact state from compact status evidence."""
    zip_text = normalize_state_text(zip_status)
    required_text = normalize_state_text(required_files_status)
    mode_text = normalize_state_text(artifact_mode)

    valid_required = {
        "ok", "complete", "available", "present", "valid", "full", "full_evidence",
        "required_files_available", "required_files_present",
    }
    missing_required = {
        "missing", "partial", "incomplete", "required_files_missing",
        "missing_required_files", "missing_markdown", "missing_full_md",
    }
    invalid_zip = {"invalid", "zip_invalid", "bad_zip", "unopenable", "corrupt", "corrupted"}
    failed_zip = {"download_failed", "fetch_failed", "error", "failed"}
    downloaded_zip = {"downloaded", "zip_downloaded", "ok", "valid", "zip_ok"}
    extracted_zip = {"extracted", "unzipped"}

    if full_md_found or required_text in valid_required or mode_text in {"full", "full_evidence", "evidence", "api_full"}:
        return ArtifactState.ARTIFACT_VALID
    if required_text in missing_required:
        return ArtifactState.REQUIRED_FILES_MISSING
    if zip_text in invalid_zip:
        return ArtifactState.ZIP_INVALID
    if zip_text in failed_zip:
        return ArtifactState.DOWNLOAD_FAILED
    if zip_text in extracted_zip:
        return ArtifactState.EXTRACTED
    if zip_text in downloaded_zip:
        return ArtifactState.ZIP_DOWNLOADED
    if has_result_url and zip_text in {"", "not_fetched", "missing", "not_available", "none"}:
        return ArtifactState.DOWNLOAD_PENDING
    if has_result_url:
        return ArtifactState.URL_AVAILABLE
    return ArtifactState.NOT_AVAILABLE


def classify_page_coverage(
    *,
    expected_pages: int = 0,
    observed_pages: int = 0,
    api_state: object = "",
    task_state: TaskState | str | None = None,
) -> CoverageState:
    """Classify page coverage without deciding recovery behavior."""
    try:
        expected = int(expected_pages or 0)
    except Exception:
        expected = 0
    try:
        observed = int(observed_pages or 0)
    except Exception:
        observed = 0

    if expected <= 0:
        return CoverageState.UNKNOWN
    if observed >= expected:
        return CoverageState.COMPLETE
    if observed > 0:
        return CoverageState.TRUNCATED

    task_text = enum_value(task_state) if task_state is not None else normalize_state_text(api_state)
    if task_text in {TaskState.DONE.value, TaskState.DONE_MISSING_RESULT_URL.value, TaskState.FAILED.value, "done", "failed"}:
        return CoverageState.MISSING
    return CoverageState.UNKNOWN


def classify_normalization_state(
    *,
    normalized_status: object = "",
    normalized_path: object = "",
    evidence_status: object = "",
) -> NormalizationState:
    """Classify normalization/evidence state from legacy status fields."""
    normalized_text = normalize_state_text(normalized_status)
    evidence_text = normalize_state_text(evidence_status)
    has_path = bool(str(normalized_path or "").strip())

    if normalized_text in {"failed", "error"}:
        return NormalizationState.FAILED
    if evidence_text in {"ready", "evidence_ready", "available", "complete", "ok"}:
        return NormalizationState.EVIDENCE_READY
    if normalized_text in {"evidence_ready"}:
        return NormalizationState.EVIDENCE_READY
    if has_path or normalized_text in {"normalized", "adopted", "adopted_complete", "api_fetched"}:
        return NormalizationState.NORMALIZED
    return NormalizationState.NOT_STARTED


def classify_manual_acquisition_state(
    *,
    deposited: bool = False,
    artifact_state: ArtifactState | str = ArtifactState.NOT_AVAILABLE,
    manual_note: object = "",
) -> ManualAcquisitionState:
    """Classify planned-manual acquisition without requiring API task states."""
    state_text = enum_value(artifact_state)
    note = normalize_state_text(manual_note)

    if state_text == ArtifactState.ARTIFACT_VALID.value:
        return ManualAcquisitionState.ARTIFACT_VALID
    if state_text in {
        ArtifactState.DOWNLOAD_FAILED.value,
        ArtifactState.ZIP_INVALID.value,
        ArtifactState.REQUIRED_FILES_MISSING.value,
    }:
        return ManualAcquisitionState.ARTIFACT_INVALID
    if deposited:
        return ManualAcquisitionState.RETURN_DEPOSITED_IN_INBOX
    if note in {"missing", "manual_missing", "not_found"}:
        return ManualAcquisitionState.MANUAL_MISSING
    if note in {"uploaded", "user_uploaded"}:
        return ManualAcquisitionState.USER_UPLOADED_TO_MINERU
    if note in {"downloaded", "user_downloaded"}:
        return ManualAcquisitionState.USER_DOWNLOADED_RETURN
    return ManualAcquisitionState.MANUAL_UNKNOWN


def lane_tracks_api_middle_states(lane: ConversionLane | str) -> bool:
    """Return True when the system owns submit/poll/fetch middle states."""
    lane_value = enum_value(lane)
    return lane_value == ConversionLane.API_MANAGED.value
