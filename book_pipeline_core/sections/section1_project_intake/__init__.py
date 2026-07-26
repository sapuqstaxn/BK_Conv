"""Detached Section 1 project-intake slice and reserved integration dock."""

from .contracts import (
    DEFAULT_PROJECT_FOLDERS,
    MANIFEST_FIELD_ORDER,
    MANIFEST_SCHEMA_VERSION,
    PROJECT_REGISTRY_FIELDS,
    SOURCE_FINGERPRINT_ALGORITHM,
    SOURCE_FINGERPRINT_CHUNK_SIZE,
)
from .dock import FileSystemSection1Dock
from .fingerprint import (
    ExactDuplicateMatch,
    ExactDuplicateReport,
    SourceFingerprint,
    SourceScanIssue,
    find_exact_source_duplicates,
    fingerprint_source_file,
)
from .multi_file import (
    CSV_ORDER_COLUMN_ALIASES,
    CSV_SOURCE_COLUMN_ALIASES,
    SUPPORTED_SOURCE_SUFFIXES,
    SourceMaterialDiscoveryReport,
    SourceMaterialFile,
    SourceMaterialIssue,
    SourceOrderIssue,
    SourceOrderMode,
    SourceOrderPreview,
    count_pdf_pages_best_effort,
    discover_source_materials,
    inspect_selected_source_materials,
    ordered_paths,
    preview_source_order,
)
from .multi_file_dock import FileSystemSection1MultiFileDock
from .multi_file_ports import Section1MultiFileDiscoveryPort
from .identity import (
    ProjectIdentity,
    derive_legacy_init_identity,
    derive_minimal_identity,
)
from .layout import ensure_project_structure
from .manifest import (
    default_manifest_data,
    manifest_path,
    parse_simple_manifest,
    update_manifest_fields,
    write_manifest_data,
)
from .ports import Section1ProjectIntakePort
from .registry import (
    next_project_id,
    project_registry_row,
    read_project_registry,
    upsert_project_registry,
    workspace_projects_csv,
    write_project_registry,
)
from .service import ensure_minimal_manifest
from .source_intake import (
    copy_uploaded_or_local_pdf_to_project,
    get_source_pdf,
)

__all__ = [
    "CSV_ORDER_COLUMN_ALIASES",
    "CSV_SOURCE_COLUMN_ALIASES",
    "DEFAULT_PROJECT_FOLDERS",
    "ExactDuplicateMatch",
    "ExactDuplicateReport",
    "FileSystemSection1Dock",
    "FileSystemSection1MultiFileDock",
    "MANIFEST_FIELD_ORDER",
    "MANIFEST_SCHEMA_VERSION",
    "PROJECT_REGISTRY_FIELDS",
    "SOURCE_FINGERPRINT_ALGORITHM",
    "SOURCE_FINGERPRINT_CHUNK_SIZE",
    "SourceFingerprint",
    "SourceMaterialDiscoveryReport",
    "SourceMaterialFile",
    "SourceMaterialIssue",
    "SourceOrderIssue",
    "SourceOrderMode",
    "SourceOrderPreview",
    "SUPPORTED_SOURCE_SUFFIXES",
    "SourceScanIssue",
    "ProjectIdentity",
    "Section1MultiFileDiscoveryPort",
    "Section1ProjectIntakePort",
    "copy_uploaded_or_local_pdf_to_project",
    "count_pdf_pages_best_effort",
    "default_manifest_data",
    "derive_legacy_init_identity",
    "discover_source_materials",
    "derive_minimal_identity",
    "ensure_minimal_manifest",
    "ensure_project_structure",
    "find_exact_source_duplicates",
    "fingerprint_source_file",
    "get_source_pdf",
    "inspect_selected_source_materials",
    "manifest_path",
    "next_project_id",
    "ordered_paths",
    "parse_simple_manifest",
    "preview_source_order",
    "project_registry_row",
    "read_project_registry",
    "update_manifest_fields",
    "upsert_project_registry",
    "workspace_projects_csv",
    "write_manifest_data",
    "write_project_registry",
]
