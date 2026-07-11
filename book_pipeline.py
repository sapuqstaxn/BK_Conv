#!/usr/bin/env python3
"""
book_pipeline.py

Phase 2 book-to-MinerU pipeline manager.

This script is intentionally beginner-safe and file-based. It can also call the
MinerU API when explicitly requested. It prepares upload queues, normalizes MinerU returns, audits images,
scans obvious mistakes, and assembles normalized Markdown.

Only PDF inspection and PDF splitting require PyMuPDF:
    python -m pip install pymupdf

Run from the project folder unless using the `init` command.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import difflib
import json
import hashlib
import html
import mimetypes
import os
import re
import shutil
import sys
import time
import zipfile
from pathlib import Path
from urllib.parse import unquote, urlparse
from urllib.request import Request, urlopen

from book_pipeline_core.shared.csv_io import (
    read_csv as core_read_csv,
    write_csv as core_write_csv,
    write_csv_preserve_fields as core_write_csv_preserve_fields,
)
from book_pipeline_core.shared.json_io import (
    read_json_safely as core_read_json_safely,
    write_json_safely as core_write_json_safely,
)
from book_pipeline_core.shared.naming import (
    natural_key as core_natural_key,
    sanitize_name as core_sanitize_name,
)
from book_pipeline_core.shared.path_utils import (
    path_is_inside as core_path_is_inside,
    rel_to_project as core_rel_to_project,
)
from book_pipeline_core.shared.text_io import (
    read_text_safely as core_read_text_safely,
    write_text_safely as core_write_text_safely,
)
from book_pipeline_core.shared.time_utils import current_timestamp as core_current_timestamp
from book_pipeline_core.sections.section3_conversion_exchange.report_schemas import (
    SECTION3_API_ARTIFACT_AUDIT_FIELDS,
    SECTION3_API_CAMPAIGN_PLAN_FIELDS,
    SECTION3_API_CAMPAIGN_SCHEMA_VERSION,
    SECTION3_API_PAGE_COVERAGE_FIELDS,
    SECTION3_API_RECOVERY_CLASS_FIELDS,
    SECTION3_API_RECOVERY_WORKFLOW_PREVIEW_FIELDS,
    SECTION3_API_RECOVERY_WORKFLOW_PREVIEW_SUMMARY_FIELDS,
    SECTION3_API_LANE_DEBUG_QUESTION_FIELDS,
    SECTION3_API_LANE_PRACTICE_FIELDS,
    SECTION3_API_LANE_PRACTICE_SUMMARY_FIELDS,
    SECTION3_EXTERNAL_ORPHAN_ADOPTION_DEFERRED_FIELDS,
    SECTION3_MANUAL_RETURN_DEPOSIT_CANDIDATE_FIELDS,
    SECTION3_PATCH_CORRIDOR_CANDIDATE_FIELDS,
    SECTION3_REGISTERED_RETURN_COVERAGE_FIELDS,
    SECTION3_RETURN_STEWARDSHIP_MAP_FIELDS,
    SECTION3_RETURN_STEWARDSHIP_SUMMARY_FIELDS,
    SECTION3_NORMALIZATION_PRACTICE_FIELDS,
    SECTION3_RETURN_COVERAGE_NORMALIZATION_PRACTICE_FIELDS,
    SECTION3_RETURN_COVERAGE_PROOF_PRACTICE_FIELDS,
    SECTION3_RETURN_PRACTICE_DEBUG_QUESTION_FIELDS,
    SECTION3_RETURN_PRACTICE_SUMMARY_FIELDS,
    SECTION3_EVIDENCE_RISK_REGISTER_FIELDS,
    SECTION3_EVIDENCE_RELATIONSHIP_FIELDS,
    SECTION3_REPORT_LINEAGE_REGISTER_FIELDS,
    SECTION3_REPORT_CONFLICT_REGISTER_FIELDS,
    SECTION3_CLEANUP_RISK_CANDIDATE_FIELDS,
    SECTION3_EVIDENCE_REPORT_RISK_SUMMARY_FIELDS,
    SECTION3_PATCH_STAGE_EVENT_FIELDS,
    SECTION3_PATCH_STAGING_REGISTER_FIELDS,
    SECTION3_PATCH_STAGE_VALIDATION_FIELDS,
    SECTION3_PATCH_REENTRY_PREVIEW_FIELDS,
    SECTION3_PATCH_STAGING_SUMMARY_FIELDS,
    SECTION3_STEWARDSHIP_TRANSITION_PREVIEW_FIELDS,
    SECTION3_STEWARDSHIP_TRANSITION_DEBUG_QUESTION_FIELDS,
    SECTION3_STEWARDSHIP_TRANSITION_SUMMARY_FIELDS,
    SECTION3_LANE_MEDIATION_MAP_FIELDS,
    SECTION3_LANE_SERVICE_FIELDS,
    SECTION3_MEDIATING_FORM_FIELDS,
    SECTION3_API_REQUEST_BATCH_CHUNK_FIELDS,
    SECTION3_API_REQUEST_BATCH_PLAN_FIELDS,
    SECTION3_API_RUN_PREVIEW_FIELDS,
    SECTION3_API_TASK_STATE_FIELDS,
    SECTION3_API_TOKEN_REGISTRY_FIELDS,
    SECTION3_EXCEPTION_FIELDS,
    SECTION3_PARTITION_PROFILE_SCHEMA_VERSION,
    SECTION3_REUPLOAD_QUEUE_FIELDS,
    SECTION3_RETURN_GROUP_FIELDS,
    SECTION3_RETURN_OBJECT_FIELDS,
    SECTION3_RETURN_OBJECT_SCHEMA_VERSION,
    SECTION3_TOKEN_CHUNK_ASSIGNMENT_FIELDS,
    SECTION3_UPLOAD_COVERAGE_FIELDS,
    SECTION3_UPLOAD_PARTITION_FIELDS,
    SECTION3_UPLOAD_PARTITION_PLAN_SCHEMA_VERSION,
    SECTION3_UPLOAD_PARTITION_RISK_FIELDS,
    SECTION3_UPLOAD_SCOPE_FIELDS,
)

from book_pipeline_core.sections.section3_conversion_exchange import (
    api_recovery_preview as section3_api_recovery_preview,
    api_recovery_preview_profiles as section3_api_recovery_preview_profiles,
    api_recovery_workflow as section3_api_recovery_workflow,
    api_lane_practice as section3_api_lane_practice,
    return_stewardship as section3_return_stewardship,
    return_coverage_normalization_practice as section3_return_coverage_normalization_practice,
    evidence_report_risk_register as section3_evidence_report_risk_register,
    patch_staging as section3_patch_staging,
    stewardship_transition_preview as section3_stewardship_transition_preview,
    api_upload_workflow as section3_api_upload_workflow,
    api_upload_workflow_policy as section3_api_upload_workflow_policy,
    api_workflow_operations as section3_api_workflow_operations,
    lane_mediation as section3_lane_mediation,
    chunk_selection as section3_chunk_selection,
    return_nomenclature_gate as section3_return_nomenclature_gate,
    coverage_state as section3_coverage_state,
    identity_matching as section3_identity_matching,
    legacy_api_operation_adapters as section3_legacy_api_operation_adapters,
    legacy_dialects as section3_legacy_dialects,
    legacy_row_adapters as section3_legacy_row_adapters,
    recovery_policy as section3_recovery_policy,
    report_policy as section3_report_policy,
    report_rows as section3_report_rows,
)

from section3_api_orchestration import (
    API_REFETCH_PLAN_FIELDS as SECTION3_API_REFETCH_PLAN_FIELDS,
    PAGE_RANGE_HANDLE_FIELDS as SECTION3_PAGE_RANGE_HANDLE_FIELDS,
    TOKEN_POOL_FIELDS as SECTION3_API_TOKEN_POOL_FIELDS,
    TokenPoolItem,
    allocate_chunks_to_tokens,
    build_page_range_handle_rows,
    build_refetch_plan_rows,
    extract_page_range_handle,
    group_assigned_chunks_into_requests,
    normalise_token_pool_rows,
    selected_page_count as section3_api_selected_page_count,
    single_token_pool_item,
)

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".bmp", ".tif", ".tiff"}
YES_VALUES = {"yes", "y", "true", "1", "process", "now"}
NO_VALUES = {"no", "n", "false", "0", "defer", "later", "skip"}

PROJECT_FOLDERS = [
    "00_source_pdf",
    "01_plan",
    "02_upload_queue",
    "03_return_inbox/client",
    "03_return_inbox/web",
    "03_return_inbox/raw",
    "04_normalized_mineru",
    "04_marked_md",
    "05_review/page_previews",
    "05_review/regex",
    "06_assembled",
    "07_reports",
    "07_reports/adoption",
    "08_deferred_scope",
    "99_import_buffer",
]

PROJECTS_CSV_FIELDS = [
    "project_id",
    "short_name",
    "display_title",
    "project_dir",
    "status",
    "created_at",
    "last_stage",
    "notes",
]

MANIFEST_FIELD_ORDER = [
    "schema_version",
    "project_id",
    "book_id",
    "short_name",
    "display_title",
    "source_pdf",
    "original_pdf_name",
    "default_quality",
    "noisy_max_pages",
    "moderate_max_pages",
    "pristine_max_pages",
    "batch_size",
    "upload_method_default",
]

WEB_ASSET_FIELDS = [
    "clean_name",
    "source_file",
    "source_ref_kind",
    "source_ref_redacted",
    "source_ref_hash",
    "local_path",
    "status",
]

WEB_FAILED_FIELDS = [
    "clean_name",
    "source_file",
    "source_ref_kind",
    "source_ref_redacted",
    "source_ref_hash",
    "error",
]

WEB_RETRY_FIELDS = [
    "source_file",
    "source_ref_redacted",
    "source_ref_hash",
    "status",
    "error",
]

NORMALIZED_ASSET_COMPACT_FIELDS = [
    "md_file",
    "ref",
    "source_ref_kind",
    "source_ref_redacted",
    "source_ref_hash",
    "asset_path",
    "new_ref",
    "status",
    "note",
]

ADOPTION_REPORT_FIELDS = [
    "source_path",
    "dest_path",
    "kind",
    "status",
    "note",
]

ZIP_EXTRACT_REPORT_FIELDS = [
    "zip_path",
    "member_name",
    "dest_path",
    "status",
    "note",
]


RETURN_IDENTITY_FIELDS = [
    "return_id",
    "upload_name",
    "return_name",
    "return_container",
    "return_kind",
    "inner_name",
    "source_path",
    "working_name",
    "normalized_name",
    "upload_index",
    "unit_id",
    "page_start",
    "page_end",
    "quality",
    "match_method",
    "confidence",
    "status",
    "notes",
]

RETURN_IDENTITY_RESOLUTION_FIELDS = [
    "source_path",
    "candidate_names",
    "chosen_upload_name",
    "matched_upload_manifest_row",
    "upload_index",
    "unit_id",
    "page_start",
    "page_end",
    "quality",
    "confidence",
    "status",
]

CLIENT_RETURN_STORAGE_FIELDS = [
    "source_folder",
    "path",
    "rel_path",
    "category",
    "referenced_by_md",
    "size_bytes",
    "action",
    "status",
    "note",
]

STORAGE_AUDIT_FIELDS = [
    "rel_path",
    "exists",
    "file_count",
    "total_bytes",
]

MINERU_API_JOB_FIELDS = [
    "local_batch_id",
    "api_batch_id",
    "upload_index",
    "data_id",
    "file_name",
    "pdf_path",
    "file_size_bytes",
    "estimated_pages",
    "token_label",
    "token_hash",
    "model_version",
    "language",
    "is_ocr",
    "enable_formula",
    "enable_table",
    "submit_status",
    "upload_status",
    "http_status",
    "trace_id",
    "created_at",
    "request_json_path",
    "response_json_path",
    "notes",
]

MINERU_API_RESULT_FIELDS = [
    "api_batch_id",
    "file_name",
    "data_id",
    "state",
    "err_msg",
    "full_zip_url",
    "extracted_pages",
    "total_pages",
    "start_time",
    "poll_status",
    "trace_id",
    "result_json_path",
    "polled_at",
]

MINERU_API_FETCH_FIELDS = [
    "api_batch_id",
    "file_name",
    "data_id",
    "full_zip_url",
    "zip_path",
    "extract_dir",
    "full_md_path",
    "status",
    "bytes",
    "zip_status",
    "zip_member_count",
    "required_files_status",
    "artifact_status",
    "exception_code",
    "notes",
]

MINERU_API_NORMALIZE_FIELDS = [
    "source_folder",
    "data_id",
    "clean_name",
    "output_folder",
    "status",
    "storage_mode",
    "image_scope",
    "image_name_mode",
    "image_ref_sources",
    "markdown_images",
    "evidence_images",
    "omitted_images",
    "missing_images",
    "json_files_rewritten",
    "html_files_rewritten",
    "evidence_files",
    "evidence_manifest",
    "image_inventory",
    "source_cleanup",
    "notes",
]

IMAGE_EVIDENCE_INVENTORY_FIELDS = [
    "chunk_id",
    "image_id",
    "current_path",
    "usage_bucket",
    "candidate_kind",
    "source_ref_kind",
    "source_refs",
    "page_idx",
    "block_id",
    "bbox",
    "width",
    "height",
    "aspect_ratio",
    "file_size_bytes",
    "hash_short",
    "keep_decision",
    "review_status",
    "reason",
]

PROJECT_STORAGE_LAYOUT_ROLE_FIELDS = [
    "role",
    "path",
    "absolute_path",
    "exists",
    "notes",
]

SECTION3_PATH_GROUP_FIELDS = [
    "schema_version",
    "pipeline_version",
    "generated_at",
    "path_group_id",
    "base_path",
    "path_scope",
    "purpose",
    "path_count",
    "file_count",
    "total_bytes",
    "content_multiset_hash",
]

SECTION3_OPERATION_GROUP_FIELDS = [
    "schema_version",
    "pipeline_version",
    "generated_at",
    "operation_group_id",
    "operation",
    "item_kind",
    "evidence_role",
    "source_kind",
    "source_group",
    "dest_group",
    "status",
    "chunk_count",
    "file_count",
    "total_bytes",
    "content_multiset_hash",
    "notes_code",
]

SECTION3_CHUNK_GROUP_FIELDS = [
    "schema_version",
    "pipeline_version",
    "generated_at",
    "operation_group_id",
    "chunk_id",
    "source_suffix",
    "dest_suffix",
    "file_count",
    "total_bytes",
    "content_multiset_hash",
    "status",
    "notes_code",
]

SECTION3_STORAGE_SUMMARY_FIELDS = [
    "schema_version",
    "pipeline_version",
    "generated_at",
    "storage_group_id",
    "path_group",
    "path_suffix",
    "item_kind",
    "category",
    "file_count",
    "total_bytes",
    "safe_to_delete",
    "recommended_action",
    "status",
    "reason_code",
]

SECTION3_CLEANUP_PLAN_FIELDS = [
    "schema_version",
    "pipeline_version",
    "generated_at",
    "cleanup_group_id",
    "path_group",
    "path_suffix",
    "item_kind",
    "category",
    "file_count",
    "total_bytes",
    "safe_to_delete",
    "action",
    "status",
    "reason_code",
]

SECTION3_EXCEPTION_FIELDS = [
    "schema_version",
    "pipeline_version",
    "generated_at",
    "exception_id",
    "chunk_id",
    "phase",
    "severity",
    "item_kind",
    "path_group",
    "path_suffix",
    "reason_code",
    "action_required",
    "status",
]

# Compact aliases retained for older UI labels. These now use grouped rows,
# never one row per moved image/file.
EVIDENCE_STORAGE_AUDIT_FIELDS = SECTION3_STORAGE_SUMMARY_FIELDS
EVIDENCE_LAYOUT_MIGRATION_FIELDS = SECTION3_OPERATION_GROUP_FIELDS
EVIDENCE_DUPLICATE_CLEANUP_FIELDS = SECTION3_CLEANUP_PLAN_FIELDS

REPORT_FRESHNESS_AUDIT_FIELDS = [
    "report_path",
    "report_name",
    "row_count",
    "path_reference_count",
    "missing_path_reference_count",
    "legacy_source_reference_count",
    "stale",
    "reason",
    "recommended_action",
    "archive_path",
    "status",
]

MINERU_EVIDENCE_INDEX_FIELDS = [
    "data_id",
    "return_dir",
    "full_md",
    "content_list_json",
    "middle_json",
    "model_json",
    "layout_pdf",
    "span_pdf",
    "other_json_count",
    "image_count",
    "referenced_image_count",
    "json_referenced_image_count",
    "unreferenced_image_count",
    "total_bytes",
    "status",
    "notes",
]

MINERU_EVIDENCE_IMAGE_FIELDS = [
    "data_id",
    "return_dir",
    "image_path",
    "referenced_by_md",
    "referenced_by_json",
    "size_bytes",
    "status",
]

MINERU_PAGE_BLOCK_FIELDS = [
    "data_id",
    "source_json",
    "block_index",
    "page_idx",
    "type",
    "text_level",
    "has_image",
    "img_path",
    "text_preview",
    "bbox",
]

MINERU_POSSIBLE_ISSUE_FIELDS = [
    "data_id",
    "return_dir",
    "issue_type",
    "path",
    "severity",
    "notes",
]

EVIDENCE_AVAILABILITY_FIELDS = [
    "data_id",
    "return_dir",
    "full_md",
    "markdown_files",
    "image_files",
    "pdf_files",
    "json_files",
    "has_markdown",
    "has_images",
    "has_source_pdf",
    "has_json",
    "has_middle_json",
    "has_content_list_json",
    "has_content_list_v2_json",
    "has_model_json",
    "has_layout_json",
    "has_block_list_json",
    "has_layout_pdf",
    "has_span_pdf",
    "has_origin_html",
    "middle_json_files",
    "content_list_json_files",
    "content_list_v2_json_files",
    "model_json_files",
    "layout_json_files",
    "block_list_json_files",
    "layout_pdf_files",
    "span_pdf_files",
    "origin_html_files",
    "evidence_strength",
    "notes",
]

MINERU_TOKEN_USAGE_FIELDS = [
    "run_id",
    "token_label",
    "token_hash",
    "token_source",
    "token_env",
    "submitted_files",
    "submitted_pages",
    "tracked_page_limit",
    "previously_tracked_pages",
    "estimated_pages_used_for_token",
    "estimated_remaining_pages",
    "expires_on",
    "created_at",
    "notes",
]

MINERU_TOKEN_STATUS_FIELDS = [
    "token_label",
    "token_hash",
    "tracked_page_limit",
    "tracked_pages_used",
    "estimated_remaining_pages",
    "expires_on",
    "latest_created_at",
    "notes",
]

# -----------------------------------------------------------------------------
# Basic helpers
# -----------------------------------------------------------------------------

def import_pymupdf():
    try:
        import pymupdf  # type: ignore
        return pymupdf
    except Exception:
        try:
            import fitz as pymupdf  # type: ignore
            return pymupdf
        except Exception:
            raise SystemExit(
                "PyMuPDF is required for this command. Install it with:\n"
                "    python -m pip install pymupdf\n"
                "Then run the command again."
            )


def read_text_safely(path: Path) -> str:
    return core_read_text_safely(path)


def write_text_safely(path: Path, text: str) -> None:
    core_write_text_safely(path, text)


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    core_write_csv(path, rows, fieldnames)


def read_csv(path: Path) -> list[dict]:
    return core_read_csv(path)


def write_csv_preserve_fields(path: Path, rows: list[dict], preferred_fields: list[str] | None = None) -> None:
    core_write_csv_preserve_fields(path, rows, preferred_fields)


def read_json_safely(path: Path, default=None):
    return core_read_json_safely(path, default=default)


def write_json_safely(path: Path, data) -> None:
    core_write_json_safely(path, data)


def current_timestamp() -> str:
    return core_current_timestamp()


def workspace_projects_csv(workspace: Path) -> Path:
    return workspace / "projects.csv"


def read_project_registry(workspace: Path) -> list[dict]:
    return read_csv(workspace_projects_csv(workspace))


def write_project_registry(workspace: Path, rows: list[dict]) -> None:
    write_csv(workspace_projects_csv(workspace), rows, PROJECTS_CSV_FIELDS)


def next_project_id(workspace: Path) -> str:
    rows = read_project_registry(workspace)
    existing = {str(r.get("project_id", "")).strip() for r in rows}
    for project_dir in (workspace / "projects").glob("b[0-9][0-9][0-9]") if (workspace / "projects").exists() else []:
        existing.add(project_dir.name)
    n = 1
    while True:
        candidate = f"b{n:03d}"
        if candidate not in existing:
            return candidate
        n += 1


def upsert_project_registry(workspace: Path, row: dict) -> None:
    rows = read_project_registry(workspace)
    key = str(row.get("project_id", "")).strip()
    replaced = False
    fixed_row = {field: row.get(field, "") for field in PROJECTS_CSV_FIELDS}
    for i, old in enumerate(rows):
        if key and old.get("project_id") == key:
            rows[i] = {field: fixed_row.get(field, old.get(field, "")) for field in PROJECTS_CSV_FIELDS}
            replaced = True
            break
    if not replaced:
        rows.append(fixed_row)
    write_project_registry(workspace, rows)


def project_registry_row(project: Path, workspace: Path, project_id: str, short_name: str, display_title: str, status: str = "active", last_stage: str = "created", notes: str = "") -> dict:
    try:
        rel_project = project.resolve().relative_to(workspace.resolve()).as_posix()
    except Exception:
        rel_project = str(project)
    return {
        "project_id": project_id,
        "short_name": short_name,
        "display_title": display_title,
        "project_dir": rel_project,
        "status": status,
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "last_stage": last_stage,
        "notes": notes,
    }


def default_manifest_data(project: Path, book_id: str | None = None) -> dict[str, str]:
    safe = sanitize_name(book_id or project.name).lower()
    return {
        "schema_version": "2",
        "project_id": safe,
        "book_id": safe,
        "short_name": safe,
        "display_title": safe,
        "source_pdf": "",
        "original_pdf_name": "",
        "default_quality": "moderate",
        "noisy_max_pages": "20",
        "moderate_max_pages": "40",
        "pristine_max_pages": "200",
        "batch_size": "20",
        "upload_method_default": "manual",
    }


def write_manifest_data(project: Path, data: dict[str, str]) -> None:
    lines = ["# Book conversion manifest", "# Display names stay here; physical paths should remain short."]
    used = set()
    for key in MANIFEST_FIELD_ORDER:
        if key in data:
            lines.append(f"{key}: {data.get(key, '')}")
            used.add(key)
    for key in sorted(k for k in data if k not in used):
        lines.append(f"{key}: {data.get(key, '')}")
    write_text_safely(manifest_path(project), "\n".join(lines).rstrip() + "\n")


def update_manifest_fields(project: Path, updates: dict[str, str], overwrite: bool = False) -> dict[str, str]:
    manifest = manifest_path(project)
    data = default_manifest_data(project, updates.get("book_id"))
    if manifest.exists():
        old = parse_simple_manifest(project)
        data.update(old)
    changed = not manifest.exists()
    for key, value in updates.items():
        if value is None:
            continue
        value = str(value)
        if overwrite or not data.get(key):
            if data.get(key) != value:
                data[key] = value
                changed = True
    # Schema 2 is backwards-compatible metadata; fill it in even for older manifests.
    if not data.get("schema_version"):
        data["schema_version"] = "2"
        changed = True
    if changed:
        write_manifest_data(project, data)
    return data


def sanitize_name(name: str) -> str:
    return core_sanitize_name(name)


def shorten_name(name: str, max_len: int = 48) -> str:
    """Shorten generated chunk/folder names to avoid Windows path-length failures."""
    clean = sanitize_name(name)
    if len(clean) <= max_len:
        return clean
    digest = hashlib.sha1(clean.encode("utf-8", errors="ignore")).hexdigest()[:8]
    keep = max(16, max_len - 9)
    return clean[:keep].rstrip("._-") + "_" + digest


def safe_filename_for_copy(name: str, max_stem_len: int = 56, default_ext: str = "") -> str:
    """
    Return a short Windows-safe filename while preserving the extension.

    This is stricter than `shorten_name()` because it is used for physical
    archive copies. MinerU web downloads can have very long names, and using
    that original name inside original_return/ can fail on Windows even if the
    normalized chunk folder itself is short.
    """
    raw = Path(str(name)).name
    suffix = Path(raw).suffix or default_ext
    stem = Path(raw).stem if Path(raw).suffix else raw
    safe_stem = shorten_name(stem, max_len=max_stem_len)
    # Avoid reserved/empty suffix weirdness.
    if suffix and not suffix.startswith("."):
        suffix = "." + suffix
    return safe_stem + suffix


def copy_file_safely(src: Path, dst: Path, overwrite: bool = True) -> None:
    """
    Copy one file while ensuring the destination parent exists.

    This wrapper is deliberately conservative because several pipeline commands
    operate in-place or near-in-place.  If source and destination identify the
    same file, do nothing instead of letting shutil raise SameFileError.  Uses
    shutil.copy2 first. If Windows CopyFile2 fails for a path issue, falls back
    to a simple Python read/write copy. Metadata preservation is less important
    here than preserving evidence.
    """
    src = Path(src)
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        try:
            if os.path.samefile(src, dst):
                return
        except Exception:
            try:
                if src.resolve() == dst.resolve():
                    return
            except Exception:
                pass
        if not overwrite:
            return
    try:
        shutil.copy2(src, dst)
    except shutil.SameFileError:
        return
    except FileNotFoundError:
        dst.parent.mkdir(parents=True, exist_ok=True)
        with src.open("rb") as fsrc, dst.open("wb") as fdst:
            shutil.copyfileobj(fsrc, fdst)


def boolish(value: str | None, default: bool = True) -> bool:
    if value is None or str(value).strip() == "":
        return default
    v = str(value).strip().lower()
    if v in YES_VALUES:
        return True
    if v in NO_VALUES:
        return False
    return default


def project_path_from_args(args) -> Path:
    return Path(getattr(args, "project", ".")).resolve()


def manifest_path(project: Path) -> Path:
    return project / "01_plan" / "book_manifest.yaml"


def parse_simple_manifest(project: Path) -> dict[str, str]:
    path = manifest_path(project)
    data: dict[str, str] = {}
    if not path.exists():
        return data
    for line in read_text_safely(path).splitlines():
        if ":" not in line or line.strip().startswith("#"):
            continue
        key, val = line.split(":", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        data[key] = val
    return data


def get_source_pdf(project: Path, pdf_arg: str | None = None) -> Path:
    if pdf_arg:
        p = Path(pdf_arg)
        if not p.is_absolute():
            p = (project / p).resolve()
        if not p.exists():
            raise SystemExit(f"PDF not found: {p}")
        return p

    data = parse_simple_manifest(project)
    pdf = data.get("source_pdf", "")
    if pdf:
        p = Path(pdf)
        if not p.is_absolute():
            p = (project / p).resolve()
        if p.exists():
            return p

    candidates = list((project / "00_source_pdf").glob("*.pdf"))
    if len(candidates) == 1:
        return candidates[0]
    if not candidates:
        raise SystemExit("No PDF found. Put one PDF in 00_source_pdf/ or pass --pdf path/to/file.pdf")
    raise SystemExit("Multiple PDFs found in 00_source_pdf/. Please pass --pdf explicitly.")


def rel_to_project(project: Path, path: Path) -> str:
    return core_rel_to_project(project, path)


def natural_key(s: str):
    return core_natural_key(s)


SECTION3_SCHEMA_VERSION = "section3.grouped.v1"


def section3_timestamp() -> str:
    return current_timestamp()


def pipeline_version() -> str:
    version_path = Path(__file__).resolve().parent / "VERSION.json"
    data = read_json_safely(version_path, {})
    if isinstance(data, dict):
        return str(data.get("version") or data.get("tag") or "")
    return ""


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    try:
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h.update(chunk)
        return "sha256:" + h.hexdigest()
    except Exception:
        return ""


def content_multiset_hash(paths: list[Path]) -> str:
    fingerprints: list[str] = []
    for path in sorted({p for p in paths if p and p.exists() and p.is_file()}, key=lambda p: natural_key(str(p))):
        fingerprints.append(f"{file_size_safely(path)}:{file_sha256(path)}")
    h = hashlib.sha256()
    for item in sorted(fingerprints):
        h.update(item.encode("utf-8", "replace"))
        h.update(b"\n")
    return "sha256:" + h.hexdigest() if fingerprints else ""


def section3_known_path_bases(project: Path) -> list[tuple[str, str, str]]:
    """Return broad report path groups. Do not create per-chunk/per-file bases."""
    entries = [
        ("SRC_CLIENT", "03_return_inbox/client", "legacy/client return source"),
        ("SRC_API", "03_return_inbox/api", "api return source"),
        ("SRC_WEB", "03_return_inbox/web", "web return source"),
        ("SRC_RAW", "03_return_inbox/raw", "raw/orphan return source"),
        ("SRC_INCOMING", "03_return_inbox/incoming", "unified return drop zone"),
        ("RETURN_INBOX", "03_return_inbox", "return inbox fallback"),
        ("UPLOAD_QUEUE", "02_upload_queue", "Section 3 MinerU upload partition queue"),
        ("ACTIVE_NORMALIZED", "04_normalized_mineru", "active normalized package"),
        ("REPORTS", "07_reports", "reports"),
        ("IMPORT_BUFFER", "99_import_buffer", "import buffer"),
        ("SOURCE_PDF", "00_source_pdf", "source PDF area"),
        ("PLAN", "01_plan", "planning manifests"),
        ("PROJECT", ".", "project root fallback"),
    ]
    return entries


def section3_path_group_for(project: Path, path: Path | str) -> tuple[str, str, str]:
    rel = rel_to_project(project, Path(path)).replace("\\", "/").strip("/")
    if not rel:
        return "PROJECT", ".", ""
    best: tuple[str, str, str] | None = None
    best_len = -1
    for group_id, base, purpose in section3_known_path_bases(project):
        base_norm = base.strip("/").replace("\\", "/")
        if base_norm == ".":
            matched = True
            base_len = 0
        else:
            matched = rel == base_norm or rel.startswith(base_norm + "/")
            base_len = len(base_norm)
        if matched and base_len > best_len:
            best = (group_id, base_norm if base_norm else ".", purpose)
            best_len = base_len
    if best is None:
        first = rel.split("/", 1)[0]
        return "PROJECT", ".", rel
    group_id, base, purpose = best
    suffix = rel
    if base != ".":
        suffix = rel[len(base):].lstrip("/") if rel.startswith(base) else rel
    return group_id, base, suffix


def section3_group_suffix(project: Path, path: Path | str) -> str:
    return section3_path_group_for(project, path)[2]


def section3_common_suffix(paths: list[Path], project: Path) -> str:
    suffixes = [section3_group_suffix(project, p) for p in paths if p]
    suffixes = [s for s in suffixes if s]
    if not suffixes:
        return ""
    if len(suffixes) == 1:
        return suffixes[0]
    parts = [s.split("/") for s in suffixes]
    common: list[str] = []
    for columns in zip(*parts):
        if len(set(columns)) == 1:
            common.append(columns[0])
        else:
            break
    if common:
        return "/".join(common)
    # Fall back to the shallowest differentiating suffix, not the full file paths.
    heads = sorted({s.split("/", 1)[0] for s in suffixes if s})
    return "{multiple:" + ",".join(heads[:8]) + ("..." if len(heads) > 8 else "") + "}"


def section3_summary_base(path: Path, project: Path) -> dict:
    group_id, base, suffix = section3_path_group_for(project, path)
    return {"path_group": group_id, "base_path": base, "path_suffix": suffix}


def section3_file_stats(paths: list[Path]) -> tuple[int, int, str]:
    files = [p for p in paths if p and p.exists() and p.is_file()]
    total = sum(file_size_safely(p) for p in files)
    return len(files), total, content_multiset_hash(files)


def section3_dir_file_paths(path: Path) -> list[Path]:
    if path.is_file():
        return [path]
    if path.is_dir():
        return sorted([p for p in path.rglob("*") if p.is_file()], key=lambda p: natural_key(str(p)))
    return []


def section3_write_verbose_file_log(project: Path, records: list[dict], name: str) -> Path:
    out = role_path(project, "reports_dir", "07_reports") / "debug" / name
    out.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(out, "wt", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    return out


def section3_report_meta() -> dict:
    return {
        "schema_version": SECTION3_SCHEMA_VERSION,
        "pipeline_version": pipeline_version(),
        "generated_at": section3_timestamp(),
    }


def section3_truncate_preview(values, limit: int = 20) -> str:
    return section3_report_policy.truncate_preview(values, limit)


def section3_grouped_status_counts(rows: list[dict], field: str) -> dict[str, int]:
    return section3_report_policy.grouped_status_counts(rows, field)


def section3_status_count(rows: list[dict], field: str, value: str) -> int:
    return section3_report_policy.status_count(rows, field, value)


def section3_compact_path_reference(path_group: str, path_suffix: str = "") -> dict[str, str]:
    return section3_report_policy.compact_path_reference(path_group, path_suffix)


def section3_require_no_absolute_path(value: str) -> bool:
    return section3_report_policy.require_no_absolute_path(value)


def section3_make_section3_meta_row(schema_version: str, pipeline_version_value: str, generated_at: str) -> dict[str, str]:
    return section3_report_rows.make_section3_meta_row(
        schema_version=schema_version,
        pipeline_version=pipeline_version_value,
        generated_at=generated_at,
    )


def section3_make_legacy_assumption_handle_row(
    *,
    handle_id: str,
    name: str,
    current_status: str,
    risk: str,
    future_action: str,
) -> dict[str, str]:
    return section3_report_rows.make_legacy_assumption_handle_row(
        handle_id=handle_id,
        name=name,
        current_status=current_status,
        risk=risk,
        future_action=future_action,
    )


def section3_make_nomenclature_mismatch_row(
    *,
    expected_project_id: str,
    observed_name: str,
    expected_lane: str = "",
    observed_lane: str = "",
    expected_object_kind: str = "",
    observed_object_kind: str = "",
) -> dict[str, str]:
    return section3_report_rows.make_nomenclature_mismatch_row(
        expected_project_id=expected_project_id,
        observed_name=observed_name,
        expected_lane=expected_lane,
        observed_lane=observed_lane,
        expected_object_kind=expected_object_kind,
        observed_object_kind=observed_object_kind,
    )


def section3_classify_task_state(api_state: str = "", has_result_url: bool = False) -> str:
    return section3_coverage_state.classify_task_state(api_state, has_result_url=has_result_url).value


def section3_classify_artifact_state(
    *,
    zip_status: str = "",
    required_files_status: str = "",
    full_md_found: bool = False,
    artifact_mode: str = "",
    has_result_url: bool = False,
) -> str:
    return section3_coverage_state.classify_artifact_state(
        zip_status=zip_status,
        required_files_status=required_files_status,
        full_md_found=full_md_found,
        artifact_mode=artifact_mode,
        has_result_url=has_result_url,
    ).value


def section3_classify_page_coverage(
    *,
    expected_pages: int = 0,
    observed_pages: int = 0,
    api_state: str = "",
    task_state: str | None = None,
) -> str:
    return section3_coverage_state.classify_page_coverage(
        expected_pages=expected_pages,
        observed_pages=observed_pages,
        api_state=api_state,
        task_state=task_state,
    ).value


def section3_classify_normalization_state(
    *,
    normalized_status: str = "",
    normalized_path: str = "",
    evidence_status: str = "",
) -> str:
    return section3_coverage_state.classify_normalization_state(
        normalized_status=normalized_status,
        normalized_path=normalized_path,
        evidence_status=evidence_status,
    ).value


def section3_classify_manual_acquisition_state(
    *,
    deposited: bool = False,
    artifact_state: str = "not_available",
    manual_note: str = "",
) -> str:
    return section3_coverage_state.classify_manual_acquisition_state(
        deposited=deposited,
        artifact_state=artifact_state,
        manual_note=manual_note,
    ).value


def section3_lane_tracks_api_middle_states(lane: str) -> bool:
    return section3_coverage_state.lane_tracks_api_middle_states(lane)


def section3_classify_recovery_decision(
    *,
    page_count: int = 0,
    task_state: str = "unknown",
    artifact_state: str = "not_available",
    coverage_state: str = "unknown",
    normalization_state: str = "not_started",
    upload_pdf_available: bool = False,
    lane: str = "api",
) -> dict[str, str]:
    return section3_recovery_policy.classify_recovery_class(
        page_count=page_count,
        task_state=task_state,
        artifact_state=artifact_state,
        coverage_state=coverage_state,
        normalization_state=normalization_state,
        upload_pdf_available=upload_pdf_available,
        lane=lane,
    ).as_report_values()


def section3_legacy_task_state_status(api_state: str = "", full_zip_url: str = "") -> str:
    return section3_legacy_row_adapters.legacy_task_state_status(api_state, full_zip_url=full_zip_url)


def section3_legacy_api_state_gap_code(coverage_row: dict, page_row: dict | None = None, task_row: dict | None = None) -> str:
    return section3_legacy_row_adapters.legacy_api_state_gap_code(coverage_row, page_row, task_row)


def section3_legacy_recovery_report_values(
    coverage_row: dict,
    page_row: dict | None = None,
    task_row: dict | None = None,
) -> dict:
    decision = section3_legacy_row_adapters.legacy_recovery_decision_from_rows(coverage_row, page_row, task_row)
    return section3_legacy_row_adapters.legacy_recovery_report_values(decision, coverage_row)


def section3_api_workflow_operation_row(operation: str) -> dict[str, str]:
    return section3_api_workflow_operations.get_api_operation_descriptor(operation).as_contract_row()


def section3_api_workflow_preset_row(preset: str) -> dict[str, str]:
    return section3_api_workflow_operations.get_api_workflow_preset_descriptor(preset).as_contract_row()


def section3_api_workflow_operation_values() -> tuple[str, ...]:
    return section3_api_workflow_operations.list_api_workflow_operations()


def section3_api_workflow_preset_values() -> tuple[str, ...]:
    return section3_api_workflow_operations.list_api_workflow_presets()


def section3_api_operation_requires_confirmation(operation: str) -> bool:
    return section3_api_workflow_operations.operation_requires_confirmation(operation)


def section3_api_operation_is_token_spending(operation: str) -> bool:
    return section3_api_workflow_operations.operation_is_token_spending(operation)


def section3_parse_chunk_selector(raw_selector: str, project_id: str = "") -> dict:
    return section3_chunk_selection.parse_chunk_selector(raw_selector, project_id=project_id).as_dict()


def section3_chunk_selector_filter_values(raw_selector: str, project_id: str = "") -> tuple[str, ...]:
    return section3_chunk_selection.selection_filter_values(raw_selector, project_id=project_id)


def section3_api_legacy_cli_hint_row(operation: str) -> dict[str, str]:
    return section3_legacy_api_operation_adapters.legacy_cli_hint_row(operation)


def section3_api_operations_for_legacy_command(command_name: str) -> tuple[str, ...]:
    return section3_legacy_api_operation_adapters.operations_for_legacy_command(command_name)


def section3_api_upload_loop_contract_rows() -> list[dict[str, str]]:
    return section3_api_upload_workflow.upload_loop_contract_rows()


def section3_api_upload_lane_contract_rows() -> list[dict[str, str]]:
    return section3_api_upload_workflow.upload_lane_contract_rows()


def section3_api_upload_batching_policy_row(
    max_files: int = 50,
    target_pages: int = 200,
    max_pages: int = 240,
    max_pages_per_file: int = 200,
) -> dict[str, str]:
    return section3_api_upload_workflow.ApiUploadBatchingPolicy(
        max_files=max_files,
        target_pages=target_pages,
        max_pages=max_pages,
        max_pages_per_file=max_pages_per_file,
    ).as_contract_row()


def section3_api_upload_batch_risk_status(
    chunk_count: int,
    total_pages: int,
    *,
    max_files: int = 50,
    target_pages: int = 200,
    max_pages: int = 240,
) -> str:
    policy = section3_api_upload_workflow.ApiUploadBatchingPolicy(
        max_files=max_files,
        target_pages=target_pages,
        max_pages=max_pages,
    )
    return section3_api_upload_workflow.batch_risk_status(chunk_count, total_pages, policy).value


def section3_api_upload_batch_continuation_gate(
    batch_statuses: list[str] | tuple[str, ...],
    *,
    remaining_batch_count: int = 0,
) -> str:
    return section3_api_upload_workflow.classify_batch_continuation_gate(
        batch_statuses,
        remaining_batch_count=remaining_batch_count,
    ).value


def section3_api_upload_plan_summary_row(
    source_scope: str,
    lane: str,
    assignment_rows: list[dict],
    request_batches: list[dict],
    *,
    token_count: int = 0,
    gate_status: str = "",
    notes_code: str = "",
) -> dict[str, str]:
    plan = section3_api_upload_workflow.summarize_upload_workflow_plan(
        source_scope=source_scope,
        lane=lane,
        assignment_rows=assignment_rows,
        request_batches=request_batches,
        token_count=token_count,
        gate_status=gate_status or None,
        notes_code=notes_code,
    )
    return plan.as_summary_row()


def section3_api_request_batch_contract_rows(
    assigned_chunks: list[dict],
    *,
    max_files: int = 50,
    target_pages: int = 200,
    max_pages: int = 240,
) -> list[dict[str, str]]:
    return section3_api_upload_workflow_policy.request_batch_contract_rows(
        assigned_chunks,
        max_files=max_files,
        target_pages=target_pages,
        max_pages=max_pages,
    )


def section3_api_group_assigned_chunks_by_token_into_requests(
    assigned_chunks: list[dict],
    *,
    max_files: int = 50,
    target_pages: int = 200,
    max_pages: int = 240,
) -> list[dict]:
    return section3_api_upload_workflow_policy.group_assigned_chunks_by_token_into_requests(
        assigned_chunks,
        max_files=max_files,
        target_pages=target_pages,
        max_pages=max_pages,
    )


def section3_classify_return_nomenclature(
    observed_name: str = "",
    *,
    project_id: str = "",
    expected_object_kind: str = "return",
    ordinal: str = "",
    page_range=None,
    lane: str = "api",
    revision: str = "r01",
    retry_or_repartition: bool = False,
) -> dict[str, str]:
    return section3_return_nomenclature_gate.classify_return_nomenclature(
        observed_name,
        project_id=project_id,
        expected_object_kind=expected_object_kind,
        ordinal=ordinal,
        page_range=page_range,
        lane=lane,
        revision=revision,
        retry_or_repartition=retry_or_repartition,
    ).as_report_row()


def section3_return_nomenclature_target_row(
    *,
    project_id: str,
    ordinal: str,
    page_range,
    lane: str = "api",
    revision: str = "r01",
) -> dict[str, str]:
    return section3_return_nomenclature_gate.return_nomenclature_target_row(
        project_id=project_id,
        ordinal=ordinal,
        page_range=page_range,
        lane=lane,
        revision=revision,
    )


def section3_return_nomenclature_state_rows() -> list[dict[str, str]]:
    return section3_return_nomenclature_gate.return_nomenclature_state_rows()


def section3_return_nomenclature_gate_rows() -> list[dict[str, str]]:
    return section3_return_nomenclature_gate.return_nomenclature_gate_rows()


def section3_api_recovery_workflow_option_rows() -> list[dict[str, str]]:
    return section3_api_recovery_workflow.api_recovery_workflow_option_rows()


def section3_api_recovery_automation_gate_rows() -> list[dict[str, str]]:
    return section3_api_recovery_workflow.api_recovery_automation_gate_rows()


def section3_recommend_api_recovery_workflow(
    *,
    task_state: str = "unknown",
    artifact_state: str = "not_available",
    coverage_state: str = "unknown",
    normalization_state: str = "not_started",
    upload_pdf_available: bool = False,
    lane: str = "api",
    observed_return_name: str = "",
    project_id: str = "",
    ordinal: str = "",
    page_range=None,
    revision: str = "r01",
    retry_or_repartition: bool = False,
    active_task_age_hours: float | None = None,
    timeout_policy_defined: bool = False,
) -> dict[str, str]:
    return section3_api_recovery_workflow.recommend_api_recovery_workflow(
        task_state=task_state,
        artifact_state=artifact_state,
        coverage_state=coverage_state,
        normalization_state=normalization_state,
        upload_pdf_available=upload_pdf_available,
        lane=lane,
        observed_return_name=observed_return_name,
        project_id=project_id,
        ordinal=ordinal,
        page_range=page_range,
        revision=revision,
        retry_or_repartition=retry_or_repartition,
        active_task_age_hours=active_task_age_hours,
        timeout_policy_defined=timeout_policy_defined,
    ).as_report_row()


def section3_recommend_api_recovery_workflow_from_legacy_rows(
    coverage_row: dict,
    page_row: dict | None = None,
    task_row: dict | None = None,
    *,
    lane: str = "api",
    observed_return_name: str = "",
    project_id: str = "",
    ordinal: str = "",
    page_range=None,
    revision: str = "r01",
    retry_or_repartition: bool = False,
) -> dict[str, str]:
    return section3_api_recovery_workflow.recommend_api_recovery_workflow_from_legacy_rows(
        coverage_row,
        page_row,
        task_row,
        lane=lane,
        observed_return_name=observed_return_name,
        project_id=project_id,
        ordinal=ordinal,
        page_range=page_range,
        revision=revision,
        retry_or_repartition=retry_or_repartition,
    ).as_report_row()


def section3_api_recovery_preview_profile_rows() -> list[dict[str, str]]:
    return section3_api_recovery_preview_profiles.api_recovery_preview_profile_rows()


def section3_build_api_recovery_preview_rows(
    coverage_rows: list[dict],
    page_coverage_rows: list[dict] | None = None,
    task_state_rows: list[dict] | None = None,
    *,
    profile: str | dict | None = "prototype_safe",
    project_id: str = "",
    lane: str = "api",
) -> list[dict[str, str]]:
    meta = section3_report_meta()
    return section3_api_recovery_preview.build_api_recovery_preview_rows(
        coverage_rows,
        page_coverage_rows or [],
        task_state_rows or [],
        profile=profile,
        project_id=project_id,
        lane=lane,
        pipeline_version=meta["pipeline_version"],
        generated_at=meta["generated_at"],
    )


def section3_api_recovery_preview_summary_rows(
    rows: list[dict],
    *,
    profile_name: str = "prototype_safe",
) -> list[dict[str, str]]:
    meta = section3_report_meta()
    return section3_api_recovery_preview.summarize_api_recovery_preview_rows(
        rows,
        profile_name=profile_name,
        pipeline_version=meta["pipeline_version"],
        generated_at=meta["generated_at"],
    )


def section3_api_recovery_preview_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_api_recovery_workflow_preview.csv"


def section3_api_recovery_preview_summary_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_api_recovery_workflow_preview_summary.csv"


def section3_api_lane_practice_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_api_lane_practice.csv"


def section3_api_lane_practice_summary_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_api_lane_practice_summary.csv"


def section3_api_lane_debug_questions_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_api_lane_debug_questions.csv"


def section3_return_stewardship_map_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_return_stewardship_map.csv"


def section3_registered_return_coverage_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_registered_return_coverage.csv"


def section3_patch_corridor_candidates_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_patch_corridor_candidates.csv"


def section3_manual_return_deposit_candidates_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_manual_return_deposit_candidates.csv"


def section3_external_orphan_adoption_deferred_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_external_orphan_adoption_deferred.csv"


def section3_return_stewardship_summary_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_return_stewardship_summary.csv"


def section3_return_coverage_normalization_practice_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_return_coverage_normalization_practice.csv"


def section3_return_coverage_proof_practice_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_return_coverage_proof_practice.csv"


def section3_normalization_practice_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_normalization_practice.csv"


def section3_return_practice_debug_questions_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_return_practice_debug_questions.csv"


def section3_return_practice_summary_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_return_practice_summary.csv"


def section3_build_api_lane_practice_rows(
    preview_rows: list[dict],
    *,
    state_source: str = "section3_api_recovery_workflow_preview.csv",
    project_id: str = "",
) -> list[dict[str, str]]:
    meta = section3_report_meta()
    rows = section3_api_lane_practice.build_api_lane_practice_rows(
        preview_rows,
        state_source=state_source,
        pipeline_version=meta["pipeline_version"],
        generated_at=meta["generated_at"],
    )
    if project_id:
        for row in rows:
            row["project_id"] = row.get("project_id") or project_id
    return rows


def section3_api_lane_practice_summary_rows(rows: list[dict]) -> list[dict[str, str]]:
    meta = section3_report_meta()
    return section3_api_lane_practice.summarize_api_lane_practice_rows(
        rows,
        pipeline_version=meta["pipeline_version"],
        generated_at=meta["generated_at"],
    )


def section3_api_lane_debug_question_rows(rows: list[dict]) -> list[dict[str, str]]:
    meta = section3_report_meta()
    return section3_api_lane_practice.build_api_lane_debug_question_rows(
        rows,
        pipeline_version=meta["pipeline_version"],
        generated_at=meta["generated_at"],
    )


def section3_build_return_stewardship_report_set(
    coverage_rows: list[dict],
    *,
    object_rows: list[dict] | None = None,
    queue_rows: list[dict] | None = None,
    practice_rows: list[dict] | None = None,
    return_group_rows: list[dict] | None = None,
    exception_rows: list[dict] | None = None,
    project_id: str = "",
) -> dict[str, list[dict[str, str]]]:
    meta = section3_report_meta()
    return section3_return_stewardship.build_return_stewardship_report_set(
        coverage_rows,
        object_rows=object_rows or [],
        queue_rows=queue_rows or [],
        practice_rows=practice_rows or [],
        return_group_rows=return_group_rows or [],
        exception_rows=exception_rows or [],
        project_id=project_id,
        pipeline_version=meta["pipeline_version"],
        generated_at=meta["generated_at"],
    )


def section3_build_return_coverage_normalization_report_set(
    stewardship_rows: list[dict],
    *,
    coverage_rows: list[dict] | None = None,
    object_rows: list[dict] | None = None,
    page_coverage_rows: list[dict] | None = None,
    artifact_audit_rows: list[dict] | None = None,
    manual_deposit_rows: list[dict] | None = None,
    patch_candidate_rows: list[dict] | None = None,
    project_id: str = "",
) -> dict[str, list[dict[str, str]]]:
    meta = section3_report_meta()
    return section3_return_coverage_normalization_practice.build_return_coverage_normalization_report_set(
        stewardship_rows,
        coverage_rows=coverage_rows or [],
        object_rows=object_rows or [],
        page_coverage_rows=page_coverage_rows or [],
        artifact_audit_rows=artifact_audit_rows or [],
        manual_deposit_rows=manual_deposit_rows or [],
        patch_candidate_rows=patch_candidate_rows or [],
        project_id=project_id,
        pipeline_version=meta["pipeline_version"],
        generated_at=meta["generated_at"],
    )


def section3_lane_mediation_map_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_lane_mediation_map.csv"


def section3_mediating_forms_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_mediating_forms.csv"


def section3_lane_services_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_lane_services.csv"


def section3_lane_mediation_map_rows(
    *,
    lane: str = "",
    include_postponed: bool = True,
) -> list[dict[str, str]]:
    meta = section3_report_meta()
    return section3_lane_mediation.lane_movement_contract_rows(
        lane or None,
        include_postponed=include_postponed,
        pipeline_version=meta["pipeline_version"],
        generated_at=meta["generated_at"],
    )


def section3_mediating_form_rows() -> list[dict[str, str]]:
    return section3_lane_mediation.mediating_form_contract_rows()


def section3_lane_service_rows() -> list[dict[str, str]]:
    return section3_lane_mediation.lane_service_rows()


def section3_movement_ids_for_operations(operations) -> tuple[str, ...]:
    return section3_lane_mediation.movement_ids_for_operations(operations)


def section3_write_lane_mediation_map(
    project: Path,
    *,
    lane: str = "",
    include_postponed: bool = True,
) -> dict:
    project = Path(project)
    reports_dir = section3_reports_dir(project)
    reports_dir.mkdir(parents=True, exist_ok=True)
    movement_rows = section3_lane_mediation_map_rows(lane=lane, include_postponed=include_postponed)
    form_rows = section3_mediating_form_rows()
    service_rows = section3_lane_service_rows()

    movement_path = section3_lane_mediation_map_path(project)
    forms_path = section3_mediating_forms_path(project)
    services_path = section3_lane_services_path(project)

    write_csv(movement_path, movement_rows, SECTION3_LANE_MEDIATION_MAP_FIELDS)
    write_csv(forms_path, form_rows, SECTION3_MEDIATING_FORM_FIELDS)
    write_csv(services_path, service_rows, SECTION3_LANE_SERVICE_FIELDS)
    section3_write_report_registry(project, [movement_path, forms_path, services_path], "section3-lane-mediation-map")
    return {
        "movement_path": movement_path,
        "forms_path": forms_path,
        "services_path": services_path,
        "movement_row_count": len(movement_rows),
        "form_row_count": len(form_rows),
        "service_row_count": len(service_rows),
        "lane": lane or "all",
    }


def section3_load_api_recovery_preview_profile(profile_name: str = "prototype_safe", profile_json: str = ""):
    if str(profile_json or "").strip():
        data = read_json_safely(Path(profile_json), default={})
        if isinstance(data, dict):
            if "name" not in data and profile_name:
                data = {**data, "name": profile_name}
            return section3_api_recovery_preview_profiles.preview_profile_from_mapping(data)
    return section3_api_recovery_preview_profiles.get_api_recovery_preview_profile(profile_name)


def section3_write_api_recovery_workflow_preview(
    project: Path,
    *,
    profile: str = "prototype_safe",
    profile_json: str = "",
    lane: str = "api",
    refresh_status: bool = False,
) -> dict:
    project = Path(project)
    reports_dir = section3_reports_dir(project)
    reports_dir.mkdir(parents=True, exist_ok=True)
    if refresh_status:
        section3_write_return_status_reports(project, source_command="section3-api-recovery-preview")

    coverage_path = reports_dir / "section3_upload_coverage.csv"
    page_path = section3_api_page_coverage_path(project)
    task_path = section3_api_task_state_path(project)
    profile_obj = section3_load_api_recovery_preview_profile(profile, profile_json)
    coverage_rows = read_csv(coverage_path)
    page_rows = read_csv(page_path)
    task_rows = read_csv(task_path)
    preview_rows = section3_build_api_recovery_preview_rows(
        coverage_rows,
        page_rows,
        task_rows,
        profile=profile_obj,
        project_id=project.name,
        lane=lane,
    )
    summary_rows = section3_api_recovery_preview_summary_rows(
        preview_rows,
        profile_name=profile_obj.name,
    )
    preview_path = section3_api_recovery_preview_path(project)
    summary_path = section3_api_recovery_preview_summary_path(project)
    write_csv(preview_path, preview_rows, SECTION3_API_RECOVERY_WORKFLOW_PREVIEW_FIELDS)
    write_csv(summary_path, summary_rows, SECTION3_API_RECOVERY_WORKFLOW_PREVIEW_SUMMARY_FIELDS)
    section3_write_report_registry(project, [preview_path, summary_path], "section3-api-recovery-preview")
    return {
        "profile": profile_obj.name,
        "preview_path": preview_path,
        "summary_path": summary_path,
        "row_count": len(preview_rows),
        "coverage_path": coverage_path,
        "page_path": page_path,
        "task_path": task_path,
    }


def section3_write_api_lane_practice(
    project: Path,
    *,
    profile: str = "prototype_safe",
    profile_json: str = "",
    lane: str = "api",
    refresh_preview: bool = False,
    refresh_status: bool = False,
) -> dict:
    project = Path(project)
    reports_dir = section3_reports_dir(project)
    reports_dir.mkdir(parents=True, exist_ok=True)

    preview_path = section3_api_recovery_preview_path(project)
    refreshed_preview = False
    if refresh_preview:
        section3_write_api_recovery_workflow_preview(
            project,
            profile=profile,
            profile_json=profile_json,
            lane=lane,
            refresh_status=refresh_status,
        )
        refreshed_preview = True

    preview_rows = read_csv(preview_path)
    practice_rows = section3_build_api_lane_practice_rows(
        preview_rows,
        state_source=preview_path.name,
        project_id=project.name,
    )
    summary_rows = section3_api_lane_practice_summary_rows(practice_rows)
    debug_rows = section3_api_lane_debug_question_rows(practice_rows)

    practice_path = section3_api_lane_practice_path(project)
    summary_path = section3_api_lane_practice_summary_path(project)
    debug_path = section3_api_lane_debug_questions_path(project)

    write_csv(practice_path, practice_rows, SECTION3_API_LANE_PRACTICE_FIELDS)
    write_csv(summary_path, summary_rows, SECTION3_API_LANE_PRACTICE_SUMMARY_FIELDS)
    write_csv(debug_path, debug_rows, SECTION3_API_LANE_DEBUG_QUESTION_FIELDS)
    section3_write_report_registry(project, [practice_path, summary_path, debug_path], "section3-api-lane-practice")

    rehearsal_count = sum(1 for row in practice_rows if row.get("practice_mode") == "rehearsal")
    debugging_count = sum(1 for row in practice_rows if row.get("practice_mode") == "debugging")
    return {
        "practice_path": practice_path,
        "summary_path": summary_path,
        "debug_path": debug_path,
        "preview_path": preview_path,
        "row_count": len(practice_rows),
        "rehearsal_count": rehearsal_count,
        "debugging_count": debugging_count,
        "debug_question_count": len(debug_rows),
        "refreshed_preview": refreshed_preview,
    }




def section3_write_return_stewardship(
    project: Path,
    *,
    refresh_status: bool = False,
    refresh_practice: bool = False,
    refresh_preview: bool = False,
    profile: str = "prototype_safe",
    profile_json: str = "",
    lane: str = "api",
) -> dict:
    """Write Architecture.14 return-stewardship and patch-corridor reports.

    This command is report-only.  Optional refreshes regenerate existing status
    and practice reports, but no patch candidate is applied and no evidence,
    report, or status row is mutated by this function.
    """
    project = Path(project)
    reports_dir = section3_reports_dir(project)
    reports_dir.mkdir(parents=True, exist_ok=True)

    refreshed_status = False
    refreshed_practice = False
    if refresh_status:
        section3_write_return_status_reports(project, source_command="section3-return-stewardship")
        refreshed_status = True

    if refresh_practice:
        section3_write_api_lane_practice(
            project,
            profile=profile,
            profile_json=profile_json,
            lane=lane,
            refresh_preview=refresh_preview,
            refresh_status=False,
        )
        refreshed_practice = True

    coverage_path = reports_dir / "section3_upload_coverage.csv"
    objects_path = reports_dir / "section3_return_objects.csv"
    queue_path = reports_dir / "section3_reupload_queue.csv"
    groups_path = reports_dir / "section3_return_groups.csv"
    exceptions_path = reports_dir / "section3_exceptions.csv"
    practice_path = section3_api_lane_practice_path(project)

    report_set = section3_build_return_stewardship_report_set(
        read_csv(coverage_path),
        object_rows=read_csv(objects_path),
        queue_rows=read_csv(queue_path),
        practice_rows=read_csv(practice_path),
        return_group_rows=read_csv(groups_path),
        exception_rows=read_csv(exceptions_path),
        project_id=project.name,
    )

    stewardship_path = section3_return_stewardship_map_path(project)
    registered_path = section3_registered_return_coverage_path(project)
    patch_path = section3_patch_corridor_candidates_path(project)
    manual_path = section3_manual_return_deposit_candidates_path(project)
    orphan_path = section3_external_orphan_adoption_deferred_path(project)
    summary_path = section3_return_stewardship_summary_path(project)

    write_csv(stewardship_path, report_set["stewardship"], SECTION3_RETURN_STEWARDSHIP_MAP_FIELDS)
    write_csv(registered_path, report_set["registered_coverage"], SECTION3_REGISTERED_RETURN_COVERAGE_FIELDS)
    write_csv(patch_path, report_set["patch_candidates"], SECTION3_PATCH_CORRIDOR_CANDIDATE_FIELDS)
    write_csv(manual_path, report_set["manual_deposit_candidates"], SECTION3_MANUAL_RETURN_DEPOSIT_CANDIDATE_FIELDS)
    write_csv(orphan_path, report_set["external_orphan_deferred"], SECTION3_EXTERNAL_ORPHAN_ADOPTION_DEFERRED_FIELDS)
    write_csv(summary_path, report_set["summary"], SECTION3_RETURN_STEWARDSHIP_SUMMARY_FIELDS)
    section3_write_report_registry(
        project,
        [stewardship_path, registered_path, patch_path, manual_path, orphan_path, summary_path],
        "section3-return-stewardship",
    )

    return {
        "stewardship_path": stewardship_path,
        "registered_path": registered_path,
        "patch_path": patch_path,
        "manual_path": manual_path,
        "orphan_path": orphan_path,
        "summary_path": summary_path,
        "row_count": len(report_set["stewardship"]),
        "patch_candidate_count": len(report_set["patch_candidates"]),
        "manual_deposit_candidate_count": len(report_set["manual_deposit_candidates"]),
        "external_orphan_deferred_count": len(report_set["external_orphan_deferred"]),
        "refreshed_status": refreshed_status,
        "refreshed_practice": refreshed_practice,
    }



def section3_write_return_coverage_normalization_practice(
    project: Path,
    *,
    refresh_stewardship: bool = False,
    refresh_status: bool = False,
    refresh_practice: bool = False,
    refresh_preview: bool = False,
    profile: str = "prototype_safe",
    profile_json: str = "",
    lane: str = "api",
) -> dict:
    """Write Architecture.15 coverage-proof and normalization practice reports.

    This command is report-only.  Refresh options may regenerate Architecture.14
    stewardship inputs, but this function never deposits returns, applies patch
    candidates, normalizes files, edits historical reports, or spends tokens.
    """
    project = Path(project)
    reports_dir = section3_reports_dir(project)
    reports_dir.mkdir(parents=True, exist_ok=True)

    refreshed_stewardship = False
    if refresh_stewardship or refresh_status or refresh_practice or refresh_preview:
        section3_write_return_stewardship(
            project,
            refresh_status=refresh_status,
            refresh_practice=refresh_practice,
            refresh_preview=refresh_preview,
            profile=profile,
            profile_json=profile_json,
            lane=lane,
        )
        refreshed_stewardship = True

    stewardship_path = section3_return_stewardship_map_path(project)
    coverage_path = reports_dir / "section3_upload_coverage.csv"
    objects_path = reports_dir / "section3_return_objects.csv"
    page_coverage_path = section3_api_page_coverage_path(project)
    artifact_audit_path = reports_dir / "section3_api_artifact_audit.csv"
    manual_deposit_path = section3_manual_return_deposit_candidates_path(project)
    patch_candidate_path = section3_patch_corridor_candidates_path(project)

    report_set = section3_build_return_coverage_normalization_report_set(
        read_csv(stewardship_path),
        coverage_rows=read_csv(coverage_path),
        object_rows=read_csv(objects_path),
        page_coverage_rows=read_csv(page_coverage_path),
        artifact_audit_rows=read_csv(artifact_audit_path),
        manual_deposit_rows=read_csv(manual_deposit_path),
        patch_candidate_rows=read_csv(patch_candidate_path),
        project_id=project.name,
    )

    practice_path = section3_return_coverage_normalization_practice_path(project)
    coverage_proof_path = section3_return_coverage_proof_practice_path(project)
    normalization_path = section3_normalization_practice_path(project)
    debug_path = section3_return_practice_debug_questions_path(project)
    summary_path = section3_return_practice_summary_path(project)

    write_csv(
        practice_path,
        report_set["practice"],
        SECTION3_RETURN_COVERAGE_NORMALIZATION_PRACTICE_FIELDS,
    )
    write_csv(
        coverage_proof_path,
        report_set["coverage_proof"],
        SECTION3_RETURN_COVERAGE_PROOF_PRACTICE_FIELDS,
    )
    write_csv(
        normalization_path,
        report_set["normalization"],
        SECTION3_NORMALIZATION_PRACTICE_FIELDS,
    )
    write_csv(
        debug_path,
        report_set["debug_questions"],
        SECTION3_RETURN_PRACTICE_DEBUG_QUESTION_FIELDS,
    )
    write_csv(
        summary_path,
        report_set["summary"],
        SECTION3_RETURN_PRACTICE_SUMMARY_FIELDS,
    )
    section3_write_report_registry(
        project,
        [practice_path, coverage_proof_path, normalization_path, debug_path, summary_path],
        "section3-return-coverage-normalization-practice",
    )

    rehearsal_count = sum(
        1 for row in report_set["practice"] if row.get("practice_mode") == "rehearsal"
    )
    debugging_count = sum(
        1 for row in report_set["practice"] if row.get("practice_mode") == "debugging"
    )
    ready_normalization_count = sum(
        1
        for row in report_set["practice"]
        if row.get("normalization_practice_state")
        == "normalization_ready_registered_return"
    )

    return {
        "practice_path": practice_path,
        "coverage_proof_path": coverage_proof_path,
        "normalization_path": normalization_path,
        "debug_path": debug_path,
        "summary_path": summary_path,
        "row_count": len(report_set["practice"]),
        "rehearsal_count": rehearsal_count,
        "debugging_count": debugging_count,
        "ready_normalization_count": ready_normalization_count,
        "manual_candidate_count": sum(
            1
            for row in report_set["practice"]
            if row.get("manual_deposit_candidate_id")
        ),
        "refreshed_stewardship": refreshed_stewardship,
    }




ARCH16_REPORT_NAMES = {
    "section3_evidence_risk_register.csv",
    "section3_evidence_relationships.csv",
    "section3_report_lineage_register.csv",
    "section3_report_conflict_register.csv",
    "section3_cleanup_risk_candidates.csv",
    "section3_evidence_report_risk_summary.csv",
    # Downstream Arch.18 outputs are excluded from Arch.16 inventory so a
    # refreshed risk register cannot recursively classify its own preview.
    "section3_stewardship_transition_preview.csv",
    "section3_stewardship_transition_debug_questions.csv",
    "section3_stewardship_transition_summary.csv",
}


def section3_evidence_risk_register_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_evidence_risk_register.csv"


def section3_evidence_relationships_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_evidence_relationships.csv"


def section3_report_lineage_register_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_report_lineage_register.csv"


def section3_report_conflict_register_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_report_conflict_register.csv"


def section3_cleanup_risk_candidates_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_cleanup_risk_candidates.csv"


def section3_evidence_report_risk_summary_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_evidence_report_risk_summary.csv"


def section3_arch16_layout(project: Path) -> dict:
    """Read storage layout without creating or rewriting its configuration."""
    return load_project_storage_layout(Path(project), create=False)


def section3_arch16_role_path(project: Path, role: str, default: str) -> Path:
    layout = section3_arch16_layout(project)
    raw = str(layout.get("roles", {}).get(role, default) or default).strip()
    path = Path(raw)
    return path if path.is_absolute() else Path(project) / path


def section3_arch16_chunk_layout_value(project: Path, key: str, default: str) -> str:
    layout = section3_arch16_layout(project)
    return str(layout.get("chunk_layout", {}).get(key, default) or default).replace("\\", "/")


def section3_arch16_fingerprint(path: Path, *, max_bytes: int = 64 * 1024 * 1024) -> tuple[str, str, int, int]:
    """Return a bounded content fingerprint plus file count and total bytes."""
    try:
        if path.is_file():
            size = file_size_safely(path)
            if size > max_bytes:
                return "", "not_hashed_large_file", 1, size
            digest = file_sha256(path)
            return digest, "available" if digest else "unavailable", 1, size
        if path.is_dir():
            files = sorted(
                [item for item in path.rglob("*") if item.is_file()],
                key=lambda item: natural_key(str(item)),
            )
            total = sum(file_size_safely(item) for item in files)
            if len(files) > 5000:
                return "", "not_hashed_large_directory", len(files), total
            if total > max_bytes:
                return "", "not_hashed_large_directory", len(files), total
            digest = content_multiset_hash(files)
            return digest, "available" if digest else "empty_or_unavailable", len(files), total
    except Exception:
        return "", "fingerprint_error", 0, 0
    return "", "missing", 0, 0


def section3_arch16_evidence_role(path: Path, evidence_dir: Path) -> str:
    try:
        rel = path.relative_to(evidence_dir).as_posix().lower()
    except Exception:
        rel = path.name.lower()
    suffix = path.suffix.lower()
    if rel.endswith("evidence_manifest.json") or path.name == "_mineru_evidence.json":
        return "manifest"
    if rel.endswith("original_return.zip"):
        return "original_return_checkpoint"
    if "image_evidence_inventory" in rel:
        return "image_inventory"
    if "image_rename_map" in rel:
        return "debug_rename_map"
    if rel.startswith("images/") or suffix in IMAGE_EXTS:
        return "evidence_image"
    if rel.startswith("json/") or suffix == ".json":
        return "structured_json"
    if suffix in {".html", ".htm"}:
        return "structured_html"
    if suffix == ".pdf":
        return "debug_pdf"
    if suffix == ".md":
        return "evidence_markdown"
    return "evidence_file"


def section3_collect_evidence_inventory_rows(project: Path) -> list[dict]:
    """Passively inventory registered/legacy Section 3 evidence surfaces."""
    project = Path(project)
    rows: list[dict] = []
    normalized_dir = section3_arch16_role_path(project, "normalized_dir", "04_normalized_mineru")
    api_dir = section3_arch16_role_path(project, "api_return_dir", "03_return_inbox/api")
    client_dir = section3_arch16_role_path(project, "client_return_dir", "03_return_inbox/client")
    md_template = section3_arch16_chunk_layout_value(project, "markdown_name", "{chunk_id}.md")
    evidence_rel = section3_arch16_chunk_layout_value(project, "evidence_dir", "evidence")
    manifest_rel = section3_arch16_chunk_layout_value(
        project, "evidence_manifest", "evidence/evidence_manifest.json"
    )

    def add(
        path: Path,
        *,
        chunk_id: str = "",
        evidence_role: str,
        source_surface: str,
        source_workflow: str,
        category: str = "",
        manifest_path: Path | None = None,
        manifest_status: str = "",
        coverage_role: str = "",
        normalization_role: str = "",
        report_dependencies: str = "",
        status: str = "observed",
    ) -> None:
        fingerprint, fingerprint_status, file_count, total_bytes = section3_arch16_fingerprint(path)
        rows.append({
            "project_id": project.name,
            "chunk_id": chunk_id,
            "artifact_path": rel_to_project(project, path),
            "artifact_name": path.name,
            "artifact_type": "directory" if path.is_dir() else (path.suffix.lower().lstrip(".") or "file"),
            "evidence_role": evidence_role,
            "source_surface": source_surface,
            "source_workflow": source_workflow,
            "category": category,
            "file_count": str(file_count),
            "total_bytes": str(total_bytes),
            "content_fingerprint": fingerprint,
            "fingerprint_status": fingerprint_status,
            "manifest_path": rel_to_project(project, manifest_path) if manifest_path else "",
            "manifest_status": manifest_status,
            "coverage_role": coverage_role,
            "normalization_role": normalization_role,
            "report_dependencies": report_dependencies,
            "status": status,
        })

    if normalized_dir.exists():
        for chunk_dir in sorted(
            [item for item in normalized_dir.iterdir() if item.is_dir()],
            key=lambda item: natural_key(item.name),
        ):
            chunk_id = chunk_dir.name
            evidence_dir = chunk_dir / evidence_rel
            manifest = chunk_dir / manifest_rel
            manifest_status = "available" if manifest.exists() else "missing"
            markdown = chunk_dir / md_template.format(chunk_id=chunk_id)
            if markdown.exists() and markdown.is_file():
                add(
                    markdown,
                    chunk_id=chunk_id,
                    evidence_role="normalized_markdown",
                    source_surface="active_normalized",
                    source_workflow="normalization",
                    manifest_path=manifest,
                    manifest_status=manifest_status,
                    coverage_role="material_return_output",
                    normalization_role="canonical_normalized_chunk",
                    report_dependencies="section3_upload_coverage.csv;section3_return_coverage_normalization_practice.csv",
                )
            if evidence_dir.exists():
                for path in sorted(
                    [item for item in evidence_dir.rglob("*") if item.is_file()],
                    key=lambda item: natural_key(str(item)),
                ):
                    role = section3_arch16_evidence_role(path, evidence_dir)
                    category = "json_backup_duplicate" if is_json_backup_file(path) else ""
                    add(
                        path,
                        chunk_id=chunk_id,
                        evidence_role=role,
                        source_surface="active_normalized",
                        source_workflow="evidence_layout_or_normalization",
                        category=category,
                        manifest_path=manifest,
                        manifest_status=manifest_status,
                        coverage_role="coverage_support" if role != "debug_rename_map" else "",
                        normalization_role="normalization_evidence",
                        report_dependencies="section3_return_stewardship_map.csv;section3_return_coverage_normalization_practice.csv",
                    )
            old_original = chunk_dir / "original_return"
            if old_original.exists() and old_original.is_dir():
                add(
                    old_original,
                    chunk_id=chunk_id,
                    evidence_role="legacy_original_return_snapshot",
                    source_surface="legacy_normalized",
                    source_workflow="legacy_normalization",
                    category="old_original_return_dir",
                    manifest_path=manifest,
                    manifest_status=manifest_status,
                    coverage_role="historical_material_return",
                    normalization_role="legacy_source_snapshot",
                    report_dependencies="legacy_normalize_reports",
                )

    if api_dir.exists():
        for zip_path in sorted(api_dir.rglob("*.zip"), key=lambda item: natural_key(str(item))):
            chunk_id = mineru_data_id_from_upload_row({"chunk_id": zip_path.stem})
            add(
                zip_path,
                chunk_id=chunk_id,
                evidence_role="api_return_transport",
                source_surface="api_return_source",
                source_workflow="mineru_api_fetch",
                coverage_role="transport_artifact",
                normalization_role="normalization_input_candidate",
                report_dependencies="section3_api_artifact_audit.csv;section3_upload_coverage.csv",
            )
        for extracted in sorted(
            [item for item in api_dir.rglob("extracted") if item.is_dir()],
            key=lambda item: natural_key(str(item)),
        ):
            if find_full_md_under(extracted) is None:
                continue
            chunk_id = api_return_data_id(project, extracted)
            add(
                extracted,
                chunk_id=chunk_id,
                evidence_role="api_extracted_source_tree",
                source_surface="api_return_source",
                source_workflow="mineru_api_fetch",
                category="api_extracted_source_dir",
                coverage_role="registered_material_return",
                normalization_role="normalization_input_source",
                report_dependencies="section3_api_artifact_audit.csv;section3_return_objects.csv",
            )

    if client_dir.exists():
        report_map = client_report_source_chunk_map(project)
        for folder in find_return_folders(client_dir):
            chunk_id = report_map.get(folder.name) or mineru_data_id_from_upload_row(
                {"chunk_id": sanitize_name(folder.name)}
            )
            add(
                folder,
                chunk_id=chunk_id,
                evidence_role="manual_or_client_return_source_tree",
                source_surface="client_return_source",
                source_workflow="manual_or_client_return",
                category="client_full_return_source_dir",
                coverage_role="registered_material_return_candidate",
                normalization_role="normalization_input_source",
                report_dependencies="client_normalize_report.csv;section3_return_objects.csv",
            )

    rows.sort(key=lambda row: (
        natural_key(str(row.get("chunk_id", ""))),
        natural_key(str(row.get("artifact_path", ""))),
    ))
    return rows


def section3_collect_report_inventory_rows(project: Path) -> list[dict]:
    """Passively inventory report files, registry lineage, and path-reference freshness."""
    project = Path(project)
    reports_dir = section3_arch16_role_path(project, "reports_dir", "07_reports")
    registry_path = reports_dir / "_report_registry.csv"
    registry_rows = read_csv(registry_path)
    registry_by_path = {
        str(row.get("report_path", "")).replace("\\", "/"): row
        for row in registry_rows
        if str(row.get("report_path", "")).strip()
    }
    registry_by_name = {
        str(row.get("report_name", "")): row
        for row in registry_rows
        if str(row.get("report_name", "")).strip()
    }

    rows: list[dict] = []
    if not reports_dir.exists():
        return rows
    for report in sorted(reports_dir.rglob("*.csv"), key=lambda item: natural_key(str(item))):
        if report.name in ARCH16_REPORT_NAMES:
            continue
        rel = rel_to_project(project, report).replace("\\", "/")
        registry = registry_by_path.get(rel) or registry_by_name.get(report.name) or {}
        data = read_csv(report)
        path_reference_count = 0
        missing_reference_count = 0
        legacy_reference_count = 0
        for row in data:
            for key, value in row.items():
                if key not in REPORT_PATH_COLUMNS:
                    continue
                raw = str(value or "").strip()
                if not raw:
                    continue
                resolved = resolve_report_path_reference(project, raw)
                if resolved is None:
                    continue
                path_reference_count += 1
                normalized = raw.replace("\\", "/")
                if (
                    "/03_return_inbox/client/" in normalized
                    or "/original_return/" in normalized
                    or normalized.startswith("03_return_inbox/client/")
                    or "original_return" in normalized
                ):
                    legacy_reference_count += 1
                if not resolved.exists():
                    missing_reference_count += 1
        fingerprint, fingerprint_status, _, total_bytes = section3_arch16_fingerprint(report)
        rows.append({
            "project_id": project.name,
            "report_path": rel,
            "report_name": report.name,
            "row_count": str(len(data)),
            "total_bytes": str(total_bytes),
            "content_fingerprint": fingerprint,
            "fingerprint_status": fingerprint_status,
            "source_command": str(registry.get("source_command", "")),
            "producer_version": str(registry.get("pipeline_version", "")),
            "registry_status": str(registry.get("status", "")) or (
                "registered" if registry else "unregistered"
            ),
            "input_state_hash": str(registry.get("input_state_hash", "")),
            "supersedes": str(registry.get("supersedes", "")),
            "path_reference_count": str(path_reference_count),
            "missing_path_reference_count": str(missing_reference_count),
            "legacy_source_reference_count": str(legacy_reference_count),
            "stale": "yes" if missing_reference_count or legacy_reference_count else "no",
        })
    return rows


def section3_build_evidence_report_risk_report_set(
    evidence_inventory_rows: list[dict],
    report_inventory_rows: list[dict],
    *,
    practice_rows: list[dict] | None = None,
    project_id: str = "",
) -> dict[str, list[dict[str, str]]]:
    meta = section3_report_meta()
    return section3_evidence_report_risk_register.build_evidence_report_risk_report_set(
        evidence_inventory_rows,
        report_inventory_rows,
        practice_rows=practice_rows or [],
        project_id=project_id,
        pipeline_version=meta["pipeline_version"],
        generated_at=meta["generated_at"],
    )


def section3_write_evidence_report_risk_register(
    project: Path,
    *,
    refresh_return_practice: bool = False,
    refresh_stewardship: bool = False,
    refresh_status: bool = False,
    refresh_practice: bool = False,
    refresh_preview: bool = False,
    profile: str = "prototype_safe",
    profile_json: str = "",
    lane: str = "api",
) -> dict:
    """Write Architecture.16 evidence/report risk registers without cleanup or apply."""
    project = Path(project)
    reports_dir = section3_reports_dir(project)
    reports_dir.mkdir(parents=True, exist_ok=True)

    refreshed_return_practice = False
    if (
        refresh_return_practice
        or refresh_stewardship
        or refresh_status
        or refresh_practice
        or refresh_preview
    ):
        section3_write_return_coverage_normalization_practice(
            project,
            refresh_stewardship=refresh_stewardship,
            refresh_status=refresh_status,
            refresh_practice=refresh_practice,
            refresh_preview=refresh_preview,
            profile=profile,
            profile_json=profile_json,
            lane=lane,
        )
        refreshed_return_practice = True

    practice_rows = read_csv(section3_return_coverage_normalization_practice_path(project))
    evidence_inventory_rows = section3_collect_evidence_inventory_rows(project)
    report_inventory_rows = section3_collect_report_inventory_rows(project)
    report_set = section3_build_evidence_report_risk_report_set(
        evidence_inventory_rows,
        report_inventory_rows,
        practice_rows=practice_rows,
        project_id=project.name,
    )

    evidence_path = section3_evidence_risk_register_path(project)
    relationships_path = section3_evidence_relationships_path(project)
    lineage_path = section3_report_lineage_register_path(project)
    conflicts_path = section3_report_conflict_register_path(project)
    cleanup_path = section3_cleanup_risk_candidates_path(project)
    summary_path = section3_evidence_report_risk_summary_path(project)

    write_csv(evidence_path, report_set["evidence_risk"], SECTION3_EVIDENCE_RISK_REGISTER_FIELDS)
    write_csv(
        relationships_path,
        report_set["evidence_relationships"],
        SECTION3_EVIDENCE_RELATIONSHIP_FIELDS,
    )
    write_csv(
        lineage_path,
        report_set["report_lineage"],
        SECTION3_REPORT_LINEAGE_REGISTER_FIELDS,
    )
    write_csv(
        conflicts_path,
        report_set["report_conflicts"],
        SECTION3_REPORT_CONFLICT_REGISTER_FIELDS,
    )
    write_csv(
        cleanup_path,
        report_set["cleanup_risk_candidates"],
        SECTION3_CLEANUP_RISK_CANDIDATE_FIELDS,
    )
    write_csv(
        summary_path,
        report_set["summary"],
        SECTION3_EVIDENCE_REPORT_RISK_SUMMARY_FIELDS,
    )
    section3_write_report_registry(
        project,
        [evidence_path, relationships_path, lineage_path, conflicts_path, cleanup_path, summary_path],
        "section3-evidence-report-risk-register",
    )

    return {
        "evidence_path": evidence_path,
        "relationships_path": relationships_path,
        "lineage_path": lineage_path,
        "conflicts_path": conflicts_path,
        "cleanup_path": cleanup_path,
        "summary_path": summary_path,
        "evidence_row_count": len(report_set["evidence_risk"]),
        "relationship_count": len(report_set["evidence_relationships"]),
        "report_row_count": len(report_set["report_lineage"]),
        "conflict_count": len(report_set["report_conflicts"]),
        "cleanup_candidate_count": len(report_set["cleanup_risk_candidates"]),
        "refreshed_return_practice": refreshed_return_practice,
    }


def section3_patch_stage_events_path(project: Path) -> Path:
    """Durable append-only Architecture.17 event ledger."""
    return section3_arch16_role_path(
        Path(project), "plan_dir", "01_plan"
    ) / "section3_patch_stage_events.csv"


def section3_patch_staging_register_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_patch_staging_register.csv"


def section3_patch_stage_validation_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_patch_stage_validation.csv"


def section3_patch_reentry_preview_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_patch_reentry_preview.csv"


def section3_patch_staging_summary_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_patch_staging_summary.csv"


def section3_read_patch_stage_events(project: Path) -> list[dict]:
    return read_csv(section3_patch_stage_events_path(Path(project)))


def section3_append_patch_stage_event(project: Path, row: dict) -> Path:
    """Append one durable ledger event; never rewrite or remove earlier events."""
    path = section3_patch_stage_events_path(Path(project))
    path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not path.exists() or path.stat().st_size == 0

    if path.exists() and not write_header:
        with path.open("r", encoding="utf-8-sig", newline="") as existing:
            reader = csv.reader(existing)
            header = next(reader, [])
        if header != SECTION3_PATCH_STAGE_EVENT_FIELDS:
            raise RuntimeError(
                "Existing patch-stage ledger schema does not match Architecture.17; "
                "no event was appended."
            )

    with path.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=SECTION3_PATCH_STAGE_EVENT_FIELDS,
            extrasaction="ignore",
        )
        if write_header:
            writer.writeheader()
        writer.writerow({field: row.get(field, "") for field in SECTION3_PATCH_STAGE_EVENT_FIELDS})
        handle.flush()
        os.fsync(handle.fileno())
    return path


def section3_patch_candidate_inputs(project: Path) -> tuple[list[dict], list[dict], list[dict], list[dict]]:
    reports = section3_reports_dir(Path(project))
    patch_rows = read_csv(reports / "section3_patch_corridor_candidates.csv")
    stewardship_rows = read_csv(reports / "section3_return_stewardship_map.csv")
    stewardship_by_id = {
        str(row.get("stewardship_row_id", "") or ""): row
        for row in stewardship_rows
        if str(row.get("stewardship_row_id", "") or "")
    }
    stewardship_by_chunk = {
        str(row.get("chunk_id", "") or ""): row
        for row in stewardship_rows
        if str(row.get("chunk_id", "") or "")
    }
    enriched_patch_rows: list[dict] = []
    for row in patch_rows:
        enriched = dict(row)
        stewardship = (
            stewardship_by_id.get(str(row.get("stewardship_row_id", "") or ""))
            or stewardship_by_chunk.get(str(row.get("chunk_id", "") or ""))
            or {}
        )
        enriched["current_observed_value"] = str(
            stewardship.get("current_return_status", "") or ""
        ).strip()
        enriched_patch_rows.append(enriched)
    return (
        enriched_patch_rows,
        read_csv(reports / "section3_manual_return_deposit_candidates.csv"),
        read_csv(reports / "section3_report_conflict_register.csv"),
        read_csv(reports / "section3_cleanup_risk_candidates.csv"),
    )


def section3_current_patch_candidate_index(project: Path) -> dict[str, dict[str, str]]:
    patch_rows, manual_rows, conflict_rows, cleanup_rows = section3_patch_candidate_inputs(project)
    return section3_patch_staging.build_candidate_index(
        patch_rows,
        manual_rows,
        conflict_rows,
        cleanup_rows,
    )


def section3_arch17_source_reference(project: Path, source: Path) -> tuple[str, str, str]:
    source = source.expanduser().resolve()
    project = Path(project).resolve()
    if path_is_inside(source, project):
        reference_kind = "project_relative"
        reference = source.relative_to(project).as_posix()
    else:
        reference_kind = "absolute_local_path"
        reference = str(source)
    return reference_kind, reference, stable_ref_hash(str(source), 16)


def section3_arch17_resolve_source_reference(
    project: Path,
    reference_kind: str,
    reference: str,
) -> Path:
    if reference_kind == "project_relative":
        return (Path(project) / reference).resolve()
    return Path(reference).expanduser().resolve()


def section3_arch17_source_fingerprint(path: Path) -> tuple[str, str]:
    """Use content proof when bounded, otherwise a stable metadata observation."""
    digest, status, file_count, total_bytes = section3_arch16_fingerprint(path)
    if digest:
        return digest, status
    if path.exists() and status.startswith("not_hashed_large_"):
        try:
            stat = path.stat()
            metadata = {
                "resolved_path": str(path.resolve()),
                "file_count": file_count,
                "total_bytes": total_bytes,
                "mtime_ns": stat.st_mtime_ns,
                "kind": "directory" if path.is_dir() else "file",
            }
            encoded = json.dumps(metadata, sort_keys=True).encode("utf-8")
            return (
                f"metadata:{hashlib.sha256(encoded).hexdigest()}",
                status.replace("not_hashed_", "metadata_only_"),
            )
        except Exception:
            return "", "fingerprint_error"
    return "", status


def section3_patch_source_observations(
    project: Path,
    event_rows: list[dict],
) -> dict[str, dict[str, str]]:
    observations: dict[str, dict[str, str]] = {}
    first_by_stage: dict[str, dict] = {}
    for row in event_rows:
        stage_id = str(row.get("stage_id", "") or "").strip()
        if stage_id and stage_id not in first_by_stage:
            first_by_stage[stage_id] = row
    for stage_id, row in first_by_stage.items():
        if str(row.get("patch_type", "") or "") != "manual_return_deposit_candidate":
            continue
        source = section3_arch17_resolve_source_reference(
            project,
            str(row.get("source_reference_kind", "") or ""),
            str(row.get("source_reference", "") or ""),
        )
        fingerprint, status = section3_arch17_source_fingerprint(source)
        observations[stage_id] = {
            "source_status": status,
            "source_current_fingerprint": fingerprint,
        }
    return observations


def section3_build_patch_staging_report_set(
    project: Path,
    event_rows: list[dict],
) -> dict[str, list[dict[str, str]]]:
    patch_rows, manual_rows, conflict_rows, cleanup_rows = section3_patch_candidate_inputs(project)
    meta = section3_report_meta()
    return section3_patch_staging.build_patch_staging_report_set(
        event_rows,
        patch_candidate_rows=patch_rows,
        manual_deposit_rows=manual_rows,
        report_conflict_rows=conflict_rows,
        cleanup_candidate_rows=cleanup_rows,
        source_observations=section3_patch_source_observations(project, event_rows),
        pipeline_version=meta["pipeline_version"],
        generated_at=meta["generated_at"],
    )


def section3_write_patch_staging_ledger(
    project: Path,
    *,
    refresh_risk_register: bool = False,
) -> dict:
    """Write derived Arch.17 reports from the append-only plan ledger."""
    project = Path(project)
    if refresh_risk_register:
        section3_write_evidence_report_risk_register(project)

    event_rows = section3_read_patch_stage_events(project)
    report_set = section3_build_patch_staging_report_set(project, event_rows)

    register_path = section3_patch_staging_register_path(project)
    validation_path = section3_patch_stage_validation_path(project)
    reentry_path = section3_patch_reentry_preview_path(project)
    summary_path = section3_patch_staging_summary_path(project)

    write_csv(
        register_path,
        report_set["staging_register"],
        SECTION3_PATCH_STAGING_REGISTER_FIELDS,
    )
    write_csv(
        validation_path,
        report_set["validation"],
        SECTION3_PATCH_STAGE_VALIDATION_FIELDS,
    )
    write_csv(
        reentry_path,
        report_set["reentry_preview"],
        SECTION3_PATCH_REENTRY_PREVIEW_FIELDS,
    )
    write_csv(
        summary_path,
        report_set["summary"],
        SECTION3_PATCH_STAGING_SUMMARY_FIELDS,
    )
    section3_write_report_registry(
        project,
        [register_path, validation_path, reentry_path, summary_path],
        "section3-patch-staging-ledger",
    )
    return {
        "ledger_path": section3_patch_stage_events_path(project),
        "register_path": register_path,
        "validation_path": validation_path,
        "reentry_path": reentry_path,
        "summary_path": summary_path,
        "event_count": len(event_rows),
        "stage_count": len(report_set["staging_register"]),
        "staged_count": sum(
            1 for row in report_set["staging_register"] if row.get("stage_state") == "staged"
        ),
        "abandoned_count": sum(
            1 for row in report_set["staging_register"] if row.get("stage_state") == "abandoned"
        ),
        "blocked_count": sum(
            1 for row in report_set["staging_register"] if row.get("stage_state") == "blocked"
        ),
        "ready_review_count": sum(
            1
            for row in report_set["staging_register"]
            if row.get("validation_state") == "ready_for_future_apply_review"
        ),
    }


ARCH18_REPORT_NAMES = {
    "section3_stewardship_transition_preview.csv",
    "section3_stewardship_transition_debug_questions.csv",
    "section3_stewardship_transition_summary.csv",
}


def section3_stewardship_transition_preview_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_stewardship_transition_preview.csv"


def section3_stewardship_transition_debug_questions_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_stewardship_transition_debug_questions.csv"


def section3_stewardship_transition_summary_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_stewardship_transition_summary.csv"


def section3_build_stewardship_transition_report_set(
    project: Path,
) -> dict[str, list[dict[str, str]]]:
    """Build Arch.18 rows from existing Arch.14-17 reports only."""
    project = Path(project)
    meta = section3_report_meta()
    return section3_stewardship_transition_preview.build_stewardship_transition_report_set(
        evidence_rows=read_csv(section3_evidence_risk_register_path(project)),
        relationship_rows=read_csv(section3_evidence_relationships_path(project)),
        report_rows=read_csv(section3_report_lineage_register_path(project)),
        conflict_rows=read_csv(section3_report_conflict_register_path(project)),
        cleanup_rows=read_csv(section3_cleanup_risk_candidates_path(project)),
        practice_rows=read_csv(section3_return_coverage_normalization_practice_path(project)),
        manual_deposit_rows=read_csv(section3_manual_return_deposit_candidates_path(project)),
        patch_staging_rows=read_csv(section3_patch_staging_register_path(project)),
        external_orphan_rows=read_csv(section3_external_orphan_adoption_deferred_path(project)),
        pipeline_version=meta["pipeline_version"],
        generated_at=meta["generated_at"],
    )


def section3_write_stewardship_transition_preview(
    project: Path,
    *,
    refresh_return_stewardship: bool = False,
    refresh_return_practice: bool = False,
    refresh_evidence_risk: bool = False,
    refresh_patch_staging: bool = False,
) -> dict:
    """Write Architecture.18 preview/debug/summary reports with no apply path."""
    project = Path(project)
    reports_dir = section3_reports_dir(project)
    reports_dir.mkdir(parents=True, exist_ok=True)

    refreshed: list[str] = []
    if refresh_return_stewardship:
        section3_write_return_stewardship(project)
        refreshed.append("return_stewardship")
    if refresh_return_practice:
        section3_write_return_coverage_normalization_practice(project)
        refreshed.append("return_practice")
    if refresh_evidence_risk:
        section3_write_evidence_report_risk_register(project)
        refreshed.append("evidence_risk")
    if refresh_patch_staging:
        section3_write_patch_staging_ledger(project)
        refreshed.append("patch_staging")

    report_set = section3_build_stewardship_transition_report_set(project)
    preview_path = section3_stewardship_transition_preview_path(project)
    debug_path = section3_stewardship_transition_debug_questions_path(project)
    summary_path = section3_stewardship_transition_summary_path(project)

    write_csv(
        preview_path,
        report_set["transition_preview"],
        SECTION3_STEWARDSHIP_TRANSITION_PREVIEW_FIELDS,
    )
    write_csv(
        debug_path,
        report_set["debug_questions"],
        SECTION3_STEWARDSHIP_TRANSITION_DEBUG_QUESTION_FIELDS,
    )
    write_csv(
        summary_path,
        report_set["summary"],
        SECTION3_STEWARDSHIP_TRANSITION_SUMMARY_FIELDS,
    )
    section3_write_report_registry(
        project,
        [preview_path, debug_path, summary_path],
        "section3-stewardship-transition-preview",
    )

    proposals = report_set["transition_preview"]
    return {
        "preview_path": preview_path,
        "debug_path": debug_path,
        "summary_path": summary_path,
        "proposal_count": len(proposals),
        "debug_question_count": len(report_set["debug_questions"]),
        "cleanup_count": sum(
            1 for row in proposals if row.get("movement_family") == "cleanup"
        ),
        "registered_adoption_count": sum(
            1
            for row in proposals
            if row.get("movement_family") == "registered_adoption"
        ),
        "blocked_count": sum(
            1 for row in proposals if row.get("preview_state") == "blocked"
        ),
        "review_required_count": sum(
            1 for row in proposals if row.get("preview_state") == "review_required"
        ),
        "refreshed_surfaces": tuple(refreshed),
    }


def section3_next_patch_stage_id(event_rows: list[dict]) -> str:
    highest = 0
    for row in event_rows:
        text = str(row.get("stage_id", "") or "")
        match = re.fullmatch(r"PS(\d+)", text)
        if match:
            highest = max(highest, int(match.group(1)))
    return f"PS{highest + 1:05d}"


def section3_next_patch_stage_event_id(event_rows: list[dict]) -> str:
    highest = 0
    for row in event_rows:
        text = str(row.get("stage_event_id", "") or "")
        match = re.fullmatch(r"PSE(\d+)", text)
        if match:
            highest = max(highest, int(match.group(1)))
    return f"PSE{highest + 1:06d}"


def section3_infer_status_observation(
    project: Path,
    candidate: dict[str, str],
    target_field: str,
) -> str:
    if target_field == "current_return_status":
        current = str(candidate.get("current_observed_value", "") or "").strip()
        if current:
            return current
    stewardship_rows = read_csv(
        section3_reports_dir(Path(project)) / "section3_return_stewardship_map.csv"
    )
    for row in stewardship_rows:
        if (
            str(row.get("chunk_id", "") or "") == candidate.get("chunk_id", "")
            and target_field in row
        ):
            return str(row.get(target_field, "") or "").strip()
    return ""


def section3_stage_patch_intent(
    project: Path,
    *,
    candidate_id: str,
    reason_code: str,
    reason_note: str = "",
    requested_by: str = "user_assistant",
    target_field: str = "current_return_status",
    observed_value: str = "",
    proposed_value: str = "",
    source_artifact: str = "",
    confirm_stage: bool = False,
) -> dict:
    """Append a staged intention only; never change status or deposit a file."""
    if not confirm_stage:
        raise ValueError("Staging requires --confirm-stage.")
    if not str(reason_code or "").strip():
        raise ValueError("Staging requires a non-empty --reason-code.")

    project = Path(project)
    candidates = section3_current_patch_candidate_index(project)
    candidate = candidates.get(str(candidate_id or "").strip())
    if not candidate:
        raise ValueError(
            f"Candidate {candidate_id!r} was not found in current Architecture.14/16 reports."
        )
    patch_type = candidate.get("patch_type", "")
    if patch_type not in section3_patch_staging.ELIGIBLE_PATCH_TYPES:
        raise ValueError(
            f"Candidate {candidate_id!r} has patch type {patch_type!r}; "
            "Architecture.17 only stages status overrides and manual return deposits."
        )

    source_kind = ""
    source_reference = ""
    source_reference_hash = ""
    source_fingerprint = ""
    source_fingerprint_status = ""

    if patch_type == section3_patch_staging.STATUS_OVERRIDE_CANDIDATE:
        observed_value = str(observed_value or "").strip() or section3_infer_status_observation(
            project, candidate, target_field
        )
        proposed_value = str(proposed_value or "").strip()
        if not target_field or not observed_value or not proposed_value:
            raise ValueError(
                "Status-override staging requires target field, observed value, and proposed value."
            )
        if observed_value == proposed_value:
            raise ValueError("Proposed status must differ from the observed status.")
        rollback_value = observed_value
    else:
        source_text = str(source_artifact or "").strip()
        if not source_text:
            raise ValueError("Manual-return-deposit staging requires --source-artifact.")
        source_path = Path(source_text).expanduser()
        if not source_path.exists():
            raise ValueError(f"Manual-return source does not exist: {source_path}")
        source_kind, source_reference, source_reference_hash = (
            section3_arch17_source_reference(project, source_path)
        )
        source_fingerprint, source_fingerprint_status = (
            section3_arch17_source_fingerprint(source_path.resolve())
        )
        if not source_fingerprint:
            raise ValueError(
                "Manual-return source could not be fingerprinted or metadata-observed; "
                "no stage was written."
            )
        target_field = ""
        observed_value = ""
        proposed_value = ""
        rollback_value = ""

    events = section3_read_patch_stage_events(project)
    meta = section3_report_meta()
    event = section3_patch_staging.build_stage_event_row(
        candidate,
        stage_id=section3_next_patch_stage_id(events),
        event_id=section3_next_patch_stage_event_id(events),
        recorded_at=meta["generated_at"],
        pipeline_version=meta["pipeline_version"],
        target_field=target_field,
        observed_value=observed_value,
        proposed_value=proposed_value,
        rollback_value=rollback_value,
        source_reference_kind=source_kind,
        source_reference=source_reference,
        source_reference_hash=source_reference_hash,
        source_fingerprint=source_fingerprint,
        source_fingerprint_status=source_fingerprint_status,
        reason_code=str(reason_code).strip(),
        reason_note=str(reason_note or "").strip(),
        requested_by=str(requested_by or "user_assistant").strip(),
        confirmation_state="confirmed",
    )
    ledger_path = section3_append_patch_stage_event(project, event)
    summary = section3_write_patch_staging_ledger(project)
    return {
        **summary,
        "ledger_path": ledger_path,
        "stage_id": event["stage_id"],
        "stage_event_id": event["stage_event_id"],
        "patch_type": patch_type,
    }


def section3_abandon_patch_stage(
    project: Path,
    *,
    stage_id: str,
    reason_code: str,
    reason_note: str = "",
    requested_by: str = "user_assistant",
    confirm_abandon: bool = False,
) -> dict:
    """Append abandonment; retain the staged event and all prior history."""
    if not confirm_abandon:
        raise ValueError("Abandonment requires --confirm-abandon.")
    if not str(reason_code or "").strip():
        raise ValueError("Abandonment requires a non-empty --reason-code.")

    project = Path(project)
    events = section3_read_patch_stage_events(project)
    report_set = section3_build_patch_staging_report_set(project, events)
    current = next(
        (
            row
            for row in report_set["staging_register"]
            if row.get("stage_id") == str(stage_id or "").strip()
        ),
        None,
    )
    if not current:
        raise ValueError(f"Stage {stage_id!r} was not found.")
    if current.get("stage_state") == "abandoned":
        raise ValueError(f"Stage {stage_id!r} is already abandoned.")

    meta = section3_report_meta()
    event = section3_patch_staging.build_abandon_event_row(
        current,
        event_id=section3_next_patch_stage_event_id(events),
        recorded_at=meta["generated_at"],
        pipeline_version=meta["pipeline_version"],
        reason_code=str(reason_code).strip(),
        reason_note=str(reason_note or "").strip(),
        requested_by=str(requested_by or "user_assistant").strip(),
        confirmation_state="confirmed",
    )
    ledger_path = section3_append_patch_stage_event(project, event)
    summary = section3_write_patch_staging_ledger(project)
    return {
        **summary,
        "ledger_path": ledger_path,
        "stage_id": event["stage_id"],
        "stage_event_id": event["stage_event_id"],
    }


def section3_operation_role(item_kind: str, operation: str = "") -> str:
    if item_kind == "image":
        return "json_referenced_images"
    if item_kind == "file":
        return "evidence_files"
    if item_kind == "zip":
        return "checkpoint"
    if item_kind == "manifest":
        return "manifest"
    if item_kind == "dir":
        return "source_tree"
    return operation or item_kind or "unknown"


def section3_grouped_operation_reports(project: Path, records: list[dict]) -> tuple[list[dict], list[dict], list[dict]]:
    meta = section3_report_meta()
    # Path groups are broad roots only; suffixes belong in chunk summaries.
    used_groups: dict[str, dict] = {}
    paths_by_group: dict[str, list[Path]] = {}
    for rec in records:
        for key in ("source_path", "dest_path"):
            path = rec.get(key)
            if not path:
                continue
            group_id, base, _suffix = section3_path_group_for(project, Path(path))
            used_groups[group_id] = {
                **meta,
                "path_group_id": group_id,
                "base_path": base,
                "path_scope": "project_relative",
                "purpose": dict((gid, purpose) for gid, _base, purpose in section3_known_path_bases(project)).get(group_id, ""),
            }
            paths_by_group.setdefault(group_id, []).append(Path(path))
    path_rows: list[dict] = []
    for group_id, row in sorted(used_groups.items(), key=lambda kv: natural_key(kv[0])):
        files: list[Path] = []
        path_count = 0
        for path in paths_by_group.get(group_id, []):
            path_count += 1
            files.extend(section3_dir_file_paths(path))
        file_count, total_bytes, digest = section3_file_stats(files)
        row.update({
            "path_count": path_count,
            "file_count": file_count,
            "total_bytes": total_bytes,
            "content_multiset_hash": digest,
        })
        path_rows.append(row)

    chunk_groups: dict[tuple, dict] = {}
    op_groups: dict[tuple, dict] = {}
    for rec in records:
        src_group, _src_base, _src_suffix = section3_path_group_for(project, Path(rec.get("source_path", ""))) if rec.get("source_path") else ("", "", "")
        dst_group, _dst_base, _dst_suffix = section3_path_group_for(project, Path(rec.get("dest_path", ""))) if rec.get("dest_path") else ("", "", "")
        key = (
            rec.get("operation", ""),
            rec.get("item_kind", ""),
            rec.get("evidence_role") or section3_operation_role(str(rec.get("item_kind", "")), str(rec.get("operation", ""))),
            rec.get("source_kind", ""),
            src_group,
            dst_group,
            rec.get("status", ""),
            rec.get("notes_code", ""),
        )
        op = op_groups.setdefault(key, {
            **meta,
            "operation_group_id": "",
            "operation": key[0],
            "item_kind": key[1],
            "evidence_role": key[2],
            "source_kind": key[3],
            "source_group": key[4],
            "dest_group": key[5],
            "status": key[6],
            "chunk_count": 0,
            "file_count": 0,
            "total_bytes": 0,
            "content_multiset_hash": "",
            "notes_code": key[7],
            "_paths": [],
            "_chunks": set(),
        })
        path = Path(rec.get("source_path", ""))
        if path.exists() and path.is_file():
            op["_paths"].append(path)
        op["file_count"] += int(rec.get("file_count") or 1)
        op["total_bytes"] += int(rec.get("size_bytes") or 0)
        op["_chunks"].add(rec.get("chunk_id", ""))

        ckey = key + (rec.get("chunk_id", ""),)
        ch = chunk_groups.setdefault(ckey, {
            **meta,
            "operation_group_id": "",
            "chunk_id": rec.get("chunk_id", ""),
            "source_suffix": "",
            "dest_suffix": "",
            "file_count": 0,
            "total_bytes": 0,
            "content_multiset_hash": "",
            "status": rec.get("status", ""),
            "notes_code": rec.get("notes_code", ""),
            "_source_paths": [],
            "_dest_paths": [],
        })
        if rec.get("source_path"):
            ch["_source_paths"].append(Path(rec["source_path"]))
        if rec.get("dest_path"):
            ch["_dest_paths"].append(Path(rec["dest_path"]))
        ch["file_count"] += int(rec.get("file_count") or 1)
        ch["total_bytes"] += int(rec.get("size_bytes") or 0)

    op_rows: list[dict] = []
    op_id_for_key: dict[tuple, str] = {}
    for idx, (key, row) in enumerate(sorted(op_groups.items(), key=lambda kv: natural_key("|".join(map(str, kv[0])))), start=1):
        op_id = f"OP{idx:04d}"
        op_id_for_key[key] = op_id
        paths = row.pop("_paths", [])
        chunks = row.pop("_chunks", set())
        row["operation_group_id"] = op_id
        row["chunk_count"] = len({c for c in chunks if c})
        row["content_multiset_hash"] = content_multiset_hash(paths)
        op_rows.append(row)

    chunk_rows: list[dict] = []
    for key, row in sorted(chunk_groups.items(), key=lambda kv: natural_key("|".join(map(str, kv[0])))):
        op_key = key[:-1]
        row["operation_group_id"] = op_id_for_key.get(op_key, "")
        source_paths = row.pop("_source_paths", [])
        dest_paths = row.pop("_dest_paths", [])
        source_files = [p for p in source_paths if p.exists() and p.is_file()]
        row["source_suffix"] = section3_common_suffix(source_paths, project)
        row["dest_suffix"] = section3_common_suffix(dest_paths, project)
        row["content_multiset_hash"] = content_multiset_hash(source_files)
        chunk_rows.append(row)

    return path_rows, op_rows, chunk_rows


def section3_grouped_storage_rows(project: Path, candidates: list[dict], cleanup: bool = False) -> list[dict]:
    meta = section3_report_meta()
    grouped: dict[tuple, dict] = {}
    for cand in candidates:
        path = Path(cand.get("path", ""))
        group_id, _base, suffix = section3_path_group_for(project, path)
        # Group at the containing directory for files, and at the directory itself for dirs.
        if path.is_file():
            suffix = str(Path(suffix).parent).replace("\\", "/") if suffix else ""
        key = (
            group_id,
            suffix,
            cand.get("item_kind", ""),
            cand.get("category", ""),
            cand.get("safe_to_delete", ""),
            cand.get("recommended_action" if not cleanup else "action", ""),
            cand.get("status", ""),
            cand.get("reason_code") or cand.get("reason", ""),
        )
        field_id = "cleanup_group_id" if cleanup else "storage_group_id"
        row = grouped.setdefault(key, {
            **meta,
            field_id: "",
            "path_group": group_id,
            "path_suffix": suffix,
            "item_kind": cand.get("item_kind", ""),
            "category": cand.get("category", ""),
            "file_count": 0,
            "total_bytes": 0,
            "safe_to_delete": cand.get("safe_to_delete", ""),
            "recommended_action": cand.get("recommended_action", ""),
            "action": cand.get("action", ""),
            "status": cand.get("status", ""),
            "reason_code": cand.get("reason_code") or cand.get("reason", ""),
        })
        row["file_count"] += int(cand.get("file_count") or 1)
        row["total_bytes"] += int(cand.get("size_bytes") or 0)
    rows: list[dict] = []
    for idx, (_key, row) in enumerate(sorted(grouped.items(), key=lambda kv: natural_key("|".join(map(str, kv[0])))), start=1):
        row["cleanup_group_id" if cleanup else "storage_group_id"] = ("CLN" if cleanup else "STO") + f"{idx:04d}"
        rows.append(row)
    return rows


def section3_write_report_registry(project: Path, report_paths: list[Path], source_command: str) -> None:
    registry = role_path(project, "reports_dir", "07_reports") / "_report_registry.csv"
    rows = read_csv(registry)
    existing = {r.get("report_path"): r for r in rows}
    meta = section3_report_meta()
    for report_path in report_paths:
        rel = rel_to_project(project, report_path)
        existing[rel] = {
            **meta,
            "report_path": rel,
            "report_name": report_path.name,
            "report_version": SECTION3_SCHEMA_VERSION,
            "source_command": source_command,
            "scope": "section3",
            "row_granularity": "grouped",
            "input_state_hash": "",
            "status": "current",
            "supersedes": "",
            "notes_code": "grouped_no_duplication",
        }
    fields = [
        "schema_version",
        "pipeline_version",
        "generated_at",
        "report_path",
        "report_name",
        "report_version",
        "source_command",
        "scope",
        "row_granularity",
        "input_state_hash",
        "status",
        "supersedes",
        "notes_code",
    ]
    write_csv(registry, list(existing.values()), fields)




# ---------------------------------------------------------------------------
# Section 3 unified return-object status
# ---------------------------------------------------------------------------

# Section 3 report schema constants are imported from
# book_pipeline_core.sections.section3_conversion_exchange.report_schemas.
# Compatibility names remain available in this module for legacy callers.




def section3_reports_dir(project: Path) -> Path:
    out = role_path(project, "reports_dir", "07_reports")
    out.mkdir(parents=True, exist_ok=True)
    return out


def section3_upload_rows(project: Path) -> list[dict]:
    return read_csv(project / "01_plan" / "upload_manifest.csv")


def section3_has_upload_scheme(project: Path) -> bool:
    return bool(section3_upload_rows(project))


def section3_upload_chunk_id(row: dict) -> str:
    chunk_id = str(row.get("chunk_id") or "").strip()
    if chunk_id:
        return chunk_id
    expected = str(row.get("expected_pdf_name") or "").strip()
    if expected:
        return Path(expected).stem
    unit = str(row.get("unit_id") or "pages").strip() or "pages"
    start = str(row.get("pdf_start") or "").strip()
    end = str(row.get("pdf_end") or "").strip()
    idx = str(row.get("upload_index") or "").strip()
    if start and end:
        return sanitize_name(f"{idx}_{unit}_p{int(float(start)):04d}-p{int(float(end)):04d}") if idx else sanitize_name(f"{unit}_p{int(float(start)):04d}-p{int(float(end)):04d}")
    return sanitize_name(unit or expected or "unknown_chunk")


def section3_expected_pdf_suffix(row: dict) -> str:
    value = str(row.get("expected_pdf_name") or "").strip()
    if value:
        return value
    chunk_id = section3_upload_chunk_id(row)
    return f"{chunk_id}.pdf" if chunk_id else ""


def section3_client_folder_upload_stem(name: str) -> str:
    """Strip MinerU client task suffix: <upload>.pdf-<uuid/random> -> <upload>."""
    return section3_legacy_dialects.strip_client_task_suffix(name)


def section3_candidate_names_for_path(path: Path | str, extra: list[str] | None = None) -> list[str]:
    return section3_legacy_dialects.legacy_name_candidates_from_path(path, extra=extra)


def section3_resolve_upload_identity(project: Path, candidate_names: list[str]) -> dict:
    rows = section3_upload_rows(project)
    if not rows:
        return {
            "chunk_id": "",
            "upload_index": "",
            "page_start": "",
            "page_end": "",
            "quality": "",
            "identity_match_status": "no_upload_scheme",
            "identity_match_method": "none",
            "identity_confidence": "none",
            "score": 0,
        }
    idx, score, reason, _candidates = best_upload_manifest_match_from_names(project, candidate_names)
    if idx is not None and 0 <= idx < len(rows) and score >= 200:
        row = rows[idx]
        return {
            "chunk_id": section3_upload_chunk_id(row),
            "upload_index": row.get("upload_index", ""),
            "page_start": row.get("pdf_start", ""),
            "page_end": row.get("pdf_end", ""),
            "quality": row.get("quality", ""),
            "identity_match_status": "matched",
            "identity_match_method": f"upload_manifest:{reason}",
            "identity_confidence": "high" if score >= 600 else "medium",
            "score": score,
        }
    parsed = strip_known_return_wrappers(candidate_names[0] if candidate_names else "")
    return {
        "chunk_id": parsed,
        "upload_index": "",
        "page_start": "",
        "page_end": "",
        "quality": "",
        "identity_match_status": "unmatched",
        "identity_match_method": "none",
        "identity_confidence": "none",
        "score": score,
    }


def section3_upload_match_exists(project: Path, candidate_names: list[str]) -> bool:
    if not section3_has_upload_scheme(project):
        return True
    return section3_resolve_upload_identity(project, candidate_names).get("identity_match_status") == "matched"


def section3_relative_group(project: Path, path: Path | str) -> tuple[str, str]:
    group, _base, suffix = section3_path_group_for(project, Path(path))
    return group, suffix


def section3_artifact_mode_for_path(path: Path) -> str:
    suffix = path.suffix.lower()
    name = path.name.lower()
    if suffix == ".md":
        return "markdown"
    if suffix == ".json" or section3_file_looks_like_json(path):
        return "json"
    if suffix == ".pdf":
        return "pdf_debug"
    if suffix in IMAGE_EXTS:
        return "images"
    if suffix in {".html", ".htm"}:
        return "html"
    if name == "original_return.zip" or suffix == ".zip":
        return "zip"
    return "unknown"


def section3_file_looks_like_json(path: Path) -> bool:
    if path.suffix.lower() == ".json":
        return True
    if not path.exists() or not path.is_file():
        return False
    if path.suffix.lower() in IMAGE_EXTS | {".pdf", ".md", ".html", ".htm", ".zip"}:
        return False
    try:
        raw = path.read_bytes()[:4096].lstrip()
    except Exception:
        return False
    if not raw or raw[:1] not in {b"{", b"["}:
        return False
    try:
        json.loads(raw.decode("utf-8", errors="replace"))
        return True
    except Exception:
        return False


def section3_folder_artifact_mode(folder: Path) -> str:
    names = [str(p.relative_to(folder)).replace("\\", "/") for p in folder.rglob("*") if p.is_file()]
    info = classify_return_member_names(names)
    if bool(info.get("has_full_md")):
        return "full_evidence" if (info.get("json_count") or info.get("image_count") or info.get("pdf_count") or info.get("html_count")) else "markdown"
    if int(info.get("md_count") or 0) > 0 and int(info.get("json_count") or 0) > 0:
        return "mixed"
    if int(info.get("md_count") or 0) > 0:
        return "markdown"
    if int(info.get("json_count") or 0) > 0:
        return "json"
    if int(info.get("image_count") or 0) > 0:
        return "images"
    return "unknown"


def section3_observation_status_from_api_state(state: str, full_zip_url: str = "") -> tuple[str, str, str]:
    state_l = str(state or "").strip().lower()
    if state_l in {"done", "success", "succeeded"}:
        if full_zip_url:
            # A full_zip_url is transport-level success only. Coverage must not
            # mark the return usable until the ZIP opens and expected contents are
            # validated.
            return "transport_only", "api_result_done", "API_DONE_HAS_ZIP_URL"
        return "missing_result_url", "api_result_done_no_zip", "API_DONE_MISSING_FULL_ZIP_URL"
    if state_l in {"failed", "fail", "error"}:
        return "failed", "api_failed", "API_FAILED"
    if state_l in {"running", "pending", "waiting-file", "waiting_file", "submitted", "processing"}:
        return "running", "api_running", "API_RUNNING"
    if state_l:
        return state_l, "api_status", "API_STATUS"
    return "unknown", "api_status_unknown", "API_STATUS_UNKNOWN"


def section3_api_artifact_path_pair(project: Path, api_batch_id: str, data_id: str) -> tuple[Path, Path]:
    data_id = mineru_data_id_from_upload_row({"chunk_id": data_id})
    return_dir = mineru_api_root(project) / (api_batch_id or "unknown_batch") / (data_id or "unknown")
    meta = read_json_safely(return_dir / "_mineru_api_meta.json", default={})
    zip_path = resolve_project_path(project, str(meta.get("zip_path", ""))) if isinstance(meta, dict) else None
    extract_dir = resolve_project_path(project, str(meta.get("extract_dir", ""))) if isinstance(meta, dict) else None
    return zip_path or (return_dir / "original_return.zip"), extract_dir or (return_dir / "extracted")


def section3_count_extracted_artifacts(extract_dir: Path) -> dict[str, int]:
    if not extract_dir.exists():
        return {"markdown": 0, "json": 0, "debug_pdf": 0, "images": 0}
    files = [p for p in extract_dir.rglob("*") if p.is_file()]
    return {
        "markdown": sum(1 for p in files if p.suffix.lower() == ".md" or p.name.lower() == "full.md"),
        "json": sum(1 for p in files if p.suffix.lower() == ".json" or section3_file_looks_like_json(p)),
        "debug_pdf": sum(1 for p in files if p.suffix.lower() == ".pdf"),
        "images": sum(1 for p in files if p.suffix.lower() in IMAGE_EXTS),
    }


def section3_inspect_api_zip(zip_path: Path) -> dict[str, object]:
    if not zip_path.exists():
        return {
            "zip_status": "not_fetched",
            "zip_size_bytes": 0,
            "zip_member_count": 0,
            "has_full_md": False,
            "json_count": 0,
            "pdf_count": 0,
            "image_count": 0,
            "error": "",
        }
    zip_size = file_size_safely(zip_path)
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            bad_member = zf.testzip()
            names = [n.replace("\\", "/") for n in zf.namelist() if not n.endswith("/")]
    except Exception as e:
        return {
            "zip_status": "invalid",
            "zip_size_bytes": zip_size,
            "zip_member_count": 0,
            "has_full_md": False,
            "json_count": 0,
            "pdf_count": 0,
            "image_count": 0,
            "error": repr(e),
        }
    if bad_member:
        return {
            "zip_status": "invalid",
            "zip_size_bytes": zip_size,
            "zip_member_count": len(names),
            "has_full_md": False,
            "json_count": 0,
            "pdf_count": 0,
            "image_count": 0,
            "error": f"bad member: {bad_member}",
        }
    info = classify_return_member_names(names)
    has_full_md = bool(info.get("has_full_md"))
    json_count = int(info.get("json_count") or 0)
    pdf_count = int(info.get("pdf_count") or 0)
    image_count = int(info.get("image_count") or 0)
    if not names:
        zip_status = "degenerate_empty"
    elif not has_full_md:
        zip_status = "missing_markdown"
    elif json_count <= 0:
        zip_status = "missing_json"
    else:
        zip_status = "valid"
    return {
        "zip_status": zip_status,
        "zip_size_bytes": zip_size,
        "zip_member_count": len(names),
        "has_full_md": has_full_md,
        "json_count": json_count,
        "pdf_count": pdf_count,
        "image_count": image_count,
        "error": str(info.get("error", "")),
    }


def section3_api_artifact_audit_for_result(project: Path, result_row: dict, upload_lookup: dict[str, dict] | None = None) -> dict:
    meta = section3_report_meta()
    data_id = str(result_row.get("data_id") or Path(str(result_row.get("file_name", ""))).stem).strip()
    data_id = mineru_data_id_from_upload_row({"chunk_id": data_id})
    api_batch_id = str(result_row.get("api_batch_id") or "unknown_batch").strip()
    state = str(result_row.get("state") or "").strip().lower()
    full_zip_url = str(result_row.get("full_zip_url") or "").strip()
    zip_path, extract_dir = section3_api_artifact_path_pair(project, api_batch_id, data_id)
    zip_group, zip_suffix = section3_relative_group(project, zip_path)
    extract_group, extract_suffix = section3_relative_group(project, extract_dir)
    zip_info = section3_inspect_api_zip(zip_path)
    extracted_counts = section3_count_extracted_artifacts(extract_dir)
    full_md_extracted = bool(find_full_md_under(extract_dir)) if extract_dir.exists() else False
    required_markdown_found = bool(zip_info.get("has_full_md")) or full_md_extracted
    required_json_count = max(int(zip_info.get("json_count") or 0), int(extracted_counts.get("json") or 0))
    required_debug_pdf_count = max(int(zip_info.get("pdf_count") or 0), int(extracted_counts.get("debug_pdf") or 0))
    required_image_count = max(int(zip_info.get("image_count") or 0), int(extracted_counts.get("images") or 0))
    zip_status = str(zip_info.get("zip_status") or "")
    api_result_url_status = "available" if full_zip_url else "missing"

    if state in {"failed", "fail", "error"}:
        artifact_status = "failed"
        exception_code = "API_TASK_FAILED"
    elif state in {"running", "pending", "waiting-file", "waiting_file", "submitted", "processing"}:
        artifact_status = "running"
        exception_code = "API_RUNNING"
    elif not full_zip_url:
        artifact_status = "missing_result_url"
        exception_code = "API_DONE_MISSING_FULL_ZIP_URL"
    elif zip_status == "not_fetched":
        artifact_status = "not_fetched"
        exception_code = "API_ZIP_NOT_FETCHED"
    elif zip_status in {"invalid", "degenerate_empty"}:
        artifact_status = "failed"
        exception_code = "API_ZIP_INVALID" if zip_status == "invalid" else "API_ZIP_DEGENERATE"
    elif not required_markdown_found:
        artifact_status = "failed"
        exception_code = "API_ZIP_MISSING_MARKDOWN"
    elif required_json_count <= 0:
        artifact_status = "partial"
        exception_code = "API_ZIP_MISSING_JSON"
    elif not full_md_extracted:
        artifact_status = "transport_only"
        exception_code = "API_ZIP_VALID_NOT_EXTRACTED"
    else:
        artifact_status = "ready_for_normalize"
        exception_code = ""

    if not required_markdown_found:
        required_files_status = "missing_markdown"
    elif required_json_count <= 0:
        required_files_status = "missing_json"
    elif not full_md_extracted:
        required_files_status = "zip_valid_not_extracted"
    else:
        required_files_status = "complete"

    upload_row = (upload_lookup or {}).get(data_id, {})
    return {
        **meta,
        "project_id": project.name,
        "chunk_id": data_id,
        "upload_index": upload_row.get("upload_index", ""),
        "api_batch_id": api_batch_id,
        "api_task_id": str(result_row.get("task_id") or result_row.get("api_task_id") or ""),
        "data_id": data_id,
        "api_task_status": state,
        "api_result_url_status": api_result_url_status,
        "zip_path_group": zip_group,
        "zip_path_suffix": zip_suffix,
        "extract_path_group": extract_group,
        "extract_path_suffix": extract_suffix,
        "zip_status": zip_status,
        "zip_size_bytes": int(zip_info.get("zip_size_bytes") or 0),
        "zip_member_count": int(zip_info.get("zip_member_count") or 0),
        "required_markdown_found": "yes" if required_markdown_found else "no",
        "required_json_count": required_json_count,
        "required_debug_pdf_count": required_debug_pdf_count,
        "required_image_count": required_image_count,
        "required_files_status": required_files_status,
        "artifact_status": artifact_status,
        "exception_code": exception_code,
        "notes_code": str(zip_info.get("error") or ""),
    }


def mineru_api_result_rows_with_manifest_fallback(project: Path, upload_rows: list[dict] | None = None) -> list[dict]:
    """Return API result rows plus upload_manifest full_zip_url fallbacks.

    MinerU may have already reported a successful task and full_zip_url even when
    a later local download/extract produced a bad ZIP. Refetch must be possible
    from the durable upload_manifest URL even if mineru_api_results.csv is stale
    or missing.
    """
    result_rows = [dict(r) for r in read_csv(mineru_api_results_path(project))]
    upload_rows = upload_rows or section3_upload_rows(project)
    seen_with_url: set[str] = set()
    for row in result_rows:
        data_id = str(row.get("data_id") or Path(str(row.get("file_name", ""))).stem).strip()
        data_id = mineru_data_id_from_upload_row({"chunk_id": data_id})
        row["data_id"] = data_id
        if str(row.get("full_zip_url") or "").strip():
            seen_with_url.add(data_id)

    for upload_row in upload_rows:
        data_id = mineru_data_id_from_upload_row(upload_row)
        full_zip_url = str(upload_row.get("api_full_zip_url") or "").strip()
        if not data_id or not full_zip_url or data_id in seen_with_url:
            continue
        result_rows.append({
            "api_batch_id": str(upload_row.get("api_batch_id") or upload_row.get("api_task_id") or "manifest_fallback"),
            "file_name": str(upload_row.get("expected_pdf_name") or f"{data_id}.pdf"),
            "data_id": data_id,
            "state": str(upload_row.get("api_state") or "done"),
            "err_msg": str(upload_row.get("api_error") or ""),
            "full_zip_url": full_zip_url,
            "extracted_pages": "",
            "total_pages": str(upload_row.get("page_count") or ""),
            "start_time": "",
            "poll_status": "manifest_fallback",
            "trace_id": "",
            "result_json_path": "",
            "polled_at": "",
        })
        seen_with_url.add(data_id)
    return result_rows


def section3_api_artifact_audit_rows(project: Path, upload_rows: list[dict] | None = None) -> list[dict]:
    upload_lookup = {section3_upload_chunk_id(r): r for r in (upload_rows or section3_upload_rows(project))}
    rows: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for result_row in mineru_api_result_rows_with_manifest_fallback(project, upload_rows):
        data_id = str(result_row.get("data_id") or Path(str(result_row.get("file_name", ""))).stem).strip()
        data_id = mineru_data_id_from_upload_row({"chunk_id": data_id})
        api_batch_id = str(result_row.get("api_batch_id") or "unknown_batch").strip()
        key = (api_batch_id, data_id)
        seen.add(key)
        rows.append(section3_api_artifact_audit_for_result(project, result_row, upload_lookup))
    api_root = mineru_api_root(project)
    if api_root.exists():
        for meta_path in sorted(api_root.rglob("_mineru_api_meta.json"), key=lambda p: natural_key(str(p))):
            meta = read_json_safely(meta_path, default={})
            if not isinstance(meta, dict):
                continue
            data_id = mineru_data_id_from_upload_row({"chunk_id": str(meta.get("data_id") or meta_path.parent.name)})
            api_batch_id = str(meta.get("api_batch_id") or meta_path.parent.parent.name or "unknown_batch")
            key = (api_batch_id, data_id)
            if key in seen:
                continue
            seen.add(key)
            rows.append(section3_api_artifact_audit_for_result(project, {
                "api_batch_id": api_batch_id,
                "data_id": data_id,
                "file_name": str(meta.get("file_name") or f"{data_id}.pdf"),
                "state": "done",
                "full_zip_url": str(meta.get("full_zip_url") or "local_checkpoint"),
            }, upload_lookup))
    return rows


def section3_best_api_artifact_by_chunk(rows: list[dict]) -> dict[str, dict]:
    priority = {
        "ready_for_normalize": 0,
        "partial": 1,
        "transport_only": 2,
        "not_fetched": 3,
        "missing_result_url": 4,
        "running": 5,
        "failed": 6,
    }
    best: dict[str, dict] = {}
    for row in rows:
        chunk_id = str(row.get("chunk_id") or "").strip()
        if not chunk_id:
            continue
        old = best.get(chunk_id)
        if old is None or priority.get(str(row.get("artifact_status", "")), 9) < priority.get(str(old.get("artifact_status", "")), 9):
            best[chunk_id] = row
    return best


def section3_api_artifact_exception_for_coverage(project: Path, chunk_id: str, audit: dict, next_index: int) -> dict | None:
    exception_code = str(audit.get("exception_code") or "").strip()
    if not exception_code:
        return None
    severity = "error" if str(audit.get("artifact_status")) == "failed" else "warning"
    return {
        **section3_report_meta(),
        "exception_id": f"EXC{next_index:05d}",
        "project_id": project.name,
        "chunk_id": chunk_id,
        "phase": "api_artifact_validation",
        "severity": severity,
        "item_kind": "api_zip",
        "location_group": str(audit.get("zip_path_group", "")),
        "relative_path": str(audit.get("zip_path_suffix", "")),
        "reason_code": exception_code,
        "observed_value": f"zip_status={audit.get('zip_status','')}; required_files={audit.get('required_files_status','')}",
        "expected_value": "valid extracted API ZIP with full.md and JSON evidence",
        "action_required": "refetch_or_retry_api_return",
        "status": "open",
    }


def section3_make_observation(
    project: Path,
    *,
    source_adapter: str,
    physical_kind: str,
    artifact_mode: str,
    path: Path | str,
    candidate_names: list[str],
    status: str = "available",
    notes_code: str = "",
    file_count: int | None = None,
    total_bytes: int | None = None,
    api_state: str = "",
    api_batch_id: str = "",
) -> dict:
    path_obj = Path(str(path))
    source_group, source_suffix = section3_relative_group(project, path_obj)
    identity = section3_resolve_upload_identity(project, candidate_names)
    files = section3_dir_file_paths(path_obj) if path_obj.exists() else []
    if file_count is None:
        file_count = len(files) if files else (1 if path_obj.suffix else 0)
    if total_bytes is None:
        total_bytes = sum(file_size_safely(p) for p in files) if files else (file_size_safely(path_obj) if path_obj.exists() and path_obj.is_file() else 0)
    return {
        "observation_id": "",
        "source_adapter": source_adapter,
        "physical_kind": physical_kind,
        "artifact_mode": artifact_mode,
        "identity_hint": "|".join(candidate_names[:6]),
        "resolved_chunk_id": identity.get("chunk_id", ""),
        "identity_match_status": identity.get("identity_match_status", ""),
        "identity_match_method": identity.get("identity_match_method", ""),
        "identity_confidence": identity.get("identity_confidence", ""),
        "source_group": source_group,
        "source_suffix": source_suffix,
        "path": str(path_obj),
        "file_count": file_count,
        "total_bytes": total_bytes,
        "status": status,
        "notes_code": notes_code,
        "api_state": api_state,
        "api_batch_id": api_batch_id,
    }


def section3_discover_web_observations(project: Path) -> list[dict]:
    root = project / "03_return_inbox" / "web"
    if not root.exists():
        return []
    observations: list[dict] = []
    for path in sorted(root.rglob("*"), key=lambda p: natural_key(str(p))):
        if not path.is_file():
            continue
        if "original_return" in path.parts:
            continue
        mode = section3_artifact_mode_for_path(path)
        if mode not in {"markdown", "json"}:
            continue
        candidates = section3_candidate_names_for_path(path, [path.parent.name])
        obs = section3_make_observation(
            project,
            source_adapter="web",
            physical_kind="file",
            artifact_mode=mode,
            path=path,
            candidate_names=candidates,
            status="available",
            notes_code="WEB_MD_ONLY" if mode == "markdown" else "WEB_JSON_ONLY",
        )
        observations.append(obs)
    return observations


def section3_discover_client_observations(project: Path) -> list[dict]:
    root = project / "03_return_inbox" / "client"
    if not root.exists():
        return []
    observations: list[dict] = []
    roots = find_client_return_roots(root)
    seen: set[Path] = set()
    for folder in roots:
        folder = folder.resolve()
        if folder in seen:
            continue
        seen.add(folder)
        mode = section3_folder_artifact_mode(folder)
        has_full = bool(find_full_md_under(folder))
        status = "available" if has_full else "partial"
        candidates = section3_candidate_names_for_path(folder, [section3_client_folder_upload_stem(folder.name)])
        observations.append(section3_make_observation(
            project,
            source_adapter="client",
            physical_kind="folder",
            artifact_mode="full_evidence" if has_full else mode,
            path=folder,
            candidate_names=candidates,
            status=status,
            notes_code="CLIENT_FULL_FOLDER" if has_full else "CLIENT_FOLDER_PARTIAL",
        ))
    return observations


def section3_discover_api_observations(project: Path) -> list[dict]:
    observations: list[dict] = []
    api_root = project / "03_return_inbox" / "api"
    if api_root.exists():
        for folder in find_api_return_folders(project, "03_return_inbox/api"):
            data_id = api_return_data_id(project, folder)
            observations.append(section3_make_observation(
                project,
                source_adapter="api",
                physical_kind="folder",
                artifact_mode="full_evidence",
                path=folder,
                candidate_names=section3_candidate_names_for_path(folder, [data_id]),
                status="available",
                notes_code="API_FULL_EVIDENCE_FOLDER",
            ))
    for row in read_csv(mineru_api_results_path(project)):
        data_id = str(row.get("data_id") or Path(str(row.get("file_name", ""))).stem).strip()
        state = str(row.get("state") or "").strip()
        full_zip_url = str(row.get("full_zip_url") or "").strip()
        status, _shape, notes = section3_observation_status_from_api_state(state, full_zip_url)
        pseudo = project / "03_return_inbox" / "api" / str(row.get("api_batch_id") or "api_batch") / (data_id or "unknown")
        observations.append(section3_make_observation(
            project,
            source_adapter="api",
            physical_kind="api_result",
            artifact_mode="zip" if full_zip_url else "unknown",
            path=pseudo,
            candidate_names=[data_id, str(row.get("file_name", "")), str(row.get("api_batch_id", ""))],
            status=status,
            notes_code=notes,
            file_count=1 if full_zip_url else 0,
            total_bytes=0,
            api_state=state,
            api_batch_id=str(row.get("api_batch_id") or ""),
        ))
    return observations


def section3_discover_raw_observations(project: Path) -> list[dict]:
    root = project / "03_return_inbox" / "raw"
    if not root.exists():
        return []
    observations: list[dict] = []
    for path in sorted(root.rglob("*"), key=lambda p: natural_key(str(p))):
        if path.is_file():
            observations.append(section3_make_observation(
                project,
                source_adapter="unknown",
                physical_kind="file",
                artifact_mode=section3_artifact_mode_for_path(path),
                path=path,
                candidate_names=section3_candidate_names_for_path(path),
                status="quarantined",
                notes_code="RAW_ORPHAN",
            ))
    return observations


def section3_adapter_from_path(project: Path, path: Path, *, artifact_mode: str = "", physical_kind: str = "") -> str:
    """Infer the source adapter from broad location first, then content shape.

    Folder labels are compatibility hints only. Cross-folder discovery still
    classifies by content, so a client full folder dropped under incoming/ or web/
    is not lost.
    """
    group_id, _base, _suffix = section3_path_group_for(project, path)
    if group_id == "SRC_API":
        return "api"
    if group_id == "SRC_CLIENT":
        return "client"
    if group_id == "SRC_WEB":
        return "web"
    if group_id == "SRC_RAW":
        return "unknown"
    name = path.name
    if ".pdf-" in name.lower():
        return "client"
    if artifact_mode in {"markdown", "json"}:
        return "web"
    if artifact_mode == "full_evidence":
        return "api" if physical_kind == "zip" else "client"
    return "unknown"


def section3_zip_member_mode(member_name: str) -> str:
    name = str(member_name or "").replace("\\", "/")
    suffix = Path(name).suffix.lower()
    if suffix == ".md":
        return "markdown"
    if suffix == ".json":
        return "json"
    if suffix == ".pdf":
        return "pdf_debug"
    if suffix in IMAGE_EXTS:
        return "images"
    if suffix in {".html", ".htm"}:
        return "html"
    return "unknown"


def section3_should_skip_inbox_path(path: Path) -> bool:
    parts = {p.lower() for p in path.parts}
    name = path.name.lower()
    if "__pycache__" in parts:
        return True
    if name in {"_zip_extract_report.csv", "_mineru_api_meta.json"}:
        return True
    # original_return.zip is a checkpoint, not a fresh return observation.
    if name == "original_return.zip":
        return True
    return False


def section3_discover_api_result_observations(project: Path) -> list[dict]:
    observations: list[dict] = []
    for row in read_csv(mineru_api_results_path(project)):
        data_id = str(row.get("data_id") or Path(str(row.get("file_name", ""))).stem).strip()
        state = str(row.get("state") or "").strip()
        full_zip_url = str(row.get("full_zip_url") or "").strip()
        status, _shape, notes = section3_observation_status_from_api_state(state, full_zip_url)
        pseudo = project / "03_return_inbox" / "api" / str(row.get("api_batch_id") or "api_batch") / (data_id or "unknown")
        observations.append(section3_make_observation(
            project,
            source_adapter="api",
            physical_kind="api_result",
            artifact_mode="zip" if full_zip_url else "unknown",
            path=pseudo,
            candidate_names=[data_id, str(row.get("file_name", "")), str(row.get("api_batch_id", ""))],
            status=status,
            notes_code=notes,
            file_count=1 if full_zip_url else 0,
            total_bytes=0,
            api_state=state,
            api_batch_id=str(row.get("api_batch_id") or ""),
        ))
    return observations


def section3_discover_inbox_observations(project: Path) -> list[dict]:
    """Cross-folder Section 3 discovery under 03_return_inbox.

    The physical folder (web/client/api/incoming/raw) is only a broad path group.
    Content shape creates observations. Web ZIPs are transport wrappers; each
    inner Markdown/JSON member is observed individually.
    """
    root = project / "03_return_inbox"
    if not root.exists():
        return []
    observations: list[dict] = []

    full_roots: set[Path] = set()
    for full_md in sorted(root.rglob("full.md"), key=lambda p: natural_key(str(p))):
        if section3_should_skip_inbox_path(full_md):
            continue
        folder = full_md.parent.resolve()
        if folder in full_roots:
            continue
        full_roots.add(folder)
        mode = section3_folder_artifact_mode(folder)
        artifact_mode = "full_evidence" if mode in {"full_evidence", "markdown", "mixed"} else mode
        adapter = section3_adapter_from_path(project, folder, artifact_mode="full_evidence", physical_kind="folder")
        candidates = section3_candidate_names_for_path(folder, [
            section3_client_folder_upload_stem(folder.name),
            api_return_data_id(project, folder),
        ])
        observations.append(section3_make_observation(
            project,
            source_adapter=adapter,
            physical_kind="folder",
            artifact_mode="full_evidence",
            path=folder,
            candidate_names=candidates,
            status="available",
            notes_code="FULL_EVIDENCE_FOLDER_CONTENT_DETECTED",
        ))

    for path in sorted(root.rglob("*"), key=lambda p: natural_key(str(p))):
        if not path.is_file():
            continue
        if section3_should_skip_inbox_path(path):
            continue
        try:
            resolved = path.resolve()
        except Exception:
            resolved = path
        if path_is_inside_any(resolved, full_roots):
            continue

        if path.suffix.lower() == ".zip":
            info = inspect_zip_return_kind(path)
            detected = str(info.get("kind", "raw_zip"))
            if is_full_return_kind(detected):
                adapter = section3_adapter_from_path(project, path, artifact_mode="full_evidence", physical_kind="zip")
                observations.append(section3_make_observation(
                    project,
                    source_adapter=adapter,
                    physical_kind="zip",
                    artifact_mode="full_evidence",
                    path=path,
                    candidate_names=section3_candidate_names_for_path(path),
                    status="available",
                    notes_code="FULL_EVIDENCE_ZIP_CONTENT_DETECTED",
                    file_count=int(info.get("md_count") or 0) + int(info.get("json_count") or 0) + int(info.get("image_count") or 0) + int(info.get("pdf_count") or 0),
                    total_bytes=file_size_safely(path),
                ))
                continue
            if detected == "web_zip":
                try:
                    with zipfile.ZipFile(path, "r") as zf:
                        members = [m for m in zf.infolist() if not m.is_dir()]
                        for member in members:
                            mode = section3_zip_member_mode(member.filename)
                            if mode not in {"markdown", "json"}:
                                continue
                            candidates = section3_candidate_names_for_path(path, [member.filename, Path(member.filename).name, Path(member.filename).stem])
                            observations.append(section3_make_observation(
                                project,
                                source_adapter="web",
                                physical_kind="zip_member",
                                artifact_mode=mode,
                                path=path,
                                candidate_names=candidates,
                                status="available",
                                notes_code="WEB_ZIP_MEMBER_MD" if mode == "markdown" else "WEB_ZIP_MEMBER_JSON",
                                file_count=1,
                                total_bytes=int(getattr(member, "file_size", 0) or 0),
                            ))
                except Exception:
                    observations.append(section3_make_observation(
                        project,
                        source_adapter="unknown",
                        physical_kind="zip",
                        artifact_mode="zip",
                        path=path,
                        candidate_names=section3_candidate_names_for_path(path),
                        status="quarantined",
                        notes_code="BAD_ZIP",
                    ))
                continue

        mode = section3_artifact_mode_for_path(path)
        if mode not in {"markdown", "json"}:
            continue
        adapter = section3_adapter_from_path(project, path, artifact_mode=mode, physical_kind="file")
        observations.append(section3_make_observation(
            project,
            source_adapter=adapter,
            physical_kind="file",
            artifact_mode=mode,
            path=path,
            candidate_names=section3_candidate_names_for_path(path, [path.parent.name]),
            status="available",
            notes_code="WEB_MD_ONLY" if mode == "markdown" else "WEB_JSON_ONLY",
        ))

    return observations


def section3_discover_return_observations(project: Path) -> list[dict]:
    observations = section3_discover_inbox_observations(project) + section3_discover_api_result_observations(project)
    for idx, obs in enumerate(observations, start=1):
        obs["observation_id"] = f"OBS{idx:05d}"
    return observations


def section3_artifact_status(observations: list[dict], artifact_modes: set[str]) -> str:
    relevant = [o for o in observations if str(o.get("artifact_mode", "")) in artifact_modes]
    if not relevant:
        return "missing"
    if any(str(o.get("status", "")) in {"available", "adopted", "fetched"} for o in relevant):
        return "available"
    if any(str(o.get("status", "")) in {"partial", "missing_result_url"} for o in relevant):
        return "partial"
    if any(str(o.get("status", "")) == "failed" for o in relevant):
        return "failed"
    if any(str(o.get("status", "")) == "running" for o in relevant):
        return "running"
    return str(relevant[-1].get("status", "unknown")) or "unknown"


def section3_return_shape_for_observations(observations: list[dict]) -> str:
    modes = {str(o.get("artifact_mode", "")) for o in observations}
    statuses = {str(o.get("status", "")) for o in observations}
    if "full_evidence" in modes:
        return "full_evidence"
    if "markdown" in modes and "json" in modes:
        return "mixed_partial"
    if "markdown" in modes:
        return "markdown_only"
    if "json" in modes:
        return "json_only"
    if "zip" in modes and (statuses & {"available", "transport_only", "missing_result_url", "not_fetched"}):
        return "api_zip_ready"
    if statuses & {"failed"}:
        return "failed"
    if statuses & {"running"}:
        return "running"
    return "none"


def section3_normalized_status(project: Path, chunk_id: str) -> tuple[str, str, bool, bool]:
    paths = active_chunk_paths(project, chunk_id)
    md_exists = paths["markdown"].exists()
    manifest_exists = paths["evidence_manifest"].exists()
    chunk_exists = paths["chunk_dir"].exists()
    if md_exists and manifest_exists:
        return "normalized_with_evidence", "available", md_exists, manifest_exists
    if md_exists:
        return "normalized_markdown_only", "partial", md_exists, manifest_exists
    if chunk_exists:
        return "chunk_folder_without_markdown", "partial", md_exists, manifest_exists
    return "missing", "missing", md_exists, manifest_exists


def section3_attempt_count(project: Path, chunk_id: str) -> int:
    count = 0
    for row in read_csv(mineru_api_jobs_path(project)):
        if str(row.get("data_id") or "").strip() == chunk_id:
            count += 1
    for row in read_csv(mineru_api_results_path(project)):
        if str(row.get("data_id") or "").strip() == chunk_id:
            count += 1
    return count


def section3_selected_adapter(observations: list[dict]) -> str:
    priority = {"api": 0, "client": 1, "web": 2, "unknown": 9}
    available = [o for o in observations if str(o.get("status", "")) in {"available", "partial", "failed", "running", "missing_result_url"}]
    if not available:
        return "none"
    available.sort(key=lambda o: (priority.get(str(o.get("source_adapter", "")), 8), natural_key(str(o.get("artifact_mode", "")))))
    return str(available[0].get("source_adapter", "none")) or "none"


def section3_recommend_action(row: dict, observations: list[dict], normalized_status: str, return_shape: str, api_artifact: dict | None = None) -> tuple[str, str, str]:
    """Return a machine/debug action, reason, and retry status.

    UI must not present this as a direct recommendation. API transport/artifact
    problems are recovered by refetching the existing full_zip_url before any
    conversion re-submission is attempted.
    """
    project = Path(row.get("_project", "."))
    upload_pdf_status, _upload_pdf_suffix = section2_upload_pdf_status_for_manifest_row(project, row)

    if normalized_status.startswith("normalized_with_evidence") or normalized_status == "normalized_markdown_only":
        return "none", "none", "none"

    api_status = str((api_artifact or {}).get("artifact_status", "") or "")
    api_exception = str((api_artifact or {}).get("exception_code", "") or "")
    api_url_status = str((api_artifact or {}).get("api_result_url_status", "") or "")
    api_has_download_url = api_url_status == "available"

    if api_status in {"running"}:
        return "wait_for_api", api_exception or "API_RUNNING", "api_running"
    if api_status in {"missing_result_url"}:
        return "fetch_api_result", api_exception or "API_DONE_MISSING_FULL_ZIP_URL", "api_retry_available"
    if api_status in {"not_fetched", "transport_only"}:
        if api_has_download_url:
            return "api_refetch_artifact", api_exception or "API_ZIP_NOT_FETCHED_OR_NOT_EXTRACTED", "api_refetch_available"
        return "fetch_api_result", api_exception or "API_ZIP_NOT_FETCHED_OR_NOT_EXTRACTED", "api_retry_available"
    if api_status in {"failed", "partial"}:
        if api_has_download_url and api_exception.startswith("API_ZIP_"):
            return "api_refetch_artifact", api_exception or "API_ARTIFACT_INVALID_OR_PARTIAL", "api_refetch_available"
        return "api_retry_failed", api_exception or "API_ARTIFACT_INVALID_OR_PARTIAL", "api_retry_available" if upload_pdf_status == "available" else "blocked_missing_upload_pdf"
    if api_status == "ready_for_normalize":
        # A verified fetched API return is already present. It may still need
        # normalization/adoption, but it is not a reupload gap.
        return "none", "RETURN_AVAILABLE", "none"

    api_obs = [o for o in observations if o.get("source_adapter") == "api"]
    if any(o.get("status") == "missing_result_url" for o in api_obs):
        return "fetch_api_result", "API_DONE_MISSING_FULL_ZIP_URL", "api_retry_available"
    if any(o.get("status") == "failed" for o in api_obs):
        return "api_retry_failed", "API_FAILED", "api_retry_available" if upload_pdf_status == "available" else "blocked_missing_upload_pdf"
    if any(o.get("status") == "running" for o in api_obs):
        return "wait_for_api", "API_RUNNING", "api_running"

    # A usable non-API return is already present. It may still need normalization,
    # but it is not a reupload/API gap and should not enter the reupload queue.
    if return_shape in {"full_evidence", "markdown_only", "mixed_partial"}:
        return "none", "RETURN_AVAILABLE", "none"

    if return_shape == "json_only":
        return "wait_for_web_pair", "WEB_JSON_WITHOUT_MD", "manual_reupload_needed"

    if upload_pdf_status == "available":
        return "api_submit_missing", "MISSING_RETURN", "manual_or_api_upload_needed"
    return "restore_upload_queue_pdf", "MISSING_RETURN_AND_UPLOAD_PDF", "blocked_missing_upload_pdf"

def section3_build_return_status(project: Path) -> tuple[list[dict], list[dict], list[dict], list[dict], list[dict]]:
    meta = section3_report_meta()
    observations = section3_discover_return_observations(project)
    by_chunk: dict[str, list[dict]] = {}
    exceptions: list[dict] = []
    for obs in observations:
        status = str(obs.get("identity_match_status", ""))
        chunk_id = str(obs.get("resolved_chunk_id", "")).strip()
        if status == "matched" and chunk_id:
            by_chunk.setdefault(chunk_id, []).append(obs)
        elif status != "no_upload_scheme":
            exceptions.append({
                **meta,
                "exception_id": f"EXC{len(exceptions)+1:05d}",
                "project_id": project.name,
                "chunk_id": chunk_id,
                "phase": "return_discovery",
                "severity": "warning",
                "item_kind": str(obs.get("artifact_mode", "")),
                "location_group": str(obs.get("source_group", "")),
                "relative_path": str(obs.get("source_suffix", "")),
                "reason_code": "UNMATCHED_UPLOAD_SCHEME",
                "observed_value": str(obs.get("identity_hint", "")),
                "expected_value": "upload_manifest.csv row",
                "action_required": "inspect_unresolved_return",
                "status": "open",
            })

    coverage_rows: list[dict] = []
    object_rows: list[dict] = []
    queue_rows: list[dict] = []
    upload_rows = section3_upload_rows(project)
    api_artifact_rows = section3_api_artifact_audit_rows(project, upload_rows)
    api_artifact_by_chunk = section3_best_api_artifact_by_chunk(api_artifact_rows)
    for row in upload_rows:
        row = dict(row)
        row["_project"] = str(project)
        chunk_id = section3_upload_chunk_id(row)
        obs = by_chunk.get(chunk_id, [])
        return_shape = section3_return_shape_for_observations(obs)
        normalized_status, evidence_status, _md_exists, _manifest_exists = section3_normalized_status(project, chunk_id)
        markdown_status = "available" if normalized_status.startswith("normalized") else section3_artifact_status(obs, {"markdown", "full_evidence"})
        json_status = section3_artifact_status(obs, {"json", "full_evidence"})
        debug_pdf_status = section3_artifact_status(obs, {"pdf_debug", "full_evidence"})
        image_status = section3_artifact_status(obs, {"images", "full_evidence"})
        selected_adapter = section3_selected_adapter(obs)
        upload_pdf_status, upload_pdf_suffix = section2_upload_pdf_status_for_manifest_row(project, row)
        api_artifact = api_artifact_by_chunk.get(chunk_id, {})
        api_artifact_status = str(api_artifact.get("artifact_status", "") or "")
        api_zip_status = str(api_artifact.get("zip_status", "") or "")
        action, reason, retry_status = section3_recommend_action(row, obs, normalized_status, return_shape, api_artifact)
        api_exception = section3_api_artifact_exception_for_coverage(project, chunk_id, api_artifact, len(exceptions) + 1) if api_artifact else None
        if api_exception:
            exceptions.append(api_exception)

        if normalized_status.startswith("normalized"):
            current = "adopted_complete" if evidence_status == "available" else "adopted_partial"
        elif api_artifact_status == "ready_for_normalize":
            current = "return_available"
        elif api_artifact_status in {"not_fetched", "missing_result_url", "transport_only"}:
            current = "return_transport_only"
        elif api_artifact_status == "partial":
            current = "return_partial_api_artifact"
        elif api_artifact_status == "failed":
            current = "failed"
        elif api_artifact_status == "running":
            current = "running"
        elif return_shape == "none":
            current = "missing" if upload_pdf_status == "available" else "missing_return_and_upload_pdf"
        elif return_shape in {"failed", "running"}:
            current = return_shape
        elif return_shape == "json_only":
            current = "partial_json_only"
        elif return_shape == "api_zip_ready":
            current = "return_transport_only"
        else:
            current = "return_available"
        upload_scope_state = "ready_for_api_retry" if upload_pdf_status == "available" else "blocked_missing_upload_pdf"
        exception_count = sum(1 for e in exceptions if e.get("chunk_id") == chunk_id)
        coverage_rows.append({
            **meta,
            "chunk_id": chunk_id,
            "upload_index": row.get("upload_index", ""),
            "page_start": row.get("pdf_start", ""),
            "page_end": row.get("pdf_end", ""),
            "quality": row.get("quality", ""),
            "expected_pdf_suffix": section3_expected_pdf_suffix(row),
            "upload_pdf_status": upload_pdf_status,
            "upload_pdf_suffix": upload_pdf_suffix,
            "upload_scope_status": upload_scope_state,
            "current_return_status": current,
            "best_source_adapter": selected_adapter,
            "return_shape": return_shape,
            "markdown_status": markdown_status,
            "json_status": json_status,
            "debug_pdf_status": debug_pdf_status,
            "image_status": image_status,
            "normalized_status": normalized_status,
            "evidence_status": evidence_status,
            "api_task_status": api_artifact.get("api_task_status", ""),
            "api_result_url_status": api_artifact.get("api_result_url_status", ""),
            "api_zip_status": api_zip_status,
            "api_zip_size_bytes": api_artifact.get("zip_size_bytes", ""),
            "api_zip_member_count": api_artifact.get("zip_member_count", ""),
            "api_zip_required_files_status": api_artifact.get("required_files_status", ""),
            "api_zip_error_code": api_artifact.get("exception_code", ""),
            "retry_status": retry_status,
            "retry_reason_code": reason,
            "recommended_action": action,
            "exception_count": exception_count,
        })
        object_rows.append({
            **meta,
            "chunk_id": chunk_id,
            "upload_index": row.get("upload_index", ""),
            "source_adapters_seen": "|".join(sorted({str(o.get("source_adapter", "")) for o in obs if o.get("source_adapter")})),
            "selected_source_adapter": selected_adapter,
            "return_completeness": "complete" if current == "adopted_complete" else ("missing" if current == "missing" else "partial"),
            "return_shape": return_shape,
            "markdown_status": markdown_status,
            "json_status": json_status,
            "debug_pdf_status": debug_pdf_status,
            "image_status": image_status,
            "api_zip_status": api_zip_status,
            "api_zip_required_files_status": api_artifact.get("required_files_status", ""),
            "adoption_status": current,
            "retry_status": retry_status,
            "retry_reason_code": reason,
            "selected_observation_count": len(obs),
        })
        if action != "none":
            preferred = "api" if action.startswith("api") or action in {"fetch_api_result", "wait_for_api"} else ("web" if "web" in reason.lower() else "upload_queue")
            command = ""
            if action == "api_submit_missing":
                command = f"python book_pipeline.py mineru-api-run --project <PROJECT> --scope return-coverage-missing --chunks {chunk_id}"
            elif action == "api_retry_failed":
                command = f"python book_pipeline.py mineru-api-run --project <PROJECT> --scope return-coverage-missing --retry-failed --chunks {chunk_id}"
            elif action == "api_refetch_artifact":
                command = f"python book_pipeline.py mineru-api-fetch --project <PROJECT> --chunks {chunk_id} --overwrite --clear-degenerate"
            elif action == "fetch_api_result":
                command = f"python book_pipeline.py mineru-api-fetch --project <PROJECT> --chunks {chunk_id}"
            elif action == "restore_upload_queue_pdf":
                command = "Regenerate/restore Section 2 upload queue PDF for this chunk before API retry."
            queue_rows.append({
                **meta,
                "chunk_id": chunk_id,
                "upload_index": row.get("upload_index", ""),
                "page_start": row.get("pdf_start", ""),
                "page_end": row.get("pdf_end", ""),
                "quality": row.get("quality", ""),
                "upload_pdf_status": upload_pdf_status,
                "preferred_route": preferred,
                "reason_code": reason,
                "last_source_adapter": selected_adapter,
                "last_status": current,
                "attempt_count": section3_attempt_count(project, chunk_id),
                "recommended_command": command,
                "notes_code": action,
            })

    # Group observations without repeating full paths.
    grouped: dict[tuple, dict] = {}
    for obs in observations:
        key = (
            obs.get("source_group", ""),
            obs.get("source_adapter", ""),
            obs.get("artifact_mode", ""),
            obs.get("identity_match_status", ""),
            obs.get("status", ""),
            obs.get("notes_code", ""),
        )
        row = grouped.setdefault(key, {
            **meta,
            "return_group_id": "",
            "source_group": key[0],
            "source_adapter": key[1],
            "artifact_mode": key[2],
            "identity_match_status": key[3],
            "chunk_count": 0,
            "file_count": 0,
            "total_bytes": 0,
            "status": key[4],
            "notes_code": key[5],
            "_chunks": set(),
        })
        if obs.get("resolved_chunk_id"):
            row["_chunks"].add(obs.get("resolved_chunk_id"))
        row["file_count"] += int(obs.get("file_count") or 0)
        row["total_bytes"] += int(obs.get("total_bytes") or 0)
    return_group_rows: list[dict] = []
    for idx, (_key, row) in enumerate(sorted(grouped.items(), key=lambda kv: natural_key("|".join(map(str, kv[0])))), start=1):
        chunks = row.pop("_chunks", set())
        row["return_group_id"] = f"RG{idx:04d}"
        row["chunk_count"] = len({c for c in chunks if c})
        return_group_rows.append(row)

    return coverage_rows, queue_rows, return_group_rows, object_rows, exceptions, api_artifact_rows


def section3_write_return_status_reports(project: Path, source_command: str = "section3-return-status") -> dict:
    reports_dir = section3_reports_dir(project)
    coverage_rows, queue_rows, return_group_rows, object_rows, exceptions, api_artifact_rows = section3_build_return_status(project)
    coverage_path = reports_dir / "section3_upload_coverage.csv"
    queue_path = reports_dir / "section3_reupload_queue.csv"
    groups_path = reports_dir / "section3_return_groups.csv"
    objects_path = reports_dir / "section3_return_objects.csv"
    exceptions_path = reports_dir / "section3_exceptions.csv"
    api_audit_path = reports_dir / "section3_api_artifact_audit.csv"
    scope_path = reports_dir / "section3_upload_scope_summary.csv"

    upload_scope = {**section3_report_meta(), **section2_upload_scope_status(project, section3_upload_rows(project))}
    write_csv(scope_path, [upload_scope], SECTION3_UPLOAD_SCOPE_FIELDS)
    write_csv(coverage_path, coverage_rows, SECTION3_UPLOAD_COVERAGE_FIELDS)
    write_csv(queue_path, queue_rows, SECTION3_REUPLOAD_QUEUE_FIELDS)
    write_csv(groups_path, return_group_rows, SECTION3_RETURN_GROUP_FIELDS)
    write_csv(objects_path, object_rows, SECTION3_RETURN_OBJECT_FIELDS)
    write_csv(api_audit_path, api_artifact_rows, SECTION3_API_ARTIFACT_AUDIT_FIELDS)
    task_rows = section3_write_api_task_state_report(project)
    page_coverage_rows = section3_write_api_page_coverage_report(project, section3_upload_rows(project))
    recovery_rows = section3_write_api_recovery_classes_report(project, coverage_rows, page_coverage_rows)

    existing_exceptions = read_csv(exceptions_path)
    kept = [r for r in existing_exceptions if str(r.get("phase", "")) != "return_discovery"]
    write_csv(exceptions_path, kept + exceptions, SECTION3_EXCEPTION_FIELDS)
    section3_write_report_registry(project, [
        scope_path, coverage_path, queue_path, groups_path, objects_path, api_audit_path,
        section3_api_task_state_path(project), section3_api_page_coverage_path(project),
        section3_api_recovery_classes_path(project), exceptions_path,
    ], source_command)

    total = len(coverage_rows)
    attention_statuses = {
        "missing", "missing_return_and_upload_pdf", "partial_json_only",
        "failed", "running", "return_transport_only", "return_partial_api_artifact",
    }
    passed = sum(1 for r in coverage_rows if str(r.get("current_return_status", "")) not in attention_statuses)
    missing = sum(1 for r in coverage_rows if str(r.get("current_return_status", "")) in {"missing", "missing_return_and_upload_pdf"})
    missing_upload_pdf = sum(1 for r in coverage_rows if str(r.get("upload_pdf_status", "")) == "missing")
    partial = sum(1 for r in coverage_rows if str(r.get("current_return_status", "")).startswith("partial") or str(r.get("return_shape", "")) == "json_only")
    failed = sum(1 for r in coverage_rows if "failed" in str(r.get("current_return_status", "")).lower() or "FAILED" in str(r.get("retry_reason_code", "")))
    transport_only = sum(1 for r in coverage_rows if str(r.get("current_return_status", "")) == "return_transport_only")
    api_partial = sum(1 for r in coverage_rows if str(r.get("current_return_status", "")) == "return_partial_api_artifact")
    return {
        "total": total,
        "passed": passed,
        "missing": missing,
        "missing_upload_pdf": missing_upload_pdf,
        "partial": partial + api_partial,
        "failed": failed,
        "transport_only": transport_only,
        "queue": len(queue_rows),
        "scope_path": scope_path,
        "coverage_path": coverage_path,
        "queue_path": queue_path,
        "groups_path": groups_path,
        "objects_path": objects_path,
        "api_audit_path": api_audit_path,
        "api_task_state_path": section3_api_task_state_path(project),
        "api_page_coverage_path": section3_api_page_coverage_path(project),
        "api_recovery_classes_path": section3_api_recovery_classes_path(project),
        "exceptions_path": exceptions_path,
    }


def command_section3_return_status(args) -> None:
    project = project_path_from_args(args)
    summary = section3_write_return_status_reports(project, source_command="section3-return-status")
    print(
        "Section 3 upload coverage: "
        f"{summary['passed']}/{summary['total']} passed, "
        f"missing={summary['missing']}, partial={summary['partial']}, failed={summary['failed']}, "
        f"transport_only={summary.get('transport_only', 0)}, "
        f"missing_upload_pdfs={summary.get('missing_upload_pdf', 0)}, queue={summary['queue']}."
    )
    if summary["queue"]:
        print("Warning: missing/failed/partial return items exist. Inspect the coverage or reupload queue before assuming Section 3 is complete.")
    else:
        print("All expected upload chunks have passed Section 3 return coverage.")
    print(f"Upload scope: {summary['scope_path']}")
    print(f"Coverage: {summary['coverage_path']}")
    print(f"API artifact audit: {summary['api_audit_path']}")
    print(f"Reupload queue: {summary['queue_path']}")


def command_section3_reupload_queue(args) -> None:
    project = project_path_from_args(args)
    summary = section3_write_return_status_reports(project, source_command="section3-reupload-queue")
    rows = read_csv(summary["queue_path"])
    if not rows:
        print("No Section 3 reupload/retry actions currently recommended.")
    else:
        print(f"Section 3 reupload/retry queue has {len(rows)} row(s): {summary['queue_path']}")
        for row in rows[:20]:
            print(f"- {row.get('chunk_id')}: {row.get('notes_code')} ({row.get('reason_code')})")
        if len(rows) > 20:
            print(f"... {len(rows) - 20} more. Open the CSV for full details.")



def command_section3_lane_mediation_map(args) -> None:
    project = project_path_from_args(args)
    summary = section3_write_lane_mediation_map(
        project,
        lane=getattr(args, "lane", ""),
        include_postponed=not bool(getattr(args, "active_only", False)),
    )
    print(
        "Section 3 lane mediation map wrote "
        f"{summary['movement_row_count']} movement row(s), "
        f"{summary['form_row_count']} form row(s), and "
        f"{summary['service_row_count']} service row(s)."
    )
    print(f"Movements: {summary['movement_path']}")
    print(f"Forms: {summary['forms_path']}")
    print(f"Services: {summary['services_path']}")


def command_section3_api_recovery_preview(args) -> None:
    project = project_path_from_args(args)
    summary = section3_write_api_recovery_workflow_preview(
        project,
        profile=getattr(args, "profile", "prototype_safe"),
        profile_json=getattr(args, "profile_json", ""),
        lane=getattr(args, "lane", "api"),
        refresh_status=bool(getattr(args, "refresh_status", False)),
    )
    print(
        "Section 3 API recovery workflow preview wrote "
        f"{summary['row_count']} dry-run row(s) with profile {summary['profile']}."
    )
    print(f"Preview: {summary['preview_path']}")
    print(f"Summary: {summary['summary_path']}")
    if not summary["row_count"]:
        print("No coverage rows were found. Run section3-return-status first, or use --refresh-status.")


def command_section3_api_lane_practice(args) -> None:
    project = project_path_from_args(args)
    summary = section3_write_api_lane_practice(
        project,
        profile=getattr(args, "profile", "prototype_safe"),
        profile_json=getattr(args, "profile_json", ""),
        lane=getattr(args, "lane", "api"),
        refresh_preview=bool(getattr(args, "refresh_preview", False)),
        refresh_status=bool(getattr(args, "refresh_status", False)),
    )
    print(
        "Section 3 API lane practice wrote "
        f"{summary['row_count']} row(s): "
        f"{summary['rehearsal_count']} rehearsal, "
        f"{summary['debugging_count']} debugging."
    )
    if summary["refreshed_preview"]:
        print(f"Preview refreshed: {summary['preview_path']}")
    else:
        print(f"Preview source: {summary['preview_path']}")
    print(f"Practice: {summary['practice_path']}")
    print(f"Summary: {summary['summary_path']}")
    print(f"Debug questions: {summary['debug_path']}")
    if not summary["row_count"]:
        print("No preview rows were found. Run section3-api-recovery-preview first, or use --refresh-preview.")




def command_section3_return_stewardship(args) -> None:
    project = project_path_from_args(args)
    summary = section3_write_return_stewardship(
        project,
        refresh_status=bool(getattr(args, "refresh_status", False)),
        refresh_practice=bool(getattr(args, "refresh_practice", False)),
        refresh_preview=bool(getattr(args, "refresh_preview", False)),
        profile=getattr(args, "profile", "prototype_safe"),
        profile_json=getattr(args, "profile_json", ""),
        lane=getattr(args, "lane", "api"),
    )
    print(
        "Section 3 return stewardship wrote "
        f"{summary['row_count']} registered row(s), "
        f"{summary['patch_candidate_count']} patch corridor candidate(s), "
        f"{summary['manual_deposit_candidate_count']} manual deposit candidate(s), "
        f"{summary['external_orphan_deferred_count']} external orphan/adoption deferred row(s)."
    )
    print(f"Stewardship: {summary['stewardship_path']}")
    print(f"Registered coverage: {summary['registered_path']}")
    print(f"Patch corridor candidates: {summary['patch_path']}")
    print(f"Manual return deposits: {summary['manual_path']}")
    print(f"External orphan deferred: {summary['orphan_path']}")
    print(f"Summary: {summary['summary_path']}")
    if not summary["row_count"]:
        print("No registered coverage rows were found. Run section3-return-status first, or use --refresh-status.")
    if summary["patch_candidate_count"]:
        print("Patch corridor rows are candidate-only. No status/report/evidence mutation was performed.")



def command_section3_return_coverage_normalization_practice(args) -> None:
    project = project_path_from_args(args)
    summary = section3_write_return_coverage_normalization_practice(
        project,
        refresh_stewardship=bool(getattr(args, "refresh_stewardship", False)),
        refresh_status=bool(getattr(args, "refresh_status", False)),
        refresh_practice=bool(getattr(args, "refresh_practice", False)),
        refresh_preview=bool(getattr(args, "refresh_preview", False)),
        profile=getattr(args, "profile", "prototype_safe"),
        profile_json=getattr(args, "profile_json", ""),
        lane=getattr(args, "lane", "api"),
    )
    print(
        "Section 3 return coverage/normalization practice wrote "
        f"{summary['row_count']} row(s): "
        f"{summary['rehearsal_count']} rehearsal, "
        f"{summary['debugging_count']} debugging, "
        f"{summary['ready_normalization_count']} normalization-ready, "
        f"{summary['manual_candidate_count']} linked manual-deposit candidate(s)."
    )
    print(f"Practice: {summary['practice_path']}")
    print(f"Coverage proof: {summary['coverage_proof_path']}")
    print(f"Normalization practice: {summary['normalization_path']}")
    print(f"Debug questions: {summary['debug_path']}")
    print(f"Summary: {summary['summary_path']}")
    if not summary["row_count"]:
        print(
            "No return stewardship rows were found. Run section3-return-stewardship "
            "first, or use --refresh-stewardship."
        )
    if summary["debugging_count"]:
        print(
            "Debugging rows preserve contradictory or unclear proof. "
            "No route, deposit, patch, or normalization was applied."
        )




def command_section3_evidence_report_risk_register(args) -> None:
    project = project_path_from_args(args)
    summary = section3_write_evidence_report_risk_register(
        project,
        refresh_return_practice=bool(getattr(args, "refresh_return_practice", False)),
        refresh_stewardship=bool(getattr(args, "refresh_stewardship", False)),
        refresh_status=bool(getattr(args, "refresh_status", False)),
        refresh_practice=bool(getattr(args, "refresh_practice", False)),
        refresh_preview=bool(getattr(args, "refresh_preview", False)),
        profile=getattr(args, "profile", "prototype_safe"),
        profile_json=getattr(args, "profile_json", ""),
        lane=getattr(args, "lane", "api"),
    )
    print(
        "Section 3 evidence/report risk register wrote "
        f"{summary['evidence_row_count']} evidence row(s), "
        f"{summary['relationship_count']} evidence relationship(s), "
        f"{summary['report_row_count']} report-lineage row(s), "
        f"{summary['conflict_count']} report-conflict row(s), and "
        f"{summary['cleanup_candidate_count']} blocked cleanup-risk candidate(s)."
    )
    print(f"Evidence risk: {summary['evidence_path']}")
    print(f"Evidence relationships: {summary['relationships_path']}")
    print(f"Report lineage: {summary['lineage_path']}")
    print(f"Report conflicts: {summary['conflicts_path']}")
    print(f"Cleanup risk candidates: {summary['cleanup_path']}")
    print(f"Summary: {summary['summary_path']}")
    print(
        "Architecture.16 is classification-only. No evidence/report file was moved, "
        "deleted, archived, rewritten, staged, or applied."
    )


def command_section3_patch_staging_ledger(args) -> None:
    project = project_path_from_args(args)
    summary = section3_write_patch_staging_ledger(
        project,
        refresh_risk_register=bool(getattr(args, "refresh_risk_register", False)),
    )
    print(
        "Section 3 patch staging ledger contains "
        f"{summary['event_count']} append-only event(s) across "
        f"{summary['stage_count']} stage(s): "
        f"{summary['staged_count']} staged, "
        f"{summary['abandoned_count']} abandoned, "
        f"{summary['blocked_count']} blocked."
    )
    print(f"Durable event ledger: {summary['ledger_path']}")
    print(f"Staging register: {summary['register_path']}")
    print(f"Validation: {summary['validation_path']}")
    print(f"Re-entry preview: {summary['reentry_path']}")
    print(f"Summary: {summary['summary_path']}")
    print(
        "Architecture.17 stages intent only. No status, return artifact, evidence, "
        "historical report, API state, or token budget was changed."
    )


def command_section3_stewardship_transition_preview(args) -> None:
    project = project_path_from_args(args)
    summary = section3_write_stewardship_transition_preview(
        project,
        refresh_return_stewardship=bool(
            getattr(args, "refresh_return_stewardship", False)
        ),
        refresh_return_practice=bool(
            getattr(args, "refresh_return_practice", False)
        ),
        refresh_evidence_risk=bool(
            getattr(args, "refresh_evidence_risk", False)
        ),
        refresh_patch_staging=bool(
            getattr(args, "refresh_patch_staging", False)
        ),
    )
    print(
        "Section 3 stewardship transition preview wrote "
        f"{summary['proposal_count']} proposal(s): "
        f"{summary['cleanup_count']} cleanup-family and "
        f"{summary['registered_adoption_count']} registered-adoption-family; "
        f"{summary['debug_question_count']} debugging question(s)."
    )
    print(f"Preview: {summary['preview_path']}")
    print(f"Debug questions: {summary['debug_path']}")
    print(f"Summary: {summary['summary_path']}")
    if summary["refreshed_surfaces"]:
        print("Refreshed upstream: " + ", ".join(summary["refreshed_surfaces"]))
    print(
        "Architecture.18 previews distinct stewardship movements only. "
        "It does not stage, mutate, apply, clean, deposit, normalize, or adopt."
    )


def command_section3_patch_stage(args) -> None:
    project = project_path_from_args(args)
    summary = section3_stage_patch_intent(
        project,
        candidate_id=args.candidate_id,
        reason_code=args.reason_code,
        reason_note=getattr(args, "reason_note", ""),
        requested_by=getattr(args, "requested_by", "user_assistant"),
        target_field=getattr(args, "target_field", "current_return_status"),
        observed_value=getattr(args, "observed_value", ""),
        proposed_value=getattr(args, "proposed_value", ""),
        source_artifact=getattr(args, "source_artifact", ""),
        confirm_stage=bool(getattr(args, "confirm_stage", False)),
    )
    print(
        f"Staged {summary['patch_type']} as {summary['stage_id']} "
        f"({summary['stage_event_id']})."
    )
    print(f"Durable event ledger: {summary['ledger_path']}")
    print(f"Staging register: {summary['register_path']}")
    print(
        "Only the append-only intention ledger changed. The proposed patch was not applied."
    )


def command_section3_patch_abandon(args) -> None:
    project = project_path_from_args(args)
    summary = section3_abandon_patch_stage(
        project,
        stage_id=args.stage_id,
        reason_code=args.reason_code,
        reason_note=getattr(args, "reason_note", ""),
        requested_by=getattr(args, "requested_by", "user_assistant"),
        confirm_abandon=bool(getattr(args, "confirm_abandon", False)),
    )
    print(
        f"Appended abandonment event {summary['stage_event_id']} "
        f"for stage {summary['stage_id']}."
    )
    print(f"Durable event ledger: {summary['ledger_path']}")
    print(
        "The original staged event remains in history. No project-state patch was applied."
    )


def default_project_storage_layout() -> dict:
    return {
        "schema_version": "1",
        "roles": {
            "source_pdf_dir": "00_source_pdf",
            "plan_dir": "01_plan",
            "upload_queue_dir": "02_upload_queue",
            "return_inbox_dir": "03_return_inbox",
            "api_return_dir": "03_return_inbox/api",
            "client_return_dir": "03_return_inbox/client",
            "web_return_dir": "03_return_inbox/web",
            "raw_return_dir": "03_return_inbox/raw",
            "normalized_dir": "04_normalized_mineru",
            "assembled_dir": "06_assembled",
            "reports_dir": "07_reports",
            "provenance_reports_dir": "07_reports/provenance",
        },
        "chunk_layout": {
            "markdown_name": "{chunk_id}.md",
            "images_dir": "images",
            "evidence_dir": "evidence",
            "evidence_images_dir": "evidence/images",
            "evidence_json_dir": "evidence/json",
            "original_zip": "evidence/original_return.zip",
            "evidence_manifest": "evidence/evidence_manifest.json",
            "image_inventory": "evidence/image_evidence_inventory.csv",
            "debug_rename_map": "evidence/image_rename_map_debug.csv",
        },
    }


def project_storage_layout_path(project: Path) -> Path:
    return project / "01_plan" / "project_storage_layout.json"


def load_project_storage_layout(project: Path, *, create: bool = True) -> dict:
    path = project_storage_layout_path(project)
    base = default_project_storage_layout()
    if path.exists():
        loaded = read_json_safely(path, default={})
        if isinstance(loaded, dict):
            roles = {**base.get("roles", {}), **loaded.get("roles", {})}
            chunk_layout = {**base.get("chunk_layout", {}), **loaded.get("chunk_layout", {})}
            loaded["roles"] = roles
            loaded["chunk_layout"] = chunk_layout
            loaded.setdefault("schema_version", base["schema_version"])
            return loaded
    if create:
        write_json_safely(path, base)
    return base


def role_relative_path(project: Path, role: str, default: str = "") -> str:
    layout = load_project_storage_layout(project)
    value = str(layout.get("roles", {}).get(role, default)).strip() or default
    return value.replace("\\", "/")


def role_path(project: Path, role: str, default: str = "") -> Path:
    rel = role_relative_path(project, role, default)
    path = Path(rel)
    return path if path.is_absolute() else project / path


def chunk_layout_value(project: Path, key: str, default: str = "") -> str:
    layout = load_project_storage_layout(project)
    value = str(layout.get("chunk_layout", {}).get(key, default)).strip() or default
    return value.replace("\\", "/")


def active_chunk_paths(project: Path, chunk_id: str) -> dict[str, Path]:
    normalized_dir = role_path(project, "normalized_dir", "04_normalized_mineru")
    chunk_dir = normalized_dir / chunk_id
    md_name = chunk_layout_value(project, "markdown_name", "{chunk_id}.md").format(chunk_id=chunk_id)
    return {
        "chunk_dir": chunk_dir,
        "markdown": chunk_dir / md_name,
        "images_dir": chunk_dir / chunk_layout_value(project, "images_dir", "images"),
        "evidence_dir": chunk_dir / chunk_layout_value(project, "evidence_dir", "evidence"),
        "evidence_images_dir": chunk_dir / chunk_layout_value(project, "evidence_images_dir", "evidence/images"),
        "evidence_json_dir": chunk_dir / chunk_layout_value(project, "evidence_json_dir", "evidence/json"),
        "original_zip": chunk_dir / chunk_layout_value(project, "original_zip", "evidence/original_return.zip"),
        "evidence_manifest": chunk_dir / chunk_layout_value(project, "evidence_manifest", "evidence/evidence_manifest.json"),
        "image_inventory": chunk_dir / chunk_layout_value(project, "image_inventory", "evidence/image_evidence_inventory.csv"),
        "debug_rename_map": chunk_dir / chunk_layout_value(project, "debug_rename_map", "evidence/image_rename_map_debug.csv"),
    }


def command_storage_layout_init(args) -> None:
    project = project_path_from_args(args)
    path = project_storage_layout_path(project)
    if path.exists() and not getattr(args, "overwrite", False):
        print(f"Storage layout already exists: {path}")
        return
    write_json_safely(path, default_project_storage_layout())
    print(f"Wrote storage layout: {path}")


def command_storage_layout_status(args) -> None:
    project = project_path_from_args(args)
    layout = load_project_storage_layout(project)
    rows = []
    for role, rel in sorted(layout.get("roles", {}).items()):
        p = Path(str(rel))
        abs_path = p if p.is_absolute() else project / p
        rows.append({
            "role": role,
            "path": str(rel),
            "absolute_path": str(abs_path),
            "exists": "yes" if abs_path.exists() else "no",
            "notes": "",
        })
    out = role_path(project, "reports_dir", "07_reports") / "project_storage_layout_status.csv"
    write_csv(out, rows, PROJECT_STORAGE_LAYOUT_ROLE_FIELDS)
    print(f"Storage layout: {project_storage_layout_path(project)}")
    print(f"Status report: {out}")


# -----------------------------------------------------------------------------
# Chapter recognition / PDF inspection
# -----------------------------------------------------------------------------

def score_toc_page(text: str) -> int:
    lower = text.lower()
    score = 0
    if "contents" in lower or "table of contents" in lower:
        score += 5
    # Lines like "1.2 Something ........ 17"
    dotted = len(re.findall(r"\.{3,}\s*\d+\s*$", text, flags=re.MULTILINE))
    score += min(dotted, 10)
    # Lines like "Chapter 1 ... 7" or "1 Title 33"
    chapterish = len(re.findall(r"^\s*(chapter\s+\d+|\d{1,2}\s+[A-Z][^\n]{3,})[^\n]*\s+\d+\s*$", text, flags=re.MULTILINE | re.IGNORECASE))
    score += min(chapterish, 10)
    if lower.count("problems") >= 2:
        score += 2
    return score


def get_page_text(doc, page_index: int, max_chars: int | None = None) -> str:
    page = doc[page_index]
    try:
        text = page.get_text("text", sort=True)
    except TypeError:
        text = page.get_text("text")
    text = text.replace("\x00", "")
    if max_chars is not None:
        return text[:max_chars]
    return text


def outline_to_rows(toc: list[list]) -> list[dict]:
    rows = []
    for i, item in enumerate(toc, start=1):
        level = item[0] if len(item) > 0 else ""
        title = item[1] if len(item) > 1 else ""
        page = item[2] if len(item) > 2 else ""
        rows.append({"index": i, "level": level, "title": title, "pdf_page": page})
    return rows


def top_level_outline_to_chapter_plan(outline_rows: list[dict], page_count: int) -> list[dict]:
    top = []
    for r in outline_rows:
        try:
            level = int(r.get("level", ""))
            page = int(r.get("pdf_page", ""))
        except Exception:
            continue
        if level == 1 and 1 <= page <= page_count:
            top.append({"title": r.get("title", "").strip(), "page": page})
    if len(top) < 2:
        return []

    rows = []
    if top[0]["page"] > 1:
        rows.append({
            "unit_id": "front",
            "title": "Front matter",
            "pdf_start": 1,
            "pdf_end": top[0]["page"] - 1,
            "printed_start": "",
            "printed_end": "",
            "process_now": "yes",
            "quality": "moderate",
            "notes": "auto-added before first outline entry",
            "detection_source": "outline",
            "confidence": "high",
        })

    for idx, entry in enumerate(top, start=1):
        start = entry["page"]
        end = top[idx]["page"] - 1 if idx < len(top) else page_count
        title = entry["title"]
        unit_id = infer_unit_id(title, fallback_index=idx)
        rows.append({
            "unit_id": unit_id,
            "title": title,
            "pdf_start": start,
            "pdf_end": end,
            "printed_start": "",
            "printed_end": "",
            "process_now": "yes",
            "quality": "moderate",
            "notes": "from PDF outline; please review end page",
            "detection_source": "outline",
            "confidence": "high",
        })
    return rows


def infer_unit_id(title: str, fallback_index: int) -> str:
    t = title.strip()
    m = re.search(r"\bchapter\s+(\d{1,3})\b", t, flags=re.IGNORECASE)
    if m:
        return f"ch{int(m.group(1)):02d}"
    m = re.match(r"^\s*(\d{1,3})(?:\.|\s+)", t)
    if m:
        n = int(m.group(1))
        if 1 <= n <= 200:
            return f"ch{n:02d}"
    if "reference" in t.lower():
        return "references"
    if "index" in t.lower():
        return "index"
    return f"unit{fallback_index:02d}"


def heuristic_chapter_candidates(doc, max_pages: int | None = None) -> list[dict]:
    page_count = len(doc)
    n = min(page_count, max_pages or page_count)
    candidates = []
    chapter_regexes = [
        re.compile(r"^\s*Chapter\s+(\d{1,3}|[IVXLCDM]+)\b\s*(.*)$", re.IGNORECASE | re.MULTILINE),
        re.compile(r"^\s*(\d{1,3})\s+([A-Z][^\n]{4,120})$", re.MULTILINE),
    ]
    for page_index in range(n):
        text = get_page_text(doc, page_index, max_chars=2000)
        first_lines = "\n".join(text.splitlines()[:12])
        for rx in chapter_regexes:
            m = rx.search(first_lines)
            if m:
                raw = m.group(0).strip()
                if len(raw) > 160:
                    raw = raw[:160]
                # Avoid many false positives in table of contents pages.
                confidence = "medium"
                if page_index < 12 and score_toc_page(text) >= 5:
                    confidence = "low_toc_page"
                candidates.append({
                    "pdf_page": page_index + 1,
                    "detected_title": raw,
                    "confidence": confidence,
                    "first_text": first_lines.replace("\n", " / ")[:250],
                })
                break
    return candidates


def candidates_to_chapter_plan(candidates: list[dict], page_count: int) -> list[dict]:
    usable = []
    seen_pages = set()
    for c in candidates:
        if c.get("confidence") == "low_toc_page":
            continue
        try:
            p = int(c["pdf_page"])
        except Exception:
            continue
        if p in seen_pages:
            continue
        seen_pages.add(p)
        usable.append(c)
    usable.sort(key=lambda r: int(r["pdf_page"]))
    if not usable:
        return []

    rows = []
    if int(usable[0]["pdf_page"]) > 1:
        rows.append({
            "unit_id": "front",
            "title": "Front matter",
            "pdf_start": 1,
            "pdf_end": int(usable[0]["pdf_page"]) - 1,
            "printed_start": "",
            "printed_end": "",
            "process_now": "yes",
            "quality": "moderate",
            "notes": "auto-added before first detected chapter",
            "detection_source": "heuristic",
            "confidence": "medium",
        })

    for idx, c in enumerate(usable, start=1):
        start = int(c["pdf_page"])
        end = int(usable[idx]["pdf_page"]) - 1 if idx < len(usable) else page_count
        title = c.get("detected_title", f"Unit {idx}")
        rows.append({
            "unit_id": infer_unit_id(title, idx),
            "title": title,
            "pdf_start": start,
            "pdf_end": end,
            "printed_start": "",
            "printed_end": "",
            "process_now": "yes",
            "quality": "moderate",
            "notes": "heuristic detection; please review carefully",
            "detection_source": "heuristic",
            "confidence": c.get("confidence", "medium"),
        })
    return rows


def render_page_preview(doc, page_num_1based: int, out_path: Path, zoom: float = 0.75) -> None:
    pymupdf = import_pymupdf()
    page = doc[page_num_1based - 1]
    mat = pymupdf.Matrix(zoom, zoom)
    pix = page.get_pixmap(matrix=mat, alpha=False)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    pix.save(str(out_path))


def make_chapter_review_html(project: Path, pdf_name: str, page_count: int, outline_rows: list[dict], toc_rows: list[dict], candidate_rows: list[dict], plan_rows: list[dict], rendered_pages: list[int]) -> None:
    path = project / "05_review" / "chapter_review.html"

    def table(rows: list[dict], cols: list[str], limit: int | None = None) -> str:
        use_rows = rows[:limit] if limit else rows
        if not use_rows:
            return "<p><em>No rows.</em></p>"
        out = ["<table>", "<thead><tr>" + "".join(f"<th>{html.escape(c)}</th>" for c in cols) + "</tr></thead><tbody>"]
        for r in use_rows:
            out.append("<tr>" + "".join(f"<td>{html.escape(str(r.get(c, '')))}</td>" for c in cols) + "</tr>")
        out.append("</tbody></table>")
        return "\n".join(out)

    preview_html = []
    for p in rendered_pages:
        rel = f"page_previews/page_{p:04d}.png"
        preview_html.append(f"<h3>Page {p}</h3><img class='preview' src='{rel}' alt='page {p}'>")

    body = f"""
<!doctype html>
<html>
<head>
<meta charset="utf-8">
<title>Chapter Review</title>
<style>
body {{ font-family: Arial, sans-serif; max-width: 1200px; margin: 24px auto; line-height: 1.45; }}
table {{ border-collapse: collapse; width: 100%; margin: 12px 0 24px; }}
th, td {{ border: 1px solid #ddd; padding: 6px; vertical-align: top; }}
th {{ background: #f3f3f3; }}
code {{ background: #f5f5f5; padding: 2px 4px; }}
.preview {{ max-width: 900px; border: 1px solid #ccc; margin-bottom: 24px; }}
.warning {{ background: #fff8dd; padding: 12px; border: 1px solid #e6d58a; }}
</style>
</head>
<body>
<h1>Chapter Review</h1>
<p><strong>PDF:</strong> {html.escape(pdf_name)}<br><strong>Physical pages:</strong> {page_count}</p>
<div class="warning">
<p><strong>Your correction file is:</strong> <code>01_plan/chapter_plan.csv</code></p>
<p>Edit that CSV if the detected chapter boundaries are wrong. The HTML is only a review page; the CSV is the control object.</p>
</div>
<h2>Suggested chapter plan</h2>
{table(plan_rows, ['unit_id','title','pdf_start','pdf_end','process_now','quality','detection_source','confidence','notes'])}
<h2>PDF outline/bookmarks detected by PyMuPDF</h2>
{table(outline_rows, ['index','level','title','pdf_page'], limit=200)}
<h2>Possible printed table-of-contents pages</h2>
{table(toc_rows, ['pdf_page','score','text_preview'])}
<h2>Heuristic chapter-start candidates</h2>
{table(candidate_rows, ['pdf_page','detected_title','confidence','first_text'])}
<h2>Rendered page previews</h2>
{''.join(preview_html) if preview_html else '<p><em>No page previews rendered. Re-run inspect with --render-review-pages if needed.</em></p>'}
</body>
</html>
"""
    write_text_safely(path, body)


def command_inspect(args) -> None:
    pymupdf = import_pymupdf()
    project = project_path_from_args(args)
    pdf_path = get_source_pdf(project, args.pdf)
    doc = pymupdf.open(str(pdf_path))
    page_count = len(doc)

    outline = doc.get_toc(simple=True)
    outline_rows = outline_to_rows(outline)
    write_csv(project / "01_plan" / "pdf_outline.csv", outline_rows, ["index", "level", "title", "pdf_page"])

    info = [
        f"source_pdf: {rel_to_project(project, pdf_path)}",
        f"physical_page_count: {page_count}",
        f"outline_entries: {len(outline_rows)}",
        "",
    ]
    write_text_safely(project / "01_plan" / "pdf_info.txt", "\n".join(info))

    first_n = min(page_count, args.first_pages)
    toc_rows = []
    toc_text_parts = [f"# Possible TOC / front-matter text\n\nPDF: `{pdf_path.name}`\n"]
    for i in range(first_n):
        text = get_page_text(doc, i)
        score = score_toc_page(text)
        if score >= args.toc_score_threshold:
            toc_rows.append({
                "pdf_page": i + 1,
                "score": score,
                "text_preview": " / ".join(text.splitlines()[:8])[:300],
            })
            toc_text_parts.append(f"\n\n## Physical PDF page {i+1} (TOC score {score})\n\n```text\n{text[:5000]}\n```\n")
    write_csv(project / "01_plan" / "possible_toc_pages.csv", toc_rows, ["pdf_page", "score", "text_preview"])
    write_text_safely(project / "01_plan" / "toc_pages_text.md", "\n".join(toc_text_parts))

    candidates = heuristic_chapter_candidates(doc)
    write_csv(project / "01_plan" / "chapter_candidates.csv", candidates, ["pdf_page", "detected_title", "confidence", "first_text"])

    plan_rows = top_level_outline_to_chapter_plan(outline_rows, page_count)
    if not plan_rows:
        plan_rows = candidates_to_chapter_plan(candidates, page_count)
    if not plan_rows:
        # Minimal fallback: whole book as one unit.
        plan_rows = [{
            "unit_id": "whole_book",
            "title": pdf_path.stem,
            "pdf_start": 1,
            "pdf_end": page_count,
            "printed_start": "",
            "printed_end": "",
            "process_now": "yes",
            "quality": "moderate",
            "notes": "fallback; no outline or chapter candidates detected",
            "detection_source": "fallback",
            "confidence": "low",
        }]

    fields = ["unit_id", "title", "pdf_start", "pdf_end", "printed_start", "printed_end", "process_now", "quality", "notes", "detection_source", "confidence"]
    write_csv(project / "01_plan" / "chapter_plan_suggested.csv", plan_rows, fields)
    chapter_plan = project / "01_plan" / "chapter_plan.csv"
    if not chapter_plan.exists() or args.overwrite_chapter_plan:
        write_csv(chapter_plan, plan_rows, fields)

    rendered_pages: list[int] = []
    if args.render_review_pages:
        pages = set()
        for r in toc_rows:
            pages.add(int(r["pdf_page"]))
        for r in plan_rows:
            try:
                pages.add(int(r["pdf_start"]))
            except Exception:
                pass
        for p in sorted(pages):
            if 1 <= p <= page_count:
                out = project / "05_review" / "page_previews" / f"page_{p:04d}.png"
                render_page_preview(doc, p, out)
                rendered_pages.append(p)

    make_chapter_review_html(project, pdf_path.name, page_count, outline_rows, toc_rows, candidates, plan_rows, rendered_pages)

    print(f"Inspected PDF: {pdf_path.name}")
    print(f"Physical pages: {page_count}")
    print(f"Outline entries: {len(outline_rows)}")
    print(f"Suggested chapter plan: {project / '01_plan' / 'chapter_plan.csv'}")
    print(f"Review page: {project / '05_review' / 'chapter_review.html'}")

# -----------------------------------------------------------------------------
# Project init
# -----------------------------------------------------------------------------

def command_init(args) -> None:
    project = Path(args.project).resolve()
    ensure_project_structure(project)

    pdf_dest = ""
    original_pdf_name = ""
    source_pdf_for_readme = ""
    if args.pdf:
        src = Path(args.pdf).resolve()
        if not src.exists():
            raise SystemExit(f"PDF not found: {src}")
        original_pdf_name = src.name
        target = project / "00_source_pdf" / "source.pdf"
        source_pdf_for_readme = target.name
        if target.exists() and not args.overwrite:
            print(f"Safe source PDF already exists, not copying: {target}")
        else:
            copy_file_safely(src, target, overwrite=True)
        pdf_dest = rel_to_project(project, target)

    book_id = sanitize_name(args.book_id or args.short_name or (Path(args.pdf).stem if args.pdf else project.name)).lower()
    project_id = sanitize_name(args.project_id or book_id).lower()
    short_name = sanitize_name(args.short_name or book_id).lower()
    display_title = args.display_title or (Path(args.pdf).stem if args.pdf else short_name)
    manifest_data = update_manifest_fields(project, {
        "schema_version": "2",
        "project_id": project_id,
        "book_id": book_id,
        "short_name": short_name,
        "display_title": display_title,
        "source_pdf": pdf_dest,
        "original_pdf_name": original_pdf_name,
    }, overwrite=args.overwrite)
    manifest = project / "01_plan" / "book_manifest.yaml"

    if args.workspace:
        workspace = Path(args.workspace).expanduser().resolve()
        workspace.mkdir(parents=True, exist_ok=True)
        upsert_project_registry(workspace, project_registry_row(
            project=project,
            workspace=workspace,
            project_id=manifest_data.get("project_id", project_id),
            short_name=manifest_data.get("short_name", short_name),
            display_title=manifest_data.get("display_title", display_title),
            status="active",
            last_stage="init",
            notes="created_or_updated_by_init",
        ))

    readme = project / "README_PIPELINE.md"
    if not readme.exists() or args.overwrite:
        write_text_safely(readme, f"""# {book_id} conversion project

Start here:

```powershell
python book_pipeline.py inspect --project . --render-review-pages
```

Then edit:

```text
01_plan/chapter_plan.csv
```

Then create the manual upload queue:

```powershell
python book_pipeline.py make-upload-queue --project .
```

After MinerU returns files, put them into one of:

```text
03_return_inbox/client/
03_return_inbox/web/
```

Then normalize, audit, and assemble.
""")

    # Copy this script into the project root for convenience if it is not already there.
    here = Path(__file__).resolve()
    target_script = project / "book_pipeline.py"
    if here != target_script and (not target_script.exists() or args.overwrite):
        shutil.copy2(here, target_script)

    print(f"Project initialized: {project}")
    print(f"Manifest: {manifest}")
    if pdf_dest:
        print(f"Copied/registered PDF: {pdf_dest}")

# -----------------------------------------------------------------------------
# Upload queue / splitting
# -----------------------------------------------------------------------------

def quality_max_pages(quality: str, args, manifest: dict[str, str]) -> int:
    q = (quality or manifest.get("default_quality") or args.quality_default or "moderate").strip().lower()
    if q == "noisy":
        return int(args.noisy_pages or manifest.get("noisy_max_pages") or 20)
    if q == "pristine":
        return int(args.pristine_pages or manifest.get("pristine_max_pages") or 200)
    return int(args.moderate_pages or manifest.get("moderate_max_pages") or 40)


def split_ranges(start: int, end: int, max_pages: int) -> list[tuple[int, int]]:
    ranges = []
    cur = start
    while cur <= end:
        r_end = min(end, cur + max_pages - 1)
        ranges.append((cur, r_end))
        cur = r_end + 1
    return ranges


def split_pdf_range(doc, start_1based: int, end_1based: int, out_pdf: Path) -> None:
    pymupdf = import_pymupdf()
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    new_doc = pymupdf.open()
    new_doc.insert_pdf(doc, from_page=start_1based - 1, to_page=end_1based - 1)
    new_doc.save(str(out_pdf))
    new_doc.close()


def command_make_upload_queue(args) -> None:
    pymupdf = import_pymupdf()
    project = project_path_from_args(args)
    manifest = parse_simple_manifest(project)
    pdf_path = get_source_pdf(project, args.pdf)
    doc = pymupdf.open(str(pdf_path))
    page_count = len(doc)

    chapter_plan_path = project / "01_plan" / "chapter_plan.csv"
    rows = read_csv(chapter_plan_path)
    if not rows:
        raise SystemExit(f"No chapter plan found. Run inspect first or create: {chapter_plan_path}")

    upload_dir = project / "02_upload_queue"
    if upload_dir.exists() and args.overwrite:
        shutil.rmtree(upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)

    batch_size = int(args.batch_size or manifest.get("batch_size") or 20)
    upload_rows: list[dict] = []
    deferred_rows: list[dict] = []
    upload_index = 1

    for row in rows:
        unit_id = sanitize_name(row.get("unit_id") or row.get("chapter") or f"unit{upload_index:02d}")
        title = row.get("title", "")
        try:
            start = int(row.get("pdf_start", ""))
            end = int(row.get("pdf_end", ""))
        except Exception:
            deferred_rows.append({**row, "defer_reason": "invalid page range"})
            continue
        if start < 1 or end > page_count or start > end:
            deferred_rows.append({**row, "defer_reason": f"page range outside PDF page count {page_count}"})
            continue
        if not boolish(row.get("process_now"), default=True):
            deferred_rows.append({**row, "defer_reason": row.get("notes", "marked process_now=no")})
            continue

        quality = (row.get("quality") or manifest.get("default_quality") or args.quality_default or "moderate").strip().lower()
        max_pages = quality_max_pages(quality, args, manifest)
        ranges = split_ranges(start, end, max_pages)

        for part_num, (a, b) in enumerate(ranges, start=1):
            batch_id = f"batch_{((upload_index - 1) // batch_size) + 1:03d}"
            batch_folder = upload_dir / batch_id
            batch_folder.mkdir(parents=True, exist_ok=True)
            part_suffix = f"_part{part_num:02d}" if len(ranges) > 1 else ""
            chunk_id = f"{unit_id}{part_suffix}"
            expected_stem = f"{upload_index:03d}__{chunk_id}__p{a:04d}-p{b:04d}__{quality}"
            pdf_name = expected_stem + ".pdf"
            out_pdf = batch_folder / pdf_name
            split_pdf_range(doc, a, b, out_pdf)
            upload_rows.append({
                "upload_index": f"{upload_index:03d}",
                "batch_id": batch_id,
                "chunk_id": expected_stem,
                "unit_id": unit_id,
                "title": title,
                "pdf_start": a,
                "pdf_end": b,
                "page_count": b - a + 1,
                "quality": quality,
                "expected_pdf_name": pdf_name,
                "process_status": "queued",
                "upload_method": manifest.get("upload_method_default", "manual"),
                "api_task_id": "",
                "api_state": "",
                "api_error": "",
                "return_path": "",
                "normalized_path": "",
            })
            upload_index += 1

    fields = ["upload_index", "batch_id", "chunk_id", "unit_id", "title", "pdf_start", "pdf_end", "page_count", "quality", "expected_pdf_name", "process_status", "upload_method", "api_task_id", "api_state", "api_error", "return_path", "normalized_path"]
    write_csv(project / "01_plan" / "upload_manifest.csv", upload_rows, fields)

    deferred_md = ["# Deferred scope\n", "These units were not included in the current upload queue.\n"]
    if deferred_rows:
        deferred_md.append("| unit_id | title | pdf_start | pdf_end | reason |\n|---|---|---:|---:|---|\n")
        for r in deferred_rows:
            deferred_md.append(f"| {r.get('unit_id','')} | {r.get('title','')} | {r.get('pdf_start','')} | {r.get('pdf_end','')} | {r.get('defer_reason', r.get('notes','deferred'))} |\n")
    else:
        deferred_md.append("No deferred units in this pass.\n")
    write_text_safely(project / "08_deferred_scope" / "deferred_chapters.md", "".join(deferred_md))

    print(f"Created {len(upload_rows)} upload PDF chunk(s).")
    print(f"Upload queue: {upload_dir}")
    print(f"Upload manifest: {project / '01_plan' / 'upload_manifest.csv'}")
    if deferred_rows:
        print(f"Deferred units: {len(deferred_rows)}. See 08_deferred_scope/deferred_chapters.md")

# -----------------------------------------------------------------------------
# Image reference helpers
# -----------------------------------------------------------------------------

def strip_url_noise(ref: str) -> str:
    ref = ref.strip().strip("<>").strip()
    parsed = urlparse(ref)
    if parsed.scheme in ("http", "https"):
        return ref
    return unquote(parsed.path)


def ref_local_search_path(ref: str) -> str:
    """Return the filesystem-like part of a Markdown image ref.

    Remote URLs are volatile download handles, but their path basename often
    matches an already-downloaded image stored beside the Markdown file. This
    helper lets local asset lookup try that basename before attempting a fresh
    network download.
    """
    ref = str(ref).strip().strip("<>").strip()
    parsed = urlparse(ref)
    if parsed.scheme in ("http", "https"):
        return unquote(parsed.path or "").replace("\\", "/").lstrip("/")
    return unquote(parsed.path or ref).replace("\\", "/").lstrip("./")


def paths_are_same_file(a: Path, b: Path) -> bool:
    try:
        return a.exists() and b.exists() and os.path.samefile(a, b)
    except Exception:
        try:
            return a.resolve() == b.resolve()
        except Exception:
            return str(a) == str(b)


def path_is_inside(path: Path, root: Path) -> bool:
    return core_path_is_inside(path, root)


def is_remote_url(ref: str) -> bool:
    return urlparse(ref.strip()).scheme in ("http", "https")


def stable_ref_hash(ref: str, n: int = 12) -> str:
    return hashlib.sha1(str(ref).encode("utf-8", errors="replace")).hexdigest()[:n]


def source_ref_kind(ref: str) -> str:
    return "remote_url" if is_remote_url(ref) else "local_path"


def redact_source_ref(ref: str, max_len: int = 120) -> str:
    """Return report-safe provenance without preserving volatile URL tokens.

    Remote image URLs can be signed/temporary. We keep scheme/netloc/path for
    debugging but drop query/fragment. The full reference is still used in
    memory for downloading/rewriting during the current run.
    """
    ref = str(ref).strip()
    if is_remote_url(ref):
        parsed = urlparse(ref)
        clean = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
    else:
        clean = strip_url_noise(ref).replace("\\", "/")
    if len(clean) > max_len:
        keep = max_len - 15
        clean = clean[:keep].rstrip("/") + "..." + stable_ref_hash(ref, 10)
    return clean


def web_asset_row(clean_name: str, source_file: Path, ref: str, local_path: Path | str, status: str) -> dict:
    return {
        "clean_name": clean_name,
        "source_file": str(source_file),
        "source_ref_kind": source_ref_kind(ref),
        "source_ref_redacted": redact_source_ref(ref),
        "source_ref_hash": stable_ref_hash(ref),
        "local_path": str(local_path),
        "status": status,
        # Backward-compatible report column used by old views. It is redacted.
        "url": redact_source_ref(ref),
    }


def web_failed_row(clean_name: str, source_file: Path, ref: str, error: str) -> dict:
    return {
        "clean_name": clean_name,
        "source_file": str(source_file),
        "source_ref_kind": source_ref_kind(ref),
        "source_ref_redacted": redact_source_ref(ref),
        "source_ref_hash": stable_ref_hash(ref),
        "error": error,
        # Backward-compatible report column used by old views. It is redacted.
        "url": redact_source_ref(ref),
    }


def find_image_refs(md: str) -> list[str]:
    refs: list[str] = []
    # Markdown image syntax is messy in practice. MinerU/web exports often use
    # simple ![](path), but downloaded local assets can include spaces. This
    # parser accepts both ![](images/a.png) and ![](<images/a b.png>), while
    # still tolerating the optional Markdown title after the path.
    md_img = re.compile(r"!\[[^\]]*]\(\s*(?:<([^>]+)>|([^\)\n]+?))(?:\s+['\"][^'\"]*['\"])?\s*\)")
    for match in md_img.finditer(md):
        ref = (match.group(1) or match.group(2) or "").strip().strip("<>").strip()
        if ref:
            refs.append(ref)
    html_img = re.compile(r"<img\b[^>]*\bsrc\s*=\s*['\"]([^'\"]+)['\"][^>]*>", re.IGNORECASE)
    for match in html_img.finditer(md):
        refs.append(match.group(1).strip())
    seen = set()
    ordered = []
    for ref in refs:
        if ref not in seen:
            ordered.append(ref)
            seen.add(ref)
    return ordered


def all_image_files(folder: Path) -> list[Path]:
    return [p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in IMAGE_EXTS]


def locate_local_asset(ref: str, base_dir: Path, image_files: list[Path]) -> Path | None:
    """Locate an already-existing local image for a Markdown image ref.

    Important: remote URL refs are not automatically downloaded here. We first
    strip the URL down to its path/basename and look for a matching local image
    beside the Markdown file, especially under images/. Only the caller decides
    whether a missing remote ref should be downloaded.
    """
    clean_ref = ref_local_search_path(ref)
    if not clean_ref:
        return None
    parts = [p for p in clean_ref.split("/") if p not in {"", ".", ".."}]
    candidates: list[Path] = []
    if parts:
        candidates.append(base_dir / Path(*parts))
    basename = Path(clean_ref).name
    if basename:
        candidates.append(base_dir / "images" / basename)

    for exact in candidates:
        if exact.exists() and exact.is_file():
            return exact

    if not basename:
        return None
    matches = [p for p in image_files if p.name == basename]
    if len(matches) == 1:
        return matches[0]
    if not matches:
        lower = basename.lower()
        matches = [p for p in image_files if p.name.lower() == lower]
        if len(matches) == 1:
            return matches[0]
    return None


def rewrite_links(md: str, mapping: dict[str, str]) -> str:
    for old, new in mapping.items():
        md = md.replace(old, new)
    return md


# -----------------------------------------------------------------------------
# Compact MinerU client image names in-place
# -----------------------------------------------------------------------------

def short_hash(text: str, n: int = 8) -> str:
    return hashlib.sha1(str(text).encode("utf-8", errors="replace")).hexdigest()[:n]


def compact_book_tag(project: Path, n: int = 12) -> str:
    raw = sanitize_name(project.name).lower()
    raw = re.sub(r"[^a-z0-9]+", "", raw)
    return (raw[:n] or "book")


def infer_client_chunk_tag(parent: Path) -> str:
    name = parent.name
    m = re.match(r"^(\d{1,4})", name)
    if m:
        return f"c{int(m.group(1)):03d}"
    return f"c{short_hash(name, 4)}"


def is_compact_direct_image_name(name: str) -> bool:
    return re.match(r"^\d{4}_[a-z0-9]{3,20}_(?:c\d{3}|c[a-f0-9]{4})(?:_[a-f0-9]{4})?\.[A-Za-z0-9]+$", name) is not None


def referenced_image_names_from_markdown(md_path: Path) -> set[str]:
    if not md_path.exists():
        return set()
    md = read_text_safely(md_path)
    names: set[str] = set()
    for ref in find_image_refs(md):
        if is_remote_url(ref):
            continue
        clean = strip_url_noise(ref).replace("\\", "/")
        base = Path(clean).name
        if base:
            names.add(base)
    return names


def list_image_names_inside(images_dir: Path) -> list[str]:
    try:
        return sorted([p.name for p in images_dir.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS], key=natural_key)
    except FileNotFoundError:
        return []


def image_metrics_from_file(path: Path) -> tuple[str, str, str, str]:
    """Return width, height, aspect_ratio, bytes as strings."""
    try:
        size_bytes = path.stat().st_size
    except Exception:
        size_bytes = ""
    w, h = get_image_size(path)
    aspect = ""
    try:
        if w != "" and h != "" and int(h) != 0:
            aspect = f"{int(w) / int(h):.3f}"
    except Exception:
        aspect = ""
    return str(w), str(h), str(aspect), str(size_bytes)


def artifact_reason_from_metrics(width: str, height: str, aspect: str, size_bytes: str, aspect_threshold: float, max_bytes: int) -> str:
    reasons = []
    try:
        ar = float(aspect)
        if ar >= aspect_threshold:
            reasons.append(f"very_flat_horizontal>={aspect_threshold:g}")
        if ar > 0 and ar <= (1.0 / aspect_threshold):
            reasons.append(f"very_flat_vertical<=1/{aspect_threshold:g}")
    except Exception:
        pass
    try:
        if int(size_bytes) <= int(max_bytes):
            reasons.append(f"small_file<={int(max_bytes)}B")
    except Exception:
        pass
    return ";".join(reasons)


def make_short_image_name(counter: int, book_tag: str, chunk_tag: str, suffix: str, used: set[str]) -> str:
    suffix = suffix.lower() if suffix else ".img"
    base = f"{counter:04d}_{book_tag}_{chunk_tag}{suffix}"
    if base not in used:
        used.add(base)
        return base
    salt = 1
    while True:
        cand = f"{counter:04d}_{book_tag}_{chunk_tag}_{salt:02d}{suffix}"
        if cand not in used:
            used.add(cand)
            return cand
        salt += 1


def replace_refs_in_text(text: str, mapping: dict[str, str]) -> str:
    # Replace longer strings first so "images/old" is handled before bare basename.
    for old, new in sorted(mapping.items(), key=lambda kv: len(kv[0]), reverse=True):
        old_base = Path(old.replace("\\", "/")).name
        new_base = Path(new.replace("\\", "/")).name
        variants = {
            old: new,
            old.replace("\\", "/"): new.replace("\\", "/"),
            f"images/{old_base}": f"images/{new_base}",
            f"images\\{old_base}": f"images\\{new_base}",
            old_base: new_base,
        }
        for src, dst in sorted(variants.items(), key=lambda kv: len(kv[0]), reverse=True):
            if src:
                text = text.replace(src, dst)
    return text


def replace_refs_literal(text: str, mapping: dict[str, str]) -> str:
    """Replace exact refs while preserving the supplied target path."""
    for old, new in sorted(mapping.items(), key=lambda kv: len(kv[0]), reverse=True):
        if old:
            text = text.replace(old, new)
            text = text.replace(old.replace("\\", "/"), new.replace("\\", "/"))
    return text


def backup_once(path: Path, suffix: str) -> None:
    if not path.exists():
        return
    backup = path.with_name(path.name + suffix)
    if not backup.exists():
        try:
            shutil.copy2(path, backup)
        except Exception:
            pass


def compact_one_client_return_images_in_place(parent: Path, project: Path, *, artifact_aspect_ratio: float = 8.0, artifact_max_bytes: int = 4096, operation: str = "copy-delete", compact_scope: str = "referenced", keep_original_images: bool = False, dry_run: bool = False) -> tuple[list[dict], dict]:
    """Compact image names directly inside one MinerU client return folder.

    The default scope is Markdown-referenced images only. Extra MinerU debris remains untouched.
    operation="copy-delete" is slower but safer on Windows long paths than rename.
    """
    images_dir = parent / "images"
    full_md = parent / "full.md"
    rows: list[dict] = []
    summary = {"parent_dir": str(parent), "images_dir": str(images_dir), "status": "", "renamed": 0, "skipped": 0, "errors": 0}
    if not images_dir.exists() or not images_dir.is_dir():
        summary["status"] = "skipped_no_images"
        return rows, summary
    names = list_image_names_inside(images_dir)
    if not names:
        summary["status"] = "skipped_no_image_files"
        return rows, summary
    referenced = referenced_image_names_from_markdown(full_md)
    if compact_scope == "referenced" and not referenced:
        summary["status"] = "skipped_no_markdown_image_refs"
        return rows, summary

    book_tag = compact_book_tag(project)
    chunk_tag = infer_client_chunk_tag(parent)
    used = set(names)
    mapping: dict[str, str] = {}
    counter = 1

    for name in names:
        src = images_dir / name
        referenced_by_md = name in referenced
        if compact_scope == "referenced" and not referenced_by_md:
            w, h, ar, b = image_metrics_from_file(src)
            reason = artifact_reason_from_metrics(w, h, ar, b, artifact_aspect_ratio, artifact_max_bytes)
            rows.append({
                "parent_dir": str(parent), "images_dir": str(images_dir), "old_name": name, "new_name": "", "status": "skipped_unreferenced", "operation": operation, "referenced_by_md": "no", "width": w, "height": h, "aspect_ratio": ar, "file_size_bytes": b, "artifact_candidate": "yes" if reason else "", "artifact_reason": reason, "note": "not referenced by full.md",
            })
            summary["skipped"] += 1
            continue
        if is_compact_direct_image_name(name):
            w, h, ar, b = image_metrics_from_file(src)
            reason = artifact_reason_from_metrics(w, h, ar, b, artifact_aspect_ratio, artifact_max_bytes)
            rows.append({
                "parent_dir": str(parent), "images_dir": str(images_dir), "old_name": name, "new_name": name, "status": "skipped_already_compact", "operation": operation, "referenced_by_md": "yes" if referenced_by_md else "no", "width": w, "height": h, "aspect_ratio": ar, "file_size_bytes": b, "artifact_candidate": "yes" if reason else "", "artifact_reason": reason, "note": "",
            })
            summary["skipped"] += 1
            counter += 1
            continue
        new_name = make_short_image_name(counter, book_tag, chunk_tag, src.suffix.lower(), used)
        counter += 1
        w, h, ar, b = image_metrics_from_file(src)
        reason = artifact_reason_from_metrics(w, h, ar, b, artifact_aspect_ratio, artifact_max_bytes)
        status = "planned" if dry_run else "ok"
        note = ""
        if not dry_run:
            try:
                dst = images_dir / new_name
                if operation == "rename":
                    src.replace(dst)
                else:
                    # copy-delete is robust against rename temp-name path failures. It also allows keeping originals.
                    dst.write_bytes(src.read_bytes())
                    if not keep_original_images:
                        try:
                            src.unlink()
                        except Exception as e:
                            note = f"copied_but_unlink_failed:{repr(e)}"
                mapping[name] = new_name
                mapping[f"images/{name}"] = f"images/{new_name}"
            except Exception as e:
                status = "error"
                note = repr(e)
                summary["errors"] += 1
        else:
            mapping[name] = new_name
            mapping[f"images/{name}"] = f"images/{new_name}"
        if status in {"ok", "planned"}:
            summary["renamed"] += 1
        rows.append({
            "parent_dir": str(parent), "images_dir": str(images_dir), "old_name": name, "new_name": new_name, "status": status, "operation": operation, "referenced_by_md": "yes" if referenced_by_md else "no", "width": w, "height": h, "aspect_ratio": ar, "file_size_bytes": b, "artifact_candidate": "yes" if reason else "", "artifact_reason": reason, "note": note,
        })

    if mapping and not dry_run:
        text_files = [full_md] + sorted([p for p in parent.glob("*.json") if p.is_file()], key=lambda p: p.name.lower())
        for tf in text_files:
            if not tf.exists():
                continue
            try:
                original = read_text_safely(tf)
                new_text = replace_refs_in_text(original, mapping)
                if new_text != original:
                    if tf.suffix.lower() != ".json":
                        backup_once(tf, ".bak_before_image_compact")
                    write_text_safely(tf, new_text)
            except Exception as e:
                rows.append({
                    "parent_dir": str(parent), "images_dir": str(images_dir), "old_name": "", "new_name": "", "status": "rewrite_error", "operation": operation, "referenced_by_md": "", "width": "", "height": "", "aspect_ratio": "", "file_size_bytes": "", "artifact_candidate": "", "artifact_reason": "", "note": f"{tf.name}: {repr(e)}",
                })
                summary["errors"] += 1
        try:
            write_csv(parent / "_direct_image_rename_map.csv", [r for r in rows if r.get("new_name")], ["parent_dir", "images_dir", "old_name", "new_name", "status", "operation", "referenced_by_md", "width", "height", "aspect_ratio", "file_size_bytes", "artifact_candidate", "artifact_reason", "note"])
        except Exception:
            pass
    summary["status"] = "ok" if summary["errors"] == 0 else "partial_error"
    return rows, summary


def write_client_compact_review_html(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    parts = ["<!doctype html><meta charset='utf-8'><title>Client Image Compact Review</title>",
             "<style>body{font-family:Arial;margin:24px}table{border-collapse:collapse;width:100%;font-size:13px}td,th{border:1px solid #ddd;padding:5px;vertical-align:top}.artifact{background:#fff2cc}.error{background:#ffd8d8}.ok{background:#e8ffe8}</style>",
             "<h1>Client Image Compact Review</h1>",
             "<p>Produced by <code>compact-client-images</code>. Artifact flags are diagnostic only. Use the normal image audit later as a second check.</p>",
             "<table><tr><th>status</th><th>referenced</th><th>old</th><th>new</th><th>size</th><th>artifact</th><th>note</th><th>folder</th></tr>"]
    for r in rows:
        cls = "error" if "error" in str(r.get("status", "")) else ("artifact" if r.get("artifact_candidate") == "yes" else "ok")
        size = f"{html.escape(str(r.get('width','')))}×{html.escape(str(r.get('height','')))} / {html.escape(str(r.get('file_size_bytes','')))}B"
        parts.append(f"<tr class='{cls}'><td>{html.escape(str(r.get('status','')))}</td><td>{html.escape(str(r.get('referenced_by_md','')))}</td><td>{html.escape(str(r.get('old_name','')))}</td><td>{html.escape(str(r.get('new_name','')))}</td><td>{size}</td><td>{html.escape(str(r.get('artifact_reason','')))}</td><td>{html.escape(str(r.get('note','')))}</td><td>{html.escape(str(r.get('parent_dir','')))}</td></tr>")
    parts.append("</table>")
    write_text_safely(path, "\n".join(parts))


def command_compact_client_images(args) -> None:
    project = project_path_from_args(args)
    base = project / getattr(args, "in_dir", "03_return_inbox/client")
    folders = find_return_folders(base) if base.exists() else []
    rows: list[dict] = []
    summaries: list[dict] = []
    for folder in folders:
        rs, sm = compact_one_client_return_images_in_place(
            folder,
            project,
            artifact_aspect_ratio=float(getattr(args, "artifact_aspect_ratio", 8.0)),
            artifact_max_bytes=int(getattr(args, "artifact_max_bytes", 4096)),
            operation=getattr(args, "operation", "copy-delete"),
            compact_scope=getattr(args, "compact_scope", "referenced"),
            keep_original_images=bool(getattr(args, "keep_original_images", False)),
            dry_run=bool(getattr(args, "dry_run", False)),
        )
        rows.extend(rs)
        summaries.append(sm)
    fields = ["parent_dir", "images_dir", "old_name", "new_name", "status", "operation", "referenced_by_md", "width", "height", "aspect_ratio", "file_size_bytes", "artifact_candidate", "artifact_reason", "note"]
    write_csv(project / "07_reports" / "client_image_inplace_compact_report.csv", rows, fields)
    write_csv(project / "07_reports" / "client_image_inplace_compact_summary.csv", summaries, ["parent_dir", "images_dir", "status", "renamed", "skipped", "errors"])
    write_client_compact_review_html(project / "05_review" / "client_image_compact_review.html", rows)
    print(f"Client image compact scanned {len(folders)} folder(s). Rows: {len(rows)}. Renamed/planned: {sum(int(s.get('renamed') or 0) for s in summaries)}. Errors: {sum(int(s.get('errors') or 0) for s in summaries)}")

# -----------------------------------------------------------------------------
# Normalize client returns
# -----------------------------------------------------------------------------

def find_return_folders(in_dir: Path) -> list[Path]:
    return sorted(set(p.parent for p in in_dir.rglob("full.md") if p.is_file()), key=lambda x: str(x).lower())


def output_client_image_name(found: Path, counter: int, book_tag: str, chunk_tag: str, used: set[str]) -> tuple[str, str]:
    """Return a safe final image filename for 04_normalized_mineru.

    The client in-place compactor may already have produced a compact name in
    03_return_inbox/client.  In that case, preserve the compact name when copying
    to 04.  Otherwise create a compact output name here so normalize-client is
    safe even when pre-compaction was skipped or failed.
    """
    src_name = found.name
    suffix = found.suffix.lower()
    if is_compact_direct_image_name(src_name) and src_name not in used:
        used.add(src_name)
        return src_name, "preserved_compact"
    new_name = make_short_image_name(counter, book_tag, chunk_tag, suffix, used)
    if is_compact_direct_image_name(src_name):
        return new_name, "preserved_compact_collision_renamed"
    return new_name, "compacted_on_copy"


def normalize_one_client_folder(src_folder: Path, out_dir: Path, overwrite: bool, copy_original_return: bool = False) -> tuple[dict, list[dict], list[dict], list[dict]]:
    full_md = src_folder / "full.md"
    clean_name = shorten_name(src_folder.name)
    chunk_dir = out_dir / clean_name
    active_img_dir = chunk_dir / "images"
    original_return_dir = chunk_dir / "original_return"
    clean_md_path = chunk_dir / f"{clean_name}.md"

    if chunk_dir.exists() and not overwrite:
        return {
            "source_folder": str(src_folder),
            "clean_name": clean_name,
            "output_folder": str(chunk_dir),
            "status": "skipped_exists",
            "referenced_images": "",
            "active_images_copied": "",
            "preserved_compact_images": "",
            "compacted_on_copy_images": "",
            "missing_images": "",
            "unused_images": "",
        }, [], [], []
    if chunk_dir.exists() and overwrite:
        shutil.rmtree(chunk_dir)

    chunk_dir.mkdir(parents=True, exist_ok=True)
    active_img_dir.mkdir(parents=True, exist_ok=True)
    md = read_text_safely(full_md)
    refs = find_image_refs(md)
    image_files = all_image_files(src_folder)

    mapping: dict[str, str] = {}
    source_to_new: dict[Path, str] = {}
    asset_rows: list[dict] = []
    missing_rows: list[dict] = []
    counter = 1
    used_output_names: set[str] = set()
    book_tag = compact_book_tag(out_dir.parent)
    chunk_tag = infer_client_chunk_tag(src_folder)

    for ref in refs:
        if is_remote_url(ref):
            missing_rows.append({"clean_name": clean_name, "source_folder": str(src_folder), "problem": "remote_url_in_client_md", "reference": ref})
            continue
        found = locate_local_asset(ref, src_folder, image_files)
        if found is None:
            missing_rows.append({"clean_name": clean_name, "source_folder": str(src_folder), "problem": "missing_image", "reference": ref})
            continue
        if found in source_to_new:
            mapping[ref] = source_to_new[found]
            asset_rows.append({
                "clean_name": clean_name,
                "source_folder": str(src_folder),
                "old_ref": ref,
                "source_image": str(found),
                "final_ref": source_to_new[found],
                "final_image": str(active_img_dir / Path(source_to_new[found]).name),
                "status": "reused_existing_mapping",
                "note": "same source image was referenced more than once",
            })
            continue

        new_img_name, naming_status = output_client_image_name(found, counter, book_tag, chunk_tag, used_output_names)
        counter += 1
        new_rel = f"images/{new_img_name}"
        dest = active_img_dir / new_img_name
        copy_note = ""
        try:
            copy_file_safely(found, dest, overwrite=True)
        except Exception as e:
            copy_note = repr(e)
            missing_rows.append({"clean_name": clean_name, "source_folder": str(src_folder), "problem": "copy_failed", "reference": ref})
            asset_rows.append({
                "clean_name": clean_name,
                "source_folder": str(src_folder),
                "old_ref": ref,
                "source_image": str(found),
                "final_ref": new_rel,
                "final_image": str(dest),
                "status": "copy_failed",
                "note": copy_note,
            })
            continue

        mapping[ref] = new_rel
        source_to_new[found] = new_rel
        asset_rows.append({
            "clean_name": clean_name,
            "source_folder": str(src_folder),
            "old_ref": ref,
            "source_image": str(found),
            "final_ref": new_rel,
            "final_image": str(dest),
            "status": naming_status,
            "note": copy_note,
        })

    rewritten = rewrite_links(md, mapping)
    write_text_safely(clean_md_path, rewritten)
    if copy_original_return:
        if original_return_dir.exists():
            shutil.rmtree(original_return_dir)
        shutil.copytree(src_folder, original_return_dir)

    active_sources = set(source_to_new.keys())
    unused_rows = [{"clean_name": clean_name, "source_folder": str(src_folder), "unused_image": str(img)} for img in image_files if img not in active_sources]
    preserved = sum(1 for r in asset_rows if str(r.get("status", "")).startswith("preserved_compact"))
    compacted = sum(1 for r in asset_rows if r.get("status") == "compacted_on_copy")
    status = {
        "source_folder": str(src_folder),
        "clean_name": clean_name,
        "output_folder": str(chunk_dir),
        "status": "ok",
        "referenced_images": len(refs),
        "active_images_copied": len(active_sources),
        "preserved_compact_images": preserved,
        "compacted_on_copy_images": compacted,
        "missing_images": len(missing_rows),
        "unused_images": len(unused_rows),
    }
    return status, missing_rows, unused_rows, asset_rows


def command_normalize_client(args) -> None:
    project = project_path_from_args(args)
    in_dir = project / args.in_dir
    out_dir = project / args.out_dir
    reports_dir = project / args.reports_dir
    folders = find_return_folders(in_dir)
    if not folders:
        raise SystemExit(f"No folders containing full.md found under: {in_dir}")
    if not bool(getattr(args, "no_compact_in_place", False)):
        compact_rows: list[dict] = []
        compact_summaries: list[dict] = []
        for folder in folders:
            rs, sm = compact_one_client_return_images_in_place(
                folder,
                project,
                artifact_aspect_ratio=float(getattr(args, "artifact_aspect_ratio", 8.0)),
                artifact_max_bytes=int(getattr(args, "artifact_max_bytes", 4096)),
                operation=getattr(args, "operation", "copy-delete"),
                compact_scope=getattr(args, "compact_scope", "referenced"),
                keep_original_images=bool(getattr(args, "keep_original_images", False)),
                dry_run=False,
            )
            compact_rows.extend(rs)
            compact_summaries.append(sm)
        write_csv(project / "07_reports" / "client_image_inplace_compact_report.csv", compact_rows, ["parent_dir", "images_dir", "old_name", "new_name", "status", "operation", "referenced_by_md", "width", "height", "aspect_ratio", "file_size_bytes", "artifact_candidate", "artifact_reason", "note"])
        write_csv(project / "07_reports" / "client_image_inplace_compact_summary.csv", compact_summaries, ["parent_dir", "images_dir", "status", "renamed", "skipped", "errors"])
        write_client_compact_review_html(project / "05_review" / "client_image_compact_review.html", compact_rows)
    status_rows, missing_rows, unused_rows, asset_rows = [], [], [], []
    for folder in folders:
        status, missing, unused, assets = normalize_one_client_folder(folder, out_dir, args.overwrite, copy_original_return=bool(getattr(args, "copy_original_return", False)))
        status_rows.append(status)
        missing_rows.extend(missing)
        unused_rows.extend(unused)
        asset_rows.extend(assets)
    write_csv(reports_dir / "client_normalize_report.csv", status_rows, ["source_folder", "clean_name", "output_folder", "status", "referenced_images", "active_images_copied", "preserved_compact_images", "compacted_on_copy_images", "missing_images", "unused_images"])
    write_csv(reports_dir / "client_asset_map.csv", asset_rows, ["clean_name", "source_folder", "old_ref", "source_image", "final_ref", "final_image", "status", "note"])
    write_csv(reports_dir / "client_missing_images.csv", missing_rows, ["clean_name", "source_folder", "problem", "reference"])
    write_csv(reports_dir / "client_unused_images.csv", unused_rows, ["clean_name", "source_folder", "unused_image"])
    record_return_identity_from_normalized_client(project, status_rows)
    section3_write_return_status_reports(project, source_command="normalize-client")
    print(f"Normalized {len(status_rows)} client return folder(s). Asset rows: {len(asset_rows)}.")


# -----------------------------------------------------------------------------
# Client return storage cleanup
# -----------------------------------------------------------------------------

def path_identity_key(path: Path) -> str:
    try:
        return str(path.resolve())
    except Exception:
        return str(path)


def client_return_referenced_image_paths(folder: Path) -> set[str]:
    full_md = folder / "full.md"
    if not full_md.exists():
        return set()
    md = read_text_safely(full_md)
    image_files = all_image_files(folder)
    referenced: set[str] = set()
    for ref in find_image_refs(md):
        if is_remote_url(ref):
            continue
        found = locate_local_asset(ref, folder, image_files)
        if found is not None:
            referenced.add(path_identity_key(found))
    return referenced


def client_return_cleanup_candidates(
    folder: Path,
    *,
    remove_pdf_json: bool = False,
    prune_unreferenced_images: bool = True,
) -> list[dict]:
    rows: list[dict] = []
    if not (folder / "full.md").exists():
        return rows

    def add_candidate(path: Path, category: str, referenced_by_md: str, note: str) -> None:
        try:
            size = path.stat().st_size
        except Exception:
            size = 0
        try:
            rel = str(path.relative_to(folder))
        except Exception:
            rel = path.name
        rows.append({
            "source_folder": str(folder),
            "path": str(path),
            "rel_path": rel,
            "category": category,
            "referenced_by_md": referenced_by_md,
            "size_bytes": size,
            "action": "delete",
            "status": "candidate",
            "note": note,
        })

    if remove_pdf_json:
        for path in sorted(folder.rglob("*"), key=lambda p: natural_key(str(p.relative_to(folder)) if p.is_relative_to(folder) else str(p))):
            if not path.is_file():
                continue
            suffix = path.suffix.lower()
            if suffix == ".pdf":
                add_candidate(path, "evidence_pdf", "no", "Evidence PDF is useful for debugging; delete only if --remove-pdf-json was explicitly requested.")
            elif suffix == ".json":
                add_candidate(path, "evidence_json", "no", "Structured JSON is useful for debugging/secondary processing; delete only if --remove-pdf-json was explicitly requested.")

    if prune_unreferenced_images:
        referenced = client_return_referenced_image_paths(folder)
        for image in sorted(all_image_files(folder), key=lambda p: natural_key(str(p.relative_to(folder)) if p.is_relative_to(folder) else str(p))):
            if path_identity_key(image) not in referenced:
                add_candidate(image, "unreferenced_image", "no", "Image file is not referenced by full.md.")

    # De-duplicate when an image also has a .json-like extension in odd exports.
    seen: set[str] = set()
    deduped: list[dict] = []
    for row in rows:
        key = str(row.get("path", ""))
        if key in seen:
            continue
        seen.add(key)
        deduped.append(row)
    return deduped


def cleanup_client_return_storage(
    project: Path,
    *,
    in_dir: str = "03_return_inbox/client",
    reports_dir: str = "07_reports",
    apply: bool = False,
    remove_pdf_json: bool = False,
    prune_unreferenced_images: bool = True,
) -> tuple[list[dict], list[dict]]:
    base = project / in_dir
    folders = find_return_folders(base) if base.exists() else []
    rows: list[dict] = []
    for folder in folders:
        candidates = client_return_cleanup_candidates(
            folder,
            remove_pdf_json=remove_pdf_json,
            prune_unreferenced_images=prune_unreferenced_images,
        )
        for row in candidates:
            path = Path(str(row.get("path", "")))
            row = dict(row)
            if apply:
                try:
                    if path.exists() and path.is_file():
                        path.unlink()
                    row["status"] = "deleted"
                    row["action"] = "deleted"
                except Exception as e:
                    row["status"] = "error"
                    row["action"] = "delete_failed"
                    row["note"] = (str(row.get("note", "")) + f" | unlink failed: {repr(e)}").strip()
            else:
                row["status"] = "would_delete"
                row["action"] = "dry_run"
            rows.append(row)

    summary_by_folder: dict[str, dict] = {}
    for row in rows:
        folder = str(row.get("source_folder", ""))
        item = summary_by_folder.setdefault(folder, {
            "source_folder": folder,
            "candidate_files": 0,
            "candidate_bytes": 0,
            "deleted_files": 0,
            "deleted_bytes": 0,
            "error_files": 0,
            "mode": "apply" if apply else "dry_run",
        })
        size = int(row.get("size_bytes") or 0)
        item["candidate_files"] = int(item["candidate_files"]) + 1
        item["candidate_bytes"] = int(item["candidate_bytes"]) + size
        if row.get("status") == "deleted":
            item["deleted_files"] = int(item["deleted_files"]) + 1
            item["deleted_bytes"] = int(item["deleted_bytes"]) + size
        elif row.get("status") == "error":
            item["error_files"] = int(item["error_files"]) + 1
    summaries = list(summary_by_folder.values())

    report_base = project / reports_dir
    write_csv(report_base / "client_return_storage_cleanup_report.csv", rows, CLIENT_RETURN_STORAGE_FIELDS)
    write_csv(report_base / "client_return_storage_cleanup_summary.csv", summaries, ["source_folder", "candidate_files", "candidate_bytes", "deleted_files", "deleted_bytes", "error_files", "mode"])
    return rows, summaries


def command_cleanup_client_returns(args) -> None:
    project = project_path_from_args(args)
    rows, summaries = cleanup_client_return_storage(
        project,
        in_dir=getattr(args, "in_dir", "03_return_inbox/client"),
        reports_dir=getattr(args, "reports_dir", "07_reports"),
        apply=bool(getattr(args, "apply", False)),
        remove_pdf_json=bool(getattr(args, "remove_pdf_json", False)) and not bool(getattr(args, "keep_pdf_json", False)),
        prune_unreferenced_images=not bool(getattr(args, "keep_unreferenced_images", False)),
    )
    candidate_bytes = sum(int(r.get("size_bytes") or 0) for r in rows)
    deleted_bytes = sum(int(r.get("size_bytes") or 0) for r in rows if r.get("status") == "deleted")
    mode = "APPLY" if bool(getattr(args, "apply", False)) else "DRY RUN"
    print(f"{mode}: client return cleanup scanned {len(summaries)} folder(s), {len(rows)} candidate file(s), {candidate_bytes} reclaimable byte(s).")
    if bool(getattr(args, "apply", False)):
        print(f"Deleted {deleted_bytes} byte(s).")
    print(f"Report: {project / getattr(args, 'reports_dir', '07_reports') / 'client_return_storage_cleanup_report.csv'}")


def dir_size_summary(path: Path) -> tuple[int, int]:
    count = 0
    total = 0
    if not path.exists():
        return count, total
    for item in path.rglob("*"):
        if not item.is_file():
            continue
        count += 1
        try:
            total += item.stat().st_size
        except Exception:
            pass
    return count, total


def command_audit_storage(args) -> None:
    project = project_path_from_args(args)
    rows: list[dict] = []
    top_level = ["00_source_pdf", "01_plan", "02_upload_queue", "03_return_inbox", "04_normalized_mineru", "04_marked_md", "05_review", "06_assembled", "07_reports", "08_deferred_scope", "99_import_buffer"]
    for rel in top_level:
        path = project / rel
        count, total = dir_size_summary(path)
        rows.append({"rel_path": rel, "exists": "yes" if path.exists() else "no", "file_count": count, "total_bytes": total})
    write_csv(project / "07_reports" / "storage_audit_summary.csv", rows, STORAGE_AUDIT_FIELDS)
    cleanup_client_return_storage(
        project,
        in_dir=getattr(args, "client_in_dir", "03_return_inbox/client"),
        reports_dir="07_reports",
        apply=False,
        remove_pdf_json=False,
        prune_unreferenced_images=True,
    )
    print(f"Wrote storage audit summary: {project / '07_reports' / 'storage_audit_summary.csv'}")
    print(f"Wrote client cleanup dry-run: {project / '07_reports' / 'client_return_storage_cleanup_report.csv'}")


# -----------------------------------------------------------------------------
# Existing-project evidence layout migration / duplicate cleanup
# -----------------------------------------------------------------------------

def file_size_safely(path: Path) -> int:
    try:
        return int(path.stat().st_size)
    except Exception:
        return 0


def evidence_backup_original_candidate(path: Path) -> Path | None:
    name = path.name
    m = re.match(r"^(?P<base>.+\.json)(?:\.bak(?:[_\-.].*)?|\.bak_before.*)$", name, flags=re.IGNORECASE)
    if m:
        return path.with_name(m.group("base"))
    if ".json.bak" in name.lower():
        prefix = name[: name.lower().find(".json.bak") + len(".json")]
        return path.with_name(prefix)
    if name.lower().endswith(".bak_before_image_compact") and ".json" in name.lower():
        prefix = name[: name.lower().find(".json") + len(".json")]
        return path.with_name(prefix)
    if name.lower().endswith(".bak_before_direct_image_rename") and ".json" in name.lower():
        prefix = name[: name.lower().find(".json") + len(".json")]
        return path.with_name(prefix)
    return None


def is_json_backup_file(path: Path) -> bool:
    if not path.is_file():
        return False
    return evidence_backup_original_candidate(path) is not None


def is_probable_json_file(path: Path) -> bool:
    """Return True for .json files and MinerU JSON evidence whose extension was lost."""
    if not path.is_file() or is_json_backup_file(path):
        return False
    suffix = path.suffix.lower()
    if suffix == ".json":
        return True
    if suffix in IMAGE_EXTS or suffix in {".pdf", ".md", ".html", ".htm", ".csv", ".zip"}:
        return False
    try:
        with path.open("rb") as f:
            prefix = f.read(4096)
    except Exception:
        return False
    if b"\x00" in prefix:
        return False
    stripped = prefix.lstrip()
    if not stripped.startswith((b"{", b"[")):
        return False
    try:
        with path.open("r", encoding="utf-8") as f:
            json.load(f)
        return True
    except Exception:
        return False


def evidence_file_kind(path: Path) -> str:
    if is_probable_json_file(path):
        return "json"
    suffix = path.suffix.lower()
    if suffix in {".html", ".htm"}:
        return "html"
    if suffix == ".pdf":
        return "pdf"
    return ""


def mineru_json_role_from_file(path: Path) -> str:
    name = path.name.lower()
    if "content_list_v2" in name:
        return "content_list_v2"
    if "content_list" in name:
        return "content_list"
    if "middle" in name:
        return "middle"
    if "model" in name:
        return "model"
    if "layout" in name:
        return "layout"
    if "block" in name:
        return "block_list"
    try:
        data = read_json_safely(path, default=None)
    except Exception:
        data = None
    if isinstance(data, list):
        if data and all(isinstance(x, dict) for x in data):
            keys = set().union(*(x.keys() for x in data[:20] if isinstance(x, dict)))
            if {"type", "text"} & keys or {"type", "img_path"} & keys:
                return "content_list"
        if data and all(isinstance(x, list) for x in data[:20]):
            return "content_list_v2"
    if isinstance(data, dict):
        keys = {str(k).lower() for k in data.keys()}
        if "pdf_info" in keys or "preproc_blocks" in keys:
            return "layout"
        if "pdfdata" in keys:
            return "block_list"
    return "json"


def evidence_dest_name_for_copy(source_file: Path, kind: str) -> str:
    if kind == "json":
        default_ext = ".json"
        base_name = source_file.name
        if not source_file.suffix:
            role = mineru_json_role_from_file(source_file)
            if role in {"content_list", "content_list_v2", "middle", "model", "layout", "block_list"} and role not in source_file.name.lower():
                base_name = f"{source_file.name}_{role}.json"
        return safe_filename_for_copy(base_name, max_stem_len=96, default_ext=default_ext)
    suffix = source_file.suffix.lower()
    return safe_filename_for_copy(source_file.name, max_stem_len=96, default_ext=suffix)


def create_source_checkpoint_zip(source: Path, dest: Path, apply: bool) -> tuple[int, str]:
    files = [p for p in sorted(source.rglob("*"), key=lambda p: natural_key(str(p.relative_to(source)))) if p.is_file()]
    if apply:
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(dest.name + ".tmp")
        if tmp.exists():
            tmp.unlink()
        with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED) as z:
            for item in files:
                if item.resolve() == dest.resolve() or item.resolve() == tmp.resolve():
                    continue
                z.write(item, item.relative_to(source).as_posix())
        tmp.replace(dest)
    return len(files), "create_source_checkpoint_zip"


def json_referenced_images_for_evidence_source(source: Path, json_files: list[Path]) -> list[Path]:
    image_files = all_image_files(source)
    found: dict[str, Path] = {}
    for json_file in json_files:
        if not is_probable_json_file(json_file):
            continue
        data = read_json_safely(json_file, default=None)
        for ref in sorted(json_image_refs_from_value(data), key=natural_key):
            image = locate_local_asset(ref, source, image_files)
            if image is not None:
                found[path_identity_key(image)] = image
    return sorted(found.values(), key=lambda p: natural_key(str(p)))


def copy_evidence_image_to_active(project: Path, chunk_id: str, source_image: Path, apply: bool) -> tuple[Path, str]:
    paths = active_chunk_paths(project, chunk_id)
    dest = paths["evidence_images_dir"] / safe_filename_for_copy(source_image.name, max_stem_len=96, default_ext=source_image.suffix.lower())
    if apply:
        dest.parent.mkdir(parents=True, exist_ok=True)
        copy_file_safely(source_image, dest, overwrite=True)
    return dest, "copy_json_referenced_image"


def active_markdown_for_folder(project: Path, folder: Path) -> Path | None:
    full_md = folder / "full.md"
    if full_md.exists():
        return full_md
    found = find_full_md_under(folder)
    if found is not None:
        return found
    normalized_dir = role_path(project, "normalized_dir", "04_normalized_mineru")
    try:
        rel = folder.resolve().relative_to(normalized_dir.resolve())
    except Exception:
        rel = None
    if rel and rel.parts:
        chunk_id = rel.parts[0]
        active_md = active_chunk_paths(project, chunk_id)["markdown"]
        if active_md.exists():
            return active_md
        root_md = folder / f"{chunk_id}.md"
        if root_md.exists():
            return root_md
    mds = [p for p in folder.glob("*.md") if p.is_file()]
    return sorted(mds, key=lambda p: natural_key(p.name))[0] if mds else None


def nearest_original_return_zip(path: Path, project: Path) -> Path | None:
    current = path if path.is_dir() else path.parent
    project_resolved = project.resolve()
    while True:
        candidate = current / "original_return.zip"
        if candidate.exists() and candidate.is_file():
            return candidate
        try:
            if current.resolve() == project_resolved:
                return None
        except Exception:
            return None
        if current.parent == current:
            return None
        current = current.parent


def active_evidence_manifest_near(path: Path, project: Path) -> Path | None:
    normalized_dir = role_path(project, "normalized_dir", "04_normalized_mineru")
    try:
        rel = path.resolve().relative_to(normalized_dir.resolve())
    except Exception:
        return None
    if not rel.parts:
        return None
    chunk_id = rel.parts[0]
    manifest = active_chunk_paths(project, chunk_id)["evidence_manifest"]
    return manifest if manifest.exists() else None


def evidence_storage_audit_rows(project: Path) -> list[dict]:
    load_project_storage_layout(project, create=True)
    rows: list[dict] = []
    normalized_dir = role_path(project, "normalized_dir", "04_normalized_mineru")
    api_dir = role_path(project, "api_return_dir", "03_return_inbox/api")
    client_dir = role_path(project, "client_return_dir", "03_return_inbox/client")

    def add(path: Path, item_kind: str, category: str, safe: bool, reason: str, recommended_action: str, status: str = "candidate") -> None:
        file_count, total_bytes = (1, file_size_safely(path)) if path.is_file() else dir_size_summary(path)
        rows.append({
            "path": str(path),
            "rel_path": rel_to_project(project, path),
            "item_kind": item_kind,
            "category": category,
            "file_count": file_count,
            "size_bytes": total_bytes,
            "safe_to_delete": "yes" if safe else "no",
            "reason": reason,
            "reason_code": category,
            "recommended_action": recommended_action,
            "status": status,
        })

    for path in project.rglob("*"):
        if not path.is_file():
            continue
        if is_json_backup_file(path):
            original = evidence_backup_original_candidate(path)
            original_exists = bool(original and original.exists())
            zip_exists = nearest_original_return_zip(path, project) is not None
            manifest_exists = active_evidence_manifest_near(path, project) is not None
            safe = original_exists or zip_exists or manifest_exists
            reason_parts = []
            if original_exists:
                reason_parts.append(f"original_exists={rel_to_project(project, original)}")
            if zip_exists:
                reason_parts.append("original_return_zip_available")
            if manifest_exists:
                reason_parts.append("active_evidence_manifest_available")
            if not reason_parts:
                reason_parts.append("no_original_or_zip_checkpoint_found")
            add(path, "file", "json_backup_duplicate", safe, "; ".join(reason_parts), "delete_if_safe" if safe else "inspect_before_delete")

    if normalized_dir.exists():
        for chunk_dir in sorted([p for p in normalized_dir.iterdir() if p.is_dir()], key=lambda p: natural_key(p.name)):
            old_original = chunk_dir / "original_return"
            if old_original.exists() and old_original.is_dir():
                manifest = active_chunk_paths(project, chunk_dir.name)["evidence_manifest"]
                safe = manifest.exists() or (old_original / "original_return.zip").exists()
                add(old_original, "dir", "old_original_return_dir", safe, "old normalized original_return snapshot", "adopt_evidence_layout_then_cleanup")

    if api_dir.exists():
        for extracted in sorted([p for p in api_dir.rglob("extracted") if p.is_dir()], key=lambda p: natural_key(str(p))):
            if find_full_md_under(extracted) is not None:
                zip_exists = nearest_original_return_zip(extracted, project) is not None
                add(extracted, "dir", "api_extracted_source_dir", zip_exists, "API extracted source tree with full.md", "cleanup_after_promote" if zip_exists else "keep_until_zip_checkpoint_exists")

    if client_dir.exists():
        report_map = client_report_source_chunk_map(project)
        for folder in find_return_folders(client_dir):
            chunk_id = report_map.get(folder.name) or mineru_data_id_from_upload_row({"chunk_id": sanitize_name(folder.name)})
            paths = active_chunk_paths(project, chunk_id)
            manifest_exists = paths["evidence_manifest"].exists()
            zip_exists = paths["original_zip"].exists()
            safe = manifest_exists and zip_exists
            reason = (
                f"mapped_chunk={chunk_id}; active_evidence_manifest=yes; original_return_zip=yes"
                if safe else
                f"mapped_chunk={chunk_id}; active_evidence_manifest={'yes' if manifest_exists else 'no'}; original_return_zip={'yes' if zip_exists else 'no'}"
            )
            add(
                folder,
                "dir",
                "client_full_return_source_dir",
                safe,
                reason,
                "cleanup_after_adopt" if safe else "normalize_or_adopt_then_keep_or_manual_cleanup",
                status="candidate" if safe else "info",
            )

    rows.sort(key=lambda r: (r.get("category", ""), natural_key(r.get("rel_path", ""))))
    return rows


def command_audit_evidence_storage(args) -> None:
    project = project_path_from_args(args)
    reports_dir = role_path(project, "reports_dir", "07_reports")
    verbose_file_log = bool(getattr(args, "verbose_file_log", False))
    internal_rows = evidence_storage_audit_rows(project)
    grouped_rows = section3_grouped_storage_rows(project, internal_rows, cleanup=False)
    out = reports_dir / "section3_storage_summary.csv"
    write_csv(out, grouped_rows, SECTION3_STORAGE_SUMMARY_FIELDS)
    legacy_out = reports_dir / "evidence_storage_audit.csv"
    write_csv(legacy_out, grouped_rows, SECTION3_STORAGE_SUMMARY_FIELDS)
    written = [out, legacy_out]
    if verbose_file_log:
        written.append(section3_write_verbose_file_log(project, internal_rows, "section3_storage_audit_file_items.jsonl.gz"))
    section3_write_report_registry(project, written, "audit-evidence-storage")
    print(
        f"Wrote grouped evidence storage audit with {len(grouped_rows)} group row(s); "
        f"{len(internal_rows)} internal item(s) suppressed by default: {out}"
    )


def evidence_source_files_for_migration(source: Path) -> list[Path]:
    files: list[Path] = []
    for path in source.rglob("*"):
        if not path.is_file() or is_json_backup_file(path):
            continue
        if evidence_file_kind(path):
            files.append(path)
    return sorted(files, key=lambda p: natural_key(str(p)))


def copy_evidence_file_to_active(project: Path, chunk_id: str, source_file: Path, apply: bool) -> tuple[Path, str]:
    paths = active_chunk_paths(project, chunk_id)
    kind = evidence_file_kind(source_file)
    if kind in {"json", "html"}:
        dest = paths["evidence_json_dir"] / evidence_dest_name_for_copy(source_file, kind)
    elif kind == "pdf":
        dest = paths["evidence_dir"] / evidence_dest_name_for_copy(source_file, kind)
    else:
        dest = paths["evidence_dir"] / evidence_dest_name_for_copy(source_file, kind)
    if apply:
        dest.parent.mkdir(parents=True, exist_ok=True)
        copy_file_safely(source_file, dest, overwrite=True)
    action = "copy_json_like" if kind == "json" and source_file.suffix.lower() != ".json" else "copy"
    return dest, action


def path_tail_for_report(value: str) -> str:
    value = str(value or "").replace("\\", "/").rstrip("/")
    return value.split("/")[-1] if value else ""


def client_report_source_chunk_map(project: Path) -> dict[str, str]:
    mapping: dict[str, str] = {}
    report = role_path(project, "reports_dir", "07_reports") / "client_normalize_report.csv"
    for row in read_csv(report):
        tail = path_tail_for_report(str(row.get("source_folder", "")))
        clean_name = str(row.get("clean_name", "")).strip()
        if tail and clean_name:
            mapping[tail] = clean_name
    return mapping


def migration_sources_for_project(project: Path) -> list[tuple[str, Path, str]]:
    normalized_dir = role_path(project, "normalized_dir", "04_normalized_mineru")
    api_dir = role_path(project, "api_return_dir", "03_return_inbox/api")
    client_dir = role_path(project, "client_return_dir", "03_return_inbox/client")
    sources: list[tuple[str, Path, str]] = []
    claimed_chunks: set[str] = set()
    if normalized_dir.exists():
        for chunk_dir in sorted([p for p in normalized_dir.iterdir() if p.is_dir()], key=lambda p: natural_key(p.name)):
            old_original = chunk_dir / "original_return"
            if old_original.exists() and old_original.is_dir():
                sources.append((chunk_dir.name, old_original, "normalized_original_return"))
                claimed_chunks.add(chunk_dir.name)
    if client_dir.exists():
        report_map = client_report_source_chunk_map(project)
        for folder in find_return_folders(client_dir):
            chunk_id = report_map.get(folder.name) or mineru_data_id_from_upload_row({"chunk_id": sanitize_name(folder.name)})
            if chunk_id in claimed_chunks:
                continue
            sources.append((chunk_id, folder, "client_return_source"))
            claimed_chunks.add(chunk_id)
    if api_dir.exists():
        for extracted in sorted([p for p in api_dir.rglob("extracted") if p.is_dir()], key=lambda p: natural_key(str(p))):
            if find_full_md_under(extracted) is None:
                continue
            chunk_id = api_return_data_id(project, extracted)
            sources.append((chunk_id, extracted, "api_extracted"))
    return sources


def section3_role_summary_for_paths(paths: list[Path]) -> dict:
    file_count, total_bytes, digest = section3_file_stats(paths)
    return {
        "file_count": file_count,
        "total_bytes": total_bytes,
        "content_multiset_hash": digest,
        "status": "available" if file_count else "missing",
    }


def section3_write_evidence_manifest(project: Path, chunk_id: str, source: Path, source_kind: str, adopted_count: int) -> dict:
    paths = active_chunk_paths(project, chunk_id)
    role_paths = {
        "markdown": [paths["markdown"]] if paths["markdown"].exists() else [],
        "json": sorted([p for p in paths["evidence_json_dir"].rglob("*") if p.is_file()], key=lambda p: natural_key(str(p))) if paths["evidence_json_dir"].exists() else [],
        "debug_pdf": sorted([p for p in paths["evidence_dir"].glob("*.pdf") if p.is_file()], key=lambda p: natural_key(p.name)) if paths["evidence_dir"].exists() else [],
        "evidence_images": sorted([p for p in paths["evidence_images_dir"].rglob("*") if p.is_file()], key=lambda p: natural_key(str(p))) if paths["evidence_images_dir"].exists() else [],
        "assembly_images": sorted([p for p in paths["images_dir"].rglob("*") if p.is_file()], key=lambda p: natural_key(str(p))) if paths["images_dir"].exists() else [],
        "checkpoint": [paths["original_zip"]] if paths["original_zip"].exists() else [],
    }
    manifest = {
        "schema_version": "section3.evidence_manifest.v1",
        "pipeline_version": pipeline_version(),
        "generated_at": section3_timestamp(),
        "chunk_id": chunk_id,
        "adopted_from_group": section3_path_group_for(project, source)[0],
        "adopted_from_suffix": section3_path_group_for(project, source)[2],
        "source_kind": source_kind,
        "adopted_file_count": adopted_count,
        "backup_policy": "active_evidence_with_optional_checkpoint",
        "evidence_roles": {role: section3_role_summary_for_paths(files) for role, files in role_paths.items()},
        "cleanup_eligibility": {
            "legacy_original_return": "safe_if_checkpoint_and_manifest_exist" if paths["original_zip"].exists() else "unknown",
            "client_return_source": "safe_if_checkpoint_and_manifest_exist" if paths["original_zip"].exists() else "unknown",
            "api_extracted_source": "safe_if_checkpoint_exists" if paths["original_zip"].exists() else "unknown",
        },
        "notes": "Grouped Section 3 manifest. It records roles/counts/sizes/hashes, not per-image movement ledgers.",
    }
    write_json_safely(paths["evidence_manifest"], manifest)
    write_json_safely(paths["chunk_dir"] / "_mineru_evidence.json", manifest)
    return manifest


def build_evidence_layout_operation_records(project: Path, apply: bool = False, create_source_zip: bool = True) -> list[dict]:
    load_project_storage_layout(project, create=True)
    records: list[dict] = []
    for chunk_id, source, source_kind in migration_sources_for_project(project):
        clean_id = mineru_data_id_from_upload_row({"chunk_id": chunk_id})
        paths = active_chunk_paths(project, clean_id)
        if apply:
            paths["evidence_dir"].mkdir(parents=True, exist_ok=True)
            paths["evidence_json_dir"].mkdir(parents=True, exist_ok=True)
            paths["evidence_images_dir"].mkdir(parents=True, exist_ok=True)
        evidence_files = evidence_source_files_for_migration(source)
        adopted_count = 0
        for src in evidence_files:
            dest, action = copy_evidence_file_to_active(project, clean_id, src, apply=apply)
            adopted_count += 1 if apply else 0
            kind = evidence_file_kind(src)
            records.append({
                "chunk_id": clean_id,
                "source_path": str(src),
                "dest_path": str(dest),
                "item_kind": "file",
                "operation": action,
                "evidence_role": "json" if kind in {"json", "html"} else ("debug_pdf" if kind == "pdf" else "evidence_file"),
                "source_kind": source_kind,
                "status": "copied" if apply else "planned",
                "size_bytes": file_size_safely(src),
                "file_count": 1,
                "notes_code": source_kind,
            })
        json_sources = [src for src in evidence_files if is_probable_json_file(src)]
        for img in json_referenced_images_for_evidence_source(source, json_sources):
            dest, action = copy_evidence_image_to_active(project, clean_id, img, apply=apply)
            adopted_count += 1 if apply else 0
            records.append({
                "chunk_id": clean_id,
                "source_path": str(img),
                "dest_path": str(dest),
                "item_kind": "image",
                "operation": action,
                "evidence_role": "json_referenced_images",
                "source_kind": source_kind,
                "status": "copied" if apply else "planned",
                "size_bytes": file_size_safely(img),
                "file_count": 1,
                "notes_code": source_kind,
            })
        zip_path = nearest_original_return_zip(source, project)
        if zip_path is not None:
            dest = paths["original_zip"]
            if apply:
                dest.parent.mkdir(parents=True, exist_ok=True)
                copy_file_safely(zip_path, dest, overwrite=True)
            records.append({
                "chunk_id": clean_id,
                "source_path": str(zip_path),
                "dest_path": str(dest),
                "item_kind": "zip",
                "operation": "copy_checkpoint",
                "evidence_role": "checkpoint",
                "source_kind": source_kind,
                "status": "copied" if apply else "planned",
                "size_bytes": file_size_safely(zip_path),
                "file_count": 1,
                "notes_code": source_kind,
            })
        elif create_source_zip:
            dest = paths["original_zip"]
            file_count, action = create_source_checkpoint_zip(source, dest, apply=apply)
            records.append({
                "chunk_id": clean_id,
                "source_path": str(source),
                "dest_path": str(dest),
                "item_kind": "zip",
                "operation": action,
                "evidence_role": "checkpoint",
                "source_kind": source_kind,
                "status": "created" if apply else "planned",
                "size_bytes": file_size_safely(dest) if apply and dest.exists() else dir_size_summary(source)[1],
                "file_count": file_count or 1,
                "notes_code": f"{source_kind};synthetic_checkpoint",
            })
        if apply:
            manifest = section3_write_evidence_manifest(project, clean_id, source, source_kind, adopted_count)
            records.append({
                "chunk_id": clean_id,
                "source_path": str(source),
                "dest_path": str(paths["evidence_manifest"]),
                "item_kind": "manifest",
                "operation": "write_evidence_manifest",
                "evidence_role": "manifest",
                "source_kind": source_kind,
                "status": "written",
                "size_bytes": file_size_safely(paths["evidence_manifest"]),
                "file_count": 1,
                "notes_code": f"{source_kind};roles={len(manifest.get('evidence_roles', {}))}",
            })
    return records


def write_section3_migration_reports(project: Path, records: list[dict], source_command: str, verbose_file_log: bool = False) -> dict[str, Path]:
    reports_dir = role_path(project, "reports_dir", "07_reports")
    path_rows, op_rows, chunk_rows = section3_grouped_operation_reports(project, records)
    exceptions: list[dict] = []
    out_paths = {
        "path_groups": reports_dir / "section3_path_groups.csv",
        "operation_groups": reports_dir / "section3_operation_groups.csv",
        "chunk_group_summary": reports_dir / "section3_chunk_group_summary.csv",
        "migration_plan": reports_dir / "section3_migration_plan.csv",
        "legacy_migration_alias": reports_dir / "evidence_layout_migration_plan.csv",
        "exceptions": reports_dir / "section3_exceptions.csv",
    }
    write_csv(out_paths["path_groups"], path_rows, SECTION3_PATH_GROUP_FIELDS)
    write_csv(out_paths["operation_groups"], op_rows, SECTION3_OPERATION_GROUP_FIELDS)
    write_csv(out_paths["chunk_group_summary"], chunk_rows, SECTION3_CHUNK_GROUP_FIELDS)
    write_csv(out_paths["migration_plan"], op_rows, SECTION3_OPERATION_GROUP_FIELDS)
    write_csv(out_paths["legacy_migration_alias"], op_rows, SECTION3_OPERATION_GROUP_FIELDS)
    write_csv(out_paths["exceptions"], exceptions, SECTION3_EXCEPTION_FIELDS)
    written = list(out_paths.values())
    if verbose_file_log:
        debug_path = section3_write_verbose_file_log(project, records, "section3_file_operations.jsonl.gz")
        written.append(debug_path)
    section3_write_report_registry(project, written, source_command)
    return out_paths


def build_evidence_layout_migration_plan(project: Path, apply: bool = False, create_source_zip: bool = True) -> list[dict]:
    records = build_evidence_layout_operation_records(project, apply=apply, create_source_zip=create_source_zip)
    _path_rows, op_rows, _chunk_rows = section3_grouped_operation_reports(project, records)
    return op_rows

def command_adopt_evidence_layout(args) -> None:
    project = project_path_from_args(args)
    apply = bool(getattr(args, "apply", False))
    create_source_zip = not bool(getattr(args, "no_create_source_zip", False))
    verbose_file_log = bool(getattr(args, "verbose_file_log", False))
    records = build_evidence_layout_operation_records(project, apply=apply, create_source_zip=create_source_zip)
    out_paths = write_section3_migration_reports(
        project,
        records,
        source_command="adopt-evidence-layout",
        verbose_file_log=verbose_file_log,
    )
    _path_rows, op_rows, chunk_rows = section3_grouped_operation_reports(project, records)
    mode = "APPLY" if apply else "DRY RUN"
    file_op_count = len(records)
    print(
        f"{mode}: wrote grouped Section 3 migration reports: "
        f"{len(op_rows)} operation group(s), {len(chunk_rows)} chunk group row(s), "
        f"{file_op_count} internal file operation(s) suppressed by default."
    )
    print(f"Main grouped plan: {out_paths['migration_plan']}")
    print(f"Path groups: {out_paths['path_groups']}")
    if verbose_file_log:
        print(f"Verbose file log: {role_path(project, 'reports_dir', '07_reports') / 'debug' / 'section3_file_operations.jsonl.gz'}")


def command_cleanup_evidence_duplicates(args) -> None:
    project = project_path_from_args(args)
    reports_dir = role_path(project, "reports_dir", "07_reports")
    apply = bool(getattr(args, "apply", False))
    include_extracted = bool(getattr(args, "include_extracted", False))
    include_old_original_return = bool(getattr(args, "include_old_original_return", False))
    include_client_return_source = bool(getattr(args, "include_client_return_source", False))
    verbose_file_log = bool(getattr(args, "verbose_file_log", False))
    audit_rows = evidence_storage_audit_rows(project)
    internal_rows: list[dict] = []
    verbose_records: list[dict] = []
    for row in audit_rows:
        category = row.get("category", "")
        safe = row.get("safe_to_delete") == "yes"
        path = Path(row.get("path", ""))
        should_target = (
            category == "json_backup_duplicate"
            or (include_extracted and category == "api_extracted_source_dir")
            or (include_old_original_return and category == "old_original_return_dir")
            or (include_client_return_source and category == "client_full_return_source_dir")
        )
        if not should_target:
            continue
        action = "delete" if safe else "skip_unsafe"
        status = "would_delete" if safe and not apply else ("skipped_unsafe" if not safe else "deleted")
        if safe and apply:
            try:
                if path.is_dir():
                    shutil.rmtree(path)
                elif path.is_file():
                    path.unlink()
            except Exception as e:
                status = "error"
                action = "delete_failed"
                row["reason"] = str(row.get("reason", "")) + f"; delete_failed={repr(e)}"
        internal = {
            "path": row.get("path", ""),
            "rel_path": row.get("rel_path", ""),
            "item_kind": row.get("item_kind", ""),
            "category": category,
            "size_bytes": row.get("size_bytes", ""),
            "file_count": row.get("file_count", 1),
            "safe_to_delete": row.get("safe_to_delete", ""),
            "action": action,
            "status": status,
            "reason": row.get("reason", ""),
            "reason_code": row.get("reason_code") or row.get("reason", ""),
        }
        internal_rows.append(internal)
        verbose_records.append({
            "schema_version": "section3.file_operation.v1",
            "operation": action,
            "path": row.get("rel_path", ""),
            "category": category,
            "size_bytes": row.get("size_bytes", ""),
            "status": status,
            "reason_code": row.get("reason_code") or row.get("reason", ""),
        })
    cleanup_rows = section3_grouped_storage_rows(project, internal_rows, cleanup=True)
    out = reports_dir / "section3_cleanup_plan.csv"
    write_csv(out, cleanup_rows, SECTION3_CLEANUP_PLAN_FIELDS)
    legacy_out = reports_dir / "evidence_duplicate_cleanup_report.csv"
    write_csv(legacy_out, cleanup_rows, SECTION3_CLEANUP_PLAN_FIELDS)
    written = [out, legacy_out]
    if verbose_file_log:
        written.append(section3_write_verbose_file_log(project, verbose_records, "section3_cleanup_file_operations.jsonl.gz"))
    section3_write_report_registry(project, written, "cleanup-evidence-duplicates")
    mode = "APPLY" if apply else "DRY RUN"
    print(
        f"{mode}: wrote grouped cleanup plan with {len(cleanup_rows)} group row(s); "
        f"{len(internal_rows)} internal target(s) suppressed by default: {out}"
    )

# -----------------------------------------------------------------------------
# Derived report freshness / legacy report archiving
# -----------------------------------------------------------------------------

DERIVED_REPORT_CANDIDATES = [
    "client_unused_images.csv",
    "client_image_inplace_compact_report.csv",
    "client_image_inplace_compact_summary.csv",
    "client_image_source_scan.csv",
    "client_missing_images.csv",
    "client_normalize_report.csv",
    "client_asset_map.csv",
    "client_image_copy_errors.csv",
    "client_original_return_copy_issues.csv",
    "image_pool_report.csv",
    "api_unused_images.csv",
    "api_asset_map.csv",
    "api_missing_images.csv",
]

REPORT_PATH_COLUMNS = {
    "source_folder",
    "output_folder",
    "unused_image",
    "source_image",
    "dest_image",
    "final_image",
    "path",
    "source_path",
    "copied_path",
    "pool_image",
    "pool_relative_path",
    "active_image",
    "md_path",
}


def resolve_report_path_reference(project: Path, value: str) -> Path | None:
    raw = str(value or "").strip()
    if not raw or is_remote_url(raw):
        return None
    normalized = raw.replace("\\", "/")
    if re.match(r"^[a-zA-Z]+:", normalized) and "/" not in normalized:
        return None
    project_name = project.name
    marker = f"/{project_name}/"
    if marker in normalized:
        tail = normalized.split(marker, 1)[1]
        return project / tail
    if normalized.startswith(project_name + "/"):
        return project / normalized[len(project_name) + 1:]
    if re.match(r"^[A-Za-z]:/", normalized):
        return Path(normalized)
    if normalized.startswith("/"):
        return Path(normalized)
    if re.match(r"^(0[0-9]_|99_)", normalized):
        return project / normalized
    return None


def derived_report_audit_rows(project: Path, archive_stamp: str | None = None) -> list[dict]:
    reports_dir = role_path(project, "reports_dir", "07_reports")
    archive_stamp = archive_stamp or time.strftime("%Y%m%d_%H%M%S")
    rows: list[dict] = []
    for name in DERIVED_REPORT_CANDIDATES:
        report = reports_dir / name
        if not report.exists():
            continue
        data = read_csv(report)
        path_refs = 0
        missing_refs = 0
        legacy_refs = 0
        for row in data:
            for key, value in row.items():
                if key not in REPORT_PATH_COLUMNS:
                    continue
                raw = str(value or "").strip()
                if not raw:
                    continue
                resolved = resolve_report_path_reference(project, raw)
                if resolved is None:
                    continue
                path_refs += 1
                normalized = raw.replace("\\", "/")
                if "/03_return_inbox/client/" in normalized or "/original_return/" in normalized or normalized.startswith("03_return_inbox/client/") or "original_return" in normalized:
                    legacy_refs += 1
                if not resolved.exists():
                    missing_refs += 1
        reasons: list[str] = []
        if missing_refs:
            reasons.append(f"{missing_refs}/{path_refs} path references no longer exist")
        if legacy_refs:
            reasons.append(f"{legacy_refs} reference(s) point at client inbox/original_return conventions")
        stale = bool(missing_refs or legacy_refs)
        archive_path = reports_dir / "_archived_derived_reports" / archive_stamp / name
        rows.append({
            "report_path": str(report),
            "report_name": name,
            "row_count": len(data),
            "path_reference_count": path_refs,
            "missing_path_reference_count": missing_refs,
            "legacy_source_reference_count": legacy_refs,
            "stale": "yes" if stale else "no",
            "reason": "; ".join(reasons) if reasons else "current_or_no_path_references",
            "recommended_action": "archive_after_regeneration_or_migration" if stale else "keep",
            "archive_path": str(archive_path),
            "status": "candidate" if stale else "ok",
        })
    return rows


def command_audit_derived_reports(args) -> None:
    project = project_path_from_args(args)
    reports_dir = role_path(project, "reports_dir", "07_reports")
    rows = derived_report_audit_rows(project)
    out = reports_dir / "report_freshness_audit.csv"
    write_csv(out, rows, REPORT_FRESHNESS_AUDIT_FIELDS)
    stale = sum(1 for r in rows if r.get("stale") == "yes")
    print(f"Wrote derived report freshness audit with {len(rows)} report(s), {stale} stale candidate(s): {out}")


def command_archive_stale_reports(args) -> None:
    project = project_path_from_args(args)
    reports_dir = role_path(project, "reports_dir", "07_reports")
    apply = bool(getattr(args, "apply", False))
    archive_stamp = time.strftime("%Y%m%d_%H%M%S")
    rows = derived_report_audit_rows(project, archive_stamp=archive_stamp)
    out_rows: list[dict] = []
    for row in rows:
        row = dict(row)
        if row.get("stale") != "yes":
            row["status"] = "kept"
            out_rows.append(row)
            continue
        src = Path(str(row.get("report_path", "")))
        dst = Path(str(row.get("archive_path", "")))
        if apply:
            try:
                dst.parent.mkdir(parents=True, exist_ok=True)
                if dst.exists():
                    dst = dst.with_name(f"{dst.stem}_{short_hash(str(src), 6)}{dst.suffix}")
                    row["archive_path"] = str(dst)
                shutil.move(str(src), str(dst))
                row["status"] = "archived"
            except Exception as e:
                row["status"] = "error"
                row["reason"] = str(row.get("reason", "")) + f"; archive_failed={repr(e)}"
        else:
            row["status"] = "would_archive"
        out_rows.append(row)
    out = reports_dir / "report_freshness_audit.csv"
    write_csv(out, out_rows, REPORT_FRESHNESS_AUDIT_FIELDS)
    mode = "APPLY" if apply else "DRY RUN"
    print(f"{mode}: wrote report freshness/archive plan: {out}")


# -----------------------------------------------------------------------------
# Normalize web returns
# -----------------------------------------------------------------------------

def extension_from_url_or_headers(url: str, headers) -> str:
    parsed = urlparse(url)
    ext = Path(parsed.path).suffix.lower()
    if ext in IMAGE_EXTS:
        return ext
    content_type = headers.get("Content-Type", "").split(";")[0].strip().lower()
    guessed = mimetypes.guess_extension(content_type) if content_type else None
    if guessed:
        return ".jpg" if guessed == ".jpe" else guessed
    return ".png"


def download_url(url: str, dest_without_ext: Path, timeout: int = 60) -> Path:
    dest_without_ext.parent.mkdir(parents=True, exist_ok=True)
    req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(req, timeout=timeout) as response:
        data = response.read()
        ext = extension_from_url_or_headers(url, response.headers)
    # Do NOT use Path.with_suffix() here. Web chunk names often contain dots
    # from section numbers, e.g. ``002_16_2._simplicial..._001``.
    # with_suffix('.jpg') treats everything after the final dot as a suffix
    # and collapses all counters to the same name such as ``002_16_2.jpg``.
    if not ext.startswith("."):
        ext = "." + ext
    dest = dest_without_ext.parent / f"{dest_without_ext.name}{ext}"
    dest.write_bytes(data)
    return dest


def make_web_image_name(counter: int, clean_name: str, suffix: str, ref: str = "") -> str:
    if not suffix:
        suffix = ".png"
    if not suffix.startswith("."):
        suffix = "." + suffix
    suffix = suffix.lower()
    return f"{counter:04d}_{short_hash(clean_name, 6)}_{short_hash(ref, 4)}{suffix}"


def normalize_one_web_md(
    md_file: Path,
    out_dir: Path,
    overwrite: bool,
    sleep_seconds: float,
    copy_original_return: bool = False,
    download_missing_remote: bool = True,
    clean_name_override: str | None = None,
) -> tuple[dict, list[dict], list[dict]]:
    clean_name = shorten_name(clean_name_override or md_file.name)
    chunk_dir = out_dir / clean_name
    active_img_dir = chunk_dir / "images"
    original_return_dir = chunk_dir / "original_return"
    clean_md_path = chunk_dir / f"{clean_name}.md"

    # Guard against accidentally normalizing an already-normalized chunk into
    # itself. That operation must use compact-normalized-web-assets, otherwise
    # overwrite=True can delete the source Markdown/images before reading them.
    if chunk_dir.exists() and path_is_inside(md_file, chunk_dir):
        raise SystemExit(
            "Refusing to normalize a Markdown file into its own output folder. "
            "Use compact-normalized-web-assets for existing 04_normalized_mineru chunks."
        )

    if chunk_dir.exists() and not overwrite:
        return {
            "source_file": str(md_file),
            "clean_name": clean_name,
            "output_folder": str(chunk_dir),
            "status": "skipped_exists",
            "image_refs_found": "",
            "remote_images_downloaded": "",
            "local_images_copied": "",
            "failed_downloads": "",
        }, [], []
    if chunk_dir.exists() and overwrite:
        shutil.rmtree(chunk_dir)

    chunk_dir.mkdir(parents=True, exist_ok=True)
    active_img_dir.mkdir(parents=True, exist_ok=True)

    md = read_text_safely(md_file)
    refs = find_image_refs(md)
    image_files = all_image_files(md_file.parent)
    mapping: dict[str, str] = {}
    asset_rows, failed_rows = [], []
    counter = 1
    remote_count = 0
    local_count = 0

    for ref in refs:
        # Prefer already-downloaded local assets for BOTH local refs and remote
        # URL refs. Remote URLs are often temporary; if images/<basename> is
        # already present, do not redownload.
        asset = locate_local_asset(ref, md_file.parent, image_files)
        if asset is not None:
            try:
                suffix = asset.suffix.lower() if asset.suffix else ".png"
                dest = active_img_dir / make_web_image_name(counter, clean_name, suffix, ref)
                if not paths_are_same_file(asset, dest):
                    copy_file_safely(asset, dest, overwrite=True)
                mapping[ref] = f"images/{dest.name}"
                status = "local_copied_for_remote_ref" if is_remote_url(ref) else "local_copied"
                asset_rows.append(web_asset_row(clean_name, md_file, ref, dest, status))
                counter += 1
                local_count += 1
            except Exception as e:
                failed_rows.append(web_failed_row(clean_name, md_file, ref, repr(e)))
            continue

        if is_remote_url(ref):
            if not download_missing_remote:
                failed_rows.append(web_failed_row(clean_name, md_file, ref, "remote_missing_local_asset_download_disabled"))
                continue
            try:
                dest = download_url(ref, active_img_dir / f"{clean_name}_{counter:03d}")
                mapping[ref] = f"images/{dest.name}"
                asset_rows.append(web_asset_row(clean_name, md_file, ref, dest, "remote_downloaded"))
                counter += 1
                remote_count += 1
                if sleep_seconds > 0:
                    time.sleep(sleep_seconds)
            except Exception as e:
                failed_rows.append(web_failed_row(clean_name, md_file, ref, repr(e)))
            continue

        failed_rows.append(web_failed_row(clean_name, md_file, ref, "local_asset_not_found"))

    rewritten = rewrite_links(md, mapping)
    write_text_safely(clean_md_path, rewritten)
    if copy_original_return:
        original_return_dir.mkdir(parents=True, exist_ok=True)
        archive_name = safe_filename_for_copy(md_file.name, max_stem_len=56, default_ext=".md")
        copy_file_safely(md_file, original_return_dir / archive_name, overwrite=True)
        write_text_safely(original_return_dir / "original_filename.txt", md_file.name + "\n")
    status = {
        "source_file": str(md_file),
        "clean_name": clean_name,
        "output_folder": str(chunk_dir),
        "status": "ok",
        "image_refs_found": len(refs),
        "remote_images_downloaded": remote_count,
        "local_images_copied": local_count,
        "failed_downloads": len(failed_rows),
    }
    return status, asset_rows, failed_rows


def next_available_web_image_dest(images_dir: Path, counter: int, clean_name: str, suffix: str, ref: str, planned: set[str]) -> tuple[Path, int]:
    while True:
        name = make_web_image_name(counter, clean_name, suffix, ref)
        dest = images_dir / name
        if name not in planned and not dest.exists():
            planned.add(name)
            return dest, counter + 1
        counter += 1


def compact_one_normalized_web_md(
    md_file: Path,
    operation: str = "rename",
    download_missing_remote: bool = False,
    sleep_seconds: float = 0.1,
) -> tuple[list[dict], list[dict]]:
    """Rename/copy existing images inside one already-normalized chunk.

    This is the in-place repair for 04_normalized_mineru/<chunk>/*.md plus
    04_normalized_mineru/<chunk>/images/*. It rewrites Markdown links and
    prefers local images even when the Markdown still contains remote URLs.
    """
    md = read_text_safely(md_file)
    refs = find_image_refs(md)
    chunk_dir = md_file.parent
    images_dir = chunk_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)
    image_files = all_image_files(chunk_dir)
    clean_name = shorten_name(chunk_dir.name or md_file.stem)

    mapping: dict[str, str] = {}
    rows: list[dict] = []
    failed_rows: list[dict] = []
    planned_names: set[str] = set()
    planned_by_asset: dict[str, tuple[Path, str]] = {}
    operations: list[tuple[Path, Path, str, str]] = []
    counter = 1

    for ref in refs:
        asset = locate_local_asset(ref, chunk_dir, image_files)
        if asset is not None:
            try:
                key = str(asset.resolve())
            except Exception:
                key = str(asset)
            if key not in planned_by_asset:
                suffix = asset.suffix.lower() if asset.suffix else ".png"
                dest, counter = next_available_web_image_dest(images_dir, counter, clean_name, suffix, ref, planned_names)
                new_ref = f"images/{dest.name}"
                planned_by_asset[key] = (dest, new_ref)
                operations.append((asset, dest, ref, new_ref))
            mapping[ref] = planned_by_asset[key][1]
            rows.append({
                "md_file": str(md_file),
                "ref": ref,
                "source_ref_kind": source_ref_kind(ref),
                "source_ref_redacted": redact_source_ref(ref),
                "source_ref_hash": stable_ref_hash(ref),
                "asset_path": str(asset),
                "new_ref": mapping[ref],
                "status": "planned_local_for_remote_ref" if is_remote_url(ref) else "planned_local_ref",
                "note": "",
            })
            continue

        if is_remote_url(ref) and download_missing_remote:
            try:
                dest = download_url(ref, images_dir / f"{clean_name}_{counter:03d}")
                mapping[ref] = f"images/{dest.name}"
                rows.append({
                    "md_file": str(md_file),
                    "ref": ref,
                    "source_ref_kind": source_ref_kind(ref),
                    "source_ref_redacted": redact_source_ref(ref),
                    "source_ref_hash": stable_ref_hash(ref),
                    "asset_path": str(dest),
                    "new_ref": mapping[ref],
                    "status": "remote_downloaded_missing_local",
                    "note": "",
                })
                counter += 1
                if sleep_seconds > 0:
                    time.sleep(sleep_seconds)
            except Exception as e:
                failed_rows.append(web_failed_row(clean_name, md_file, ref, repr(e)))
            continue

        failed_rows.append(web_failed_row(clean_name, md_file, ref, "local_asset_not_found" if not is_remote_url(ref) else "remote_missing_local_asset_download_disabled"))

    for asset, dest, ref, new_ref in operations:
        try:
            if paths_are_same_file(asset, dest):
                status = "already_safe"
            elif operation == "rename" and path_is_inside(asset, images_dir):
                asset.replace(dest)
                status = "renamed"
            elif operation == "copy-delete" and path_is_inside(asset, images_dir):
                copy_file_safely(asset, dest, overwrite=True)
                try:
                    asset.unlink()
                except Exception:
                    pass
                status = "copied_deleted_old"
            else:
                copy_file_safely(asset, dest, overwrite=True)
                status = "copied"
            rows.append({
                "md_file": str(md_file),
                "ref": ref,
                "source_ref_kind": source_ref_kind(ref),
                "source_ref_redacted": redact_source_ref(ref),
                "source_ref_hash": stable_ref_hash(ref),
                "asset_path": str(dest),
                "new_ref": new_ref,
                "status": status,
                "note": f"operation={operation}",
            })
        except Exception as e:
            failed_rows.append(web_failed_row(clean_name, md_file, ref, repr(e)))

    rewritten = rewrite_links(md, mapping)
    if rewritten != md:
        write_text_safely(md_file, rewritten)
    return rows, failed_rows


def command_compact_normalized_web_assets(args) -> None:
    project = project_path_from_args(args)
    norm_dir = project / args.normalized_dir
    reports_dir = project / args.reports_dir
    if not norm_dir.exists():
        raise SystemExit(f"Normalized directory not found: {norm_dir}")
    md_files = sorted([
        p for p in norm_dir.rglob("*.md")
        if p.is_file() and "original_return" not in p.parts
    ], key=lambda p: str(p).lower())
    if not md_files:
        raise SystemExit(f"No .md files found under: {norm_dir}")

    rows: list[dict] = []
    failed_rows: list[dict] = []
    for md_file in md_files:
        try:
            one_rows, one_failed = compact_one_normalized_web_md(
                md_file,
                operation=args.operation,
                download_missing_remote=args.download_missing_remote,
                sleep_seconds=args.sleep,
            )
            rows.extend(one_rows)
            failed_rows.extend(one_failed)
        except Exception as e:
            failed_rows.append(web_failed_row(shorten_name(md_file.name), md_file, "", repr(e)))
            print(f"compact-normalized-web-assets error for {md_file}: {e}")

    write_csv(reports_dir / "normalized_asset_compact_report.csv", rows, NORMALIZED_ASSET_COMPACT_FIELDS)
    write_csv(reports_dir / "normalized_asset_compact_failed.csv", failed_rows, WEB_FAILED_FIELDS)
    retry_rows = []
    for r in failed_rows:
        if r.get("source_ref_kind") == "remote_url":
            retry_rows.append({
                "source_file": r.get("source_file", ""),
                "source_ref_redacted": r.get("source_ref_redacted", ""),
                "source_ref_hash": r.get("source_ref_hash", ""),
                "status": "needs_fresh_source_or_rerun",
                "error": r.get("error", ""),
            })
    # Refresh the visible retry queue after repair/download. If repair succeeded,
    # this intentionally clears stale expired-URL rows.
    write_csv(reports_dir / "web_download_retry_queue.csv", retry_rows, WEB_RETRY_FIELDS)
    print(f"Repaired/compacted {len(md_files)} normalized Markdown file(s).")



def web_normalize_clean_name_for_md(md_file: Path, in_dir: Path, parent_counts: dict[Path, int]) -> str | None:
    """Choose stable normalized chunk ID for web inbox packages.

    For uploaded web ZIPs, the useful ordering identity is usually the ZIP/upload
    package folder name, e.g. 011_ch08_p0177-p0196_moderate.  Earlier code used
    the internal Markdown filename such as wz0001_full, which destroyed assembly
    order evidence.
    """
    try:
        rel = md_file.parent.resolve().relative_to(in_dir.resolve())
    except Exception:
        return None
    if not rel.parts:
        return None
    parent_name = md_file.parent.name
    if not parent_name or parent_name in {"images", "original_return"}:
        return None
    count = parent_counts.get(md_file.parent, 1)
    if count <= 1:
        return parent_name
    return f"{parent_name}_{Path(md_file.name).stem}"



def command_normalize_web(args) -> None:
    project = project_path_from_args(args)
    in_dir = project / args.in_dir
    out_dir = project / args.out_dir
    reports_dir = project / args.reports_dir
    md_files = sorted([p for p in in_dir.rglob("*.md") if p.is_file() and "original_return" not in p.parts], key=lambda p: natural_key(str(p.relative_to(in_dir))) if path_is_inside(p, in_dir) else natural_key(str(p)))
    if not md_files:
        raise SystemExit(f"No .md files found under: {in_dir}")
    parent_counts: dict[Path, int] = {}
    for p in md_files:
        parent_counts[p.parent] = parent_counts.get(p.parent, 0) + 1
    status_rows, asset_rows, failed_rows = [], [], []
    for md_file in md_files:
        try:
            if not section3_upload_match_exists(project, section3_candidate_names_for_path(md_file, [md_file.parent.name])):
                status_rows.append({
                    "source_file": str(md_file),
                    "clean_name": "",
                    "output_folder": "",
                    "status": "skipped_unmatched_upload_scheme",
                    "image_refs_found": "",
                    "remote_images_downloaded": "",
                    "local_images_copied": "",
                    "failed_downloads": "",
                })
                continue
            clean_override = web_normalize_clean_name_for_md(md_file, in_dir, parent_counts)
            status, assets, failed = normalize_one_web_md(
                md_file,
                out_dir,
                args.overwrite,
                args.sleep,
                copy_original_return=getattr(args, "copy_original_return", False),
                download_missing_remote=not getattr(args, "no_download_missing_remote", False),
                clean_name_override=clean_override,
            )
            status_rows.append(status)
            asset_rows.extend(assets)
            failed_rows.extend(failed)
        except Exception as e:
            status_rows.append({
                "source_file": str(md_file),
                "clean_name": shorten_name(md_file.name),
                "output_folder": "",
                "status": "error",
                "image_refs_found": "",
                "remote_images_downloaded": "",
                "local_images_copied": "",
                "failed_downloads": "",
            })
            failed_rows.append({
                "clean_name": shorten_name(md_file.name),
                "source_file": str(md_file),
                "source_ref_kind": "internal_error",
                "source_ref_redacted": "",
                "source_ref_hash": "",
                "url": "",
                "error": repr(e),
            })
            print(f"normalize-web error for {md_file}: {e}")
    write_csv(reports_dir / "web_normalize_report.csv", status_rows, ["source_file", "clean_name", "output_folder", "status", "image_refs_found", "remote_images_downloaded", "local_images_copied", "failed_downloads"])
    # Backwards-compatible filename: rows can now be remote downloads or local copies.
    # The legacy `url` column is redacted; full signed/temporary URLs are not persisted.
    write_csv(reports_dir / "web_downloaded_images.csv", asset_rows, ["clean_name", "source_file", "url", "local_path", "status"])
    write_csv(reports_dir / "web_asset_map.csv", asset_rows, WEB_ASSET_FIELDS)
    write_csv(reports_dir / "web_failed_image_downloads.csv", failed_rows, WEB_FAILED_FIELDS)
    retry_rows = []
    for r in failed_rows:
        if r.get("source_ref_kind") == "remote_url":
            retry_rows.append({
                "source_file": r.get("source_file", ""),
                "source_ref_redacted": r.get("source_ref_redacted", ""),
                "source_ref_hash": r.get("source_ref_hash", ""),
                "status": "needs_fresh_source_or_rerun",
                "error": r.get("error", ""),
            })
    write_csv(reports_dir / "web_download_retry_queue.csv", retry_rows, WEB_RETRY_FIELDS)
    record_return_identity_from_normalized_web(project, status_rows)
    section3_write_return_status_reports(project, source_command="normalize-web")
    print(f"Normalized {len(status_rows)} web Markdown file(s).")

# -----------------------------------------------------------------------------
# Image audit and actions
# -----------------------------------------------------------------------------

def get_image_size(path: Path) -> tuple[int | str, int | str]:
    try:
        data = path.read_bytes()
        if data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) >= 24:
            w = int.from_bytes(data[16:20], "big")
            h = int.from_bytes(data[20:24], "big")
            return w, h
        if data.startswith(b"GIF") and len(data) >= 10:
            w = int.from_bytes(data[6:8], "little")
            h = int.from_bytes(data[8:10], "little")
            return w, h
        if data.startswith(b"\xff\xd8"):
            i = 2
            while i + 9 < len(data):
                if data[i] != 0xFF:
                    i += 1
                    continue
                marker = data[i + 1]
                length = int.from_bytes(data[i + 2:i + 4], "big")
                if marker in {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}:
                    h = int.from_bytes(data[i + 5:i + 7], "big")
                    w = int.from_bytes(data[i + 7:i + 9], "big")
                    return w, h
                i += 2 + max(length, 1)
    except Exception:
        pass
    return "", ""


def command_audit_images(args) -> None:
    project = project_path_from_args(args)
    norm_dir = project / args.normalized_dir
    review_dir = project / "05_review"
    rows = []
    html_parts = ["<!doctype html><meta charset='utf-8'><title>Image Audit</title><style>body{font-family:Arial;margin:24px} table{border-collapse:collapse;width:100%}td,th{border:1px solid #ddd;padding:6px;vertical-align:top}img{max-width:240px;max-height:160px}.tiny{background:#fff4dd}</style><h1>Image Audit</h1><p>Edit <code>05_review/image_audit.csv</code> and fill the <code>action</code> column with <code>keep</code>, <code>replace_square</code>, or <code>delete</code>. Then run <code>apply-image-actions</code>.</p><table><tr><th>chunk</th><th>image</th><th>size</th><th>file bytes</th><th>preview</th><th>action</th></tr>"]

    for chunk_dir in sorted([p for p in norm_dir.iterdir() if p.is_dir()], key=lambda p: natural_key(p.name)):
        image_dir = chunk_dir / "images"
        if not image_dir.exists():
            continue
        for img in sorted(image_dir.iterdir(), key=lambda p: natural_key(p.name)):
            if not img.is_file() or img.suffix.lower() not in IMAGE_EXTS:
                continue
            w, h = get_image_size(img)
            size_bytes = img.stat().st_size
            possible_tiny = False
            try:
                possible_tiny = (w != "" and h != "" and int(w) <= args.tiny_px and int(h) <= args.tiny_px) or size_bytes <= args.tiny_bytes
            except Exception:
                possible_tiny = size_bytes <= args.tiny_bytes
            rel = os.path.relpath(img, review_dir).replace("\\", "/")
            row = {"chunk_name": chunk_dir.name, "image_file": img.name, "relative_path": rel, "width": w, "height": h, "file_size_bytes": size_bytes, "possible_tiny_or_qed": "yes" if possible_tiny else "", "action": "", "notes": ""}
            rows.append(row)
            cls = " class='tiny'" if possible_tiny else ""
            html_parts.append(f"<tr{cls}><td>{html.escape(chunk_dir.name)}</td><td>{html.escape(img.name)}</td><td>{w}×{h}</td><td>{size_bytes}</td><td><img src='{html.escape(rel)}'></td><td></td></tr>")
    html_parts.append("</table>")
    fields = ["chunk_name", "image_file", "relative_path", "width", "height", "file_size_bytes", "possible_tiny_or_qed", "action", "notes"]
    write_csv(review_dir / "image_audit.csv", rows, fields)
    write_text_safely(review_dir / "image_audit.html", "\n".join(html_parts))
    print(f"Image audit rows: {len(rows)}")
    print(f"Open: {review_dir / 'image_audit.html'}")
    print(f"Edit: {review_dir / 'image_audit.csv'}")


def replace_image_ref_in_md(md: str, image_file: str, replacement: str) -> tuple[str, int]:
    count = 0
    # Replace Markdown links whose path ends with image_file.
    pattern = re.compile(r"!\[[^\]]*]\(([^)]*" + re.escape(image_file) + r"[^)]*)\)")
    md, n1 = pattern.subn(lambda _m: replacement, md)
    count += n1
    # Replace HTML img tags containing image_file.
    pattern2 = re.compile(r"<img\b[^>]*" + re.escape(image_file) + r"[^>]*>", re.IGNORECASE)
    md, n2 = pattern2.subn(lambda _m: replacement, md)
    count += n2
    return md, count


def command_apply_image_actions(args) -> None:
    project = project_path_from_args(args)
    audit_csv = project / "05_review" / "image_audit.csv"
    rows = read_csv(audit_csv)
    if not rows:
        raise SystemExit(f"No image audit CSV found or it is empty: {audit_csv}")
    norm_dir = project / args.normalized_dir
    report_rows = []
    by_chunk: dict[str, list[dict]] = {}
    for r in rows:
        action = (r.get("action") or "").strip().lower()
        if action in {"replace_square", "square", "delete", "remove"}:
            by_chunk.setdefault(r["chunk_name"], []).append(r)
    for chunk_name, actions in by_chunk.items():
        md_path = norm_dir / chunk_name / f"{chunk_name}.md"
        if not md_path.exists():
            candidates = list((norm_dir / chunk_name).glob("*.md"))
            md_path = candidates[0] if candidates else md_path
        if not md_path.exists():
            for a in actions:
                report_rows.append({"chunk_name": chunk_name, "image_file": a.get("image_file", ""), "action": a.get("action", ""), "status": "md_not_found", "replacements": 0})
            continue
        md = read_text_safely(md_path)
        original = md
        for a in actions:
            action = (a.get("action") or "").strip().lower()
            replacement = "$\\square$" if action in {"replace_square", "square"} else ""
            md, count = replace_image_ref_in_md(md, a.get("image_file", ""), replacement)
            report_rows.append({"chunk_name": chunk_name, "image_file": a.get("image_file", ""), "action": action, "status": "ok" if count else "no_reference_found", "replacements": count})
        if md != original:
            backup = md_path.with_suffix(md_path.suffix + ".bak")
            if not backup.exists():
                shutil.copy2(md_path, backup)
            if args.dry_run:
                pass
            else:
                write_text_safely(md_path, md)
    write_csv(project / "07_reports" / "apply_image_actions_report.csv", report_rows, ["chunk_name", "image_file", "action", "status", "replacements"])
    print(f"Processed {len(report_rows)} image action row(s).")
    if args.dry_run:
        print("Dry run only: no Markdown files were modified.")
    else:
        print("Markdown files updated. Backups end with .md.bak")

# -----------------------------------------------------------------------------
# Obvious scan
# -----------------------------------------------------------------------------

def command_scan_obvious(args) -> None:
    project = project_path_from_args(args)
    norm_dir = project / args.normalized_dir
    rows = []
    for chunk_dir in sorted([p for p in norm_dir.iterdir() if p.is_dir()], key=lambda p: natural_key(p.name)):
        md_path = chunk_dir / f"{chunk_dir.name}.md"
        if not md_path.exists():
            candidates = list(chunk_dir.glob("*.md"))
            md_path = candidates[0] if candidates else md_path
        if not md_path.exists():
            rows.append({"chunk_name": chunk_dir.name, "problem": "missing_md", "detail": "no md file found"})
            continue
        md = read_text_safely(md_path)
        if len(md.strip()) < args.min_chars:
            rows.append({"chunk_name": chunk_dir.name, "problem": "very_short_md", "detail": f"{len(md.strip())} chars"})
        if "�" in md:
            rows.append({"chunk_name": chunk_dir.name, "problem": "replacement_character", "detail": "contains �"})
        remote_refs = [r for r in find_image_refs(md) if is_remote_url(r)]
        if remote_refs:
            rows.append({"chunk_name": chunk_dir.name, "problem": "remote_image_links_remaining", "detail": len(remote_refs)})
        # Missing local images.
        image_files = all_image_files(chunk_dir)
        for ref in find_image_refs(md):
            if is_remote_url(ref):
                continue
            if locate_local_asset(ref, chunk_dir, image_files) is None:
                rows.append({"chunk_name": chunk_dir.name, "problem": "missing_local_image", "detail": ref})
        long_lines = sum(1 for line in md.splitlines() if len(line) > args.long_line_chars)
        if long_lines:
            rows.append({"chunk_name": chunk_dir.name, "problem": "long_lines", "detail": long_lines})
    write_csv(project / "07_reports" / "obvious_mistakes.csv", rows, ["chunk_name", "problem", "detail"])
    print(f"Obvious scan produced {len(rows)} row(s). See 07_reports/obvious_mistakes.csv")


# -----------------------------------------------------------------------------
# Assembly-first book layer and regex handle layer
# -----------------------------------------------------------------------------

def sort_key_for_name(name: str):
    m = re.match(r"^(\d{1,5})__", name)
    if m:
        return (0, int(m.group(1)), name)
    m = re.search(r"p?(\d{1,5})\s*-\s*p?(\d{1,5})", name, flags=re.IGNORECASE)
    if m:
        return (1, int(m.group(1)), name)
    return (9, natural_key(name), name)


def manifest_order(project: Path) -> dict[str, int]:
    rows = read_csv(project / "01_plan" / "upload_manifest.csv")
    order = {}
    for i, r in enumerate(rows):
        aliases = upload_manifest_aliases(r)
        for alias in aliases:
            if alias:
                order[alias] = i
    return order


def strip_uuid_suffix(name: str) -> str:
    return section3_legacy_dialects.strip_uuid_suffix(name)


def strip_task_suffix(name: str) -> str:
    return section3_legacy_dialects.strip_task_suffix(name)


def name_aliases(name: str) -> set[str]:
    return section3_legacy_dialects.name_aliases(name)


def upload_manifest_aliases(row: dict) -> set[str]:
    return section3_legacy_dialects.upload_manifest_aliases(row)


def extract_upload_index(text: str) -> int | None:
    return section3_legacy_dialects.extract_upload_index(text)


def extract_page_range(text: str) -> tuple[int, int] | None:
    return section3_legacy_dialects.extract_page_range(text)


def best_upload_manifest_match(project: Path, chunk_name: str, md_path: Path) -> tuple[int | None, int, str]:
    """Return (manifest_index, score, reason)."""
    rows = read_csv(project / "01_plan" / "upload_manifest.csv")
    return section3_identity_matching.best_upload_manifest_match(rows, chunk_name, md_path)


def strip_known_return_wrappers(name: str) -> str:
    """Strip MinerU/web/client wrappers while preserving our upload name."""
    return section3_legacy_dialects.strip_known_return_wrappers(name)


def upload_name_dialect_aliases(name: str) -> set[str]:
    """Generate upload-name dialect aliases seen in web/client returns."""
    return section3_legacy_dialects.upload_name_dialect_aliases(name)


def return_identity_candidate_names(*names: str) -> set[str]:
    return section3_legacy_dialects.return_identity_candidate_names(*names)


def extract_quality_from_text(text: str) -> str:
    return section3_legacy_dialects.extract_quality_from_text(text)


def fallback_unit_id_from_upload_name(name: str) -> str:
    return section3_legacy_dialects.fallback_unit_id_from_upload_name(name)


def best_upload_manifest_match_from_names(project: Path, names: list[str]) -> tuple[int | None, int, str, set[str]]:
    rows = read_csv(project / "01_plan" / "upload_manifest.csv")
    return section3_identity_matching.best_upload_manifest_match_from_names(rows, names)


def return_identity_manifest_path(project: Path) -> Path:
    return project / "01_plan" / "return_identity_manifest.csv"


def return_identity_report_path(project: Path) -> Path:
    return project / "07_reports" / "return_identity_resolution.csv"


def read_return_identity_rows(project: Path) -> list[dict]:
    return read_csv(return_identity_manifest_path(project))


def write_return_identity_rows(project: Path, rows: list[dict]) -> None:
    write_csv(return_identity_manifest_path(project), rows, RETURN_IDENTITY_FIELDS)
    report_rows = []
    for r in rows:
        report_rows.append({
            "source_path": r.get("source_path", ""),
            "candidate_names": r.get("notes", ""),
            "chosen_upload_name": r.get("upload_name", ""),
            "matched_upload_manifest_row": r.get("match_method", ""),
            "upload_index": r.get("upload_index", ""),
            "unit_id": r.get("unit_id", ""),
            "page_start": r.get("page_start", ""),
            "page_end": r.get("page_end", ""),
            "quality": r.get("quality", ""),
            "confidence": r.get("confidence", ""),
            "status": r.get("status", ""),
        })
    write_csv(return_identity_report_path(project), report_rows, RETURN_IDENTITY_RESOLUTION_FIELDS)


def upsert_return_identity_rows(project: Path, new_rows: list[dict]) -> None:
    rows = read_return_identity_rows(project)
    def key(r: dict) -> tuple[str, str, str]:
        return (str(r.get("source_path", "")), str(r.get("inner_name", "")), str(r.get("return_kind", "")))
    by_key = {key(r): r for r in rows}
    for r in new_rows:
        fixed = {field: r.get(field, "") for field in RETURN_IDENTITY_FIELDS}
        k = key(fixed)
        if k in by_key:
            old = by_key[k]
            old.update({field: value for field, value in fixed.items() if value not in {"", None}})
            old["status"] = fixed.get("status") or old.get("status", "")
        else:
            rows.append(fixed)
            by_key[k] = fixed
    write_return_identity_rows(project, rows)



def to_int_or_none(value) -> int | None:
    return section3_identity_matching.to_int_or_none(value)


def normalized_quality(value: str) -> str:
    return section3_identity_matching.normalized_quality(value)


def upload_row_primary_name(row: dict) -> str:
    return section3_identity_matching.upload_row_primary_name(row)


def upload_row_page_range(row: dict) -> tuple[int, int] | None:
    return section3_identity_matching.upload_row_page_range(row)


def identity_row_page_range(row: dict) -> tuple[int, int] | None:
    return section3_identity_matching.identity_row_page_range(row)


def upload_row_candidate_names(row: dict) -> list[str]:
    return section3_identity_matching.upload_row_candidate_names(row)


def identity_row_candidate_names(row: dict) -> list[str]:
    return section3_identity_matching.identity_row_candidate_names(row)


def score_identity_against_upload(identity_row: dict, upload_row: dict) -> tuple[int, str]:
    return section3_identity_matching.score_identity_against_upload(identity_row, upload_row)


def resolve_project_path(project: Path, value: str) -> Path | None:
    raw = str(value or "").strip()
    if not raw:
        return None
    p = Path(raw)
    if not p.is_absolute():
        p = project / p
    return p


def markdown_chunk_dir_from_path(path: Path) -> Path | None:
    if path.is_dir():
        md = path / f"{path.name}.md"
        if md.exists() or any(path.glob("*.md")):
            return path
    if path.is_file() and path.suffix.lower() == ".md":
        return path.parent
    return None


def normalized_chunk_dir_exists(project: Path, candidate: str | Path) -> Path | None:
    norm = project / "04_normalized_mineru"
    if not norm.exists():
        return None
    values = []
    if isinstance(candidate, Path):
        values.extend([candidate, Path(candidate.name)])
    else:
        raw = str(candidate or "").strip()
        if raw:
            values.extend([Path(raw), Path(sanitize_name(raw))])
            stripped = strip_known_return_wrappers(raw)
            if stripped:
                values.extend([Path(stripped), Path(sanitize_name(stripped))])
    for value in values:
        if str(value) in {"", "."}:
            continue
        paths: list[Path] = []
        if value.is_absolute():
            paths.append(value)
        else:
            paths.append(project / value)
            paths.append(norm / value.name)
        for p in paths:
            chunk_dir = markdown_chunk_dir_from_path(p)
            if chunk_dir is not None and path_is_inside(chunk_dir, norm):
                return chunk_dir
    return None


def return_source_path_exists(project: Path, candidate: str | Path) -> Path | None:
    if isinstance(candidate, Path):
        paths = [candidate]
    else:
        p = resolve_project_path(project, str(candidate or ""))
        paths = [p] if p is not None else []
    for p in paths:
        if p.exists():
            return p
    return None


class IdentityAuthority:
    """Project-local resolver that treats return_identity_manifest.csv as semantic authority."""

    def __init__(self, project: Path):
        self.project = project
        self.upload_rows = read_csv(project / "01_plan" / "upload_manifest.csv")
        self.identity_rows = read_return_identity_rows(project)

    def rows_for_upload(self, upload_row: dict, min_score: int = 200) -> list[tuple[dict, int, str]]:
        matches: list[tuple[dict, int, str]] = []
        for row in self.identity_rows:
            score, reason = score_identity_against_upload(row, upload_row)
            if score >= min_score:
                matches.append((row, score, reason))
        matches.sort(key=lambda item: (-item[1], natural_key(str(item[0].get("normalized_name") or item[0].get("source_path") or ""))))
        return matches

    def best_upload_row_for_identity(self, identity_row: dict, min_score: int = 200) -> tuple[int | None, dict | None, int, str]:
        best_idx: int | None = None
        best_row: dict | None = None
        best_score = 0
        best_reason = "no_match"
        for i, row in enumerate(self.upload_rows):
            score, reason = score_identity_against_upload(identity_row, row)
            if score > best_score:
                best_idx, best_row, best_score, best_reason = i, row, score, reason
        if best_idx is None or best_score < min_score:
            return None, None, best_score, best_reason
        return best_idx, best_row, best_score, best_reason

    def normalized_dir_for_identity_row(self, identity_row: dict) -> Path | None:
        candidates: list[str | Path] = []
        for key in ["normalized_name", "working_name", "upload_name", "return_id"]:
            value = str(identity_row.get(key, "")).strip()
            if value:
                candidates.append(value)
        source = resolve_project_path(self.project, str(identity_row.get("source_path", "")))
        if source is not None:
            candidates.append(source)
            candidates.append(source.parent)
        for candidate in candidates:
            found = normalized_chunk_dir_exists(self.project, candidate)
            if found is not None:
                return found
        return None

    def normalized_for_upload(self, upload_row: dict) -> tuple[str, str, dict | None, int, str]:
        for row, score, reason in self.rows_for_upload(upload_row):
            found = self.normalized_dir_for_identity_row(row)
            if found is not None:
                return "found", rel_to_project(self.project, found), row, score, reason

        norm = self.project / "04_normalized_mineru"
        if norm.exists():
            aliases = return_identity_candidate_names(*upload_row_candidate_names(upload_row))
            scored: list[tuple[int, Path, str]] = []
            for chunk_name, chunk_dir, md_path in find_chunk_markdowns(norm):
                chunk_aliases = return_identity_candidate_names(chunk_name, md_path.name, chunk_dir.name)
                score = 0
                reasons: list[str] = []
                if aliases & chunk_aliases:
                    score += 700
                    reasons.append("alias")
                pr = upload_row_page_range(upload_row)
                cr = extract_page_range(" ".join(chunk_aliases))
                if pr is not None and cr is not None:
                    if pr == cr:
                        score += 350
                        reasons.append("page_range")
                    elif pr[0] == cr[0]:
                        score += 120
                        reasons.append("page_start")
                ui = to_int_or_none(upload_row.get("upload_index", ""))
                cui = extract_upload_index(" ".join(chunk_aliases))
                if ui is not None and cui is not None and ui == cui:
                    score += 300
                    reasons.append("upload_index")
                if score > 0:
                    scored.append((score, chunk_dir, "+".join(reasons) if reasons else "score"))
            if scored:
                scored.sort(key=lambda item: (-item[0], natural_key(str(item[1]))))
                top_score = scored[0][0]
                top = [item for item in scored if item[0] == top_score]
                if len(top) > 1:
                    return "ambiguous", "; ".join(rel_to_project(self.project, item[1]) for item in top[:5]), None, top_score, "normalized_scan_ambiguous"
                return "found", rel_to_project(self.project, scored[0][1]), None, scored[0][0], "normalized_scan:" + scored[0][2]
        return "missing", "", None, 0, "no_match"

    def return_for_upload(self, upload_row: dict) -> tuple[str, str, dict | None, int, str]:
        found_paths: list[tuple[int, Path, dict, str]] = []
        for row, score, reason in self.rows_for_upload(upload_row):
            source = return_source_path_exists(self.project, row.get("source_path", ""))
            if source is not None and not path_is_inside(source, self.project / "04_normalized_mineru"):
                found_paths.append((score, source, row, reason))
        if found_paths:
            found_paths.sort(key=lambda item: (-item[0], natural_key(str(item[1]))))
            top_score = found_paths[0][0]
            top = [item for item in found_paths if item[0] == top_score]
            if len(top) > 1:
                return "ambiguous", "; ".join(rel_to_project(self.project, item[1]) for item in top[:5]), top[0][2], top_score, "return_identity_ambiguous"
            score, path, row, reason = found_paths[0]
            return "found", rel_to_project(self.project, path), row, score, "return_identity:" + reason
        return "missing", "", None, 0, "no_identity_return_path"

    def best_identity_for_chunk(self, chunk_name: str, md_path: Path, min_score: int = 200) -> tuple[dict | None, int, str]:
        aliases = return_identity_candidate_names(chunk_name, md_path.name, md_path.parent.name, rel_to_project(self.project, md_path))
        page_range = extract_page_range(" ".join(sorted(aliases)))
        upload_index = extract_upload_index(" ".join(sorted(aliases)))
        best_row: dict | None = None
        best_score = 0
        best_reason = "no_match"
        for row in self.identity_rows:
            row_aliases = return_identity_candidate_names(*identity_row_candidate_names(row))
            score = 0
            reasons: list[str] = []
            if aliases & row_aliases:
                score += 800
                reasons.append("alias")
            row_range = identity_row_page_range(row)
            if page_range is not None and row_range is not None:
                if page_range == row_range:
                    score += 300
                    reasons.append("page_range")
                elif page_range[0] == row_range[0]:
                    score += 120
                    reasons.append("page_start")
            row_ui = to_int_or_none(row.get("upload_index", ""))
            if upload_index is not None and row_ui is not None and upload_index == row_ui:
                score += 300
                reasons.append("upload_index")
            found = self.normalized_dir_for_identity_row(row)
            if found is not None and found == md_path.parent:
                score += 250
                reasons.append("normalized_path")
            if score > best_score:
                best_row, best_score, best_reason = row, score, "+".join(reasons) if reasons else "score"
        if best_row is None or best_score < min_score:
            return None, best_score, best_reason
        return best_row, best_score, best_reason

    def normalized_for_return_source(self, source: Path) -> Path | None:
        names = [source.name, source.stem if source.is_file() else source.name, strip_known_return_wrappers(source.name)]
        idx, score, _reason, _candidates = best_upload_manifest_match_from_names(self.project, names)
        if idx is not None and score >= 200 and 0 <= idx < len(self.upload_rows):
            status, path, _row, _score, _reason = self.normalized_for_upload(self.upload_rows[idx])
            if status == "found":
                found = resolve_project_path(self.project, path)
                if found is not None and found.exists():
                    return found

        source_aliases = return_identity_candidate_names(*names)
        scored: list[tuple[int, Path]] = []
        for row in self.identity_rows:
            row_aliases = return_identity_candidate_names(*identity_row_candidate_names(row))
            score = 0
            if source_aliases & row_aliases:
                score += 800
            source_range = extract_page_range(" ".join(sorted(source_aliases)))
            row_range = identity_row_page_range(row)
            if source_range is not None and row_range is not None and source_range == row_range:
                score += 300
            source_ui = extract_upload_index(" ".join(sorted(source_aliases)))
            row_ui = to_int_or_none(row.get("upload_index", ""))
            if source_ui is not None and row_ui is not None and source_ui == row_ui:
                score += 300
            if score <= 0:
                continue
            found = self.normalized_dir_for_identity_row(row)
            if found is not None:
                scored.append((score, found))
        if scored:
            scored.sort(key=lambda item: (-item[0], natural_key(str(item[1]))))
            return scored[0][1]

        fallback = normalized_chunk_dir_exists(self.project, possible_return_key(source))
        if fallback is not None:
            return fallback
        return None


def make_return_identity_row(
    project: Path,
    *,
    candidate_names: list[str],
    return_kind: str,
    source_path: str,
    return_name: str = "",
    return_container: str = "",
    inner_name: str = "",
    working_name: str = "",
    normalized_name: str = "",
    status: str = "seen",
    extra_notes: str = "",
) -> dict:
    idx, score, reason, candidates = best_upload_manifest_match_from_names(project, candidate_names)
    upload_rows = read_csv(project / "01_plan" / "upload_manifest.csv")
    if idx is not None and 0 <= idx < len(upload_rows):
        row = upload_rows[idx]
        upload_name = row.get("chunk_id", "") or row.get("expected_pdf_name", "")
        return {
            "return_id": upload_name or working_name or return_name,
            "upload_name": upload_name,
            "return_name": return_name,
            "return_container": return_container,
            "return_kind": return_kind,
            "inner_name": inner_name,
            "source_path": source_path,
            "working_name": working_name,
            "normalized_name": normalized_name,
            "upload_index": row.get("upload_index", ""),
            "unit_id": row.get("unit_id", ""),
            "page_start": row.get("pdf_start", ""),
            "page_end": row.get("pdf_end", ""),
            "quality": row.get("quality", ""),
            "match_method": f"upload_manifest:{reason}",
            "confidence": str(score),
            "status": status,
            "notes": "; ".join([x for x in [extra_notes, "candidates=" + "|".join(sorted(candidates)[:40])] if x]),
        }

    joined = " ".join(candidate_names)
    candidate = strip_known_return_wrappers(candidate_names[0] if candidate_names else working_name or return_name)
    page_range = extract_page_range(joined)
    upload_index = extract_upload_index(joined)
    quality = extract_quality_from_text(joined)
    page_start, page_end = (page_range if page_range else ("", ""))
    return {
        "return_id": candidate or working_name or return_name,
        "upload_name": candidate,
        "return_name": return_name,
        "return_container": return_container,
        "return_kind": return_kind,
        "inner_name": inner_name,
        "source_path": source_path,
        "working_name": working_name,
        "normalized_name": normalized_name,
        "upload_index": f"{upload_index:03d}" if isinstance(upload_index, int) else "",
        "unit_id": fallback_unit_id_from_upload_name(candidate),
        "page_start": page_start,
        "page_end": page_end,
        "quality": quality,
        "match_method": "parsed_without_upload_manifest" if candidate else "unresolved",
        "confidence": "120" if page_range else "20",
        "status": status,
        "notes": "; ".join([x for x in [extra_notes, "candidates=" + "|".join(sorted(candidates)[:40])] if x]),
    }


def record_return_identity_from_ingest_rows(project: Path, rows: list[dict]) -> None:
    identity_rows = []
    for r in rows:
        source_path = str(r.get("source_path", ""))
        dest_path = str(r.get("dest_path", ""))
        kind = str(r.get("kind", ""))
        if not source_path and not dest_path:
            continue
        outer = source_path.split("!", 1)[0] if "!" in source_path else source_path
        inner = source_path.split("!", 1)[1] if "!" in source_path else ""
        names = [Path(outer).name, Path(dest_path).name if dest_path else "", Path(dest_path).parent.name if dest_path else "", Path(inner).name if inner else ""]
        working = Path(dest_path).name if dest_path else ""
        identity_rows.append(make_return_identity_row(
            project,
            candidate_names=[n for n in names if n],
            return_kind=kind,
            source_path=source_path,
            return_name=Path(outer).name if outer else source_path,
            return_container=Path(outer).name if outer else "",
            inner_name=Path(inner).name if inner else "",
            working_name=working,
            normalized_name="",
            status=str(r.get("status", "seen")),
            extra_notes=str(r.get("note", "")),
        ))
    if identity_rows:
        upsert_return_identity_rows(project, identity_rows)


def record_return_identity_from_normalized_web(project: Path, status_rows: list[dict]) -> None:
    rows = []
    for r in status_rows:
        src = Path(str(r.get("source_file", "")))
        out = Path(str(r.get("output_folder", ""))) if r.get("output_folder") else Path("")
        names = [src.name, src.parent.name, out.name if str(out) else ""]
        rows.append(make_return_identity_row(
            project,
            candidate_names=[n for n in names if n],
            return_kind="web_normalized",
            source_path=str(src),
            return_name=src.name,
            return_container=src.parent.name,
            inner_name=src.name,
            working_name=out.name if str(out) else str(r.get("clean_name", "")),
            normalized_name=out.name if str(out) else "",
            status=str(r.get("status", "normalized")),
            extra_notes="from normalize-web",
        ))
    if rows:
        upsert_return_identity_rows(project, rows)


def record_return_identity_from_normalized_client(project: Path, status_rows: list[dict]) -> None:
    rows = []
    for r in status_rows:
        src = Path(str(r.get("source_folder", "")))
        out = Path(str(r.get("output_folder", ""))) if r.get("output_folder") else Path("")
        names = [src.name, out.name if str(out) else ""]
        rows.append(make_return_identity_row(
            project,
            candidate_names=[n for n in names if n],
            return_kind="client_normalized",
            source_path=str(src),
            return_name=src.name,
            return_container=src.name,
            inner_name="full.md",
            working_name=out.name if str(out) else str(r.get("clean_name", "")),
            normalized_name=out.name if str(out) else "",
            status=str(r.get("status", "normalized")),
            extra_notes="from normalize-client",
        ))
    if rows:
        upsert_return_identity_rows(project, rows)


def best_return_identity_match(project: Path, chunk_name: str, md_path: Path) -> tuple[dict | None, int, str]:
    authority = IdentityAuthority(project)
    if not authority.identity_rows:
        return None, 0, "no_return_identity_manifest"
    return authority.best_identity_for_chunk(chunk_name, md_path)



# -----------------------------------------------------------------------------
# MinerU API + evidence preservation
# -----------------------------------------------------------------------------

MINERU_API_BASE_URL = "https://mineru.net"


def mineru_data_id_from_upload_row(row: dict) -> str:
    raw = str(row.get("chunk_id") or Path(str(row.get("expected_pdf_name", ""))).stem or row.get("upload_index") or "").strip()
    raw = re.sub(r"\.pdf$", "", raw, flags=re.IGNORECASE)
    data_id = re.sub(r"[^A-Za-z0-9_.-]+", "_", raw).strip("._-")
    if not data_id:
        data_id = f"upload_{str(row.get('upload_index') or '000').strip()}"
    if len(data_id) > 128:
        digest = hashlib.sha1(data_id.encode("utf-8", errors="ignore")).hexdigest()[:10]
        data_id = data_id[:117].rstrip("._-") + "_" + digest
    return data_id


def mineru_api_jobs_path(project: Path) -> Path:
    return project / "07_reports" / "mineru_api_jobs.csv"


def mineru_api_results_path(project: Path) -> Path:
    return project / "07_reports" / "mineru_api_results.csv"


def mineru_api_fetch_report_path(project: Path) -> Path:
    return project / "07_reports" / "mineru_api_fetch_report.csv"


def mineru_api_root(project: Path) -> Path:
    return project / "03_return_inbox" / "api"


def looks_like_token_value(value: str) -> bool:
    value = str(value or "").strip()
    if len(value) < 40:
        return False
    if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value):
        return False
    return True


def token_fingerprint(token: str) -> str:
    return hashlib.sha256(str(token).encode("utf-8", errors="replace")).hexdigest()[:12]


def mineru_token_usage_path(project: Path) -> Path:
    return project / "07_reports" / "mineru_token_usage.csv"


def mineru_token_status_path(project: Path) -> Path:
    return project / "07_reports" / "mineru_token_status.csv"


def require_mineru_token(args) -> str:
    token_value = str(getattr(args, "token_value", "") or "").strip()
    if token_value:
        return token_value
    token_file_value = str(getattr(args, "token_file", "") or "").strip()
    if token_file_value:
        token_file = Path(token_file_value).expanduser()
        if token_file.exists():
            return read_text_safely(token_file).strip()
        raise SystemExit(f"MinerU token file not found: {token_file}")
    env_name = str(getattr(args, "token_env", "MINERU_API_TOKEN") or "MINERU_API_TOKEN").strip()
    token = os.environ.get(env_name, "").strip()
    if not token:
        if looks_like_token_value(env_name):
            raise SystemExit(
                "It looks like the token value was entered where an environment variable name was expected. "
                "Use --token-value for a one-off CLI run, or set an environment variable named MINERU_API_TOKEN. "
                "PowerShell current session example: $env:MINERU_API_TOKEN = 'paste_token_here'."
            )
        raise SystemExit(
            f"MinerU API token not found in environment variable {env_name}. "
            "Set it outside the project, then rerun. PowerShell current session example: "
            "$env:MINERU_API_TOKEN = 'paste_token_here'. The token is never written to project files."
        )
    return token


def mineru_token_source(args) -> str:
    if str(getattr(args, "token_value", "") or "").strip():
        return "token_value_runtime"
    if str(getattr(args, "token_file", "") or "").strip():
        return "token_file"
    return "environment"


def mineru_token_label(args, token: str) -> str:
    explicit = str(getattr(args, "token_label", "") or "").strip()
    if explicit:
        return sanitize_name(explicit)
    if mineru_token_source(args) == "environment":
        return sanitize_name(str(getattr(args, "token_env", "MINERU_API_TOKEN") or "MINERU_API_TOKEN"))
    return "token_" + token_fingerprint(token)[:8]


def safe_int(value, default: int = 0) -> int:
    try:
        return int(float(str(value).strip()))
    except Exception:
        return default


def estimate_pages_from_job_rows(job_rows: list[dict]) -> int:
    return sum(safe_int(row.get("estimated_pages", row.get("page_count", 0)), 0) for row in job_rows)


def write_token_usage_row(project: Path, args, token: str, job_rows: list[dict]) -> None:
    submitted = [
        row for row in job_rows
        if str(row.get("submit_status", "")) != "dry_run" and str(row.get("upload_status", "")).startswith("uploaded")
    ]
    if not submitted:
        return
    token_hash = token_fingerprint(token)
    token_label = mineru_token_label(args, token)
    existing = read_csv(mineru_token_usage_path(project))
    previous = sum(safe_int(row.get("submitted_pages", 0), 0) for row in existing if row.get("token_hash") == token_hash)
    pages = estimate_pages_from_job_rows(submitted)
    limit = safe_int(getattr(args, "token_page_limit", 1000), 1000)
    used = previous + pages
    remaining = max(0, limit - used)
    expires_on = str(getattr(args, "token_expires_on", "") or "").strip()
    row = {
        "run_id": f"token_usage_{time.strftime('%Y%m%d_%H%M%S')}",
        "token_label": token_label,
        "token_hash": token_hash,
        "token_source": mineru_token_source(args),
        "token_env": str(getattr(args, "token_env", "MINERU_API_TOKEN") or "MINERU_API_TOKEN"),
        "submitted_files": len(submitted),
        "submitted_pages": pages,
        "tracked_page_limit": limit,
        "previously_tracked_pages": previous,
        "estimated_pages_used_for_token": used,
        "estimated_remaining_pages": remaining,
        "expires_on": expires_on,
        "created_at": current_timestamp(),
        "notes": "Local estimate only. MinerU docs describe a 1000-page high-priority quota per account/day; check MinerU dashboard for authoritative remaining quota.",
    }
    write_csv(mineru_token_usage_path(project), existing + [row], MINERU_TOKEN_USAGE_FIELDS)
    write_token_status(project)


def write_token_status(project: Path) -> list[dict]:
    usage = read_csv(mineru_token_usage_path(project))
    grouped: dict[str, dict] = {}
    for row in usage:
        key = row.get("token_hash", "") or row.get("token_label", "")
        if not key:
            continue
        item = grouped.setdefault(key, {
            "token_label": row.get("token_label", ""),
            "token_hash": row.get("token_hash", ""),
            "tracked_page_limit": safe_int(row.get("tracked_page_limit", 1000), 1000),
            "tracked_pages_used": 0,
            "estimated_remaining_pages": "",
            "expires_on": row.get("expires_on", ""),
            "latest_created_at": "",
            "notes": "Local estimate only; official MinerU dashboard/API management page is authoritative.",
        })
        item["tracked_pages_used"] = safe_int(item.get("tracked_pages_used", 0), 0) + safe_int(row.get("submitted_pages", 0), 0)
        if row.get("created_at", "") >= item.get("latest_created_at", ""):
            item["latest_created_at"] = row.get("created_at", "")
            if row.get("expires_on"):
                item["expires_on"] = row.get("expires_on", "")
            item["tracked_page_limit"] = safe_int(row.get("tracked_page_limit", item["tracked_page_limit"]), item["tracked_page_limit"])
    rows = []
    for item in grouped.values():
        limit = safe_int(item.get("tracked_page_limit", 1000), 1000)
        used = safe_int(item.get("tracked_pages_used", 0), 0)
        item["estimated_remaining_pages"] = max(0, limit - used)
        rows.append(item)
    rows.sort(key=lambda r: (r.get("token_label", ""), r.get("token_hash", "")))
    write_csv(mineru_token_status_path(project), rows, MINERU_TOKEN_STATUS_FIELDS)
    return rows


def command_mineru_api_token_status(args) -> None:
    project = project_path_from_args(args)
    rows = write_token_status(project)
    print(f"Token status rows: {len(rows)}")
    print(f"Status: {mineru_token_status_path(project)}")
    for row in rows:
        print(f"- {row.get('token_label')}: used {row.get('tracked_pages_used')}/{row.get('tracked_page_limit')}, estimated remaining {row.get('estimated_remaining_pages')}")


def mineru_api_headers(token: str, content_type: str = "application/json") -> dict[str, str]:
    headers = {"Authorization": f"Bearer {token}", "Accept": "*/*"}
    if content_type:
        headers["Content-Type"] = content_type
    return headers


def http_json_request(method: str, url: str, token: str, payload: dict | None = None, timeout: int = 90) -> tuple[int, dict]:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = Request(url, data=data, headers=mineru_api_headers(token), method=method.upper())
    try:
        with urlopen(req, timeout=timeout) as response:
            body = response.read().decode("utf-8", errors="replace")
            try:
                parsed = json.loads(body) if body.strip() else {}
            except Exception:
                parsed = {"raw_body": body}
            return int(getattr(response, "status", 200)), parsed
    except Exception as e:
        status = int(getattr(e, "code", 0) or 0)
        body = ""
        try:
            body = e.read().decode("utf-8", errors="replace")  # type: ignore[attr-defined]
        except Exception:
            pass
        try:
            parsed = json.loads(body) if body.strip() else {}
        except Exception:
            parsed = {"raw_body": body}
        parsed.setdefault("error", repr(e))
        return status, parsed


def http_put_file(upload_url: str, file_path: Path, timeout: int = 900) -> tuple[int, str]:
    try:
        import requests  # type: ignore
        with file_path.open("rb") as f:
            response = requests.put(upload_url, data=f, timeout=timeout)
        return int(response.status_code), response.text[:500]
    except ImportError:
        try:
            data = file_path.read_bytes()
            req = Request(upload_url, data=data, method="PUT", headers={})
            with urlopen(req, timeout=timeout) as response:
                body = response.read().decode("utf-8", errors="replace")
                return int(getattr(response, "status", 200)), body[:500]
        except Exception as e:
            return int(getattr(e, "code", 0) or 0), repr(e)
    except Exception as e:
        return int(getattr(e, "response", None).status_code) if getattr(e, "response", None) is not None else 0, repr(e)


def upload_pdf_path_for_manifest_row(project: Path, row: dict) -> Path | None:
    expected = str(row.get("expected_pdf_name") or "").strip()
    batch_id = str(row.get("batch_id") or "").strip()
    if expected:
        direct = project / "02_upload_queue" / batch_id / expected if batch_id else project / "02_upload_queue" / expected
        if direct.exists():
            return direct
        matches = list((project / "02_upload_queue").rglob(expected))
        if matches:
            return sorted(matches, key=lambda p: natural_key(str(p)))[0]
    chunk_id = str(row.get("chunk_id") or "").strip()
    if chunk_id:
        matches = list((project / "02_upload_queue").rglob(chunk_id + ".pdf"))
        if matches:
            return sorted(matches, key=lambda p: natural_key(str(p)))[0]
    return None




def section2_upload_pdf_status_for_manifest_row(project: Path, row: dict) -> tuple[str, str]:
    """Return (status, suffix) for the Section 2 upload-queue PDF backing this chunk.

    Section 3 coverage is scoped by the Section 2 upload scheme. A missing return
    is retryable through the API only when the local chunk PDF still exists.
    """
    expected = section3_expected_pdf_suffix(row) if "section3_expected_pdf_suffix" in globals() else str(row.get("expected_pdf_name") or "")
    pdf_path = upload_pdf_path_for_manifest_row(project, row)
    if pdf_path is not None and pdf_path.exists():
        return "available", section3_group_suffix(project, pdf_path) if "section3_group_suffix" in globals() else rel_to_project(project, pdf_path)
    if expected:
        return "missing", expected
    return "unknown", ""


def section2_upload_scope_status(project: Path, rows: list[dict] | None = None) -> dict:
    """Summarise whether Section 3 can rely on the Section 2 upload queue."""
    rows = rows if rows is not None else section3_upload_rows(project)
    total = len(rows)
    available = 0
    missing = 0
    unknown = 0
    for row in rows:
        status, _suffix = section2_upload_pdf_status_for_manifest_row(project, row)
        if status == "available":
            available += 1
        elif status == "missing":
            missing += 1
        else:
            unknown += 1
    if not rows:
        state = "missing_upload_manifest"
    elif missing:
        state = "partial_upload_queue"
    elif unknown:
        state = "unknown_upload_queue"
    else:
        state = "complete_upload_queue"
    return {
        "upload_manifest_rows": total,
        "upload_pdf_available": available,
        "upload_pdf_missing": missing,
        "upload_pdf_unknown": unknown,
        "upload_scope_status": state,
    }


# -----------------------------------------------------------------------------
# Section 3 MinerU upload partition / API planning / recovery
# -----------------------------------------------------------------------------

def section3_partition_profile_path(project: Path) -> Path:
    return project / "01_plan" / "section3_partition_profile.json"


def section3_upload_partition_plan_path(project: Path) -> Path:
    return project / "01_plan" / "section3_upload_partition_plan.csv"


def section3_api_token_pool_path(project: Path) -> Path:
    return project / "01_plan" / "section3_api_token_pool.csv"


def section3_chunk_page_range_handles_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_chunk_page_range_handles.csv"


def section3_api_refetch_plan_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_api_refetch_plan.csv"


def section3_token_registry_path(project: Path) -> Path:
    return project / "01_plan" / "section3_api_token_registry.csv"


def section3_api_campaign_plan_path(project: Path) -> Path:
    return project / "01_plan" / "section3_api_campaign_plan.csv"


def section3_token_chunk_assignments_path(project: Path) -> Path:
    return project / "01_plan" / "section3_token_chunk_assignments.csv"


def section3_api_request_batch_plan_path(project: Path) -> Path:
    return project / "01_plan" / "section3_api_request_batch_plan.csv"


def section3_api_request_batch_chunks_path(project: Path) -> Path:
    return project / "01_plan" / "section3_api_request_batch_chunks.csv"


def section3_api_task_state_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_api_task_state.csv"


def section3_api_page_coverage_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_api_page_coverage.csv"


def section3_api_recovery_classes_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_api_recovery_classes.csv"


def section3_api_run_preview_path(project: Path) -> Path:
    return section3_reports_dir(project) / "section3_api_run_preview.csv"


def section3_quality_chunk_profile(quality: str, args=None) -> tuple[int, int]:
    """Return (target_pages_per_chunk, max_pages_per_chunk)."""
    q = str(quality or "moderate").strip().lower()
    defaults = {
        "noisy": (20, 40),
        "moderate": (40, 80),
        "pristine": (60, 100),
    }
    target, max_pages = defaults.get(q, defaults["moderate"])
    if args is not None:
        if q == "noisy":
            target = int(getattr(args, "noisy_pages", target) or target)
            max_pages = int(getattr(args, "noisy_max_pages", max_pages) or max_pages)
        elif q == "pristine":
            target = int(getattr(args, "pristine_pages", target) or target)
            max_pages = int(getattr(args, "pristine_max_pages", max_pages) or max_pages)
        else:
            target = int(getattr(args, "moderate_pages", target) or target)
            max_pages = int(getattr(args, "moderate_max_pages", max_pages) or max_pages)
    target = max(1, min(200, target))
    max_pages = max(target, min(200, max_pages))
    return target, max_pages


def section3_default_partition_profile(project: Path, pdf_path: Path, page_count: int, args=None) -> dict:
    noisy_target, noisy_max = section3_quality_chunk_profile("noisy", args)
    moderate_target, moderate_max = section3_quality_chunk_profile("moderate", args)
    pristine_target, pristine_max = section3_quality_chunk_profile("pristine", args)
    return {
        "schema_version": SECTION3_PARTITION_PROFILE_SCHEMA_VERSION,
        "pipeline_version": pipeline_version(),
        "created_at": current_timestamp(),
        "source_pdf": rel_to_project(project, pdf_path),
        "profile_name": str(getattr(args, "profile_name", "api_safe_default") or "api_safe_default") if args is not None else "api_safe_default",
        "page_numbering": {
            "base": "pdf_page_index_1_based",
            "source_page_start": 1,
            "source_page_end": page_count,
        },
        "quality_chunk_profiles": {
            "noisy": {"target_pages_per_chunk": noisy_target, "max_pages_per_chunk": noisy_max, "reason": "high OCR/layout risk"},
            "moderate": {"target_pages_per_chunk": moderate_target, "max_pages_per_chunk": moderate_max, "reason": "normal risk"},
            "pristine": {"target_pages_per_chunk": pristine_target, "max_pages_per_chunk": pristine_max, "reason": "low risk"},
        },
        "absolute_limits": {
            "max_pages_per_file": 200,
            "max_mb_per_file": 200,
            "max_files_per_api_request": 50,
        },
        "batch_policy": {
            "target_pages_per_api_batch": int(getattr(args, "target_pages_per_api_batch", 200) or 200) if args is not None else 200,
            "max_pages_per_api_batch": int(getattr(args, "max_pages_per_api_batch", 240) or 240) if args is not None else 240,
            "max_files_per_api_batch": 50,
            "do_not_overload_mineru": True,
        },
        "section2_guidance": {
            "use_chapter_boundaries_when_possible": True,
            "allow_cross_chapter_chunks": True,
            "record_nearest_chapter_boundary": True,
            "source_plan": "01_plan/chapter_plan.csv",
        },
    }


def section3_chapter_units_for_overlap(project: Path) -> list[dict]:
    rows = read_csv(project / "01_plan" / "chapter_plan.csv")
    out: list[dict] = []
    for r in rows:
        try:
            start = int(float(str(r.get("pdf_start", "")).strip()))
            end = int(float(str(r.get("pdf_end", "")).strip()))
        except Exception:
            continue
        if start <= end:
            out.append({
                "unit_id": str(r.get("unit_id") or r.get("title") or "").strip(),
                "title": str(r.get("title") or "").strip(),
                "start": start,
                "end": end,
            })
    out.sort(key=lambda r: (int(r["start"]), int(r["end"])))
    return out


def section3_overlap_guidance(project: Path, start: int, end: int) -> tuple[str, str, str, str]:
    units = section3_chapter_units_for_overlap(project)
    overlaps = [u for u in units if int(u["start"]) <= end and int(u["end"]) >= start]
    if not overlaps:
        return "", "", "", ""
    first = str(overlaps[0].get("unit_id", ""))
    last = str(overlaps[-1].get("unit_id", ""))
    crosses = "yes" if len({str(u.get("unit_id", "")) for u in overlaps}) > 1 else "no"
    boundaries = []
    for u in units:
        s = int(u["start"])
        if start <= s <= end and s != start:
            boundaries.append(f"{u.get('unit_id','')}@p{s:04d}")
    nearest = ";".join(boundaries[:4])
    return first, last, crosses, nearest


def section3_assign_partition_batches(rows: list[dict], target_pages: int = 200, max_pages: int = 240) -> None:
    batch_no = 1
    current_pages = 0
    current_count = 0
    for row in rows:
        pages = safe_int(row.get("page_count"), 0)
        if current_count and (current_pages + pages > max_pages or current_pages >= target_pages):
            batch_no += 1
            current_pages = 0
            current_count = 0
        row["batch_id"] = f"batch_{batch_no:03d}"
        current_pages += pages
        current_count += 1


def section3_upload_partition_risk_rows(project: Path, partition_rows: list[dict]) -> list[dict]:
    meta = section3_report_meta()
    groups: dict[tuple[str, str], dict] = {}
    for row in partition_rows:
        risk_status = str(row.get("risk_status", "") or "safe")
        reason = str(row.get("risk_reason_code", "") or ("NONE" if risk_status == "safe" else "UNKNOWN"))
        key = (risk_status, reason)
        g = groups.setdefault(key, {
            **meta,
            "risk_group_id": "",
            "risk_status": risk_status,
            "risk_reason_code": reason,
            "chunk_count": 0,
            "total_pages": 0,
            "largest_chunk_pages": 0,
            "largest_chunk_id": "",
            "total_pdf_bytes": 0,
            "_chunks": [],
            "recommended_fix": "",
        })
        pages = safe_int(row.get("page_count"), 0)
        size = safe_int(row.get("pdf_size_bytes"), 0)
        g["chunk_count"] = safe_int(g.get("chunk_count"), 0) + 1
        g["total_pages"] = safe_int(g.get("total_pages"), 0) + pages
        g["total_pdf_bytes"] = safe_int(g.get("total_pdf_bytes"), 0) + size
        if pages > safe_int(g.get("largest_chunk_pages"), 0):
            g["largest_chunk_pages"] = pages
            g["largest_chunk_id"] = row.get("chunk_id", "")
        g["_chunks"].append(str(row.get("chunk_id", "")))
    out = []
    for idx, (_key, row) in enumerate(sorted(groups.items(), key=lambda kv: natural_key("|".join(kv[0]))), start=1):
        chunks = [c for c in row.pop("_chunks", []) if c]
        row["risk_group_id"] = f"RISK{idx:03d}"
        row["affected_chunk_ids"] = ";".join(chunks[:20]) + (";..." if len(chunks) > 20 else "")
        reason = str(row.get("risk_reason_code", ""))
        if reason in {"OVERSIZED_PAGE_COUNT", "OVERSIZED_FILE_SIZE"}:
            row["recommended_fix"] = "rebuild Section 3 upload partition with smaller per-file chunk limit"
        elif reason == "CROSSES_SECTION2_BOUNDARY":
            row["recommended_fix"] = "usually acceptable; Section 2 remains virtual structure for assembly"
        elif reason == "PDF_MISSING":
            row["recommended_fix"] = "recreate Section 3 upload PDFs"
        else:
            row["recommended_fix"] = "none"
        out.append(row)
    return out


def section3_write_upload_partition_reports(project: Path, partition_rows: list[dict], source_command: str) -> None:
    write_csv(section3_upload_partition_plan_path(project), partition_rows, SECTION3_UPLOAD_PARTITION_FIELDS)
    risk_path = section3_reports_dir(project) / "section3_upload_partition_risk.csv"
    write_csv(risk_path, section3_upload_partition_risk_rows(project, partition_rows), SECTION3_UPLOAD_PARTITION_RISK_FIELDS)
    section3_write_report_registry(project, [section3_upload_partition_plan_path(project), risk_path], source_command)


def section3_make_upload_manifest_from_partitions(project: Path, partition_rows: list[dict]) -> list[dict]:
    upload_rows: list[dict] = []
    for idx, row in enumerate(partition_rows, start=1):
        chunk_id = str(row.get("chunk_id", ""))
        pdf_name = Path(str(row.get("pdf_output_suffix", ""))).name
        upload_rows.append({
            "upload_index": f"{idx:03d}",
            "batch_id": str(row.get("batch_id", "")),
            "chunk_id": chunk_id,
            "unit_id": chunk_id,
            "title": f"MinerU upload pages {row.get('source_page_start')}-{row.get('source_page_end')}",
            "pdf_start": row.get("source_page_start", ""),
            "pdf_end": row.get("source_page_end", ""),
            "page_count": row.get("page_count", ""),
            "quality": row.get("quality_tier", ""),
            "expected_pdf_name": pdf_name,
            "process_status": "queued",
            "upload_method": "api",
            "api_task_id": "",
            "api_state": "",
            "api_error": "",
            "return_path": "",
            "normalized_path": "",
        })
    return upload_rows


def command_section3_build_upload_partitions(args) -> None:
    """Create MinerU-safe physical upload PDF partitions. Section 2 remains virtual book structure."""
    pymupdf = import_pymupdf()
    project = project_path_from_args(args)
    ensure_minimal_manifest(project, book_id=getattr(args, "book_id", ""))
    pdf_path = get_source_pdf(project, getattr(args, "pdf", None))
    doc = pymupdf.open(str(pdf_path))
    page_count = len(doc)
    start = max(1, int(getattr(args, "start_page", 1) or 1))
    end = int(getattr(args, "end_page", 0) or page_count)
    if start < 1 or end > page_count or start > end:
        raise SystemExit(f"Invalid page range {start}-{end}; source PDF has {page_count} pages.")
    quality = str(getattr(args, "quality", "moderate") or "moderate").strip().lower()
    target_pages, max_pages = section3_quality_chunk_profile(quality, args)
    target_batch_pages = int(getattr(args, "target_pages_per_api_batch", 200) or 200)
    max_batch_pages = int(getattr(args, "max_pages_per_api_batch", 240) or 240)
    prefix = sanitize_name(str(getattr(args, "prefix", "mineru") or "mineru")).lower()
    overwrite = bool(getattr(args, "overwrite", False))
    plan_only = bool(getattr(args, "plan_only", False))
    upload_dir = project / "02_upload_queue"
    if upload_dir.exists() and overwrite and not plan_only:
        shutil.rmtree(upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    write_json_safely(section3_partition_profile_path(project), section3_default_partition_profile(project, pdf_path, page_count, args))

    partition_rows: list[dict] = []
    meta = section3_report_meta()
    page_ranges = split_ranges(start, end, target_pages)
    for idx, (a, b) in enumerate(page_ranges, start=1):
        pages = b - a + 1
        expected_stem = f"{idx:03d}__{prefix}_p{a:04d}-p{b:04d}__{quality}"
        pdf_name = expected_stem + ".pdf"
        # batch_id is assigned after rows are built; keep suffix updated later.
        first_unit, last_unit, crosses, nearest = section3_overlap_guidance(project, a, b)
        risk_status = "safe"
        risk_reason = ""
        if pages > 200:
            risk_status = "unsafe_exceeds_page_limit"
            risk_reason = "OVERSIZED_PAGE_COUNT"
        elif pages > max_pages:
            risk_status = "warning_large_chunk"
            risk_reason = "OVERSIZED_PAGE_COUNT"
        elif crosses == "yes":
            risk_status = "warning_crosses_boundary"
            risk_reason = "CROSSES_SECTION2_BOUNDARY"
        row = {
            **meta,
            "partition_id": f"P{idx:04d}",
            "chunk_id": expected_stem,
            "source_pdf": rel_to_project(project, pdf_path),
            "source_page_start": a,
            "source_page_end": b,
            "page_count": pages,
            "quality_tier": quality,
            "target_pages_per_chunk": target_pages,
            "max_pages_per_chunk": max_pages,
            "pdf_output_suffix": "",
            "pdf_exists": "false",
            "pdf_size_bytes": 0,
            "partition_reason": "initial_partition",
            "section2_start_unit_id": first_unit,
            "section2_end_unit_id": last_unit,
            "crosses_section2_boundary": crosses,
            "nearest_section2_boundary": nearest,
            "risk_status": risk_status,
            "risk_reason_code": risk_reason,
            "status": "planned",
            "_pdf_name": pdf_name,
            "_start": a,
            "_end": b,
        }
        partition_rows.append(row)
    section3_assign_partition_batches(partition_rows, target_pages=target_batch_pages, max_pages=max_batch_pages)

    for row in partition_rows:
        pdf_name = str(row.pop("_pdf_name"))
        batch_id = str(row.get("batch_id", "batch_001"))
        out_pdf = upload_dir / batch_id / pdf_name
        row["pdf_output_suffix"] = rel_to_project(project, out_pdf)
        if not plan_only:
            if out_pdf.exists() and not overwrite:
                pass
            else:
                split_pdf_range(doc, int(row.pop("_start", row["source_page_start"])), int(row.pop("_end", row["source_page_end"])), out_pdf)
        else:
            row.pop("_start", None)
            row.pop("_end", None)
        row["pdf_exists"] = "true" if out_pdf.exists() else "false"
        row["pdf_size_bytes"] = file_size_safely(out_pdf)
        row["status"] = "pdf_created" if out_pdf.exists() else ("planned" if plan_only else "pdf_missing")
    doc.close()

    section3_write_upload_partition_reports(project, partition_rows, "section3-build-upload-partitions")
    upload_rows = section3_make_upload_manifest_from_partitions(project, partition_rows)
    fields = ["upload_index", "batch_id", "chunk_id", "unit_id", "title", "pdf_start", "pdf_end", "page_count", "quality", "expected_pdf_name", "process_status", "upload_method", "api_task_id", "api_state", "api_error", "return_path", "normalized_path"]
    write_csv(project / "01_plan" / "upload_manifest.csv", upload_rows, fields)
    section3_write_return_status_reports(project, source_command="section3-build-upload-partitions")
    print(f"Created Section 3 MinerU upload partition plan with {len(partition_rows)} chunk(s).")
    print(f"Upload partition plan: {section3_upload_partition_plan_path(project)}")
    print(f"Upload manifest: {project / '01_plan' / 'upload_manifest.csv'}")
    print(f"Upload queue: {upload_dir}")


def section3_selected_page_count(row: dict) -> int:
    return section3_api_selected_page_count(row)


def section3_limit_selected_by_token_budget(selected: list[tuple[int, dict, Path, str]], args) -> list[tuple[int, dict, Path, str]]:
    budget = safe_int(getattr(args, "token_page_budget", 0), 0)
    if budget <= 0:
        return selected
    out: list[tuple[int, dict, Path, str]] = []
    pages_used = 0
    for item in selected:
        pages = section3_selected_page_count(item[1])
        if pages <= 0:
            pages = 1
        if pages_used + pages > budget:
            continue
        out.append(item)
        pages_used += pages
    return out


def section3_group_selected_into_api_requests(
    selected: list[tuple[int, dict, Path, str]],
    *,
    max_files: int = 50,
    target_pages: int = 200,
    max_pages: int = 240,
) -> list[list[tuple[int, dict, Path, str]]]:
    groups: list[list[tuple[int, dict, Path, str]]] = []
    current: list[tuple[int, dict, Path, str]] = []
    current_pages = 0
    for item in selected:
        pages = max(1, section3_selected_page_count(item[1]))
        if current and (len(current) >= max_files or current_pages + pages > max_pages or current_pages >= target_pages):
            groups.append(current)
            current = []
            current_pages = 0
        current.append(item)
        current_pages += pages
    if current:
        groups.append(current)
    return groups


def section3_token_alias_from_args(args) -> str:
    explicit = str(getattr(args, "token_label", "") or "").strip()
    if explicit:
        return sanitize_name(explicit)
    return sanitize_name(str(getattr(args, "token_env", "MINERU_API_TOKEN") or "MINERU_API_TOKEN"))


def section3_args_use_token_pool(project: Path, args) -> bool:
    if bool(getattr(args, "use_token_pool", False)):
        return True
    token_pool = str(getattr(args, "token_pool", "") or "").strip()
    if token_pool:
        return True
    return False


def section3_resolve_token_pool_path(project: Path, args) -> Path:
    value = str(getattr(args, "token_pool", "") or "").strip()
    if not value:
        return section3_api_token_pool_path(project)
    candidate = Path(value).expanduser()
    if candidate.is_absolute():
        return candidate
    return project / candidate


def section3_load_api_tokens(project: Path, args) -> list[TokenPoolItem]:
    usage_rows = read_csv(mineru_token_usage_path(project))
    if section3_args_use_token_pool(project, args):
        path = section3_resolve_token_pool_path(project, args)
        rows = read_csv(path)
        if not rows:
            raise SystemExit(f"No token pool rows found: {path}")
        tokens = normalise_token_pool_rows(
            rows,
            usage_rows=usage_rows,
            default_page_limit=max(1, safe_int(getattr(args, "token_page_limit", 1000), 1000)),
            zero_budget_disables=True,
        )
        enabled = [token for token in tokens if token.enabled and (token.effective_page_budget is None or token.effective_page_budget > 0)]
        if not enabled:
            raise SystemExit(
                f"Token pool has no enabled tokens with a positive run budget: {path}. "
                "Set page_budget_this_run for at least one token."
            )
        return tokens

    return [
        single_token_pool_item(
            token_alias=section3_token_alias_from_args(args),
            token_env=str(getattr(args, "token_env", "MINERU_API_TOKEN") or "MINERU_API_TOKEN"),
            token_label=str(getattr(args, "token_label", "") or section3_token_alias_from_args(args)),
            page_limit=max(0, safe_int(getattr(args, "token_page_limit", 1000), 1000)),
            page_budget_this_run=max(0, safe_int(getattr(args, "token_page_budget", 0), 0)),
            usage_rows=usage_rows,
            expires_on=str(getattr(args, "token_expires_on", "") or "").strip(),
        )
    ]


def section3_default_token_pool_rows(args) -> list[dict]:
    now = current_timestamp()
    alias = section3_token_alias_from_args(args)
    env_name = str(getattr(args, "token_env", "MINERU_API_TOKEN") or "MINERU_API_TOKEN").strip() or "MINERU_API_TOKEN"
    page_limit = max(1, safe_int(getattr(args, "token_page_limit", 1000), 1000))
    page_budget = max(0, safe_int(getattr(args, "token_page_budget", page_limit), page_limit))
    return [{
        "schema_version": "section3.api_token_pool.v1",
        "pipeline_version": pipeline_version(),
        "created_at": now,
        "token_alias": alias,
        "token_env": env_name,
        "token_label": str(getattr(args, "token_label", "") or alias),
        "enabled": "true",
        "page_limit": page_limit,
        "page_budget_this_run": page_budget,
        "tracked_pages_used": "",
        "effective_page_budget": "",
        "estimated_remaining_pages": "",
        "expires_on": str(getattr(args, "token_expires_on", "") or "").strip(),
        "notes_code": "raw_token_not_stored",
    }]


def command_section3_api_token_pool_init(args) -> None:
    project = project_path_from_args(args)
    path = section3_resolve_token_pool_path(project, args)
    rows = read_csv(path)
    new_row = section3_default_token_pool_rows(args)[0]
    if rows and not bool(getattr(args, "overwrite", False)):
        alias = str(new_row.get("token_alias", "") or "").strip()
        replaced = False
        for idx, row in enumerate(rows):
            if str(row.get("token_alias", "") or "").strip() == alias:
                merged = {**row, **new_row}
                merged["created_at"] = row.get("created_at", new_row["created_at"])
                rows[idx] = merged
                replaced = True
                break
        if not replaced:
            rows.append(new_row)
        out_rows = rows
    else:
        out_rows = [new_row]
    tokens = normalise_token_pool_rows(
        out_rows,
        usage_rows=read_csv(mineru_token_usage_path(project)),
        default_page_limit=max(1, safe_int(getattr(args, "token_page_limit", 1000), 1000)),
        zero_budget_disables=True,
    )
    write_csv(
        path,
        [
            token.as_report_row(
                schema_version="section3.api_token_pool.v1",
                pipeline_version=pipeline_version(),
                created_at=current_timestamp(),
            )
            for token in tokens
        ],
        SECTION3_API_TOKEN_POOL_FIELDS,
    )
    print(f"Wrote Section 3 API token pool with {len(tokens)} token row(s).")
    print(f"Token pool: {path}")


def section3_selected_chunks_for_planning(project: Path, selected: list[tuple[int, dict, Path, str]]) -> list[dict]:
    chunks: list[dict] = []
    for source_order, (_idx, row, pdf_path, data_id) in enumerate(selected, start=1):
        handle = extract_page_range_handle(" ".join([
            str(data_id),
            str(row.get("chunk_id", "") or ""),
            str(row.get("expected_pdf_name", "") or ""),
            str(pdf_path.name),
        ]))
        chunks.append({
            "source_order": source_order,
            "chunk_id": data_id,
            "source_page_start": row.get("pdf_start") or row.get("source_page_start") or handle.get("page_start", ""),
            "source_page_end": row.get("pdf_end") or row.get("source_page_end") or handle.get("page_end", ""),
            "page_count": section3_selected_page_count(row),
            "pdf_size_bytes": file_size_safely(pdf_path),
            "pdf_path": rel_to_project(project, pdf_path),
            "expected_pdf_name": row.get("expected_pdf_name", pdf_path.name),
            "page_range_handle": handle.get("page_range_handle", ""),
            "page_range_handle_status": handle.get("status", ""),
        })
    return chunks


def section3_write_page_range_handle_report(project: Path, selected: list[tuple[int, dict, Path, str]], source_command: str) -> list[dict]:
    rows: list[dict] = []
    for _idx, row, pdf_path, data_id in selected:
        rows.append({
            **row,
            "chunk_id": data_id,
            "pdf_path": rel_to_project(project, pdf_path),
            "file_name": pdf_path.name,
        })
    handle_rows = build_page_range_handle_rows(
        rows,
        schema_version="section3.chunk_filename_page_range_handles.v1",
        pipeline_version=pipeline_version(),
        generated_at=current_timestamp(),
    )
    write_csv(section3_chunk_page_range_handles_path(project), handle_rows, SECTION3_PAGE_RANGE_HANDLE_FIELDS)
    section3_write_report_registry(project, [section3_chunk_page_range_handles_path(project)], source_command)
    return handle_rows


def section3_token_args_for_item(args, token: TokenPoolItem) -> argparse.Namespace:
    token_args = argparse.Namespace(**vars(args))
    token_args.token_env = token.token_env
    token_args.token_label = token.token_label or token.token_alias
    token_args.token_page_limit = token.page_limit
    token_args.token_page_budget = 0 if token.effective_page_budget is None else token.effective_page_budget
    token_args.token_expires_on = token.expires_on
    token_args.use_token_pool = False
    token_args.token_pool = ""
    return token_args


def section3_build_api_orchestration_reports(
    project: Path,
    selected: list[tuple[int, dict, Path, str]],
    args,
    *,
    run_scope: str,
    source_command: str,
) -> dict:
    meta = section3_report_meta()
    campaign_id = f"CAMP_{time.strftime('%Y%m%d_%H%M%S')}"
    run_mode = str(getattr(args, "run_mode", "sequence") or "sequence")
    max_files = max(1, min(50, safe_int(getattr(args, "max_files", 50), 50)))
    target_pages = max(1, safe_int(getattr(args, "target_pages_per_api_batch", 200), 200))
    max_pages = max(target_pages, safe_int(getattr(args, "max_pages_per_api_batch", 240), 240))
    tokens = section3_load_api_tokens(project, args)
    token_rows = [
        token.as_report_row(
            schema_version="section3.api_token_pool.v1",
            pipeline_version=pipeline_version(),
            created_at=current_timestamp(),
        )
        for token in tokens
    ]
    if section3_args_use_token_pool(project, args):
        write_csv(section3_resolve_token_pool_path(project, args), token_rows, SECTION3_API_TOKEN_POOL_FIELDS)

    chunks = section3_selected_chunks_for_planning(project, selected)
    assignments = allocate_chunks_to_tokens(chunks, tokens, max_pages_per_file=200)
    assigned_by_token: dict[str, list[dict]] = {}
    token_lookup = {token.token_alias: token for token in tokens}
    for assignment in assignments:
        if assignment.get("assignment_status") == "assigned":
            assigned_by_token.setdefault(str(assignment.get("token_alias", "")), []).append(assignment)

    token_registry_rows = []
    campaign_rows = []
    assignment_rows = []
    batch_plan_rows = []
    batch_chunk_rows = []
    preview_token_aliases = []
    total_assigned_pages = 0
    total_assigned_bytes = 0
    batch_sequence = 1

    for token_idx, token in enumerate(tokens, start=1):
        token_registry_rows.append({
            "schema_version": "section3.api_token_registry.v1",
            "pipeline_version": pipeline_version(),
            "created_at": current_timestamp(),
            "token_alias": token.token_alias,
            "token_source_type": "env",
            "token_source_label": token.token_env,
            "enabled": "true" if token.enabled else "false",
            "page_budget_default": "" if token.effective_page_budget is None else token.effective_page_budget,
            "file_budget_default": max_files,
            "request_file_limit": max_files,
            "run_mode_allowed": "sequence_or_parallel",
            "notes_code": "raw_token_not_stored",
        })
        token_chunks = assigned_by_token.get(token.token_alias, [])
        token_pages = sum(section3_selected_page_count(row) for row in token_chunks)
        token_bytes = sum(safe_int(row.get("pdf_size_bytes"), 0) for row in token_chunks)
        total_assigned_pages += token_pages
        total_assigned_bytes += token_bytes
        if token_chunks:
            preview_token_aliases.append(token.token_alias)
        campaign_rows.append({
            **meta,
            "campaign_id": campaign_id,
            "allocation_id": f"ALLOC{token_idx:03d}",
            "run_mode": run_mode,
            "token_alias": token.token_alias,
            "source_partition_filter": run_scope,
            "assigned_chunk_count": len(token_chunks),
            "assigned_page_count": token_pages,
            "assigned_pdf_bytes": token_bytes,
            "page_budget": "" if token.effective_page_budget is None else token.effective_page_budget,
            "file_budget": max_files,
            "request_file_limit": max_files,
            "sequence_order": str(token_idx) if run_mode == "sequence" else "",
            "parallel_group_id": "PG001" if run_mode == "parallel" else "",
            "plan_status": "planned" if token_chunks else "no_chunks_assigned",
            "overflow_policy": "defer_to_next_token",
            "notes_code": token.notes_code,
        })
        for assignment in token_chunks:
            assignment_rows.append({
                **meta,
                "campaign_id": campaign_id,
                "allocation_id": f"ALLOC{token_idx:03d}",
                "token_alias": token.token_alias,
                "chunk_id": assignment.get("chunk_id", ""),
                "source_page_start": assignment.get("source_page_start", ""),
                "source_page_end": assignment.get("source_page_end", ""),
                "page_count": assignment.get("page_count", ""),
                "pdf_size_bytes": assignment.get("pdf_size_bytes", ""),
                "assignment_order": assignment.get("assignment_order", ""),
                "assignment_status": assignment.get("assignment_status", ""),
                "reason_code": assignment.get("reason_code", ""),
            })

        request_groups = group_assigned_chunks_into_requests(
            token_chunks,
            max_files=max_files,
            target_pages=target_pages,
            max_pages=max_pages,
        )
        for request_idx, group in enumerate(request_groups, start=1):
            batch_id = f"REQ{batch_sequence:03d}"
            batch_sequence += 1
            chunks_in_group = list(group["chunks"])
            b_pages = safe_int(group.get("total_pages"), 0)
            b_bytes = sum(safe_int(row.get("pdf_size_bytes"), 0) for row in chunks_in_group)
            largest = max(chunks_in_group, key=lambda row: section3_selected_page_count(row)) if chunks_in_group else {}
            risk = "safe"
            if len(chunks_in_group) > max_files:
                risk = "unsafe_exceeds_file_limit"
            elif b_pages > max_pages:
                risk = "unsafe_exceeds_page_target"
            elif b_pages >= target_pages:
                risk = "warning_near_page_target"
            batch_plan_rows.append({
                **meta,
                "campaign_id": campaign_id,
                "allocation_id": f"ALLOC{token_idx:03d}",
                "request_batch_id": batch_id,
                "token_alias": token.token_alias,
                "run_mode": run_mode,
                "sequence_order": str(request_idx) if run_mode == "sequence" else "",
                "parallel_group_id": "PG001" if run_mode == "parallel" else "",
                "chunk_count": len(chunks_in_group),
                "total_pages": b_pages,
                "total_pdf_bytes": b_bytes,
                "largest_chunk_pages": section3_selected_page_count(largest) if largest else "",
                "largest_chunk_id": largest.get("chunk_id", "") if largest else "",
                "request_file_limit": max_files,
                "target_pages_per_api_batch": target_pages,
                "batch_risk_status": risk,
                "batch_status": "planned",
                "notes_code": "",
            })
            for position, chunk in enumerate(chunks_in_group, start=1):
                batch_chunk_rows.append({
                    **meta,
                    "campaign_id": campaign_id,
                    "allocation_id": f"ALLOC{token_idx:03d}",
                    "request_batch_id": batch_id,
                    "token_alias": token.token_alias,
                    "chunk_id": chunk.get("chunk_id", ""),
                    "page_count": chunk.get("page_count", ""),
                    "pdf_size_bytes": chunk.get("pdf_size_bytes", ""),
                    "position_in_request": position,
                    "submit_status": "planned",
                    "task_id": "",
                    "data_id": chunk.get("chunk_id", ""),
                })

    blocked_assignments = [row for row in assignments if row.get("assignment_status") == "blocked"]
    for blocked in blocked_assignments:
        assignment_rows.append({
            **meta,
            "campaign_id": campaign_id,
            "allocation_id": "",
            "token_alias": "",
            "chunk_id": blocked.get("chunk_id", ""),
            "source_page_start": blocked.get("source_page_start", ""),
            "source_page_end": blocked.get("source_page_end", ""),
            "page_count": blocked.get("page_count", ""),
            "pdf_size_bytes": blocked.get("pdf_size_bytes", ""),
            "assignment_order": "",
            "assignment_status": "blocked",
            "reason_code": blocked.get("reason_code", ""),
        })

    candidate_pages = sum(section3_selected_page_count(row) for row in chunks)
    candidate_bytes = sum(safe_int(row.get("pdf_size_bytes"), 0) for row in chunks)
    largest_chunk = max(chunks, key=lambda row: section3_selected_page_count(row)) if chunks else {}
    recovery_rows = read_csv(section3_api_recovery_classes_path(project))
    refetch_count = sum(1 for row in recovery_rows if row.get("recovery_class") == "download_refetch")
    retry_count = sum(1 for row in recovery_rows if row.get("recovery_class") == "api_retry_same_chunk")
    split_count = sum(1 for row in recovery_rows if row.get("recovery_class") in {"split_required", "section3_repartition_required"})
    norm_count = sum(1 for row in recovery_rows if row.get("recovery_class") == "normalize_pending")

    preview_rows = [{
        **meta,
        "preview_id": campaign_id,
        "run_scope": run_scope,
        "run_mode": run_mode,
        "token_alias": ";".join(preview_token_aliases),
        "candidate_chunk_count": len(chunks),
        "candidate_page_count": candidate_pages,
        "candidate_pdf_bytes": candidate_bytes,
        "request_batch_count": len(batch_plan_rows),
        "largest_chunk_pages": section3_selected_page_count(largest_chunk) if largest_chunk else "",
        "largest_chunk_id": largest_chunk.get("chunk_id", "") if largest_chunk else "",
        "download_refetch_count": refetch_count,
        "same_chunk_retry_count": retry_count,
        "split_required_count": split_count,
        "normalize_pending_count": norm_count,
        "blocked_count": len(blocked_assignments),
        "will_submit_count": len(assignment_rows) - len(blocked_assignments),
        "will_refetch_count": 0,
        "will_normalize_count": 0,
        "requires_manual_review_count": len(blocked_assignments) + split_count,
        "status": "planned_with_token_pool" if section3_args_use_token_pool(project, args) else "planned",
    }]

    write_csv(section3_token_registry_path(project), token_registry_rows, SECTION3_API_TOKEN_REGISTRY_FIELDS)
    write_csv(section3_api_campaign_plan_path(project), campaign_rows, SECTION3_API_CAMPAIGN_PLAN_FIELDS)
    write_csv(section3_token_chunk_assignments_path(project), assignment_rows, SECTION3_TOKEN_CHUNK_ASSIGNMENT_FIELDS)
    write_csv(section3_api_request_batch_plan_path(project), batch_plan_rows, SECTION3_API_REQUEST_BATCH_PLAN_FIELDS)
    write_csv(section3_api_request_batch_chunks_path(project), batch_chunk_rows, SECTION3_API_REQUEST_BATCH_CHUNK_FIELDS)
    write_csv(section3_api_run_preview_path(project), preview_rows, SECTION3_API_RUN_PREVIEW_FIELDS)
    section3_write_page_range_handle_report(project, selected, source_command)
    section3_write_report_registry(project, [
        section3_token_registry_path(project),
        section3_api_campaign_plan_path(project),
        section3_token_chunk_assignments_path(project),
        section3_api_request_batch_plan_path(project),
        section3_api_request_batch_chunks_path(project),
        section3_api_run_preview_path(project),
        section3_chunk_page_range_handles_path(project),
    ], source_command)

    return {
        "campaign_id": campaign_id,
        "tokens": tokens,
        "assignments": assignments,
        "assigned_by_token": assigned_by_token,
        "batch_plan_rows": batch_plan_rows,
        "preview_rows": preview_rows,
    }


def section3_run_orchestrated_chunks(
    project: Path,
    selected: list[tuple[int, dict, Path, str]],
    args,
    *,
    run_scope: str,
    source_command: str,
) -> dict:
    info = section3_build_api_orchestration_reports(project, selected, args, run_scope=run_scope, source_command=source_command)
    assigned_by_token = info["assigned_by_token"]
    if not any(assigned_by_token.values()):
        raise SystemExit(
            f"No chunks fit the available token budget for {run_scope}. "
            f"Review {section3_token_chunk_assignments_path(project)}."
        )
    token_lookup = {token.token_alias: token for token in info["tokens"]}
    for token_alias, assigned_rows in assigned_by_token.items():
        token = token_lookup[token_alias]
        chunk_ids = [str(row.get("chunk_id", "") or "").strip() for row in assigned_rows if str(row.get("chunk_id", "") or "").strip()]
        if not chunk_ids:
            continue
        token_args = section3_token_args_for_item(args, token)
        token_args.scope = "upload-queue"
        token_args.chunks = ",".join(chunk_ids)
        token_args.only_missing = False
        token_args.retry_failed = False
        token_args.token_value = "" if section3_args_use_token_pool(project, args) else str(getattr(args, "token_value", "") or "")
        print(f"Section 3 API {run_scope}: token={token.token_alias}, chunks={len(chunk_ids)}, pages={sum(section3_selected_page_count(row) for row in assigned_rows)}")
        command_mineru_api_run(token_args)
    return info


def section3_selected_for_upload_partitions(project: Path, args) -> list[tuple[int, dict, Path, str]]:
    select_args = argparse.Namespace(**vars(args))
    select_args.retry_failed = False
    return selected_upload_rows_for_mineru_api(project, select_args)


def section3_chunks_for_api_conversion_retry(project: Path, args) -> list[str]:
    section3_write_return_status_reports(project, source_command="section3-api-retry-conversions-scope")
    rows = read_csv(section3_reports_dir(project) / "section3_upload_coverage.csv")
    chunks_text = str(getattr(args, "chunks", "") or "").strip()
    chunk_filter = {c.strip() for c in re.split(r"[,;\n]+", chunks_text) if c.strip()}
    selected: list[str] = []
    for row in rows:
        chunk_id = str(row.get("chunk_id", "") or "").strip()
        if not chunk_id:
            continue
        if chunk_filter and chunk_id not in chunk_filter:
            continue
        api_state = str(row.get("api_task_status", "") or "").lower()
        current = str(row.get("current_return_status", "") or "").lower()
        reason = str(row.get("retry_reason_code", "") or "").upper()
        if section3_status_needs_api_refetch(row):
            continue
        if api_state == "failed" or (current == "failed" and reason in {"API_FAILED", "API_TASK_FAILED"}):
            selected.append(chunk_id)
    limit = safe_int(getattr(args, "limit", 0), 0)
    if limit:
        selected = selected[:limit]
    return selected


def command_section3_api_run_upload_partitions(args) -> None:
    project = project_path_from_args(args)
    selected = section3_selected_for_upload_partitions(project, args)
    info = section3_run_orchestrated_chunks(
        project,
        selected,
        args,
        run_scope="upload-partitions",
        source_command="section3-api-run-upload-partitions",
    )
    print(f"Section 3 API upload-partitions planned {len(info['batch_plan_rows'])} request batch(es).")
    print(f"Preview: {section3_api_run_preview_path(project)}")


def command_section3_api_retry_conversions(args) -> None:
    if not bool(getattr(args, "confirm_conversion_retry", False)):
        raise SystemExit(
            "Retrying failed MinerU conversions consumes token quota and often signals bad source/oversized partitions. "
            "Rerun with --confirm-conversion-retry after inspecting section3_api_recovery_classes.csv."
        )
    project = project_path_from_args(args)
    chunks = section3_chunks_for_api_conversion_retry(project, args)
    if not chunks:
        raise SystemExit("No failed conversion chunks selected. Refresh Section 3 return status and inspect recovery classes.")
    select_args = argparse.Namespace(**vars(args))
    select_args.chunks = ",".join(chunks)
    select_args.only_missing = False
    select_args.retry_failed = False
    selected = selected_upload_rows_for_mineru_api(project, select_args)
    info = section3_run_orchestrated_chunks(
        project,
        selected,
        args,
        run_scope="conversion-retry",
        source_command="section3-api-retry-conversions",
    )
    print(f"Section 3 API conversion-retry planned {len(info['batch_plan_rows'])} request batch(es).")
    print(f"Preview: {section3_api_run_preview_path(project)}")


def command_section3_api_refetch_downloads(args) -> None:
    project = project_path_from_args(args)
    section3_write_return_status_reports(project, source_command="section3-api-refetch-downloads-scope")
    recovery_rows = read_csv(section3_api_recovery_classes_path(project))
    chunks_text = str(getattr(args, "chunks", "") or "").strip()
    chunk_filter = {c.strip() for c in re.split(r"[,;\n]+", chunks_text) if c.strip()}
    if chunk_filter:
        recovery_rows = [row for row in recovery_rows if str(row.get("chunk_id", "") or "").strip() in chunk_filter]
    upload_rows = section3_upload_rows(project)
    chunk_page_counts = {mineru_data_id_from_upload_row(row): section3_selected_page_count(row) for row in upload_rows}
    plan_rows = build_refetch_plan_rows(
        recovery_rows,
        chunk_page_counts=chunk_page_counts,
        previous_fetch_rows=read_csv(mineru_api_fetch_report_path(project)),
        schema_version="section3.api_refetch_plan.v1",
        pipeline_version=pipeline_version(),
        generated_at=current_timestamp(),
        half_candidate_pages=bool(getattr(args, "half_candidate_pages", False)),
        max_refetch_attempts=max(1, safe_int(getattr(args, "max_refetch_attempts", 2), 2)),
    )
    write_csv(section3_api_refetch_plan_path(project), plan_rows, SECTION3_API_REFETCH_PLAN_FIELDS)
    section3_write_report_registry(project, [section3_api_refetch_plan_path(project)], "section3-api-refetch-downloads")
    selected_chunks = [
        str(row.get("chunk_id", "") or "").strip()
        for row in plan_rows
        if str(row.get("selected_for_refetch", "")).lower() == "yes" and str(row.get("chunk_id", "") or "").strip()
    ]
    blocked = [row for row in plan_rows if str(row.get("manual_review_required", "")).lower() == "yes"]
    if blocked:
        print(f"Manual review required for {len(blocked)} refetch candidate(s). See {section3_api_refetch_plan_path(project)}")
    if not selected_chunks:
        raise SystemExit(f"No API download refetch chunks selected. See {section3_api_refetch_plan_path(project)}")
    print(f"Refetching {len(selected_chunks)} completed API ZIP artifact(s). This does not consume token quota.")
    if bool(getattr(args, "dry_run", False)):
        print("Dry run refetch chunks: " + ", ".join(selected_chunks))
        return
    fetch_args = argparse.Namespace(
        project=str(project),
        results_csv="",
        include_not_done=False,
        overwrite=True,
        clear_degenerate=True,
        chunks=",".join(selected_chunks),
        timeout=max(1, safe_int(getattr(args, "timeout", 900), 900)),
    )
    command_mineru_api_fetch(fetch_args)
    section3_write_return_status_reports(project, source_command="section3-api-refetch-downloads")
    print(f"Refetch plan: {section3_api_refetch_plan_path(project)}")


def section3_write_api_planning_reports(
    project: Path,
    selected: list[tuple[int, dict, Path, str]],
    args,
    *,
    run_scope: str,
    source_command: str,
) -> dict:
    meta = section3_report_meta()
    token_alias = section3_token_alias_from_args(args)
    run_mode = str(getattr(args, "run_mode", "sequence") or "sequence")
    max_files = max(1, min(50, int(getattr(args, "max_files", 50) or 50)))
    target_pages = int(getattr(args, "target_pages_per_api_batch", 200) or 200)
    max_pages = int(getattr(args, "max_pages_per_api_batch", 240) or 240)
    page_budget = safe_int(getattr(args, "token_page_budget", 0), 0)
    campaign_id = f"CAMP_{time.strftime('%Y%m%d_%H%M%S')}"
    allocation_id = "ALLOC001"
    groups = section3_group_selected_into_api_requests(selected, max_files=max_files, target_pages=target_pages, max_pages=max_pages)

    rows = []
    total_pages = 0
    total_bytes = 0
    largest_pages = 0
    largest_chunk = ""
    for _idx, row, pdf_path, data_id in selected:
        pages = section3_selected_page_count(row)
        size = file_size_safely(pdf_path)
        total_pages += pages
        total_bytes += size
        if pages > largest_pages:
            largest_pages = pages
            largest_chunk = data_id

    token_registry_rows = [{
        "schema_version": "section3.api_token_registry.v1",
        "pipeline_version": pipeline_version(),
        "created_at": current_timestamp(),
        "token_alias": token_alias,
        "token_source_type": "env" if str(getattr(args, "token_env", "") or "").strip() else "manual_runtime",
        "token_source_label": str(getattr(args, "token_env", "MINERU_API_TOKEN") or "MINERU_API_TOKEN"),
        "enabled": "true",
        "page_budget_default": page_budget,
        "file_budget_default": max_files,
        "request_file_limit": max_files,
        "run_mode_allowed": "sequence_or_parallel",
        "notes_code": "raw_token_not_stored",
    }]

    campaign_rows = [{
        **meta,
        "campaign_id": campaign_id,
        "allocation_id": allocation_id,
        "run_mode": run_mode,
        "token_alias": token_alias,
        "source_partition_filter": run_scope,
        "assigned_chunk_count": len(selected),
        "assigned_page_count": total_pages,
        "assigned_pdf_bytes": total_bytes,
        "page_budget": page_budget,
        "file_budget": max_files,
        "request_file_limit": max_files,
        "sequence_order": "1" if run_mode == "sequence" else "",
        "parallel_group_id": "PG001" if run_mode == "parallel" else "",
        "plan_status": "planned",
        "overflow_policy": "defer_to_next_token",
        "notes_code": "",
    }]

    assignment_rows = []
    batch_plan_rows = []
    batch_chunk_rows = []
    order = 1
    for group_no, group in enumerate(groups, start=1):
        batch_id = f"REQ{group_no:03d}"
        b_pages = sum(section3_selected_page_count(r) for _i, r, _p, _d in group)
        b_bytes = sum(file_size_safely(p) for _i, _r, p, _d in group)
        b_largest_pages = 0
        b_largest_chunk = ""
        for _i, r, _p, d in group:
            pages = section3_selected_page_count(r)
            if pages > b_largest_pages:
                b_largest_pages = pages
                b_largest_chunk = d
        risk = "safe"
        if len(group) > max_files:
            risk = "unsafe_exceeds_file_limit"
        elif b_pages > max_pages:
            risk = "unsafe_exceeds_page_target"
        elif b_pages >= target_pages:
            risk = "warning_near_page_target"
        batch_plan_rows.append({
            **meta,
            "campaign_id": campaign_id,
            "allocation_id": allocation_id,
            "request_batch_id": batch_id,
            "token_alias": token_alias,
            "run_mode": run_mode,
            "sequence_order": str(group_no) if run_mode == "sequence" else "",
            "parallel_group_id": "PG001" if run_mode == "parallel" else "",
            "chunk_count": len(group),
            "total_pages": b_pages,
            "total_pdf_bytes": b_bytes,
            "largest_chunk_pages": b_largest_pages,
            "largest_chunk_id": b_largest_chunk,
            "request_file_limit": max_files,
            "target_pages_per_api_batch": target_pages,
            "batch_risk_status": risk,
            "batch_status": "planned",
            "notes_code": "",
        })
        for pos, (_idx, row, pdf_path, data_id) in enumerate(group, start=1):
            pages = section3_selected_page_count(row)
            size = file_size_safely(pdf_path)
            assignment_rows.append({
                **meta,
                "campaign_id": campaign_id,
                "allocation_id": allocation_id,
                "token_alias": token_alias,
                "chunk_id": data_id,
                "source_page_start": row.get("pdf_start", ""),
                "source_page_end": row.get("pdf_end", ""),
                "page_count": pages,
                "pdf_size_bytes": size,
                "assignment_order": order,
                "assignment_status": "assigned",
                "reason_code": "FITS_BUDGET",
            })
            batch_chunk_rows.append({
                **meta,
                "campaign_id": campaign_id,
                "allocation_id": allocation_id,
                "request_batch_id": batch_id,
                "token_alias": token_alias,
                "chunk_id": data_id,
                "page_count": pages,
                "pdf_size_bytes": size,
                "position_in_request": pos,
                "submit_status": "planned",
                "task_id": "",
                "data_id": data_id,
            })
            order += 1

    recovery_rows = read_csv(section3_api_recovery_classes_path(project))
    refetch_count = sum(1 for r in recovery_rows if r.get("recovery_class") == "download_refetch")
    retry_count = sum(1 for r in recovery_rows if r.get("recovery_class") == "api_retry_same_chunk")
    split_count = sum(1 for r in recovery_rows if r.get("recovery_class") in {"split_required", "section3_repartition_required"})
    norm_count = sum(1 for r in recovery_rows if r.get("recovery_class") == "normalize_pending")
    blocked_count = sum(1 for r in recovery_rows if str(r.get("auto_action_allowed", "")) == "no")
    preview_rows = [{
        **meta,
        "preview_id": campaign_id,
        "run_scope": run_scope,
        "run_mode": run_mode,
        "token_alias": token_alias,
        "candidate_chunk_count": len(selected),
        "candidate_page_count": total_pages,
        "candidate_pdf_bytes": total_bytes,
        "request_batch_count": len(groups),
        "largest_chunk_pages": largest_pages,
        "largest_chunk_id": largest_chunk,
        "download_refetch_count": refetch_count,
        "same_chunk_retry_count": retry_count,
        "split_required_count": split_count,
        "normalize_pending_count": norm_count,
        "blocked_count": blocked_count,
        "will_submit_count": len(selected),
        "will_refetch_count": refetch_count if run_scope == "return-coverage-missing" else 0,
        "will_normalize_count": 0,
        "requires_manual_review_count": split_count + blocked_count,
        "status": "planned",
    }]

    write_csv(section3_token_registry_path(project), token_registry_rows, SECTION3_API_TOKEN_REGISTRY_FIELDS)
    write_csv(section3_api_campaign_plan_path(project), campaign_rows, SECTION3_API_CAMPAIGN_PLAN_FIELDS)
    write_csv(section3_token_chunk_assignments_path(project), assignment_rows, SECTION3_TOKEN_CHUNK_ASSIGNMENT_FIELDS)
    write_csv(section3_api_request_batch_plan_path(project), batch_plan_rows, SECTION3_API_REQUEST_BATCH_PLAN_FIELDS)
    write_csv(section3_api_request_batch_chunks_path(project), batch_chunk_rows, SECTION3_API_REQUEST_BATCH_CHUNK_FIELDS)
    write_csv(section3_api_run_preview_path(project), preview_rows, SECTION3_API_RUN_PREVIEW_FIELDS)
    section3_write_report_registry(project, [
        section3_token_registry_path(project),
        section3_api_campaign_plan_path(project),
        section3_token_chunk_assignments_path(project),
        section3_api_request_batch_plan_path(project),
        section3_api_request_batch_chunks_path(project),
        section3_api_run_preview_path(project),
    ], source_command)
    return {"campaign_id": campaign_id, "groups": groups, "preview_rows": preview_rows}


def command_section3_api_plan(args) -> None:
    project = project_path_from_args(args)
    scope = str(getattr(args, "scope", "upload-queue") or "upload-queue")
    if scope == "return-coverage-missing":
        chunks = section3_chunks_for_api_return_coverage(project, args)
        plan_args = argparse.Namespace(**vars(args))
        plan_args.chunks = ",".join(chunks)
        selected = selected_upload_rows_for_mineru_api(project, plan_args) if chunks else []
    elif scope == "trial":
        plan_args = argparse.Namespace(**vars(args))
        plan_args.limit = 0
        selected_all = selected_upload_rows_for_mineru_api(project, plan_args)
        target = safe_int(getattr(args, "trial_target_pages", 80), 80)
        selected = sorted(selected_all, key=lambda item: (abs(section3_selected_page_count(item[1]) - target), section3_selected_page_count(item[1])))[0:1]
    else:
        selected = selected_upload_rows_for_mineru_api(project, args)
    selected = section3_limit_selected_by_token_budget(selected, args)
    if section3_args_use_token_pool(project, args):
        info = section3_build_api_orchestration_reports(project, selected, args, run_scope=scope, source_command="section3-api-plan")
        print(f"Wrote Section 3 API token-pool run preview for {len(selected)} chunk(s), {len(info['batch_plan_rows'])} API request batch(es).")
    else:
        info = section3_write_api_planning_reports(project, selected, args, run_scope=scope, source_command="section3-api-plan")
        section3_write_page_range_handle_report(project, selected, "section3-api-plan")
        print(f"Wrote Section 3 API run preview for {len(selected)} chunk(s), {len(info['groups'])} API request batch(es).")
    print(f"Preview: {section3_api_run_preview_path(project)}")
    print(f"Request batches: {section3_api_request_batch_plan_path(project)}")


def section3_latest_api_results_by_chunk(project: Path) -> dict[str, dict]:
    latest: dict[str, tuple[str, dict]] = {}
    for row in mineru_api_result_rows_with_manifest_fallback(project, section3_upload_rows(project)):
        data_id = str(row.get("data_id") or Path(str(row.get("file_name", ""))).stem).strip()
        if not data_id:
            continue
        ts = str(row.get("polled_at") or "")
        old = latest.get(data_id)
        if old is None or ts >= old[0]:
            latest[data_id] = (ts, row)
    return {k: v for k, (_ts, v) in latest.items()}


def section3_write_api_task_state_report(project: Path) -> list[dict]:
    meta = section3_report_meta()
    latest_results = section3_latest_api_results_by_chunk(project)
    jobs_by_data_id: dict[str, dict] = {}
    for row in read_csv(mineru_api_jobs_path(project)):
        data_id = str(row.get("data_id") or "").strip()
        if data_id:
            jobs_by_data_id[data_id] = row
    rows = []
    for chunk_id, result in sorted(latest_results.items(), key=lambda kv: natural_key(kv[0])):
        job = jobs_by_data_id.get(chunk_id, {})
        state = str(result.get("state") or "").strip()
        full_zip_url = str(result.get("full_zip_url") or "").strip()
        task_state_status = section3_legacy_row_adapters.legacy_task_state_status(state, full_zip_url=full_zip_url)
        rows.append({
            **meta,
            "chunk_id": chunk_id,
            "attempt_id": f"{result.get('api_batch_id','')}:{chunk_id}",
            "campaign_id": "",
            "allocation_id": "",
            "request_batch_id": "",
            "token_alias": job.get("token_label", ""),
            "task_id": result.get("api_batch_id", ""),
            "batch_id": result.get("api_batch_id", ""),
            "data_id": chunk_id,
            "api_state": state,
            "api_err_code": "",
            "api_err_msg": result.get("err_msg", ""),
            "progress_extracted_pages": result.get("extracted_pages", ""),
            "progress_total_pages": result.get("total_pages", ""),
            "full_zip_url_status": "available" if full_zip_url else "missing",
            "markdown_url_status": "",
            "last_polled_at": result.get("polled_at", ""),
            "task_state_status": task_state_status,
        })
    write_csv(section3_api_task_state_path(project), rows, SECTION3_API_TASK_STATE_FIELDS)
    return rows


def section3_write_api_page_coverage_report(project: Path, upload_rows: list[dict] | None = None) -> list[dict]:
    meta = section3_report_meta()
    upload_rows = upload_rows if upload_rows is not None else section3_upload_rows(project)
    latest_results = section3_latest_api_results_by_chunk(project)
    rows = []
    for row in upload_rows:
        chunk_id = section3_upload_chunk_id(row)
        expected = section3_selected_page_count(row)
        result = latest_results.get(chunk_id, {})
        observed = safe_int(result.get("extracted_pages"), 0)
        total = safe_int(result.get("total_pages"), 0)
        if not observed and total:
            observed = total
        method = "api_progress" if (observed or total) else "unknown"
        task_state = section3_coverage_state.classify_task_state(
            result.get("state", ""),
            has_result_url=bool(str(result.get("full_zip_url", "") or "").strip()),
        )
        coverage_state = section3_coverage_state.classify_page_coverage(
            expected_pages=expected,
            observed_pages=observed,
            api_state=result.get("state", ""),
            task_state=task_state,
        )
        status = section3_legacy_row_adapters.legacy_page_coverage_status_label(
            result_exists=bool(result),
            coverage_state=coverage_state,
            expected_pages=expected,
            observed_pages=observed,
        )
        missing = section3_legacy_row_adapters.legacy_missing_page_estimate(
            result_exists=bool(result),
            coverage_state=coverage_state,
            expected_pages=expected,
            observed_pages=observed,
        )
        rows.append({
            **meta,
            "chunk_id": chunk_id,
            "source_page_start": row.get("pdf_start", ""),
            "source_page_end": row.get("pdf_end", ""),
            "expected_page_count": expected,
            "observed_page_count": observed,
            "observed_page_start": row.get("pdf_start", "") if observed else "",
            "observed_page_end": (safe_int(row.get("pdf_start"), 0) + observed - 1) if observed and safe_int(row.get("pdf_start"), 0) else "",
            "coverage_method": method,
            "coverage_status": status,
            "missing_page_count_estimate": missing,
            "evidence_source": "mineru_api_extract_progress" if method == "api_progress" else "",
            "notes_code": "",
        })
    write_csv(section3_api_page_coverage_path(project), rows, SECTION3_API_PAGE_COVERAGE_FIELDS)
    return rows


def section3_write_api_recovery_classes_report(
    project: Path,
    coverage_rows: list[dict],
    page_coverage_rows: list[dict],
) -> list[dict]:
    meta = section3_report_meta()
    page_by_chunk = {str(r.get("chunk_id")): r for r in page_coverage_rows}
    task_by_chunk = {str(r.get("chunk_id")): r for r in read_csv(section3_api_task_state_path(project))}
    rows: list[dict] = []
    priority_order = {
        "split_required": 10,
        "section3_repartition_required": 20,
        "download_refetch": 30,
        "api_retry_same_chunk": 40,
        "section3_upload_pdf_rebuild_required": 50,
        "normalize_pending": 60,
        "manual_review": 70,
        "none": 99,
    }
    for row in coverage_rows:
        chunk_id = str(row.get("chunk_id", ""))
        page_row = page_by_chunk.get(chunk_id, {})
        task_row = task_by_chunk.get(chunk_id, {})
        page_count = safe_int(row.get("page_count") or row.get("page_end"), 0)
        if not page_count:
            try:
                page_count = int(row.get("page_end", 0)) - int(row.get("page_start", 0)) + 1
            except Exception:
                page_count = 0
        upload_pdf = str(row.get("upload_pdf_status", ""))
        current = str(row.get("current_return_status", "")).lower()
        artifact = "usable_return" if current in {"return_available", "adopted_complete", "adopted_partial"} else str(row.get("api_zip_required_files_status", "") or row.get("current_return_status", ""))
        zip_status = str(row.get("api_zip_status", ""))
        coverage_status = str(page_row.get("coverage_status", ""))
        normalized_status = str(row.get("normalized_status", ""))
        api_state = str(row.get("api_task_status") or task_row.get("api_state", ""))
        decision = section3_legacy_row_adapters.legacy_recovery_decision_from_rows(row, page_row, task_row)
        recovery_values = section3_legacy_row_adapters.legacy_recovery_report_values(decision, row)
        recovery_class = str(recovery_values.get("recovery_class", "none"))
        next_action = str(recovery_values.get("next_action", "none"))
        auto = str(recovery_values.get("auto_action_allowed", "yes"))
        reason_code = str(recovery_values.get("reason_code", "NONE"))
        rows.append({
            **meta,
            "chunk_id": chunk_id,
            "attempt_id": task_row.get("attempt_id", ""),
            "token_alias": task_row.get("token_alias", ""),
            "page_count": page_count,
            "pdf_exists": "yes" if upload_pdf == "available" else "no",
            "api_state": api_state,
            "artifact_status": artifact,
            "zip_status": zip_status,
            "coverage_status": coverage_status,
            "normalized_status": normalized_status,
            "recovery_class": recovery_class,
            "recovery_priority": priority_order.get(recovery_class, 99),
            "next_action": next_action,
            "auto_action_allowed": auto,
            "reason_code": reason_code,
        })
    write_csv(section3_api_recovery_classes_path(project), rows, SECTION3_API_RECOVERY_CLASS_FIELDS)
    return rows


def bool_payload_value(value: str) -> bool | None:
    text = str(value or "").strip().lower()
    if text in {"", "auto", "none"}:
        return None
    return text in YES_VALUES


def mineru_api_payload_from_args(args, files: list[dict]) -> dict:
    payload: dict = {"files": files, "model_version": getattr(args, "model_version", "vlm")}
    for key in ["language"]:
        value = str(getattr(args, key, "") or "").strip()
        if value:
            payload[key] = value
    for arg_name, payload_name in [("is_ocr", "is_ocr"), ("enable_formula", "enable_formula"), ("enable_table", "enable_table")]:
        value = bool_payload_value(getattr(args, arg_name, ""))
        if value is not None:
            payload[payload_name] = value
    extra_formats = str(getattr(args, "extra_formats", "") or "").strip()
    if extra_formats:
        payload["extra_formats"] = [x.strip() for x in re.split(r"[,;]", extra_formats) if x.strip()]
    return payload


def selected_upload_rows_for_mineru_api(project: Path, args) -> list[tuple[int, dict, Path, str]]:
    rows = read_csv(project / "01_plan" / "upload_manifest.csv")
    if not rows:
        raise SystemExit("No upload_manifest.csv found. Create the upload queue first.")
    selected: list[tuple[int, dict, Path, str]] = []
    only_missing = bool(getattr(args, "only_missing", False))
    retry_failed = bool(getattr(args, "retry_failed", False))
    chunks_text = str(getattr(args, "chunks", "") or "").strip()
    chunk_filter = {c.strip() for c in re.split(r"[,;\n]+", chunks_text) if c.strip()}
    limit = int(getattr(args, "limit", 0) or 0)
    start_index = str(getattr(args, "start_index", "") or "").strip()
    end_index = str(getattr(args, "end_index", "") or "").strip()

    def in_range(row: dict) -> bool:
        if not start_index and not end_index:
            return True
        try:
            value = int(str(row.get("upload_index") or "0"))
            start = int(start_index) if start_index else value
            end = int(end_index) if end_index else value
            return start <= value <= end
        except Exception:
            return True

    def in_chunk_filter(row: dict, data_id: str) -> bool:
        if not chunk_filter:
            return True
        names = {data_id, section3_upload_chunk_id(row), str(row.get("expected_pdf_name") or ""), Path(str(row.get("expected_pdf_name") or "")).stem}
        return bool(names & chunk_filter)

    for idx, row in enumerate(rows):
        data_id = mineru_data_id_from_upload_row(row)
        if not in_chunk_filter(row, data_id):
            continue
        if not in_range(row):
            continue
        state = str(row.get("api_state") or row.get("process_status") or "").lower()
        if retry_failed:
            if "failed" not in state and "error" not in state:
                continue
        elif only_missing:
            if state in {"done", "normalized", "api_fetched"} or row.get("normalized_path"):
                continue
        pdf_path = upload_pdf_path_for_manifest_row(project, row)
        if pdf_path is None:
            continue
        selected.append((idx, row, pdf_path, data_id))
        if limit and len(selected) >= limit:
            break
    selected = section3_limit_selected_by_token_budget(selected, args)
    if not selected:
        raise SystemExit("No upload queue PDFs selected/found for MinerU API submission.")
    return selected
def update_upload_manifest_api_state(project: Path, updates_by_data_id: dict[str, dict]) -> None:
    path = project / "01_plan" / "upload_manifest.csv"
    rows = read_csv(path)
    if not rows:
        return
    for row in rows:
        data_id = mineru_data_id_from_upload_row(row)
        update = updates_by_data_id.get(data_id)
        if not update:
            continue
        for key, value in update.items():
            row[key] = value
    preferred = ["upload_index", "batch_id", "chunk_id", "unit_id", "title", "pdf_start", "pdf_end", "page_count", "quality", "expected_pdf_name", "process_status", "upload_method", "api_task_id", "api_state", "api_error", "return_path", "normalized_path", "api_batch_id", "api_full_zip_url"]
    write_csv_preserve_fields(path, rows, preferred)



def section3_status_needs_api_refetch(row: dict) -> bool:
    """True when an API task produced a URL but the local artifact needs refetch/extract."""
    current = str(row.get("current_return_status", "")).lower()
    reason = str(row.get("retry_reason_code", "")).upper()
    retry = str(row.get("retry_status", "")).lower()
    url_status = str(row.get("api_result_url_status", "")).lower()
    task_status = str(row.get("api_task_status", "")).lower()
    if url_status != "available":
        return False
    if task_status and task_status not in {"done", "success", "completed"}:
        return False
    if "api_refetch" in retry:
        return True
    if current in {"return_transport_only", "return_partial_api_artifact"}:
        return True
    if current == "failed" and reason.startswith("API_ZIP_"):
        return True
    return False


def section3_status_needs_api_return(row: dict) -> bool:
    """True when a chunk needs a fresh API conversion submission.

    Successful API tasks with bad local ZIP artifacts are deliberately excluded:
    those must be refetched from full_zip_url first.
    """
    current = str(row.get("current_return_status", "")).lower()
    retry = str(row.get("retry_status", "")).lower()
    reason = str(row.get("retry_reason_code", "")).upper()
    if str(row.get("upload_pdf_status", "")) != "available":
        return False
    if section3_status_needs_api_refetch(row):
        return False
    if current == "missing":
        return True
    if current == "failed" and reason in {"API_FAILED", "API_TASK_FAILED"}:
        return True
    if "api_retry" in retry and not reason.startswith("API_ZIP_"):
        return True
    if reason in {"MISSING_RETURN", "API_FAILED", "API_TASK_FAILED"}:
        return True
    return False

def section3_chunks_for_api_artifact_refetch(project: Path, args) -> list[str]:
    """Chunks whose existing successful API result URL should be downloaded again."""
    section3_write_return_status_reports(project, source_command="mineru-api-refetch-scope")
    rows = read_csv(section3_reports_dir(project) / "section3_upload_coverage.csv")
    chunks_text = str(getattr(args, "chunks", "") or "").strip()
    chunk_filter = {c.strip() for c in re.split(r"[,;\n]+", chunks_text) if c.strip()}
    selected: list[str] = []
    for row in rows:
        chunk_id = str(row.get("chunk_id", "")).strip()
        if not chunk_id:
            continue
        if chunk_filter and chunk_id not in chunk_filter:
            continue
        if section3_status_needs_api_refetch(row):
            selected.append(chunk_id)
    limit = int(getattr(args, "limit", 0) or 0)
    if limit:
        selected = selected[:limit]
    return selected


def section3_chunks_for_api_return_coverage(project: Path, args) -> list[str]:
    """Chunks requiring fresh conversion, after refetch/split/normalize cases are excluded."""
    section3_write_return_status_reports(project, source_command="mineru-api-run-scope")
    recovery_rows = read_csv(section3_api_recovery_classes_path(project))
    chunks_text = str(getattr(args, "chunks", "") or "").strip()
    chunk_filter = {c.strip() for c in re.split(r"[,;\n]+", chunks_text) if c.strip()}
    retry_failed = bool(getattr(args, "retry_failed", False))
    only_missing = bool(getattr(args, "only_missing", False))
    selected: list[str] = []
    for row in recovery_rows:
        chunk_id = str(row.get("chunk_id", "")).strip()
        if not chunk_id:
            continue
        if chunk_filter and chunk_id not in chunk_filter:
            continue
        recovery_class = str(row.get("recovery_class", ""))
        reason = str(row.get("reason_code", "")).upper()
        if recovery_class != "api_retry_same_chunk":
            continue
        if retry_failed and reason not in {"API_FAILED", "API_TASK_FAILED"} and "FAILED" not in reason:
            continue
        if only_missing and reason != "MISSING_RETURN":
            continue
        selected.append(chunk_id)
    limit = int(getattr(args, "limit", 0) or 0)
    if limit:
        selected = selected[:limit]
    return selected

def mineru_api_states_for_chunks(project: Path, chunks: list[str]) -> dict[str, str]:
    latest: dict[str, tuple[str, str]] = {}
    for row in mineru_api_result_rows_with_manifest_fallback(project):
        data_id = str(row.get("data_id") or "").strip()
        if not data_id:
            continue
        latest[data_id] = (str(row.get("polled_at") or ""), str(row.get("state") or ""))
    return {chunk: latest.get(chunk, ("", ""))[1] for chunk in chunks}


def command_mineru_api_run(args) -> None:
    """Submit selected upload PDFs, poll for a bounded period, and fetch completed ZIP returns."""
    project = project_path_from_args(args)
    scope = str(getattr(args, "scope", "upload-queue") or "upload-queue").strip()
    submit_args = argparse.Namespace(**vars(args))
    submit_args.dry_run = bool(getattr(args, "dry_run", False))

    if scope == "return-coverage-missing":
        # Coverage scope is deliberately different from raw API submission filters:
        # first refetch/re-extract successful API artifacts with bad local ZIPs,
        # then submit only true missing/task-failed chunks that still have PDFs.
        refetch_chunks = section3_chunks_for_api_artifact_refetch(project, args)
        if refetch_chunks:
            print(f"MinerU API coverage scope: refetching {len(refetch_chunks)} existing full_zip_url artifact(s) before re-submission.")
            if bool(getattr(args, "dry_run", False)):
                print("Dry run refetch chunks: " + ", ".join(refetch_chunks))
            else:
                fetch_args = argparse.Namespace(
                    project=str(project),
                    results_csv="",
                    include_not_done=False,
                    overwrite=True,
                    clear_degenerate=True,
                    chunks=",".join(refetch_chunks),
                    timeout=int(getattr(args, "fetch_timeout", 900) or 900),
                )
                command_mineru_api_fetch(fetch_args)
                section3_write_return_status_reports(project, source_command="mineru-api-run-refetch-first")

        coverage_submit_args = argparse.Namespace(**vars(args))
        # The "missing/failed coverage" button means all actionable coverage gaps.
        # Do not inherit the generic "Only missing API rows" checkbox.
        coverage_submit_args.only_missing = False
        if not bool(getattr(args, "retry_failed", False)):
            coverage_submit_args.retry_failed = False
        chunks = section3_chunks_for_api_return_coverage(project, coverage_submit_args)
        if not chunks:
            if refetch_chunks:
                print("No true API re-submission chunks remain after refetch/extract. Refresh Section 3 coverage and inspect the API artifact audit if gaps remain.")
                section3_write_return_status_reports(project, source_command="mineru-api-run")
                return
            raise SystemExit("No return-coverage missing/task-failed chunks with available Section 2 upload PDFs were found. If the queue contains API_ZIP_* rows, run artifact refetch first or use this command without --only-missing.")
        submit_args.chunks = ",".join(chunks)
        submit_args.only_missing = False
    elif scope == "trial":
        trial_args = argparse.Namespace(**vars(submit_args))
        trial_args.limit = 0
        selected_all = selected_upload_rows_for_mineru_api(project, trial_args)
        target = safe_int(getattr(args, "trial_target_pages", 80), 80)
        selected_trial = sorted(
            selected_all,
            key=lambda item: (abs(section3_selected_page_count(item[1]) - target), section3_selected_page_count(item[1])),
        )[:1]
        chunks = [data_id for _idx, _row, _pdf, data_id in selected_trial]
        submit_args.chunks = ",".join(chunks)
    else:
        # Use the Section 3 MinerU upload partition queue. Existing --chunks/--limit
        # flags still constrain the run. We do not force --only-missing here because
        # this button is intended to mean "run from the current partition queue".
        chunks = [data_id for _idx, _row, _pdf, data_id in selected_upload_rows_for_mineru_api(project, submit_args)]

    # Always write the compact run preview before attempting upload. The preview is
    # the UI/readable surface; command_mineru_api_submit will repeat the plan with
    # final selected rows for compatibility with direct CLI use.
    if chunks:
        preview_args = argparse.Namespace(**vars(submit_args))
        preview_args.chunks = ",".join(chunks)
        try:
            selected_for_preview = selected_upload_rows_for_mineru_api(project, preview_args)
            section3_write_api_planning_reports(project, selected_for_preview, preview_args, run_scope=scope, source_command="mineru-api-run-preview")
        except SystemExit:
            pass

    print(f"MinerU API run scope={scope}; selected_chunks={len(chunks)}")
    command_mineru_api_submit(submit_args)
    if bool(getattr(args, "dry_run", False)):
        return

    poll_rounds = max(0, int(getattr(args, "poll_rounds", 0) or 0))
    poll_interval = max(0.0, float(getattr(args, "poll_interval", 0) or 0))
    poll_args = argparse.Namespace(**vars(args))
    poll_args.batch_id = ""
    for round_idx in range(1, poll_rounds + 1):
        print(f"Polling MinerU API round {round_idx}/{poll_rounds}...")
        command_mineru_api_poll(poll_args)
        states = mineru_api_states_for_chunks(project, chunks)
        if chunks and all(str(states.get(chunk, "")).lower() in {"done", "failed"} for chunk in chunks):
            print("All selected chunks reached done/failed states.")
            break
        if poll_interval and round_idx < poll_rounds:
            time.sleep(poll_interval)

    if bool(getattr(args, "fetch_complete", True)):
        fetch_args = argparse.Namespace(
            project=str(project),
            results_csv="",
            include_not_done=False,
            overwrite=bool(getattr(args, "overwrite", False)),
            clear_degenerate=False,
            chunks=",".join(chunks),
            timeout=int(getattr(args, "fetch_timeout", 900) or 900),
        )
        try:
            command_mineru_api_fetch(fetch_args)
        except SystemExit as e:
            print(f"Fetch skipped: {e}")
    section3_write_return_status_reports(project, source_command="mineru-api-run")

def command_mineru_api_submit(args) -> None:
    project = project_path_from_args(args)
    selected = selected_upload_rows_for_mineru_api(project, args)
    max_files = max(1, min(50, int(getattr(args, "max_files", 50) or 50)))
    target_pages = int(getattr(args, "target_pages_per_api_batch", 200) or 200)
    max_pages = int(getattr(args, "max_pages_per_api_batch", 240) or 240)
    request_groups = section3_group_selected_into_api_requests(
        selected,
        max_files=max_files,
        target_pages=target_pages,
        max_pages=max_pages,
    )
    section3_write_api_planning_reports(project, selected, args, run_scope="api-submit", source_command="mineru-api-submit")
    token = "" if bool(getattr(args, "dry_run", False)) else require_mineru_token(args)
    token_label = mineru_token_label(args, token) if token else str(getattr(args, "token_label", "") or getattr(args, "token_env", "MINERU_API_TOKEN"))
    token_hash = token_fingerprint(token) if token else ""
    existing_jobs = read_csv(mineru_api_jobs_path(project))
    job_rows: list[dict] = []
    updates: dict[str, dict] = {}

    token_run_label = sanitize_name(str(getattr(args, "token_label", "") or getattr(args, "token_env", "MINERU_API_TOKEN") or "token"))
    for batch_no, group in enumerate(request_groups, start=1):
        local_batch_id = f"api_submit_{time.strftime('%Y%m%d_%H%M%S')}_{token_run_label}_{batch_no:03d}"
        files = []
        file_paths: list[Path] = []
        for _idx, row, pdf_path, data_id in group:
            files.append({"name": str(row.get("expected_pdf_name") or pdf_path.name), "data_id": data_id})
            file_paths.append(pdf_path)
        payload = mineru_api_payload_from_args(args, files)
        request_path = mineru_api_root(project) / local_batch_id / "api_batch_request.json"
        response_path = mineru_api_root(project) / local_batch_id / "api_batch_response.json"
        write_json_safely(request_path, payload)

        api_batch_id = ""
        response_json: dict = {}
        http_status = ""
        trace_id = ""
        notes = ""
        submit_status = "dry_run" if bool(getattr(args, "dry_run", False)) else "pending"
        file_urls: list[str] = []

        if bool(getattr(args, "dry_run", False)):
            response_json = {"dry_run": True, "data": {"batch_id": "", "file_urls": []}}
            write_json_safely(response_path, response_json)
        else:
            url = f"{MINERU_API_BASE_URL}/api/v4/file-urls/batch"
            status, response_json = http_json_request("POST", url, token, payload, timeout=int(getattr(args, "timeout", 90) or 90))
            http_status = str(status)
            write_json_safely(response_path, response_json)
            trace_id = str(response_json.get("trace_id", ""))
            if status == 200 and response_json.get("code") == 0:
                data = response_json.get("data") or {}
                api_batch_id = str(data.get("batch_id") or "")
                file_urls = list(data.get("file_urls") or [])
                submit_status = "submitted"
            else:
                submit_status = "submit_failed"
                notes = str(response_json.get("msg") or response_json.get("error") or response_json)[:500]

        for item_no, (_idx, row, pdf_path, data_id) in enumerate(group, start=1):
            upload_url = file_urls[item_no - 1] if item_no - 1 < len(file_urls) else ""
            upload_status = "dry_run" if bool(getattr(args, "dry_run", False)) else "not_uploaded"
            upload_note = notes
            if api_batch_id and upload_url and not bool(getattr(args, "dry_run", False)):
                put_status, put_body = http_put_file(upload_url, pdf_path, timeout=int(getattr(args, "upload_timeout", 900) or 900))
                upload_status = "uploaded" if put_status in {200, 201, 204} else f"upload_failed:{put_status}"
                upload_note = put_body[:500] if put_status not in {200, 201, 204} else ""
            size = pdf_path.stat().st_size if pdf_path.exists() else 0
            job_rows.append({
                "local_batch_id": local_batch_id,
                "api_batch_id": api_batch_id,
                "upload_index": row.get("upload_index", ""),
                "data_id": data_id,
                "file_name": row.get("expected_pdf_name", pdf_path.name),
                "pdf_path": rel_to_project(project, pdf_path),
                "file_size_bytes": size,
                "estimated_pages": row.get("page_count", ""),
                "token_label": token_label,
                "token_hash": token_hash,
                "model_version": getattr(args, "model_version", "vlm"),
                "language": getattr(args, "language", ""),
                "is_ocr": getattr(args, "is_ocr", ""),
                "enable_formula": getattr(args, "enable_formula", ""),
                "enable_table": getattr(args, "enable_table", ""),
                "submit_status": submit_status,
                "upload_status": upload_status,
                "http_status": http_status,
                "trace_id": trace_id,
                "created_at": current_timestamp(),
                "request_json_path": rel_to_project(project, request_path),
                "response_json_path": rel_to_project(project, response_path),
                "notes": upload_note,
            })
            if api_batch_id:
                updates[data_id] = {
                    "upload_method": "api",
                    "api_task_id": api_batch_id,
                    "api_batch_id": api_batch_id,
                    "api_state": "waiting-file" if upload_status == "uploaded" else upload_status,
                    "api_error": upload_note if upload_status.startswith("upload_failed") else "",
                    "process_status": "api_submitted" if upload_status == "uploaded" else row.get("process_status", "queued"),
                }

    write_csv(mineru_api_jobs_path(project), existing_jobs + job_rows, MINERU_API_JOB_FIELDS)
    if updates:
        update_upload_manifest_api_state(project, updates)
    if token:
        write_token_usage_row(project, args, token, job_rows)
    section3_write_return_status_reports(project, source_command="mineru-api-submit")
    print(f"MinerU API submit {'dry-run planned' if bool(getattr(args, 'dry_run', False)) else 'processed'} {len(job_rows)} file(s).")
    print(f"Jobs: {mineru_api_jobs_path(project)}")


def command_mineru_api_poll(args) -> None:
    project = project_path_from_args(args)
    token = require_mineru_token(args)
    jobs = read_csv(mineru_api_jobs_path(project))
    api_batch_ids = [str(r.get("api_batch_id", "")).strip() for r in jobs if str(r.get("api_batch_id", "")).strip()]
    if getattr(args, "batch_id", ""):
        api_batch_ids = [str(getattr(args, "batch_id")).strip()]
    api_batch_ids = sorted(set(api_batch_ids), key=natural_key)
    if not api_batch_ids:
        raise SystemExit("No API batch ids found. Run mineru-api-submit first, or pass --batch-id.")

    result_rows: list[dict] = []
    updates: dict[str, dict] = {}
    for api_batch_id in api_batch_ids:
        url = f"{MINERU_API_BASE_URL}/api/v4/extract-results/batch/{api_batch_id}"
        status, response_json = http_json_request("GET", url, token, payload=None, timeout=int(getattr(args, "timeout", 90) or 90))
        result_path = mineru_api_root(project) / api_batch_id / "api_batch_result.json"
        write_json_safely(result_path, response_json)
        trace_id = str(response_json.get("trace_id", ""))
        data = response_json.get("data") or {}
        extract_results = data.get("extract_result") or []
        if not isinstance(extract_results, list):
            extract_results = []
        if status != 200 or response_json.get("code") != 0:
            result_rows.append({
                "api_batch_id": api_batch_id,
                "file_name": "",
                "data_id": "",
                "state": "poll_failed",
                "err_msg": str(response_json.get("msg") or response_json.get("error") or response_json)[:500],
                "full_zip_url": "",
                "extracted_pages": "",
                "total_pages": "",
                "start_time": "",
                "poll_status": str(status),
                "trace_id": trace_id,
                "result_json_path": rel_to_project(project, result_path),
                "polled_at": current_timestamp(),
            })
            continue
        for item in extract_results:
            progress = item.get("extract_progress") or {}
            data_id = str(item.get("data_id") or Path(str(item.get("file_name", ""))).stem)
            state = str(item.get("state") or "")
            err_msg = str(item.get("err_msg") or "")
            full_zip_url = str(item.get("full_zip_url") or "")
            result_rows.append({
                "api_batch_id": api_batch_id,
                "file_name": item.get("file_name", ""),
                "data_id": data_id,
                "state": state,
                "err_msg": err_msg,
                "full_zip_url": full_zip_url,
                "extracted_pages": progress.get("extracted_pages", ""),
                "total_pages": progress.get("total_pages", ""),
                "start_time": progress.get("start_time", ""),
                "poll_status": "ok",
                "trace_id": trace_id,
                "result_json_path": rel_to_project(project, result_path),
                "polled_at": current_timestamp(),
            })
            if data_id:
                update = {"api_state": state, "api_error": err_msg, "api_batch_id": api_batch_id}
                if full_zip_url:
                    update["api_full_zip_url"] = full_zip_url
                if state == "done":
                    update["process_status"] = "api_done"
                elif state == "failed":
                    update["process_status"] = "api_failed"
                updates[data_id] = update
    write_csv(mineru_api_results_path(project), result_rows, MINERU_API_RESULT_FIELDS)
    if updates:
        update_upload_manifest_api_state(project, updates)
    section3_write_return_status_reports(project, source_command="mineru-api-poll")
    done = sum(1 for r in result_rows if r.get("state") == "done")
    failed = sum(1 for r in result_rows if r.get("state") == "failed")
    print(f"Polled {len(api_batch_ids)} API batch(es). Results: {len(result_rows)}, done={done}, failed={failed}.")
    print(f"Results: {mineru_api_results_path(project)}")


def local_or_remote_download_to_file(url: str, dest: Path, timeout: int = 900) -> int:
    dest.parent.mkdir(parents=True, exist_ok=True)
    candidate = Path(url)
    if candidate.exists():
        shutil.copy2(candidate, dest)
        return dest.stat().st_size
    if url.startswith("file://"):
        parsed = urlparse(url)
        source = Path(unquote(parsed.path))
        shutil.copy2(source, dest)
        return dest.stat().st_size
    req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    total = 0
    with urlopen(req, timeout=timeout) as response, dest.open("wb") as f:
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk:
                break
            f.write(chunk)
            total += len(chunk)
    return total


def safe_extract_zip(zip_path: Path, dest_dir: Path, overwrite: bool = False) -> list[dict]:
    rows: list[dict] = []
    if dest_dir.exists() and overwrite:
        shutil.rmtree(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as z:
        for member in z.infolist():
            name = member.filename
            if not name or name.endswith("/"):
                continue
            target = dest_dir / name
            try:
                resolved = target.resolve()
                if not path_is_inside(resolved, dest_dir.resolve()) and resolved != dest_dir.resolve():
                    rows.append({"member_name": name, "dest_path": "", "status": "blocked", "note": "zip path traversal blocked"})
                    continue
            except Exception:
                rows.append({"member_name": name, "dest_path": "", "status": "blocked", "note": "zip path resolution failed"})
                continue
            if target.exists() and not overwrite:
                rows.append({"member_name": name, "dest_path": str(target), "status": "skipped_exists", "note": ""})
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(member, "r") as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            rows.append({"member_name": name, "dest_path": str(target), "status": "extracted", "note": ""})
    return rows


def find_full_md_under(path: Path) -> Path | None:
    matches = sorted([p for p in path.rglob("full.md") if p.is_file()], key=lambda p: (len(p.parts), natural_key(str(p))))
    return matches[0] if matches else None


def write_api_return_meta(folder: Path, meta: dict) -> None:
    write_json_safely(folder / "_mineru_api_meta.json", meta)


def find_api_return_meta(path: Path) -> dict:
    current = path if path.is_dir() else path.parent
    for folder in [current] + list(current.parents):
        meta = read_json_safely(folder / "_mineru_api_meta.json", default=None)
        if isinstance(meta, dict):
            return meta
    return {}


def command_mineru_api_fetch(args) -> None:
    project = project_path_from_args(args)
    upload_rows = section3_upload_rows(project)
    if getattr(args, "results_csv", ""):
        results = read_csv(resolve_project_path(project, getattr(args, "results_csv")) or Path(getattr(args, "results_csv")))
    else:
        results = mineru_api_result_rows_with_manifest_fallback(project, upload_rows)
    if not results:
        raise SystemExit("No MinerU API results found. Run mineru-api-poll first or keep api_full_zip_url in upload_manifest.csv.")
    chunks_text = str(getattr(args, "chunks", "") or "").strip()
    chunk_filter = {c.strip() for c in re.split(r"[,;\n]+", chunks_text) if c.strip()}
    rows: list[dict] = []
    identity_rows: list[dict] = []
    updates: dict[str, dict] = {}
    for r in results:
        data_id = str(r.get("data_id") or Path(str(r.get("file_name", ""))).stem).strip()
        data_id = mineru_data_id_from_upload_row({"chunk_id": data_id})
        candidate_names = {data_id, str(r.get("file_name", "")).strip(), Path(str(r.get("file_name", ""))).stem}
        if chunk_filter and not (candidate_names & chunk_filter):
            continue
        if str(r.get("state", "")).lower() != "done" and not bool(getattr(args, "include_not_done", False)):
            continue
        full_zip_url = str(r.get("full_zip_url", "")).strip()
        if not full_zip_url:
            continue
        api_batch_id = str(r.get("api_batch_id") or "unknown_batch").strip()
        return_dir = mineru_api_root(project) / api_batch_id / data_id
        zip_path = return_dir / "original_return.zip"
        extract_dir = return_dir / "extracted"
        status = "ok"
        notes = ""
        bytes_written = 0
        try:
            if bool(getattr(args, "clear_degenerate", False)):
                if zip_path.exists():
                    zip_path.unlink()
                if extract_dir.exists():
                    shutil.rmtree(extract_dir)
                notes = "cleared_existing_artifact"
            if not zip_path.exists() or bool(getattr(args, "overwrite", False)):
                bytes_written = local_or_remote_download_to_file(full_zip_url, zip_path, timeout=int(getattr(args, "timeout", 900) or 900))
            else:
                bytes_written = zip_path.stat().st_size
                notes = "zip_exists" if not notes else f"{notes};zip_exists"
            safe_extract_zip(zip_path, extract_dir, overwrite=bool(getattr(args, "overwrite", False)) or bool(getattr(args, "clear_degenerate", False)))
        except Exception as e:
            status = "error"
            notes = repr(e) if not notes else f"{notes};{repr(e)}"
        full_md = find_full_md_under(extract_dir) if extract_dir.exists() else None
        meta = {
            "api_batch_id": api_batch_id,
            "data_id": data_id,
            "file_name": r.get("file_name", ""),
            "full_zip_url": full_zip_url,
            "zip_path": rel_to_project(project, zip_path),
            "extract_dir": rel_to_project(project, extract_dir),
            "full_md_path": rel_to_project(project, full_md) if full_md else "",
            "fetched_at": current_timestamp(),
        }
        write_api_return_meta(return_dir, meta)
        artifact_audit = section3_api_artifact_audit_for_result(project, {
            "api_batch_id": api_batch_id,
            "data_id": data_id,
            "file_name": r.get("file_name", ""),
            "state": r.get("state", "done"),
            "full_zip_url": full_zip_url,
        }, {})
        rows.append({
            "api_batch_id": api_batch_id,
            "file_name": r.get("file_name", ""),
            "data_id": data_id,
            "full_zip_url": full_zip_url,
            "zip_path": rel_to_project(project, zip_path),
            "extract_dir": rel_to_project(project, extract_dir),
            "full_md_path": rel_to_project(project, full_md) if full_md else "",
            "status": status if full_md else ("missing_full_md" if status == "ok" else status),
            "bytes": bytes_written,
            "zip_status": artifact_audit.get("zip_status", ""),
            "zip_member_count": artifact_audit.get("zip_member_count", ""),
            "required_files_status": artifact_audit.get("required_files_status", ""),
            "artifact_status": artifact_audit.get("artifact_status", ""),
            "exception_code": artifact_audit.get("exception_code", ""),
            "notes": notes,
        })
        if full_md:
            identity_rows.append(make_return_identity_row(
                project,
                candidate_names=[data_id, str(r.get("file_name", "")), full_md.name, full_md.parent.name],
                return_kind="api_fetched",
                source_path=rel_to_project(project, full_md),
                return_name=str(r.get("file_name", "")),
                return_container=api_batch_id,
                inner_name=rel_to_project(project, full_md),
                working_name=data_id,
                normalized_name="",
                status="api_fetched",
                extra_notes=f"MinerU API full_zip_url preserved at {rel_to_project(project, zip_path)}",
            ))
            updates[data_id] = {
                "upload_method": "api",
                "api_batch_id": api_batch_id,
                "api_state": "done",
                "return_path": rel_to_project(project, full_md),
                "process_status": "api_fetched",
                "api_full_zip_url": full_zip_url,
            }
    write_csv(mineru_api_fetch_report_path(project), rows, MINERU_API_FETCH_FIELDS)
    if identity_rows:
        upsert_return_identity_rows(project, identity_rows)
    if updates:
        update_upload_manifest_api_state(project, updates)
    section3_write_return_status_reports(project, source_command="mineru-api-fetch")
    print(f"Fetched/extracted {len(rows)} MinerU API return(s).")
    print(f"Report: {mineru_api_fetch_report_path(project)}")


def split_return_in_dirs(project: Path, in_dir: str) -> list[Path]:
    parts = [p.strip() for p in re.split(r"[;,]", str(in_dir or "")) if p.strip()]
    if not parts:
        parts = ["03_return_inbox/api", "03_return_inbox/client"]
    out: list[Path] = []
    for part in parts:
        path = Path(part)
        if not path.is_absolute():
            path = project / path
        out.append(path)
    return out


def find_api_return_folders(project: Path, in_dir: str = "03_return_inbox/api;03_return_inbox/client") -> list[Path]:
    folders: set[Path] = set()
    for base in split_return_in_dirs(project, in_dir):
        if not base.exists():
            continue
        for full_md in base.rglob("full.md"):
            if full_md.is_file() and "original_return" not in full_md.parts:
                folders.add(full_md.parent)
    return sorted(folders, key=lambda p: natural_key(str(p)))


def find_active_evidence_chunk_folders(project: Path) -> list[Path]:
    root = role_path(project, "normalized_dir", "04_normalized_mineru")
    if not root.exists():
        return []
    folders: set[Path] = set()
    for manifest in root.rglob("evidence_manifest.json"):
        if manifest.is_file():
            try:
                folders.add(manifest.parents[1])
            except Exception:
                folders.add(manifest.parent)
    for chunk_dir in root.iterdir() if root.exists() else []:
        if chunk_dir.is_dir() and (chunk_dir / "evidence").exists():
            md_files = list(chunk_dir.glob("*.md"))
            if md_files:
                folders.add(chunk_dir)
    return sorted(folders, key=lambda p: natural_key(str(p)))


def api_return_data_id(project: Path, folder: Path) -> str:
    meta = find_api_return_meta(folder)
    data_id = str(meta.get("data_id", "")).strip()
    if data_id:
        return mineru_data_id_from_upload_row({"chunk_id": section3_client_folder_upload_stem(data_id)})
    for part in reversed(folder.parts):
        stripped = section3_client_folder_upload_stem(part)
        if re.search(r"\d{3}.*p\d{3,4}", stripped):
            return mineru_data_id_from_upload_row({"chunk_id": stripped})
    try:
        rel = folder.relative_to(mineru_api_root(project))
        if len(rel.parts) >= 2:
            return mineru_data_id_from_upload_row({"chunk_id": section3_client_folder_upload_stem(rel.parts[1])})
    except Exception:
        pass
    return mineru_data_id_from_upload_row({"chunk_id": section3_client_folder_upload_stem(folder.name)})
def evidence_files_for_return(folder: Path) -> list[Path]:
    exts = {".json", ".pdf"}
    return sorted([p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in exts], key=lambda p: natural_key(str(p)))




def file_hash_short(path: Path, n: int = 10) -> str:
    h = hashlib.sha1()
    try:
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h.update(chunk)
        return h.hexdigest()[:n]
    except Exception:
        return ""


def ref_is_probable_image(ref: str) -> bool:
    ref = strip_url_noise(str(ref or "")).replace("\\", "/")
    if not ref:
        return False
    lower = ref.lower().split("?", 1)[0].split("#", 1)[0]
    if Path(lower).suffix in IMAGE_EXTS:
        return True
    if "/images/" in lower or lower.startswith("images/"):
        return True
    return False


def html_image_refs(text: str) -> list[str]:
    refs: list[str] = []
    for pattern in [
        r"<img\b[^>]*\bsrc\s*=\s*['\"]([^'\"]+)['\"][^>]*>",
        r"\b(?:src|href)\s*=\s*['\"]([^'\"]+\.(?:png|jpg|jpeg|webp|gif|bmp|tif|tiff|svg)(?:\?[^'\"]*)?)['\"]",
    ]:
        for match in re.finditer(pattern, text, flags=re.IGNORECASE):
            ref = match.group(1).strip()
            if ref and ref not in refs:
                refs.append(ref)
    return refs


def json_image_ref_contexts(value, source_file: Path, context: dict | None = None) -> list[dict]:
    context = dict(context or {})
    rows: list[dict] = []
    if isinstance(value, dict):
        local = dict(context)
        for key in ["page_idx", "page", "page_id"]:
            if key in value and local.get("page_idx", "") == "":
                local["page_idx"] = value.get(key, "")
        for key in ["bbox", "poly", "box"]:
            if key in value and local.get("bbox", "") == "":
                local["bbox"] = value.get(key, "")
        for key in ["block_id", "line_id", "span_id", "id"]:
            if key in value and local.get("block_id", "") == "":
                local["block_id"] = value.get(key, "")
        for key in ["type", "category", "label", "block_type"]:
            if key in value and local.get("block_type", "") == "":
                local["block_type"] = value.get(key, "")
        for key, item in value.items():
            if isinstance(item, str) and ref_is_probable_image(item):
                rows.append({
                    "source_ref_kind": "json",
                    "source_file": source_file,
                    "source_key": str(key),
                    "source_ref": item,
                    "page_idx": local.get("page_idx", ""),
                    "block_id": local.get("block_id", ""),
                    "bbox": json.dumps(local.get("bbox", ""), ensure_ascii=False) if not isinstance(local.get("bbox", ""), str) else local.get("bbox", ""),
                    "block_type": local.get("block_type", ""),
                })
            rows.extend(json_image_ref_contexts(item, source_file, local))
    elif isinstance(value, list):
        for item in value:
            rows.extend(json_image_ref_contexts(item, source_file, context))
    elif isinstance(value, str) and ref_is_probable_image(value):
        rows.append({
            "source_ref_kind": "json",
            "source_file": source_file,
            "source_key": "",
            "source_ref": value,
            "page_idx": context.get("page_idx", ""),
            "block_id": context.get("block_id", ""),
            "bbox": json.dumps(context.get("bbox", ""), ensure_ascii=False) if not isinstance(context.get("bbox", ""), str) else context.get("bbox", ""),
            "block_type": context.get("block_type", ""),
        })
    return rows


def evidence_source_files(src_folder: Path) -> tuple[list[Path], list[Path], list[Path]]:
    json_files = sorted([p for p in src_folder.rglob("*.json") if p.is_file()], key=lambda p: natural_key(str(p)))
    html_files = sorted([p for p in src_folder.rglob("*.html") if p.is_file()], key=lambda p: natural_key(str(p)))
    pdf_files = sorted([p for p in src_folder.rglob("*.pdf") if p.is_file()], key=lambda p: natural_key(str(p)))
    return json_files, html_files, pdf_files


def collect_evidence_image_contexts(
    src_folder: Path,
    full_md: Path,
    image_files: list[Path],
    image_ref_sources: set[str],
) -> tuple[dict[Path, list[dict]], list[dict], dict[Path, dict[str, list[str]]]]:
    contexts_by_image: dict[Path, list[dict]] = {}
    missing_rows: list[dict] = []
    refs_by_text_file: dict[Path, dict[str, list[str]]] = {}

    def add_context(ref: str, source_file: Path, source_kind: str, **extra) -> None:
        if is_remote_url(ref):
            missing_rows.append({"clean_name": "", "source_folder": str(src_folder), "problem": f"remote_{source_kind}_image_ref", "reference": ref})
            return
        found = locate_local_asset(ref, source_file.parent if source_file.exists() else src_folder, image_files) or locate_local_asset(ref, src_folder, image_files)
        if found is None:
            missing_rows.append({"clean_name": "", "source_folder": str(src_folder), "problem": f"missing_{source_kind}_image", "reference": ref})
            return
        row = {
            "source_ref_kind": source_kind,
            "source_file": source_file,
            "source_ref": ref,
            "page_idx": extra.get("page_idx", ""),
            "block_id": extra.get("block_id", ""),
            "bbox": extra.get("bbox", ""),
            "block_type": extra.get("block_type", ""),
        }
        contexts_by_image.setdefault(found, []).append(row)
        refs_by_text_file.setdefault(source_file, {}).setdefault(ref, [])

    if "md" in image_ref_sources and full_md.exists():
        for ref in find_image_refs(read_text_safely(full_md)):
            add_context(ref, full_md, "md")

    json_files, html_files, _pdf_files = evidence_source_files(src_folder)
    if "json" in image_ref_sources:
        for jf in json_files:
            data = read_json_safely(jf, default=None)
            for ctx in json_image_ref_contexts(data, jf):
                add_context(
                    str(ctx.get("source_ref", "")),
                    jf,
                    "json",
                    page_idx=ctx.get("page_idx", ""),
                    block_id=ctx.get("block_id", ""),
                    bbox=ctx.get("bbox", ""),
                    block_type=ctx.get("block_type", ""),
                )

    if "html" in image_ref_sources:
        for hf in html_files:
            for ref in html_image_refs(read_text_safely(hf)):
                add_context(ref, hf, "html")

    return contexts_by_image, missing_rows, refs_by_text_file


def classify_evidence_image(image: Path, contexts: list[dict], *, keep_unreferenced_candidates: bool = True) -> tuple[str, str, str, str, str, str, str, str]:
    w, h, aspect, size_bytes = image_metrics_from_file(image)
    kinds = {str(c.get("source_ref_kind", "")) for c in contexts}
    block_types = " ".join(str(c.get("block_type", "")) for c in contexts).lower()
    usage_bucket = "unreferenced_candidate"
    candidate_kind = "unknown"
    keep_decision = "omit"
    review_status = "not_needed"
    reason_parts: list[str] = []

    if "md" in kinds:
        usage_bucket = "markdown_asset"
        keep_decision = "keep"
        review_status = "active"
        reason_parts.append("referenced_by_markdown")
    elif "json" in kinds or "html" in kinds:
        usage_bucket = "evidence_only"
        keep_decision = "keep"
        review_status = "review"
        reason_parts.append("referenced_by_json_or_html")

    if any(token in block_types for token in ["equation", "formula", "interline_equation", "inline_equation"]):
        candidate_kind = "equation_or_expression"
    elif "table" in block_types:
        candidate_kind = "table_candidate"
    elif any(token in block_types for token in ["figure", "image", "chart", "diagram"]):
        candidate_kind = "diagram_candidate"

    try:
        ar = float(aspect)
    except Exception:
        ar = 0.0
    try:
        wi, hi = int(w), int(h)
    except Exception:
        wi = hi = 0
    try:
        size = int(size_bytes)
    except Exception:
        size = 0

    if candidate_kind == "unknown":
        if ar >= 6.0 or (ar > 0 and ar <= 1.0 / 6.0):
            candidate_kind = "equation_or_expression"
            reason_parts.append("extreme_aspect_ratio")
        elif wi >= 220 and hi >= 120:
            candidate_kind = "diagram_candidate"
            reason_parts.append("large_balanced_or_tall_image")
        elif wi <= 45 and hi <= 45:
            candidate_kind = "qed_or_tiny_symbol"
            reason_parts.append("tiny_square_or_symbol")
        elif size <= 2500:
            candidate_kind = "logo_or_repeated_noise"
            reason_parts.append("small_file")

    if keep_decision == "omit" and keep_unreferenced_candidates and candidate_kind in {"equation_or_expression", "table_candidate", "diagram_candidate"}:
        keep_decision = "keep"
        review_status = "review"
        usage_bucket = "evidence_only"
        reason_parts.append("unreferenced_but_evidence_candidate")

    if keep_decision == "omit":
        usage_bucket = "omitted_noise"
        review_status = "omitted"
        reason_parts.append("not_referenced_by_md_json_html_and_not_kept_candidate")

    return usage_bucket, candidate_kind, keep_decision, review_status, w, h, aspect, ";".join(reason_parts)


def find_original_return_zip_for_folder(project: Path, src_folder: Path) -> Path | None:
    for folder in [src_folder] + list(src_folder.parents):
        candidate = folder / "original_return.zip"
        if candidate.exists() and candidate.is_file():
            return candidate
        try:
            folder.relative_to(project)
        except Exception:
            break
    return None


def should_cleanup_promoted_source(project: Path, src_folder: Path, original_zip: Path | None, storage_mode: str, cleanup_source: bool) -> bool:
    if storage_mode != "promote" or not cleanup_source or original_zip is None:
        return False
    try:
        src_folder.resolve().relative_to((role_path(project, "api_return_dir", "03_return_inbox/api")).resolve())
        return True
    except Exception:
        return False


def parse_image_ref_sources(value: str) -> set[str]:
    items = {x.strip().lower() for x in re.split(r"[,;]", str(value or "")) if x.strip()}
    return items or {"md", "json", "html"}


def normalize_one_api_return(
    project: Path,
    src_folder: Path,
    out_dir: Path | None,
    overwrite: bool,
    *,
    storage_mode: str = "promote",
    image_scope: str = "referenced-evidence",
    image_name_mode: str = "compact",
    image_ref_sources: str = "md,json,html",
    keep_original_zip: bool = True,
    cleanup_source: bool = False,
    write_debug_rename_map: bool = False,
) -> tuple[dict, list[dict], list[dict], list[dict]]:
    full_md = src_folder / "full.md"
    if not full_md.exists():
        found = find_full_md_under(src_folder)
        if found is None:
            return {
                "source_folder": str(src_folder),
                "data_id": api_return_data_id(project, src_folder),
                "clean_name": "",
                "output_folder": "",
                "status": "missing_full_md",
                "storage_mode": storage_mode,
                "image_scope": image_scope,
                "image_name_mode": image_name_mode,
                "image_ref_sources": image_ref_sources,
                "markdown_images": "",
                "evidence_images": "",
                "omitted_images": "",
                "missing_images": "",
                "json_files_rewritten": "",
                "html_files_rewritten": "",
                "evidence_files": "",
                "evidence_manifest": "",
                "image_inventory": "",
                "source_cleanup": "",
                "notes": "",
            }, [], [], []
        full_md = found
        src_folder = full_md.parent

    data_id = api_return_data_id(project, src_folder)
    clean_name = mineru_data_id_from_upload_row({"chunk_id": data_id})
    paths = active_chunk_paths(project, clean_name)
    chunk_dir = paths["chunk_dir"]
    active_img_dir = paths["images_dir"]
    evidence_dir = paths["evidence_dir"]
    evidence_images_dir = paths["evidence_images_dir"]
    evidence_json_dir = paths["evidence_json_dir"]
    clean_md_path = paths["markdown"]

    if chunk_dir.exists() and not overwrite:
        return {
            "source_folder": str(src_folder),
            "data_id": data_id,
            "clean_name": clean_name,
            "output_folder": str(chunk_dir),
            "status": "skipped_exists",
            "storage_mode": storage_mode,
            "image_scope": image_scope,
            "image_name_mode": image_name_mode,
            "image_ref_sources": image_ref_sources,
            "markdown_images": "",
            "evidence_images": "",
            "omitted_images": "",
            "missing_images": "",
            "json_files_rewritten": "",
            "html_files_rewritten": "",
            "evidence_files": "",
            "evidence_manifest": rel_to_project(project, paths["evidence_manifest"]) if paths["evidence_manifest"].exists() else "",
            "image_inventory": rel_to_project(project, paths["image_inventory"]) if paths["image_inventory"].exists() else "",
            "source_cleanup": "",
            "notes": "",
        }, [], [], []
    if chunk_dir.exists() and overwrite:
        shutil.rmtree(chunk_dir)

    chunk_dir.mkdir(parents=True, exist_ok=True)
    active_img_dir.mkdir(parents=True, exist_ok=True)
    evidence_dir.mkdir(parents=True, exist_ok=True)
    evidence_images_dir.mkdir(parents=True, exist_ok=True)
    evidence_json_dir.mkdir(parents=True, exist_ok=True)

    md_text = read_text_safely(full_md)
    image_files = all_image_files(src_folder)
    ref_sources = parse_image_ref_sources(image_ref_sources)
    contexts_by_image, missing_rows, _refs_by_text = collect_evidence_image_contexts(src_folder, full_md, image_files, ref_sources)

    kept_images: list[Path] = []
    omitted_images: list[Path] = []
    inventory_rows: list[dict] = []
    asset_rows: list[dict] = []
    debug_rows: list[dict] = []
    md_mapping: dict[str, str] = {}
    json_html_mapping: dict[str, str] = {}
    source_to_main_ref: dict[Path, str] = {}
    source_to_evidence_ref: dict[Path, str] = {}
    used_main: set[str] = set()
    used_evidence: set[str] = set()
    book_tag = compact_book_tag(project)
    chunk_tag = infer_client_chunk_tag(src_folder)

    if image_scope == "all":
        candidate_images = list(image_files)
    else:
        candidate_images = list(dict.fromkeys(list(contexts_by_image.keys()) + list(image_files)))

    markdown_images = 0
    evidence_images = 0
    for counter, image in enumerate(sorted(candidate_images, key=lambda p: natural_key(str(p))), start=1):
        contexts = contexts_by_image.get(image, [])
        usage_bucket, candidate_kind, keep_decision, review_status, w, h, aspect, reason = classify_evidence_image(
            image,
            contexts,
            keep_unreferenced_candidates=(image_scope in {"referenced-evidence", "candidates", "all"}),
        )
        if image_scope == "referenced-only" and not contexts:
            keep_decision = "omit"
            usage_bucket = "omitted_noise"
            review_status = "omitted"
            reason = (reason + ";" if reason else "") + "image_scope_referenced_only"

        suffix = image.suffix.lower() or ".img"
        if image_name_mode == "preserve":
            main_name = safe_filename_for_copy(image.name, max_stem_len=72, default_ext=suffix)
            evidence_name = main_name
        else:
            main_name = make_short_image_name(counter, book_tag, chunk_tag, suffix, used_main)
            evidence_name = make_short_image_name(counter, book_tag, chunk_tag, suffix, used_evidence)

        source_ref_kind_set = {str(c.get("source_ref_kind", "")) for c in contexts if c.get("source_ref_kind")}
        source_ref_kinds = sorted(source_ref_kind_set)
        source_refs = sorted({str(c.get("source_ref", "")) for c in contexts if c.get("source_ref")})
        page_idx = next((str(c.get("page_idx", "")) for c in contexts if str(c.get("page_idx", "")) != ""), "")
        block_id = next((str(c.get("block_id", "")) for c in contexts if str(c.get("block_id", "")) != ""), "")
        bbox = next((str(c.get("bbox", "")) for c in contexts if str(c.get("bbox", "")) != ""), "")

        current_path = ""
        if keep_decision == "keep":
            kept_images.append(image)
            if "md" in source_ref_kinds:
                dest = active_img_dir / main_name
                copy_file_safely(image, dest, overwrite=True)
                main_ref = f"images/{main_name}"
                source_to_main_ref[image] = main_ref
                markdown_images += 1
                current_path = rel_to_project(project, dest)
                for ref in source_refs:
                    if any(c.get("source_ref") == ref and c.get("source_ref_kind") == "md" for c in contexts):
                        md_mapping[ref] = main_ref
                asset_rows.append({
                    "clean_name": clean_name,
                    "source_folder": str(src_folder),
                    "old_ref": "",
                    "source_image": str(image),
                    "final_ref": main_ref,
                    "final_image": str(dest),
                    "status": usage_bucket,
                    "note": f"{candidate_kind};{reason}",
                })
            if source_ref_kind_set - {"md"} or usage_bucket == "evidence_only":
                dest = evidence_images_dir / evidence_name
                copy_file_safely(image, dest, overwrite=True)
                evidence_ref = f"../images/{evidence_name}"
                source_to_evidence_ref[image] = evidence_ref
                evidence_images += 1
                current_path = current_path or rel_to_project(project, dest)
                for ref in source_refs:
                    if any(c.get("source_ref") == ref and c.get("source_ref_kind") in {"json", "html"} for c in contexts):
                        json_html_mapping[ref] = evidence_ref
                asset_rows.append({
                    "clean_name": clean_name,
                    "source_folder": str(src_folder),
                    "old_ref": "",
                    "source_image": str(image),
                    "final_ref": evidence_ref,
                    "final_image": str(dest),
                    "status": usage_bucket,
                    "note": f"{candidate_kind};{reason}",
                })
            if not current_path:
                dest = evidence_images_dir / evidence_name
                copy_file_safely(image, dest, overwrite=True)
                current_path = rel_to_project(project, dest)
                evidence_images += 1
        else:
            omitted_images.append(image)
            current_path = rel_to_project(project, image)

        hash_short = file_hash_short(image, 10)
        inventory_rows.append({
            "chunk_id": clean_name,
            "image_id": f"img_{counter:05d}",
            "current_path": current_path,
            "usage_bucket": usage_bucket,
            "candidate_kind": candidate_kind,
            "source_ref_kind": "|".join(source_ref_kinds),
            "source_refs": "|".join(source_refs[:10]),
            "page_idx": page_idx,
            "block_id": block_id,
            "bbox": bbox,
            "width": w,
            "height": h,
            "aspect_ratio": aspect,
            "file_size_bytes": image.stat().st_size if image.exists() else "",
            "hash_short": hash_short,
            "keep_decision": keep_decision,
            "review_status": review_status,
            "reason": reason,
        })
        if write_debug_rename_map and keep_decision == "keep":
            debug_rows.append({
                "source_image": str(image),
                "main_ref": source_to_main_ref.get(image, ""),
                "evidence_ref": source_to_evidence_ref.get(image, ""),
                "hash_short": hash_short,
            })

    rewritten_md = replace_refs_in_text(md_text, md_mapping)
    write_text_safely(clean_md_path, rewritten_md)

    json_files, html_files, pdf_files = evidence_source_files(src_folder)
    json_rewritten = 0
    html_rewritten = 0
    for jf in json_files:
        rel_name = safe_filename_for_copy(jf.name, max_stem_len=96, default_ext=".json")
        dst = evidence_json_dir / rel_name
        new_text = replace_refs_literal(read_text_safely(jf), json_html_mapping)
        write_text_safely(dst, new_text)
        if new_text != read_text_safely(jf):
            json_rewritten += 1
    for hf in html_files:
        rel_name = safe_filename_for_copy(hf.name, max_stem_len=96, default_ext=".html")
        dst = evidence_json_dir / rel_name
        new_text = replace_refs_literal(read_text_safely(hf), json_html_mapping)
        write_text_safely(dst, new_text)
        if new_text != read_text_safely(hf):
            html_rewritten += 1
    for pf in pdf_files:
        if pf.name == "original_return.zip":
            continue
        dst = evidence_dir / safe_filename_for_copy(pf.name, max_stem_len=96, default_ext=".pdf")
        try:
            copy_file_safely(pf, dst, overwrite=True)
        except Exception:
            pass

    original_zip = find_original_return_zip_for_folder(project, src_folder)
    original_zip_rel = ""
    if keep_original_zip and original_zip is not None:
        try:
            copy_file_safely(original_zip, paths["original_zip"], overwrite=True)
            original_zip_rel = rel_to_project(project, paths["original_zip"])
        except Exception:
            original_zip_rel = ""

    if write_debug_rename_map and debug_rows:
        write_csv(paths["debug_rename_map"], debug_rows, ["source_image", "main_ref", "evidence_ref", "hash_short"])

    write_csv(paths["image_inventory"], inventory_rows, IMAGE_EVIDENCE_INVENTORY_FIELDS)

    source_cleanup = "not_requested"
    if should_cleanup_promoted_source(project, src_folder, original_zip, storage_mode, cleanup_source):
        try:
            shutil.rmtree(src_folder)
            source_cleanup = "deleted_extracted_source_after_promote"
        except Exception as e:
            source_cleanup = f"cleanup_failed:{repr(e)}"

    evidence_files = [p for p in evidence_dir.rglob("*") if p.is_file()]
    manifest = {
        "schema_version": "1",
        "data_id": data_id,
        "chunk_id": clean_name,
        "source_folder": str(src_folder),
        "normalized_folder": rel_to_project(project, chunk_dir),
        "storage_mode": storage_mode,
        "backup_policy": "original_zip_only" if original_zip_rel else "no_original_zip_found",
        "image_ref_sources": sorted(ref_sources),
        "image_scope": image_scope,
        "image_name_mode": image_name_mode,
        "images_seen": len(image_files),
        "images_kept": len(kept_images),
        "images_omitted": len(omitted_images),
        "markdown_images": markdown_images,
        "evidence_images": evidence_images,
        "json_files_rewritten": json_rewritten,
        "html_files_rewritten": html_rewritten,
        "old_name_logging": "debug_map_only" if write_debug_rename_map else "hash_only",
        "original_zip": original_zip_rel,
        "image_inventory": rel_to_project(project, paths["image_inventory"]),
        "source_cleanup": source_cleanup,
        "notes": "Active evidence package. The original ZIP is the reversible checkpoint when present.",
    }
    write_json_safely(paths["evidence_manifest"], manifest)
    write_json_safely(chunk_dir / "_mineru_evidence.json", manifest)

    status = {
        "source_folder": str(src_folder),
        "data_id": data_id,
        "clean_name": clean_name,
        "output_folder": str(chunk_dir),
        "status": "ok",
        "storage_mode": storage_mode,
        "image_scope": image_scope,
        "image_name_mode": image_name_mode,
        "image_ref_sources": ",".join(sorted(ref_sources)),
        "markdown_images": markdown_images,
        "evidence_images": evidence_images,
        "omitted_images": len(omitted_images),
        "missing_images": len(missing_rows),
        "json_files_rewritten": json_rewritten,
        "html_files_rewritten": html_rewritten,
        "evidence_files": len(evidence_files),
        "evidence_manifest": rel_to_project(project, paths["evidence_manifest"]),
        "image_inventory": rel_to_project(project, paths["image_inventory"]),
        "source_cleanup": source_cleanup,
        "notes": "active_evidence_package",
    }
    for row in missing_rows:
        row["clean_name"] = clean_name
    unused_rows = [{"clean_name": clean_name, "source_folder": str(src_folder), "unused_image": str(img)} for img in omitted_images]
    return status, missing_rows, unused_rows, asset_rows


def record_return_identity_from_normalized_api(project: Path, status_rows: list[dict]) -> None:
    rows = []
    for r in status_rows:
        if r.get("status") not in {"ok", "skipped_exists"}:
            continue
        src = Path(str(r.get("source_folder", "")))
        out = Path(str(r.get("output_folder", ""))) if r.get("output_folder") else Path("")
        data_id = str(r.get("data_id") or src.name)
        rows.append(make_return_identity_row(
            project,
            candidate_names=[data_id, src.name, out.name if str(out) else ""],
            return_kind="api_normalized",
            source_path=str(src / "full.md" if src else ""),
            return_name=data_id,
            return_container=find_api_return_meta(src).get("api_batch_id", ""),
            inner_name="full.md",
            working_name=out.name if str(out) else data_id,
            normalized_name=out.name if str(out) else "",
            status=str(r.get("status", "normalized")),
            extra_notes="from normalize-api-returns; evidence preserved in full/evidence inbox",
        ))
    if rows:
        upsert_return_identity_rows(project, rows)


def command_normalize_api_returns(args) -> None:
    project = project_path_from_args(args)
    load_project_storage_layout(project, create=True)
    out_dir = role_path(project, "normalized_dir", "04_normalized_mineru")
    reports_dir = role_path(project, "reports_dir", "07_reports")
    default_in_dir = ";".join([
        role_relative_path(project, "api_return_dir", "03_return_inbox/api"),
        role_relative_path(project, "client_return_dir", "03_return_inbox/client"),
    ])
    folders = find_api_return_folders(project, getattr(args, "in_dir", default_in_dir) or default_in_dir)
    if not folders:
        raise SystemExit(f"No full/evidence return folders containing full.md found under {getattr(args, 'in_dir', default_in_dir)}")
    status_rows: list[dict] = []
    missing_rows: list[dict] = []
    unused_rows: list[dict] = []
    asset_rows: list[dict] = []
    updates: dict[str, dict] = {}
    for folder in folders:
        data_id_hint = api_return_data_id(project, folder)
        if not section3_upload_match_exists(project, section3_candidate_names_for_path(folder, [data_id_hint])):
            status_rows.append({
                "source_folder": str(folder),
                "data_id": data_id_hint,
                "clean_name": "",
                "output_folder": "",
                "status": "skipped_unmatched_upload_scheme",
                "storage_mode": str(getattr(args, "storage_mode", "promote")),
                "image_scope": str(getattr(args, "image_scope", "referenced-evidence")),
                "image_name_mode": str(getattr(args, "image_name_mode", "compact")),
                "image_ref_sources": str(getattr(args, "image_ref_sources", "md,json,html")),
                "markdown_images": "",
                "evidence_images": "",
                "omitted_images": "",
                "missing_images": "",
                "json_files_rewritten": "",
                "html_files_rewritten": "",
                "evidence_files": "",
                "evidence_manifest": "",
                "image_inventory": "",
                "source_cleanup": "",
                "notes": "Return identity does not match upload_manifest.csv; skipped adoption.",
            })
            continue
        status, missing, unused, assets = normalize_one_api_return(
            project,
            folder,
            out_dir,
            overwrite=bool(getattr(args, "overwrite", False)),
            storage_mode=str(getattr(args, "storage_mode", "promote")),
            image_scope=str(getattr(args, "image_scope", "referenced-evidence")),
            image_name_mode=str(getattr(args, "image_name_mode", "compact")),
            image_ref_sources=str(getattr(args, "image_ref_sources", "md,json,html")),
            keep_original_zip=not bool(getattr(args, "no_keep_original_zip", False)),
            cleanup_source=bool(getattr(args, "cleanup_source_extracted", False)),
            write_debug_rename_map=bool(getattr(args, "write_debug_rename_map", False)),
        )
        status_rows.append(status)
        missing_rows.extend(missing)
        unused_rows.extend(unused)
        asset_rows.extend(assets)
        if status.get("status") in {"ok", "skipped_exists"} and status.get("data_id"):
            updates[str(status.get("data_id"))] = {
                "normalized_path": rel_to_project(project, Path(str(status.get("output_folder")))),
                "process_status": "normalized",
                "api_state": "normalized",
            }
    write_csv(reports_dir / "api_normalize_report.csv", status_rows, MINERU_API_NORMALIZE_FIELDS)
    write_csv(reports_dir / "api_asset_map.csv", asset_rows, ["clean_name", "source_folder", "old_ref", "source_image", "final_ref", "final_image", "status", "note"])
    write_csv(reports_dir / "api_missing_images.csv", missing_rows, ["clean_name", "source_folder", "problem", "reference"])
    write_csv(reports_dir / "api_unused_images.csv", unused_rows, ["clean_name", "source_folder", "unused_image"])
    record_return_identity_from_normalized_api(project, status_rows)
    if updates:
        update_upload_manifest_api_state(project, updates)
    section3_write_return_status_reports(project, source_command="normalize-api-returns")
    print(f"Normalized/promoted {len(status_rows)} full/evidence return folder(s).")
    print(f"Report: {reports_dir / 'api_normalize_report.csv'}")


def normalize_ingested_return_layers(project: Path, args) -> None:
    normalized_any = False
    try:
        command_normalize_api_returns(argparse.Namespace(
            project=str(project),
            in_dir="03_return_inbox/api;03_return_inbox/client",
            out_dir="04_normalized_mineru",
            reports_dir="07_reports",
            overwrite=getattr(args, "overwrite", False),
        ))
        normalized_any = True
    except SystemExit as e:
        print(f"normalize-api-returns skipped: {e}")
    except Exception as e:
        print(f"normalize-api-returns error: {e}")

    try:
        command_normalize_web(argparse.Namespace(
            project=str(project),
            in_dir="03_return_inbox/web",
            out_dir="04_normalized_mineru",
            reports_dir="07_reports",
            overwrite=getattr(args, "overwrite", False),
            sleep=getattr(args, "web_sleep", 0.1),
            copy_original_return=getattr(args, "web_copy_original_return", False),
            no_download_missing_remote=getattr(args, "web_no_download_missing_remote", False),
        ))
        normalized_any = True
    except SystemExit as e:
        print(f"normalize-web skipped: {e}")
    except Exception as e:
        print(f"normalize-web error: {e}")

    if normalized_any:
        command_register_normalized(argparse.Namespace(project=str(project), overwrite=False))


def json_image_refs_from_value(value) -> set[str]:
    refs: set[str] = set()
    if isinstance(value, dict):
        for key, item in value.items():
            if str(key).lower() in {"img_path", "image_path", "path"} and isinstance(item, str):
                if item.lower().endswith(tuple(IMAGE_EXTS)) or "images/" in item.replace("\\", "/"):
                    refs.add(item)
            refs |= json_image_refs_from_value(item)
    elif isinstance(value, list):
        for item in value:
            refs |= json_image_refs_from_value(item)
    return refs


def text_preview_from_block(block: dict) -> str:
    for key in ["text", "content", "paragraph_content", "title_content", "table_body", "code_body"]:
        value = block.get(key)
        if isinstance(value, str):
            text_value = re.sub(r"\s+", " ", value).strip()
            if text_value:
                return text_value[:180]
        if isinstance(value, list):
            joined = " ".join(str(x.get("content", x)) if isinstance(x, dict) else str(x) for x in value)
            joined = re.sub(r"\s+", " ", joined).strip()
            if joined:
                return joined[:180]
        if isinstance(value, dict):
            nested = text_preview_from_block(value)
            if nested:
                return nested
    return ""


def flatten_content_list_blocks(data) -> list[dict]:
    if isinstance(data, list):
        if data and all(isinstance(x, list) for x in data):
            rows: list[dict] = []
            for page_idx, page_blocks in enumerate(data):
                for item in page_blocks:
                    if isinstance(item, dict):
                        item = dict(item)
                        item.setdefault("page_idx", page_idx)
                        rows.append(item)
            return rows
        return [x for x in data if isinstance(x, dict)]
    return []


def collect_mineru_evidence_for_folder(project: Path, folder: Path) -> tuple[dict, list[dict], list[dict], list[dict]]:
    data_id = api_return_data_id(project, folder)
    full_md = active_markdown_for_folder(project, folder)
    md_refs: set[str] = set(find_image_refs(read_text_safely(full_md))) if full_md and full_md.exists() else set()
    image_files = all_image_files(folder)
    md_ref_paths: set[str] = set()
    for ref in md_refs:
        found = locate_local_asset(ref, folder, image_files)
        if found is not None:
            md_ref_paths.add(path_identity_key(found))

    json_files = sorted([p for p in folder.rglob("*") if p.is_file() and is_probable_json_file(p)], key=lambda p: natural_key(str(p)))
    pdf_files = sorted(folder.rglob("*.pdf"), key=lambda p: natural_key(str(p)))
    json_roles = {p: mineru_json_role_from_file(p) for p in json_files}
    content_jsons = [p for p in json_files if json_roles.get(p, "").startswith("content_list")]
    middle_jsons = [p for p in json_files if json_roles.get(p, "") in {"middle", "layout"}]
    model_jsons = [p for p in json_files if json_roles.get(p, "") == "model"]
    layout_pdfs = [p for p in pdf_files if "layout" in p.name.lower()]
    span_pdfs = [p for p in pdf_files if "span" in p.name.lower()]

    json_refs: set[str] = set()
    block_rows: list[dict] = []
    issues: list[dict] = []
    for json_file in content_jsons:
        data = read_json_safely(json_file, default=None)
        json_refs |= json_image_refs_from_value(data)
        for i, block in enumerate(flatten_content_list_blocks(data), start=1):
            img_path = str(block.get("img_path") or block.get("image_path") or "")
            block_rows.append({
                "data_id": data_id,
                "source_json": rel_to_project(project, json_file),
                "block_index": i,
                "page_idx": block.get("page_idx", ""),
                "type": block.get("type", ""),
                "text_level": block.get("text_level", block.get("level", "")),
                "has_image": "yes" if img_path else "no",
                "img_path": img_path,
                "text_preview": text_preview_from_block(block),
                "bbox": json.dumps(block.get("bbox", ""), ensure_ascii=False),
            })

    json_ref_paths: set[str] = set()
    for ref in json_refs:
        found = locate_local_asset(ref, folder, image_files)
        if found is not None:
            json_ref_paths.add(path_identity_key(found))
        else:
            issues.append({
                "data_id": data_id,
                "return_dir": rel_to_project(project, folder),
                "issue_type": "json_referenced_image_missing",
                "path": ref,
                "severity": "warning",
                "notes": "Image path appears in JSON evidence but was not found on disk.",
            })

    image_rows: list[dict] = []
    for image in image_files:
        key = path_identity_key(image)
        by_md = "yes" if key in md_ref_paths else "no"
        by_json = "yes" if key in json_ref_paths else "no"
        if by_md == "no" and by_json == "no":
            status = "unreferenced_by_md_or_json"
            issues.append({
                "data_id": data_id,
                "return_dir": rel_to_project(project, folder),
                "issue_type": "unreferenced_image",
                "path": rel_to_project(project, image),
                "severity": "info",
                "notes": "Image is present in return folder but not referenced by full.md or parsed JSON evidence.",
            })
        else:
            status = "referenced"
        image_rows.append({
            "data_id": data_id,
            "return_dir": rel_to_project(project, folder),
            "image_path": rel_to_project(project, image),
            "referenced_by_md": by_md,
            "referenced_by_json": by_json,
            "size_bytes": image.stat().st_size if image.exists() else "",
            "status": status,
        })

    for label, files, severity in [("content_list_json_missing", content_jsons, "warning"), ("middle_json_missing", middle_jsons, "info"), ("model_json_missing", model_jsons, "info"), ("layout_pdf_missing", layout_pdfs, "info"), ("span_pdf_missing", span_pdfs, "info")]:
        if not files:
            issues.append({
                "data_id": data_id,
                "return_dir": rel_to_project(project, folder),
                "issue_type": label,
                "path": "",
                "severity": severity,
                "notes": "Expected MinerU evidence file not found in this return folder.",
            })

    total_bytes = sum((p.stat().st_size if p.exists() else 0) for p in folder.rglob("*") if p.is_file())
    index_row = {
        "data_id": data_id,
        "return_dir": rel_to_project(project, folder),
        "full_md": rel_to_project(project, full_md) if full_md and full_md.exists() else "",
        "content_list_json": rel_to_project(project, content_jsons[0]) if content_jsons else "",
        "middle_json": rel_to_project(project, middle_jsons[0]) if middle_jsons else "",
        "model_json": rel_to_project(project, model_jsons[0]) if model_jsons else "",
        "layout_pdf": rel_to_project(project, layout_pdfs[0]) if layout_pdfs else "",
        "span_pdf": rel_to_project(project, span_pdfs[0]) if span_pdfs else "",
        "other_json_count": max(0, len(json_files) - len(content_jsons) - len(middle_jsons) - len(model_jsons)),
        "image_count": len(image_files),
        "referenced_image_count": len(md_ref_paths),
        "json_referenced_image_count": len(json_ref_paths),
        "unreferenced_image_count": sum(1 for r in image_rows if r.get("status") == "unreferenced_by_md_or_json"),
        "total_bytes": total_bytes,
        "status": "ok" if full_md and full_md.exists() else "missing_full_md",
        "notes": "",
    }
    return index_row, image_rows, block_rows, issues


def command_index_mineru_evidence(args) -> None:
    project = project_path_from_args(args)
    base_rel = getattr(args, "in_dir", "03_return_inbox/api")
    folders = find_api_return_folders(project, base_rel)
    if bool(getattr(args, "include_client", False)):
        folders.extend(find_return_folders(role_path(project, "client_return_dir", "03_return_inbox/client")))
    if not bool(getattr(args, "exclude_normalized", False)):
        folders.extend(find_active_evidence_chunk_folders(project))
    folders = sorted(set(folders), key=lambda p: natural_key(str(p)))
    index_rows: list[dict] = []
    image_rows: list[dict] = []
    block_rows: list[dict] = []
    issue_rows: list[dict] = []
    for folder in folders:
        index, images, blocks, issues = collect_mineru_evidence_for_folder(project, folder)
        index_rows.append(index)
        image_rows.extend(images)
        block_rows.extend(blocks)
        issue_rows.extend(issues)
    reports = project / getattr(args, "reports_dir", "07_reports")
    write_csv(reports / "mineru_evidence_index.csv", index_rows, MINERU_EVIDENCE_INDEX_FIELDS)
    write_csv(reports / "mineru_image_inventory.csv", image_rows, MINERU_EVIDENCE_IMAGE_FIELDS)
    write_csv(reports / "mineru_page_block_inventory.csv", block_rows, MINERU_PAGE_BLOCK_FIELDS)
    write_csv(reports / "mineru_possible_issues.csv", issue_rows, MINERU_POSSIBLE_ISSUE_FIELDS)
    print(f"Indexed MinerU evidence folders: {len(index_rows)}")
    print(f"Evidence index: {reports / 'mineru_evidence_index.csv'}")


def command_inspect_mineru_evidence(args) -> None:
    project = project_path_from_args(args)
    chunk = str(getattr(args, "chunk", "") or "").strip()
    if not chunk:
        raise SystemExit("Pass --chunk <data_id-or-upload-name>.")
    folders = [f for f in find_api_return_folders(project, getattr(args, "in_dir", "03_return_inbox/api")) if chunk in str(f)]
    if not folders:
        raise SystemExit(f"No API evidence folder matched chunk: {chunk}")
    folder = folders[0]
    index, images, blocks, issues = collect_mineru_evidence_for_folder(project, folder)
    out = project / "07_reports" / f"MINERU_EVIDENCE_{mineru_data_id_from_upload_row({'chunk_id': chunk})}.md"
    lines = [
        f"# MinerU Evidence: {index.get('data_id', chunk)}",
        "",
        f"Return folder: `{index.get('return_dir', '')}`",
        f"Full Markdown: `{index.get('full_md', '')}`",
        f"Content list: `{index.get('content_list_json', '')}`",
        f"Middle/layout JSON: `{index.get('middle_json', '')}`",
        f"Model JSON: `{index.get('model_json', '')}`",
        f"Layout PDF: `{index.get('layout_pdf', '')}`",
        f"Span PDF: `{index.get('span_pdf', '')}`",
        "",
        f"Images: {index.get('image_count', 0)} total; {index.get('unreferenced_image_count', 0)} unreferenced by Markdown/JSON.",
        "",
        "## Possible issues",
        "",
    ]
    if issues:
        for issue in issues[:200]:
            lines.append(f"- **{issue.get('severity','')}** `{issue.get('issue_type','')}`: {issue.get('path','')} {issue.get('notes','')}")
    else:
        lines.append("No obvious issues found.")
    lines.extend(["", "## First content-list blocks", ""])
    for block in blocks[:50]:
        lines.append(f"- p{block.get('page_idx','?')} `{block.get('type','')}` level={block.get('text_level','')} image={block.get('img_path','')} — {block.get('text_preview','')}")
    write_text_safely(out, "\n".join(lines) + "\n")
    print(f"Wrote: {out}")



def best_chapter_plan_match(project: Path, chunk_name: str, md_path: Path) -> tuple[int | None, int, str]:
    rows = read_csv(project / "01_plan" / "chapter_plan.csv")
    if not rows:
        return None, 0, "no_chapter_plan"
    text_aliases = name_aliases(chunk_name) | name_aliases(md_path.name) | name_aliases(md_path.parent.name)
    text = " ".join(text_aliases).lower()
    page_range = extract_page_range(" ".join([chunk_name, md_path.name, md_path.parent.name]))
    best: tuple[int | None, int, str] = (None, 0, "no_match")
    for i, row in enumerate(rows):
        score = 0
        reasons = []
        for key in ["unit_id", "chapter_id", "title"]:
            value = sanitize_name(row.get(key, "")).lower()
            if value and value in text:
                score += 150
                reasons.append(key)
        try:
            a, b = int(float(row.get("pdf_start", ""))), int(float(row.get("pdf_end", "")))
        except Exception:
            a = b = -1
        if page_range is not None:
            if a == page_range[0] and b == page_range[1]:
                score += 250
                reasons.append("page_range_exact")
            elif a <= page_range[0] <= b:
                score += 100
                reasons.append("page_start_inside")
        if score > best[1]:
            best = (i, score, "+".join(reasons) if reasons else "score")
    return best


def assembly_order_info(project: Path, chunk_name: str, md_path: Path) -> tuple[tuple, str, int]:
    """Return (sort_key, order_source, score). Preference: return identity, upload manifest, page range, chapter plan, natural."""
    rid_row, rid_score, rid_reason = best_return_identity_match(project, chunk_name, md_path)
    if rid_row is not None and rid_score >= 200:
        try:
            ui = int(float(rid_row.get("upload_index", ""))) if rid_row.get("upload_index") else None
        except Exception:
            ui = None
        try:
            ps = int(float(rid_row.get("page_start", ""))) if rid_row.get("page_start") else None
        except Exception:
            ps = None
        try:
            pe = int(float(rid_row.get("page_end", ""))) if rid_row.get("page_end") else None
        except Exception:
            pe = None
        if ui is not None:
            return (0, ui, chunk_name), f"return_identity:{rid_reason}", rid_score
        if ps is not None:
            return (0, 999999, ps, pe or ps, chunk_name), f"return_identity:{rid_reason}", rid_score

    upload_index = extract_upload_index(chunk_name) or extract_upload_index(md_path.name) or extract_upload_index(md_path.parent.name)
    if upload_index is not None:
        return (1, upload_index, chunk_name), "upload_index_prefix", 999

    manifest_idx, manifest_score, manifest_reason = best_upload_manifest_match(project, chunk_name, md_path)
    if manifest_idx is not None and manifest_score >= 200:
        return (1, manifest_idx, chunk_name), f"upload_manifest:{manifest_reason}", manifest_score

    page_range = extract_page_range(" ".join([chunk_name, md_path.name, md_path.parent.name]))
    if page_range is not None:
        return (2, page_range[0], page_range[1], chunk_name), "filename_page_range", 800

    chapter_idx, chapter_score, chapter_reason = best_chapter_plan_match(project, chunk_name, md_path)
    if chapter_idx is not None and chapter_score >= 100:
        return (3, chapter_idx, chunk_name), f"chapter_plan:{chapter_reason}", chapter_score

    return (9, natural_key(chunk_name), chunk_name), "natural_filename", 0


def find_chunk_markdowns(base_dir: Path) -> list[tuple[str, Path, Path]]:
    """Find chunk-like Markdown files under a normalised/repaired/marked layer."""
    chunks: list[tuple[str, Path, Path]] = []
    if not base_dir.exists():
        return chunks
    for child in sorted(base_dir.iterdir(), key=lambda p: natural_key(p.name)):
        if child.is_dir():
            md = child / f"{child.name}.md"
            if not md.exists():
                candidates = sorted([p for p in child.glob("*.md") if p.is_file()], key=lambda p: p.name.lower())
                md = candidates[0] if candidates else md
            if md.exists():
                chunks.append((child.name, child, md))
        elif child.is_file() and child.suffix.lower() == ".md":
            stem = sanitize_name(child.stem)
            chunks.append((stem, child.parent, child))
    return chunks



ASSEMBLY_ORDER_FIELDS = [
    "order", "include", "detected_kind", "detected_number", "display_title", "chunk_name",
    "md_path", "source_layer", "confidence", "evidence", "notes"
]

ASSEMBLY_ORDER_STALENESS_FIELDS = [
    "row_kind", "order", "chunk_name", "md_path", "source_layer", "status",
    "identity_status", "identity_upload_name", "identity_normalized_name", "identity_score", "note"
]

ASSEMBLY_REPORT_FIELDS = [
    "order", "chunk_name", "md_path", "assembled_chunk_start_line", "assembled_content_start_line",
    "assembled_content_end_line", "assembled_chunk_end_line", "images_copied", "order_source", "order_score",
    "identity_upload_name", "identity_upload_index", "identity_page_start", "identity_page_end",
    "identity_confidence", "stale_order_warning", "problems"
]

NUMBER_WORDS = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
}
ROMAN_VALUES = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100, "d": 500, "m": 1000}

# These regexes are deliberately broad because this layer is only a draft-order detector.
# The user can still edit/save the final assembly_order.csv before assembly.
NUMERIC_TOKEN = r"(?:\d+(?:[._-]\d+)*|[ivxlcdm]{1,12}|(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:[\s_-]+(?:one|two|three|four|five|six|seven|eight|nine))?)"
ORDER_SEP = r"(?:[\s_.\-:#]*|[\s_.\-:#]*(?:no|num|number|nr|n|part|pt)[\s_.\-:#]*)"
WEEK_RE = re.compile(
    rf"(?ix)(?<![a-z0-9])(?P<label>weeks?|weekly|wks?|wkno|wknum|wkn|wk|w){ORDER_SEP}(?P<num>{NUMERIC_TOKEN})(?![a-z])"
)
CHAPTER_RE = re.compile(
    rf"(?ix)(?<![a-z0-9])(?P<label>chapters?|chapter|chaps?|chap|chpt|chp|ch|cpt|c){ORDER_SEP}(?P<num>{NUMERIC_TOKEN})(?![a-z])"
)
# Low-priority structural aliases. These are useful for orphan files, but should not outrank week/chapter.
UNIT_RE = re.compile(
    rf"(?ix)(?<![a-z0-9])(?P<label>units?|modules?|mod|sections?|sect|sec|lessons?|lesson|lectures?|lecture|lec|classes|class|parts?|pt){ORDER_SEP}(?P<num>{NUMERIC_TOKEN})(?![a-z])"
)


def roman_to_int(text: str) -> int | None:
    s = text.lower().strip()
    if not s or any(ch not in ROMAN_VALUES for ch in s):
        return None
    total = 0
    prev = 0
    for ch in reversed(s):
        val = ROMAN_VALUES[ch]
        if val < prev:
            total -= val
        else:
            total += val
            prev = val
    # Avoid treating arbitrary repeated letters as useful chapter numbers.
    if total <= 0 or total > 200:
        return None
    return total


def word_number_to_int(text: str) -> int | None:
    s = re.sub(r"[\s_-]+", " ", text.lower().strip())
    parts = s.split()
    if not parts:
        return None
    if len(parts) == 1:
        return NUMBER_WORDS.get(parts[0])
    if len(parts) == 2 and parts[0] in NUMBER_WORDS and parts[1] in NUMBER_WORDS:
        tens = NUMBER_WORDS[parts[0]]
        ones = NUMBER_WORDS[parts[1]]
        if tens >= 20 and 1 <= ones <= 9:
            return tens + ones
    return None


def order_number_tuple(token: str) -> tuple[int, ...]:
    raw = str(token).strip().lower()
    raw = raw.strip(" ._-:#")
    if re.fullmatch(r"\d+(?:[._-]\d+)*", raw):
        return tuple(int(x) for x in re.split(r"[._-]", raw) if x != "")
    roman = roman_to_int(raw)
    if roman is not None:
        return (roman,)
    word = word_number_to_int(raw)
    if word is not None:
        return (word,)
    return (999999,)


def number_tuple_text(nums: tuple[int, ...]) -> str:
    if not nums or nums == (999999,):
        return ""
    return ".".join(str(n) for n in nums)


def first_markdown_heading(md_path: Path, max_lines: int = 80) -> str:
    try:
        for i, line in enumerate(read_text_safely(md_path).splitlines(), start=1):
            if i > max_lines:
                break
            m = re.match(r"^\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$", line)
            if m:
                title = re.sub(r"<[^>]+>", " ", m.group(1)).strip()
                title = re.sub(r"\s+", " ", title)
                if title:
                    return title
    except Exception:
        return ""
    return ""


def infer_order_from_text(text: str, order_mode: str = "week-first") -> dict:
    """Infer a structural order token from one evidence string."""
    candidates = []
    mode = (order_mode or "week-first").strip().lower()
    if mode == "filename-only":
        return {"kind": "unknown", "num_tuple": (999999,), "num": "", "source": "filename_only", "match": ""}

    kind_priority = {
        "week": 0 if mode != "chapter-first" else 1,
        "chapter": 1 if mode != "chapter-first" else 0,
        "unit": 2,
    }
    for kind, pattern in (("week", WEEK_RE), ("chapter", CHAPTER_RE), ("unit", UNIT_RE)):
        for m in pattern.finditer(text or ""):
            nums = order_number_tuple(m.group("num"))
            candidates.append({
                "kind": kind,
                "num_tuple": nums,
                "num": number_tuple_text(nums),
                "priority": kind_priority[kind],
                "match": m.group(0),
            })
    if not candidates:
        return {"kind": "unknown", "num_tuple": (999999,), "num": "", "source": "no_match", "match": ""}
    candidates.sort(key=lambda r: (r["priority"], r["num_tuple"], len(str(r["match"]))))
    best = candidates[0]
    return {"kind": best["kind"], "num_tuple": best["num_tuple"], "num": best["num"], "source": "regex", "match": best["match"]}


def infer_chunk_order_row(
    project: Path,
    source_layer: str,
    chunk_name: str,
    chunk_dir: Path,
    md_path: Path,
    order_mode: str = "week-first",
    identity_authority: IdentityAuthority | None = None,
) -> dict:
    rel_md = rel_to_project(project, md_path)
    heading = first_markdown_heading(md_path)
    title = heading or Path(chunk_name).stem.replace("_", " ").replace("-", " ").strip() or chunk_name
    title = re.sub(r"\s+", " ", title).strip()

    authority = identity_authority or IdentityAuthority(project)
    rid_row, rid_score, rid_reason = authority.best_identity_for_chunk(chunk_name, md_path)
    if rid_row is not None:
        ui = to_int_or_none(rid_row.get("upload_index", ""))
        pr = identity_row_page_range(rid_row)
        if ui is not None:
            detected_kind = "upload_index"
            detected_number = str(ui)
            confidence = "high" if rid_score >= 700 else "medium"
        elif pr is not None:
            detected_kind = "page_range"
            detected_number = str(pr[0])
            confidence = "high" if rid_score >= 700 else "medium"
        else:
            detected_kind = "identity"
            detected_number = ""
            confidence = "medium"
        notes = "; ".join([
            x for x in [
                f"upload_name={rid_row.get('upload_name', '')}" if rid_row.get("upload_name") else "",
                f"normalized_name={rid_row.get('normalized_name', '')}" if rid_row.get("normalized_name") else "",
                f"pages={rid_row.get('page_start', '')}-{rid_row.get('page_end', '')}" if rid_row.get("page_start") or rid_row.get("page_end") else "",
            ]
            if x
        ])
        return {
            "order": "",
            "include": "true",
            "detected_kind": detected_kind,
            "detected_number": detected_number,
            "display_title": title,
            "chunk_name": chunk_name,
            "md_path": rel_md,
            "source_layer": source_layer,
            "confidence": confidence,
            "evidence": f"return_identity:{rid_reason}",
            "notes": notes,
        }

    evidence_items = [
        ("folder", chunk_dir.name, 100),
        ("chunk_name", chunk_name, 98),
        ("md_file", md_path.name, 95),
        ("heading", heading, 70),
        ("rel_path", rel_md, 50),
    ]
    best = None
    for source, text_value, weight in evidence_items:
        if not text_value:
            continue
        inferred = infer_order_from_text(text_value, order_mode=order_mode)
        if inferred["kind"] == "unknown":
            continue
        score = weight
        score += {"week": 300, "chapter": 200, "unit": 100}.get(inferred["kind"], 0)
        candidate = {**inferred, "evidence_source": source, "evidence_text": text_value, "score": score}
        if best is None or (candidate["score"], -len(str(candidate["match"]))) > (best["score"], -len(str(best["match"]))):
            best = candidate
    if best is None:
        return {
            "order": "",
            "include": "true",
            "detected_kind": "unknown",
            "detected_number": "",
            "display_title": title,
            "chunk_name": chunk_name,
            "md_path": rel_md,
            "source_layer": source_layer,
            "confidence": "low",
            "evidence": "natural_filename",
            "notes": "check manually",
        }
    confidence = "high" if best["evidence_source"] in {"folder", "chunk_name", "md_file"} and best["kind"] in {"week", "chapter"} else "medium"
    return {
        "order": "",
        "include": "true",
        "detected_kind": best["kind"],
        "detected_number": best["num"],
        "display_title": title,
        "chunk_name": chunk_name,
        "md_path": rel_md,
        "source_layer": source_layer,
        "confidence": confidence,
        "evidence": f"{best['evidence_source']}:{best['match']}",
        "notes": "",
    }


def infer_assembly_order_rows(project: Path, source_layer: str = "04_normalized_mineru", order_mode: str = "week-first") -> list[dict]:
    source_dir = project / source_layer
    chunks = find_chunk_markdowns(source_dir)
    authority = IdentityAuthority(project)
    rows = [
        infer_chunk_order_row(project, source_layer, chunk_name, chunk_dir, md_path, order_mode=order_mode, identity_authority=authority)
        for chunk_name, chunk_dir, md_path in chunks
    ]

    def sort_key(row: dict):
        kind = str(row.get("detected_kind", "unknown"))
        evidence = str(row.get("evidence", ""))
        nums = order_number_tuple(str(row.get("detected_number", ""))) if row.get("detected_number") else (999999,)
        if evidence.startswith("return_identity:"):
            identity_priority = {"upload_index": 0, "page_range": 1, "identity": 2}.get(kind, 2)
            return (0, identity_priority, nums, natural_key(str(row.get("md_path", ""))))
        mode = (order_mode or "week-first").strip().lower()
        if mode == "filename-only":
            return (1, 0, (999999,), natural_key(str(row.get("md_path", ""))))
        kind_priority = {"week": 0, "chapter": 1, "unit": 2, "unknown": 9}
        if mode == "chapter-first":
            kind_priority = {"chapter": 0, "week": 1, "unit": 2, "unknown": 9}
        return (1, kind_priority.get(kind, 9), nums, natural_key(str(row.get("md_path", ""))))

    rows.sort(key=sort_key)
    for i, row in enumerate(rows, start=1):
        row["order"] = str(i)
    return rows


def assembly_order_path(project: Path) -> Path:
    return project / "01_plan" / "assembly_order.csv"


def truthy(value: str | bool | int | None) -> bool:
    return str(value).strip().lower() not in {"", "0", "false", "no", "n", "off"}


def load_assembly_order(project: Path, source_layer: str) -> dict[str, dict]:
    rows = read_csv(assembly_order_path(project))
    result: dict[str, dict] = {}
    for row in rows:
        if row.get("source_layer") and row.get("source_layer") != source_layer:
            # Still allow chunk_name fallback for renamed source layers; exact md_path mapping is layer-specific.
            pass
        md_path = str(row.get("md_path", "")).strip()
        chunk_name = str(row.get("chunk_name", "")).strip()
        if md_path:
            result[f"md:{md_path}"] = row
        if chunk_name:
            result[f"chunk:{chunk_name}"] = row
    return result


def assembly_order_row_for(project: Path, source_layer: str, chunk_name: str, md_path: Path, order_map: dict[str, dict]) -> dict | None:
    rel_md = rel_to_project(project, md_path)
    return order_map.get(f"md:{rel_md}") or order_map.get(f"chunk:{chunk_name}")


def assembly_order_staleness_report_path(project: Path) -> Path:
    return project / "07_reports" / "assembly_order_staleness_report.csv"


def assess_assembly_order_staleness(
    project: Path,
    source_layer: str,
    chunks: list[tuple[str, Path, Path]],
    order_rows: list[dict],
) -> list[dict]:
    authority = IdentityAuthority(project)
    chunk_by_md = {rel_to_project(project, md_path): (chunk_name, chunk_dir, md_path) for chunk_name, chunk_dir, md_path in chunks}
    chunk_by_name = {chunk_name: (chunk_name, chunk_dir, md_path) for chunk_name, chunk_dir, md_path in chunks}
    matched_order_ids: set[int] = set()
    rows: list[dict] = []

    for row in order_rows:
        row_id = id(row)
        md_rel = str(row.get("md_path", "")).strip()
        chunk_name = str(row.get("chunk_name", "")).strip()
        item = chunk_by_md.get(md_rel) or chunk_by_name.get(chunk_name)
        if item is None:
            rows.append({
                "row_kind": "saved_order",
                "order": row.get("order", ""),
                "chunk_name": chunk_name,
                "md_path": md_rel,
                "source_layer": row.get("source_layer", ""),
                "status": "stale_missing_chunk",
                "identity_status": "",
                "identity_upload_name": "",
                "identity_normalized_name": "",
                "identity_score": "",
                "note": "assembly_order.csv row does not match any current source-layer Markdown",
            })
            continue

        matched_order_ids.add(row_id)
        current_chunk, _chunk_dir, md_path = item
        rid_row, rid_score, rid_reason = authority.best_identity_for_chunk(current_chunk, md_path)
        identity_exists = bool(authority.identity_rows)
        if identity_exists and rid_row is None:
            identity_status = "detached_from_return_identity"
            status = "warning"
            note = "current chunk has no confident return_identity_manifest.csv match"
        else:
            identity_status = "matched" if rid_row is not None else "not_available"
            status = "ok"
            note = rid_reason if rid_row is not None else "no return identity manifest"
        rows.append({
            "row_kind": "saved_order",
            "order": row.get("order", ""),
            "chunk_name": current_chunk,
            "md_path": rel_to_project(project, md_path),
            "source_layer": row.get("source_layer", source_layer),
            "status": status,
            "identity_status": identity_status,
            "identity_upload_name": rid_row.get("upload_name", "") if rid_row else "",
            "identity_normalized_name": rid_row.get("normalized_name", "") if rid_row else "",
            "identity_score": rid_score if rid_row else "",
            "note": note,
        })

    for chunk_name, _chunk_dir, md_path in chunks:
        rel_md = rel_to_project(project, md_path)
        if any((row.get("md_path") == rel_md or row.get("chunk_name") == chunk_name) for row in order_rows):
            continue
        rid_row, rid_score, rid_reason = authority.best_identity_for_chunk(chunk_name, md_path)
        rows.append({
            "row_kind": "current_chunk",
            "order": "",
            "chunk_name": chunk_name,
            "md_path": rel_md,
            "source_layer": source_layer,
            "status": "missing_from_assembly_order",
            "identity_status": "matched" if rid_row is not None else ("detached_from_return_identity" if authority.identity_rows else "not_available"),
            "identity_upload_name": rid_row.get("upload_name", "") if rid_row else "",
            "identity_normalized_name": rid_row.get("normalized_name", "") if rid_row else "",
            "identity_score": rid_score if rid_row else "",
            "note": rid_reason if rid_row is not None else "chunk exists but has no assembly_order.csv row",
        })

    return rows


def write_assembly_order_staleness_report(
    project: Path,
    source_layer: str,
    chunks: list[tuple[str, Path, Path]],
    order_rows: list[dict],
) -> list[dict]:
    rows = assess_assembly_order_staleness(project, source_layer, chunks, order_rows)
    write_csv(assembly_order_staleness_report_path(project), rows, ASSEMBLY_ORDER_STALENESS_FIELDS)
    return rows


def assembly_staleness_warning_for_chunk(rows: list[dict], chunk_name: str, md_path: Path, project: Path) -> str:
    rel_md = rel_to_project(project, md_path)
    for row in rows:
        if row.get("chunk_name") == chunk_name or row.get("md_path") == rel_md:
            status = str(row.get("status", ""))
            identity_status = str(row.get("identity_status", ""))
            if status != "ok":
                return status
            if identity_status == "detached_from_return_identity":
                return identity_status
    return ""


def command_assembly_order_init(args) -> None:
    project = project_path_from_args(args)
    source_layer = args.source_layer
    source_dir = project / source_layer
    if not source_dir.exists():
        raise SystemExit(f"Source layer not found: {source_dir}")
    path = assembly_order_path(project)
    if path.exists() and not args.overwrite:
        raise SystemExit(f"Assembly order already exists. Use --overwrite to replace: {path}")
    rows = infer_assembly_order_rows(project, source_layer=source_layer, order_mode=args.order_mode)
    write_csv(path, rows, ASSEMBLY_ORDER_FIELDS)
    print(f"Wrote assembly order with {len(rows)} row(s): {path}")
    if rows:
        high = sum(1 for r in rows if r.get("confidence") == "high")
        low = sum(1 for r in rows if r.get("confidence") == "low")
        print(f"Detected high-confidence rows: {high}; manual-check rows: {low}")

def default_assembled_path(project: Path, suffix: str = "combined_raw") -> Path:
    manifest = parse_simple_manifest(project)
    book_id = sanitize_name(manifest.get("book_id", "combined"))
    return project / "06_assembled" / f"{book_id}_{suffix}.md"


def latest_assembled_file(project: Path) -> Path | None:
    folder = project / "06_assembled"
    if not folder.exists():
        return None
    candidates = sorted(
        [p for p in folder.glob("*.md") if p.is_file() and not p.name.endswith(".toc.md")],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    return candidates[0] if candidates else None


def rewrite_chunk_image_links(md: str, chunk_name: str, chunk_dir: Path, assets_dir: Path) -> tuple[str, int, list[str]]:
    """Copy chunk images into assembled assets and rewrite links to assets/."""
    image_dir = chunk_dir / "images"
    copied = 0
    problems: list[str] = []
    mapping: dict[str, str] = {}

    if image_dir.exists():
        for img in sorted(image_dir.iterdir(), key=lambda p: p.name.lower()):
            if not img.is_file() or img.suffix.lower() not in IMAGE_EXTS:
                continue
            dest_name = img.name
            dest = assets_dir / dest_name
            if dest.exists() and dest.read_bytes() != img.read_bytes():
                # Collision: use chunk-prefixed asset name.
                dest_name = f"{sanitize_name(chunk_name)}__{img.name}"
                dest = assets_dir / dest_name
                problems.append(f"asset_name_collision_renamed:{img.name}->{dest_name}")
            if not dest.exists():
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(img, dest)
                copied += 1
            mapping[f"images/{img.name}"] = f"assets/{dest_name}"
            mapping[f"./images/{img.name}"] = f"assets/{dest_name}"

    # Replace exact local paths first.
    for old, new in sorted(mapping.items(), key=lambda x: len(x[0]), reverse=True):
        md = md.replace(old, new)
    # Common fallback.
    md = md.replace("](images/", "](assets/")
    md = md.replace('src="images/', 'src="assets/')
    md = md.replace("src='images/", "src='assets/")
    return md, copied, problems


def command_assemble(args) -> None:
    project = project_path_from_args(args)
    source_dir = project / args.normalized_dir
    out_path = (project / args.out).resolve() if args.out else default_assembled_path(project, "combined_raw")
    assets_dir = out_path.parent / "assets"
    reports_dir = project / "07_reports"
    reports_dir.mkdir(parents=True, exist_ok=True)

    if not source_dir.exists():
        raise SystemExit(f"Source layer not found: {source_dir}")
    if out_path.exists() and not args.overwrite:
        raise SystemExit(f"Output already exists. Use --overwrite to replace: {out_path}")
    if assets_dir.exists() and args.overwrite:
        shutil.rmtree(assets_dir)
    assets_dir.mkdir(parents=True, exist_ok=True)

    chunks = find_chunk_markdowns(source_dir)
    if not chunks:
        raise SystemExit(f"No Markdown files found under source layer: {source_dir}")

    order_details: dict[str, tuple[str, int]] = {}
    order_rows = [] if args.ignore_assembly_order else read_csv(assembly_order_path(project))
    order_map = {} if args.ignore_assembly_order else load_assembly_order(project, args.normalized_dir)
    if order_rows:
        staleness_rows = write_assembly_order_staleness_report(project, args.normalized_dir, chunks, order_rows)
        stale_problem_rows = [
            r for r in staleness_rows
            if r.get("status") not in {"ok", ""} or r.get("identity_status") == "detached_from_return_identity"
        ]
        if stale_problem_rows:
            print(f"Warning: {len(stale_problem_rows)} assembly_order.csv stale/detached row(s). See {assembly_order_staleness_report_path(project)}")
    else:
        staleness_rows = []
        write_csv(assembly_order_staleness_report_path(project), staleness_rows, ASSEMBLY_ORDER_STALENESS_FIELDS)
    identity_authority = IdentityAuthority(project)

    def _assembly_order_sort_value(row: dict) -> tuple[int, tuple, str]:
        try:
            explicit = int(float(str(row.get("order", "")).strip()))
        except Exception:
            explicit = 999999
        return (explicit, natural_key(str(row.get("display_title") or row.get("chunk_name") or row.get("md_path") or "")), str(row.get("md_path", "")))

    filtered_chunks = []
    for item in chunks:
        chunk_name, _chunk_dir, md_path = item
        row = assembly_order_row_for(project, args.normalized_dir, chunk_name, md_path, order_map) if order_map else None
        if row is not None and not truthy(row.get("include", "true")):
            order_details[chunk_name] = ("assembly_order:excluded", 1000)
            continue
        filtered_chunks.append(item)
    chunks = filtered_chunks

    def _assemble_sort(item):
        chunk_name, _chunk_dir, md_path = item
        row = assembly_order_row_for(project, args.normalized_dir, chunk_name, md_path, order_map) if order_map else None
        if row is not None:
            order_details[chunk_name] = ("assembly_order", 1000)
            return (0, _assembly_order_sort_value(row), chunk_name)
        key, source, score = assembly_order_info(project, chunk_name, md_path)
        order_details[chunk_name] = (source, score)
        return (1, key, chunk_name)
    chunks.sort(key=_assemble_sort)

    if not chunks:
        raise SystemExit("No included Markdown chunks found. Check 01_plan/assembly_order.csv include values or rerun assembly-order-init.")

    manifest = parse_simple_manifest(project)
    book_id = sanitize_name(manifest.get("book_id", "combined"))
    assembled_lines: list[str] = []
    chunk_report: list[dict] = []
    line_map_rows: list[dict] = []

    def append_line(line: str, chunk_name: str = "", source_file: str = "", source_line: str | int = "", role: str = "") -> None:
        assembled_lines.append(line)
        if args.line_map == "full":
            line_map_rows.append({
                "assembled_line": len(assembled_lines),
                "chunk_id": chunk_name,
                "source_file": source_file,
                "source_line": source_line,
                "role": role,
            })

    append_line(f"# {book_id} combined Markdown", role="title")
    append_line("", role="blank")
    append_line("<!-- ASSEMBLED_BY: book_pipeline.py assemble -->", role="assembly_header")
    append_line(f"<!-- ASSEMBLED_SOURCE_LAYER: {rel_to_project(project, source_dir)} -->", role="assembly_header")
    append_line("<!-- NOTE: This may be selected scope, whole-file MinerU output, orphan intake, or planned chunks. -->", role="assembly_header")
    append_line("", role="blank")

    for idx, (chunk_name, chunk_dir, md_path) in enumerate(chunks, start=1):
        raw_lines = read_text_safely(md_path).strip().splitlines()
        md_text = "\n".join(raw_lines)
        md_text, copied, problems = rewrite_chunk_image_links(md_text, chunk_name, chunk_dir, assets_dir)
        md_lines = md_text.splitlines()

        append_line("", role="blank")
        start_boundary_line = len(assembled_lines) + 1
        append_line(
            f"<!-- CHUNK_START: {chunk_name} | source={rel_to_project(project, md_path)} | order={idx} -->",
            chunk_name,
            rel_to_project(project, md_path),
            "",
            "chunk_start",
        )
        append_line("", chunk_name, rel_to_project(project, md_path), "", "blank")
        first_content_line = len(assembled_lines) + 1
        for source_line_no, line in enumerate(md_lines, start=1):
            append_line(line, chunk_name, rel_to_project(project, md_path), source_line_no, "content")
        last_content_line = len(assembled_lines)
        append_line("", chunk_name, rel_to_project(project, md_path), "", "blank")
        end_boundary_line = len(assembled_lines) + 1
        append_line(
            f"<!-- CHUNK_END: {chunk_name} -->",
            chunk_name,
            rel_to_project(project, md_path),
            "",
            "chunk_end",
        )

        rid_row, rid_score, _rid_reason = identity_authority.best_identity_for_chunk(chunk_name, md_path)
        stale_warning = assembly_staleness_warning_for_chunk(staleness_rows, chunk_name, md_path, project)
        chunk_report.append({
            "order": idx,
            "chunk_name": chunk_name,
            "md_path": rel_to_project(project, md_path),
            "assembled_chunk_start_line": start_boundary_line,
            "assembled_content_start_line": first_content_line,
            "assembled_content_end_line": last_content_line,
            "assembled_chunk_end_line": end_boundary_line,
            "images_copied": copied,
            "order_source": order_details.get(chunk_name, ("", 0))[0],
            "order_score": order_details.get(chunk_name, ("", 0))[1],
            "identity_upload_name": rid_row.get("upload_name", "") if rid_row else "",
            "identity_upload_index": rid_row.get("upload_index", "") if rid_row else "",
            "identity_page_start": rid_row.get("page_start", "") if rid_row else "",
            "identity_page_end": rid_row.get("page_end", "") if rid_row else "",
            "identity_confidence": rid_row.get("confidence", rid_score) if rid_row else "",
            "stale_order_warning": stale_warning,
            "problems": ";".join(problems),
        })

    write_text_safely(out_path, "\n".join(assembled_lines) + "\n")
    write_csv(reports_dir / "assembly_report.csv", chunk_report, ASSEMBLY_REPORT_FIELDS)
    if args.line_map == "full":
        write_csv(reports_dir / "assembly_line_map.csv", line_map_rows, ["assembled_line", "chunk_id", "source_file", "source_line", "role"])
    elif args.line_map == "chunk":
        # Compact line map: one row per chunk. Usually enough for assembled-first regex work.
        write_csv(reports_dir / "assembly_line_map.csv", chunk_report, ASSEMBLY_REPORT_FIELDS)
    print(f"Assembled {len(chunks)} unit(s).")
    print(f"Output: {out_path}")
    print(f"Line map: {reports_dir / 'assembly_line_map.csv'}")


# -----------------------------------------------------------------------------
# Regex scan / handle insertion on assembled Markdown
# -----------------------------------------------------------------------------

REGEX_RULE_FIELDS = [
    "rule_id", "category", "regex", "flags", "scope", "handle_template", "enabled", "confidence", "notes"
]
REGEX_MATCH_FIELDS = [
    "match_id", "input_file", "line_no", "category", "rule_id", "matched_text", "handle_preview", "status", "edited_handle", "notes"
]
HANDLE_MAP_FIELDS = [
    "handle", "file", "line_no", "target_line_after_insert", "category", "rule_id", "match_id", "source_line_before_insert"
]


def slugify(text: str, max_len: int = 60) -> str:
    text = re.sub(r"<[^>]+>", " ", str(text))
    text = re.sub(r"[^A-Za-z0-9]+", "-", text.lower()).strip("-")
    return (text[:max_len].strip("-") or "unnamed")


def default_regex_rules() -> list[dict]:
    return [
        {
            "rule_id": "md_h1_chapter",
            "category": "chapter",
            "regex": r"^#\s+(?P<title>.+)$",
            "flags": "",
            "scope": "line",
            "handle_template": "<!-- BK:{book}:chapter:{slug_title} -->",
            "enabled": "yes",
            "confidence": "medium",
            "notes": "Markdown H1 as chapter/book-level unit.",
        },
        {
            "rule_id": "numbered_chapter",
            "category": "chapter",
            "regex": r"^\s*(Chapter\s+)?(?P<num>\d{1,2})\s+(?P<title>[A-Z][^\n]{2,})$",
            "flags": "IGNORECASE",
            "scope": "line",
            "handle_template": "<!-- BK:{book}:c{num}:chapter:{slug_title} -->",
            "enabled": "yes",
            "confidence": "medium",
            "notes": "Common numbered chapter line.",
        },
        {
            "rule_id": "theorem_line",
            "category": "theorem",
            "regex": r"^\s*(Theorem|Thm\.)\s*(?P<num>[0-9.]+)?\s*(?P<title>.*)$",
            "flags": "IGNORECASE",
            "scope": "line",
            "handle_template": "<!-- BK:{book}:thm:{num}:{slug_title} -->",
            "enabled": "yes",
            "confidence": "medium",
            "notes": "Theorem line. Edit for book-specific style.",
        },
        {
            "rule_id": "lemma_line",
            "category": "lemma",
            "regex": r"^\s*Lemma\s*(?P<num>[0-9.]+)?\s*(?P<title>.*)$",
            "flags": "IGNORECASE",
            "scope": "line",
            "handle_template": "<!-- BK:{book}:lem:{num}:{slug_title} -->",
            "enabled": "yes",
            "confidence": "medium",
            "notes": "Lemma line.",
        },
        {
            "rule_id": "corollary_line",
            "category": "corollary",
            "regex": r"^\s*Corollary\s*(?P<num>[0-9.]+)?\s*(?P<title>.*)$",
            "flags": "IGNORECASE",
            "scope": "line",
            "handle_template": "<!-- BK:{book}:cor:{num}:{slug_title} -->",
            "enabled": "yes",
            "confidence": "medium",
            "notes": "Corollary line.",
        },
        {
            "rule_id": "proof_line",
            "category": "proof",
            "regex": r"^\s*((?P<num>\d+(\.\d+)*)\s+)?Proof[:.]?\s*(?P<title>.*)$",
            "flags": "IGNORECASE",
            "scope": "line",
            "handle_template": "<!-- BK:{book}:proof:{num}:{line} -->",
            "enabled": "yes",
            "confidence": "medium",
            "notes": "Covers Proof:, Proof., and numbered Proof forms.",
        },
        {
            "rule_id": "example_line",
            "category": "example",
            "regex": r"^\s*Example\s*(?P<num>[0-9.]+)?\s*(?P<title>.*)$",
            "flags": "IGNORECASE",
            "scope": "line",
            "handle_template": "<!-- BK:{book}:ex:{num}:{slug_title} -->",
            "enabled": "yes",
            "confidence": "medium",
            "notes": "Example line.",
        },
        {
            "rule_id": "custom_little_piggy",
            "category": "custom",
            "regex": r"^\s*little piggy\b(?P<title>.*)$",
            "flags": "IGNORECASE",
            "scope": "line",
            "handle_template": "<!-- BK:{book}:custom:piggy:{match_index} -->",
            "enabled": "no",
            "confidence": "manual",
            "notes": "Example of arbitrary book-specific style. Enable/edit if needed.",
        },
    ]


def regex_rules_path(project: Path) -> Path:
    return project / "01_plan" / "regex_rules.csv"


def regex_review_path(project: Path) -> Path:
    return project / "05_review" / "regex" / "regex_review.csv"


def parse_regex_flags(flag_text: str) -> int:
    flags = 0
    for item in str(flag_text or "").replace("|", ",").replace(";", ",").split(","):
        item = item.strip().upper()
        if not item:
            continue
        if item in {"I", "IGNORECASE", "RE.I"}:
            flags |= re.IGNORECASE
        elif item in {"M", "MULTILINE", "RE.M"}:
            flags |= re.MULTILINE
        elif item in {"S", "DOTALL", "RE.S"}:
            flags |= re.DOTALL
    return flags


def render_handle_template(template: str, row: dict, match: re.Match, book_id: str, line_no: int, match_index: int) -> str:
    groups = {k: (v or "") for k, v in match.groupdict().items()}
    data = {
        "book": sanitize_name(book_id),
        "line": line_no,
        "match_index": match_index,
        "matched": match.group(0).strip(),
        "slug_match": slugify(match.group(0)),
        "category": row.get("category", "custom"),
        "rule_id": row.get("rule_id", "rule"),
    }
    data.update(groups)
    title = groups.get("title", "") or match.group(0)
    data["slug_title"] = slugify(title)
    # Avoid empty placeholders like {num} causing ugly double colons.
    try:
        rendered = template.format(**data)
    except Exception:
        rendered = f"<!-- BK:{data['book']}:{data['category']}:{data['rule_id']}:{line_no} -->"
    rendered = re.sub(r":{2,}", ":", rendered)
    rendered = rendered.replace(": -->", " -->")
    if not rendered.strip().startswith("<!--"):
        rendered = "<!-- " + rendered.strip() + " -->"
    return rendered.strip()


def command_regex_init(args) -> None:
    project = project_path_from_args(args)
    path = regex_rules_path(project)
    if path.exists() and not args.overwrite:
        print(f"Regex rules already exist: {path}")
        print("Use --overwrite to recreate defaults.")
        return
    write_csv(path, default_regex_rules(), REGEX_RULE_FIELDS)
    print(f"Created regex rules: {path}")


def resolve_assembled_input(project: Path, input_arg: str | None) -> Path:
    if input_arg:
        p = Path(input_arg)
        if not p.is_absolute():
            p = project / p
        if not p.exists():
            raise SystemExit(f"Input Markdown not found: {p}")
        return p.resolve()
    latest = latest_assembled_file(project)
    if latest:
        return latest.resolve()
    raise SystemExit("No assembled Markdown found. Run assemble first or pass --input path/to/file.md")


def command_regex_scan(args) -> None:
    project = project_path_from_args(args)
    input_file = resolve_assembled_input(project, args.input)
    rules = read_csv(regex_rules_path(project)) or default_regex_rules()
    book_id = sanitize_name(parse_simple_manifest(project).get("book_id", input_file.stem))
    lines = read_text_safely(input_file).splitlines()
    rows: list[dict] = []
    match_index = 1
    for line_no, line in enumerate(lines, start=1):
        # Do not treat the generated assembled-book title as a chapter candidate.
        if line_no == 1 and re.match(r"^#\s+.+\s+combined Markdown\s*$", line, flags=re.IGNORECASE):
            continue
        for rule in rules:
            if not boolish(rule.get("enabled"), default=False):
                continue
            pattern = rule.get("regex", "")
            if not pattern:
                continue
            try:
                rx = re.compile(pattern, parse_regex_flags(rule.get("flags", "")))
            except re.error as e:
                rows.append({
                    "match_id": f"regex_error_{match_index:06d}",
                    "input_file": rel_to_project(project, input_file),
                    "line_no": "",
                    "category": rule.get("category", ""),
                    "rule_id": rule.get("rule_id", ""),
                    "matched_text": f"REGEX ERROR: {e}",
                    "handle_preview": "",
                    "status": "regex_error",
                    "edited_handle": "",
                    "notes": rule.get("notes", ""),
                })
                match_index += 1
                continue
            m = rx.search(line)
            if not m:
                continue
            handle = render_handle_template(rule.get("handle_template", ""), rule, m, book_id, line_no, match_index)
            rows.append({
                "match_id": f"rx_{match_index:06d}",
                "input_file": rel_to_project(project, input_file),
                "line_no": line_no,
                "category": rule.get("category", ""),
                "rule_id": rule.get("rule_id", ""),
                "matched_text": line.strip()[:500],
                "handle_preview": handle,
                "status": "pending",
                "edited_handle": "",
                "notes": rule.get("notes", ""),
            })
            match_index += 1
    out = project / "07_reports" / "regex_matches.csv"
    review = regex_review_path(project)
    write_csv(out, rows, REGEX_MATCH_FIELDS)
    if not review.exists() or args.overwrite_review:
        write_csv(review, rows, REGEX_MATCH_FIELDS)
    print(f"Regex matches: {len(rows)}")
    print(f"Report: {out}")
    print(f"Review: {review}")


def command_regex_import_rules(args) -> None:
    project = project_path_from_args(args)
    source = Path(args.file)
    if not source.is_absolute():
        source = project / source
    rows = read_csv(source)
    if not rows:
        raise SystemExit(f"No rows found in rule file: {source}")
    fixed = [{k: row.get(k, "") for k in REGEX_RULE_FIELDS} for row in rows]
    dest = regex_rules_path(project)
    if args.append and dest.exists():
        existing = read_csv(dest)
        fixed = existing + fixed
    write_csv(dest, fixed, REGEX_RULE_FIELDS)
    print(f"Imported {len(rows)} regex rule(s) into {dest}")


def command_regex_review_html(args) -> None:
    project = project_path_from_args(args)
    review = regex_review_path(project)
    rows = read_csv(review)
    out = project / "05_review" / "regex" / "regex_review.html"
    parts = ["<!doctype html><meta charset='utf-8'><title>Regex Review</title>",
             "<style>body{font-family:Arial;margin:24px} table{border-collapse:collapse;width:100%}td,th{border:1px solid #ddd;padding:6px;vertical-align:top}code{white-space:pre-wrap}</style>",
             "<h1>Regex Review</h1><p>Edit <code>05_review/regex/regex_review.csv</code>: set <code>status=accept</code>, <code>reject</code>, or fill <code>edited_handle</code>.</p>",
             "<table><tr><th>line</th><th>category</th><th>rule</th><th>matched text</th><th>handle preview</th><th>status</th></tr>"]
    for r in rows:
        parts.append(
            f"<tr><td>{html.escape(str(r.get('line_no','')))}</td>"
            f"<td>{html.escape(r.get('category',''))}</td>"
            f"<td>{html.escape(r.get('rule_id',''))}</td>"
            f"<td><code>{html.escape(r.get('matched_text',''))}</code></td>"
            f"<td><code>{html.escape(r.get('edited_handle') or r.get('handle_preview',''))}</code></td>"
            f"<td>{html.escape(r.get('status',''))}</td></tr>"
        )
    parts.append("</table>")
    write_text_safely(out, "\n".join(parts))
    print(f"Wrote: {out}")


def accepted_status(value: str) -> bool:
    return str(value or "").strip().lower() in {"accept", "accepted", "yes", "insert", "insert_handle", "edit_handle"}


def handle_inner(handle: str) -> str:
    h = handle.strip()
    if h.startswith("<!--") and h.endswith("-->"):
        return h[4:-3].strip()
    return h


def command_insert_handles(args) -> None:
    project = project_path_from_args(args)
    input_file = resolve_assembled_input(project, args.input)
    out_path = (project / args.out).resolve() if args.out else input_file.with_name(input_file.stem.replace("_raw", "") + "_marked.md")
    if out_path.exists() and not args.overwrite:
        raise SystemExit(f"Output exists. Use --overwrite to replace: {out_path}")
    rows = read_csv(project / args.review)
    if not rows:
        raise SystemExit(f"No review rows found: {project / args.review}")
    source_lines = read_text_safely(input_file).splitlines()
    inserts: list[tuple[int, dict, str]] = []
    seen_handles: set[str] = set()
    log_rows: list[dict] = []
    for r in rows:
        accept_row = accepted_status(r.get("status", ""))
        if getattr(args, "accept_all", False) and str(r.get("status", "")).strip().lower() not in {"regex_error", "error", "reject", "rejected", "skip"}:
            accept_row = True
        if not accept_row:
            continue
        try:
            line_no = int(float(str(r.get("line_no", "")).strip()))
        except Exception:
            continue
        handle = (r.get("edited_handle") or r.get("handle_preview") or "").strip()
        if not handle:
            continue
        if handle in seen_handles:
            log_rows.append({**r, "insert_status": "duplicate_in_review", "handle": handle})
            continue
        seen_handles.add(handle)
        # Avoid inserting if handle already exists anywhere in source.
        if any(handle in line for line in source_lines):
            log_rows.append({**r, "insert_status": "already_exists", "handle": handle})
            continue
        inserts.append((line_no, r, handle))
    # Insert from bottom to top so source line numbers remain valid.
    output_lines = list(source_lines)
    for line_no, r, handle in sorted(inserts, key=lambda x: x[0], reverse=True):
        idx = max(0, min(len(output_lines), line_no - 1))
        output_lines.insert(idx, handle)
        log_rows.append({**r, "insert_status": "inserted", "handle": handle, "source_line_before_insert": line_no})
    write_text_safely(out_path, "\n".join(output_lines) + "\n")
    write_csv(project / "07_reports" / "handle_insert_log.csv", log_rows, list(REGEX_MATCH_FIELDS) + ["insert_status", "handle", "source_line_before_insert"])
    build_handle_map(project, out_path, log_rows)
    print(f"Inserted {sum(1 for r in log_rows if r.get('insert_status') == 'inserted')} handle(s).")
    print(f"Output: {out_path}")
    print(f"Handle map: {project / '07_reports' / 'handle_map.csv'}")


def build_handle_map(project: Path, marked_file: Path, insert_log_rows: list[dict] | None = None) -> None:
    log_by_handle = {}
    for r in insert_log_rows or []:
        h = r.get("handle", "")
        if h:
            log_by_handle[h] = r
    rows: list[dict] = []
    lines = read_text_safely(marked_file).splitlines()
    for i, line in enumerate(lines, start=1):
        if "<!--" in line and "BK:" in line and "-->" in line:
            handle = line.strip()
            r = log_by_handle.get(handle, {})
            rows.append({
                "handle": handle_inner(handle),
                "file": rel_to_project(project, marked_file),
                "line_no": i,
                "target_line_after_insert": i + 1,
                "category": r.get("category", ""),
                "rule_id": r.get("rule_id", ""),
                "match_id": r.get("match_id", ""),
                "source_line_before_insert": r.get("source_line_before_insert", ""),
            })
    write_csv(project / "07_reports" / "handle_map.csv", rows, HANDLE_MAP_FIELDS)


def command_handle_map(args) -> None:
    project = project_path_from_args(args)
    file = resolve_assembled_input(project, args.input)
    build_handle_map(project, file, None)
    print(f"Wrote: {project / '07_reports' / 'handle_map.csv'}")


DEFAULT_BAD_TOP_HEADING_REGEX = r"^#\s+(?P<title>(Proofs?|Examples?|Corollar(?:y|ies)|Theorems?|Lemmas?|Propositions?|Remarks?|Exercises?|Problems?|Solutions?)(\b.*)?)$"


def command_clean_assembled_headings(args) -> None:
    """Demote/remove MinerU-created false top-level headings in an assembled Markdown file."""
    project = project_path_from_args(args)
    input_file = resolve_assembled_input(project, args.input)
    out_path = (project / args.out).resolve() if args.out else input_file.with_name(input_file.stem + "_heading_cleaned.md")
    if out_path.exists() and not args.overwrite:
        raise SystemExit(f"Output exists. Use --overwrite to replace: {out_path}")
    pattern = args.regex or DEFAULT_BAD_TOP_HEADING_REGEX
    try:
        rx = re.compile(pattern, flags=re.IGNORECASE)
    except re.error as e:
        raise SystemExit(f"Bad regex: {e}")
    mode = args.mode
    lines = read_text_safely(input_file).splitlines()
    out_lines: list[str] = []
    rows: list[dict] = []
    for line_no, line in enumerate(lines, start=1):
        m = rx.match(line)
        if not m:
            out_lines.append(line)
            continue
        title = m.groupdict().get("title") or line.lstrip("# ").strip()
        if mode == "plain":
            new_line = title.strip()
        elif mode == "demote":
            new_line = "### " + title.strip()
        elif mode == "bold":
            new_line = "**" + title.strip() + "**"
        else:
            new_line = title.strip()
        out_lines.append(new_line)
        rows.append({
            "file": rel_to_project(project, input_file),
            "line_no": line_no,
            "old_line": line,
            "new_line": new_line,
            "mode": mode,
            "regex": pattern,
        })
    write_text_safely(out_path, "\n".join(out_lines) + "\n")
    write_csv(project / "07_reports" / "clean_heading_report.csv", rows, ["file", "line_no", "old_line", "new_line", "mode", "regex"])
    print(f"Cleaned false headings: {len(rows)}")
    print(f"Output: {out_path}")
    print(f"Report: {project / '07_reports' / 'clean_heading_report.csv'}")


def command_tag_cluster_map(args) -> None:
    """Group inserted BK handles by nearest chapter-level handle/category for assistant-readable review."""
    project = project_path_from_args(args)
    handle_rows = read_csv(project / "07_reports" / "handle_map.csv")
    if not handle_rows:
        raise SystemExit("No handle_map.csv found. Run insert-handles or handle-map first.")
    # Sort by line number and group under last category=chapter handle. If none, use FRONT/UNGROUPED.
    def line_key(r):
        try:
            return int(float(r.get("line_no", "0") or 0))
        except Exception:
            return 0
    handle_rows.sort(key=line_key)
    groups: dict[str, dict] = {}
    current = "FRONT_OR_UNGROUPED"
    for r in handle_rows:
        category = (r.get("category") or "unknown").strip().lower()
        handle = r.get("handle", "")
        if category in {"chapter", "part", "section"} and (category == "chapter" or args.section_as_group):
            current = handle or f"{category}_{line_key(r)}"
        g = groups.setdefault(current, {"group_handle": current, "items": [], "counts": {}})
        g["items"].append(r)
        g["counts"][category] = g["counts"].get(category, 0) + 1
    csv_rows: list[dict] = []
    md_lines = ["# Tag Cluster Map", "", "Grouped by nearest accepted chapter handle unless `--section-as-group` was used.", ""]
    for group_handle, g in groups.items():
        counts = g["counts"]
        summary = "; ".join(f"{k}:{v}" for k, v in sorted(counts.items()))
        csv_rows.append({"group_handle": group_handle, "counts": summary, "item_count": len(g["items"])})
        md_lines.append(f"## {group_handle}")
        md_lines.append("")
        md_lines.append(f"Count summary: `{summary}`")
        md_lines.append("")
        md_lines.append("| line | category | handle |")
        md_lines.append("|---:|---|---|")
        for r in g["items"]:
            md_lines.append(f"| {r.get('line_no','')} | {r.get('category','')} | `{r.get('handle','')}` |")
        md_lines.append("")
    out_csv = project / "07_reports" / "tag_cluster_map.csv"
    out_md = project / "07_reports" / "TAG_CLUSTER_MAP.md"
    write_csv(out_csv, csv_rows, ["group_handle", "counts", "item_count"])
    write_text_safely(out_md, "\n".join(md_lines) + "\n")
    print(f"Wrote: {out_csv}")
    print(f"Wrote: {out_md}")


def command_regex_status(args) -> None:
    project = project_path_from_args(args)
    matches = read_csv(project / "07_reports" / "regex_matches.csv")
    review = read_csv(regex_review_path(project))
    handles = read_csv(project / "07_reports" / "handle_map.csv")
    accepted = sum(1 for r in review if accepted_status(r.get("status", "")))
    lines = [
        "# Regex / Handle Status",
        "",
        f"Regex matches: {len(matches)}",
        f"Review rows: {len(review)}",
        f"Accepted rows: {accepted}",
        f"Handles mapped: {len(handles)}",
        "",
        "Typical route:",
        "",
        "```powershell",
        "python book_pipeline.py assemble --project . --line-map chunk --overwrite",
        "python book_pipeline.py regex-init --project .",
        "python book_pipeline.py regex-scan --project . --overwrite-review",
        "python book_pipeline.py regex-review-html --project .",
        "# edit 05_review/regex/regex_review.csv",
        "python book_pipeline.py approve-regex-review --project .",
        "python book_pipeline.py insert-handles --project . --overwrite",
        "python book_pipeline.py handle-map --project . --input 06_assembled/<book>_marked.md",
        "```",
    ]
    out = project / "07_reports" / "REGEX_STATUS.md"
    write_text_safely(out, "\n".join(lines) + "\n")
    if args.print:
        print("\n".join(lines))
    else:
        print(f"Wrote: {out}")


def command_approve_regex_review(args) -> None:
    """Approve review rows in one operation so insert-handles can run without manual CSV editing."""
    project = project_path_from_args(args)
    review_path = Path(args.review)
    if not review_path.is_absolute():
        review_path = project / review_path
    rows, fields = read_csv_with_fieldnames(review_path) if 'read_csv_with_fieldnames' in globals() else (read_csv(review_path), REGEX_MATCH_FIELDS)
    if not rows:
        raise SystemExit(f"No regex review rows found: {review_path}. Run regex-scan first.")
    if "status" not in fields:
        fields.append("status")
    changed = 0
    skipped = 0
    for r in rows:
        current = str(r.get("status", "")).strip().lower()
        if current in {"regex_error", "error"}:
            skipped += 1
            continue
        if getattr(args, "only_pending", False) and current not in {"", "pending", "review", "review_heading"}:
            skipped += 1
            continue
        if getattr(args, "only_with_handle", False) and not (r.get("edited_handle") or r.get("handle_preview")):
            skipped += 1
            continue
        if r.get("status") != "accept":
            r["status"] = "accept"
            changed += 1
    write_csv(review_path, rows, fields)
    # Refresh HTML so the UI reflects approval immediately.
    try:
        class _Args: pass
        a = _Args(); a.project = str(project)
        command_regex_review_html(a)
    except Exception:
        pass
    print(f"Approved {changed} regex review row(s). Skipped {skipped} row(s).")
    print(f"Review: {review_path}")



# -----------------------------------------------------------------------------
# Assistant patch + packet exchange portal
# -----------------------------------------------------------------------------

ASSISTANT_PATCH_REPORT_FIELDS = [
    "patch_id", "patch_file", "operation", "selector", "status", "matched_count",
    "target", "field", "old_value", "new_value", "message"
]


def read_csv_with_fieldnames(path: Path) -> tuple[list[dict], list[str]]:
    if not path.exists():
        return [], []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        return list(reader), list(reader.fieldnames or [])


def append_unique(seq: list[str], values) -> list[str]:
    out = list(seq)
    for v in values:
        v = str(v or "").strip()
        if v and v not in out:
            out.append(v)
    return out


def load_json_patch(path: Path) -> dict:
    try:
        return json.loads(read_text_safely(path))
    except json.JSONDecodeError as e:
        raise SystemExit(f"Assistant patch must be JSON. Error in {path}: {e}")


def simple_patch_template(project: Path) -> dict:
    latest = latest_assembled_file(project)
    return {
        "patch_id": "assistant_bookmark_batch_v1",
        "patch_role": "assistant_suggestion",
        "target": "regex_review",
        "base_file": rel_to_project(project, latest) if latest else "06_assembled/BOOK_combined_raw.md",
        "assistant_instructions": [
            "Produce JSON only. Do not use absolute paths.",
            "Prefer selectors by handle/id or match_id. Use text/context selectors only for batch fixes.",
            "Use row_updates to correct detected bookmarks/header actions in regex_review.csv.",
            "Use add_patterns to propose book-specific regex rules. Keep risky rules enabled=no until tested.",
        ],
        "add_columns": [
            {"name": "confidence", "type": "select", "options": ["low", "medium", "high"]},
            {"name": "warn", "type": "long_text"},
            {"name": "assistant_remark", "type": "long_text"},
        ],
        "row_updates": [
            {
                "purpose": "Clean one known item. Replace BOOK and id with the real candidate id.",
                "match": {"match_id": "rx_000001"},
                "set": {
                    "edited_handle": "<!-- id:BOOK.c03.thm.3-5 -->",
                    "confidence": "high",
                    "warn": "Do not slug the theorem's first sentence into the local marker.",
                    "status": "accept",
                },
            },
            {
                "purpose": "Batch-demote false top-level Example headings.",
                "match": {"matched_text_contains": "# Example"},
                "set": {
                    "heading_action": "demote",
                    "proposed_heading_level": "3",
                    "confidence": "medium",
                    "warn": "Likely false top-level heading from OCR/MinerU.",
                },
            },
        ],
        "add_patterns": [
            {
                "rule_id": "book_specific_theorem_v1",
                "category": "theorem",
                "regex": r"^\s*Theorem\s+(?P<num>\d+(?:\.\d+)*)\.\s+(?P<body>.+)$",
                "flags": "IGNORECASE",
                "scope": "line_or_heading_text",
                "handle_template": "<!-- id:{book}.thm.{num} -->",
                "enabled": "no",
                "confidence": "medium",
                "notes": "Example rule for untitled theorem sentences. Test before enabling.",
            }
        ],
    }


def command_assistant_patch_template(args) -> None:
    project = project_path_from_args(args)
    out = Path(args.out) if args.out else project / "05_review" / "regex" / "assistant_patch_template.json"
    if not out.is_absolute():
        out = project / out
    if out.exists() and not args.overwrite:
        print(f"Template already exists: {out}")
        print("Use --overwrite to recreate it.")
        return
    write_text_safely(out, json.dumps(simple_patch_template(project), ensure_ascii=False, indent=2) + "\n")
    print(f"Wrote assistant patch template: {out}")


def patch_selector_summary(selector: dict) -> str:
    if not selector:
        return "{}"
    return "; ".join(f"{k}={v}" for k, v in sorted(selector.items()))


def candidate_ids_for_row(row: dict) -> set[str]:
    ids = set()
    for k in ("handle", "edited_handle", "handle_preview", "manual_id", "id"):
        v = (row.get(k) or "").strip()
        if not v:
            continue
        if v.startswith("<!--"):
            v = handle_inner(v)
        m = re.search(r"\bid\s*:\s*([^;\s]+)", v)
        ids.add(m.group(1) if m else v)
    return {x for x in ids if x}


def review_row_matches_selector(row: dict, selector: dict) -> bool:
    for key, expected in (selector or {}).items():
        if expected is None or expected == "":
            continue
        exp = str(expected)
        key_lower = key.lower()
        if key_lower == "id":
            if exp not in candidate_ids_for_row(row):
                return False
        elif key_lower in {"match_id", "category", "rule_id", "status"}:
            if str(row.get(key_lower, "")) != exp:
                return False
        elif key_lower in {"line", "line_no"}:
            try:
                if int(float(str(row.get("line_no", "")))) != int(float(exp)):
                    return False
            except Exception:
                return False
        elif key_lower == "matched_text_contains":
            if exp.lower() not in str(row.get("matched_text", "")).lower():
                return False
        elif key_lower.endswith("_contains"):
            field = key_lower[:-9]
            if exp.lower() not in str(row.get(field, "")).lower():
                return False
        else:
            if str(row.get(key, "")) != exp:
                return False
    return True


def patch_column_names(add_columns) -> list[str]:
    names = []
    for c in add_columns or []:
        if isinstance(c, str):
            name = c.strip()
        elif isinstance(c, dict):
            name = str(c.get("name", "")).strip()
        else:
            name = ""
        if name and name not in names:
            names.append(name)
    return names


def command_apply_assistant_patch(args) -> None:
    project = project_path_from_args(args)
    patch_file = Path(args.file)
    if not patch_file.is_absolute():
        patch_file = project / patch_file
    patch = load_json_patch(patch_file)
    patch_id = str(patch.get("patch_id") or patch_file.stem)
    review_path = Path(args.review)
    if not review_path.is_absolute():
        review_path = project / review_path
    rows, fields = read_csv_with_fieldnames(review_path)
    if not rows:
        raise SystemExit(f"No review rows found: {review_path}. Run regex-scan first.")

    new_fields = append_unique(fields, patch_column_names(patch.get("add_columns", [])))
    for upd in patch.get("row_updates", []) or []:
        if isinstance(upd, dict) and isinstance(upd.get("set", {}), dict):
            new_fields = append_unique(new_fields, upd["set"].keys())
    report_rows = []

    for col in new_fields:
        if col not in fields:
            report_rows.append({
                "patch_id": patch_id, "patch_file": rel_to_project(project, patch_file),
                "operation": "add_column", "selector": "", "status": "preview" if args.dry_run else "applied",
                "matched_count": "", "target": rel_to_project(project, review_path), "field": col,
                "old_value": "", "new_value": "", "message": "column available in review CSV",
            })

    for upd in patch.get("row_updates", []) or []:
        if not isinstance(upd, dict) or not isinstance(upd.get("match"), dict) or not isinstance(upd.get("set"), dict):
            continue
        selector = upd["match"]
        set_map = upd["set"]
        matched = [i for i, r in enumerate(rows) if review_row_matches_selector(r, selector)]
        if not matched:
            report_rows.append({
                "patch_id": patch_id, "patch_file": rel_to_project(project, patch_file), "operation": "row_update",
                "selector": patch_selector_summary(selector), "status": "no_match", "matched_count": 0,
                "target": rel_to_project(project, review_path), "field": "", "old_value": "", "new_value": "",
                "message": "selector matched no rows",
            })
            continue
        for idx in matched:
            for field, value in set_map.items():
                old = rows[idx].get(field, "")
                new = json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else str(value)
                report_rows.append({
                    "patch_id": patch_id, "patch_file": rel_to_project(project, patch_file), "operation": "row_update",
                    "selector": patch_selector_summary(selector), "status": "preview" if args.dry_run else "applied",
                    "matched_count": len(matched), "target": f"{rel_to_project(project, review_path)}#{rows[idx].get('match_id','')}",
                    "field": field, "old_value": old, "new_value": new, "message": "",
                })
                if not args.dry_run:
                    rows[idx][field] = new

    patterns = patch.get("add_patterns", []) or []
    if patterns:
        rules_path = regex_rules_path(project)
        rule_rows, rule_fields = read_csv_with_fieldnames(rules_path)
        by_id = {r.get("rule_id", ""): i for i, r in enumerate(rule_rows)}
        for i, pat in enumerate(patterns, start=1):
            if not isinstance(pat, dict):
                continue
            fixed = {k: str(pat.get(k, "")) for k in REGEX_RULE_FIELDS}
            if not fixed["rule_id"]:
                fixed["rule_id"] = f"assistant_pattern_{i:03d}"
            if not fixed["enabled"]:
                fixed["enabled"] = "no"
            status = "preview" if args.dry_run else "applied"
            message = ""
            try:
                re.compile(fixed.get("regex", ""), parse_regex_flags(fixed.get("flags", "")))
            except re.error as e:
                status = "invalid_regex"
                message = str(e)
            if not args.dry_run and status != "invalid_regex":
                if fixed["rule_id"] in by_id:
                    rule_rows[by_id[fixed["rule_id"]]].update(fixed)
                    op = "update_pattern"
                else:
                    rule_rows.append(fixed)
                    op = "add_pattern"
            else:
                op = "add_pattern"
            report_rows.append({
                "patch_id": patch_id, "patch_file": rel_to_project(project, patch_file), "operation": op,
                "selector": fixed["rule_id"], "status": status, "matched_count": "", "target": rel_to_project(project, rules_path),
                "field": "regex", "old_value": "", "new_value": fixed.get("regex", ""), "message": message,
            })
        if not args.dry_run:
            write_csv(regex_rules_path(project), rule_rows, REGEX_RULE_FIELDS)

    out = project / "07_reports" / "assistant_patch_apply_report.csv"
    write_csv(out, report_rows, ASSISTANT_PATCH_REPORT_FIELDS)
    if not args.dry_run:
        write_csv(review_path, rows, new_fields)
        try:
            class _A: pass
            a = _A(); a.project = str(project)
            command_regex_review_html(a)
        except Exception:
            pass
    print(f"Assistant patch: {patch_id}")
    print(f"Mode: {'dry-run' if args.dry_run else 'applied'}")
    print(f"Report: {out}")


def packet_candidate_files(project: Path, input_file: Path | None) -> list[tuple[Path, str]]:
    files: list[tuple[Path, str]] = []
    def add(path: Path, arc: str | None = None):
        if path and path.exists() and path.is_file():
            files.append((path, arc or rel_to_project(project, path)))
    add(regex_rules_path(project))
    add(regex_review_path(project))
    add(project / "05_review" / "regex" / "regex_review.html")
    add(project / "07_reports" / "regex_matches.csv")
    add(project / "07_reports" / "handle_map.csv")
    add(project / "07_reports" / "tag_cluster_map.csv")
    add(project / "07_reports" / "TAG_CLUSTER_MAP.md")
    add(project / "07_reports" / "assembly_line_map.csv")
    add(project / "07_reports" / "assembly_chunk_map.csv")
    if input_file:
        add(input_file)
    else:
        latest = latest_assembled_file(project)
        if latest:
            add(latest)
    template = project / "05_review" / "regex" / "assistant_patch_template.json"
    if not template.exists():
        write_text_safely(template, json.dumps(simple_patch_template(project), ensure_ascii=False, indent=2) + "\n")
    add(template)
    return files


def assistant_packet_instructions(project: Path) -> str:
    return """# Assistant Work Packet Instructions

You are reviewing an assembled mathematical Markdown book and its regex/bookmark review layer.

Your output should be a single JSON file named `assistant_patch.json`. Do not use absolute paths.

Read these files first:

- `01_plan/regex_rules.csv`: current detector rules.
- `05_review/regex/regex_review.csv`: editable review rows.
- `07_reports/regex_matches.csv`: raw scan output.
- assembled Markdown in `06_assembled/`: book text to inspect.
- `assistant_patch_template.json`: schema/examples for your patch.

You may propose:

- `add_columns`: extra review columns such as confidence, warn, assistant_remark.
- `row_updates`: batch edits to regex_review.csv.
- `add_patterns`: new or revised regex rules.

Keep local Markdown markers thin, such as `<!-- id:BOOK.c03.thm.3-5 -->`.
Put explanations, warnings, and confidence in review columns, not in local markers.
Prefer selectors by id or match_id. Use text/context selectors for broad batch corrections. Use line numbers only as a fallback.
"""


def command_export_assistant_packet(args) -> None:
    project = project_path_from_args(args)
    input_file = resolve_assembled_input(project, args.input) if args.input else latest_assembled_file(project)
    packets_dir = project / "05_review" / "assistant_packets"
    packets_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    out = Path(args.out) if args.out else packets_dir / f"assistant_work_packet_{stamp}.zip"
    if not out.is_absolute():
        out = project / out
    if out.exists() and not args.overwrite:
        raise SystemExit(f"Packet exists. Use --overwrite: {out}")
    manifest_rows = []
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("ASSISTANT_INSTRUCTIONS.md", assistant_packet_instructions(project))
        manifest_rows.append({"archive_path": "ASSISTANT_INSTRUCTIONS.md", "source_path": "generated", "status": "included"})
        for src, arc in packet_candidate_files(project, input_file):
            try:
                z.write(src, arc)
                manifest_rows.append({"archive_path": arc, "source_path": rel_to_project(project, src), "status": "included"})
            except Exception as e:
                manifest_rows.append({"archive_path": arc, "source_path": rel_to_project(project, src), "status": f"error:{e!r}"})
        manifest_csv = "archive_path,source_path,status\n" + "\n".join(f"{r['archive_path']},{r['source_path']},{r['status']}" for r in manifest_rows) + "\n"
        z.writestr("PACKET_MANIFEST.csv", manifest_csv)
    write_csv(project / "07_reports" / "assistant_work_packet_manifest.csv", manifest_rows, ["archive_path", "source_path", "status"])
    print(f"Wrote assistant work packet: {out}")
    print(f"Manifest: {project / '07_reports' / 'assistant_work_packet_manifest.csv'}")

# -----------------------------------------------------------------------------
# Phase 2: manifest discipline, status, manual packet, deferred scope
# -----------------------------------------------------------------------------

STATUS_COLUMNS = [
    "upload_index", "batch_id", "chunk_id", "unit_id", "title",
    "pdf_start", "pdf_end", "page_count", "quality", "expected_pdf_name",
    "upload_pdf_exists", "return_status", "return_path", "normalized_status", "normalized_path",
    "image_review_status", "obvious_scan_status", "process_status",
    "upload_method", "api_task_id", "api_state", "api_error",
]


def find_upload_pdf(project: Path, row: dict) -> Path | None:
    batch = row.get("batch_id", "")
    name = row.get("expected_pdf_name", "")
    if batch and name:
        p = project / "02_upload_queue" / batch / name
        if p.exists():
            return p
    # Fallback search by expected filename.
    if name:
        matches = list((project / "02_upload_queue").rglob(name))
        if matches:
            return matches[0]
    return None


def return_candidate_score(path: Path, row: dict) -> int:
    """Rough matching score for messy MinerU returned files/folders."""
    text = path.name.lower()
    chunk = sanitize_name(row.get("chunk_id", "")).lower()
    expected = sanitize_name(row.get("expected_pdf_name", "")).lower()
    upload_index = str(row.get("upload_index", "")).lstrip("0")
    upload_index_padded = str(row.get("upload_index", ""))
    score = 0
    if chunk and chunk in text:
        score += 100
    if expected and expected in text:
        score += 80
    # Names often preserve the beginning like 001__ch01 even if task IDs are appended.
    if upload_index_padded and text.startswith(upload_index_padded.lower()):
        score += 50
    if upload_index and re.search(rf"(^|[^0-9])0*{re.escape(upload_index)}([^0-9]|$)", text):
        score += 15
    unit = sanitize_name(row.get("unit_id", "")).lower()
    if unit and unit in text:
        score += 15
    return score


def find_return_candidate(project: Path, row: dict) -> tuple[str, str]:
    """
    Return (status, path). Status can be:
      missing, found, ambiguous
    """
    authority = IdentityAuthority(project)
    identity_status, identity_path, _identity_row, _score, _reason = authority.return_for_upload(row)
    if identity_status in {"found", "ambiguous"}:
        return identity_status, identity_path

    roots = [project / "03_return_inbox" / "client", project / "03_return_inbox" / "web"]
    candidates: list[tuple[int, Path]] = []
    for root in roots:
        if not root.exists():
            continue
        for p in root.rglob("*"):
            if not p.exists():
                continue
            interesting = False
            if p.is_dir() and (p / "full.md").exists():
                interesting = True
            elif p.is_file() and p.suffix.lower() in {".md", ".zip"}:
                interesting = True
            if not interesting:
                continue
            score = return_candidate_score(p, row)
            if score > 0:
                candidates.append((score, p))
    if not candidates:
        return "missing", ""
    candidates.sort(key=lambda x: (-x[0], str(x[1]).lower()))
    best_score = candidates[0][0]
    best = [p for s, p in candidates if s == best_score]
    if len(best) > 1:
        return "ambiguous", "; ".join(rel_to_project(project, p) for p in best[:5])
    return "found", rel_to_project(project, candidates[0][1])


def find_normalized_candidate(project: Path, row: dict) -> tuple[str, str]:
    authority = IdentityAuthority(project)
    identity_status, identity_path, _identity_row, _score, _reason = authority.normalized_for_upload(row)
    if identity_status in {"found", "ambiguous"}:
        return identity_status, identity_path

    norm = project / "04_normalized_mineru"
    if not norm.exists():
        return "missing", ""
    names = {
        sanitize_name(row.get("chunk_id", "")),
        sanitize_name(row.get("expected_pdf_name", "")),
    }
    for name in list(names):
        if not name:
            continue
        p = norm / name
        if p.exists() and p.is_dir():
            md = p / f"{p.name}.md"
            if md.exists() or list(p.glob("*.md")):
                return "found", rel_to_project(project, p)
    scored: list[tuple[int, Path]] = []
    for p in norm.iterdir():
        if not p.is_dir():
            continue
        score = return_candidate_score(p, row)
        if score > 0:
            scored.append((score, p))
    if not scored:
        return "missing", ""
    scored.sort(key=lambda x: (-x[0], str(x[1]).lower()))
    top_score = scored[0][0]
    top = [p for s, p in scored if s == top_score]
    if len(top) > 1:
        return "ambiguous", "; ".join(rel_to_project(project, p) for p in top[:5])
    return "found", rel_to_project(project, scored[0][1])


def load_image_audit_summary(project: Path) -> dict[str, dict[str, int]]:
    rows = read_csv(project / "05_review" / "image_audit.csv")
    summary: dict[str, dict[str, int]] = {}
    for r in rows:
        chunk = r.get("chunk_name", "")
        if not chunk:
            continue
        d = summary.setdefault(chunk, {"total": 0, "marked": 0, "tiny": 0})
        d["total"] += 1
        if (r.get("action") or "").strip():
            d["marked"] += 1
        if (r.get("possible_tiny_or_qed") or "").strip().lower() in YES_VALUES:
            d["tiny"] += 1
    return summary


def load_obvious_summary(project: Path) -> dict[str, int]:
    rows = read_csv(project / "07_reports" / "obvious_mistakes.csv")
    summary: dict[str, int] = {}
    for r in rows:
        chunk = r.get("chunk_name", "")
        if chunk:
            summary[chunk] = summary.get(chunk, 0) + 1
    return summary


def derive_status_rows(project: Path, update_manifest: bool = False) -> list[dict]:
    upload_path = project / "01_plan" / "upload_manifest.csv"
    rows = read_csv(upload_path)
    if not rows:
        return []
    image_summary = load_image_audit_summary(project)
    obvious_summary = load_obvious_summary(project)
    status_rows = []
    updated_rows = []
    for row in rows:
        semantic_chunk_id = str(row.get("chunk_id", "")).strip()
        chunk_id_key = sanitize_name(semantic_chunk_id)
        upload_pdf = find_upload_pdf(project, row)
        return_status, return_path = find_return_candidate(project, row)
        normalized_status, normalized_path = find_normalized_candidate(project, row)
        img = image_summary.get(semantic_chunk_id) or image_summary.get(chunk_id_key) or image_summary.get(sanitize_name(row.get("expected_pdf_name", "")))
        if img:
            image_review_status = f"{img['marked']}/{img['total']} marked; tiny={img['tiny']}"
        else:
            image_review_status = "not_audited"
        obvious_count = obvious_summary.get(semantic_chunk_id, obvious_summary.get(chunk_id_key, 0))
        obvious_status = "ok" if obvious_count == 0 and (project / "07_reports" / "obvious_mistakes.csv").exists() else (f"{obvious_count} issue(s)" if obvious_count else "not_scanned")
        if normalized_status == "found":
            process_status = "normalized"
        elif return_status == "found":
            process_status = "returned"
        elif upload_pdf:
            process_status = "queued"
        else:
            process_status = "planned_missing_pdf"
        out = {
            **row,
            "chunk_id": semantic_chunk_id or row.get("chunk_id", ""),
            "upload_pdf_exists": "yes" if upload_pdf else "no",
            "return_status": return_status,
            "return_path": return_path or row.get("return_path", ""),
            "normalized_status": normalized_status,
            "normalized_path": normalized_path or row.get("normalized_path", ""),
            "image_review_status": image_review_status,
            "obvious_scan_status": obvious_status,
            "process_status": process_status,
        }
        status_rows.append(out)
        updated = {**row}
        for k in ["return_path", "normalized_path", "process_status"]:
            updated[k] = out.get(k, row.get(k, ""))
        # Reserve API fields; do not overwrite user-entered API data.
        for k in ["upload_method", "api_task_id", "api_state", "api_error"]:
            updated.setdefault(k, "")
        updated_rows.append(updated)
    if update_manifest:
        original_fields = list(rows[0].keys())
        for extra in ["return_path", "normalized_path", "process_status", "upload_method", "api_task_id", "api_state", "api_error"]:
            if extra not in original_fields:
                original_fields.append(extra)
        write_csv(upload_path, updated_rows, original_fields)
    return status_rows


def command_refresh_manifest(args) -> None:
    project = project_path_from_args(args)
    try:
        command_return_identity_scan(argparse.Namespace(project=str(project)))
    except SystemExit as e:
        print(f"return-identity-scan skipped during refresh: {e}")
    rows = derive_status_rows(project, update_manifest=True)
    if not rows:
        raise SystemExit("No upload manifest found. Run make-upload-queue first.")
    write_csv(project / "07_reports" / "pipeline_status.csv", rows, STATUS_COLUMNS)
    print(f"Refreshed upload_manifest.csv and wrote 07_reports/pipeline_status.csv for {len(rows)} chunk(s).")


def summarize_counts(rows: list[dict]) -> dict[str, int]:
    counts: dict[str, int] = {"total": len(rows)}
    for r in rows:
        for key in ["process_status", "return_status", "normalized_status"]:
            val = r.get(key, "") or "blank"
            counts[f"{key}:{val}"] = counts.get(f"{key}:{val}", 0) + 1
    return counts


def make_status_markdown(project: Path, rows: list[dict]) -> str:
    manifest = parse_simple_manifest(project)
    book_id = manifest.get("book_id", project.name)
    counts = summarize_counts(rows)
    chapter_rows = read_csv(project / "01_plan" / "chapter_plan.csv")
    selected = [r for r in chapter_rows if boolish(r.get("process_now"), default=True)]
    deferred = [r for r in chapter_rows if not boolish(r.get("process_now"), default=True)]
    lines = [f"# Pipeline status: {book_id}\n\n"]
    lines.append("## Scope\n\n")
    lines.append(f"- Chapter/unit rows: {len(chapter_rows)}\n")
    lines.append(f"- Selected now: {len(selected)}\n")
    lines.append(f"- Deferred: {len(deferred)}\n\n")
    lines.append("## Chunk status\n\n")
    lines.append(f"- Upload chunks: {counts.get('total',0)}\n")
    lines.append(f"- Queued: {counts.get('process_status:queued',0)}\n")
    lines.append(f"- Returned: {counts.get('process_status:returned',0)}\n")
    lines.append(f"- Normalized: {counts.get('process_status:normalized',0)}\n")
    lines.append(f"- Missing PDF: {counts.get('process_status:planned_missing_pdf',0)}\n\n")
    lines.append("## Next action hints\n\n")
    if not rows:
        lines.append("- No upload manifest found. Run `inspect`, edit `chapter_plan.csv`, then run `make-upload-queue`.\n")
    else:
        missing_returns = [r for r in rows if r.get("return_status") == "missing"]
        returned_not_norm = [r for r in rows if r.get("return_status") == "found" and r.get("normalized_status") != "found"]
        normalized = [r for r in rows if r.get("normalized_status") == "found"]
        if missing_returns:
            lines.append(f"- {len(missing_returns)} chunk(s) have no matched MinerU return yet: upload/download or deposit returns into `03_return_inbox`.\n")
        if returned_not_norm:
            lines.append(f"- {len(returned_not_norm)} returned chunk(s) are not normalized yet: run `normalize-client` or `normalize-web`.\n")
        if normalized and not (project / "05_review" / "image_audit.csv").exists():
            lines.append("- Normalized chunks exist but image audit has not been created: run `audit-images`.\n")
        if normalized and not (project / "07_reports" / "obvious_mistakes.csv").exists():
            lines.append("- Normalized chunks exist but obvious scan has not been run: run `scan-obvious`.\n")
        if normalized:
            lines.append("- When review is acceptable, run `assemble --overwrite`.\n")
    lines.append("\n## Selected / deferred units\n\n")
    lines.append("| unit_id | process_now | quality | pdf_start | pdf_end | title | notes |\n")
    lines.append("|---|---|---|---:|---:|---|---|\n")
    for r in chapter_rows:
        lines.append(f"| {r.get('unit_id','')} | {r.get('process_now','')} | {r.get('quality','')} | {r.get('pdf_start','')} | {r.get('pdf_end','')} | {r.get('title','')} | {r.get('notes','')} |\n")
    lines.append("\n## Chunk table\n\n")
    lines.append("| upload_index | chunk_id | batch | pages | status | return | normalized | image review | obvious |\n")
    lines.append("|---:|---|---|---|---|---|---|---|---|\n")
    for r in rows:
        pages = f"{r.get('pdf_start','')}-{r.get('pdf_end','')}"
        lines.append(f"| {r.get('upload_index','')} | {r.get('chunk_id','')} | {r.get('batch_id','')} | {pages} | {r.get('process_status','')} | {r.get('return_status','')} | {r.get('normalized_status','')} | {r.get('image_review_status','')} | {r.get('obvious_scan_status','')} |\n")
    return "".join(lines)


def make_status_html(project: Path, status_md: str) -> str:
    # Minimal HTML without markdown dependency. Preserve markdown in <pre> for beginner reliability.
    return """<!doctype html><meta charset='utf-8'><title>Pipeline Status</title>
<style>body{font-family:Arial, sans-serif;margin:24px;line-height:1.45}pre{white-space:pre-wrap;background:#f7f7f7;border:1px solid #ddd;padding:16px;border-radius:8px}</style>
<h1>Pipeline Status</h1>
<p>This page is generated from project manifests. Edit CSV files, not this HTML.</p>
<pre>""" + html.escape(status_md) + "</pre>"


def command_status(args) -> None:
    project = project_path_from_args(args)
    if args.update_manifest:
        try:
            command_return_identity_scan(argparse.Namespace(project=str(project)))
        except SystemExit as e:
            print(f"return-identity-scan skipped during status update: {e}")
    rows = derive_status_rows(project, update_manifest=args.update_manifest)
    if rows:
        write_csv(project / "07_reports" / "pipeline_status.csv", rows, STATUS_COLUMNS)
    status_md = make_status_markdown(project, rows)
    write_text_safely(project / "07_reports" / "PIPELINE_STATUS.md", status_md)
    write_text_safely(project / "05_review" / "pipeline_status.html", make_status_html(project, status_md))
    print(status_md if args.print else "Wrote 07_reports/PIPELINE_STATUS.md and 05_review/pipeline_status.html")


def command_deferred_note(args) -> None:
    project = project_path_from_args(args)
    chapter_rows = read_csv(project / "01_plan" / "chapter_plan.csv")
    if not chapter_rows:
        raise SystemExit("No chapter_plan.csv found. Run inspect first.")
    deferred = [r for r in chapter_rows if not boolish(r.get("process_now"), default=True)]
    selected = [r for r in chapter_rows if boolish(r.get("process_now"), default=True)]
    lines = ["# Deferred scope\n\n"]
    lines.append("This note records content intentionally left out of the current conversion pass.\n\n")
    lines.append(f"Selected now: {len(selected)} unit(s). Deferred: {len(deferred)} unit(s).\n\n")
    if deferred:
        lines.append("| Future handle | unit_id | title | PDF pages | reason / notes |\n")
        lines.append("|---|---|---|---|---|\n")
        for r in deferred:
            unit = sanitize_name(r.get("unit_id", "unit"))
            handle = f"deferred_{unit}"
            pages = f"{r.get('pdf_start','')}-{r.get('pdf_end','')}"
            lines.append(f"| `{handle}` | {r.get('unit_id','')} | {r.get('title','')} | {pages} | {r.get('notes','')} |\n")
    else:
        lines.append("No deferred units in the current chapter plan.\n")
    lines.append("\n## Re-entry rule\n\nTo process deferred material later, edit `01_plan/chapter_plan.csv`, set `process_now` to `yes`, then rerun `make-upload-queue --overwrite`.\n")
    write_text_safely(project / "08_deferred_scope" / "deferred_chapters.md", "".join(lines))
    print("Wrote 08_deferred_scope/deferred_chapters.md")


def command_manual_packet(args) -> None:
    project = project_path_from_args(args)
    rows = derive_status_rows(project, update_manifest=True)
    if not rows:
        raise SystemExit("No upload_manifest.csv found. Run make-upload-queue first.")
    batches: dict[str, list[dict]] = {}
    for r in rows:
        batches.setdefault(r.get("batch_id", "unbatched"), []).append(r)
    lines = ["# Manual MinerU upload/download packet\n\n"]
    lines.append("This checklist is for the current manual transport layer. API fields are reserved in `upload_manifest.csv` for later replacement.\n\n")
    lines.append("## Instructions\n\n")
    lines.append("1. Open one batch folder under `02_upload_queue/`.\n")
    lines.append("2. Upload all PDFs in that batch to MinerU.\n")
    lines.append("3. Download the results.\n")
    lines.append("4. Put client/UI folder returns under `03_return_inbox/client/<batch_id>/`.\n")
    lines.append("5. Put web Markdown returns under `03_return_inbox/web/<batch_id>/`.\n")
    lines.append("6. Run `normalize-client` or `normalize-web`.\n\n")
    for batch_id, brs in sorted(batches.items()):
        lines.append(f"## {batch_id}\n\n")
        lines.append(f"Folder: `02_upload_queue/{batch_id}/`\n\n")
        lines.append("| done? | upload_index | expected PDF | pages | title |\n")
        lines.append("|---|---:|---|---|---|\n")
        for r in brs:
            pages = f"{r.get('pdf_start','')}-{r.get('pdf_end','')}"
            lines.append(f"| [ ] | {r.get('upload_index','')} | `{r.get('expected_pdf_name','')}` | {pages} | {r.get('title','')} |\n")
        lines.append("\n")
    write_text_safely(project / "05_review" / "MANUAL_UPLOAD_PACKET.md", "".join(lines))
    print("Wrote 05_review/MANUAL_UPLOAD_PACKET.md")


def command_doctor(args) -> None:
    project = project_path_from_args(args)
    problems = []
    for folder in PROJECT_FOLDERS:
        if not (project / folder).exists():
            problems.append({"severity": "error", "problem": "missing_folder", "detail": folder})
    for file_rel in ["01_plan/book_manifest.yaml", "01_plan/chapter_plan.csv", "01_plan/upload_manifest.csv"]:
        if not (project / file_rel).exists():
            problems.append({"severity": "warn", "problem": "missing_file", "detail": file_rel})
    rows = derive_status_rows(project, update_manifest=False)
    for r in rows:
        if r.get("upload_pdf_exists") != "yes":
            problems.append({"severity": "error", "problem": "upload_pdf_missing", "detail": r.get("expected_pdf_name", "")})
        if r.get("return_status") == "ambiguous":
            problems.append({"severity": "warn", "problem": "ambiguous_return_match", "detail": r.get("return_path", "")})
        if r.get("normalized_status") == "ambiguous":
            problems.append({"severity": "warn", "problem": "ambiguous_normalized_match", "detail": r.get("normalized_path", "")})
    write_csv(project / "07_reports" / "doctor_report.csv", problems, ["severity", "problem", "detail"])
    if problems:
        print(f"Doctor found {len(problems)} issue(s). See 07_reports/doctor_report.csv")
        if args.fail_on_error and any(p["severity"] == "error" for p in problems):
            raise SystemExit(1)
    else:
        print("Doctor found no obvious project-structure issues.")


def command_workflow(args) -> None:
    text = """# Recommended workflow

```powershell
python book_pipeline.py init --project <project_folder> --pdf <book.pdf> --book-id <short_id>
cd <project_folder>
python book_pipeline.py inspect --project . --render-review-pages
# Edit 01_plan/chapter_plan.csv: process_now, quality, notes.
python book_pipeline.py deferred-note --project .
python book_pipeline.py make-upload-queue --project . --overwrite
python book_pipeline.py manual-packet --project .
# Manual: upload batch folders to MinerU, deposit returns into 03_return_inbox/client or web.
python book_pipeline.py normalize-client --project . --overwrite
python book_pipeline.py normalize-web --project . --overwrite
python book_pipeline.py refresh-manifest --project .
python book_pipeline.py audit-images --project .
# Edit 05_review/image_audit.csv action column if needed.
python book_pipeline.py apply-image-actions --project .
python book_pipeline.py scan-obvious --project .
python book_pipeline.py status --project .
python book_pipeline.py assemble --project . --overwrite
```

The manual upload/download step is intentionally isolated so a future MinerU API adapter can replace it without changing the normalization, audit, or assembly layers.
"""
    print(text)


# -----------------------------------------------------------------------------
# Convenience backbone: project launcher and return intake
# -----------------------------------------------------------------------------

def ensure_project_structure(project: Path) -> None:
    project.mkdir(parents=True, exist_ok=True)
    for folder in PROJECT_FOLDERS:
        (project / folder).mkdir(parents=True, exist_ok=True)


def ensure_minimal_manifest(
    project: Path,
    book_id: str | None = None,
    source_pdf: str = "",
    project_id: str | None = None,
    short_name: str | None = None,
    display_title: str | None = None,
    original_pdf_name: str = "",
    overwrite: bool = False,
) -> dict[str, str]:
    ensure_project_structure(project)
    bid = sanitize_name(book_id or short_name or project.name).lower()
    sid = sanitize_name(short_name or bid).lower()
    pid = sanitize_name(project_id or bid).lower()
    title = display_title or sid
    return update_manifest_fields(project, {
        "schema_version": "2",
        "project_id": pid,
        "book_id": bid,
        "short_name": sid,
        "display_title": title,
        "source_pdf": source_pdf,
        "original_pdf_name": original_pdf_name,
    }, overwrite=overwrite)


def maybe_copy_self_to_project(project: Path, overwrite: bool = False) -> None:
    try:
        here = Path(__file__).resolve()
        target = project / "book_pipeline.py"
        if here != target and (overwrite or not target.exists()):
            shutil.copy2(here, target)
    except Exception:
        pass


def copy_uploaded_or_local_pdf_to_project(project: Path, pdf: Path, overwrite: bool = False) -> Path:
    """Copy any selected/uploaded PDF into a controlled short working name.

    The original filename is metadata; it must not become the working path.
    This prevents long-path failures from entering the project at stage 1.
    """
    ensure_project_structure(project)
    if not pdf.exists():
        raise SystemExit(f"PDF not found: {pdf}")
    target = project / "00_source_pdf" / "source.pdf"
    try:
        if pdf.resolve() == target.resolve():
            return target
    except Exception:
        pass
    if target.exists() and not overwrite:
        return target
    copy_file_safely(pdf, target, overwrite=True)
    return target


def command_register_project(args) -> None:
    """Register or lightly adopt an existing project folder without copying it.

    This is Milestone-1 compatibility: it creates missing standard folders,
    fills/updates manifest metadata, and writes/updates workspace/projects.csv.
    It is intentionally non-destructive and does not try to repair old long paths.
    """
    project = Path(args.project).expanduser().resolve()
    workspace = Path(args.workspace).expanduser().resolve()
    workspace.mkdir(parents=True, exist_ok=True)
    ensure_project_structure(project)

    rows = read_project_registry(workspace)
    existing_ids = {str(r.get("project_id", "")).strip() for r in rows}
    project_id = sanitize_name(args.project_id or "").lower() or next_project_id(workspace)
    if project_id in existing_ids and args.project_id == "":
        project_id = next_project_id(workspace)
    short_name = sanitize_name(args.short_name or project.name).lower()
    display_title = args.display_title or short_name

    pdf_candidates = sorted((project / "00_source_pdf").glob("*.pdf"), key=lambda p: p.name.lower())
    source_pdf = ""
    original_pdf_name = ""
    if (project / "00_source_pdf" / "source.pdf").exists():
        source_pdf = "00_source_pdf/source.pdf"
        original_pdf_name = parse_simple_manifest(project).get("original_pdf_name", "")
    elif len(pdf_candidates) == 1:
        source_pdf = rel_to_project(project, pdf_candidates[0])
        original_pdf_name = pdf_candidates[0].name

    manifest_data = ensure_minimal_manifest(
        project,
        book_id=args.book_id or short_name,
        source_pdf=source_pdf,
        project_id=project_id,
        short_name=short_name,
        display_title=display_title,
        original_pdf_name=original_pdf_name,
        overwrite=args.overwrite_manifest,
    )

    upsert_project_registry(workspace, project_registry_row(
        project=project,
        workspace=workspace,
        project_id=manifest_data.get("project_id", project_id),
        short_name=manifest_data.get("short_name", short_name),
        display_title=manifest_data.get("display_title", display_title),
        status=args.status,
        last_stage=args.last_stage,
        notes=args.notes or "registered_existing_project",
    ))
    print(f"Registered project: {project}")
    print(f"Registry: {workspace_projects_csv(workspace)}")
    print(f"Manifest: {manifest_path(project)}")


def safe_rglob(root: Path, pattern: str) -> list[Path]:
    """Best-effort rglob that returns partial/empty results instead of crashing."""
    try:
        return sorted([p for p in root.rglob(pattern)], key=lambda p: str(p).lower())
    except Exception:
        return []


def copy_known_plan_files_for_rescue(source: Path, project: Path, overwrite: bool = False) -> list[dict]:
    rows: list[dict] = []
    known = {
        "chapter_plan.csv",
        "upload_manifest.csv",
        "pdf_info.txt",
        "outline_rows.csv",
        "book_manifest.yaml",
    }
    candidates: list[Path] = []
    plan_dir = source / "01_plan"
    if plan_dir.exists():
        for name in known:
            p = plan_dir / name
            if p.exists() and p.is_file():
                candidates.append(p)
    # Also catch loose plan files from old/semi-manual projects.
    for name in known:
        for p in safe_rglob(source, name):
            if p.is_file() and p not in candidates:
                candidates.append(p)

    for src in candidates:
        dest_name = safe_filename_for_copy(src.name, max_stem_len=48, default_ext=src.suffix)
        dest = project / "01_plan" / dest_name
        if dest.exists() and not overwrite:
            rows.append({"source_path": str(src), "dest_path": str(dest), "kind": "plan_file", "status": "skipped_exists", "note": ""})
            continue
        try:
            copy_file_safely(src, dest, overwrite=True)
            rows.append({"source_path": str(src), "dest_path": str(dest), "kind": "plan_file", "status": "copied", "note": ""})
        except Exception as e:
            rows.append({"source_path": str(src), "dest_path": str(dest), "kind": "plan_file", "status": "error", "note": repr(e)})
    return rows


def copy_source_pdfs_for_rescue(source: Path, project: Path, overwrite: bool = False) -> tuple[list[dict], str, str]:
    rows: list[dict] = []
    source_pdf_rel = ""
    original_pdf_name = ""
    pdfs: list[Path] = []
    if source.is_file() and source.suffix.lower() == ".pdf":
        pdfs = [source]
    else:
        preferred = source / "00_source_pdf"
        if preferred.exists():
            pdfs.extend([p for p in safe_rglob(preferred, "*.pdf") if p.is_file()])
        if not pdfs:
            pdfs.extend([p for p in safe_rglob(source, "*.pdf") if p.is_file()])

    seen = set()
    unique_pdfs = []
    for pdf in pdfs:
        key = str(pdf.resolve()) if pdf.exists() else str(pdf)
        if key not in seen:
            seen.add(key)
            unique_pdfs.append(pdf)

    for i, pdf in enumerate(unique_pdfs, start=1):
        if i == 1:
            dest = project / "00_source_pdf" / "source.pdf"
            source_pdf_rel = rel_to_project(project, dest)
            original_pdf_name = pdf.name
        else:
            dest = project / "99_import_buffer" / "pdfs" / f"p{i:04d}.pdf"
        if dest.exists() and not overwrite:
            rows.append({"source_path": str(pdf), "dest_path": str(dest), "kind": "pdf", "status": "skipped_exists", "note": ""})
            continue
        try:
            copy_file_safely(pdf, dest, overwrite=True)
            rows.append({"source_path": str(pdf), "dest_path": str(dest), "kind": "pdf", "status": "copied", "note": "working source.pdf" if i == 1 else "extra PDF stored in import buffer"})
        except Exception as e:
            rows.append({"source_path": str(pdf), "dest_path": str(dest), "kind": "pdf", "status": "error", "note": repr(e)})
            if i == 1:
                source_pdf_rel = ""
                original_pdf_name = ""
    return rows, source_pdf_rel, original_pdf_name


def rebuild_old_normalized_chunks(source: Path, project: Path, overwrite: bool = False) -> list[dict]:
    """Rebuild old normalized Markdown chunks through the web-local normalizer.

    Old normalized chunks are often already Markdown + local images, so using
    normalize_one_web_md gives us short image names, rewritten links, and a
    consistent 04_normalized_mineru shape.
    """
    rows: list[dict] = []
    norm_roots: list[Path] = []
    if source.is_dir() and (source / "04_normalized_mineru").exists():
        norm_roots.append(source / "04_normalized_mineru")
    # If the selected source itself looks like a normalized chunk area, use it.
    if source.is_dir() and any(p.is_file() and p.suffix.lower() == ".md" for p in source.iterdir() if p.exists()):
        norm_roots.append(source)

    seen_md: set[str] = set()
    for root in norm_roots:
        for md in safe_rglob(root, "*.md"):
            if not md.is_file():
                continue
            if "original_return" in md.parts:
                continue
            key = str(md.resolve())
            if key in seen_md:
                continue
            seen_md.add(key)
            try:
                status, assets, failed = normalize_one_web_md(md, project / "04_normalized_mineru", overwrite=overwrite, sleep_seconds=0.0, copy_original_return=False)
                rows.append({
                    "source_path": str(md),
                    "dest_path": status.get("output_folder", ""),
                    "kind": "old_normalized_md",
                    "status": status.get("status", "rebuilt"),
                    "note": f"assets={len(assets)}; failed={len(failed)}",
                })
            except Exception as e:
                rows.append({"source_path": str(md), "dest_path": "", "kind": "old_normalized_md", "status": "error", "note": repr(e)})
    return rows


def command_rescue_adopt_project(args) -> None:
    """Copy/salvage an old folder/file into a new short project.

    This is stronger than register-project. It does not trust the old folder as
    the working project. It creates a controlled short project and copies
    salvageable materials into it with reports.
    """
    workspace = Path(args.workspace).expanduser().resolve()
    source = Path(args.source).expanduser().resolve()
    if not source.exists():
        raise SystemExit(f"Source not found: {source}")
    workspace.mkdir(parents=True, exist_ok=True)
    safe_name = sanitize_name(args.short_name or source.stem or source.name).lower()
    safe_name = shorten_name(safe_name, max_len=32).lower()
    project = Path(args.project).expanduser().resolve() if getattr(args, "project", "") else workspace / "projects" / safe_name
    ensure_project_structure(project)

    rows: list[dict] = []

    pdf_rows, source_pdf_rel, original_pdf_name = copy_source_pdfs_for_rescue(source, project, overwrite=args.overwrite)
    rows.extend(pdf_rows)

    # Copy known planning files before manifest update, then fill missing schema-2 fields.
    rows.extend(copy_known_plan_files_for_rescue(source, project, overwrite=args.overwrite))

    existing_manifest = parse_simple_manifest(project)
    project_id = sanitize_name(args.project_id or existing_manifest.get("project_id", "") or safe_name).lower()
    display_title = args.display_title or existing_manifest.get("display_title", "") or safe_name
    manifest_data = ensure_minimal_manifest(
        project,
        book_id=args.book_id or existing_manifest.get("book_id", "") or safe_name,
        source_pdf=source_pdf_rel or existing_manifest.get("source_pdf", ""),
        project_id=project_id,
        short_name=safe_name,
        display_title=display_title,
        original_pdf_name=original_pdf_name or existing_manifest.get("original_pdf_name", ""),
        overwrite=args.overwrite_manifest,
    )

    # Ingest old return inbox if present; otherwise, if the source itself is a
    # return folder/file, ingest the source. This is intentionally forgiving.
    return_source = None
    if source.is_dir() and (source / "03_return_inbox").exists():
        return_source = source / "03_return_inbox"
    elif source.is_file() and source.suffix.lower() in {".md", ".zip"}:
        return_source = source
    elif source.is_dir() and (safe_rglob(source, "full.md") or safe_rglob(source, "*.md") or safe_rglob(source, "*.zip")):
        return_source = source

    if return_source is not None:
        try:
            ingest_rows = copy_return_source_into_inbox(return_source, project, kind=args.kind, overwrite=args.overwrite)
            rows.extend(ingest_rows)
        except Exception as e:
            rows.append({"source_path": str(return_source), "dest_path": "", "kind": "return_ingest", "status": "error", "note": repr(e)})

    rows.extend(rebuild_old_normalized_chunks(source, project, overwrite=args.overwrite))

    # Registry/index update. The CSV is a dashboard, not a gatekeeper.
    upsert_project_registry(workspace, project_registry_row(
        project=project,
        workspace=workspace,
        project_id=manifest_data.get("project_id", project_id),
        short_name=manifest_data.get("short_name", safe_name),
        display_title=manifest_data.get("display_title", display_title),
        status=args.status,
        last_stage="rescue_adopt_project",
        notes=args.notes or f"rescued_from={source}",
    ))

    report = project / "07_reports" / "adoption" / "adopt_project_report.csv"
    write_csv(report, rows, ADOPTION_REPORT_FIELDS)

    if args.normalize:
        try:
            normalize_ingested_return_layers(project, args)
        except SystemExit as e:
            print(f"normalize ingested returns skipped: {e}")

    try:
        command_discover_inbox(argparse.Namespace(project=str(project), inbox_dir="03_return_inbox", reports_dir="07_reports"))
    except Exception as e:
        print(f"discover-inbox skipped: {e}")

    print(f"Rescue/adopt complete. Project: {project}")
    print(f"Registry: {workspace_projects_csv(workspace)}")
    print(f"Report: {report}")


def command_quick_start_pdf(args) -> None:
    """
    Convenience command:
      PDF path + project folder -> init -> inspect -> optional upload queue.

    This is a wrapper over existing commands, not a new hidden pipeline.
    """
    project = Path(args.project).resolve()
    pdf = Path(args.pdf).resolve()
    ensure_project_structure(project)
    copied_pdf = copy_uploaded_or_local_pdf_to_project(project, pdf, overwrite=args.overwrite)
    book_id = sanitize_name(args.book_id or args.short_name or pdf.stem).lower()
    short_name = sanitize_name(args.short_name or book_id).lower()
    project_id = sanitize_name(args.project_id or book_id).lower()
    display_title = args.display_title or pdf.stem
    manifest_data = ensure_minimal_manifest(
        project,
        book_id=book_id,
        source_pdf=rel_to_project(project, copied_pdf),
        project_id=project_id,
        short_name=short_name,
        display_title=display_title,
        original_pdf_name=pdf.name,
        overwrite=args.overwrite,
    )
    if args.workspace:
        workspace = Path(args.workspace).expanduser().resolve()
        workspace.mkdir(parents=True, exist_ok=True)
        upsert_project_registry(workspace, project_registry_row(
            project=project,
            workspace=workspace,
            project_id=manifest_data.get("project_id", project_id),
            short_name=manifest_data.get("short_name", short_name),
            display_title=manifest_data.get("display_title", display_title),
            status="active",
            last_stage="quick_start_pdf",
            notes="safe_pdf_intake",
        ))
    maybe_copy_self_to_project(project, overwrite=args.overwrite)

    # Run inspect unless skipped.
    if not args.skip_inspect:
        inspect_args = argparse.Namespace(
            project=str(project),
            pdf=str(copied_pdf),
            first_pages=args.first_pages,
            toc_score_threshold=args.toc_score_threshold,
            render_review_pages=args.render_review_pages,
            overwrite_chapter_plan=args.overwrite_chapter_plan,
        )
        command_inspect(inspect_args)

    # If no chapter plan exists, create a whole-book fallback.
    chapter_plan = project / "01_plan" / "chapter_plan.csv"
    if not chapter_plan.exists():
        pymupdf = import_pymupdf()
        doc = pymupdf.open(str(copied_pdf))
        rows = [{
            "unit_id": "whole_book",
            "title": display_title,
            "pdf_start": 1,
            "pdf_end": len(doc),
            "printed_start": "",
            "printed_end": "",
            "process_now": "yes",
            "quality": args.quality_default,
            "notes": "quick-start fallback; no chapter detection used",
            "detection_source": "quick_start_fallback",
            "confidence": "low",
        }]
        fields = ["unit_id", "title", "pdf_start", "pdf_end", "printed_start", "printed_end", "process_now", "quality", "notes", "detection_source", "confidence"]
        write_csv(chapter_plan, rows, fields)

    if args.make_upload_queue:
        queue_args = argparse.Namespace(
            project=str(project),
            pdf=str(copied_pdf),
            quality_default=args.quality_default,
            noisy_pages=args.noisy_pages,
            moderate_pages=args.moderate_pages,
            pristine_pages=args.pristine_pages,
            batch_size=args.batch_size,
            overwrite=args.overwrite,
        )
        command_make_upload_queue(queue_args)
        manual_args = argparse.Namespace(project=str(project))
        try:
            command_manual_packet(manual_args)
        except Exception as e:
            print(f"Manual packet could not be created automatically: {e}")

    print("\nQuick start complete.")
    print(f"Project: {project}")
    print(f"Chapter plan: {project / '01_plan' / 'chapter_plan.csv'}")
    print(f"Upload queue: {project / '02_upload_queue'}")
    print("Next: upload batch PDFs to MinerU, then deposit returns into 03_return_inbox/client or web.")


def is_probably_web_md(path: Path) -> bool:
    return path.is_file() and path.suffix.lower() == ".md"


def path_is_inside_any(path: Path, roots: set[Path]) -> bool:
    try:
        rp = path.resolve()
    except Exception:
        rp = path
    for root in roots:
        try:
            rp.relative_to(root)
            return True
        except Exception:
            continue
    return False


def find_client_return_roots(source: Path) -> list[Path]:
    if source.is_file():
        return []
    roots = sorted(set(p.parent for p in source.rglob("full.md") if p.is_file()), key=lambda p: str(p).lower())
    # Prefer deeper roots containing full.md; if parent also contains full.md, both may appear but this is rare.
    return roots


def safe_copy_tree(src: Path, dst: Path, overwrite: bool = False) -> None:
    if dst.exists() and overwrite:
        shutil.rmtree(dst)
    if dst.exists():
        return
    shutil.copytree(src, dst)


def safe_zip_relpath(member_name: str) -> Path | None:
    """Sanitise one ZIP member into a relative path inside the destination.

    For client ZIPs we preserve the folder shape because full.md may refer to
    sibling files. We still reject absolute paths, drive names, and parent
    traversal. This replaces blind extractall().
    """
    raw = str(member_name).replace("\\", "/")
    parts: list[str] = []
    for part in raw.split("/"):
        part = part.strip()
        if not part or part in {".", ".."}:
            if part == "..":
                return None
            continue
        # Reject Windows drive-like components and absolute roots.
        if re.match(r"^[A-Za-z]:$", part) or part.startswith("/"):
            return None
        part = re.sub(r"[<>:\"|?*]+", "_", part)
        part = re.sub(r"_+", "_", part).strip(" .")
        if not part:
            continue
        parts.append(part)
    if not parts:
        return None
    return Path(*parts)


def safe_extract_zip_preserving_tree(zip_path: Path, dest: Path, overwrite: bool = False) -> list[dict]:
    """Extract a ZIP manually and report each member.

    This keeps client return layout when possible, but avoids writing outside
    the destination and records per-member failures instead of crashing the
    whole adoption.
    """
    rows: list[dict] = []
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            rel = safe_zip_relpath(info.filename)
            if rel is None:
                rows.append({
                    "zip_path": str(zip_path),
                    "member_name": info.filename,
                    "dest_path": "",
                    "status": "skipped_unsafe_member_name",
                    "note": "absolute path, drive component, empty path, or parent traversal",
                })
                continue
            out = dest / rel
            if out.exists() and not overwrite:
                rows.append({
                    "zip_path": str(zip_path),
                    "member_name": info.filename,
                    "dest_path": str(out),
                    "status": "skipped_exists",
                    "note": "",
                })
                continue
            try:
                out.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info, "r") as src, out.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
                rows.append({
                    "zip_path": str(zip_path),
                    "member_name": info.filename,
                    "dest_path": str(out),
                    "status": "extracted",
                    "note": "",
                })
            except Exception as e:
                rows.append({
                    "zip_path": str(zip_path),
                    "member_name": info.filename,
                    "dest_path": str(out),
                    "status": "error",
                    "note": repr(e),
                })
    return rows


def extract_zip_to_return_folder(zip_path: Path, dest_root: Path, overwrite: bool = False) -> Path:
    """
    Client ZIP fallback. Keep the client return shape because full.md references
    can rely on sibling folders and JSON/image paths. Web ZIPs are handled by a
    stricter extractor below.
    """
    dest = dest_root / sanitize_name(zip_path.stem)
    if dest.exists() and overwrite:
        shutil.rmtree(dest)
    dest.mkdir(parents=True, exist_ok=True)
    rows = safe_extract_zip_preserving_tree(zip_path, dest, overwrite=overwrite)
    write_csv(dest / "_zip_extract_report.csv", rows, ZIP_EXTRACT_REPORT_FIELDS)
    return dest


def extract_full_return_zip_to_evidence_inbox(zip_path: Path, api_inbox: Path, overwrite: bool = False) -> Path:
    """Extract a full MinerU return ZIP into the evidence-preserving inbox shape."""
    data_id = mineru_data_id_from_upload_row({"chunk_id": zip_path.stem})
    dest = api_inbox / data_id
    if dest.exists() and overwrite:
        shutil.rmtree(dest)
    dest.mkdir(parents=True, exist_ok=True)
    zip_dest = dest / "original_return.zip"
    if overwrite or not zip_dest.exists():
        copy_file_safely(zip_path, zip_dest, overwrite=True)
    extract_dir = dest / "extracted"
    rows = safe_extract_zip_preserving_tree(zip_path, extract_dir, overwrite=overwrite)
    write_csv(dest / "_zip_extract_report.csv", rows, ZIP_EXTRACT_REPORT_FIELDS)
    full_md = find_full_md_under(extract_dir)
    write_api_return_meta(dest, {
        "api_batch_id": "manual_evidence_zip",
        "data_id": data_id,
        "file_name": zip_path.name,
        "full_zip_url": "",
        "zip_path": rel_to_project(api_inbox.parent.parent, zip_dest) if "03_return_inbox" in str(api_inbox) else str(zip_dest),
        "extract_dir": str(extract_dir),
        "full_md_path": str(full_md) if full_md else "",
        "fetched_at": current_timestamp(),
        "source": "ingest_full_return_zip",
    })
    return dest


EVIDENCE_JSON_NAME_HINTS = {
    "content_list",
    "content_list_v2",
    "middle",
    "model",
    "layout",
    "block_list",
    "blocks",
}


def member_has_images_dir(name: str) -> bool:
    parts = [p.lower() for p in name.replace("\\", "/").split("/") if p]
    return "images" in parts


def evidence_json_hint(name: str) -> bool:
    lower = Path(name).name.lower()
    if not lower.endswith(".json"):
        return False
    stem = Path(lower).stem
    return any(hint in stem for hint in EVIDENCE_JSON_NAME_HINTS)


def classify_return_member_names(names: list[str]) -> dict[str, object]:
    clean_names = [n.replace("\\", "/") for n in names if n and not n.endswith("/")]
    md_files = [n for n in clean_names if Path(n).suffix.lower() == ".md"]
    json_files = [n for n in clean_names if Path(n).suffix.lower() == ".json"]
    evidence_json_files = [n for n in json_files if evidence_json_hint(n)]
    image_files = [n for n in clean_names if Path(n).suffix.lower() in IMAGE_EXTS]
    pdf_files = [n for n in clean_names if Path(n).suffix.lower() == ".pdf"]
    html_files = [n for n in clean_names if Path(n).suffix.lower() in {".html", ".htm"}]
    has_full_md = any(Path(n).name.lower() == "full.md" for n in clean_names)
    has_images_dir = any(member_has_images_dir(n) for n in clean_names)

    if has_full_md and (json_files or evidence_json_files or image_files or has_images_dir or pdf_files):
        kind = "full_evidence_zip"
    elif has_full_md:
        kind = "full_md_zip"
    elif md_files or json_files:
        # Web exports are classified at the member/file level. A ZIP containing
        # only Markdown or only JSON is just a transport wrapper for web returns.
        kind = "web_zip"
    else:
        kind = "raw_zip"

    return {
        "kind": kind,
        "has_full_md": has_full_md,
        "md_count": len(md_files),
        "json_count": len(json_files),
        "evidence_json_count": len(evidence_json_files),
        "image_count": len(image_files),
        "pdf_count": len(pdf_files),
        "html_count": len(html_files),
        "has_images_dir": has_images_dir,
        "md_files": md_files[:20],
        "json_files": json_files[:20],
        "evidence_json_files": evidence_json_files[:20],
        "error": "",
    }


def inspect_zip_return_kind(zip_path: Path) -> dict[str, object]:
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            names = [n.replace("\\", "/") for n in zf.namelist() if not n.endswith("/")]
    except Exception as e:
        return {
            "kind": "bad_zip",
            "has_full_md": False,
            "md_count": 0,
            "json_count": 0,
            "evidence_json_count": 0,
            "image_count": 0,
            "pdf_count": 0,
            "html_count": 0,
            "has_images_dir": False,
            "error": repr(e),
        }
    return classify_return_member_names(names)

def inspect_folder_return_kind(folder: Path) -> dict[str, object]:
    if not folder.exists() or not folder.is_dir():
        return {"kind": "missing_folder", "error": "folder does not exist"}
    try:
        names = [str(p.relative_to(folder)).replace("\\", "/") for p in folder.rglob("*") if p.is_file()]
    except Exception as e:
        return {"kind": "bad_folder", "error": repr(e)}
    info = classify_return_member_names(names)
    kind = str(info.get("kind", "raw_zip"))
    if kind == "full_evidence_zip":
        info["kind"] = "full_evidence_folder"
    elif kind == "full_md_zip":
        info["kind"] = "full_md_folder"
    elif kind == "web_zip":
        info["kind"] = "web_folder"
    else:
        info["kind"] = "raw_folder"
    return info


def is_full_return_kind(kind: str) -> bool:
    return kind in {"full_evidence_zip", "full_md_zip", "full_evidence_folder", "full_md_folder", "client_zip"}


def return_kind_summary(info: dict[str, object]) -> str:
    return (
        f"md_count={info.get('md_count','')}; json_count={info.get('json_count','')}; "
        f"evidence_json_count={info.get('evidence_json_count','')}; image_count={info.get('image_count','')}; "
        f"pdf_count={info.get('pdf_count','')}; html_count={info.get('html_count','')}; "
        f"has_full_md={info.get('has_full_md','')}; error={info.get('error','')}"
    )


def web_package_dir_for_name(web_inbox: Path, name: str) -> Path:
    return web_inbox / shorten_name(Path(name).stem, max_len=48)


def copy_web_markdown_package_to_inbox(md_file: Path, web_inbox: Path, overwrite: bool = False, copy_original_return: bool = False) -> list[dict]:
    """
    Copy a Markdown return into the web inbox while preserving/shortening local
    image assets. This is the missing branch for already-downloaded web images.
    The old Markdown is rewritten in the inbox to point at the copied safe image
    names; final normalize-web will then copy those into 04_normalized_mineru.
    """
    rows: list[dict] = []
    web_inbox.mkdir(parents=True, exist_ok=True)
    package_dir = web_package_dir_for_name(web_inbox, md_file.name)
    if package_dir.exists() and overwrite:
        shutil.rmtree(package_dir)
    if package_dir.exists() and not overwrite:
        rows.append({"source_path": str(md_file), "dest_path": str(package_dir), "kind": "web_md", "status": "skipped_exists", "note": "web package already exists"})
        return rows

    package_dir.mkdir(parents=True, exist_ok=True)
    images_dir = package_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)
    original_dir = package_dir / "original_return"

    md = read_text_safely(md_file)
    refs = find_image_refs(md)
    image_files = all_image_files(md_file.parent)
    mapping: dict[str, str] = {}
    counter = 1
    local_found = 0
    local_missing = 0
    remote_count = 0

    for ref in refs:
        asset = locate_local_asset(ref, md_file.parent, image_files)
        if asset is not None:
            suffix = asset.suffix.lower() if asset.suffix else ".png"
            dest_img = images_dir / make_web_image_name(counter, md_file.stem, suffix, ref)
            if not paths_are_same_file(asset, dest_img):
                copy_file_safely(asset, dest_img, overwrite=True)
            mapping[ref] = f"images/{dest_img.name}"
            status = "copied_for_remote_ref" if is_remote_url(ref) else "copied"
            rows.append({"source_path": str(asset), "dest_path": str(dest_img), "kind": "web_md_local_asset", "status": status, "note": f"reference={ref}"})
            local_found += 1
            counter += 1
            continue
        if is_remote_url(ref):
            remote_count += 1
            continue
        local_missing += 1
        rows.append({"source_path": str(md_file), "dest_path": "", "kind": "web_md_local_asset", "status": "missing", "note": f"Could not find local image reference: {ref}"})

    safe_md_name = safe_filename_for_copy(md_file.name, max_stem_len=56, default_ext=".md")
    dest_md = package_dir / safe_md_name
    write_text_safely(dest_md, rewrite_links(md, mapping))
    if copy_original_return:
        original_dir.mkdir(parents=True, exist_ok=True)
        copy_file_safely(md_file, original_dir / safe_md_name, overwrite=True)
        write_text_safely(original_dir / "original_filename.txt", md_file.name + "\n")
    rows.insert(0, {
        "source_path": str(md_file),
        "dest_path": str(dest_md),
        "kind": "web_md",
        "status": "copied_package",
        "note": f"remote_refs={remote_count}; local_copied={local_found}; local_missing={local_missing}",
    })
    return rows




def copy_web_json_package_to_inbox(json_file: Path, web_inbox: Path, overwrite: bool = False, copy_original_return: bool = False) -> list[dict]:
    """Copy a single web JSON export into the web inbox as a partial return.

    JSON-only web exports are valid observations but they are not enough to create
    a final normalized Markdown chunk. Section 3 coverage will mark them as
    waiting for the matching Markdown export.
    """
    rows: list[dict] = []
    web_inbox.mkdir(parents=True, exist_ok=True)
    package_dir = web_package_dir_for_name(web_inbox, json_file.name)
    if package_dir.exists() and overwrite:
        shutil.rmtree(package_dir)
    if package_dir.exists() and not overwrite:
        rows.append({"source_path": str(json_file), "dest_path": str(package_dir), "kind": "web_json", "status": "skipped_exists", "note": "web JSON package already exists"})
        return rows

    package_dir.mkdir(parents=True, exist_ok=True)
    safe_json_name = safe_filename_for_copy(json_file.name, max_stem_len=72, default_ext=".json")
    dest_json = package_dir / safe_json_name
    copy_file_safely(json_file, dest_json, overwrite=True)
    if copy_original_return:
        original_dir = package_dir / "original_return"
        original_dir.mkdir(parents=True, exist_ok=True)
        copy_file_safely(json_file, original_dir / safe_json_name, overwrite=True)
        write_text_safely(original_dir / "original_filename.txt", json_file.name + "\n")
    rows.append({
        "source_path": str(json_file),
        "dest_path": str(dest_json),
        "kind": "web_json",
        "status": "copied_package",
        "note": "json_only_partial_return",
    })
    return rows
def extract_web_zip_to_inbox(zip_path: Path, web_inbox: Path, overwrite: bool = False, copy_original_return: bool = False) -> list[dict]:
    """
    Extract a web-style ZIP into a short web inbox package.

    The ZIP is only a transport wrapper. Inner Markdown and JSON files become
    separate web return observations; the ZIP itself is not treated as a
    semantic return object.
    """
    rows: list[dict] = []
    package_dir = web_package_dir_for_name(web_inbox, zip_path.name)
    if package_dir.exists() and overwrite:
        shutil.rmtree(package_dir)
    if package_dir.exists() and not overwrite:
        return [{"source_path": str(zip_path), "dest_path": str(package_dir), "kind": "web_zip", "status": "skipped_exists", "note": "web ZIP package already exists"}]

    images_dir = package_dir / "images"
    original_dir = package_dir / "original_return"
    images_dir.mkdir(parents=True, exist_ok=True)
    if copy_original_return:
        original_dir.mkdir(parents=True, exist_ok=True)

    image_map: dict[str, str] = {}
    md_payloads: list[tuple[str, str]] = []
    json_payloads: list[tuple[str, bytes]] = []
    copied_images = 0
    copied_md = 0
    copied_json = 0

    package_id = package_dir.name
    with zipfile.ZipFile(zip_path, "r") as zf:
        infos = sorted(zf.infolist(), key=lambda zi: natural_key(zi.filename.replace("\\", "/")))
        for idx, info in enumerate(infos, start=1):
            if info.is_dir():
                continue
            original = info.filename.replace("\\", "/")
            suffix = Path(original).suffix.lower()
            data = zf.read(info)
            if suffix in IMAGE_EXTS:
                safe_name = f"z{idx:05d}_{short_hash(original, 4)}{suffix}"
                dest_img = images_dir / safe_name
                dest_img.write_bytes(data)
                short_ref = f"images/{dest_img.name}"
                clean_original = original.lstrip("./")
                image_map[clean_original] = short_ref
                image_map[Path(clean_original).name] = short_ref
                rows.append({"source_path": f"{zip_path}!{original}", "dest_path": str(dest_img), "kind": "web_zip_image", "status": "copied", "note": ""})
                copied_images += 1
            elif suffix == ".md":
                text = data.decode("utf-8-sig", errors="replace")
                md_payloads.append((original, text))
            elif suffix == ".json":
                json_payloads.append((original, data))
            else:
                if copy_original_return:
                    safe_name = f"z{idx:05d}_{safe_filename_for_copy(Path(original).name, max_stem_len=48, default_ext=suffix or '.bin')}"
                    dest = original_dir / safe_name
                    dest.write_bytes(data)
                    rows.append({"source_path": f"{zip_path}!{original}", "dest_path": str(dest), "kind": "web_zip_other", "status": "copied_original_return", "note": ""})

    md_payloads = sorted(md_payloads, key=lambda item: natural_key(item[0]))
    for idx, (original, text) in enumerate(md_payloads, start=1):
        mapping: dict[str, str] = {}
        for ref in find_image_refs(text):
            clean = ref_local_search_path(ref)
            if clean in image_map:
                mapping[ref] = image_map[clean]
            elif Path(clean).name in image_map:
                mapping[ref] = image_map[Path(clean).name]
        if len(md_payloads) == 1 and not json_payloads:
            safe_md = f"{package_id}.md"
        else:
            safe_md = f"{package_id}_{idx:04d}_{safe_filename_for_copy(Path(original).name, max_stem_len=40, default_ext='.md')}"
        dest_md = package_dir / safe_md
        write_text_safely(dest_md, rewrite_links(text, mapping))
        rows.append({"source_path": f"{zip_path}!{original}", "dest_path": str(dest_md), "kind": "web_zip_md", "status": "copied_rewritten", "note": f"rewritten_refs={len(mapping)}; package_id={package_id}"})
        copied_md += 1

    json_payloads = sorted(json_payloads, key=lambda item: natural_key(item[0]))
    for idx, (original, data) in enumerate(json_payloads, start=1):
        safe_json = f"{package_id}_{idx:04d}_{safe_filename_for_copy(Path(original).name, max_stem_len=48, default_ext='.json')}"
        dest_json = package_dir / safe_json
        dest_json.write_bytes(data)
        rows.append({"source_path": f"{zip_path}!{original}", "dest_path": str(dest_json), "kind": "web_zip_json", "status": "copied", "note": "json_only_or_sidecar_web_export"})
        copied_json += 1

    if copy_original_return:
        original_dir.mkdir(parents=True, exist_ok=True)
        copy_file_safely(zip_path, original_dir / safe_filename_for_copy(zip_path.name, max_stem_len=56, default_ext=".zip"), overwrite=True)
    rows.insert(0, {"source_path": str(zip_path), "dest_path": str(package_dir), "kind": "web_zip", "status": "extracted_web_package", "note": f"md={copied_md}; json={copied_json}; images={copied_images}"})
    return rows
def copy_return_source_into_inbox(source: Path, project: Path, kind: str = "auto", overwrite: bool = False) -> list[dict]:
    """
    Copy/extract arbitrary MinerU returns into the project inbox.

    Classification is content-based:
      - full/evidence returns contain full.md, usually images plus JSON/PDF evidence;
      - web returns are Markdown-package returns without full.md;
      - raw/orphan files are quarantined instead of guessed.
    """
    ensure_project_structure(project)
    rows: list[dict] = []
    source = source.resolve()
    if not source.exists():
        raise SystemExit(f"Return source not found: {source}")

    client_inbox = project / "03_return_inbox" / "client"
    api_inbox = project / "03_return_inbox" / "api"
    web_inbox = project / "03_return_inbox" / "web"
    raw_inbox = project / "03_return_inbox" / "raw"
    client_inbox.mkdir(parents=True, exist_ok=True)
    api_inbox.mkdir(parents=True, exist_ok=True)
    web_inbox.mkdir(parents=True, exist_ok=True)
    raw_inbox.mkdir(parents=True, exist_ok=True)

    requested_kind = (kind or "auto").strip().lower()

    def add_row(src, dst, detected_kind, status, note=""):
        rows.append({
            "source_path": str(src),
            "dest_path": str(dst),
            "kind": detected_kind,
            "status": status,
            "note": note,
        })

    def ingest_zip(z: Path):
        info = inspect_zip_return_kind(z)
        detected = str(info.get("kind", "raw_zip"))
        if detected == "bad_zip":
            dest = raw_inbox / safe_filename_for_copy(z.name, max_stem_len=72, default_ext=".zip")
            copy_file_safely(z, dest, overwrite=True)
            add_row(z, dest, "bad_zip", "copied_raw", str(info.get("error", "")))
            return

        if requested_kind == "web" or (requested_kind in {"auto", "zip"} and detected == "web_zip"):
            rows.extend(extract_web_zip_to_inbox(z, web_inbox, overwrite=overwrite))
            return

        if is_full_return_kind(detected) and requested_kind in {"auto", "api", "zip"}:
            dest = extract_full_return_zip_to_evidence_inbox(z, api_inbox, overwrite=overwrite)
            add_row(z, dest, detected, "extracted_evidence", return_kind_summary(info))
            return

        if is_full_return_kind(detected) and requested_kind == "client":
            dest = extract_zip_to_return_folder(z, client_inbox, overwrite=overwrite)
            add_row(z, dest, detected, "extracted_client_forced", return_kind_summary(info))
            return

        if detected == "web_zip" and requested_kind == "client":
            dest = extract_zip_to_return_folder(z, client_inbox, overwrite=overwrite)
            add_row(z, dest, "client_forced_zip", "extracted", "User forced client extraction although no full.md was detected.")
            return

        dest = raw_inbox / safe_filename_for_copy(z.name, max_stem_len=72, default_ext=".zip")
        copy_file_safely(z, dest, overwrite=True)
        add_row(z, dest, detected, "copied_raw", "No supported Markdown/full.md return detected; copied to raw inbox.")

    def copy_full_return_folder(root: Path, info: dict[str, object]) -> None:
        clean = shorten_name(root.name, max_len=48)
        if requested_kind == "client":
            dest = client_inbox / clean
            safe_copy_tree(root, dest, overwrite=overwrite)
            add_row(root, dest, str(info.get("kind", "full_return_folder")), "copied_client_forced", return_kind_summary(info))
            return
        dest = api_inbox / clean
        safe_copy_tree(root, dest, overwrite=overwrite)
        write_api_return_meta(dest, {
            "api_batch_id": "manual_evidence_folder",
            "data_id": mineru_data_id_from_upload_row({"chunk_id": clean}),
            "file_name": root.name,
            "full_zip_url": "",
            "zip_path": "",
            "extract_dir": str(dest),
            "full_md_path": str(find_full_md_under(dest) or ""),
            "fetched_at": current_timestamp(),
            "source": "ingest_full_return_folder",
        })
        add_row(root, dest, str(info.get("kind", "full_return_folder")), "copied_evidence", return_kind_summary(info))

    # Single file input.
    if source.is_file():
        if source.suffix.lower() == ".zip":
            ingest_zip(source)
        elif source.suffix.lower() == ".md":
            rows.extend(copy_web_markdown_package_to_inbox(source, web_inbox, overwrite=overwrite))
        elif source.suffix.lower() == ".json" and requested_kind in {"auto", "web"}:
            rows.extend(copy_web_json_package_to_inbox(source, web_inbox, overwrite=overwrite))
        else:
            dest = raw_inbox / safe_filename_for_copy(source.name, max_stem_len=72, default_ext=source.suffix)
            if overwrite or not dest.exists():
                copy_file_safely(source, dest, overwrite=True)
            add_row(source, dest, "raw_file", "copied", "single non-MD/non-ZIP file copied to raw inbox")
        return rows

    folder_info = inspect_folder_return_kind(source)
    if is_full_return_kind(str(folder_info.get("kind", ""))) and requested_kind in {"auto", "api", "client"}:
        copy_full_return_folder(source, folder_info)
        return rows

    # Directory input: copy full return roots by content before treating loose Markdown as web.
    client_roots = find_client_return_roots(source)
    copied_roots: set[Path] = set()
    if requested_kind in {"auto", "api", "client"}:
        for root in client_roots:
            info = inspect_folder_return_kind(root)
            if is_full_return_kind(str(info.get("kind", ""))):
                copy_full_return_folder(root, info)
                copied_roots.add(root.resolve())

    # Web files not inside a copied full return root go to web inbox. Web ZIPs are
    # transport wrappers; single Markdown/JSON exports keep the same wrapper naming.
    if requested_kind in {"auto", "web"}:
        for md in sorted(source.rglob("*.md"), key=lambda p: str(p).lower()):
            if path_is_inside_any(md, copied_roots):
                continue
            rows.extend(copy_web_markdown_package_to_inbox(md, web_inbox, overwrite=overwrite))
        for json_file in sorted(source.rglob("*.json"), key=lambda p: str(p).lower()):
            if path_is_inside_any(json_file, copied_roots):
                continue
            rows.extend(copy_web_json_package_to_inbox(json_file, web_inbox, overwrite=overwrite))

    # ZIP files not inside copied full return roots.
    if requested_kind in {"auto", "api", "client", "web", "zip"}:
        for z in sorted(source.rglob("*.zip"), key=lambda p: str(p).lower()):
            if path_is_inside_any(z, copied_roots):
                continue
            ingest_zip(z)

    if not rows:
        # Last-resort raw copy: preserve evidence rather than guessing from an orphan.
        dest = raw_inbox / sanitize_name(source.name)
        safe_copy_tree(source, dest, overwrite=overwrite)
        add_row(source, dest, "raw_directory", "copied", "No full.md, .md, or .zip detected; copied to raw inbox.")
    return rows


RETURN_INDEX_FIELDS = ["item_path", "detected_kind", "status", "normalized_candidate", "notes"]


def markdown_return_counts(md_file: Path) -> tuple[int, int, int]:
    """Return (remote_refs, local_refs, missing_local_refs)."""
    try:
        md = read_text_safely(md_file)
    except Exception:
        return 0, 0, 0
    refs = find_image_refs(md)
    image_files = all_image_files(md_file.parent)
    remote = 0
    local = 0
    missing = 0
    for ref in refs:
        if is_remote_url(ref):
            remote += 1
        else:
            local += 1
            if locate_local_asset(ref, md_file.parent, image_files) is None:
                missing += 1
    return remote, local, missing


def detect_markdown_return_kind(md_file: Path) -> tuple[str, str]:
    remote, local, missing = markdown_return_counts(md_file)
    if remote and local:
        kind = "web_md_mixed_remote_local"
    elif remote:
        kind = "web_md_remote"
    elif local:
        kind = "web_md_local"
    else:
        kind = "web_md_no_images"
    note = f"remote_refs={remote}; local_refs={local}; missing_local={missing}"
    return kind, note


def normalized_status_for_candidate(candidate: Path) -> str:
    if candidate.exists():
        return "normalized_exists"
    return "seen_in_inbox_not_normalized"


def command_discover_inbox(args) -> None:
    """Scan the real inbox filesystem and write a return index without trusting projects.csv."""
    project = project_path_from_args(args)
    ensure_project_structure(project)
    inbox = project / args.inbox_dir
    reports_dir = project / args.reports_dir
    rows: list[dict] = []

    client_inbox = inbox / "client"
    api_inbox = inbox / "api"
    web_inbox = inbox / "web"
    raw_inbox = inbox / "raw"
    norm_dir = project / "04_normalized_mineru"

    def add(item: Path, kind: str, status: str, candidate: Path | str = "", notes: str = "") -> None:
        rows.append({
            "item_path": str(item),
            "detected_kind": kind,
            "status": status,
            "normalized_candidate": str(candidate) if candidate else "",
            "notes": notes,
        })

    seen_paths: set[Path] = set()

    for area, label in [(api_inbox, "api_return_folder"), (client_inbox, "client_return_folder")]:
        if area.exists():
            for root in find_client_return_roots(area):
                info = inspect_folder_return_kind(root)
                key = api_return_data_id(project, root) if label.startswith("api") else possible_return_key(root)
                candidate = norm_dir / key
                add(root, label, normalized_status_for_candidate(candidate), candidate, return_kind_summary(info))
                seen_paths.add(root.resolve())

    if web_inbox.exists():
        for md in sorted(web_inbox.rglob("*.md"), key=lambda p: str(p).lower()):
            if "original_return" in md.parts:
                continue
            kind, note = detect_markdown_return_kind(md)
            candidate = norm_dir / shorten_name(md.name)
            add(md, kind, normalized_status_for_candidate(candidate), candidate, note)
            seen_paths.add(md.resolve())

    for area in [client_inbox, web_inbox, raw_inbox]:
        if not area.exists():
            continue
        for z in sorted(area.rglob("*.zip"), key=lambda p: str(p).lower()):
            if "original_return" in z.parts:
                continue
            info = inspect_zip_return_kind(z)
            kind = str(info.get("kind", "zip"))
            add(z, kind, "zip_seen_not_extracted_here", "", return_kind_summary(info))
        for pdf in sorted(area.rglob("*.pdf"), key=lambda p: str(p).lower()):
            if "original_return" in pdf.parts:
                continue
            add(pdf, "pdf_candidate", "seen_raw_or_inbox", "", "PDF found in inbox; may be source/chapter material")

    # Raw non-zip/non-pdf files: show them without trying to interpret every format.
    if raw_inbox.exists():
        for f in sorted(raw_inbox.rglob("*"), key=lambda p: str(p).lower()):
            if not f.is_file():
                continue
            if "original_return" in f.parts:
                continue
            if f.suffix.lower() in {".zip", ".pdf"}:
                continue
            add(f, "raw_file", "manual_review", "", "not classified by discovery")

    write_csv(reports_dir / "return_index.csv", rows, RETURN_INDEX_FIELDS)
    print(f"Discovered {len(rows)} inbox item(s).")
    print(f"Report: {reports_dir / 'return_index.csv'}")

def command_return_identity_scan(args) -> None:
    """Rebuild return identity manifest from inbox and normalized layers.

    This is a diagnostic/provenance command. It does not move files. It records
    how web/client return names, wrappers, and compacted normalized names map
    back to the app's upload naming convention.
    """
    project = project_path_from_args(args)
    ensure_project_structure(project)
    rows: list[dict] = []

    client_inbox = project / "03_return_inbox" / "client"
    api_inbox = project / "03_return_inbox" / "api"
    web_inbox = project / "03_return_inbox" / "web"
    norm_dir = project / "04_normalized_mineru"

    for area, return_kind, note in [
        (api_inbox, "api_or_full_evidence_folder_inbox", "scan: full/evidence folder containing full.md"),
        (client_inbox, "client_folder_inbox", "scan: client/full folder containing full.md"),
    ]:
        if area.exists():
            for folder in find_client_return_roots(area):
                data_id = api_return_data_id(project, folder) if area == api_inbox else folder.name
                rows.append(make_return_identity_row(
                    project,
                    candidate_names=[data_id, folder.name],
                    return_kind=return_kind,
                    source_path=str(folder),
                    return_name=folder.name,
                    return_container=folder.name,
                    inner_name="full.md",
                    working_name=data_id,
                    normalized_name="",
                    status="inbox_seen",
                    extra_notes=note,
                ))

    if web_inbox.exists():
        for md in sorted(web_inbox.rglob("*.md"), key=lambda p: natural_key(str(p))):
            if "original_return" in md.parts:
                continue
            package = md.parent.name
            rows.append(make_return_identity_row(
                project,
                candidate_names=[package, md.name],
                return_kind="web_md_inbox",
                source_path=str(md),
                return_name=md.name,
                return_container=package,
                inner_name=md.name,
                working_name=package,
                normalized_name="",
                status="inbox_seen",
                extra_notes="scan: web markdown/package",
            ))

    if norm_dir.exists():
        for chunk_name, chunk_dir, md_path in find_chunk_markdowns(norm_dir):
            rows.append(make_return_identity_row(
                project,
                candidate_names=[chunk_name, md_path.name, chunk_dir.name],
                return_kind="normalized_chunk",
                source_path=str(md_path),
                return_name=md_path.name,
                return_container=chunk_dir.name,
                inner_name=md_path.name,
                working_name=chunk_name,
                normalized_name=chunk_name,
                status="normalized_seen",
                extra_notes="scan: normalized output",
            ))

    if not rows:
        raise SystemExit("No return objects found in 03_return_inbox or 04_normalized_mineru.")
    upsert_return_identity_rows(project, rows)
    print(f"Return identity rows written/updated: {len(rows)}")
    print(f"Manifest: {return_identity_manifest_path(project)}")
    print(f"Report: {return_identity_report_path(project)}")


def command_ingest_returns(args) -> None:
    project = Path(args.project).resolve()
    ensure_minimal_manifest(project, book_id=args.book_id)
    maybe_copy_self_to_project(project, overwrite=args.copy_script)
    rows = copy_return_source_into_inbox(Path(args.source), project, kind=args.kind, overwrite=args.overwrite)
    write_csv(project / "07_reports" / "ingest_returns_report.csv", rows, ["source_path", "dest_path", "kind", "status", "note"])
    record_return_identity_from_ingest_rows(project, rows)
    print(f"Ingested/copied {len(rows)} return item(s) into {project / '03_return_inbox'}")
    print(f"Report: {project / '07_reports' / 'ingest_returns_report.csv'}")

    if args.normalize:
        normalize_ingested_return_layers(project, args)
    section3_write_return_status_reports(project, source_command="ingest-returns")


def parse_page_range_from_name(name: str) -> tuple[str, str]:
    m = re.search(r"p(\d{1,6})\s*-\s*p?(\d{1,6})", name, flags=re.IGNORECASE)
    if m:
        return str(int(m.group(1))), str(int(m.group(2)))
    m = re.search(r"(?<!\d)(\d{1,6})\s*-\s*(\d{1,6})(?!\d)", name)
    if m:
        return str(int(m.group(1))), str(int(m.group(2)))
    return "", ""


def command_register_normalized(args) -> None:
    project = project_path_from_args(args)
    norm_dir = project / "04_normalized_mineru"
    chunks = find_chunk_markdowns(norm_dir) if 'find_chunk_markdowns' in globals() else []
    if not chunks:
        chunks = []
        if norm_dir.exists():
            for child in sorted(norm_dir.iterdir(), key=lambda p: p.name.lower()):
                if child.is_dir():
                    md = child / f"{child.name}.md"
                    if not md.exists():
                        candidates = sorted(child.glob("*.md"), key=lambda p: p.name.lower())
                        md = candidates[0] if candidates else md
                    if md.exists():
                        chunks.append((child.name, child, md))
    if not chunks:
        raise SystemExit(f"No normalized Markdown chunks found under: {norm_dir}")

    manifest_path = project / "01_plan" / "upload_manifest.csv"
    existing = read_csv(manifest_path)
    fields = [
        "upload_index", "batch_id", "chunk_id", "unit_id", "title", "pdf_start", "pdf_end", "page_count",
        "quality", "expected_pdf_name", "process_status", "upload_method", "api_task_id", "api_state",
        "api_error", "return_path", "normalized_path"
    ]
    for row in existing:
        for field in fields:
            row.setdefault(field, "")

    rows = existing[:]
    authority = IdentityAuthority(project)
    existing_ids = {r.get("chunk_id", "") for r in rows if r.get("chunk_id")}
    updated_existing = 0
    adopted_new = 0

    def existing_upload_index_for_identity(identity_row: dict) -> int | None:
        best_idx: int | None = None
        best_score = 0
        for i, upload_row in enumerate(rows):
            score, _reason = score_identity_against_upload(identity_row, upload_row)
            if score > best_score:
                best_idx, best_score = i, score
        return best_idx if best_idx is not None and best_score >= 200 else None

    for chunk_id, chunk_dir, md_path in chunks:
        rel_norm = rel_to_project(project, chunk_dir)
        rid_row, rid_score, _rid_reason = authority.best_identity_for_chunk(chunk_id, md_path)

        match_idx: int | None = None
        if rid_row is not None:
            match_idx = existing_upload_index_for_identity(rid_row)
        if match_idx is None:
            for i, row in enumerate(rows):
                aliases = return_identity_candidate_names(chunk_id, md_path.name, chunk_dir.name)
                row_aliases = return_identity_candidate_names(*upload_row_candidate_names(row))
                if aliases & row_aliases:
                    match_idx = i
                    break
        if match_idx is not None:
            rows[match_idx]["normalized_path"] = rel_norm
            rows[match_idx]["process_status"] = "normalized"
            if rid_row is not None and not rows[match_idx].get("return_path"):
                source = resolve_project_path(project, rid_row.get("source_path", ""))
                if source is not None and source.exists() and not path_is_inside(source, norm_dir):
                    rows[match_idx]["return_path"] = rel_to_project(project, source)
            updated_existing += 1
            existing_ids.add(rows[match_idx].get("chunk_id", ""))
            continue

        if chunk_id in existing_ids:
            continue

        if rid_row is not None:
            upload_index = to_int_or_none(rid_row.get("upload_index", ""))
            p_start = str(to_int_or_none(rid_row.get("page_start", "")) or "")
            p_end = str(to_int_or_none(rid_row.get("page_end", "")) or "")
            quality = rid_row.get("quality", "") or "unknown"
            manifest_chunk_id = rid_row.get("upload_name", "") or chunk_id
            unit_id = rid_row.get("unit_id", "") or manifest_chunk_id
            expected_pdf_name = f"{manifest_chunk_id}.pdf" if manifest_chunk_id and not str(manifest_chunk_id).lower().endswith(".pdf") else manifest_chunk_id
            row_index = f"{upload_index:03d}" if upload_index is not None else f"{len(rows) + 1:03d}"
        else:
            p_start, p_end = parse_page_range_from_name(chunk_id)
            quality = "unknown"
            manifest_chunk_id = chunk_id
            unit_id = chunk_id
            expected_pdf_name = ""
            row_index = f"{len(rows) + 1:03d}"

        rows.append({
            "upload_index": row_index,
            "batch_id": "adopted_returns",
            "chunk_id": manifest_chunk_id,
            "unit_id": unit_id,
            "title": unit_id,
            "pdf_start": p_start,
            "pdf_end": p_end,
            "page_count": "",
            "quality": quality,
            "expected_pdf_name": expected_pdf_name,
            "process_status": "normalized_adopted",
            "upload_method": "manual_or_unknown",
            "api_task_id": "",
            "api_state": "",
            "api_error": "",
            "return_path": "",
            "normalized_path": rel_norm,
        })
        existing_ids.add(manifest_chunk_id)
        adopted_new += 1

    write_csv(manifest_path, rows, fields)
    print(f"Registered normalized chunks into: {manifest_path}")
    print(f"Total manifest rows: {len(rows)}")
    print(f"Updated existing rows by identity: {updated_existing}; adopted new rows: {adopted_new}")


def command_adopt_returns(args) -> None:
    """
    Extreme convenience: source returns -> project -> inbox -> normalize -> minimal manifest.
    This deliberately works without a PDF, chapter plan, or prior registration.
    """
    project = Path(args.project).resolve()
    ensure_minimal_manifest(project, book_id=args.book_id)
    maybe_copy_self_to_project(project, overwrite=args.copy_script)
    command_ingest_returns(argparse.Namespace(project=str(project), source=args.source, kind=args.kind, overwrite=args.overwrite, normalize=True, copy_script=args.copy_script, book_id=args.book_id))
    print("\nAdopt returns complete.")
    print(f"Project: {project}")
    print(f"Normalized output: {project / '04_normalized_mineru'}")
    print("You can now run: audit-images, repair-init/repair-scan, context-scan, assemble.")

# -----------------------------------------------------------------------------
# Chapter plan convenience: selected-outline rows -> merged units
# -----------------------------------------------------------------------------

CHAPTER_PLAN_FIELDS = [
    "unit_id", "title", "pdf_start", "pdf_end", "printed_start", "printed_end",
    "process_now", "quality", "notes", "detection_source", "confidence"
]


def read_pdf_page_count_from_info(project: Path) -> int | None:
    info = project / "01_plan" / "pdf_info.txt"
    if info.exists():
        for line in read_text_safely(info).splitlines():
            if line.startswith("physical_page_count:"):
                try:
                    return int(line.split(":", 1)[1].strip())
                except Exception:
                    pass
    try:
        pdf = get_source_pdf(project, None)
        pymupdf = import_pymupdf()
        doc = pymupdf.open(str(pdf))
        return len(doc)
    except Exception:
        return None


def parse_index_ranges(value: str) -> set[int]:
    """
    Parse strings like: 1,2,5-8 into {1,2,5,6,7,8}.
    """
    out: set[int] = set()
    value = (value or "").strip()
    if not value:
        return out
    for part in value.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            try:
                start, end = int(a.strip()), int(b.strip())
                for i in range(min(start, end), max(start, end) + 1):
                    out.add(i)
            except Exception:
                continue
        else:
            try:
                out.add(int(part))
            except Exception:
                continue
    return out


def outline_rows_to_chapter_plan(selected_outline_rows: list[dict], page_count: int, default_quality: str = "moderate") -> list[dict]:
    """
    Selected outline rows become boundaries. Unselected subsections between two selected rows are absorbed into the earlier selected row.
    """
    usable = []
    for r in selected_outline_rows:
        try:
            p = int(r.get("pdf_page", ""))
            idx = int(r.get("index", len(usable) + 1))
        except Exception:
            continue
        if 1 <= p <= page_count:
            usable.append({**r, "pdf_page": p, "index": idx})
    usable.sort(key=lambda r: (int(r["pdf_page"]), int(r.get("index", 0))))

    # If multiple selected outline rows begin on the same physical page, keep the
    # deepest / latest row as the boundary. This avoids zero-length units such as
    # a chapter title and its first subsection both starting on page 14. If the
    # user wants the parent chapter row instead, they can uncheck the child row in
    # the app or pass explicit indices.
    by_page: dict[int, dict] = {}
    for r in usable:
        page = int(r["pdf_page"])
        try:
            level = int(r.get("level", ""))
        except Exception:
            level = 0
        old = by_page.get(page)
        if old is None:
            by_page[page] = r
        else:
            try:
                old_level = int(old.get("level", ""))
            except Exception:
                old_level = 0
            if level >= old_level:
                by_page[page] = r
    usable = [by_page[p] for p in sorted(by_page)]

    rows = []
    for i, r in enumerate(usable):
        start = int(r["pdf_page"])
        end = (int(usable[i + 1]["pdf_page"]) - 1) if i + 1 < len(usable) else page_count
        title = str(r.get("title", "")).strip() or f"Unit {i+1}"
        idx = int(r.get("index", i + 1))
        level = str(r.get("level", "")).strip()
        q = str(r.get("quality", "")).strip() or default_quality
        pn = str(r.get("process_now", "")).strip() or "yes"
        rows.append({
            "unit_id": infer_unit_id(title, idx),
            "title": title,
            "pdf_start": start,
            "pdf_end": end,
            "printed_start": "",
            "printed_end": "",
            "process_now": pn,
            "quality": q,
            "notes": f"from selected PDF outline row {idx}; outline level {level}; unselected child rows absorbed into this unit",
            "detection_source": "outline_selected",
            "confidence": "reviewed",
        })
    return rows


def normalize_outline_like_rows(rows: list[dict], source_name: str = "outline", default_level: int = 1) -> list[dict]:
    """Normalize embedded/detected/merged source rows into index, level, title, pdf_page.

    This deliberately does not decide which source is authoritative. It only
    makes rows comparable so UI/CLI can choose embedded bookmarks, text-detected
    headings, or a merge.
    """
    out = []
    for i, r in enumerate(rows, start=1):
        try:
            page = int(r.get("pdf_page", r.get("source_pdf_page", r.get("page", ""))))
        except Exception:
            continue
        try:
            level = int(r.get("level", r.get("toc_level", default_level)) or default_level)
        except Exception:
            level = int(default_level)
        title = (
            str(r.get("title", "")).strip()
            or str(r.get("detected_title", "")).strip()
            or str(r.get("unit_id", "")).strip()
            or f"{source_name} row {i}"
        )
        try:
            idx = int(r.get("index", i) or i)
        except Exception:
            idx = i
        out.append({
            "index": str(idx),
            "level": level,
            "title": title,
            "pdf_page": page,
            "source": source_name,
            "confidence": str(r.get("confidence", "")).strip(),
        })
    out.sort(key=lambda x: (int(x["pdf_page"]), int(x["level"]), int(x["index"])))
    return out


def read_embedded_outline_rows(project: Path) -> list[dict]:
    return normalize_outline_like_rows(read_csv(project / "01_plan" / "pdf_outline.csv"), source_name="embedded", default_level=1)


def read_detected_heading_rows(project: Path, detected_level: int = 3) -> list[dict]:
    rows = []
    candidates = read_csv(project / "01_plan" / "chapter_candidates.csv")
    for i, r in enumerate(candidates, start=1):
        try:
            page = int(r.get("pdf_page", r.get("page", "")))
        except Exception:
            continue
        confidence = str(r.get("confidence", "")).strip()
        if confidence == "low_toc_page":
            continue
        title = str(r.get("detected_title", "")).strip() or f"Detected heading {i}"
        rows.append({
            "index": str(i),
            "level": int(detected_level),
            "title": title,
            "pdf_page": page,
            "source": "detected",
            "confidence": confidence or "medium",
        })
    rows.sort(key=lambda x: (int(x["pdf_page"]), int(x["level"]), int(x["index"])))
    return rows


def parse_level_ranges(value: str, default: set[int] | None = None) -> set[int]:
    levels = parse_index_ranges(value or "")
    return levels if levels else (default or set())


def filter_rows_by_levels(rows: list[dict], levels: set[int]) -> list[dict]:
    if not levels:
        return list(rows)
    out = []
    for r in rows:
        try:
            if int(r.get("level", 0)) in levels:
                out.append(r)
        except Exception:
            continue
    return out


def dedupe_outline_like_rows(rows: list[dict], page_window: int = 0, conflict_policy: str = "prefer-embedded") -> list[dict]:
    """Deduplicate rows that are on the same / nearby page.

    Conflict policy only applies when rows collide within the page window.
    """
    if not rows:
        return []
    rows = sorted(rows, key=lambda r: (int(r.get("pdf_page", 0)), int(r.get("level", 0)), int(r.get("index", 0))))
    if str(conflict_policy) == "keep-both":
        return rows

    def priority(r: dict) -> tuple[int, int]:
        src = str(r.get("source", ""))
        if conflict_policy == "prefer-detected":
            src_priority = 0 if src == "detected" else 1
        else:
            src_priority = 0 if src == "embedded" else 1
        # For embedded parent/detected child collisions, prefer shallower row if
        # source priority ties. This keeps chapter boundaries stable.
        return (src_priority, int(r.get("level", 999)))

    kept: list[dict] = []
    for r in rows:
        try:
            page = int(r.get("pdf_page", 0))
        except Exception:
            continue
        collision_index = None
        for i, old in enumerate(kept):
            try:
                if abs(int(old.get("pdf_page", 0)) - page) <= int(page_window):
                    collision_index = i
                    break
            except Exception:
                continue
        if collision_index is None:
            kept.append(r)
        else:
            old = kept[collision_index]
            if priority(r) < priority(old):
                kept[collision_index] = r
    return sorted(kept, key=lambda r: (int(r.get("pdf_page", 0)), int(r.get("level", 0)), int(r.get("index", 0))))



def chapter_plan_is_placeholder(rows: list[dict]) -> bool:
    """Return True for quick-start/inspection fallbacks that should not beat real sources."""
    if not rows:
        return False
    if len(rows) > 1:
        return False
    row = rows[0]
    unit_id = str(row.get("unit_id", "")).strip().lower()
    source = str(row.get("detection_source", "")).strip().lower()
    notes = str(row.get("notes", "")).strip().lower()
    confidence = str(row.get("confidence", "")).strip().lower()
    if source in {"quick_start_fallback", "fallback"}:
        return True
    if unit_id == "whole_book" and confidence in {"", "low"} and "fallback" in notes:
        return True
    return False


def chapter_inspection_artifacts_missing(project: Path) -> list[str]:
    missing: list[str] = []
    for rel in ["01_plan/pdf_info.txt", "01_plan/pdf_outline.csv", "01_plan/chapter_candidates.csv"]:
        if not (project / rel).exists():
            missing.append(rel)
    return missing


def ensure_chapter_inspection_artifacts(
    project: Path,
    pdf_arg: str | None = None,
    *,
    first_pages: int = 30,
    toc_score_threshold: int = 5,
    render_review_pages: bool = False,
    force: bool = False,
) -> list[str]:
    """Create inspection artifacts on demand without overwriting chapter_plan.csv."""
    missing = chapter_inspection_artifacts_missing(project)
    if not missing and not force:
        return []
    pdf_path = get_source_pdf(project, pdf_arg)
    command_inspect(argparse.Namespace(
        project=str(project),
        pdf=str(pdf_path),
        first_pages=int(first_pages),
        toc_score_threshold=int(toc_score_threshold),
        render_review_pages=bool(render_review_pages),
        overwrite_chapter_plan=False,
    ))
    return missing or ["forced_refresh"]


def build_chapter_plan_from_source(
    project: Path,
    source: str,
    page_count: int,
    quality: str,
    embedded_levels: str = "1-2",
    detected_level: int = 3,
    dedupe_pages: int = 0,
    conflict_policy: str = "prefer-embedded",
) -> tuple[list[dict], list[dict], str]:
    source = (source or "auto").strip().lower()
    approved_path = project / "01_plan" / "chapter_plan.csv"
    embedded = read_embedded_outline_rows(project)
    detected = read_detected_heading_rows(project, detected_level=detected_level)
    embedded_selected = filter_rows_by_levels(embedded, parse_level_ranges(embedded_levels, default={1, 2}))

    if source == "approved":
        approved = read_csv(approved_path)
        if not approved:
            raise SystemExit(f"No approved chapter_plan.csv found: {approved_path}")
        return approved, [], "approved"

    if source == "embedded":
        if not embedded_selected:
            raise SystemExit("Embedded PDF/bookmark outline is empty for the selected levels. Choose detected headings or page chunks.")
        plan = outline_rows_to_chapter_plan(embedded_selected, page_count, default_quality=quality)
        for r in plan:
            r["detection_source"] = "embedded_outline"
        return plan, embedded_selected, "embedded"

    if source == "detected":
        if not detected:
            suggested = read_csv(project / "01_plan" / "chapter_plan_suggested.csv")
            if suggested:
                return suggested, [], "detected_fallback_suggested"
            raise SystemExit("No detected heading rows found. Run inspect first or choose embedded/page chunks.")
        # Convert detected rows as boundaries; their assigned level is cosmetic.
        plan = outline_rows_to_chapter_plan(detected, page_count, default_quality=quality)
        for r in plan:
            r["detection_source"] = "detected_heading"
            if not r.get("confidence") or r.get("confidence") == "reviewed":
                r["confidence"] = "review_needed"
            r["notes"] = "from detected PyMuPDF/text heading candidate; please review boundaries"
        return plan, detected, "detected"

    if source == "merged":
        merged_rows = []
        merged_rows.extend({**r, "source": "embedded"} for r in embedded_selected)
        merged_rows.extend({**r, "source": "detected", "level": int(detected_level)} for r in detected)
        merged_rows = dedupe_outline_like_rows(merged_rows, page_window=dedupe_pages, conflict_policy=conflict_policy)
        if not merged_rows:
            raise SystemExit("No rows available to merge. Run inspect first or choose page chunks.")
        plan = outline_rows_to_chapter_plan(merged_rows, page_count, default_quality=quality)
        for r in plan:
            r["detection_source"] = "merged_embedded_detected"
            r["confidence"] = "review_needed"
            r["notes"] = f"merged source; embedded_levels={embedded_levels}; detected_level={detected_level}; conflict_policy={conflict_policy}; dedupe_pages={dedupe_pages}"
        return plan, merged_rows, "merged"

    # auto: approved > detected > embedded > suggested, except a one-row
    # quick-start fallback is only a placeholder and must not mask real sources
    # generated later by on-demand inspection.
    if source == "auto":
        approved = read_csv(approved_path)
        approved_is_placeholder = chapter_plan_is_placeholder(approved)
        if approved and not approved_is_placeholder:
            return approved, [], "auto_approved"
        if detected:
            plan = outline_rows_to_chapter_plan(detected, page_count, default_quality=quality)
            for r in plan:
                r["detection_source"] = "detected_heading"
                r["confidence"] = "review_needed"
                r["notes"] = "auto-selected detected heading candidate; please review boundaries"
            return plan, detected, "auto_detected"
        if embedded_selected:
            plan = outline_rows_to_chapter_plan(embedded_selected, page_count, default_quality=quality)
            for r in plan:
                r["detection_source"] = "embedded_outline"
            return plan, embedded_selected, "auto_embedded"
        suggested = read_csv(project / "01_plan" / "chapter_plan_suggested.csv")
        if suggested and not chapter_plan_is_placeholder(suggested):
            return suggested, [], "auto_suggested"
        if approved:
            return approved, [], "auto_placeholder_approved"
        if suggested:
            return suggested, [], "auto_placeholder_suggested"
        raise SystemExit("No approved, detected, embedded, or suggested chapter source found. Use page chunks.")

    raise SystemExit(f"Unknown chapter source: {source}")


def command_chapter_plan_source(args) -> None:
    project = project_path_from_args(args)
    manifest = parse_simple_manifest(project)
    page_count = read_pdf_page_count_from_info(project)
    if not page_count:
        pdf_path = get_source_pdf(project, getattr(args, "pdf", None))
        pymupdf = import_pymupdf()
        doc = pymupdf.open(str(pdf_path))
        page_count = len(doc)
    quality = args.quality or manifest.get("default_quality") or "moderate"
    if bool(getattr(args, "auto_inspect", True)) and str(args.source).strip().lower() in {"auto", "detected", "embedded", "merged"}:
        refreshed = ensure_chapter_inspection_artifacts(
            project,
            getattr(args, "pdf", None),
            first_pages=int(getattr(args, "inspect_first_pages", 30)),
            toc_score_threshold=int(getattr(args, "inspect_toc_score_threshold", 5)),
            render_review_pages=bool(getattr(args, "render_review_pages", False)),
            force=bool(getattr(args, "force_inspect_refresh", False)),
        )
        if refreshed:
            print("Chapter-source inspection artifacts were created/refreshed before source selection:")
            for rel in refreshed:
                print(f"  - {rel}")
    plan, preview_rows, chosen = build_chapter_plan_from_source(
        project=project,
        source=args.source,
        page_count=int(page_count),
        quality=quality,
        embedded_levels=args.embedded_levels,
        detected_level=int(args.detected_level),
        dedupe_pages=int(args.dedupe_pages),
        conflict_policy=args.merge_conflict_policy,
    )

    before_merge_count = len(plan)
    merge_enabled = bool(getattr(args, "merge_small_pages", False))
    if merge_enabled:
        plan = merge_small_units(
            plan,
            min_pages=int(getattr(args, "min_pages", 10)),
            hard_max_pages=int(getattr(args, "hard_max_pages", 200)),
        )
        for r in plan:
            notes = str(r.get("notes", "")).strip()
            page_merge_note = (
                f"post-source page merge enabled; min_pages={int(getattr(args, 'min_pages', 10))}; "
                f"hard_max_pages={int(getattr(args, 'hard_max_pages', 200))}; "
                f"before_rows={before_merge_count}; after_rows={len(plan)}"
            )
            r["notes"] = (notes + " | " if notes else "") + page_merge_note
            if str(r.get("confidence", "")).strip() in {"", "reviewed"}:
                r["confidence"] = "review_needed"

    out = project / "01_plan" / "chapter_plan.csv"
    should_write_chapter_plan = args.source != "approved" or merge_enabled
    if out.exists() and not args.overwrite and should_write_chapter_plan:
        raise SystemExit(f"chapter_plan.csv already exists. Use --overwrite to replace: {out}")
    if should_write_chapter_plan:
        write_csv(out, plan, CHAPTER_PLAN_FIELDS)
    write_csv(project / "01_plan" / "chapter_source_preview.csv", preview_rows, ["index", "level", "title", "pdf_page", "source", "confidence"])
    write_csv(project / "01_plan" / "chapter_plan_from_source.csv", plan, CHAPTER_PLAN_FIELDS)
    if merge_enabled:
        write_csv(project / "01_plan" / "chapter_plan_page_merge_report.csv", plan, CHAPTER_PLAN_FIELDS)
    print(f"Chapter source selected: {chosen}")
    if merge_enabled:
        print(f"Post-source page merge: before={before_merge_count}, after={len(plan)}, min_pages={int(getattr(args, 'min_pages', 10))}, hard_max_pages={int(getattr(args, 'hard_max_pages', 200))}")
    print(f"Rows written: {len(plan)}")
    print(f"chapter_plan.csv: {out}")
    print(f"Preview: {project / '01_plan' / 'chapter_source_preview.csv'}")


def command_chapter_plan_from_outline(args) -> None:
    project = project_path_from_args(args)
    outline_path = project / "01_plan" / "pdf_outline.csv"
    outline_rows = read_csv(outline_path)
    if not outline_rows:
        raise SystemExit(f"No outline rows found. Run inspect first or create {outline_path}.")
    page_count = read_pdf_page_count_from_info(project)
    if not page_count:
        raise SystemExit("Could not determine PDF page count. Run inspect first or keep the source PDF in 00_source_pdf/.")

    selected = []
    if args.indices:
        idxs = parse_index_ranges(args.indices)
        selected = [r for r in outline_rows if int(str(r.get("index", "0") or "0")) in idxs]
    else:
        max_level = int(args.max_level)
        for r in outline_rows:
            try:
                if int(r.get("level", "")) <= max_level:
                    selected.append(r)
            except Exception:
                continue

    if not selected:
        raise SystemExit("No outline rows selected.")
    for r in selected:
        r["quality"] = args.quality
        r["process_now"] = args.process_now

    plan = outline_rows_to_chapter_plan(selected, page_count, default_quality=args.quality)
    out = project / "01_plan" / "chapter_plan.csv"
    if out.exists() and not args.overwrite:
        raise SystemExit(f"chapter_plan.csv already exists. Use --overwrite to replace: {out}")
    write_csv(out, plan, CHAPTER_PLAN_FIELDS)
    write_csv(project / "01_plan" / "chapter_plan_from_outline_selected.csv", plan, CHAPTER_PLAN_FIELDS)
    print(f"Wrote {len(plan)} merged outline unit(s) to {out}")
    print("Unselected subsections are absorbed into the preceding selected outline row.")


# -----------------------------------------------------------------------------
# Immediate usability patch: page-based queue, smart chapter collapse, selected returns
# -----------------------------------------------------------------------------

def command_make_page_upload_queue(args) -> None:
    """Create upload PDFs directly from page ranges, without requiring chapter_plan.csv."""
    pymupdf = import_pymupdf()
    project = project_path_from_args(args)
    ensure_minimal_manifest(project, book_id=args.book_id)
    manifest = parse_simple_manifest(project)
    pdf_path = get_source_pdf(project, args.pdf)
    doc = pymupdf.open(str(pdf_path))
    page_count = len(doc)

    start = int(args.start_page or 1)
    end = int(args.end_page or page_count)
    if start < 1 or end > page_count or start > end:
        raise SystemExit(f"Invalid page range {start}-{end}; PDF has {page_count} pages.")

    quality = (args.quality or manifest.get("default_quality") or "moderate").strip().lower()
    max_pages = int(args.max_pages or quality_max_pages(quality, args, manifest))
    batch_size = int(args.batch_size or manifest.get("batch_size") or 20)
    prefix = sanitize_name(args.prefix or Path(pdf_path).stem or "pages").lower()

    upload_dir = project / "02_upload_queue"
    if upload_dir.exists() and args.overwrite:
        shutil.rmtree(upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)

    upload_rows: list[dict] = []
    for upload_index, (a, b) in enumerate(split_ranges(start, end, max_pages), start=1):
        batch_id = f"batch_{((upload_index - 1) // batch_size) + 1:03d}"
        batch_folder = upload_dir / batch_id
        batch_folder.mkdir(parents=True, exist_ok=True)
        unit_id = f"{prefix}_p{a:04d}-p{b:04d}"
        expected_stem = f"{upload_index:03d}__{unit_id}__{quality}"
        pdf_name = expected_stem + ".pdf"
        out_pdf = batch_folder / pdf_name
        split_pdf_range(doc, a, b, out_pdf)
        upload_rows.append({
            "upload_index": f"{upload_index:03d}",
            "batch_id": batch_id,
            "chunk_id": expected_stem,
            "unit_id": unit_id,
            "title": f"Page chunk {a}-{b}",
            "pdf_start": a,
            "pdf_end": b,
            "page_count": b - a + 1,
            "quality": quality,
            "expected_pdf_name": pdf_name,
            "process_status": "queued",
            "upload_method": manifest.get("upload_method_default", "manual"),
            "api_task_id": "",
            "api_state": "",
            "api_error": "",
            "return_path": "",
            "normalized_path": "",
        })
    fields = ["upload_index", "batch_id", "chunk_id", "unit_id", "title", "pdf_start", "pdf_end", "page_count", "quality", "expected_pdf_name", "process_status", "upload_method", "api_task_id", "api_state", "api_error", "return_path", "normalized_path"]
    write_csv(project / "01_plan" / "upload_manifest.csv", upload_rows, fields)
    write_text_safely(project / "08_deferred_scope" / "deferred_chapters.md", "# Deferred scope\n\nPage-based upload queue was created directly from the PDF. No chapter plan was required.\n")
    print(f"Created {len(upload_rows)} page-based upload PDF chunk(s).")
    print(f"Upload queue: {upload_dir}")
    print(f"Upload manifest: {project / '01_plan' / 'upload_manifest.csv'}")


def read_outline_rows(project: Path) -> list[dict]:
    outline_path = project / "01_plan" / "pdf_outline.csv"
    rows = read_csv(outline_path)
    if not rows:
        raise SystemExit(f"No PDF outline found: {outline_path}. Run inspect first, or use make-page-upload-queue.")
    # Normalise likely columns from older/newer outputs.
    out = []
    for i, r in enumerate(rows, start=1):
        try:
            level = int(r.get("level", r.get("toc_level", "")))
            page = int(r.get("source_pdf_page", r.get("pdf_page", r.get("page", ""))))
        except Exception:
            continue
        title = r.get("title", "").strip() or f"Outline row {i}"
        out.append({"index": str(r.get("index", i) or i), "level": level, "title": title, "pdf_page": page})
    out.sort(key=lambda x: (int(x["pdf_page"]), int(x["level"]), int(x["index"])))
    return out


def outline_units_from_levels(outline_rows: list[dict], page_count: int, max_level: int, quality: str) -> list[dict]:
    selected = [r for r in outline_rows if int(r["level"]) <= max_level]
    if not selected:
        return []
    # If multiple selected rows begin on same page, keep the shallowest row by default.
    by_page = {}
    for r in selected:
        page = int(r["pdf_page"])
        old = by_page.get(page)
        if old is None or int(r["level"]) < int(old["level"]):
            by_page[page] = r
    selected = sorted(by_page.values(), key=lambda r: (int(r["pdf_page"]), int(r["index"])))
    units = []
    for pos, r in enumerate(selected):
        start = int(r["pdf_page"])
        end = int(selected[pos + 1]["pdf_page"]) - 1 if pos + 1 < len(selected) else page_count
        if start > page_count or end < start:
            continue
        end = min(end, page_count)
        idx = sanitize_name(str(r["index"])).lower()
        title = str(r["title"])
        unit_id = sanitize_name(f"{idx}_{title}").lower()
        units.append({
            "unit_id": unit_id,
            "title": title,
            "pdf_start": start,
            "pdf_end": end,
            "printed_start": "",
            "printed_end": "",
            "process_now": "yes",
            "quality": quality,
            "notes": f"selected from outline level<={max_level}; lower-level subsections absorbed",
            "detection_source": "outline_smart_level",
            "confidence": "review_needed",
        })
    return units


def unit_pages(u: dict) -> int:
    try:
        return int(u["pdf_end"]) - int(u["pdf_start"]) + 1
    except Exception:
        return 0


def merge_two_units(left: dict, right: dict, reason: str) -> dict:
    merged = dict(left)
    merged["pdf_start"] = str(min(int(left["pdf_start"]), int(right["pdf_start"])))
    merged["pdf_end"] = str(max(int(left["pdf_end"]), int(right["pdf_end"])))
    merged["notes"] = (str(left.get("notes", "")) + " | " if left.get("notes") else "") + f"merged with '{right.get('title','')}' ({reason})"
    merged["detection_source"] = "outline_smart_merged"
    merged["confidence"] = "review_needed"
    return merged


def merge_small_units(units: list[dict], min_pages: int, hard_max_pages: int) -> list[dict]:
    if min_pages <= 1 or len(units) <= 1:
        return units
    units = [dict(u) for u in units]
    changed = True
    while changed and len(units) > 1:
        changed = False
        for i, u in enumerate(list(units)):
            if unit_pages(u) >= min_pages:
                continue
            # Prefer merging into previous unit if it doesn't exceed hard_max_pages too badly.
            if i > 0 and (unit_pages(units[i-1]) + unit_pages(u) <= hard_max_pages or unit_pages(units[i-1]) < min_pages):
                units[i-1] = merge_two_units(units[i-1], u, f"small unit under {min_pages} pages")
                del units[i]
                changed = True
                break
            # Otherwise merge with next.
            if i + 1 < len(units):
                units[i] = merge_two_units(u, units[i+1], f"small unit under {min_pages} pages")
                del units[i+1]
                changed = True
                break
    return units


def command_chapter_plan_smart(args) -> None:
    """Deprecated compatibility wrapper for the old smart-plan command.

    The app now uses chapter-plan-source with post-source page merging. This
    wrapper remains for CLI compatibility, but it no longer goes through the
    older read_outline_rows() path that failed when embedded PDF bookmarks were
    empty.
    """
    project = project_path_from_args(args)
    manifest = parse_simple_manifest(project)
    page_count = read_pdf_page_count_from_info(project)
    if not page_count:
        pdf_path = get_source_pdf(project, args.pdf)
        pymupdf = import_pymupdf()
        doc = pymupdf.open(str(pdf_path))
        page_count = len(doc)
    quality = args.quality or manifest.get("default_quality") or "moderate"

    embedded_levels = f"1-{int(args.max_level)}" if int(args.max_level) > 1 else "1"
    units, preview_rows, chosen = build_chapter_plan_from_source(
        project=project,
        source="embedded",
        page_count=int(page_count),
        quality=quality,
        embedded_levels=embedded_levels,
        detected_level=3,
        dedupe_pages=0,
        conflict_policy="prefer-embedded",
    )
    if not units:
        raise SystemExit("Could not build units from embedded outline. Use chapter-plan-source --source detected or make-page-upload-queue.")

    before = len(units)
    units = merge_small_units(units, min_pages=int(args.min_pages), hard_max_pages=int(args.hard_max_pages))
    for r in units:
        notes = str(r.get("notes", "")).strip()
        r["notes"] = (notes + " | " if notes else "") + f"deprecated smart wrapper; page merged from {before} to {len(units)} rows"
        r["confidence"] = "review_needed"
    path = project / "01_plan" / "chapter_plan.csv"
    if path.exists() and not args.overwrite:
        raise SystemExit(f"chapter_plan.csv already exists. Use --overwrite to replace: {path}")
    write_csv(path, units, CHAPTER_PLAN_FIELDS)
    write_csv(project / "01_plan" / "chapter_plan_page_merge_report.csv", units, CHAPTER_PLAN_FIELDS)
    print(f"Wrote {len(units)} smart/deprecated chapter unit(s) to {path}")
    print(f"Settings: source={chosen}, embedded_levels={embedded_levels}, min_pages={args.min_pages}, hard_max_pages={args.hard_max_pages}")


def possible_return_key(source: Path) -> str:
    name = source.name
    if source.is_file():
        name = source.stem
    return sanitize_name(strip_known_return_wrappers(name))


def existing_normalized_for_return_source(project: Path, source: Path) -> Path | None:
    authority = IdentityAuthority(project)
    found = authority.normalized_for_return_source(source)
    if found is not None:
        return found
    key = possible_return_key(source)
    return normalized_chunk_dir_exists(project, key)


def already_normalized(project: Path, source: Path) -> bool:
    return existing_normalized_for_return_source(project, source) is not None


def command_ingest_selected_returns(args) -> None:
    """Ingest explicitly selected files/folders instead of a whole source folder."""
    project = Path(args.project).resolve()
    ensure_minimal_manifest(project, book_id=args.book_id)
    maybe_copy_self_to_project(project, overwrite=args.copy_script)

    sources: list[Path] = []
    for item in args.sources or []:
        if str(item).strip():
            sources.append(Path(item).expanduser().resolve())
    if args.paths_file:
        path_file = Path(args.paths_file).expanduser().resolve()
        if not path_file.exists():
            raise SystemExit(f"Path list file not found: {path_file}")
        for line in path_file.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip().strip('"')
            if line:
                sources.append(Path(line).expanduser().resolve())

    if not sources:
        raise SystemExit("No sources supplied. Use --sources file1 file2 folder1 or --paths-file list.txt")

    all_rows: list[dict] = []
    skipped_rows: list[dict] = []
    for source in sources:
        if not source.exists():
            skipped_rows.append({"source_path": str(source), "dest_path": "", "kind": args.kind, "status": "missing", "note": "source path does not exist"})
            continue
        existing_normalized = existing_normalized_for_return_source(project, source) if args.skip_existing else None
        if existing_normalized is not None:
            skipped_rows.append({"source_path": str(source), "dest_path": str(existing_normalized), "kind": args.kind, "status": "skipped_already_normalized", "note": "normalized folder already exists via return identity"})
            continue
        try:
            rows = copy_return_source_into_inbox(source, project, kind=args.kind, overwrite=args.overwrite)
            all_rows.extend(rows)
        except Exception as e:
            skipped_rows.append({"source_path": str(source), "dest_path": "", "kind": args.kind, "status": "error", "note": repr(e)})

    rows_out = all_rows + skipped_rows
    write_csv(project / "07_reports" / "ingest_selected_returns_report.csv", rows_out, ["source_path", "dest_path", "kind", "status", "note"])
    record_return_identity_from_ingest_rows(project, rows_out)
    print(f"Processed {len(sources)} selected source(s). Copied/extracted rows: {len(all_rows)}. Skipped/error rows: {len(skipped_rows)}")
    print(f"Report: {project / '07_reports' / 'ingest_selected_returns_report.csv'}")

    if args.normalize:
        normalize_ingested_return_layers(project, args)
    section3_write_return_status_reports(project, source_command="ingest-selected-returns")


# -----------------------------------------------------------------------------
# Easy OCR/text fixes
# -----------------------------------------------------------------------------

OCR_FIX_FIELDS = ["enabled", "mode", "find", "replace", "flags", "note"]
OCR_REPORT_FIELDS = ["source_file", "out_file", "rule_find", "mode", "replacements", "status", "note"]


def default_ocr_fix_rows() -> list[dict]:
    return [
        {"enabled": "yes", "mode": "literal", "find": "ﬁ", "replace": "fi", "flags": "", "note": "Common OCR ligature."},
        {"enabled": "yes", "mode": "literal", "find": "ﬂ", "replace": "fl", "flags": "", "note": "Common OCR ligature."},
        {"enabled": "yes", "mode": "literal", "find": "ﬀ", "replace": "ff", "flags": "", "note": "Common OCR ligature."},
        {"enabled": "yes", "mode": "literal", "find": "ﬃ", "replace": "ffi", "flags": "", "note": "Common OCR ligature."},
        {"enabled": "yes", "mode": "literal", "find": "ﬄ", "replace": "ffl", "flags": "", "note": "Common OCR ligature."},
        {"enabled": "yes", "mode": "literal", "find": "\u00a0", "replace": " ", "flags": "", "note": "Non-breaking space to normal space."},
        {"enabled": "no", "mode": "regex", "find": r"(?m)^\s*Page\s+\d+\s*$", "replace": "", "flags": "IGNORECASE", "note": "Example disabled rule: remove standalone page-number headers."},
    ]


def ocr_fix_path(project: Path) -> Path:
    return project / "05_review" / "easy_ocr_fixes.csv"


def command_ocr_fix_init(args) -> None:
    project = project_path_from_args(args)
    path = ocr_fix_path(project)
    if path.exists() and not getattr(args, "overwrite", False):
        print(f"OCR fix table already exists: {path}")
        return
    write_csv(path, default_ocr_fix_rows(), OCR_FIX_FIELDS)
    print(f"Wrote easy OCR fix table: {path}")


def parse_ocr_flags(flag_text: str) -> int:
    flags = 0
    for part in str(flag_text or "").replace("|", ",").split(","):
        part = part.strip().upper()
        if not part:
            continue
        if part in {"I", "IGNORECASE"}:
            flags |= re.IGNORECASE
        elif part in {"M", "MULTILINE"}:
            flags |= re.MULTILINE
        elif part in {"S", "DOTALL"}:
            flags |= re.DOTALL
    return flags


def iter_layer_markdowns(layer_dir: Path) -> list[Path]:
    if not layer_dir.exists():
        return []
    return sorted([p for p in layer_dir.rglob("*.md") if p.is_file()], key=lambda p: natural_key(str(p.relative_to(layer_dir))))


def apply_ocr_rules_to_text(text: str, rules: list[dict]) -> tuple[str, list[tuple[dict, int]]]:
    counts: list[tuple[dict, int]] = []
    for rule in rules:
        if not boolish(rule.get("enabled", "no")):
            continue
        find = str(rule.get("find", ""))
        repl = str(rule.get("replace", ""))
        if not find:
            continue
        mode = str(rule.get("mode", "literal")).strip().lower()
        try:
            if mode == "regex":
                new_text, n = re.subn(find, lambda m: repl, text, flags=parse_ocr_flags(rule.get("flags", "")))
            else:
                n = text.count(find)
                new_text = text.replace(find, repl)
            text = new_text
            counts.append((rule, n))
        except Exception:
            counts.append((rule, -1))
    return text, counts


def copy_layer_assets(src_dir: Path, dst_dir: Path) -> None:
    # Copy non-md assets such as images while keeping the repaired layer usable.
    for src in src_dir.rglob("*"):
        if not src.is_file() or src.suffix.lower() == ".md":
            continue
        rel = src.relative_to(src_dir)
        dst = dst_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists():
            try:
                shutil.copy2(src, dst)
            except Exception:
                pass


def command_apply_ocr_fixes(args) -> None:
    project = project_path_from_args(args)
    rules_path = project / getattr(args, "rules", "05_review/easy_ocr_fixes.csv")
    if not rules_path.exists():
        write_csv(rules_path, default_ocr_fix_rows(), OCR_FIX_FIELDS)
        print(f"Created default OCR fix table first: {rules_path}")
    rules = read_csv(rules_path)
    src_dir = project / getattr(args, "source_layer", "04_normalized_mineru")
    out_dir = project / getattr(args, "out_dir", "04_text_repaired")
    if out_dir.exists() and getattr(args, "overwrite", False):
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    src_files = iter_layer_markdowns(src_dir)
    if not src_files:
        raise SystemExit(f"No Markdown files found under {src_dir}")
    copy_layer_assets(src_dir, out_dir)
    report: list[dict] = []
    for src in src_files:
        rel = src.relative_to(src_dir)
        dst = out_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        text0 = read_text_safely(src)
        text1, counts = apply_ocr_rules_to_text(text0, rules)
        write_text_safely(dst, text1)
        for rule, n in counts:
            report.append({"source_file": str(src), "out_file": str(dst), "rule_find": rule.get("find", ""), "mode": rule.get("mode", ""), "replacements": n, "status": "error" if n == -1 else "ok", "note": rule.get("note", "")})
    write_csv(project / "07_reports" / "easy_ocr_fix_report.csv", report, OCR_REPORT_FIELDS)
    print(f"Applied OCR fixes to {len(src_files)} Markdown file(s). Output: {out_dir}")

# -----------------------------------------------------------------------------
# MinerU provenance trace / review package
# -----------------------------------------------------------------------------

def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def read_json_safely_any(path: Path):
    try:
        return json.loads(read_text_safely(path))
    except Exception:
        return None


def trace_safe_id(text: str) -> str:
    raw = str(text or "mineru_return").strip()
    raw = re.sub(r"[^A-Za-z0-9._=-]+", "_", raw)
    raw = raw.strip("._- ") or "mineru_return"
    if len(raw) <= 80:
        return raw
    digest = hashlib.sha1(raw.encode("utf-8", errors="ignore")).hexdigest()[:8]
    return raw[:71].rstrip("._-") + "_" + digest


def trace_data_id_from_folder(folder: Path) -> str:
    for candidate in [folder, folder.parent]:
        meta = candidate / "_mineru_api_meta.json"
        if meta.exists():
            data = read_json_safely_any(meta)
            if isinstance(data, dict) and data.get("data_id"):
                return trace_safe_id(str(data.get("data_id")))
    name = folder.name
    if name.lower() in {"extracted", "output", "result"} and folder.parent.name:
        name = folder.parent.name
    return trace_safe_id(name)


def trace_find_full_md(folder: Path) -> Path | None:
    if folder.is_file() and folder.suffix.lower() == ".md":
        return folder
    direct = folder / "full.md"
    if direct.exists():
        return direct
    matches = sorted([p for p in folder.rglob("full.md") if p.is_file()], key=lambda p: (len(p.parts), natural_key(str(p))))
    if matches:
        return matches[0]
    md_files = sorted([p for p in folder.rglob("*.md") if p.is_file()], key=lambda p: (len(p.parts), natural_key(str(p))))
    return md_files[0] if md_files else None


def trace_find_pdf(project: Path, folder: Path, pdf_arg: str | None = None) -> Path | None:
    if pdf_arg:
        p = Path(pdf_arg)
        if not p.is_absolute():
            p = project / p
        if p.exists():
            return p
    pdfs = sorted([p for p in folder.rglob("*.pdf") if p.is_file() and not re.search(r"(layout|span)", p.name, re.I)], key=lambda p: (len(p.parts), natural_key(str(p))))
    if pdfs:
        return pdfs[0]
    try:
        return get_source_pdf(project, None)
    except BaseException:
        return None


def trace_discover_input_paths(project: Path, input_arg: str = "", chunk: str = "", include_client: bool = True, include_api: bool = True) -> list[Path]:
    paths: list[Path] = []
    if input_arg:
        p = Path(input_arg).expanduser()
        if not p.is_absolute():
            p = project / p
        if not p.exists():
            raise SystemExit(f"Trace input not found: {p}")
        return [p.resolve()]
    roots: list[Path] = []
    if include_api:
        roots.append(role_path(project, "api_return_dir", "03_return_inbox/api"))
        roots.append(role_path(project, "normalized_dir", "04_normalized_mineru"))
    if include_client:
        roots.append(role_path(project, "client_return_dir", "03_return_inbox/client"))
    for root in roots:
        if not root.exists():
            continue
        for md in sorted(root.rglob("full.md"), key=lambda p: natural_key(str(p))):
            folder = md.parent
            if chunk and chunk not in str(folder):
                continue
            paths.append(folder)
        for manifest in sorted(root.rglob("evidence_manifest.json"), key=lambda p: natural_key(str(p))):
            folder = manifest.parents[1] if len(manifest.parents) >= 2 else manifest.parent
            if chunk and chunk not in str(folder):
                continue
            paths.append(folder)
        for md in sorted(root.glob("*/*.md"), key=lambda p: natural_key(str(p))):
            folder = md.parent
            if (folder / "evidence").exists():
                if chunk and chunk not in str(folder):
                    continue
                paths.append(folder)
    if not paths:
        raise SystemExit("No MinerU return folders found. Pass --input folder-or-zip, or use --chunk with active normalized/api/client evidence folders.")
    return sorted(set(paths), key=lambda p: natural_key(str(p)))


def trace_prepare_input(project: Path, input_path: Path, out_root: Path, overwrite: bool = False) -> Path:
    if input_path.is_dir():
        return input_path
    if input_path.is_file() and input_path.suffix.lower() == ".zip":
        dest = out_root / "_inputs" / trace_safe_id(input_path.stem)
        if dest.exists() and overwrite:
            shutil.rmtree(dest)
        safe_extract_zip_preserving_tree(input_path, dest, overwrite=overwrite)
        return dest
    if input_path.is_file() and input_path.suffix.lower() == ".md":
        return input_path.parent
    raise SystemExit(f"Unsupported trace input: {input_path}")


def normalized_trace_text(value: str) -> str:
    text = str(value or "").lower()
    text = text.replace("\u00a0", " ")
    text = re.sub(r"`+", " ", text)
    text = re.sub(r"!\[[^\]]*]\([^)]+\)", " ", text)
    text = re.sub(r"\[[^\]]+]\([^)]+\)", " ", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"[^0-9a-zA-Z\u0080-\uffff]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def trace_tokens(value: str) -> set[str]:
    return {t for t in normalized_trace_text(value).split() if len(t) >= 3}


def extract_text_from_json_value(value, max_chars: int = 4000) -> str:
    parts: list[str] = []
    def walk(obj, depth: int = 0) -> None:
        if len(" ".join(parts)) > max_chars or depth > 8:
            return
        if isinstance(obj, str):
            if obj.strip():
                parts.append(obj.strip())
            return
        if isinstance(obj, list):
            for item in obj[:80]:
                walk(item, depth + 1)
            return
        if isinstance(obj, dict):
            for key in ["text", "content", "paragraph_content", "title_content", "table_body", "latex", "html", "text_content"]:
                item = obj.get(key)
                if isinstance(item, str) and item.strip():
                    parts.append(item.strip())
            for key in ["spans", "lines", "blocks", "children"]:
                if key in obj:
                    walk(obj.get(key), depth + 1)
    walk(value)
    return re.sub(r"\s+", " ", " ".join(parts)).strip()[:max_chars]


def trace_bbox_from_obj(obj: dict):
    for key in ["bbox", "box", "poly", "position"]:
        value = obj.get(key)
        if isinstance(value, (list, tuple)) and len(value) >= 4:
            try:
                nums = [float(x) for x in value[:4]]
                return nums
            except Exception:
                continue
    return None


def trace_page_idx_from_obj(obj: dict, inherited=None):
    for key in ["page_idx", "page_id", "page", "page_no", "page_num"]:
        if key in obj:
            try:
                value = int(float(str(obj.get(key))))
                # Most MinerU JSON uses zero-based page_idx; page_no often means one-based.
                if key in {"page_no", "page_num"} and value > 0:
                    return value - 1
                return value
            except Exception:
                continue
    return inherited


def trace_type_from_obj(obj: dict) -> str:
    for key in ["type", "category", "block_type", "label"]:
        if obj.get(key):
            return str(obj.get(key))
    return ""


def json_role_for_file(path: Path) -> str:
    name = path.name.lower()
    if "content_list_v2" in name:
        return "content_list_v2"
    if "content_list" in name:
        return "content_list"
    if "middle" in name:
        return "middle"
    if "block_list" in name:
        return "block_list"
    if "layout" in name:
        return "layout"
    if "model" in name:
        return "model"
    return "json"


def append_source_record(rows: list[dict], *, source_file: Path, role: str, path_key: str, record_kind: str, page_idx, text: str, bbox, obj_type: str, bbox_source: str, block_id: str = "", line_id: str = "", span_id: str = "") -> None:
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    if not text and bbox is None:
        return
    rel_file = source_file.as_posix()
    source_id = hashlib.sha1(f"{rel_file}|{path_key}|{record_kind}|{page_idx}|{text[:80]}|{bbox}".encode("utf-8", errors="ignore")).hexdigest()[:16]
    rows.append({
        "source_id": source_id,
        "record_kind": record_kind,
        "page_idx": page_idx if page_idx is not None else "",
        "block_id": block_id,
        "line_id": line_id,
        "span_id": span_id,
        "type": obj_type,
        "text": text,
        "norm_text": normalized_trace_text(text),
        "bbox": bbox or "",
        "bbox_source": bbox_source,
        "source_file": source_file.name,
        "source_file_path": rel_file,
        "json_role": role,
        "path": path_key,
    })


def build_source_blocks_from_json(json_file: Path) -> list[dict]:
    data = read_json_safely_any(json_file)
    if data is None:
        return []
    role = json_role_for_file(json_file)
    rows: list[dict] = []
    if role.startswith("content_list") and isinstance(data, list):
        iterable = data
        if data and all(isinstance(x, list) for x in data):
            iterable = []
            for page_idx, page_items in enumerate(data):
                for item in page_items if isinstance(page_items, list) else []:
                    if isinstance(item, dict):
                        fixed = dict(item)
                        fixed.setdefault("page_idx", page_idx)
                        iterable.append(fixed)
        for i, item in enumerate(iterable):
            if not isinstance(item, dict):
                continue
            text = extract_text_from_json_value(item)
            bbox = trace_bbox_from_obj(item)
            page_idx = trace_page_idx_from_obj(item, None)
            append_source_record(
                rows,
                source_file=json_file,
                role=role,
                path_key=f"{role}[{i}]",
                record_kind="content_block",
                page_idx=page_idx,
                text=text,
                bbox=bbox,
                obj_type=trace_type_from_obj(item),
                bbox_source="content_list_0_1000" if bbox else "",
                block_id=f"content-{i:06d}",
            )
        return rows

    def walk(obj, path_key: str, page_idx=None, block_id: str = "", line_id: str = "") -> None:
        if isinstance(obj, dict):
            current_page = trace_page_idx_from_obj(obj, page_idx)
            obj_type = trace_type_from_obj(obj)
            bbox = trace_bbox_from_obj(obj)
            text = extract_text_from_json_value(obj)
            local_kind = "json_node"
            if "spans" in obj or "lines" in obj:
                local_kind = "block"
            if bbox is not None or text:
                append_source_record(
                    rows,
                    source_file=json_file,
                    role=role,
                    path_key=path_key,
                    record_kind=local_kind,
                    page_idx=current_page,
                    text=text,
                    bbox=bbox,
                    obj_type=obj_type,
                    bbox_source=role,
                    block_id=block_id or path_key,
                )
            for key in ["blocks", "para_blocks", "discarded_blocks"]:
                children = obj.get(key)
                if isinstance(children, list):
                    for i, child in enumerate(children):
                        walk(child, f"{path_key}.{key}[{i}]", current_page, block_id=f"{current_page}-{i}" if current_page is not None else f"b{i}")
            lines = obj.get("lines")
            if isinstance(lines, list):
                for i, line in enumerate(lines):
                    lid = f"{block_id or path_key}-l{i}"
                    walk(line, f"{path_key}.lines[{i}]", current_page, block_id=block_id or path_key, line_id=lid)
            spans = obj.get("spans")
            if isinstance(spans, list):
                for i, span in enumerate(spans):
                    if isinstance(span, dict):
                        span_text = extract_text_from_json_value(span)
                        span_bbox = trace_bbox_from_obj(span) or bbox
                        append_source_record(
                            rows,
                            source_file=json_file,
                            role=role,
                            path_key=f"{path_key}.spans[{i}]",
                            record_kind="span",
                            page_idx=trace_page_idx_from_obj(span, current_page),
                            text=span_text,
                            bbox=span_bbox,
                            obj_type=trace_type_from_obj(span) or obj_type,
                            bbox_source=role,
                            block_id=block_id or path_key,
                            line_id=line_id,
                            span_id=f"{line_id or block_id or path_key}-s{i}",
                        )
            for key, value in obj.items():
                if key in {"blocks", "para_blocks", "discarded_blocks", "lines", "spans"}:
                    continue
                if isinstance(value, (dict, list)):
                    walk(value, f"{path_key}.{key}", current_page, block_id=block_id, line_id=line_id)
        elif isinstance(obj, list):
            for i, item in enumerate(obj):
                walk(item, f"{path_key}[{i}]", page_idx, block_id=block_id, line_id=line_id)
    walk(data, role)
    # Drop near-duplicate broad parent records when same file/path generated too much repeated text.
    seen = set()
    unique: list[dict] = []
    for row in rows:
        key = (row.get("source_file_path"), row.get("record_kind"), row.get("page_idx"), json.dumps(row.get("bbox"), sort_keys=True, ensure_ascii=False), row.get("norm_text")[:160])
        if key in seen:
            continue
        seen.add(key)
        unique.append(row)
    return unique


def build_source_blocks(return_dir: Path) -> list[dict]:
    json_files = sorted([p for p in return_dir.rglob("*.json") if p.is_file() and not p.name.startswith("_")], key=lambda p: natural_key(str(p)))
    rows: list[dict] = []
    for json_file in json_files:
        rows.extend(build_source_blocks_from_json(json_file))
    rows.sort(key=lambda r: (str(r.get("page_idx", "")), natural_key(str(r.get("source_file_path", ""))), str(r.get("path", ""))))
    return rows


def markdown_segments(md_path: Path) -> list[dict]:
    lines = read_text_safely(md_path).splitlines()
    rows: list[dict] = []
    for i, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped:
            continue
        rows.append({
            "segment_id": f"md-line-{i:06d}",
            "line_start": i,
            "line_end": i,
            "markdown_text": stripped,
            "norm_text": normalized_trace_text(stripped),
            "kind": "line",
        })
    paragraphs: list[str] = []
    start_line = 0
    for i, line in enumerate(lines + [""], start=1):
        if line.strip():
            if not paragraphs:
                start_line = i
            paragraphs.append(line.strip())
            continue
        if paragraphs:
            text = " ".join(paragraphs)
            if len(normalized_trace_text(text)) >= 30:
                rows.append({
                    "segment_id": f"md-para-{start_line:06d}-{i-1:06d}",
                    "line_start": start_line,
                    "line_end": i - 1,
                    "markdown_text": text,
                    "norm_text": normalized_trace_text(text),
                    "kind": "paragraph",
                })
            paragraphs = []
    return rows


def source_token_index(source_rows: list[dict]) -> dict[str, list[int]]:
    index: dict[str, list[int]] = {}
    for i, row in enumerate(source_rows):
        for token in trace_tokens(str(row.get("text", ""))):
            index.setdefault(token, []).append(i)
    return index


def fuzzy_match_segment(segment: dict, source_rows: list[dict], token_index: dict[str, list[int]]) -> tuple[dict | None, float, str]:
    seg_norm = str(segment.get("norm_text", ""))
    if not seg_norm or not source_rows:
        return None, 0.0, "empty"
    seg_tokens = trace_tokens(seg_norm)
    candidate_ids: set[int] = set()
    for token in list(seg_tokens)[:80]:
        candidate_ids.update(token_index.get(token, []))
    if not candidate_ids:
        candidate_ids = set(range(min(500, len(source_rows))))
    best_row = None
    best_score = 0.0
    best_method = "no_match"
    for idx in candidate_ids:
        row = source_rows[idx]
        src_norm = str(row.get("norm_text", ""))
        if not src_norm:
            continue
        if seg_norm == src_norm:
            return row, 1.0, "exact"
        if len(seg_norm) >= 20 and seg_norm in src_norm:
            score = min(0.99, 0.85 + len(seg_norm) / max(len(src_norm), 1) * 0.15)
            method = "markdown_substring_of_source"
        elif len(src_norm) >= 20 and src_norm in seg_norm:
            score = min(0.98, 0.80 + len(src_norm) / max(len(seg_norm), 1) * 0.15)
            method = "source_substring_of_markdown"
        else:
            ratio = difflib.SequenceMatcher(None, seg_norm, src_norm).ratio()
            src_tokens = trace_tokens(src_norm)
            jaccard = len(seg_tokens & src_tokens) / max(1, len(seg_tokens | src_tokens))
            score = (0.72 * ratio) + (0.28 * jaccard)
            method = "fuzzy"
        if score > best_score:
            best_row = row
            best_score = float(score)
            best_method = method
    return best_row, best_score, best_method


def bbox_to_pdf_rect(page, bbox, bbox_source: str = "", margin: float = 6.0):
    try:
        nums = [float(x) for x in bbox]
        if len(nums) < 4:
            return None, "invalid_bbox"
        x0, y0, x1, y1 = nums[:4]
        rect = page.rect
        source = str(bbox_source or "")
        max_coord = max(abs(x0), abs(y0), abs(x1), abs(y1))
        if "0_1000" in source or (max_coord <= 1000 and (x1 > rect.width * 1.25 or y1 > rect.height * 1.25)):
            x0, x1 = x0 / 1000.0 * rect.width, x1 / 1000.0 * rect.width
            y0, y1 = y0 / 1000.0 * rect.height, y1 / 1000.0 * rect.height
            transform = "scaled_0_1000"
        else:
            transform = "raw_pdf_units"
        x0, x1 = min(x0, x1), max(x0, x1)
        y0, y1 = min(y0, y1), max(y0, y1)
        x0 = max(0, x0 - margin)
        y0 = max(0, y0 - margin)
        x1 = min(rect.width, x1 + margin)
        y1 = min(rect.height, y1 + margin)
        if x1 <= x0 or y1 <= y0:
            return None, "empty_rect"
        pymupdf = import_pymupdf()
        return pymupdf.Rect(x0, y0, x1, y1), transform
    except Exception as e:
        return None, f"bbox_error:{repr(e)}"


def pdf_text_for_mapping(pdf_path: Path | None, mapping: dict) -> tuple[str, str]:
    if not pdf_path or not pdf_path.exists():
        return "", "no_pdf"
    bbox = mapping.get("bbox")
    page_idx = mapping.get("page_idx")
    if bbox is None or bbox == "" or page_idx in {"", None}:
        return "", "no_bbox"
    try:
        pymupdf = import_pymupdf()
        doc = pymupdf.open(str(pdf_path))
        page_no = int(float(str(page_idx)))
        if page_no < 0 or page_no >= len(doc):
            return "", "page_out_of_range"
        page = doc[page_no]
        rect, transform = bbox_to_pdf_rect(page, bbox, str(mapping.get("bbox_source", "")))
        if rect is None:
            return "", transform
        text = page.get_textbox(rect).strip()
        doc.close()
        return re.sub(r"\s+", " ", text), transform
    except Exception as e:
        return "", f"pdf_text_error:{repr(e)}"


def render_crop_for_mapping(project: Path, pdf_path: Path | None, mapping: dict, crop_dir: Path, max_dim: int = 1600) -> tuple[str, str]:
    if not pdf_path or not pdf_path.exists():
        return "", "no_pdf"
    bbox = mapping.get("bbox")
    page_idx = mapping.get("page_idx")
    if bbox is None or bbox == "" or page_idx in {"", None}:
        return "", "no_bbox"
    try:
        pymupdf = import_pymupdf()
        doc = pymupdf.open(str(pdf_path))
        page_no = int(float(str(page_idx)))
        if page_no < 0 or page_no >= len(doc):
            return "", "page_out_of_range"
        page = doc[page_no]
        rect, transform = bbox_to_pdf_rect(page, bbox, str(mapping.get("bbox_source", "")), margin=12.0)
        if rect is None:
            return "", transform
        zoom = min(3.0, max(1.25, max_dim / max(rect.width, rect.height, 1)))
        mat = pymupdf.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat, clip=rect, alpha=False)
        crop_dir.mkdir(parents=True, exist_ok=True)
        out = crop_dir / f"page_{page_no + 1:04d}_{str(mapping.get('matched_source_id','src'))[:12]}_{mapping.get('markdown_line_start','')}.png"
        pix.save(str(out))
        doc.close()
        return rel_to_project(project, out), transform
    except Exception as e:
        return "", f"crop_error:{repr(e)}"


def anomaly_reasons_for_mapping(mapping: dict, threshold: float) -> list[str]:
    reasons: list[str] = []
    text = str(mapping.get("markdown_text", ""))
    if "\ufffd" in text:
        reasons.append("replacement_character")
    if "??" in text:
        reasons.append("suspicious_question_tokens")
    try:
        score = float(mapping.get("match_confidence", 0) or 0)
    except Exception:
        score = 0.0
    if score <= 0:
        reasons.append("unmapped_markdown")
    elif score < threshold:
        reasons.append("low_match_confidence")
    pdf_text = str(mapping.get("pdf_text_from_bbox", ""))
    if pdf_text:
        md_norm = normalized_trace_text(text)
        pdf_norm = normalized_trace_text(pdf_text)
        if md_norm and pdf_norm:
            ratio = difflib.SequenceMatcher(None, md_norm, pdf_norm).ratio()
            mapping["pdf_text_similarity"] = round(ratio, 4)
            if ratio < 0.62 and len(md_norm) >= 20 and len(pdf_norm) >= 20:
                reasons.append("pdf_text_layer_differs")
    return reasons


def build_markdown_map(md_path: Path, source_rows: list[dict], *, threshold: float = 0.55) -> list[dict]:
    segments = [s for s in markdown_segments(md_path) if s.get("kind") == "line"]
    token_idx = source_token_index(source_rows)
    rows: list[dict] = []
    for segment in segments:
        match, score, method = fuzzy_match_segment(segment, source_rows, token_idx)
        row = {
            "segment_id": segment["segment_id"],
            "markdown_line_start": segment["line_start"],
            "markdown_line_end": segment["line_end"],
            "markdown_text": segment["markdown_text"],
            "matched_source_id": match.get("source_id", "") if match else "",
            "match_confidence": round(score, 4),
            "match_method": method if score >= threshold else "unmatched_or_low_confidence",
            "page_idx": match.get("page_idx", "") if match and score >= threshold else "",
            "block_id": match.get("block_id", "") if match and score >= threshold else "",
            "line_id": match.get("line_id", "") if match and score >= threshold else "",
            "span_id": match.get("span_id", "") if match and score >= threshold else "",
            "bbox": match.get("bbox", "") if match and score >= threshold else "",
            "bbox_source": match.get("bbox_source", "") if match and score >= threshold else "",
            "source_file": match.get("source_file", "") if match and score >= threshold else "",
            "source_file_path": match.get("source_file_path", "") if match and score >= threshold else "",
            "source_text": match.get("text", "") if match and score >= threshold else "",
        }
        rows.append(row)
    return rows


def page_summary_rows(source_rows: list[dict], mappings: list[dict], anomalies: list[dict]) -> list[dict]:
    pages: dict[str, dict] = {}
    for row in source_rows:
        page = str(row.get("page_idx", "unknown"))
        item = pages.setdefault(page, {
            "page_idx": page,
            "source_records": 0,
            "blocks": 0,
            "lines": 0,
            "spans": 0,
            "images": 0,
            "tables": 0,
            "equations": 0,
            "discarded_or_header_footer": 0,
            "mapped_markdown_lines": 0,
            "anomalies": 0,
        })
        item["source_records"] += 1
        kind = str(row.get("record_kind", "")).lower()
        typ = str(row.get("type", "")).lower()
        if kind == "span":
            item["spans"] += 1
        elif "line" in kind:
            item["lines"] += 1
        else:
            item["blocks"] += 1
        if "image" in typ:
            item["images"] += 1
        if "table" in typ:
            item["tables"] += 1
        if "equation" in typ or "formula" in typ:
            item["equations"] += 1
        if any(x in typ for x in ["discard", "header", "footer"]):
            item["discarded_or_header_footer"] += 1
    for row in mappings:
        page = str(row.get("page_idx", "unknown") or "unknown")
        pages.setdefault(page, {
            "page_idx": page,
            "source_records": 0,
            "blocks": 0,
            "lines": 0,
            "spans": 0,
            "images": 0,
            "tables": 0,
            "equations": 0,
            "discarded_or_header_footer": 0,
            "mapped_markdown_lines": 0,
            "anomalies": 0,
        })["mapped_markdown_lines"] += 1
    for row in anomalies:
        page = str(row.get("page_idx", "unknown") or "unknown")
        pages.setdefault(page, {
            "page_idx": page,
            "source_records": 0,
            "blocks": 0,
            "lines": 0,
            "spans": 0,
            "images": 0,
            "tables": 0,
            "equations": 0,
            "discarded_or_header_footer": 0,
            "mapped_markdown_lines": 0,
            "anomalies": 0,
        })["anomalies"] += 1
    def key(item):
        try:
            return (0, int(item[0]))
        except Exception:
            return (1, item[0])
    return [pages[k] for k in sorted(pages.keys(), key=lambda x: key((x, pages[x])))]


def write_anomalies_markdown(path: Path, anomalies: list[dict], data_id: str) -> None:
    lines = [f"# MinerU provenance anomalies: {data_id}", "", f"Items flagged: {len(anomalies)}", ""]
    if not anomalies:
        lines.append("No anomalies found by the current rules.")
    else:
        lines.append("| line | page | reasons | confidence | text | crop |")
        lines.append("|---:|---:|---|---:|---|---|")
        for row in anomalies[:500]:
            text = str(row.get("markdown_text", "")).replace("|", "\\|")[:160]
            reasons = ", ".join(row.get("review_reason", [])) if isinstance(row.get("review_reason"), list) else str(row.get("review_reason", ""))
            crop = row.get("crop_image", "")
            crop_cell = f"[crop]({crop})" if crop else ""
            lines.append(f"| {row.get('markdown_line', '')} | {row.get('page_idx', '')} | {reasons} | {row.get('match_confidence', '')} | {text} | {crop_cell} |")
    write_text_safely(path, "\n".join(lines) + "\n")


def write_debug_markdown(md_path: Path, mappings: list[dict], out_path: Path) -> None:
    by_line = {int(r.get("markdown_line_start")): r for r in mappings if str(r.get("markdown_line_start", "")).strip().isdigit()}
    out_lines: list[str] = []
    for i, line in enumerate(read_text_safely(md_path).splitlines(), start=1):
        r = by_line.get(i)
        if r and r.get("matched_source_id"):
            comment = (
                f"<!-- source: page={r.get('page_idx','')} block={r.get('block_id','')} "
                f"line={r.get('line_id','')} span={r.get('span_id','')} "
                f"bbox={r.get('bbox','')} source_file={r.get('source_file','')} "
                f"confidence={r.get('match_confidence','')} -->"
            )
            out_lines.append(comment)
        out_lines.append(line)
    write_text_safely(out_path, "\n".join(out_lines) + "\n")


def evidence_role_paths(return_dir: Path) -> dict[str, list[Path]]:
    files = [p for p in return_dir.rglob("*") if p.is_file()]
    roles: dict[str, list[Path]] = {
        "markdown": [],
        "images": [],
        "pdf": [],
        "json": [],
        "middle_json": [],
        "content_list_json": [],
        "content_list_v2_json": [],
        "model_json": [],
        "layout_json": [],
        "block_list_json": [],
        "layout_pdf": [],
        "span_pdf": [],
        "origin_html": [],
    }
    for path in files:
        name = path.name.lower()
        suffix = path.suffix.lower()
        if suffix == ".md":
            roles["markdown"].append(path)
        if suffix in IMAGE_EXTS:
            roles["images"].append(path)
        if suffix == ".pdf":
            roles["pdf"].append(path)
            if "layout" in name:
                roles["layout_pdf"].append(path)
            if "span" in name:
                roles["span_pdf"].append(path)
        if suffix == ".json" and not name.startswith("_"):
            roles["json"].append(path)
            if "middle" in name:
                roles["middle_json"].append(path)
            if "content_list_v2" in name:
                roles["content_list_v2_json"].append(path)
            elif "content_list" in name:
                roles["content_list_json"].append(path)
            if "model" in name:
                roles["model_json"].append(path)
            if "layout" in name:
                roles["layout_json"].append(path)
            if "block_list" in name or "blocklist" in name:
                roles["block_list_json"].append(path)
        if suffix in {".html", ".htm"} and ("origin" in name or "source" in name):
            roles["origin_html"].append(path)
    for key in roles:
        roles[key] = sorted(set(roles[key]), key=lambda p: natural_key(str(p)))
    return roles


def rel_join(project: Path, paths: list[Path], limit: int = 20) -> str:
    return "; ".join(rel_to_project(project, p) for p in paths[:limit])


def evidence_strength_from_roles(roles: dict[str, list[Path]], md_path: Path | None, pdf_path: Path | None) -> str:
    has_json = bool(roles.get("json"))
    has_structured = any(bool(roles.get(key)) for key in ["middle_json", "content_list_json", "content_list_v2_json", "model_json", "layout_json", "block_list_json"])
    has_pdf = bool(pdf_path) or bool(roles.get("pdf"))
    if md_path and has_structured and has_pdf:
        return "markdown_json_pdf"
    if md_path and has_structured:
        return "markdown_json"
    if md_path and has_json:
        return "markdown_generic_json"
    if md_path:
        return "markdown_only"
    return "insufficient"


def evidence_availability_row(project: Path, data_id: str, return_dir: Path, md_path: Path | None = None, pdf_path: Path | None = None) -> dict:
    roles = evidence_role_paths(return_dir)
    non_debug_pdf = [p for p in roles["pdf"] if p not in set(roles["layout_pdf"]) and p not in set(roles["span_pdf"])]
    source_pdf = pdf_path or (non_debug_pdf[0] if non_debug_pdf else None)
    notes: list[str] = []
    if not md_path:
        notes.append("no_markdown")
    if not roles["json"]:
        notes.append("no_json_evidence")
    if not source_pdf:
        notes.append("no_source_pdf")
    if roles["json"] and not any(roles[key] for key in ["middle_json", "content_list_json", "content_list_v2_json", "model_json", "layout_json", "block_list_json"]):
        notes.append("json_present_but_unrecognised_role")
    row = {
        "data_id": data_id,
        "return_dir": rel_to_project(project, return_dir) if path_is_inside(return_dir, project) else str(return_dir),
        "full_md": rel_to_project(project, md_path) if md_path and path_is_inside(md_path, project) else (str(md_path) if md_path else ""),
        "markdown_files": len(roles["markdown"]),
        "image_files": len(roles["images"]),
        "pdf_files": len(roles["pdf"]),
        "json_files": len(roles["json"]),
        "has_markdown": "yes" if md_path or roles["markdown"] else "no",
        "has_images": "yes" if roles["images"] else "no",
        "has_source_pdf": "yes" if source_pdf else "no",
        "has_json": "yes" if roles["json"] else "no",
        "has_middle_json": "yes" if roles["middle_json"] else "no",
        "has_content_list_json": "yes" if roles["content_list_json"] else "no",
        "has_content_list_v2_json": "yes" if roles["content_list_v2_json"] else "no",
        "has_model_json": "yes" if roles["model_json"] else "no",
        "has_layout_json": "yes" if roles["layout_json"] else "no",
        "has_block_list_json": "yes" if roles["block_list_json"] else "no",
        "has_layout_pdf": "yes" if roles["layout_pdf"] else "no",
        "has_span_pdf": "yes" if roles["span_pdf"] else "no",
        "has_origin_html": "yes" if roles["origin_html"] else "no",
        "middle_json_files": rel_join(project, roles["middle_json"]),
        "content_list_json_files": rel_join(project, roles["content_list_json"]),
        "content_list_v2_json_files": rel_join(project, roles["content_list_v2_json"]),
        "model_json_files": rel_join(project, roles["model_json"]),
        "layout_json_files": rel_join(project, roles["layout_json"]),
        "block_list_json_files": rel_join(project, roles["block_list_json"]),
        "layout_pdf_files": rel_join(project, roles["layout_pdf"]),
        "span_pdf_files": rel_join(project, roles["span_pdf"]),
        "origin_html_files": rel_join(project, roles["origin_html"]),
        "evidence_strength": evidence_strength_from_roles(roles, md_path, source_pdf),
        "notes": "; ".join(notes),
    }
    return row


def write_evidence_availability(project: Path, out_dir: Path, row: dict) -> None:
    write_json_safely(out_dir / "evidence_availability.json", row)
    write_csv(out_dir / "evidence_availability.csv", [row], EVIDENCE_AVAILABILITY_FIELDS)



def trace_one_mineru_return(project: Path, input_path: Path, out_root: Path, args) -> dict:
    prepared = trace_prepare_input(project, input_path, out_root, overwrite=bool(getattr(args, "overwrite", False)))
    md_path = trace_find_full_md(prepared)
    if md_path is None:
        raise SystemExit(f"No full.md/Markdown found under: {prepared}")
    return_dir = md_path.parent
    data_id = trace_data_id_from_folder(return_dir)
    out_dir = out_root / data_id
    out_dir.mkdir(parents=True, exist_ok=True)

    pdf_path = trace_find_pdf(project, return_dir, getattr(args, "pdf", None))
    availability = evidence_availability_row(project, data_id, return_dir, md_path, pdf_path)
    write_evidence_availability(project, out_dir, availability)

    source_rows = build_source_blocks(return_dir)
    mappings = build_markdown_map(md_path, source_rows, threshold=float(getattr(args, "match_threshold", 0.55)))

    anomalies: list[dict] = []
    max_crops = int(getattr(args, "max_crops", 80) or 80)
    crop_count = 0
    for mapping in mappings:
        if bool(getattr(args, "pdf_text", False)) and mapping.get("bbox"):
            pdf_text, transform = pdf_text_for_mapping(pdf_path, mapping)
            mapping["pdf_text_from_bbox"] = pdf_text
            mapping["bbox_transform"] = transform
        reasons = anomaly_reasons_for_mapping(mapping, float(getattr(args, "match_threshold", 0.55)))
        if reasons:
            anomaly = {
                "markdown_line": mapping.get("markdown_line_start", ""),
                "markdown_text": mapping.get("markdown_text", ""),
                "matched_source": {
                    "page_idx": mapping.get("page_idx", ""),
                    "block_id": mapping.get("block_id", ""),
                    "line_id": mapping.get("line_id", ""),
                    "span_ids": [mapping.get("span_id", "")] if mapping.get("span_id") else [],
                    "bbox": mapping.get("bbox", ""),
                    "source_file": mapping.get("source_file", ""),
                    "source_id": mapping.get("matched_source_id", ""),
                },
                "page_idx": mapping.get("page_idx", ""),
                "bbox": mapping.get("bbox", ""),
                "match_confidence": mapping.get("match_confidence", ""),
                "pdf_text_from_bbox": mapping.get("pdf_text_from_bbox", ""),
                "review_reason": reasons,
                "crop_image": "",
            }
            if bool(getattr(args, "render_crops", False)) and crop_count < max_crops and mapping.get("bbox"):
                crop, crop_note = render_crop_for_mapping(project, pdf_path, mapping, out_dir / "crops")
                anomaly["crop_image"] = crop
                anomaly["crop_status"] = crop_note
                crop_count += 1
            anomalies.append(anomaly)

    source_unmapped_limit = int(getattr(args, "source_unmapped_limit", 200) or 200)
    mapped_sources = {str(r.get("matched_source_id", "")) for r in mappings if r.get("matched_source_id")}
    source_unmapped = 0
    for row in source_rows:
        text = str(row.get("text", ""))
        if len(normalized_trace_text(text)) < 40:
            continue
        if str(row.get("source_id", "")) in mapped_sources:
            continue
        typ = str(row.get("type", "")).lower()
        if any(x in typ for x in ["discard", "header", "footer"]) or source_unmapped < source_unmapped_limit:
            anomalies.append({
                "markdown_line": "",
                "markdown_text": "",
                "matched_source": {
                    "page_idx": row.get("page_idx", ""),
                    "block_id": row.get("block_id", ""),
                    "line_id": row.get("line_id", ""),
                    "span_ids": [row.get("span_id", "")] if row.get("span_id") else [],
                    "bbox": row.get("bbox", ""),
                    "source_file": row.get("source_file", ""),
                    "source_id": row.get("source_id", ""),
                },
                "page_idx": row.get("page_idx", ""),
                "bbox": row.get("bbox", ""),
                "match_confidence": "",
                "pdf_text_from_bbox": "",
                "review_reason": ["source_text_not_mapped_to_markdown"],
                "source_text": text[:300],
                "crop_image": "",
            })
            source_unmapped += 1

    write_jsonl(out_dir / "source_blocks.jsonl", source_rows)
    write_jsonl(out_dir / "markdown_map.jsonl", mappings)
    write_jsonl(out_dir / "anomalies.jsonl", anomalies)
    write_jsonl(out_dir / "page_summary.jsonl", page_summary_rows(source_rows, mappings, anomalies))
    write_anomalies_markdown(out_dir / "anomalies.md", anomalies, data_id)
    write_debug_markdown(md_path, mappings, out_dir / "full.debug.md")

    summary = {
        "data_id": data_id,
        "input_path": str(input_path),
        "return_dir": str(return_dir),
        "markdown": str(md_path),
        "pdf": str(pdf_path or ""),
        "source_blocks": len(source_rows),
        "markdown_mappings": len(mappings),
        "anomalies": len(anomalies),
        "evidence_strength": availability.get("evidence_strength", ""),
        "has_json": availability.get("has_json", ""),
        "has_source_pdf": availability.get("has_source_pdf", ""),
        "has_images": availability.get("has_images", ""),
        "out_dir": str(out_dir),
        "evidence_availability": availability,
    }
    write_jsonl(out_root / "trace_summary.jsonl", [summary])
    return summary


def command_trace_mineru_evidence(args) -> None:
    project = project_path_from_args(args)
    out_root = project / getattr(args, "out_dir", "07_reports/provenance")
    inputs = trace_discover_input_paths(
        project,
        input_arg=str(getattr(args, "input", "") or ""),
        chunk=str(getattr(args, "chunk", "") or ""),
        include_client=bool(getattr(args, "include_client", False)),
        include_api=not bool(getattr(args, "client_only", False)),
    )
    summaries: list[dict] = []
    for input_path in inputs:
        try:
            summaries.append(trace_one_mineru_return(project, input_path, out_root, args))
        except SystemExit:
            raise
        except Exception as e:
            summaries.append({"input_path": str(input_path), "status": "error", "error": repr(e)})
    write_jsonl(out_root / "trace_summary.jsonl", summaries)
    availability_rows = [item.get("evidence_availability") for item in summaries if isinstance(item.get("evidence_availability"), dict)]
    if availability_rows:
        write_csv(out_root / "evidence_availability.csv", availability_rows, EVIDENCE_AVAILABILITY_FIELDS)
    print(f"Traced MinerU return(s): {len(summaries)}")
    print(f"Summary: {out_root / 'trace_summary.jsonl'}")
    for item in summaries:
        if item.get("out_dir"):
            print(f"- {item.get('data_id')}: {item.get('out_dir')}")




# -----------------------------------------------------------------------------
# Parser
# -----------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Phase 2 book-to-MinerU pipeline manager.")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="Create a new book conversion project folder.")
    p.add_argument("--project", required=True, help="Project folder to create/use.")
    p.add_argument("--pdf", default=None, help="Source PDF to copy into 00_source_pdf.")
    p.add_argument("--book-id", default=None, help="Short stable book ID, e.g. shum_mtp.")
    p.add_argument("--project-id", default="", help="Global project ID, e.g. b001. Defaults to book-id.")
    p.add_argument("--short-name", default="", help="Short machine-safe project/book name.")
    p.add_argument("--display-title", default="", help="Human-readable title stored in the manifest, not used as a path.")
    p.add_argument("--workspace", default="", help="Optional workspace root. If supplied, projects.csv is updated.")
    p.add_argument("--overwrite", action="store_true", help="Overwrite generated setup files if present.")
    p.set_defaults(func=command_init)

    p = sub.add_parser("inspect", help="Inspect PDF, extract outline/TOC/chapter candidates, and create chapter_plan.csv.")
    p.add_argument("--project", default=".")
    p.add_argument("--pdf", default=None)
    p.add_argument("--first-pages", type=int, default=30, help="How many first pages to scan for printed TOC text.")
    p.add_argument("--toc-score-threshold", type=int, default=5)
    p.add_argument("--render-review-pages", action="store_true", help="Render TOC/chapter-start page previews into 05_review/page_previews.")
    p.add_argument("--overwrite-chapter-plan", action="store_true", help="Overwrite existing 01_plan/chapter_plan.csv.")
    p.set_defaults(func=command_inspect)

    p = sub.add_parser("make-upload-queue", help="Split selected chapter_plan.csv units into uploadable PDF chunks and batch folders.")
    p.add_argument("--project", default=".")
    p.add_argument("--pdf", default=None)
    p.add_argument("--quality-default", default="moderate")
    p.add_argument("--noisy-pages", type=int, default=None)
    p.add_argument("--moderate-pages", type=int, default=None)
    p.add_argument("--pristine-pages", type=int, default=None)
    p.add_argument("--batch-size", type=int, default=None)
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(func=command_make_upload_queue)

    p = sub.add_parser("normalize-client", help="Normalize MinerU client/UI folders containing full.md.")
    p.add_argument("--project", default=".")
    p.add_argument("--in-dir", default="03_return_inbox/client")
    p.add_argument("--out-dir", default="04_normalized_mineru")
    p.add_argument("--reports-dir", default="07_reports")
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--artifact-aspect-ratio", type=float, default=8.0, help="Flag compact-step artifact candidates with aspect ratio >= N or <= 1/N.")
    p.add_argument("--artifact-max-bytes", type=int, default=4096, help="Flag compact-step artifact candidates at or below this byte size.")
    p.add_argument("--operation", choices=["copy-delete", "rename"], default="copy-delete", help="How compact-client-images runs before normalization. copy-delete is safer on Windows long paths; rename is faster on short paths.")
    p.add_argument("--compact-scope", choices=["referenced", "all"], default="referenced", help="Compact only Markdown-referenced images, or every image in the MinerU images folder.")
    p.add_argument("--keep-original-images", action="store_true", help="After copy-delete compaction, keep old long MinerU image files beside short files.")
    p.add_argument("--copy-original-return", action="store_true", help="Copy the bulky original_return snapshot into 04_normalized_mineru. Off by default for speed.")
    p.add_argument("--no-compact-in-place", action="store_true", help="Skip compact-client-images before normalization.")
    p.set_defaults(func=command_normalize_client)

    p = sub.add_parser("compact-client-images", help="Compact MinerU client images in-place and rewrite full.md/JSON references.")
    p.add_argument("--project", default=".")
    p.add_argument("--in-dir", default="03_return_inbox/client")
    p.add_argument("--artifact-aspect-ratio", type=float, default=8.0)
    p.add_argument("--artifact-max-bytes", type=int, default=4096)
    p.add_argument("--operation", choices=["copy-delete", "rename"], default="copy-delete")
    p.add_argument("--compact-scope", choices=["referenced", "all"], default="referenced")
    p.add_argument("--keep-original-images", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=command_compact_client_images)

    p = sub.add_parser("cleanup-client-returns", help="Dry-run/apply cleanup for client inbox evidence and images not referenced by full.md.")
    p.add_argument("--project", default=".")
    p.add_argument("--in-dir", default="03_return_inbox/client")
    p.add_argument("--reports-dir", default="07_reports")
    p.add_argument("--apply", action="store_true", help="Actually delete candidate files. Default is dry-run audit only.")
    p.add_argument("--remove-pdf-json", action="store_true", help="Also target client-return .pdf/.json evidence files. Default preserves them.")
    p.add_argument("--keep-pdf-json", action="store_true", help="Compatibility alias: preserve client-return .pdf/.json evidence files.")
    p.add_argument("--keep-unreferenced-images", action="store_true", help="Do not target images that full.md does not reference.")
    p.set_defaults(func=command_cleanup_client_returns)

    p = sub.add_parser("audit-storage", help="Write storage size summary and dry-run client-return cleanup report.")
    p.add_argument("--project", default=".")
    p.add_argument("--client-in-dir", default="03_return_inbox/client")
    p.set_defaults(func=command_audit_storage)

    p = sub.add_parser("storage-layout-init", help="Create/reset 01_plan/project_storage_layout.json.")
    p.add_argument("--project", default=".")
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(func=command_storage_layout_init)

    p = sub.add_parser("storage-layout-status", help="Report resolved project storage role paths.")
    p.add_argument("--project", default=".")
    p.set_defaults(func=command_storage_layout_status)

    p = sub.add_parser("audit-evidence-storage", help="Audit old evidence duplicates, JSON backups, and extracted source trees.")
    p.add_argument("--project", default=".")
    p.add_argument("--verbose-file-log", action="store_true", help="Write compressed per-item debug log. Default reports are grouped.")
    p.set_defaults(func=command_audit_evidence_storage)

    p = sub.add_parser("adopt-evidence-layout", help="Plan/apply adoption of old evidence folders into the active evidence layout.")
    p.add_argument("--project", default=".")
    p.add_argument("--apply", action="store_true", help="Copy evidence files, write manifests, and create source checkpoint ZIPs when needed. Default writes a grouped dry-run plan.")
    p.add_argument("--no-create-source-zip", action="store_true", help="Do not synthesize evidence/original_return.zip from folder-style client/original_return sources.")
    p.add_argument("--verbose-file-log", action="store_true", help="Write compressed per-file operation log. Default suppresses per-file movement rows.")
    p.set_defaults(func=command_adopt_evidence_layout)

    p = sub.add_parser("cleanup-evidence-duplicates", help="Dry-run/apply cleanup of safe duplicate evidence backups.")
    p.add_argument("--project", default=".")
    p.add_argument("--apply", action="store_true", help="Actually delete safe duplicate files/dirs. Default is dry-run.")
    p.add_argument("--include-extracted", action="store_true", help="Also target API extracted source dirs when original_return.zip is available.")
    p.add_argument("--include-old-original-return", action="store_true", help="Also target old 04_normalized_mineru/<chunk>/original_return dirs after active evidence adoption/checkpointing.")
    p.add_argument("--include-client-return-source", action="store_true", help="Also target 03_return_inbox/client full-return source folders after active evidence adoption/checkpointing.")
    p.add_argument("--verbose-file-log", action="store_true", help="Write compressed per-target debug log. Default reports are grouped.")
    p.set_defaults(func=command_cleanup_evidence_duplicates)

    p = sub.add_parser("audit-derived-reports", help="Audit stale legacy derived CSV reports whose paths no longer match the active evidence layout.")
    p.add_argument("--project", default=".")
    p.set_defaults(func=command_audit_derived_reports)

    p = sub.add_parser("archive-stale-reports", help="Dry-run/apply archiving of stale legacy derived reports after migration/regeneration.")
    p.add_argument("--project", default=".")
    p.add_argument("--apply", action="store_true", help="Move stale derived reports into 07_reports/_archived_derived_reports/<timestamp>.")
    p.set_defaults(func=command_archive_stale_reports)

    p = sub.add_parser("mineru-api-submit", help="Submit upload queue PDFs through the MinerU standard API signed-upload flow.")
    p.add_argument("--project", default=".")
    p.add_argument("--token-env", default="MINERU_API_TOKEN", help="Environment variable name containing the token, not the token itself.")
    p.add_argument("--token-value", default="", help="One-off runtime token value. Not written to project files, but may appear in shell history.")
    p.add_argument("--token-file", default="", help="Path to a local file containing the token. Not copied into the project.")
    p.add_argument("--token-label", default="", help="Non-secret label for local usage tracking, e.g. mineru_tok_july.")
    p.add_argument("--token-page-limit", type=int, default=1000, help="Local tracking reminder only; MinerU dashboard is authoritative.")
    p.add_argument("--token-expires-on", default="", help="Optional YYYY-MM-DD reminder for token expiry.")
    p.add_argument("--model-version", choices=["pipeline", "vlm", "MinerU-HTML"], default="vlm")
    p.add_argument("--language", default="", help="Optional MinerU language parameter, e.g. ch or en.")
    p.add_argument("--is-ocr", choices=["auto", "true", "false", "yes", "no", "1", "0"], default="auto")
    p.add_argument("--enable-formula", choices=["auto", "true", "false", "yes", "no", "1", "0"], default="auto")
    p.add_argument("--enable-table", choices=["auto", "true", "false", "yes", "no", "1", "0"], default="auto")
    p.add_argument("--extra-formats", default="", help="Comma-separated extra exports: docx, html, latex.")
    p.add_argument("--max-files", type=int, default=50, help="Max files per MinerU API signed-upload request. MinerU local upload batch request limit is 50 files.")
    p.add_argument("--token-page-budget", type=int, default=0, help="Only submit chunks whose total page count fits this current token budget; 0 means no cap.")
    p.add_argument("--target-pages-per-api-batch", type=int, default=200, help="Target total pages per API request batch; separate from per-PDF chunk size.")
    p.add_argument("--max-pages-per-api-batch", type=int, default=240, help="Soft safety cap for total pages in one API request batch.")
    p.add_argument("--limit", type=int, default=0, help="Optional local limit for trial runs.")
    p.add_argument("--start-index", default="", help="Optional upload_index start, e.g. 1 or 001.")
    p.add_argument("--end-index", default="", help="Optional upload_index end.")
    p.add_argument("--only-missing", action="store_true", help="Skip rows already marked done/normalized.")
    p.add_argument("--retry-failed", action="store_true", help="Submit only rows whose previous API/process state failed.")
    p.add_argument("--chunks", default="", help="Comma/semicolon/newline list of chunk_id/data_id values to submit or retry.")
    p.add_argument("--dry-run", action="store_true", help="Write request preview and jobs CSV without calling MinerU.")
    p.add_argument("--timeout", type=int, default=90)
    p.add_argument("--upload-timeout", type=int, default=900)
    p.set_defaults(func=command_mineru_api_submit)

    p = sub.add_parser("mineru-api-run", help="Submit, bounded-poll, and fetch MinerU API returns for upload queue or return-coverage gaps.")
    p.add_argument("--project", default=".")
    p.add_argument("--scope", choices=["trial", "upload-queue", "return-coverage-missing"], default="upload-queue")
    p.add_argument("--token-env", default="MINERU_API_TOKEN", help="Environment variable name containing the token, not the token itself.")
    p.add_argument("--token-value", default="", help="One-off runtime token value. Not written to project files, but may appear in shell history.")
    p.add_argument("--token-file", default="", help="Path to a local file containing the token. Not copied into the project.")
    p.add_argument("--token-label", default="", help="Non-secret label for tracking this token locally.")
    p.add_argument("--token-page-limit", type=int, default=0, help="Optional soft page-count warning threshold.")
    p.add_argument("--token-expires-on", default="", help="Optional YYYY-MM-DD reminder date.")
    p.add_argument("--model-version", choices=["vlm", "pipeline"], default="vlm")
    p.add_argument("--language", default="", help="Optional MinerU language hint, e.g. ch or en.")
    p.add_argument("--is-ocr", choices=["auto", "true", "false", "yes", "no", "1", "0"], default="auto")
    p.add_argument("--enable-formula", choices=["auto", "true", "false", "yes", "no", "1", "0"], default="auto")
    p.add_argument("--enable-table", choices=["auto", "true", "false", "yes", "no", "1", "0"], default="auto")
    p.add_argument("--extra-formats", default="", help="Comma-separated extra exports: docx, html, latex.")
    p.add_argument("--max-files", type=int, default=50, help="Max files per MinerU API signed-upload request; capped at 50 for local batch upload.")
    p.add_argument("--run-mode", choices=["sequence", "parallel", "manual_step"], default="sequence")
    p.add_argument("--token-page-budget", type=int, default=0, help="Only submit chunks whose total page count fits this current token budget; 0 means no cap.")
    p.add_argument("--target-pages-per-api-batch", type=int, default=200)
    p.add_argument("--max-pages-per-api-batch", type=int, default=240)
    p.add_argument("--trial-target-pages", type=int, default=80)
    p.add_argument("--limit", type=int, default=0, help="Optional local limit for trial runs.")
    p.add_argument("--start-index", default="", help="Optional upload_index start, e.g. 1 or 001.")
    p.add_argument("--end-index", default="", help="Optional upload_index end.")
    p.add_argument("--only-missing", action="store_true", help="For upload-queue scope, skip rows already marked done/normalized; for coverage scope, keep only missing rows.")
    p.add_argument("--retry-failed", action="store_true", help="For coverage scope, keep only failed rows; for upload-queue scope, submit only failed API/process rows.")
    p.add_argument("--chunks", default="", help="Comma/semicolon/newline list of chunk_id/data_id values.")
    p.add_argument("--dry-run", action="store_true", help="Write request preview and jobs CSV without calling MinerU.")
    p.add_argument("--timeout", type=int, default=90)
    p.add_argument("--upload-timeout", type=int, default=900)
    p.add_argument("--poll-rounds", type=int, default=12, help="Bounded poll rounds after submit.")
    p.add_argument("--poll-interval", type=float, default=10.0, help="Seconds between bounded poll rounds.")
    p.add_argument("--fetch-complete", action="store_true", default=True, help="Fetch completed full ZIP returns after polling.")
    p.add_argument("--fetch-timeout", type=int, default=900)
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(func=command_mineru_api_run)

    p = sub.add_parser("mineru-api-poll", help="Poll MinerU API batch result states and full_zip_url values.")
    p.add_argument("--project", default=".")
    p.add_argument("--token-env", default="MINERU_API_TOKEN", help="Environment variable name containing the token, not the token itself.")
    p.add_argument("--token-value", default="", help="One-off runtime token value. Not written to project files, but may appear in shell history.")
    p.add_argument("--token-file", default="", help="Path to a local file containing the token. Not copied into the project.")
    p.add_argument("--batch-id", default="")
    p.add_argument("--timeout", type=int, default=90)
    p.set_defaults(func=command_mineru_api_poll)

    p = sub.add_parser("mineru-api-token-status", help="Summarise local non-secret MinerU token page-usage estimates.")
    p.add_argument("--project", default=".")
    p.set_defaults(func=command_mineru_api_token_status)

    p = sub.add_parser("mineru-api-fetch", help="Download/extract MinerU API full ZIP returns and preserve evidence.")
    p.add_argument("--project", default=".")
    p.add_argument("--results-csv", default="")
    p.add_argument("--include-not-done", action="store_true")
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--clear-degenerate", action="store_true", help="Delete existing local ZIP/extracted tree for selected chunks before refetching.")
    p.add_argument("--chunks", default="", help="Comma/semicolon/newline list of chunk_id/data_id values to fetch/refetch.")
    p.add_argument("--timeout", type=int, default=900)
    p.set_defaults(func=command_mineru_api_fetch)

    p = sub.add_parser("normalize-api-returns", help="Promote full/evidence MinerU returns into the active normalized/evidence package.")
    p.add_argument("--project", default=".")
    p.add_argument("--in-dir", default="", help="Semicolon/comma-separated full/evidence return roots. Blank uses project_storage_layout roles.")
    p.add_argument("--out-dir", default="04_normalized_mineru", help="Compatibility only; normalized_dir role in project_storage_layout.json is authoritative.")
    p.add_argument("--reports-dir", default="07_reports", help="Compatibility only; reports_dir role in project_storage_layout.json is authoritative.")
    p.add_argument("--storage-mode", choices=["promote", "copy"], default="promote")
    p.add_argument("--image-scope", choices=["referenced-evidence", "referenced-only", "candidates", "all"], default="referenced-evidence")
    p.add_argument("--image-name-mode", choices=["compact", "preserve"], default="compact")
    p.add_argument("--image-ref-sources", default="md,json,html", help="Comma-separated reference sources to scan.")
    p.add_argument("--no-keep-original-zip", action="store_true", help="Do not copy original_return.zip into the active evidence folder.")
    p.add_argument("--cleanup-source-extracted", action="store_true", help="After successful promotion, delete extracted API source only when original_return.zip exists.")
    p.add_argument("--write-debug-rename-map", action="store_true", help="Write optional old-image to new-ref debug map. Off by default to avoid giant path logs.")
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(func=command_normalize_api_returns)

    p = sub.add_parser("index-mineru-evidence", help="Index MinerU JSON/PDF/debug evidence for assistant-readable review.")
    p.add_argument("--project", default=".")
    p.add_argument("--in-dir", default="03_return_inbox/api")
    p.add_argument("--reports-dir", default="07_reports")
    p.add_argument("--include-client", action="store_true", help="Also index client return folders under 03_return_inbox/client.")
    p.add_argument("--exclude-normalized", action="store_true", help="Do not include active normalized/evidence chunk folders.")
    p.set_defaults(func=command_index_mineru_evidence)

    p = sub.add_parser("inspect-mineru-evidence", help="Write a focused Markdown summary for one API evidence chunk.")
    p.add_argument("--project", default=".")
    p.add_argument("--chunk", required=True)
    p.add_argument("--in-dir", default="03_return_inbox/api")
    p.set_defaults(func=command_inspect_mineru_evidence)

    p = sub.add_parser("trace-mineru-evidence", help="Create Markdown-to-MinerU/PDF provenance maps and review files.")
    p.add_argument("--project", default=".")
    p.add_argument("--input", default="", help="MinerU output folder or ZIP. If blank, scans 03_return_inbox/api by default.")
    p.add_argument("--chunk", default="", help="Optional substring to select a return folder/data_id.")
    p.add_argument("--pdf", default=None, help="Optional source PDF path for PDF text/crop evidence.")
    p.add_argument("--out-dir", default="07_reports/provenance")
    p.add_argument("--match-threshold", type=float, default=0.55)
    p.add_argument("--render-crops", action="store_true", help="Render crop images for flagged mapped regions.")
    p.add_argument("--pdf-text", action="store_true", help="Extract native PDF text from matched bboxes when PDF is available.")
    p.add_argument("--max-crops", type=int, default=80)
    p.add_argument("--source-unmapped-limit", type=int, default=200)
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--include-client", action="store_true", help="Also scan 03_return_inbox/client when --input is blank.")
    p.add_argument("--client-only", action="store_true", help="Scan only 03_return_inbox/client when --input is blank.")
    p.set_defaults(func=command_trace_mineru_evidence)

    p = sub.add_parser("normalize-web", help="Normalize MinerU web Markdown returns; downloads remote images and copies local image assets.")
    p.add_argument("--project", default=".")
    p.add_argument("--in-dir", default="03_return_inbox/web")
    p.add_argument("--out-dir", default="04_normalized_mineru")
    p.add_argument("--reports-dir", default="07_reports")
    p.add_argument("--sleep", type=float, default=0.1)
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--copy-original-return", action="store_true", help="Archive original web Markdown in original_return/. Off by default to avoid duplicate storage.")
    p.add_argument("--no-download-missing-remote", action="store_true", help="Do not download remote URLs when no matching local image exists.")
    p.set_defaults(func=command_normalize_web)

    p = sub.add_parser("compact-normalized-web-assets", help="In-place repair for 04_normalized_mineru Markdown+images: rename local images and rewrite links before any download.")
    p.add_argument("--project", default=".")
    p.add_argument("--normalized-dir", default="04_normalized_mineru")
    p.add_argument("--reports-dir", default="07_reports")
    p.add_argument("--operation", choices=["rename", "copy-delete", "copy"], default="rename")
    p.add_argument("--download-missing-remote", action="store_true")
    p.add_argument("--sleep", type=float, default=0.1)
    p.set_defaults(func=command_compact_normalized_web_assets)

    p = sub.add_parser("return-identity-scan", help="Scan inbox/normalized returns and rebuild 01_plan/return_identity_manifest.csv.")
    p.add_argument("--project", default=".")
    p.set_defaults(func=command_return_identity_scan)

    p = sub.add_parser("discover-inbox", help="Scan 03_return_inbox and write 07_reports/return_index.csv without requiring registry rows.")
    p.add_argument("--project", default=".")
    p.add_argument("--inbox-dir", default="03_return_inbox")
    p.add_argument("--reports-dir", default="07_reports")
    p.set_defaults(func=command_discover_inbox)

    p = sub.add_parser("ocr-fix-init", help="Create editable easy OCR/text-fix rules CSV.")
    p.add_argument("--project", default=".")
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(func=command_ocr_fix_init)

    p = sub.add_parser("apply-ocr-fixes", help="Apply easy OCR/text-fix rules into 04_text_repaired.")
    p.add_argument("--project", default=".")
    p.add_argument("--rules", default="05_review/easy_ocr_fixes.csv")
    p.add_argument("--source-layer", default="04_normalized_mineru")
    p.add_argument("--out-dir", default="04_text_repaired")
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(func=command_apply_ocr_fixes)

    p = sub.add_parser("audit-images", help="Create an HTML/CSV image audit for QED-square and image review.")
    p.add_argument("--project", default=".")
    p.add_argument("--normalized-dir", default="04_normalized_mineru")
    p.add_argument("--tiny-px", type=int, default=32)
    p.add_argument("--tiny-bytes", type=int, default=2500)
    p.set_defaults(func=command_audit_images)

    p = sub.add_parser("apply-image-actions", help="Apply image_audit.csv actions: replace_square or delete image references in Markdown.")
    p.add_argument("--project", default=".")
    p.add_argument("--normalized-dir", default="04_normalized_mineru")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=command_apply_image_actions)

    p = sub.add_parser("scan-obvious", help="Scan normalized Markdown for obvious issues before assembly.")
    p.add_argument("--project", default=".")
    p.add_argument("--normalized-dir", default="04_normalized_mineru")
    p.add_argument("--min-chars", type=int, default=500)
    p.add_argument("--long-line-chars", type=int, default=1000)
    p.set_defaults(func=command_scan_obvious)

    p = sub.add_parser("assembly-order-init", help="Scan a normalized layer and create editable 01_plan/assembly_order.csv for orphan/manual chunks.")
    p.add_argument("--project", default=".")
    p.add_argument("--source-layer", default="04_normalized_mineru")
    p.add_argument("--order-mode", choices=["week-first", "chapter-first", "filename-only"], default="week-first")
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(func=command_assembly_order_init)

    p = sub.add_parser("assemble", help="Assemble normalized/repaired/marked Markdown into one book-level Markdown file with provenance.")
    p.add_argument("--project", default=".")
    p.add_argument("--normalized-dir", default="04_normalized_mineru")
    p.add_argument("--out", default=None, help="Output path relative to project. Default: 06_assembled/<book_id>_combined_raw.md")
    p.add_argument("--line-map", choices=["chunk", "full", "none"], default="chunk", help="Write compact chunk map, full per-line map, or no line map.")
    p.add_argument("--ignore-assembly-order", action="store_true", help="Ignore 01_plan/assembly_order.csv and use automatic order detection.")
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(func=command_assemble)

    p = sub.add_parser("regex-init", help="Create default assembled-file regex rules for structural handles.")
    p.add_argument("--project", default=".")
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(func=command_regex_init)

    p = sub.add_parser("regex-import-rules", help="Import assistant/user regex rules from CSV.")
    p.add_argument("--project", default=".")
    p.add_argument("--file", required=True)
    p.add_argument("--append", action="store_true")
    p.set_defaults(func=command_regex_import_rules)

    p = sub.add_parser("regex-scan", help="Run enabled regex rules on assembled Markdown and create review CSV.")
    p.add_argument("--project", default=".")
    p.add_argument("--input", default=None, help="Assembled Markdown path. Defaults to latest file in 06_assembled.")
    p.add_argument("--overwrite-review", action="store_true", help="Overwrite 05_review/regex/regex_review.csv from fresh matches.")
    p.set_defaults(func=command_regex_scan)

    p = sub.add_parser("regex-review-html", help="Render regex_review.csv as an HTML review page.")
    p.add_argument("--project", default=".")
    p.set_defaults(func=command_regex_review_html)

    p = sub.add_parser("insert-handles", help="Insert accepted regex handles into assembled Markdown.")
    p.add_argument("--project", default=".")
    p.add_argument("--input", default=None, help="Assembled Markdown path. Defaults to latest file in 06_assembled.")
    p.add_argument("--review", default="05_review/regex/regex_review.csv")
    p.add_argument("--out", default=None, help="Output marked Markdown path. Default: beside input as *_marked.md")
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--accept-all", action="store_true", help="Treat all non-error/non-rejected rows as accepted for this insert run, without editing regex_review.csv.")
    p.set_defaults(func=command_insert_handles)

    p = sub.add_parser("handle-map", help="Regenerate handle_map.csv by searching inserted BK handles in a marked file.")
    p.add_argument("--project", default=".")
    p.add_argument("--input", default=None)
    p.set_defaults(func=command_handle_map)

    p = sub.add_parser("regex-status", help="Summarise assembled-first regex/handle layer.")
    p.add_argument("--project", default=".")
    p.add_argument("--print", action="store_true")
    p.set_defaults(func=command_regex_status)

    p = sub.add_parser("approve-regex-review", help="Set regex_review.csv rows to status=accept in one operation.")
    p.add_argument("--project", default=".")
    p.add_argument("--review", default="05_review/regex/regex_review.csv")
    p.add_argument("--only-pending", action="store_true", help="Only change empty/pending/review rows; leave other statuses alone.")
    p.add_argument("--only-with-handle", action="store_true", help="Only approve rows that have handle_preview or edited_handle.")
    p.set_defaults(func=command_approve_regex_review)

    p = sub.add_parser("assistant-patch-template", help="Write assistant_patch_template.json for batch bookmark/header corrections.")
    p.add_argument("--project", default=".")
    p.add_argument("--out", default=None)
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(func=command_assistant_patch_template)

    p = sub.add_parser("apply-assistant-patch", help="Apply assistant_patch.json to regex_review.csv and/or regex_rules.csv.")
    p.add_argument("--project", default=".")
    p.add_argument("--file", required=True)
    p.add_argument("--review", default="05_review/regex/regex_review.csv")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=command_apply_assistant_patch)

    p = sub.add_parser("export-assistant-work-packet", help="Create a ZIP packet containing assembled Markdown, regex rules/review, reports, and patch template for another assistant.")
    p.add_argument("--project", default=".")
    p.add_argument("--input", default=None, help="Optional assembled Markdown path. Defaults to latest in 06_assembled.")
    p.add_argument("--out", default=None, help="Output ZIP path. Default: 05_review/assistant_packets/assistant_work_packet_<timestamp>.zip")
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(func=command_export_assistant_packet)

    p = sub.add_parser("clean-assembled-headings", help="Remove/demote false MinerU top-level headings like # Proof or # Examples in an assembled file.")
    p.add_argument("--project", default=".")
    p.add_argument("--input", default=None, help="Assembled Markdown path. Defaults to latest file in 06_assembled.")
    p.add_argument("--out", default=None, help="Output path. Default: beside input as *_heading_cleaned.md")
    p.add_argument("--regex", default=None, help="Optional custom regex. Must capture (?P<title>...) or the whole line is stripped of #.")
    p.add_argument("--mode", choices=["plain", "demote", "bold"], default="plain")
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(func=command_clean_assembled_headings)

    p = sub.add_parser("tag-cluster-map", help="Group inserted BK handles under chapter/section handles for assistant-readable review.")
    p.add_argument("--project", default=".")
    p.add_argument("--section-as-group", action="store_true", help="Start a new group at section handles as well as chapter handles.")
    p.set_defaults(func=command_tag_cluster_map)


    p = sub.add_parser("refresh-manifest", help="Update upload_manifest.csv with return/normalized paths and write pipeline_status.csv.")
    p.add_argument("--project", default=".")
    p.set_defaults(func=command_refresh_manifest)

    p = sub.add_parser("status", help="Create project status reports showing selected/deferred/queued/returned/normalized state.")
    p.add_argument("--project", default=".")
    p.add_argument("--update-manifest", action="store_true", help="Also update upload_manifest.csv paths/statuses.")
    p.add_argument("--print", action="store_true", help="Print status Markdown to terminal.")
    p.set_defaults(func=command_status)

    p = sub.add_parser("deferred-note", help="Regenerate 08_deferred_scope/deferred_chapters.md from chapter_plan.csv.")
    p.add_argument("--project", default=".")
    p.set_defaults(func=command_deferred_note)

    p = sub.add_parser("manual-packet", help="Create a manual MinerU upload/download checklist grouped by batch.")
    p.add_argument("--project", default=".")
    p.set_defaults(func=command_manual_packet)

    p = sub.add_parser("doctor", help="Check project structure and manifest consistency.")
    p.add_argument("--project", default=".")
    p.add_argument("--fail-on-error", action="store_true")
    p.set_defaults(func=command_doctor)


    p = sub.add_parser("register-project", help="Register/lightly adopt an existing project folder into workspace/projects.csv.")
    p.add_argument("--workspace", required=True)
    p.add_argument("--project", required=True)
    p.add_argument("--project-id", default="")
    p.add_argument("--book-id", default="")
    p.add_argument("--short-name", default="")
    p.add_argument("--display-title", default="")
    p.add_argument("--status", default="active")
    p.add_argument("--last-stage", default="registered")
    p.add_argument("--notes", default="")
    p.add_argument("--overwrite-manifest", action="store_true")
    p.set_defaults(func=command_register_project)

    p = sub.add_parser("rescue-adopt-project", help="Copy/salvage an old folder/file into a new short safe project with an adoption report.")
    p.add_argument("--workspace", required=True)
    p.add_argument("--source", required=True, help="Old folder, loose PDF/Markdown/ZIP, or uploaded-rescue buffer to salvage.")
    p.add_argument("--project", default="", help="Optional explicit target project path. Default: workspace/projects/<short-name>.")
    p.add_argument("--project-id", default="")
    p.add_argument("--book-id", default="")
    p.add_argument("--short-name", default="")
    p.add_argument("--display-title", default="")
    p.add_argument("--kind", choices=["auto", "api", "client", "web", "zip"], default="auto")
    p.add_argument("--status", default="active")
    p.add_argument("--notes", default="")
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--overwrite-manifest", action="store_true")
    p.add_argument("--normalize", action="store_true", help="Normalize copied inbox returns after rescue.")
    p.set_defaults(func=command_rescue_adopt_project)


    p = sub.add_parser("quick-start-pdf", help="Convenience: PDF + project folder -> init/inspect/upload queue.")
    p.add_argument("--project", required=True)
    p.add_argument("--pdf", required=True)
    p.add_argument("--book-id", default=None)
    p.add_argument("--project-id", default="")
    p.add_argument("--short-name", default="")
    p.add_argument("--display-title", default="")
    p.add_argument("--workspace", default="")
    p.add_argument("--quality-default", default="moderate")
    p.add_argument("--noisy-pages", type=int, default=None)
    p.add_argument("--moderate-pages", type=int, default=None)
    p.add_argument("--pristine-pages", type=int, default=None)
    p.add_argument("--batch-size", type=int, default=None)
    p.add_argument("--first-pages", type=int, default=30)
    p.add_argument("--toc-score-threshold", type=int, default=5)
    p.add_argument("--render-review-pages", action="store_true")
    p.add_argument("--overwrite-chapter-plan", action="store_true")
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--skip-inspect", action="store_true")
    p.add_argument("--make-upload-queue", action="store_true", default=True)
    p.set_defaults(func=command_quick_start_pdf)

    
    p = sub.add_parser("section3-build-upload-partitions", help="Create Section 3 MinerU-safe physical upload PDF partitions.")
    p.add_argument("--project", default=".")
    p.add_argument("--pdf", default=None)
    p.add_argument("--book-id", default="adopted_book")
    p.add_argument("--start-page", type=int, default=1)
    p.add_argument("--end-page", type=int, default=None)
    p.add_argument("--quality", choices=["noisy", "moderate", "pristine"], default="moderate")
    p.add_argument("--prefix", default="mineru")
    p.add_argument("--profile-name", default="api_safe_default")
    p.add_argument("--noisy-pages", type=int, default=20)
    p.add_argument("--noisy-max-pages", type=int, default=40)
    p.add_argument("--moderate-pages", type=int, default=40)
    p.add_argument("--moderate-max-pages", type=int, default=80)
    p.add_argument("--pristine-pages", type=int, default=60)
    p.add_argument("--pristine-max-pages", type=int, default=100)
    p.add_argument("--target-pages-per-api-batch", type=int, default=200)
    p.add_argument("--max-pages-per-api-batch", type=int, default=240)
    p.add_argument("--plan-only", action="store_true")
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(func=command_section3_build_upload_partitions)

    p = sub.add_parser("section3-api-token-pool-init", help="Create/update the non-secret Section 3 MinerU token pool CSV.")
    p.add_argument("--project", default=".")
    p.add_argument("--token-pool", default="")
    p.add_argument("--token-env", default="MINERU_API_TOKEN", help="Environment variable name for this token.")
    p.add_argument("--token-label", default="", help="Non-secret token label/alias.")
    p.add_argument("--token-page-limit", type=int, default=1000)
    p.add_argument("--token-page-budget", type=int, default=1000, help="Run budget for this token. In token-pool mode, 0 disables the token for upload.")
    p.add_argument("--token-expires-on", default="")
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(func=command_section3_api_token_pool_init)

    p = sub.add_parser("section3-api-plan", help="Write Section 3 token/campaign/API batch preview without uploading.")
    p.add_argument("--project", default=".")
    p.add_argument("--scope", choices=["trial", "upload-queue", "return-coverage-missing"], default="trial")
    p.add_argument("--run-mode", choices=["sequence", "parallel", "manual_step"], default="sequence")
    p.add_argument("--token-env", default="MINERU_API_TOKEN")
    p.add_argument("--token-label", default="")
    p.add_argument("--token-page-limit", type=int, default=1000)
    p.add_argument("--token-page-budget", type=int, default=0, help="Single-token mode: 0 means no cap. Token-pool mode: per-row 0 disables that token.")
    p.add_argument("--token-expires-on", default="")
    p.add_argument("--token-pool", default="")
    p.add_argument("--use-token-pool", action="store_true")
    p.add_argument("--max-files", type=int, default=50, help="Max files per API request; capped at MinerU's 50-file local upload request limit.")
    p.add_argument("--target-pages-per-api-batch", type=int, default=200)
    p.add_argument("--max-pages-per-api-batch", type=int, default=240)
    p.add_argument("--trial-target-pages", type=int, default=80)
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--start-index", default="")
    p.add_argument("--end-index", default="")
    p.add_argument("--only-missing", action="store_true")
    p.add_argument("--retry-failed", action="store_true")
    p.add_argument("--chunks", default="")
    p.set_defaults(func=command_section3_api_plan)

    p = sub.add_parser("section3-api-run-upload-partitions", help="Run MinerU API from Section 3 upload partitions with token-pool allocation.")
    p.add_argument("--project", default=".")
    p.add_argument("--token-pool", default="")
    p.add_argument("--use-token-pool", action="store_true", default=True)
    p.add_argument("--token-env", default="MINERU_API_TOKEN")
    p.add_argument("--token-value", default="", help="Single-token fallback only. Token-pool runs should use environment variables.")
    p.add_argument("--token-file", default="")
    p.add_argument("--token-label", default="")
    p.add_argument("--token-page-limit", type=int, default=1000)
    p.add_argument("--token-page-budget", type=int, default=0)
    p.add_argument("--token-expires-on", default="")
    p.add_argument("--model-version", choices=["vlm", "pipeline"], default="vlm")
    p.add_argument("--language", default="")
    p.add_argument("--is-ocr", choices=["auto", "true", "false", "yes", "no", "1", "0"], default="auto")
    p.add_argument("--enable-formula", choices=["auto", "true", "false", "yes", "no", "1", "0"], default="auto")
    p.add_argument("--enable-table", choices=["auto", "true", "false", "yes", "no", "1", "0"], default="auto")
    p.add_argument("--extra-formats", default="")
    p.add_argument("--max-files", type=int, default=50)
    p.add_argument("--run-mode", choices=["sequence", "parallel", "manual_step"], default="sequence")
    p.add_argument("--target-pages-per-api-batch", type=int, default=200)
    p.add_argument("--max-pages-per-api-batch", type=int, default=240)
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--start-index", default="")
    p.add_argument("--end-index", default="")
    p.add_argument("--only-missing", action="store_true", default=True)
    p.add_argument("--chunks", default="")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--timeout", type=int, default=90)
    p.add_argument("--upload-timeout", type=int, default=900)
    p.add_argument("--poll-rounds", type=int, default=12)
    p.add_argument("--poll-interval", type=float, default=10.0)
    p.add_argument("--fetch-complete", action="store_true", default=True)
    p.add_argument("--fetch-timeout", type=int, default=900)
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(func=command_section3_api_run_upload_partitions)

    p = sub.add_parser("section3-api-refetch-downloads", help="Refetch completed MinerU API ZIP downloads only; no token quota is consumed.")
    p.add_argument("--project", default=".")
    p.add_argument("--chunks", default="")
    p.add_argument("--half-candidate-pages", action="store_true", help="Refetch roughly half of candidate pages in this pass.")
    p.add_argument("--max-refetch-attempts", type=int, default=2)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--timeout", type=int, default=900)
    p.set_defaults(func=command_section3_api_refetch_downloads)

    p = sub.add_parser("section3-api-retry-conversions", help="Explicitly retry failed MinerU conversions; this consumes token quota.")
    p.add_argument("--project", default=".")
    p.add_argument("--confirm-conversion-retry", action="store_true")
    p.add_argument("--token-pool", default="")
    p.add_argument("--use-token-pool", action="store_true", default=True)
    p.add_argument("--token-env", default="MINERU_API_TOKEN")
    p.add_argument("--token-value", default="", help="Single-token fallback only. Token-pool runs should use environment variables.")
    p.add_argument("--token-file", default="")
    p.add_argument("--token-label", default="")
    p.add_argument("--token-page-limit", type=int, default=1000)
    p.add_argument("--token-page-budget", type=int, default=0)
    p.add_argument("--token-expires-on", default="")
    p.add_argument("--model-version", choices=["vlm", "pipeline"], default="vlm")
    p.add_argument("--language", default="")
    p.add_argument("--is-ocr", choices=["auto", "true", "false", "yes", "no", "1", "0"], default="auto")
    p.add_argument("--enable-formula", choices=["auto", "true", "false", "yes", "no", "1", "0"], default="auto")
    p.add_argument("--enable-table", choices=["auto", "true", "false", "yes", "no", "1", "0"], default="auto")
    p.add_argument("--extra-formats", default="")
    p.add_argument("--max-files", type=int, default=50)
    p.add_argument("--run-mode", choices=["sequence", "parallel", "manual_step"], default="sequence")
    p.add_argument("--target-pages-per-api-batch", type=int, default=200)
    p.add_argument("--max-pages-per-api-batch", type=int, default=240)
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--chunks", default="")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--timeout", type=int, default=90)
    p.add_argument("--upload-timeout", type=int, default=900)
    p.add_argument("--poll-rounds", type=int, default=12)
    p.add_argument("--poll-interval", type=float, default=10.0)
    p.add_argument("--fetch-complete", action="store_true", default=True)
    p.add_argument("--fetch-timeout", type=int, default=900)
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(func=command_section3_api_retry_conversions)

    p = sub.add_parser("section3-return-status", help="Build compact per-upload Section 3 return coverage and retry reports.")
    p.add_argument("--project", default=".")
    p.set_defaults(func=command_section3_return_status)

    p = sub.add_parser("section3-reupload-queue", help="Build/show compact Section 3 reupload/retry queue.")
    p.add_argument("--project", default=".")
    p.set_defaults(func=command_section3_reupload_queue)

    p = sub.add_parser("section3-lane-mediation-map", help="Write the Section 3 lane movement mediation map reports.")
    p.add_argument("--project", default=".")
    p.add_argument("--lane", default="", help="Optional lane filter: api, manual, external_adoption, orphan, adoption.")
    p.add_argument("--active-only", action="store_true", help="Omit postponed/adoption-reserved rows.")
    p.set_defaults(func=command_section3_lane_mediation_map)

    p = sub.add_parser("section3-api-recovery-preview", help="Write a dry-run Section 3 API recovery workflow preview report.")
    p.add_argument("--project", default=".")
    p.add_argument("--profile", default="prototype_safe", help="Preview profile name, e.g. prototype_safe or observe_only.")
    p.add_argument("--profile-json", default="", help="Optional JSON profile file for patchable preview policy experiments.")
    p.add_argument("--lane", choices=["api", "manual", "external"], default="api")
    p.add_argument("--refresh-status", action="store_true", help="Regenerate Section 3 return-status reports before previewing.")
    p.set_defaults(func=command_section3_api_recovery_preview)

    p = sub.add_parser("section3-api-lane-practice", help="Write report-only API lane rehearsal/debugging practice reports.")
    p.add_argument("--project", default=".")
    p.add_argument("--profile", default="prototype_safe", help="Preview profile used if --refresh-preview is supplied.")
    p.add_argument("--profile-json", default="", help="Optional JSON profile file used if --refresh-preview is supplied.")
    p.add_argument("--lane", choices=["api", "manual", "external"], default="api")
    p.add_argument("--refresh-preview", action="store_true", help="Regenerate recovery preview before building practice rows.")
    p.add_argument("--refresh-status", action="store_true", help="Regenerate return-status reports before refreshing preview.")
    p.set_defaults(func=command_section3_api_lane_practice)

    p = sub.add_parser("section3-return-stewardship", help="Write report-only Section 3 return stewardship and patch-corridor reports.")
    p.add_argument("--project", default=".")
    p.add_argument("--profile", default="prototype_safe", help="Preview profile used if --refresh-practice/--refresh-preview is supplied.")
    p.add_argument("--profile-json", default="", help="Optional JSON profile file used if --refresh-practice/--refresh-preview is supplied.")
    p.add_argument("--lane", choices=["api", "manual", "external"], default="api")
    p.add_argument("--refresh-status", action="store_true", help="Regenerate Section 3 return-status reports before stewardship.")
    p.add_argument("--refresh-practice", action="store_true", help="Regenerate API lane practice reports before stewardship.")
    p.add_argument("--refresh-preview", action="store_true", help="Regenerate recovery preview while refreshing practice.")
    p.set_defaults(func=command_section3_return_stewardship)

    p = sub.add_parser(
        "section3-return-coverage-normalization-practice",
        help="Write report-only return coverage-proof and normalization practice reports.",
    )
    p.add_argument("--project", default=".")
    p.add_argument(
        "--profile",
        default="prototype_safe",
        help="Preview profile used only when refreshing upstream stewardship/practice.",
    )
    p.add_argument(
        "--profile-json",
        default="",
        help="Optional JSON profile file used only when refreshing upstream practice.",
    )
    p.add_argument("--lane", choices=["api", "manual", "external"], default="api")
    p.add_argument(
        "--refresh-stewardship",
        action="store_true",
        help="Regenerate Architecture.14 stewardship reports before Arch.15 practice.",
    )
    p.add_argument(
        "--refresh-status",
        action="store_true",
        help="Refresh return-status reports through the stewardship writer.",
    )
    p.add_argument(
        "--refresh-practice",
        action="store_true",
        help="Refresh API lane practice through the stewardship writer.",
    )
    p.add_argument(
        "--refresh-preview",
        action="store_true",
        help="Refresh recovery preview while refreshing API lane practice.",
    )
    p.set_defaults(func=command_section3_return_coverage_normalization_practice)


    p = sub.add_parser(
        "section3-evidence-report-risk-register",
        help="Write report-only evidence risk, report lineage, conflict, and cleanup-risk registers.",
    )
    p.add_argument("--project", default=".")
    p.add_argument(
        "--profile",
        default="prototype_safe",
        help="Preview profile used only when refreshing upstream return practice.",
    )
    p.add_argument(
        "--profile-json",
        default="",
        help="Optional JSON profile file used only when refreshing upstream return practice.",
    )
    p.add_argument("--lane", choices=["api", "manual", "external"], default="api")
    p.add_argument(
        "--refresh-return-practice",
        action="store_true",
        help="Regenerate Architecture.15 return coverage/normalization practice first.",
    )
    p.add_argument(
        "--refresh-stewardship",
        action="store_true",
        help="Refresh Architecture.14 stewardship through the Arch.15 writer.",
    )
    p.add_argument(
        "--refresh-status",
        action="store_true",
        help="Refresh return-status reports through upstream writers.",
    )
    p.add_argument(
        "--refresh-practice",
        action="store_true",
        help="Refresh API lane practice through upstream writers.",
    )
    p.add_argument(
        "--refresh-preview",
        action="store_true",
        help="Refresh recovery preview while refreshing upstream practice.",
    )
    p.set_defaults(func=command_section3_evidence_report_risk_register)

    p = sub.add_parser(
        "section3-patch-staging-ledger",
        help="Write Architecture.17 staging/validation/re-entry reports from the append-only patch ledger.",
    )
    p.add_argument("--project", default=".")
    p.add_argument(
        "--refresh-risk-register",
        action="store_true",
        help="Regenerate Architecture.16 evidence/report risk registers before validating stages.",
    )
    p.set_defaults(func=command_section3_patch_staging_ledger)

    p = sub.add_parser(
        "section3-stewardship-transition-preview",
        help="Write report-only registered stewardship transition previews and debugging questions.",
    )
    p.add_argument("--project", default=".")
    p.add_argument(
        "--refresh-return-stewardship",
        action="store_true",
        help="Regenerate Architecture.14 return stewardship reports first.",
    )
    p.add_argument(
        "--refresh-return-practice",
        action="store_true",
        help="Regenerate Architecture.15 return coverage/normalization practice first.",
    )
    p.add_argument(
        "--refresh-evidence-risk",
        action="store_true",
        help="Regenerate Architecture.16 evidence/report risk registers first.",
    )
    p.add_argument(
        "--refresh-patch-staging",
        action="store_true",
        help="Regenerate Architecture.17 derived staging reports first.",
    )
    p.set_defaults(func=command_section3_stewardship_transition_preview)

    p = sub.add_parser(
        "section3-patch-stage",
        help="Append a status-override or manual-return-deposit intention without applying it.",
    )
    p.add_argument("--project", default=".")
    p.add_argument("--candidate-id", required=True, help="Current PC*/MD* candidate identifier.")
    p.add_argument("--reason-code", required=True, help="Stable reason code for this staged intention.")
    p.add_argument("--reason-note", default="", help="Optional situated debugging/context note.")
    p.add_argument("--requested-by", default="user_assistant")
    p.add_argument("--target-field", default="current_return_status")
    p.add_argument("--observed-value", default="", help="Optional explicit observed value for a status override.")
    p.add_argument("--proposed-value", default="", help="Required proposed value for a status override.")
    p.add_argument("--source-artifact", default="", help="Required existing file/directory for a manual deposit intention.")
    p.add_argument(
        "--confirm-stage",
        action="store_true",
        help="Confirm writing the append-only intention ledger; this does not apply the patch.",
    )
    p.set_defaults(func=command_section3_patch_stage)

    p = sub.add_parser(
        "section3-patch-abandon",
        help="Append an abandonment event while preserving the original staged intention.",
    )
    p.add_argument("--project", default=".")
    p.add_argument("--stage-id", required=True)
    p.add_argument("--reason-code", required=True)
    p.add_argument("--reason-note", default="")
    p.add_argument("--requested-by", default="user_assistant")
    p.add_argument(
        "--confirm-abandon",
        action="store_true",
        help="Confirm appending abandonment; no staged history is removed.",
    )
    p.set_defaults(func=command_section3_patch_abandon)


    p = sub.add_parser("ingest-returns", help="Copy/extract arbitrary MinerU returns into project inbox; optionally normalize.")
    p.add_argument("--project", default=".")
    p.add_argument("--source", required=True, help="Folder/file containing downloaded MinerU returns.")
    p.add_argument("--kind", choices=["auto", "api", "client", "web", "zip"], default="auto")
    p.add_argument("--book-id", default=None)
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--normalize", action="store_true")
    p.add_argument("--copy-script", action="store_true", help="Copy this book_pipeline.py into the target project root.")
    p.set_defaults(func=command_ingest_returns)

    p = sub.add_parser("adopt-returns", help="No prior setup needed: create/adopt project from MinerU returns and normalize them.")
    p.add_argument("--project", required=True)
    p.add_argument("--source", required=True)
    p.add_argument("--kind", choices=["auto", "api", "client", "web", "zip"], default="auto")
    p.add_argument("--book-id", default=None)
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--copy-script", action="store_true")
    p.set_defaults(func=command_adopt_returns)

    p = sub.add_parser("register-normalized", help="Create/update upload_manifest.csv from existing normalized MinerU chunks.")
    p.add_argument("--project", default=".")
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(func=command_register_normalized)


    p = sub.add_parser("chapter-plan-from-outline", help="Create chapter_plan.csv from selected PDF outline rows, absorbing unselected subsections.")
    p.add_argument("--project", default=".")
    p.add_argument("--max-level", type=int, default=1, help="Select outline rows with level <= this value when --indices is not supplied.")
    p.add_argument("--indices", default="", help="Comma/range list of outline row indices, e.g. 1,2,5-8. Overrides --max-level.")
    p.add_argument("--quality", default="moderate")
    p.add_argument("--process-now", default="yes")
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(func=command_chapter_plan_from_outline)


    p = sub.add_parser("make-page-upload-queue", help="Create upload queue directly from PDF page chunks without chapter_plan.csv.")
    p.add_argument("--project", default=".")
    p.add_argument("--pdf", default=None)
    p.add_argument("--book-id", default="adopted_book")
    p.add_argument("--start-page", type=int, default=1)
    p.add_argument("--end-page", type=int, default=None)
    p.add_argument("--max-pages", type=int, default=180)
    p.add_argument("--quality", default="moderate")
    p.add_argument("--quality-default", default="moderate")
    p.add_argument("--noisy-pages", type=int, default=20)
    p.add_argument("--moderate-pages", type=int, default=40)
    p.add_argument("--pristine-pages", type=int, default=200)
    p.add_argument("--batch-size", type=int, default=20)
    p.add_argument("--prefix", default="pages")
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(func=command_make_page_upload_queue)

    p = sub.add_parser("chapter-plan-smart", help="Build a less-fragmented chapter_plan.csv from outline levels and merge tiny units.")
    p.add_argument("--project", default=".")
    p.add_argument("--pdf", default=None)
    p.add_argument("--max-level", type=int, default=1)
    p.add_argument("--min-pages", type=int, default=10)
    p.add_argument("--hard-max-pages", type=int, default=200)
    p.add_argument("--quality", default="moderate")
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(func=command_chapter_plan_smart)

    p = sub.add_parser("chapter-plan-source", help="Choose chapter_plan.csv source: approved, detected headings, embedded bookmarks, merged, or auto.")
    p.add_argument("--project", default=".")
    p.add_argument("--pdf", default=None)
    p.add_argument("--source", choices=["approved", "detected", "embedded", "merged", "auto"], default="auto")
    p.add_argument("--embedded-levels", default="1-2", help="Embedded/bookmark outline levels to use, e.g. 1-2 or 1,2.")
    p.add_argument("--detected-level", type=int, default=3, help="Virtual level assigned to detected headings when merging.")
    p.add_argument("--dedupe-pages", type=int, default=0, help="Treat rows within this many pages as conflicting during merge.")
    p.add_argument("--merge-conflict-policy", choices=["prefer-embedded", "prefer-detected", "keep-both"], default="prefer-embedded")
    p.add_argument("--quality", default="moderate")
    p.add_argument("--merge-small-pages", action="store_true", help="After selecting/merging chapter source rows, absorb units shorter than --min-pages into neighbours.")
    p.add_argument("--min-pages", type=int, default=10, help="Minimum desired unit length when --merge-small-pages is enabled.")
    p.add_argument("--hard-max-pages", type=int, default=200, help="Avoid creating merged units above this size where possible.")
    p.add_argument("--inspect-first-pages", type=int, default=30, help="When inspection artifacts are missing, scan this many first pages before choosing source.")
    p.add_argument("--inspect-toc-score-threshold", type=int, default=5)
    p.add_argument("--render-review-pages", action="store_true", help="When on-demand inspection runs, render review page previews too.")
    p.add_argument("--force-inspect-refresh", action="store_true", help="Refresh inspection artifacts before selecting chapter source.")
    p.add_argument("--no-auto-inspect", dest="auto_inspect", action="store_false", help="Do not run on-demand inspection when selected source artifacts are missing.")
    p.set_defaults(auto_inspect=True)
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(func=command_chapter_plan_source)

    p = sub.add_parser("ingest-selected-returns", help="Ingest explicitly selected MinerU return files/folders instead of a whole folder.")
    p.add_argument("--project", required=True)
    p.add_argument("--sources", nargs="*", default=[])
    p.add_argument("--paths-file", default=None)
    p.add_argument("--kind", choices=["auto", "api", "client", "web", "zip"], default="auto")
    p.add_argument("--book-id", default="adopted_book")
    p.add_argument("--copy-script", action="store_true")
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--normalize", action="store_true")
    p.add_argument("--skip-existing", action="store_true")
    # Client-return normalization controls, forwarded from the Streamlit controls.
    p.add_argument("--artifact-aspect-ratio", type=float, default=8.0)
    p.add_argument("--artifact-max-bytes", type=int, default=4096)
    p.add_argument("--operation", choices=["copy-delete", "rename"], default="copy-delete")
    p.add_argument("--compact-scope", choices=["referenced", "all"], default="referenced")
    p.add_argument("--keep-original-images", action="store_true")
    p.add_argument("--copy-original-return", action="store_true")
    # Web-return normalization controls. Web normalization is local-first; remote
    # download is only attempted when this flag is NOT supplied.
    p.add_argument("--web-sleep", type=float, default=0.1)
    p.add_argument("--web-copy-original-return", action="store_true")
    p.add_argument("--web-no-download-missing-remote", action="store_true")
    p.set_defaults(func=command_ingest_selected_returns)

    p = sub.add_parser("workflow", help="Print the recommended command sequence.")
    p.set_defaults(func=command_workflow)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
