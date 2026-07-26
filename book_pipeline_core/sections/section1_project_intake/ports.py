"""Stable integration port reserved for the detached Section 1 slice."""

from __future__ import annotations

from pathlib import Path
from typing import Mapping, Protocol, runtime_checkable

from .fingerprint import ExactDuplicateReport, SourceFingerprint


@runtime_checkable
class Section1ProjectIntakePort(Protocol):
    """Public dock consumed by future orchestration and compatibility adapters."""

    def ensure_layout(self, project: Path) -> None:
        """Materialize the shared project directory skeleton."""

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

    def register_source(
        self,
        project: Path,
        pdf: Path,
        *,
        overwrite: bool = False,
    ) -> Path:
        """Register one PDF under the controlled physical source name."""

    def resolve_source(
        self,
        project: Path,
        pdf_arg: str | None = None,
    ) -> Path:
        """Resolve the explicit, manifest, or single-candidate source PDF."""

    def fingerprint_source(self, source: Path) -> SourceFingerprint:
        """Calculate a read-only content fingerprint for one source file."""

    def find_exact_source_duplicates(
        self,
        workspace: Path,
        candidate_pdf: Path,
    ) -> ExactDuplicateReport:
        """Report exact registered source matches without changing project state."""

    def read_manifest(self, project: Path) -> Mapping[str, str]:
        """Read the flat compatibility manifest."""

    def allocate_project_id(self, workspace: Path) -> str:
        """Allocate the next legacy workspace project id."""

    def read_registry(self, workspace: Path) -> list[dict]:
        """Read the workspace project registry."""

    def upsert_registry(self, workspace: Path, row: Mapping[str, object]) -> None:
        """Insert or replace one registry row by project_id."""
