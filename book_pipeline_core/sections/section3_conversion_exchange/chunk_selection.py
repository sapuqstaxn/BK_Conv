"""Pure Section 3 chunk-selection parsing.

Architecture.8 supports explicit project-local chunk selectors before adding
state-derived selectors such as "all failed". The parser does not read project
files and does not decide recovery eligibility.

Legacy handle: S3-LH-022. Numeric chunk selectors are project-scoped, not global.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
import re

from .naming import parse_any_section3_name, parse_canonical_conversion_stem


ORDINAL_RE = re.compile(r"^\d+$")
ORDINAL_RANGE_RE = re.compile(r"^(?P<start>\d+)-(?P<end>\d+)$")
STATE_DERIVED_SELECTOR_PREFIXES = ("all_", "failed", "missing", "refetchable", "pending", "done")


class ChunkSelectorTokenKind(StrEnum):
    """Recognized selector token kinds."""

    ORDINAL = "ordinal"
    CANONICAL_NAME = "canonical_name"
    LEGACY_CHUNK_ID = "legacy_chunk_id"
    STATE_DERIVED_UNSUPPORTED = "state_derived_unsupported"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class ChunkSelectionToken:
    """One parsed chunk-selection token."""

    raw: str
    kind: ChunkSelectorTokenKind
    normalized: str = ""
    ordinal: str = ""
    warning: str = ""

    def as_dict(self) -> dict[str, str]:
        """Return compact token fields for compatibility wrappers."""
        return {
            "raw": self.raw,
            "kind": self.kind.value,
            "normalized": self.normalized,
            "ordinal": self.ordinal,
            "warning": self.warning,
        }


@dataclass(frozen=True)
class ChunkSelection:
    """Parsed project-scoped chunk selection."""

    raw_selector: str
    project_id: str = ""
    tokens: tuple[ChunkSelectionToken, ...] = ()
    warnings: tuple[str, ...] = ()

    @property
    def ordinals(self) -> tuple[str, ...]:
        return dedupe_preserve_order(token.ordinal for token in self.tokens if token.ordinal)

    @property
    def chunk_refs(self) -> tuple[str, ...]:
        return dedupe_preserve_order(token.normalized for token in self.tokens if token.normalized)

    @property
    def unresolved(self) -> tuple[str, ...]:
        return tuple(token.raw for token in self.tokens if token.kind in {
            ChunkSelectorTokenKind.UNKNOWN,
            ChunkSelectorTokenKind.STATE_DERIVED_UNSUPPORTED,
        })

    def as_filter_values(self) -> tuple[str, ...]:
        """Return values that can be passed to old --chunks filters."""
        return dedupe_preserve_order([*self.ordinals, *self.chunk_refs])

    def as_dict(self) -> dict[str, object]:
        """Return compact fields for wrappers/tests."""
        return {
            "raw_selector": self.raw_selector,
            "project_id": self.project_id,
            "ordinals": list(self.ordinals),
            "chunk_refs": list(self.chunk_refs),
            "unresolved": list(self.unresolved),
            "warnings": list(self.warnings),
            "tokens": [token.as_dict() for token in self.tokens],
        }


def normalize_chunk_ordinal(value: object) -> str:
    """Normalize a numeric chunk ordinal to three digits."""
    text = str(value or "").strip()
    if not ORDINAL_RE.fullmatch(text):
        return ""
    number = int(text)
    if number < 0:
        return ""
    return f"{number:03d}"


def dedupe_preserve_order(values) -> tuple[str, ...]:
    """Return non-empty values without changing order."""
    out: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = str(value or "").strip()
        if text and text not in seen:
            seen.add(text)
            out.append(text)
    return tuple(out)


def split_selector_text(raw_selector: str) -> tuple[str, ...]:
    """Split comma/semicolon/whitespace selector text."""
    parts = re.split(r"[,;\s]+", str(raw_selector or "").strip())
    return tuple(part for part in parts if part)


def token_looks_state_derived(token: str) -> bool:
    """Return whether a selector depends on future state judgement."""
    text = str(token or "").strip().lower().replace("-", "_")
    return any(text == prefix or text.startswith(prefix) for prefix in STATE_DERIVED_SELECTOR_PREFIXES)


def expand_ordinal_range(token: str, *, max_span: int = 500) -> tuple[str, ...] | None:
    """Expand a small ordinal range or return None when not a range."""
    match = ORDINAL_RANGE_RE.fullmatch(str(token or "").strip())
    if not match:
        return None
    start = int(match.group("start"))
    end = int(match.group("end"))
    if start > end or end - start > max_span:
        return ()
    return tuple(normalize_chunk_ordinal(value) for value in range(start, end + 1))


def parse_chunk_selector_token(token: str, *, project_id: str = "") -> tuple[ChunkSelectionToken, ...]:
    """Parse one selector token into one or more normalized tokens."""
    raw = str(token or "").strip()
    if not raw:
        return ()

    expanded = expand_ordinal_range(raw)
    if expanded is not None:
        if not expanded:
            return (ChunkSelectionToken(raw, ChunkSelectorTokenKind.UNKNOWN, warning="invalid_or_too_large_range"),)
        return tuple(
            ChunkSelectionToken(raw=value, kind=ChunkSelectorTokenKind.ORDINAL, normalized=value, ordinal=value)
            for value in expanded
        )

    ordinal = normalize_chunk_ordinal(raw)
    if ordinal:
        return (ChunkSelectionToken(raw, ChunkSelectorTokenKind.ORDINAL, normalized=ordinal, ordinal=ordinal),)

    if token_looks_state_derived(raw):
        return (
            ChunkSelectionToken(
                raw,
                ChunkSelectorTokenKind.STATE_DERIVED_UNSUPPORTED,
                warning="state_derived_selector_requires_future_state_machine",
            ),
        )

    canonical = parse_canonical_conversion_stem(Path(raw).name)
    if canonical:
        warning = ""
        if project_id and canonical.project_id and canonical.project_id != project_id:
            warning = f"wrong_project:{canonical.project_id}"
        return (
            ChunkSelectionToken(
                raw,
                ChunkSelectorTokenKind.CANONICAL_NAME,
                normalized=canonical.canonical_stem,
                ordinal=canonical.ordinal,
                warning=warning,
            ),
        )

    parsed = parse_any_section3_name(Path(raw).name)
    if parsed:
        return (
            ChunkSelectionToken(
                raw,
                ChunkSelectorTokenKind.LEGACY_CHUNK_ID,
                normalized=parsed.canonical_stem,
                ordinal=parsed.ordinal,
                warning="legacy_alias_missing_project_identity",
            ),
        )

    return (ChunkSelectionToken(raw, ChunkSelectorTokenKind.UNKNOWN, warning="unrecognized_selector"),)


def parse_chunk_selector(raw_selector: str, *, project_id: str = "") -> ChunkSelection:
    """Parse explicit chunk selectors without inspecting project files."""
    tokens: list[ChunkSelectionToken] = []
    for raw in split_selector_text(raw_selector):
        tokens.extend(parse_chunk_selector_token(raw, project_id=project_id))

    warnings: list[str] = []
    if any(token.kind == ChunkSelectorTokenKind.ORDINAL for token in tokens) and not str(project_id or "").strip():
        warnings.append("project_context_required_for_numeric_ordinals")
    for token in tokens:
        if token.warning:
            warnings.append(token.warning)
    return ChunkSelection(
        raw_selector=str(raw_selector or ""),
        project_id=str(project_id or "").strip(),
        tokens=tuple(tokens),
        warnings=dedupe_preserve_order(warnings),
    )


def selection_filter_values(raw_selector: str, *, project_id: str = "") -> tuple[str, ...]:
    """Return normalized selector values suitable for legacy --chunks filters."""
    return parse_chunk_selector(raw_selector, project_id=project_id).as_filter_values()


def selection_has_unresolved_tokens(raw_selector: str, *, project_id: str = "") -> bool:
    """Return whether any selector token is not directly usable."""
    return bool(parse_chunk_selector(raw_selector, project_id=project_id).unresolved)
