"""Pure Section 3 API workflow operation contracts.

Architecture.8 defines stable operation handles before the more volatile
state-machine judgement layer. These helpers describe what an API/manual
workflow can do; they do not decide when to do it and do not execute commands.

Legacy handle: S3-LH-021. Keep operation handles separate from incomplete
state judgement so future one-button workflows remain reviewable.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class ApiMutationLevel(StrEnum):
    """Mutation scope for an API workflow operation."""

    NONE = "none"
    REPORT_ONLY = "report_only"
    LOCAL_FILES = "local_files"
    REMOTE_API = "remote_api"
    LOCAL_AND_REMOTE = "local_and_remote"


class ApiWorkflowOperation(StrEnum):
    """Stable Section 3 API/manual operation handles."""

    STATUS = "status"
    SUBMIT_SELECTED = "submit_selected"
    POLL_SELECTED = "poll_selected"
    FETCH_SELECTED = "fetch_selected"
    REFETCH_SELECTED = "refetch_selected"
    RETRY_SELECTED = "retry_selected"
    REUPLOAD_SELECTED = "reupload_selected"
    NORMALIZE_SELECTED = "normalize_selected"
    BUILD_REUPLOAD_QUEUE = "build_reupload_queue"


class ApiWorkflowPreset(StrEnum):
    """Manageable future one-button workflow options.

    A preset is a named sequence of fixed operations. It is not a state-machine
    recommendation and does not execute anything in architecture.8.
    """

    STATUS_ONLY = "status_only"
    FETCH_AND_NORMALIZE_SELECTED = "fetch_and_normalize_selected"
    REFRESH_DOWNLOADS_SELECTED = "refresh_downloads_selected"
    RETRY_CONVERSIONS_SELECTED = "retry_conversions_selected"
    REUPLOAD_SELECTED = "reupload_selected"


@dataclass(frozen=True)
class ApiOperationDescriptor:
    """Non-executing operation contract for Section 3 API workflows."""

    operation: ApiWorkflowOperation
    label: str
    description: str
    legacy_commands: tuple[str, ...] = ()
    legacy_support_status: str = "direct"
    mutation_level: ApiMutationLevel = ApiMutationLevel.NONE
    spends_token: bool = False
    requires_token_confirmation: bool = False
    requires_source_pdf: bool = False
    requires_selected_chunks: bool = False
    dry_run_available: bool = False
    danger_zone_handles: tuple[str, ...] = ()
    notes: str = ""

    def as_contract_row(self) -> dict[str, str]:
        """Return a compact row for docs/tests/UI hints."""
        return {
            "operation": self.operation.value,
            "label": self.label,
            "description": self.description,
            "legacy_commands": ";".join(self.legacy_commands),
            "legacy_support_status": self.legacy_support_status,
            "mutation_level": self.mutation_level.value,
            "spends_token": yes_no(self.spends_token),
            "requires_token_confirmation": yes_no(self.requires_token_confirmation),
            "requires_source_pdf": yes_no(self.requires_source_pdf),
            "requires_selected_chunks": yes_no(self.requires_selected_chunks),
            "dry_run_available": yes_no(self.dry_run_available),
            "danger_zone_handles": ";".join(self.danger_zone_handles),
            "notes": self.notes,
        }


@dataclass(frozen=True)
class ApiWorkflowPresetDescriptor:
    """Non-executing preset contract for future one-button options."""

    preset: ApiWorkflowPreset
    label: str
    operations: tuple[ApiWorkflowOperation, ...]
    requires_selected_chunks: bool = False
    requires_state_judgement: bool = False
    requires_confirmation: bool = False
    notes: str = ""

    def as_contract_row(self) -> dict[str, str]:
        """Return a compact preset row for docs/tests/UI hints."""
        return {
            "preset": self.preset.value,
            "label": self.label,
            "operations": ";".join(operation.value for operation in self.operations),
            "requires_selected_chunks": yes_no(self.requires_selected_chunks),
            "requires_state_judgement": yes_no(self.requires_state_judgement),
            "requires_confirmation": yes_no(self.requires_confirmation),
            "notes": self.notes,
        }


def yes_no(value: bool) -> str:
    """Return stable yes/no strings for compact report rows."""
    return "yes" if value else "no"


API_OPERATION_DESCRIPTORS: dict[ApiWorkflowOperation, ApiOperationDescriptor] = {
    ApiWorkflowOperation.STATUS: ApiOperationDescriptor(
        operation=ApiWorkflowOperation.STATUS,
        label="Status",
        description="Build/read Section 3 API and return-status reports.",
        legacy_commands=("section3-return-status", "mineru-api-token-status"),
        mutation_level=ApiMutationLevel.REPORT_ONLY,
        dry_run_available=True,
        danger_zone_handles=("S3-LH-011", "S3-LH-012"),
    ),
    ApiWorkflowOperation.SUBMIT_SELECTED: ApiOperationDescriptor(
        operation=ApiWorkflowOperation.SUBMIT_SELECTED,
        label="Submit selected chunks",
        description="Submit selected upload PDFs to the API lane.",
        legacy_commands=("section3-api-run-upload-partitions", "mineru-api-submit", "mineru-api-run"),
        legacy_support_status="direct_or_compat",
        mutation_level=ApiMutationLevel.REMOTE_API,
        spends_token=True,
        requires_token_confirmation=True,
        requires_source_pdf=True,
        requires_selected_chunks=True,
        dry_run_available=True,
        danger_zone_handles=("S3-LH-013", "S3-LH-021", "S3-LH-022"),
        notes="Submission should remain explicit until state recommendations are tested.",
    ),
    ApiWorkflowOperation.POLL_SELECTED: ApiOperationDescriptor(
        operation=ApiWorkflowOperation.POLL_SELECTED,
        label="Poll selected tasks",
        description="Poll remote task state for selected known API jobs.",
        legacy_commands=("mineru-api-poll",),
        legacy_support_status="partial_selection",
        mutation_level=ApiMutationLevel.REPORT_ONLY,
        requires_selected_chunks=True,
        dry_run_available=False,
        danger_zone_handles=("S3-LH-014", "S3-LH-020", "S3-LH-021"),
        notes="Polling does not define timeout/termination policy.",
    ),
    ApiWorkflowOperation.FETCH_SELECTED: ApiOperationDescriptor(
        operation=ApiWorkflowOperation.FETCH_SELECTED,
        label="Fetch selected returns",
        description="Download/extract selected API full ZIP returns when result URLs exist.",
        legacy_commands=("mineru-api-fetch",),
        mutation_level=ApiMutationLevel.LOCAL_FILES,
        requires_selected_chunks=True,
        dry_run_available=False,
        danger_zone_handles=("S3-LH-016", "S3-LH-017", "S3-LH-021", "S3-LH-022"),
    ),
    ApiWorkflowOperation.REFETCH_SELECTED: ApiOperationDescriptor(
        operation=ApiWorkflowOperation.REFETCH_SELECTED,
        label="Refetch selected downloads",
        description="Refetch local API ZIP artifacts without spending token quota.",
        legacy_commands=("section3-api-refetch-downloads", "mineru-api-fetch --clear-degenerate"),
        legacy_support_status="direct_or_compat",
        mutation_level=ApiMutationLevel.LOCAL_FILES,
        spends_token=False,
        requires_selected_chunks=True,
        dry_run_available=True,
        danger_zone_handles=("S3-LH-013", "S3-LH-017", "S3-LH-021", "S3-LH-022"),
        notes="Refetch is local/download recovery, not conversion retry.",
    ),
    ApiWorkflowOperation.RETRY_SELECTED: ApiOperationDescriptor(
        operation=ApiWorkflowOperation.RETRY_SELECTED,
        label="Retry selected conversions",
        description="Submit selected failed conversions again with explicit confirmation.",
        legacy_commands=("section3-api-retry-conversions",),
        mutation_level=ApiMutationLevel.LOCAL_AND_REMOTE,
        spends_token=True,
        requires_token_confirmation=True,
        requires_source_pdf=True,
        requires_selected_chunks=True,
        dry_run_available=True,
        danger_zone_handles=("S3-LH-013", "S3-LH-018", "S3-LH-021", "S3-LH-022"),
        notes="Retry spends API quota and must not be inferred from old status strings alone.",
    ),
    ApiWorkflowOperation.REUPLOAD_SELECTED: ApiOperationDescriptor(
        operation=ApiWorkflowOperation.REUPLOAD_SELECTED,
        label="Reupload selected chunks",
        description="Prepare selected source PDFs for a fresh upload route.",
        legacy_commands=("section3-reupload-queue", "section3-api-run-upload-partitions"),
        legacy_support_status="partial",
        mutation_level=ApiMutationLevel.LOCAL_AND_REMOTE,
        spends_token=True,
        requires_token_confirmation=True,
        requires_source_pdf=True,
        requires_selected_chunks=True,
        dry_run_available=True,
        danger_zone_handles=("S3-LH-015", "S3-LH-021", "S3-LH-022"),
        notes="Missing-item reupload orchestration is not complete yet.",
    ),
    ApiWorkflowOperation.NORMALIZE_SELECTED: ApiOperationDescriptor(
        operation=ApiWorkflowOperation.NORMALIZE_SELECTED,
        label="Normalize selected returns",
        description="Promote valid selected API/manual returns into active evidence packages.",
        legacy_commands=("normalize-api-returns",),
        legacy_support_status="partial_selection",
        mutation_level=ApiMutationLevel.LOCAL_FILES,
        requires_selected_chunks=True,
        dry_run_available=False,
        danger_zone_handles=("S3-LH-005", "S3-LH-016", "S3-LH-019"),
    ),
    ApiWorkflowOperation.BUILD_REUPLOAD_QUEUE: ApiOperationDescriptor(
        operation=ApiWorkflowOperation.BUILD_REUPLOAD_QUEUE,
        label="Build reupload queue",
        description="Build/show a compact reupload/retry queue without executing recovery.",
        legacy_commands=("section3-reupload-queue",),
        mutation_level=ApiMutationLevel.REPORT_ONLY,
        dry_run_available=True,
        danger_zone_handles=("S3-LH-007", "S3-LH-015", "S3-LH-024"),
    ),
}


API_WORKFLOW_PRESETS: dict[ApiWorkflowPreset, ApiWorkflowPresetDescriptor] = {
    ApiWorkflowPreset.STATUS_ONLY: ApiWorkflowPresetDescriptor(
        preset=ApiWorkflowPreset.STATUS_ONLY,
        label="Status only",
        operations=(ApiWorkflowOperation.STATUS,),
        notes="Safe status/report refresh option.",
    ),
    ApiWorkflowPreset.FETCH_AND_NORMALIZE_SELECTED: ApiWorkflowPresetDescriptor(
        preset=ApiWorkflowPreset.FETCH_AND_NORMALIZE_SELECTED,
        label="Fetch then normalize selected",
        operations=(ApiWorkflowOperation.FETCH_SELECTED, ApiWorkflowOperation.NORMALIZE_SELECTED),
        requires_selected_chunks=True,
        notes="Fixed operation sequence; state-machine eligibility is future work.",
    ),
    ApiWorkflowPreset.REFRESH_DOWNLOADS_SELECTED: ApiWorkflowPresetDescriptor(
        preset=ApiWorkflowPreset.REFRESH_DOWNLOADS_SELECTED,
        label="Refetch then normalize selected",
        operations=(ApiWorkflowOperation.REFETCH_SELECTED, ApiWorkflowOperation.NORMALIZE_SELECTED),
        requires_selected_chunks=True,
        notes="Download recovery option; does not spend token quota.",
    ),
    ApiWorkflowPreset.RETRY_CONVERSIONS_SELECTED: ApiWorkflowPresetDescriptor(
        preset=ApiWorkflowPreset.RETRY_CONVERSIONS_SELECTED,
        label="Retry selected conversions",
        operations=(ApiWorkflowOperation.RETRY_SELECTED, ApiWorkflowOperation.FETCH_SELECTED, ApiWorkflowOperation.NORMALIZE_SELECTED),
        requires_selected_chunks=True,
        requires_confirmation=True,
        notes="Token-spending option. Must stay explicit until state policy is stable.",
    ),
    ApiWorkflowPreset.REUPLOAD_SELECTED: ApiWorkflowPresetDescriptor(
        preset=ApiWorkflowPreset.REUPLOAD_SELECTED,
        label="Reupload selected chunks",
        operations=(ApiWorkflowOperation.REUPLOAD_SELECTED, ApiWorkflowOperation.FETCH_SELECTED, ApiWorkflowOperation.NORMALIZE_SELECTED),
        requires_selected_chunks=True,
        requires_confirmation=True,
        notes="Foundation only; missing-item orchestration remains an open handle.",
    ),
}


def normalize_api_workflow_operation(value: ApiWorkflowOperation | str) -> ApiWorkflowOperation:
    """Normalize operation labels or raise ValueError."""
    text = str(value.value if isinstance(value, ApiWorkflowOperation) else value or "").strip().lower().replace("-", "_")
    for operation in ApiWorkflowOperation:
        if text in {operation.value, operation.name.lower()}:
            return operation
    raise ValueError(f"Unknown API workflow operation: {value!r}")


def normalize_api_workflow_preset(value: ApiWorkflowPreset | str) -> ApiWorkflowPreset:
    """Normalize preset labels or raise ValueError."""
    text = str(value.value if isinstance(value, ApiWorkflowPreset) else value or "").strip().lower().replace("-", "_")
    for preset in ApiWorkflowPreset:
        if text in {preset.value, preset.name.lower()}:
            return preset
    raise ValueError(f"Unknown API workflow preset: {value!r}")


def get_api_operation_descriptor(operation: ApiWorkflowOperation | str) -> ApiOperationDescriptor:
    """Return the operation descriptor."""
    return API_OPERATION_DESCRIPTORS[normalize_api_workflow_operation(operation)]


def get_api_workflow_preset_descriptor(preset: ApiWorkflowPreset | str) -> ApiWorkflowPresetDescriptor:
    """Return the preset descriptor."""
    return API_WORKFLOW_PRESETS[normalize_api_workflow_preset(preset)]


def list_api_workflow_operations() -> tuple[str, ...]:
    """Return stable operation values in declaration order."""
    return tuple(operation.value for operation in ApiWorkflowOperation)


def list_api_workflow_presets() -> tuple[str, ...]:
    """Return manageable future one-button preset values."""
    return tuple(preset.value for preset in ApiWorkflowPreset)


def operation_contract_rows() -> list[dict[str, str]]:
    """Return all operation descriptors as compact rows."""
    return [API_OPERATION_DESCRIPTORS[operation].as_contract_row() for operation in ApiWorkflowOperation]


def workflow_preset_contract_rows() -> list[dict[str, str]]:
    """Return all preset descriptors as compact rows."""
    return [API_WORKFLOW_PRESETS[preset].as_contract_row() for preset in ApiWorkflowPreset]


def operation_is_token_spending(operation: ApiWorkflowOperation | str) -> bool:
    """Return whether the operation may spend API token quota."""
    return get_api_operation_descriptor(operation).spends_token


def operation_requires_selection(operation: ApiWorkflowOperation | str) -> bool:
    """Return whether the operation needs explicit chunk selection."""
    return get_api_operation_descriptor(operation).requires_selected_chunks


def operation_requires_confirmation(operation: ApiWorkflowOperation | str) -> bool:
    """Return whether the operation needs explicit confirmation."""
    descriptor = get_api_operation_descriptor(operation)
    return descriptor.requires_token_confirmation or descriptor.spends_token


def operation_is_mutating(operation: ApiWorkflowOperation | str) -> bool:
    """Return whether the operation mutates local or remote state."""
    return get_api_operation_descriptor(operation).mutation_level not in {
        ApiMutationLevel.NONE,
        ApiMutationLevel.REPORT_ONLY,
    }
