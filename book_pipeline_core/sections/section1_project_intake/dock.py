"""Default filesystem implementation of the reserved Section 1 dock."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping, Sequence

from .contracts import (
    DEFAULT_PROJECT_FOLDERS,
    MANIFEST_FIELD_ORDER,
    SOURCE_FINGERPRINT_CHUNK_SIZE,
    PROJECT_REGISTRY_FIELDS,
)
from .fingerprint import (
    ExactDuplicateReport,
    SourceFingerprint,
    find_exact_source_duplicates,
    fingerprint_source_file,
)
from .layout import ensure_project_structure
from .manifest import parse_simple_manifest
from .registry import (
    next_project_id,
    read_project_registry,
    upsert_project_registry,
)
from .service import ensure_minimal_manifest
from .source_intake import (
    copy_uploaded_or_local_pdf_to_project,
    get_source_pdf,
)

NameSanitizer = Callable[[str], str]


@dataclass(frozen=True)
class FileSystemSection1Dock:
    """Standalone Section 1 implementation with injected naming policy."""

    sanitize: NameSanitizer
    folders: Sequence[str] = DEFAULT_PROJECT_FOLDERS
    manifest_field_order: Sequence[str] = MANIFEST_FIELD_ORDER
    registry_fields: Sequence[str] = PROJECT_REGISTRY_FIELDS
    fingerprint_chunk_size: int = SOURCE_FINGERPRINT_CHUNK_SIZE

    def ensure_layout(self, project: Path) -> None:
        """Materialize the shared project directory skeleton."""

        ensure_project_structure(project, folders=self.folders)

    def ensure_manifest(
        self,
        project: Path,
        *,
        book_id: str | None = None,
        source_pdf: str = "",
        project_id: str | None = None,
        short_name: str | None = None,
        display_title: str | None = None,
        original_pdf_name: str = "",
        overwrite: bool = False,
    ) -> Mapping[str, str]:
        """Create or update the flat compatibility manifest."""

        return ensure_minimal_manifest(
            project,
            book_id=book_id,
            source_pdf=source_pdf,
            project_id=project_id,
            short_name=short_name,
            display_title=display_title,
            original_pdf_name=original_pdf_name,
            overwrite=overwrite,
            sanitize=self.sanitize,
            folders=self.folders,
            field_order=self.manifest_field_order,
        )

    def register_source(
        self,
        project: Path,
        pdf: Path,
        *,
        overwrite: bool = False,
    ) -> Path:
        """Register one PDF under the controlled physical source name."""

        return copy_uploaded_or_local_pdf_to_project(
            project,
            pdf,
            overwrite=overwrite,
            ensure_structure=self.ensure_layout,
        )

    def resolve_source(
        self,
        project: Path,
        pdf_arg: str | None = None,
    ) -> Path:
        """Resolve the explicit, manifest, or single-candidate source PDF."""

        return get_source_pdf(
            project,
            pdf_arg,
            parse_manifest=self.read_manifest,
        )

    def fingerprint_source(self, source: Path) -> SourceFingerprint:
        """Calculate a read-only content fingerprint for one source file."""

        return fingerprint_source_file(
            source,
            chunk_size=self.fingerprint_chunk_size,
        )

    def find_exact_source_duplicates(
        self,
        workspace: Path,
        candidate_pdf: Path,
    ) -> ExactDuplicateReport:
        """Report exact registered source matches without changing project state."""

        return find_exact_source_duplicates(
            workspace,
            candidate_pdf,
            read_registry=self.read_registry,
            read_manifest=self.read_manifest,
            fingerprint=self.fingerprint_source,
        )

    def read_manifest(self, project: Path) -> Mapping[str, str]:
        """Read the flat compatibility manifest."""

        return parse_simple_manifest(project)

    def allocate_project_id(self, workspace: Path) -> str:
        """Allocate the next legacy workspace project id."""

        return next_project_id(workspace, read_registry=self.read_registry)

    def read_registry(self, workspace: Path) -> list[dict]:
        """Read the workspace project registry."""

        return read_project_registry(workspace)

    def upsert_registry(
        self,
        workspace: Path,
        row: Mapping[str, object],
    ) -> None:
        """Insert or replace one registry row by project_id."""

        upsert_project_registry(
            workspace,
            row,
            read_registry=self.read_registry,
            fieldnames=self.registry_fields,
        )
