"""Read-only source fingerprinting and exact-duplicate discovery."""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping

from .contracts import SOURCE_FINGERPRINT_ALGORITHM, SOURCE_FINGERPRINT_CHUNK_SIZE
from .manifest import parse_simple_manifest
from .registry import read_project_registry

RegistryReader = Callable[[Path], list[dict]]
ManifestReader = Callable[[Path], Mapping[str, str]]
FingerprintReader = Callable[[Path], "SourceFingerprint"]


@dataclass(frozen=True)
class SourceFingerprint:
    """Content identity calculated from one source file."""

    path: Path
    algorithm: str
    digest: str
    size_bytes: int

    def as_dict(self) -> dict[str, object]:
        """Return a serialization-safe representation."""

        return {
            "path": str(self.path),
            "algorithm": self.algorithm,
            "digest": self.digest,
            "size_bytes": self.size_bytes,
        }


@dataclass(frozen=True)
class ExactDuplicateMatch:
    """One registered source with content identical to the candidate."""

    project_id: str
    project_root: Path
    source_pdf: Path
    fingerprint: SourceFingerprint
    same_physical_file: bool

    def as_dict(self) -> dict[str, object]:
        """Return one report row."""

        return {
            "project_id": self.project_id,
            "project_root": str(self.project_root),
            "source_pdf": str(self.source_pdf),
            "algorithm": self.fingerprint.algorithm,
            "digest": self.fingerprint.digest,
            "source_sha256": (
                self.fingerprint.digest
                if self.fingerprint.algorithm == "sha256"
                else ""
            ),
            "size_bytes": self.fingerprint.size_bytes,
            "same_physical_file": self.same_physical_file,
        }


