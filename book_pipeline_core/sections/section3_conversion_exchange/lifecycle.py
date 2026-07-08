"""Section 3 lifecycle/state vocabulary.

Architecture.3 only defines the state diagram vocabulary. It does not move or
rewrite submit/poll/fetch/normalize behavior.
"""

from __future__ import annotations

from enum import StrEnum


class TaskState(StrEnum):
    NOT_SUBMITTED = "not_submitted"
    SUBMITTED = "submitted"
    UPLOADED = "uploaded"
    WAITING = "waiting"
    RUNNING = "running"
    DONE = "done"
    DONE_MISSING_RESULT_URL = "done_missing_result_url"
    FAILED = "failed"
    UNKNOWN = "unknown"


class ArtifactState(StrEnum):
    NOT_AVAILABLE = "not_available"
    URL_AVAILABLE = "url_available"
    DOWNLOAD_PENDING = "download_pending"
    DOWNLOAD_FAILED = "download_failed"
    ZIP_DOWNLOADED = "zip_downloaded"
    ZIP_INVALID = "zip_invalid"
    EXTRACTED = "extracted"
    REQUIRED_FILES_MISSING = "required_files_missing"
    ARTIFACT_VALID = "artifact_valid"


class CoverageState(StrEnum):
    UNKNOWN = "unknown"
    COMPLETE = "complete"
    PARTIAL = "partial"
    TRUNCATED = "truncated"
    MISSING = "missing"


class NormalizationState(StrEnum):
    NOT_STARTED = "not_started"
    NORMALIZED = "normalized"
    EVIDENCE_READY = "evidence_ready"
    FAILED = "failed"


class RecoveryClass(StrEnum):
    NONE = "none"
    NORMALIZE_PENDING = "normalize_pending"
    DOWNLOAD_REFETCH = "download_refetch"
    API_RETRY_REQUIRES_CONFIRMATION = "api_retry_requires_confirmation"
    REPARTITION_REQUIRED = "repartition_required"
    MANUAL_REVIEW = "manual_review"


class ManualAcquisitionState(StrEnum):
    PLANNED_FOR_MANUAL_UPLOAD = "planned_for_manual_upload"
    USER_UPLOADED_TO_MINERU = "user_uploaded_to_mineru"
    USER_DOWNLOADED_RETURN = "user_downloaded_return"
    RETURN_DEPOSITED_IN_INBOX = "return_deposited_in_inbox"
    SYSTEM_INGESTED_RETURN = "system_ingested_return"
    ARTIFACT_VALID = "artifact_valid"
    ARTIFACT_INVALID = "artifact_invalid"
    MANUAL_MISSING = "manual_missing"
    MANUAL_UNKNOWN = "manual_unknown"
