"""Pure Section 3 report-row builders.

These helpers build compact rows only. They do not scan the filesystem and do
not make CSV files identity authority.
"""

from __future__ import annotations

from typing import Any

from book_pipeline_core.shared.nomenclature import (
    classify_project_mismatch,
    project_scoped_name_to_dict,
)

from .report_policy import compact_path_reference


def make_section3_meta_row(*, schema_version: str, pipeline_version: str, generated_at: str) -> dict[str, str]:
    """Return the common Section 3 report metadata row."""
    return {
        "schema_version": str(schema_version or ""),
        "pipeline_version": str(pipeline_version or ""),
        "generated_at": str(generated_at or ""),
    }


def make_identity_observation_row(
    *,
    chunk_id: str = "",
    project_id: str = "",
    page_range_handle: str = "",
    lane: str = "",
    revision: str = "",
    observed_name: str = "",
    status: str = "",
    reason_code: str = "",
) -> dict[str, str]:
    """Build a compact identity observation row without path mediation."""
    return {
        "chunk_id": str(chunk_id or ""),
        "project_id": str(project_id or ""),
        "page_range_handle": str(page_range_handle or ""),
        "lane": str(lane or ""),
        "revision": str(revision or ""),
        "observed_name": str(observed_name or ""),
        "status": str(status or ""),
        "reason_code": str(reason_code or ""),
    }


def make_compact_path_group_row(
    *,
    path_group_id: str,
    base_path: str,
    purpose: str = "",
    path_count: int = 0,
    file_count: int = 0,
    total_bytes: int = 0,
    content_multiset_hash: str = "",
) -> dict[str, Any]:
    """Build a path-group row that keeps roots grouped."""
    reference = compact_path_reference(path_group_id, "")
    return {
        "path_group_id": str(path_group_id or ""),
        "base_path": str(base_path or ""),
        "path_scope": "project_relative",
        "purpose": str(purpose or ""),
        "path_count": int(path_count or 0),
        "file_count": int(file_count or 0),
        "total_bytes": int(total_bytes or 0),
        "content_multiset_hash": str(content_multiset_hash or ""),
        "path_reference_status": reference["path_reference_status"],
        "reason_code": reference["reason_code"],
    }


def make_legacy_assumption_handle_row(
    *,
    handle_id: str,
    name: str,
    current_status: str,
    risk: str,
    future_action: str,
) -> dict[str, str]:
    """Build one tri-editable legacy assumption handle row."""
    return {
        "handle_id": str(handle_id or ""),
        "name": str(name or ""),
        "current_status": str(current_status or ""),
        "risk": str(risk or ""),
        "future_action": str(future_action or ""),
    }


def make_nomenclature_mismatch_row(
    *,
    expected_project_id: str,
    observed_name: str,
    expected_lane: str = "",
    observed_lane: str = "",
    expected_object_kind: str = "",
    observed_object_kind: str = "",
) -> dict[str, str]:
    """Build a compact row describing naming mismatch evidence."""
    project_info = project_scoped_name_to_dict(classify_project_mismatch(expected_project_id, observed_name))
    lane_status = "ok"
    lane_reason = ""
    if expected_lane and observed_lane and str(expected_lane) != str(observed_lane):
        lane_status = "wrong_lane"
        lane_reason = "LANE_MISMATCH"
    object_status = "ok"
    object_reason = ""
    if expected_object_kind and observed_object_kind and str(expected_object_kind) != str(observed_object_kind):
        object_status = "wrong_object_kind"
        object_reason = "OBJECT_KIND_MISMATCH"
    status_values = [project_info["status"], lane_status, object_status]
    final_status = "ok" if all(value in {"ok", ""} for value in status_values) else ";".join(value for value in status_values if value and value != "ok")
    reasons = [project_info["reason_code"], lane_reason, object_reason]
    return {
        "expected_project_id": str(expected_project_id or ""),
        "observed_name": str(observed_name or ""),
        "observed_project_id": project_info["observed_project_id"],
        "expected_lane": str(expected_lane or ""),
        "observed_lane": str(observed_lane or ""),
        "expected_object_kind": str(expected_object_kind or ""),
        "observed_object_kind": str(observed_object_kind or ""),
        "status": final_status,
        "reason_code": ";".join(reason for reason in reasons if reason),
    }
