"""Additive port for read-only multi-file source discovery."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, Protocol, Sequence, runtime_checkable

from .multi_file import (
    SourceMaterialDiscoveryReport,
    SourceOrderMode,
    SourceOrderPreview,
)


@runtime_checkable
class Section1MultiFileDiscoveryPort(Protocol):
    """Optional dock for discovering and ordering source-material sets."""

    def discover_source_materials(
        self,
        root: Path,
        *,
        recursive: bool = False,
        include_fingerprints: bool = False,
    ) -> SourceMaterialDiscoveryReport:
        """Discover supported source files under one directory."""

    def inspect_selected_source_materials(
        self,
        paths: Iterable[Path],
        *,
        root: Path | None = None,
        include_fingerprints: bool = False,
    ) -> SourceMaterialDiscoveryReport:
        """Inspect caller-selected files while preserving selection order."""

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