@dataclass(frozen=True)
class SourceScanIssue:
    """A non-fatal problem encountered while inspecting one registry row."""

    project_id: str
    project_root: Path | None
    code: str
    detail: str

    def as_dict(self) -> dict[str, object]:
        """Return one issue row."""

        return {
            "project_id": self.project_id,
            "project_root": "" if self.project_root is None else str(self.project_root),
            "code": self.code,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class ExactDuplicateReport:
    """Read-only duplicate scan result."""

    candidate: SourceFingerprint
    matches: tuple[ExactDuplicateMatch, ...]
    issues: tuple[SourceScanIssue, ...]
    registry_rows: int
    resolved_sources: int
    hashed_sources: int
    size_filtered_sources: int

    @property
    def has_matches(self) -> bool:
        """Return whether at least one exact registered match exists."""

        return bool(self.matches)

    def match_rows(self) -> list[dict[str, object]]:
        """Return serialization-safe duplicate rows."""

        return [match.as_dict() for match in self.matches]

    def issue_rows(self) -> list[dict[str, object]]:
        """Return serialization-safe issue rows."""

        return [issue.as_dict() for issue in self.issues]


class RegisteredSourceResolutionError(ValueError):
    """Describe why one registered project cannot expose one source PDF."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail


def fingerprint_source_file(
    source: Path,
    *,
    algorithm: str = SOURCE_FINGERPRINT_ALGORITHM,
    chunk_size: int = SOURCE_FINGERPRINT_CHUNK_SIZE,
) -> SourceFingerprint:
    """Calculate a deterministic content fingerprint without mutating the file."""

    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero")

    source = Path(source)
    if not source.exists():
        raise FileNotFoundError(f"Source file not found: {source}")
    if not source.is_file():
        raise IsADirectoryError(f"Source path is not a file: {source}")

    try:
        digest = hashlib.new(algorithm)
    except ValueError as error:
        raise ValueError(f"Unsupported hash algorithm: {algorithm}") from error

    with source.open("rb") as handle:
        while block := handle.read(chunk_size):
            digest.update(block)

    return SourceFingerprint(
        path=source.resolve(),
        algorithm=algorithm,
        digest=digest.hexdigest(),
        size_bytes=source.stat().st_size,
    )


def find_exact_source_duplicates(
    workspace: Path,
    candidate_pdf: Path,
    *,
    read_registry: RegistryReader = read_project_registry,
    read_manifest: ManifestReader = parse_simple_manifest,
    fingerprint: FingerprintReader = fingerprint_source_file,
) -> ExactDuplicateReport:
    """Find exact content matches among sources referenced by the workspace registry."""

    workspace = Path(workspace)
    candidate = fingerprint(Path(candidate_pdf))
    rows = read_registry(workspace)

    matches: list[ExactDuplicateMatch] = []
    issues: list[SourceScanIssue] = []
    resolved_sources = 0
    hashed_sources = 0
    size_filtered_sources = 0

    for row in rows:
        project_id = str(row.get("project_id", "")).strip()
        try:
            project_root = _resolve_project_root(workspace, row)
        except RegisteredSourceResolutionError as error:
            issues.append(
                SourceScanIssue(
                    project_id=project_id,
                    project_root=None,
                    code=error.code,
                    detail=error.detail,
                )
            )
            continue

        if not project_root.exists():
            issues.append(
                SourceScanIssue(
                    project_id=project_id,
                    project_root=project_root,
                    code="project_not_found",
                    detail=(
                        "Registered project directory does not exist: "
                        f"{project_root}"
                    ),
                )
            )
            continue

        try:
            manifest = read_manifest(project_root)
            source_pdf = _resolve_registered_source(project_root, manifest)
            size_bytes = source_pdf.stat().st_size
        except RegisteredSourceResolutionError as error:
            issues.append(
                SourceScanIssue(
                    project_id=project_id,
                    project_root=project_root,
                    code=error.code,
                    detail=error.detail,
                )
            )
            continue
        except OSError as error:
            issues.append(
                SourceScanIssue(
                    project_id=project_id,
                    project_root=project_root,
                    code="source_unreadable",
                    detail=str(error),
                )
            )
            continue

        resolved_sources += 1
        if size_bytes != candidate.size_bytes:
            size_filtered_sources += 1
            continue

        try:
            registered_fingerprint = (
                candidate
                if _same_physical_file(candidate.path, source_pdf)
                else fingerprint(source_pdf)
            )
        except OSError as error:
            issues.append(
                SourceScanIssue(
                    project_id=project_id,
                    project_root=project_root,
                    code="source_unreadable",
                    detail=str(error),
                )
            )
            continue

        hashed_sources += 1
        if registered_fingerprint.digest != candidate.digest:
            continue

        matches.append(
            ExactDuplicateMatch(
                project_id=project_id,
                project_root=project_root,
                source_pdf=source_pdf.resolve(),
                fingerprint=registered_fingerprint,
                same_physical_file=_same_physical_file(candidate.path, source_pdf),
            )
        )

    return ExactDuplicateReport(
        candidate=candidate,
        matches=tuple(matches),
        issues=tuple(issues),
        registry_rows=len(rows),
        resolved_sources=resolved_sources,
        hashed_sources=hashed_sources,
        size_filtered_sources=size_filtered_sources,
    )


def _resolve_project_root(
    workspace: Path,
    row: Mapping[str, object],
) -> Path:
    project_dir = str(row.get("project_dir", "")).strip()
    project_id = str(row.get("project_id", "")).strip()

    if project_dir:
        path = Path(project_dir)
        return path if path.is_absolute() else (workspace / path).resolve()

    if project_id:
        return (workspace / "projects" / project_id).resolve()

    raise RegisteredSourceResolutionError(
        "invalid_registry_row",
        "Registry row has neither project_dir nor project_id.",
    )


def _resolve_registered_source(
    project_root: Path,
    manifest: Mapping[str, str],
) -> Path:
    source_value = str(manifest.get("source_pdf", "")).strip()
    if source_value:
        source_pdf = Path(source_value)
        if not source_pdf.is_absolute():
            source_pdf = (project_root / source_pdf).resolve()
        if source_pdf.is_file():
            return source_pdf

    source_dir = project_root / "00_source_pdf"
    candidates = sorted(path for path in source_dir.glob("*.pdf") if path.is_file())
    if len(candidates) == 1:
        return candidates[0]
    if not candidates:
        raise RegisteredSourceResolutionError(
            "source_not_found",
            f"No registered source PDF found under {project_root}.",
        )
    raise RegisteredSourceResolutionError(
        "source_ambiguous",
        f"Multiple source PDFs found under {source_dir}.",
    )


def _same_physical_file(left: Path, right: Path) -> bool:
    try:
        return os.path.samefile(left, right)
    except OSError:
        return left.resolve() == right.resolve()
