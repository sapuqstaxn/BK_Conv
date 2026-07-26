"""Default implementation of the additive multi-file discovery dock."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

from .fingerprint import fingerprint_source_file
from .multi_file import (
    PageCounter,
    SourceFingerprinter,
    SourceMaterialDiscoveryReport,
    SourceOrderMode,
    SourceOrderPreview,
    SUPPORTED_SOURCE_SUFFIXES,
    count_pdf_pages_best_effort,
    discover_source_materials,
    inspect_selected_source_materials,
    preview_source_order,
)


@dataclass(frozen=True)
class FileSystemSection1MultiFileDock:
    """Read-only filesystem adapter for multi-file source materials."""

    supported_suffixes: Sequence[str] = SUPPORTED_SOURCE_SUFFIXES
    page_counter: PageCounter | None = count_pdf_pages_best_effort
    fingerprinter: SourceFingerprinter = fingerprint_source_file

    def discover_source_materials(
        self,
        root: Path,
        *,
        recursive: bool = False,
        include_fingerprints: bool = False,
    ) -> SourceMaterialDiscoveryReport:
        """Discover supported source files under one directory."""

        return discover_source_materials(
            root,
            recursive=recursive,
            supported_suffixes=self.supported_suffixes,
            page_counter=self.page_counter,
            include_fingerprints=include_fingerprints,
            fingerprinter=self.fingerprinter,
        )

    def inspect_selected_source_materials(
        self,
        paths: Iterable[Path],
        *,
        root: Path | None = None,
        include_fingerprints: bool = False,
    ) -> SourceMaterialDiscoveryReport:
        """Inspect caller-selected files while preserving selection order."""

        return inspect_selected_source_materials(
            paths,
            root=root,
            supported_suffixes=self.supported_suffixes,
            page_counter=self.page_counter,
            include_fingerprints=include_fingerprints,
            fingerprinter=self.fingerprinter,
        )

    def preview_source_order(
        self,
        report: SourceMaterialDiscoveryReport,
        mode: SourceOrderMode | str,
        *,
        csv_path: Path | None = None,
        source_column: str | None = None,
        order_column: str | None = None,
        append_unlisted: bool = False,
    ) -> SourceOrderPreview:
        """Build a read-only candidate assembly order."""

        return preview_source_order(
            report,
            mode,
            csv_path=csv_path,
            source_column=source_column,
            order_column=order_column,
            append_unlisted=append_unlisted,
        )
