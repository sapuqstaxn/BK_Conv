"""Read-only discovery and ordering previews for multi-file source materials."""

from __future__ import annotations

import csv
import os
import re
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Callable, Iterable, Mapping, Sequence

from .fingerprint import SourceFingerprint, fingerprint_source_file

SUPPORTED_SOURCE_SUFFIXES = (".pdf",)

CSV_SOURCE_COLUMN_ALIASES = (
    "source_ref",
    "relative_path",
    "source_path",
    "file_path",
    "path",
    "source_file",
    "file_name",
    "filename",
    "input_file",
    "chunk_file",
)
CSV_ORDER_COLUMN_ALIASES = (
    "assembly_order",
    "order",
    "sequence",
    "position",
    "sort_order",
    "upload_index",
    "index",
)

PageCounter = Callable[[Path], int]
SourceFingerprinter = Callable[[Path], SourceFingerprint]


class SourceOrderMode(str, Enum):
    """Supported non-mutating order previews."""

    DISCOVERY = "discovery"
    NAME = "name"
    WINDOWS_NATURAL = "windows_natural"
    CSV = "csv"


@dataclass(frozen=True)
class SourceMaterialFile:
    """Immutable facts observed for one candidate source material."""

    path: Path
    source_ref: str
    file_name: str
    suffix: str
    size_bytes: int
    discovery_index: int
    page_count: int | None
    fingerprint: SourceFingerprint | None = None

    def as_dict(self) -> dict[str, object]:
        """Return a serialization-safe source-material row."""

        return {
            "source_ref": self.source_ref,
            "source_path": str(self.path),
            "file_name": self.file_name,
            "suffix": self.suffix,
            "size_bytes": self.size_bytes,
            "discovery_index": self.discovery_index,
            "page_count": self.page_count,
            "source_page_start": 1 if self.page_count else None,
            "source_page_end": self.page_count,
            "fingerprint_algorithm": (
                self.fingerprint.algorithm if self.fingerprint is not None else ""
            ),
            "source_sha256": (
                self.fingerprint.digest if self.fingerprint is not None else ""
            ),
        }


@dataclass(frozen=True)
class SourceMaterialIssue:
    """A non-fatal discovery or inspection problem."""

    code: str
    detail: str
    source_ref: str = ""
    path: Path | None = None

    def as_dict(self) -> dict[str, object]:
        """Return a serialization-safe issue row."""

        return {
            "code": self.code,
            "detail": self.detail,
            "source_ref": self.source_ref,
            "path": "" if self.path is None else str(self.path),
        }


@dataclass(frozen=True)
class SourceMaterialDiscoveryReport:
    """Read-only source-material discovery result."""

    root: Path | None
    materials: tuple[SourceMaterialFile, ...]
    issues: tuple[SourceMaterialIssue, ...]
    recursive: bool
    supported_suffixes: tuple[str, ...]

    @property
    def has_materials(self) -> bool:
        """Return whether at least one supported source file was discovered."""

        return bool(self.materials)

    def rows(self) -> list[dict[str, object]]:
        """Return serialization-safe material rows."""

        return [material.as_dict() for material in self.materials]

    def issue_rows(self) -> list[dict[str, object]]:
        """Return serialization-safe issue rows."""

        return [issue.as_dict() for issue in self.issues]


@dataclass(frozen=True)
class SourceOrderIssue:
    """A non-fatal issue while interpreting one order preview."""

    code: str
    detail: str
    row_number: int | None = None
    selector: str = ""

    def as_dict(self) -> dict[str, object]:
        """Return a serialization-safe order issue row."""

        return {
            "code": self.code,
            "detail": self.detail,
            "row_number": self.row_number,
            "selector": self.selector,
        }


@dataclass(frozen=True)
class SourceOrderPreview:
    """A non-mutating candidate order for discovered source materials."""

    mode: SourceOrderMode
    materials: tuple[SourceMaterialFile, ...]
    issues: tuple[SourceOrderIssue, ...] = ()
    csv_path: Path | None = None
    source_column: str = ""
    order_column: str = ""
    omitted_source_refs: tuple[str, ...] = ()
    appended_unlisted: bool = False

    def rows(self) -> list[dict[str, object]]:
        """Return ordered rows with provisional merged-page coordinates."""

        rows: list[dict[str, object]] = []
        cumulative_pages = 0
        merged_range_known = True

        for position, material in enumerate(self.materials, start=1):
            merged_page_start: int | None = None
            merged_page_end: int | None = None
            if material.page_count is None:
                merged_range_known = False
            elif merged_range_known:
                merged_page_start = cumulative_pages + 1
                cumulative_pages += material.page_count
                merged_page_end = cumulative_pages

            row = material.as_dict()
            row.update(
                {
                    "candidate_order": position,
                    "order_mode": self.mode.value,
                    "merged_page_start": merged_page_start,
                    "merged_page_end": merged_page_end,
                }
            )
            rows.append(row)

        return rows

    def issue_rows(self) -> list[dict[str, object]]:
        """Return serialization-safe order issue rows."""

        return [issue.as_dict() for issue in self.issues]


