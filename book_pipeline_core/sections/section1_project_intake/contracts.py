"""Stable Section 1 artifact and field contracts."""

from __future__ import annotations

MANIFEST_SCHEMA_VERSION = "2"

DEFAULT_PROJECT_FOLDERS = (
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
)

PROJECT_REGISTRY_FIELDS = (
    "project_id",
    "short_name",
    "display_title",
    "project_dir",
    "status",
    "created_at",
    "last_stage",
    "notes",
)

MANIFEST_FIELD_ORDER = (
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
)

SOURCE_FINGERPRINT_ALGORITHM = "sha256"
SOURCE_FINGERPRINT_CHUNK_SIZE = 1024 * 1024
