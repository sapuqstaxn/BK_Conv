"""Pure Section 3 downstream-artifact projection.

This module is deliberately narrower than the legacy Section 3 command
orchestration.  Main (or another caller with custody of the project tree)
supplies *observations*: authoritative identity, already-resolved material
paths/hashes and bounded evidence-candidate observations.  The projector
validates the relation and emits a derived ``section3.downstream_artifact_dock.v0``
projection, or typed blockers.

No filesystem discovery, hashing, path defaulting, file creation, layout
loading, mutation, or Section 4 invocation belongs here.  In particular, the
filename/structure role values below are observations, not producer authority.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any, Iterable, Mapping


SCHEMA_VERSION = "section3.downstream_artifact_dock.v0"
PRODUCER = "section3_downstream_projector"
SELECTION_BASIS = "section3.c4_text_only_single_content_list.v0"
ROLE_BASIS = "filename_and_structure_heuristic"


class DockBlocker(str, Enum):
    """Stable rejection reasons returned by the projector."""

    MISSING_PROJECT_ID = "missing_project_id"
    MISSING_CHUNK_ID = "missing_chunk_id"
    MISSING_AUTHORITATIVE_PARTITION = "missing_authoritative_partition"
    INVALID_SOURCE_PAGE_RANGE = "invalid_source_page_range"
    PROJECT_CHUNK_IDENTITY_MISMATCH = "project_chunk_identity_mismatch"
    LEGACY_AUTHORITY_NOT_ALLOWED = "legacy_authority_not_allowed"
    PATH_OUTSIDE_PROJECT = "path_outside_project"
    MARKDOWN_MISSING = "markdown_missing"
    MARKDOWN_UNREADABLE = "markdown_unreadable"
    MARKDOWN_HASH_UNAVAILABLE = "markdown_hash_unavailable"
    MARKDOWN_ENCODING_UNVERIFIED = "markdown_encoding_unverified"
    EVIDENCE_MANIFEST_MISSING = "evidence_manifest_missing"
    EVIDENCE_MANIFEST_UNREADABLE = "evidence_manifest_unreadable"
    NO_CONTENT_LIST_CANDIDATE = "no_content_list_candidate"
    MULTIPLE_CONTENT_LIST_CANDIDATES = "multiple_content_list_candidates"
    UNSUPPORTED_EVIDENCE_ROLE = "unsupported_evidence_role"
    ROLE_CLASSIFIER_CONFLICT = "role_classifier_conflict"
    ROLE_STRUCTURE_CONFLICT = "role_structure_conflict"
    DUPLICATE_SAME_ROLE_CANDIDATE = "duplicate_same_role_candidate"
    NORMALIZED_BASENAME_COLLISION = "normalized_basename_collision"
    EVIDENCE_JSON_UNREADABLE = "evidence_json_unreadable"
    EVIDENCE_JSON_HASH_UNAVAILABLE = "evidence_json_hash_unavailable"
    PAGE_INDEX_FIELD_MISSING = "page_index_field_missing"
    PAGE_INDEX_BASE_UNPROVEN = "page_index_base_unproven"
    PAGE_INDEX_INVALID = "page_index_invalid"
    PAGE_INDEX_OUT_OF_RANGE = "page_index_out_of_range"
    PAGE_MAPPING_CONTRADICTION = "page_mapping_contradiction"
    NORMALIZED_CHUNK_PATH_MISSING = "normalized_chunk_path_missing"


class DockWarning(str, Enum):
    """Non-blocking capability or provenance limitations."""

    ROLE_IS_HEURISTIC = "role_is_heuristic"
    PAGE_MAP_ABSENT = "page_map_absent"
    COORDINATE_SPACE_UNKNOWN = "coordinate_space_unknown"
    AUTHORITATIVE_PAGE_WITHOUT_EVIDENCE_BLOCK = "authoritative_page_without_evidence_block"
    DIAGNOSTIC_ARTIFACT_DISABLED = "diagnostic_artifact_disabled"
    CONVERSION_RUN_IDENTITY_ABSENT = "conversion_run_identity_absent"


KNOWN_DISABLED_ROLES = frozenset({"middle", "model", "layout", "block_list"})
CONTENT_LIST_ROLES = frozenset({"content_list", "content_list_v2"})
KNOWN_ROLES = CONTENT_LIST_ROLES | KNOWN_DISABLED_ROLES
NESTED_STRUCTURE_KINDS = frozenset({"nested", "nested_page_lists", "page_lists"})
FLAT_STRUCTURE_KINDS = frozenset({"flat", "flat_list"})
FLAT_ZERO_BASED_BASIS = frozenset(
    {
        "fixture_declared_zero_based",
        "producer_declared_zero_based",
        "producer_schema_declared_zero_based",
        "test_only_declared_zero_based",
    }
)


@dataclass(frozen=True)
class Section3IdentityAuthority:
    """Identity and partition facts supplied by an authoritative source."""

    project_id: str = ""
    book_id: str | None = None
    chunk_id: str = ""
    source_page_start: int | None = None
    source_page_end: int | None = None
    source_page_base: int | None = None
    lane: str | None = None
    revision: str | None = None
    origin: str | None = None
    conversion_run_id: str | None = None
    source_pdf_fingerprint: str | None = None
    source_pdf_fingerprint_algorithm: str | None = None
    authority_sources: tuple[str, ...] = ()
    # Only the explicitly marked legacy mechanics fixture may use the
    # compatibility upload manifest in place of the strict partition plan.
    authority_basis: str = ""


@dataclass(frozen=True)
class Section3MaterialObservation:
    """Read-only observations of one resolved normalized package."""

    project_root: str = ""
    normalized_chunk_path: str = ""
    markdown_path: str = ""
    markdown_sha256: str = ""
    markdown_encoding: str = ""
    markdown_read_error: str | None = None
    markdown_readable: bool | None = None
    evidence_manifest_path: str = ""
    evidence_manifest_sha256: str | None = None
    evidence_manifest_schema: str | None = None
    evidence_manifest_read_error: str | None = None
    evidence_manifest_readable: bool | None = None


@dataclass(frozen=True)
class EvidenceJsonObservation:
    """A single already-observed JSON candidate.

    ``filename_role`` and ``structural_role`` are mechanics observations.  The
    projector records their heuristic basis and never treats either as native
    producer metadata.
    """

    path: str = ""
    sha256: str = ""
    filename_role: str | None = None
    structural_role: str | None = None
    structure_kind: str = ""
    page_index_field: str | None = None
    page_index_values: tuple[int, ...] = ()
    page_index_basis: str = ""
    coordinate_declaration: str | None = None
    normalized_basename: str = ""
    read_error: str | None = None


@dataclass(frozen=True)
class DockProjectionPolicy:
    """The deliberately narrow first-trial acceptance profile."""

    schema_version: str = SCHEMA_VERSION
    producer: str = PRODUCER
    selection_basis: str = SELECTION_BASIS
    role_basis: str = ROLE_BASIS
    allowed_roles: tuple[str, ...] = tuple(sorted(CONTENT_LIST_ROLES))
    allow_legacy_fixture: bool = True
    fixture_kind: str = "connector_mechanics"
    workflow_evidence: bool = False
    authority_scope: str = "test_only"


C4_TEXT_ONLY_V0 = DockProjectionPolicy()


@dataclass(frozen=True)
class DockProjectionResult:
    """Validated dock data or a typed, inspectable rejection."""

    status: str
    dock: Mapping[str, Any] | None = None
    blockers: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    text_readiness: str = "blocked"
    evidence_index_readiness: str = "blocked"
    coordinate_readiness: str = "unknown"
    selected_path: str | None = None
    projection_basis_fingerprint: str = ""

    @property
    def accepted(self) -> bool:
        return self.status == "accepted"

    @property
    def blocked(self) -> bool:
        return self.status == "blocked"

    @property
    def projection(self) -> Mapping[str, Any] | None:
        """Compatibility alias for callers that call the result a projection."""

        return self.dock

    @property
    def blocking_reasons(self) -> tuple[str, ...]:
        return self.blockers

    @property
    def warning_codes(self) -> tuple[str, ...]:
        return self.warnings

    def as_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "dock": dict(self.dock) if self.dock is not None else None,
            "blockers": list(self.blockers),
            "warnings": list(self.warnings),
            "text_readiness": self.text_readiness,
            "evidence_index_readiness": self.evidence_index_readiness,
            "coordinate_readiness": self.coordinate_readiness,
            "selected_path": self.selected_path,
            "projection_basis_fingerprint": self.projection_basis_fingerprint,
        }


def _unique(items: Iterable[str]) -> tuple[str, ...]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        value = str(item)
        if value and value not in seen:
            seen.add(value)
            result.append(value)
    return tuple(result)


def _normal_role(value: object) -> str:
    text = str(value or "").strip().lower().replace("-", "_")
    return text


def _normal_structure(value: object) -> str:
    return str(value or "").strip().lower().replace("-", "_")


def _path_inside(project_root: str, candidate: str) -> bool:
    """Lexically check containment without touching the filesystem."""

    if not project_root or not candidate:
        return False
    root_abs = _absolute_path(project_root, "")
    candidate_text = os.fspath(candidate)
    candidate_abs = _absolute_path(root_abs, candidate_text)
    try:
        return os.path.commonpath((root_abs, candidate_abs)) == root_abs
    except (ValueError, OSError):
        # Different Windows drives and malformed paths are outside by default.
        return False


def _absolute_path(base: str, candidate: str) -> str:
    """Normalize a path lexically without resolving links or reading disk."""

    base_abs = os.path.normcase(os.path.abspath(os.fspath(base)))
    if not candidate:
        return base_abs
    candidate_text = os.fspath(candidate)
    if os.path.isabs(candidate_text):
        return os.path.normcase(os.path.abspath(candidate_text))
    return os.path.normcase(os.path.abspath(os.path.join(base_abs, candidate_text)))


def _strict_authority(identity: Section3IdentityAuthority) -> bool:
    names = {Path(str(item).replace("\\", "/")).name.lower() for item in identity.authority_sources}
    return "book_manifest.yaml" in names and "section3_upload_partition_plan.csv" in names


def _legacy_authority(identity: Section3IdentityAuthority) -> bool:
    names = {Path(str(item).replace("\\", "/")).name.lower() for item in identity.authority_sources}
    return (
        identity.authority_basis == "legacy_upload_manifest_fixture"
        and "upload_manifest.csv" in names
    )


def _role_pair(candidate: EvidenceJsonObservation) -> tuple[str, str]:
    return _normal_role(candidate.filename_role), _normal_role(candidate.structural_role)


def _candidate_role(candidate: EvidenceJsonObservation) -> tuple[str, str | None]:
    """Return (role, conflict blocker) from two mechanics observations."""

    filename_role, structural_role = _role_pair(candidate)
    generic = {"", "json"}
    if filename_role not in generic and filename_role not in KNOWN_ROLES:
        return filename_role, DockBlocker.UNSUPPORTED_EVIDENCE_ROLE.value
    if structural_role not in generic and structural_role not in KNOWN_ROLES:
        return structural_role, DockBlocker.UNSUPPORTED_EVIDENCE_ROLE.value
    if filename_role not in generic and structural_role not in generic and filename_role != structural_role:
        return filename_role, DockBlocker.ROLE_CLASSIFIER_CONFLICT.value
    role = structural_role if structural_role not in generic else filename_role
    return role, None


def _candidate_path(candidate: EvidenceJsonObservation) -> str:
    return str(candidate.path or "")


def _page_index_info(
    candidate: EvidenceJsonObservation,
    *,
    source_page_count: int,
) -> tuple[int | None, str, list[str]]:
    """Validate page observations and return (base, basis, blockers)."""

    structure = _normal_structure(candidate.structure_kind)
    values = tuple(candidate.page_index_values or ())
    blockers: list[str] = []
    if not values:
        blockers.append(DockBlocker.PAGE_INDEX_INVALID.value)
    if any(not isinstance(value, int) or isinstance(value, bool) for value in values):
        blockers.append(DockBlocker.PAGE_INDEX_INVALID.value)
    if any(isinstance(value, int) and (value < 0 or value >= source_page_count) for value in values):
        blockers.append(DockBlocker.PAGE_INDEX_OUT_OF_RANGE.value)

    if structure in NESTED_STRUCTURE_KINDS:
        basis = candidate.page_index_basis or "adapter_outer_list_position"
        if basis not in {"adapter_outer_list_position", "nested_page_list_position"}:
            blockers.append(DockBlocker.PAGE_MAPPING_CONTRADICTION.value)
        return 0, basis, _unique(blockers)

    if structure in FLAT_STRUCTURE_KINDS:
        if not candidate.page_index_field:
            blockers.append(DockBlocker.PAGE_INDEX_FIELD_MISSING.value)
        basis = str(candidate.page_index_basis or "")
        if basis in FLAT_ZERO_BASED_BASIS:
            return 0, basis, _unique(blockers)
        blockers.append(DockBlocker.PAGE_INDEX_BASE_UNPROVEN.value)
        return None, basis or "flat_explicit_field_without_public_producer_contract", _unique(blockers)

    blockers.append(DockBlocker.ROLE_STRUCTURE_CONFLICT.value)
    return None, str(candidate.page_index_basis or ""), _unique(blockers)


def _basis_fingerprint(
    identity: Section3IdentityAuthority,
    candidates: tuple[EvidenceJsonObservation, ...],
    policy: DockProjectionPolicy,
) -> str:
    """Return an opaque, non-cryptographic basis label.

    Hashing is intentionally outside this projector.  Main may hash and place a
    receipt around the returned dock later.
    """

    candidate_bits = ";".join(
        f"{c.path}|{c.sha256}|{c.filename_role or ''}|{c.structural_role or ''}"
        for c in candidates
    )
    sources = ",".join(identity.authority_sources)
    return (
        f"{policy.schema_version}|{policy.selection_basis}|project={identity.project_id}"
        f"|chunk={identity.chunk_id}|sources={sources}|candidates={candidate_bits}"
    )


def project_downstream_artifact_dock(
    *,
    identity: Section3IdentityAuthority,
    material: Section3MaterialObservation,
    evidence_candidates: tuple[EvidenceJsonObservation, ...],
    policy: DockProjectionPolicy = C4_TEXT_ONLY_V0,
) -> DockProjectionResult:
    """Project one bounded Section 3 artifact into the downstream dock.

    All values are observations supplied by the caller.  This function never
    opens a path, computes a hash, creates a default, writes a file, or invokes
    Section 4.
    """

    candidates = tuple(evidence_candidates or ())
    blockers: list[str] = []
    warnings: list[str] = [DockWarning.PAGE_MAP_ABSENT.value]
    if not identity.conversion_run_id:
        warnings.append(DockWarning.CONVERSION_RUN_IDENTITY_ABSENT.value)

    # Identity and authority.
    if not str(identity.project_id or "").strip():
        blockers.append(DockBlocker.MISSING_PROJECT_ID.value)
    if not str(identity.chunk_id or "").strip():
        blockers.append(DockBlocker.MISSING_CHUNK_ID.value)
    if identity.source_page_start is None or identity.source_page_end is None or identity.source_page_base is None:
        blockers.append(DockBlocker.MISSING_AUTHORITATIVE_PARTITION.value)
    else:
        try:
            start = int(identity.source_page_start)
            end = int(identity.source_page_end)
            base = int(identity.source_page_base)
        except (TypeError, ValueError):
            start = end = base = 0
        if start < 1 or end < start or base != 1:
            blockers.append(DockBlocker.INVALID_SOURCE_PAGE_RANGE.value)

    strict_authority = _strict_authority(identity)
    legacy_authority = _legacy_authority(identity)
    legacy_allowed = (
        legacy_authority
        and policy.allow_legacy_fixture
        and policy.fixture_kind == "connector_mechanics"
        and not policy.workflow_evidence
        and policy.authority_scope == "test_only"
    )
    if not strict_authority:
        if not legacy_allowed:
            if legacy_authority:
                blockers.append(DockBlocker.LEGACY_AUTHORITY_NOT_ALLOWED.value)
            else:
                blockers.append(DockBlocker.MISSING_AUTHORITATIVE_PARTITION.value)

    # Material observations.  These checks are lexical/declared-value checks;
    # they deliberately do not test existence or calculate hashes.
    root = str(material.project_root or "")
    if not material.normalized_chunk_path:
        blockers.append(DockBlocker.NORMALIZED_CHUNK_PATH_MISSING.value)
    elif not _path_inside(root, material.normalized_chunk_path):
        blockers.append(DockBlocker.PATH_OUTSIDE_PROJECT.value)
    if not material.markdown_path:
        blockers.append(DockBlocker.MARKDOWN_MISSING.value)
    elif not _path_inside(root, material.markdown_path):
        blockers.append(DockBlocker.PATH_OUTSIDE_PROJECT.value)
    if not str(material.markdown_sha256 or "").strip():
        blockers.append(DockBlocker.MARKDOWN_HASH_UNAVAILABLE.value)
    if str(material.markdown_encoding or "").strip().lower() in {"", "unknown", "unverified", "none"}:
        blockers.append(DockBlocker.MARKDOWN_ENCODING_UNVERIFIED.value)
    if material.markdown_read_error or material.markdown_readable is False:
        blockers.append(DockBlocker.MARKDOWN_UNREADABLE.value)
    if not material.evidence_manifest_path:
        blockers.append(DockBlocker.EVIDENCE_MANIFEST_MISSING.value)
    elif not _path_inside(root, material.evidence_manifest_path):
        blockers.append(DockBlocker.PATH_OUTSIDE_PROJECT.value)
    if material.evidence_manifest_read_error or material.evidence_manifest_readable is False:
        blockers.append(DockBlocker.EVIDENCE_MANIFEST_UNREADABLE.value)

    # The resolved normalized package should retain the registered chunk in its
    # path.  This is a conservative relation check, not a filename authority.
    if identity.chunk_id and material.normalized_chunk_path:
        normalized_path = str(material.normalized_chunk_path).replace("\\", "/").lower()
        if identity.chunk_id.lower() not in normalized_path:
            blockers.append(DockBlocker.PROJECT_CHUNK_IDENTITY_MISMATCH.value)

    # Candidate observations and role/structure checks.
    candidate_rows: list[dict[str, Any]] = []
    content_indices: list[int] = []
    normalized_names: dict[str, list[int]] = {}
    for index, candidate in enumerate(candidates):
        path = _candidate_path(candidate)
        filename_role, structural_role = _role_pair(candidate)
        role, role_error = _candidate_role(candidate)
        row_blockers: list[str] = []
        if not _path_inside(root, path):
            row_blockers.append(DockBlocker.PATH_OUTSIDE_PROJECT.value)
        if root and material.normalized_chunk_path and path:
            normalized_abs = _absolute_path(root, material.normalized_chunk_path)
            candidate_abs = _absolute_path(root, path)
            try:
                in_chunk = os.path.commonpath((normalized_abs, candidate_abs)) == normalized_abs
            except (ValueError, OSError):
                in_chunk = False
            if not in_chunk:
                row_blockers.append(DockBlocker.PROJECT_CHUNK_IDENTITY_MISMATCH.value)
        if not str(candidate.sha256 or "").strip():
            row_blockers.append(DockBlocker.EVIDENCE_JSON_HASH_UNAVAILABLE.value)
        if candidate.read_error:
            row_blockers.append(DockBlocker.EVIDENCE_JSON_UNREADABLE.value)
        if role_error:
            row_blockers.append(role_error)
        if role in CONTENT_LIST_ROLES:
            content_indices.append(index)
            if role not in {_normal_role(item) for item in policy.allowed_roles}:
                row_blockers.append(DockBlocker.UNSUPPORTED_EVIDENCE_ROLE.value)
            if _normal_structure(candidate.structure_kind) not in NESTED_STRUCTURE_KINDS | FLAT_STRUCTURE_KINDS:
                row_blockers.append(DockBlocker.ROLE_STRUCTURE_CONFLICT.value)
        elif role not in KNOWN_DISABLED_ROLES:
            row_blockers.append(DockBlocker.UNSUPPORTED_EVIDENCE_ROLE.value)

        # The resolver supplies this normalized value.  Do not derive a
        # semantic basename from a path here: path defaulting/discovery belongs
        # outside the projector.
        basename = str(candidate.normalized_basename or "").strip().lower()
        if basename:
            normalized_names.setdefault(basename, []).append(index)
        candidate_rows.append(
            {
                "path": path,
                "sha256": candidate.sha256,
                "role": role or None,
                "role_basis": policy.role_basis if role else None,
                "include_in_index": False,
                "selection_basis": policy.selection_basis,
                "selection_status": (
                    "blocked"
                    if row_blockers
                    else ("candidate" if role in CONTENT_LIST_ROLES else "disabled")
                ),
                "page_index_field": candidate.page_index_field,
                "page_index_base": None,
                "page_index_basis": candidate.page_index_basis or None,
                "coordinate_space": candidate.coordinate_declaration or "unknown",
                "blocking_reasons": list(_unique(row_blockers)),
            }
        )

    for basename, indices in normalized_names.items():
        if len(indices) > 1:
            blockers.append(DockBlocker.NORMALIZED_BASENAME_COLLISION.value)
            for index in indices:
                candidate_rows[index]["blocking_reasons"] = list(
                    _unique([*candidate_rows[index]["blocking_reasons"], DockBlocker.NORMALIZED_BASENAME_COLLISION.value])
                )

    # Unknown/unsupported candidates are never silently discarded.  Known
    # middle/model/layout/block-list files are represented as disabled rows.
    for row in candidate_rows:
        for reason in row["blocking_reasons"]:
            if reason in {
                DockBlocker.PROJECT_CHUNK_IDENTITY_MISMATCH.value,
                DockBlocker.PATH_OUTSIDE_PROJECT.value,
                DockBlocker.EVIDENCE_JSON_HASH_UNAVAILABLE.value,
                DockBlocker.EVIDENCE_JSON_UNREADABLE.value,
                DockBlocker.UNSUPPORTED_EVIDENCE_ROLE.value,
                DockBlocker.ROLE_CLASSIFIER_CONFLICT.value,
                DockBlocker.ROLE_STRUCTURE_CONFLICT.value,
            }:
                blockers.append(reason)

    selected_index: int | None = None
    content_count = len(content_indices)
    if content_count == 0:
        blockers.append(DockBlocker.NO_CONTENT_LIST_CANDIDATE.value)
    elif content_count > 1:
        blockers.append(DockBlocker.MULTIPLE_CONTENT_LIST_CANDIDATES.value)
        roles = [candidate_rows[index]["role"] for index in content_indices]
        if len(roles) != len(set(roles)):
            blockers.append(DockBlocker.DUPLICATE_SAME_ROLE_CANDIDATE.value)
    else:
        selected_index = content_indices[0]

    source_page_count = 0
    if identity.source_page_start is not None and identity.source_page_end is not None:
        try:
            source_page_count = int(identity.source_page_end) - int(identity.source_page_start) + 1
        except (TypeError, ValueError):
            source_page_count = 0

    selected_path: str | None = None
    selected_page_base: int | None = None
    selected_page_basis = ""
    if selected_index is not None:
        selected = candidates[selected_index]
        selected_path = selected.path
        selected_page_base, selected_page_basis, page_blockers = _page_index_info(
            selected,
            source_page_count=max(source_page_count, 0),
        )
        blockers.extend(page_blockers)
        candidate_rows[selected_index]["include_in_index"] = not page_blockers and not candidate_rows[selected_index]["blocking_reasons"]
        candidate_rows[selected_index]["selection_status"] = "selected" if candidate_rows[selected_index]["include_in_index"] else "blocked"
        candidate_rows[selected_index]["page_index_base"] = selected_page_base
        candidate_rows[selected_index]["page_index_basis"] = selected_page_basis or None
        candidate_rows[selected_index]["blocking_reasons"] = list(
            _unique([*candidate_rows[selected_index]["blocking_reasons"], *page_blockers])
        )
        if candidate_rows[selected_index]["include_in_index"]:
            warnings.append(DockWarning.ROLE_IS_HEURISTIC.value)
        if str(selected.coordinate_declaration or "").strip().lower() in {"", "unknown", "unverified", "none"}:
            warnings.append(DockWarning.COORDINATE_SPACE_UNKNOWN.value)
    else:
        selected_page_base = None

    if selected_index is not None and not candidate_rows[selected_index]["include_in_index"]:
        warnings.append(DockWarning.AUTHORITATIVE_PAGE_WITHOUT_EVIDENCE_BLOCK.value)
    elif selected_index is None:
        warnings.append(DockWarning.AUTHORITATIVE_PAGE_WITHOUT_EVIDENCE_BLOCK.value)

    blockers_tuple = _unique(blockers)
    warnings_tuple = _unique(warnings)

    # A rejected projection never advertises an index-enabled candidate.  The
    # observations remain in the dock for diagnosis, but a caller must not
    # mistake a partially formed row for an accepted Section 3 selection.
    if blockers_tuple:
        for row in candidate_rows:
            if row["include_in_index"]:
                row["include_in_index"] = False
                row["selection_status"] = "blocked"

    text_blocker_values = {
        DockBlocker.MISSING_PROJECT_ID.value,
        DockBlocker.MISSING_CHUNK_ID.value,
        DockBlocker.MISSING_AUTHORITATIVE_PARTITION.value,
        DockBlocker.INVALID_SOURCE_PAGE_RANGE.value,
        DockBlocker.PROJECT_CHUNK_IDENTITY_MISMATCH.value,
        DockBlocker.LEGACY_AUTHORITY_NOT_ALLOWED.value,
        DockBlocker.PATH_OUTSIDE_PROJECT.value,
        DockBlocker.NORMALIZED_CHUNK_PATH_MISSING.value,
        DockBlocker.MARKDOWN_MISSING.value,
        DockBlocker.MARKDOWN_UNREADABLE.value,
        DockBlocker.MARKDOWN_HASH_UNAVAILABLE.value,
        DockBlocker.MARKDOWN_ENCODING_UNVERIFIED.value,
        DockBlocker.EVIDENCE_MANIFEST_MISSING.value,
        DockBlocker.EVIDENCE_MANIFEST_UNREADABLE.value,
    }
    evidence_blocker_values = {
        DockBlocker.NO_CONTENT_LIST_CANDIDATE.value,
        DockBlocker.MULTIPLE_CONTENT_LIST_CANDIDATES.value,
        DockBlocker.UNSUPPORTED_EVIDENCE_ROLE.value,
        DockBlocker.ROLE_CLASSIFIER_CONFLICT.value,
        DockBlocker.ROLE_STRUCTURE_CONFLICT.value,
        DockBlocker.DUPLICATE_SAME_ROLE_CANDIDATE.value,
        DockBlocker.NORMALIZED_BASENAME_COLLISION.value,
        DockBlocker.EVIDENCE_JSON_UNREADABLE.value,
        DockBlocker.EVIDENCE_JSON_HASH_UNAVAILABLE.value,
        DockBlocker.PAGE_INDEX_FIELD_MISSING.value,
        DockBlocker.PAGE_INDEX_BASE_UNPROVEN.value,
        DockBlocker.PAGE_INDEX_INVALID.value,
        DockBlocker.PAGE_INDEX_OUT_OF_RANGE.value,
        DockBlocker.PAGE_MAPPING_CONTRADICTION.value,
    }
    text_ready = not any(reason in text_blocker_values for reason in blockers_tuple)
    evidence_ready = selected_index is not None and candidate_rows[selected_index]["include_in_index"] and not any(
        reason in evidence_blocker_values for reason in blockers_tuple
    )
    text_readiness = "ready" if text_ready else "blocked"
    evidence_index_readiness = "ready" if evidence_ready else "blocked"
    if selected_index is None or not evidence_ready:
        coordinate_readiness = "blocked"
    elif candidates[selected_index].coordinate_declaration and str(candidates[selected_index].coordinate_declaration).strip().lower() not in {
        "unknown",
        "unverified",
        "none",
    }:
        coordinate_readiness = "ready"
    else:
        coordinate_readiness = "unknown"

    basis_fingerprint = _basis_fingerprint(identity, candidates, policy)
    dock: dict[str, Any] = {
        "schema_version": policy.schema_version,
        "producer": policy.producer,
        "implementation_status": "validated" if not blockers_tuple else "blocked",
        "project_id": identity.project_id,
        "book_id": identity.book_id,
        "chunk_id": identity.chunk_id,
        "evidence_unit_id": identity.chunk_id,
        "evidence_unit_id_basis": "chunk_id_alias",
        "source_page_start": identity.source_page_start,
        "source_page_end": identity.source_page_end,
        "source_page_base": identity.source_page_base,
        "lane": identity.lane,
        "revision": identity.revision,
        "origin": identity.origin,
        "conversion_run_id": identity.conversion_run_id,
        "source_pdf_fingerprint": identity.source_pdf_fingerprint,
        "source_pdf_fingerprint_algorithm": identity.source_pdf_fingerprint_algorithm,
        "authority_basis": identity.authority_basis or None,
        "authority_sources": list(identity.authority_sources),
        "fixture_kind": policy.fixture_kind,
        "workflow_evidence": policy.workflow_evidence,
        "authority_scope": policy.authority_scope,
        "normalized_chunk_path": material.normalized_chunk_path,
        "markdown_path": material.markdown_path,
        "markdown_sha256": material.markdown_sha256,
        "markdown_encoding": material.markdown_encoding,
        "markdown_read_error": material.markdown_read_error,
        "evidence_manifest_path": material.evidence_manifest_path,
        "evidence_manifest_sha256": material.evidence_manifest_sha256,
        "evidence_manifest_schema": material.evidence_manifest_schema,
        "evidence_manifest_read_error": material.evidence_manifest_read_error,
        "evidence_json": candidate_rows,
        "text_readiness": text_readiness,
        "evidence_index_readiness": evidence_index_readiness,
        "coordinate_readiness": coordinate_readiness,
        "blocking_reasons": list(blockers_tuple),
        "warning_codes": list(warnings_tuple),
        "projection_basis_fingerprint": basis_fingerprint,
        "page_map_path": "",
        "page_map_id": "",
        "coordinate_declarations": {
            "source_pdf_page_base": identity.source_page_base,
            "page_index_base": selected_page_base,
            "coordinate_space": (
                candidates[selected_index].coordinate_declaration
                if selected_index is not None and candidates[selected_index].coordinate_declaration
                else "unknown"
            ),
        },
        "coordinate_space": (
            candidates[selected_index].coordinate_declaration
            if selected_index is not None and candidates[selected_index].coordinate_declaration
            else "unknown"
        ),
        "capabilities": {
            "converted_markdown_available": text_readiness == "ready",
            "evidence_json_available": evidence_index_readiness == "ready",
            "page_map_available": False,
            "coordinates_available": coordinate_readiness == "ready",
        },
    }

    return DockProjectionResult(
        status="accepted" if not blockers_tuple else "blocked",
        dock=dock,
        blockers=blockers_tuple,
        warnings=warnings_tuple,
        text_readiness=text_readiness,
        evidence_index_readiness=evidence_index_readiness,
        coordinate_readiness=coordinate_readiness,
        selected_path=selected_path if selected_index is not None else None,
        projection_basis_fingerprint=basis_fingerprint,
    )


__all__ = [
    "C4_TEXT_ONLY_V0",
    "CONTENT_LIST_ROLES",
    "DockBlocker",
    "DockProjectionPolicy",
    "DockProjectionResult",
    "DockWarning",
    "EvidenceJsonObservation",
    "KNOWN_DISABLED_ROLES",
    "PRODUCER",
    "ROLE_BASIS",
    "SCHEMA_VERSION",
    "SELECTION_BASIS",
    "Section3IdentityAuthority",
    "Section3MaterialObservation",
    "project_downstream_artifact_dock",
]
