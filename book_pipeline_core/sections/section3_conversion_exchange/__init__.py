"""Section 3 conversion exchange contracts.

Architecture.3 provides importable identity, nomenclature, lifecycle, lane, and
report-schema contracts. Architecture.5 adds compact report-policy helpers while
still avoiding command behavior movement.
"""

from .lanes import ConversionLane
from .models import ConversionObjectIdentity, FileNomenclature, NomenclatureCheck, PageRange, ProjectIdentity
from .naming import (
    build_identity_aliases,
    check_expected_project,
    format_canonical_conversion_stem,
    format_page_range_handle,
    format_project_scoped_dir,
    format_project_scoped_filename,
    parse_any_section3_name,
    parse_canonical_conversion_stem,
    parse_legacy_chunk_name,
    parse_page_range_handle,
    parse_project_scoped_dir,
    parse_project_scoped_filename,
)
from .report_policy import (
    compact_path_reference,
    grouped_status_counts,
    is_absolute_path_text,
    relative_suffix_for_report,
    require_no_absolute_path,
    status_count,
    truncate_preview,
)
from .report_rows import (
    make_compact_path_group_row,
    make_identity_observation_row,
    make_legacy_assumption_handle_row,
    make_nomenclature_mismatch_row,
    make_section3_meta_row,
)

__all__ = [
    "ConversionLane",
    "ConversionObjectIdentity",
    "FileNomenclature",
    "NomenclatureCheck",
    "PageRange",
    "ProjectIdentity",
    "build_identity_aliases",
    "check_expected_project",
    "format_canonical_conversion_stem",
    "format_page_range_handle",
    "format_project_scoped_dir",
    "format_project_scoped_filename",
    "parse_any_section3_name",
    "parse_canonical_conversion_stem",
    "parse_legacy_chunk_name",
    "parse_page_range_handle",
    "parse_project_scoped_dir",
    "parse_project_scoped_filename",
    "compact_path_reference",
    "grouped_status_counts",
    "is_absolute_path_text",
    "relative_suffix_for_report",
    "require_no_absolute_path",
    "status_count",
    "truncate_preview",
    "make_compact_path_group_row",
    "make_identity_observation_row",
    "make_legacy_assumption_handle_row",
    "make_nomenclature_mismatch_row",
    "make_section3_meta_row",
]
