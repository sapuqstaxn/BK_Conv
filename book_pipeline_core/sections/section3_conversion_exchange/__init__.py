"""Section 3 conversion exchange contracts.

Architecture.3 provides importable identity, nomenclature, lifecycle, lane, and
report-schema contracts. It intentionally does not move command behavior yet.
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
]
