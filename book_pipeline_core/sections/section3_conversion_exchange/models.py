"""Section 3 identity models.

These are pure value objects. They deliberately do not read/write project files
and do not drive conversion behavior.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .lanes import ConversionLane


@dataclass(frozen=True)
class PageRange:
    """Authoritative 1-based PDF page coordinates."""

    start: int
    end: int

    def __post_init__(self) -> None:
        if self.start < 1:
            raise ValueError("PageRange.start must be >= 1")
        if self.end < self.start:
            raise ValueError("PageRange.end must be >= start")

    @property
    def count(self) -> int:
        return self.end - self.start + 1

    @property
    def handle(self) -> str:
        return f"p{self.start:04d}-p{self.end:04d}"


@dataclass(frozen=True)
class ProjectIdentity:
    """Project-level naming guard for cross-project file recognition."""

    project_id: str
    book_id: str = ""
    source_pdf_fingerprint: str = ""


@dataclass(frozen=True)
class ConversionObjectIdentity:
    """Durable project-local conversion object identity."""

    project_id: str
    object_kind: str
    page_range: PageRange | None = None
    lane: ConversionLane | str = ConversionLane.API_MANAGED
    ordinal: str = ""
    revision: str = "r01"
    chunk_id: str = ""
    origin: str = ""
    source_pdf_fingerprint: str = ""


@dataclass(frozen=True)
class FileNomenclature:
    """Parsed or formatted file/folder name identity.

    CSV reports may describe this identity, but should not invent it.
    """

    canonical_stem: str
    object_kind: str
    project_id: str = ""
    page_range: PageRange | None = None
    lane: ConversionLane | str = ""
    ordinal: str = ""
    revision: str = ""
    extension: str = ""
    legacy_aliases: tuple[str, ...] = ()


@dataclass(frozen=True)
class NomenclatureCheck:
    """Result of comparing a name against its expected project/storage context."""

    status: Literal["ok", "wrong_project", "missing_project", "unrecognized"]
    observed_project_id: str = ""
    expected_project_id: str = ""
    reason_code: str = ""
