"""Compatibility adapters for Section 3 API workflow operations.

These helpers map architecture.8 operation handles to old CLI surfaces. They are
non-executing hints only; old commands remain the behavior authority until a
future workflow patch explicitly delegates to operation drivers.
"""

from __future__ import annotations

from .api_workflow_operations import (
    ApiWorkflowOperation,
    get_api_operation_descriptor,
    normalize_api_workflow_operation,
)


LEGACY_COMMAND_OPERATION_MAP: dict[str, tuple[ApiWorkflowOperation, ...]] = {
    "section3-return-status": (ApiWorkflowOperation.STATUS,),
    "mineru-api-token-status": (ApiWorkflowOperation.STATUS,),
    "section3-api-run-upload-partitions": (
        ApiWorkflowOperation.SUBMIT_SELECTED,
        ApiWorkflowOperation.REUPLOAD_SELECTED,
    ),
    "mineru-api-submit": (ApiWorkflowOperation.SUBMIT_SELECTED,),
    "mineru-api-run": (ApiWorkflowOperation.SUBMIT_SELECTED,),
    "mineru-api-poll": (ApiWorkflowOperation.POLL_SELECTED,),
    "mineru-api-fetch": (ApiWorkflowOperation.FETCH_SELECTED, ApiWorkflowOperation.REFETCH_SELECTED),
    "section3-api-refetch-downloads": (ApiWorkflowOperation.REFETCH_SELECTED,),
    "section3-api-retry-conversions": (ApiWorkflowOperation.RETRY_SELECTED,),
    "normalize-api-returns": (ApiWorkflowOperation.NORMALIZE_SELECTED,),
    "section3-reupload-queue": (
        ApiWorkflowOperation.BUILD_REUPLOAD_QUEUE,
        ApiWorkflowOperation.REUPLOAD_SELECTED,
    ),
}


def legacy_commands_for_operation(operation: ApiWorkflowOperation | str) -> tuple[str, ...]:
    """Return old command names that can perform or approximate an operation."""
    return get_api_operation_descriptor(operation).legacy_commands


def operations_for_legacy_command(command_name: str) -> tuple[str, ...]:
    """Return operation handles associated with an old command name."""
    command = str(command_name or "").strip()
    return tuple(operation.value for operation in LEGACY_COMMAND_OPERATION_MAP.get(command, ()))


def primary_legacy_command_for_operation(operation: ApiWorkflowOperation | str) -> str:
    """Return the first old command hint for an operation."""
    commands = legacy_commands_for_operation(operation)
    return commands[0] if commands else ""


def operation_selection_flag_hint(operation: ApiWorkflowOperation | str) -> str:
    """Return the legacy selection flag when a command supports chunk selection."""
    descriptor = get_api_operation_descriptor(operation)
    return "--chunks" if descriptor.requires_selected_chunks else ""


def operation_confirmation_flag_hint(operation: ApiWorkflowOperation | str) -> str:
    """Return the legacy confirmation flag for token-spending operations."""
    normalized = normalize_api_workflow_operation(operation)
    if normalized == ApiWorkflowOperation.RETRY_SELECTED:
        return "--confirm-conversion-retry"
    if get_api_operation_descriptor(normalized).requires_token_confirmation:
        return "explicit_user_confirmation_required"
    return ""


def legacy_cli_hint_row(operation: ApiWorkflowOperation | str) -> dict[str, str]:
    """Return a compact non-executing CLI compatibility hint."""
    descriptor = get_api_operation_descriptor(operation)
    return {
        "operation": descriptor.operation.value,
        "primary_legacy_command": primary_legacy_command_for_operation(descriptor.operation),
        "legacy_commands": ";".join(descriptor.legacy_commands),
        "legacy_support_status": descriptor.legacy_support_status,
        "selection_flag": operation_selection_flag_hint(descriptor.operation),
        "confirmation_flag": operation_confirmation_flag_hint(descriptor.operation),
        "dry_run_available": "yes" if descriptor.dry_run_available else "no",
    }