def count_pdf_pages_best_effort(source: Path) -> int:
    """Count PDF pages with an available optional reader."""

    source = Path(source)
    errors: list[str] = []

    try:
        from pypdf import PdfReader

        return len(PdfReader(str(source)).pages)
    except ImportError:
        errors.append("pypdf is not installed")
    except Exception as error:
        errors.append(f"pypdf: {error}")

    try:
        import fitz

        with fitz.open(source) as document:
            return int(document.page_count)
    except ImportError:
        errors.append("PyMuPDF is not installed")
    except Exception as error:
        errors.append(f"PyMuPDF: {error}")

    detail = "; ".join(errors) or "no compatible PDF reader is available"
    raise RuntimeError(f"Unable to count PDF pages for {source}: {detail}")


def discover_source_materials(
    root: Path,
    *,
    recursive: bool = False,
    supported_suffixes: Sequence[str] = SUPPORTED_SOURCE_SUFFIXES,
    page_counter: PageCounter | None = count_pdf_pages_best_effort,
    include_fingerprints: bool = False,
    fingerprinter: SourceFingerprinter = fingerprint_source_file,
) -> SourceMaterialDiscoveryReport:
    """Discover supported files under one root without changing them."""

    root = Path(root)
    if not root.exists():
        raise FileNotFoundError(f"Source-material root not found: {root}")
    if not root.is_dir():
        raise NotADirectoryError(f"Source-material root is not a directory: {root}")

    paths = _enumerate_files(root, recursive=recursive)
    return inspect_selected_source_materials(
        paths,
        root=root,
        recursive=recursive,
        supported_suffixes=supported_suffixes,
        page_counter=page_counter,
        include_fingerprints=include_fingerprints,
        fingerprinter=fingerprinter,
    )


def inspect_selected_source_materials(
    paths: Iterable[Path],
    *,
    root: Path | None = None,
    recursive: bool = False,
    supported_suffixes: Sequence[str] = SUPPORTED_SOURCE_SUFFIXES,
    page_counter: PageCounter | None = count_pdf_pages_best_effort,
    include_fingerprints: bool = False,
    fingerprinter: SourceFingerprinter = fingerprint_source_file,
) -> SourceMaterialDiscoveryReport:
    """Inspect selected files in caller-provided order without mutation."""

    normalized_suffixes = _normalize_suffixes(supported_suffixes)
    normalized_root = Path(root).resolve() if root is not None else None
    materials: list[SourceMaterialFile] = []
    issues: list[SourceMaterialIssue] = []
    seen_paths: set[str] = set()

    for selected in paths:
        path = Path(selected)
        if normalized_root is not None and not path.is_absolute():
            path = normalized_root / path
        try:
            resolved = path.resolve()
        except OSError:
            resolved = path.absolute()

        path_key = os.path.normcase(str(resolved))
        source_ref = _source_ref(resolved, normalized_root)

        if path_key in seen_paths:
            issues.append(
                SourceMaterialIssue(
                    code="duplicate_selection",
                    detail="The same physical path was selected more than once.",
                    source_ref=source_ref,
                    path=resolved,
                )
            )
            continue
        seen_paths.add(path_key)

        if not resolved.exists():
            issues.append(
                SourceMaterialIssue(
                    code="source_not_found",
                    detail=f"Selected source does not exist: {resolved}",
                    source_ref=source_ref,
                    path=resolved,
                )
            )
            continue
        if not resolved.is_file():
            issues.append(
                SourceMaterialIssue(
                    code="source_not_file",
                    detail=f"Selected source is not a file: {resolved}",
                    source_ref=source_ref,
                    path=resolved,
                )
            )
            continue

        suffix = resolved.suffix.casefold()
        if suffix not in normalized_suffixes:
            continue

        page_count: int | None = None
        if page_counter is not None:
            try:
                page_count = int(page_counter(resolved))
                if page_count <= 0:
                    raise ValueError("page count must be greater than zero")
            except Exception as error:
                issues.append(
                    SourceMaterialIssue(
                        code="page_count_unavailable",
                        detail=str(error),
                        source_ref=source_ref,
                        path=resolved,
                    )
                )
                page_count = None

        fingerprint: SourceFingerprint | None = None
        if include_fingerprints:
            try:
                fingerprint = fingerprinter(resolved)
            except Exception as error:
                issues.append(
                    SourceMaterialIssue(
                        code="fingerprint_unavailable",
                        detail=str(error),
                        source_ref=source_ref,
                        path=resolved,
                    )
                )

        try:
            size_bytes = resolved.stat().st_size
        except OSError as error:
            issues.append(
                SourceMaterialIssue(
                    code="source_unreadable",
                    detail=str(error),
                    source_ref=source_ref,
                    path=resolved,
                )
            )
            continue

        materials.append(
            SourceMaterialFile(
                path=resolved,
                source_ref=source_ref,
                file_name=resolved.name,
                suffix=suffix,
                size_bytes=size_bytes,
                discovery_index=len(materials) + 1,
                page_count=page_count,
                fingerprint=fingerprint,
            )
        )

    return SourceMaterialDiscoveryReport(
        root=normalized_root,
        materials=tuple(materials),
        issues=tuple(issues),
        recursive=recursive,
        supported_suffixes=normalized_suffixes,
    )


def preview_source_order(
    report: SourceMaterialDiscoveryReport,
    mode: SourceOrderMode | str,
    *,
    csv_path: Path | None = None,
    source_column: str | None = None,
    order_column: str | None = None,
    append_unlisted: bool = False,
) -> SourceOrderPreview:
    """Build a candidate order without changing the discovery report or files."""

    normalized_mode = SourceOrderMode(mode)
    if normalized_mode is SourceOrderMode.DISCOVERY:
        return SourceOrderPreview(
            mode=normalized_mode,
            materials=tuple(
                sorted(report.materials, key=lambda item: item.discovery_index)
            ),
        )
    if normalized_mode is SourceOrderMode.NAME:
        return SourceOrderPreview(
            mode=normalized_mode,
            materials=tuple(
                sorted(
                    report.materials,
                    key=lambda item: (
                        item.source_ref.casefold(),
                        item.source_ref,
                    ),
                )
            ),
        )
    if normalized_mode is SourceOrderMode.WINDOWS_NATURAL:
        return SourceOrderPreview(
            mode=normalized_mode,
            materials=tuple(
                sorted(
                    report.materials,
                    key=lambda item: _natural_name_key(item.source_ref),
                )
            ),
        )
    if csv_path is None:
        raise ValueError("csv_path is required for CSV order previews")

    return _preview_csv_order(
        report,
        Path(csv_path),
        source_column=source_column,
        order_column=order_column,
        append_unlisted=append_unlisted,
    )


def ordered_paths(preview: SourceOrderPreview) -> list[Path]:
    """Return a legacy-friendly list of ordered source paths."""

    return [material.path for material in preview.materials]


def _enumerate_files(root: Path, *, recursive: bool) -> list[Path]:
    if not recursive:
        with os.scandir(root) as entries:
            return [Path(entry.path) for entry in entries if entry.is_file()]

    paths: list[Path] = []
    for directory, _, file_names in os.walk(root):
        paths.extend(Path(directory) / file_name for file_name in file_names)
    return paths


def _normalize_suffixes(suffixes: Sequence[str]) -> tuple[str, ...]:
    normalized = []
    for suffix in suffixes:
        value = str(suffix).strip().casefold()
        if not value:
            continue
        if not value.startswith("."):
            value = f".{value}"
        if value not in normalized:
            normalized.append(value)
    if not normalized:
        raise ValueError("At least one supported source suffix is required")
    return tuple(normalized)


def _source_ref(path: Path, root: Path | None) -> str:
    if root is not None:
        try:
            return path.relative_to(root).as_posix()
        except ValueError:
            pass
    return path.name


def _natural_name_key(value: str) -> tuple[tuple[int, object], ...]:
    parts = re.split(r"(\d+)", value.casefold())
    key: list[tuple[int, object]] = []
    for part in parts:
        if part.isdigit():
            key.append((0, int(part)))
        else:
            key.append((1, part))
    return tuple(key)


def _preview_csv_order(
    report: SourceMaterialDiscoveryReport,
    csv_path: Path,
    *,
    source_column: str | None,
    order_column: str | None,
    append_unlisted: bool,
) -> SourceOrderPreview:
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV order file not found: {csv_path}")
    if not csv_path.is_file():
        raise IsADirectoryError(f"CSV order path is not a file: {csv_path}")

    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = tuple(reader.fieldnames or ())
        rows = list(reader)

    resolved_source_column = _resolve_column(
        fieldnames,
        source_column,
        CSV_SOURCE_COLUMN_ALIASES,
        required=True,
    )
    resolved_order_column = _resolve_column(
        fieldnames,
        order_column,
        CSV_ORDER_COLUMN_ALIASES,
        required=False,
    )

    indexed_rows = list(enumerate(rows, start=2))
    if resolved_order_column:
        indexed_rows.sort(
            key=lambda item: _csv_order_key(
                str(item[1].get(resolved_order_column, "")),
                item[0],
            )
        )

    exact_refs: dict[str, SourceMaterialFile] = {}
    absolute_paths: dict[str, SourceMaterialFile] = {}
    file_names: dict[str, list[SourceMaterialFile]] = {}
    for material in report.materials:
        exact_refs[_normalize_selector(material.source_ref)] = material
        absolute_paths[_normalize_selector(str(material.path))] = material
        file_names.setdefault(material.file_name.casefold(), []).append(material)

    ordered: list[SourceMaterialFile] = []
    issues: list[SourceOrderIssue] = []
    selected_refs: set[str] = set()

    for row_number, row in indexed_rows:
        selector = str(row.get(resolved_source_column, "")).strip()
        if not selector:
            issues.append(
                SourceOrderIssue(
                    code="empty_selector",
                    detail=f"CSV row {row_number} has no source selector.",
                    row_number=row_number,
                )
            )
            continue

        material, problem = _match_csv_selector(
            selector,
            exact_refs=exact_refs,
            absolute_paths=absolute_paths,
            file_names=file_names,
        )
        if problem:
            issues.append(
                SourceOrderIssue(
                    code=problem[0],
                    detail=problem[1],
                    row_number=row_number,
                    selector=selector,
                )
            )
            continue
        assert material is not None

        if material.source_ref in selected_refs:
            issues.append(
                SourceOrderIssue(
                    code="duplicate_csv_source",
                    detail=(
                        "The CSV selects the same discovered source more than once: "
                        f"{material.source_ref}"
                    ),
                    row_number=row_number,
                    selector=selector,
                )
            )
            continue

        selected_refs.add(material.source_ref)
        ordered.append(material)

    omitted = tuple(
        material.source_ref
        for material in report.materials
        if material.source_ref not in selected_refs
    )
    if append_unlisted:
        ordered.extend(
            material
            for material in report.materials
            if material.source_ref not in selected_refs
        )

    return SourceOrderPreview(
        mode=SourceOrderMode.CSV,
        materials=tuple(ordered),
        issues=tuple(issues),
        csv_path=csv_path.resolve(),
        source_column=resolved_source_column,
        order_column=resolved_order_column,
        omitted_source_refs=omitted,
        appended_unlisted=append_unlisted,
    )


def _resolve_column(
    fieldnames: Sequence[str],
    requested: str | None,
    aliases: Sequence[str],
    *,
    required: bool,
) -> str:
    by_casefold = {field.casefold(): field for field in fieldnames}

    if requested:
        resolved = by_casefold.get(requested.casefold())
        if resolved is None:
            raise ValueError(
                f"CSV column {requested!r} was not found. Available: {list(fieldnames)}"
            )
        return resolved

    for alias in aliases:
        resolved = by_casefold.get(alias.casefold())
        if resolved is not None:
            return resolved

    if required:
        raise ValueError(
            "CSV order preview needs a source-path/name column. "
            f"Accepted aliases: {list(aliases)}"
        )
    return ""


def _csv_order_key(value: str, row_number: int) -> tuple[object, ...]:
    stripped = value.strip()
    if not stripped:
        return (2, row_number)
    try:
        return (0, float(stripped), row_number)
    except ValueError:
        return (1, _natural_name_key(stripped), row_number)


def _match_csv_selector(
    selector: str,
    *,
    exact_refs: Mapping[str, SourceMaterialFile],
    absolute_paths: Mapping[str, SourceMaterialFile],
    file_names: Mapping[str, Sequence[SourceMaterialFile]],
) -> tuple[SourceMaterialFile | None, tuple[str, str] | None]:
    normalized = _normalize_selector(selector)
    if normalized in exact_refs:
        return exact_refs[normalized], None
    if normalized in absolute_paths:
        return absolute_paths[normalized], None

    name = Path(selector.replace("\\", "/")).name.casefold()
    matches = tuple(file_names.get(name, ()))
    if len(matches) == 1:
        return matches[0], None
    if len(matches) > 1:
        return None, (
            "ambiguous_file_name",
            f"Filename {selector!r} matches multiple discovered sources.",
        )
    return None, (
        "source_not_discovered",
        f"CSV selector does not match a discovered source: {selector}",
    )


def _normalize_selector(value: str) -> str:
    return value.strip().strip('"').replace("\\", "/").casefold()
