"""Return/download nomenclature gates for Section 3 recovery routing.

Architecture.10 classifies return/download names before recovery routing can
recommend normalization or refetch work. It does not rename files or move
evidence packages.

Legacy handles:
- S3-LH-032: downloaded API return naming is not yet canonicalized.
- S3-LH-033: normalized evidence folder naming may inherit legacy chunk names.
- S3-LH-034: retry/repartition returns need revision identity.
- S3-LH-035: return item image IDs may not be project/chunk scoped.
- S3-LH-036: canonical target derivation should be observable before rename.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from .lanes import ConversionLane
from .models import FileNomenclature, PageRange
from .naming import (
    format_canonical_conversion_stem,
    normalize_project_id,
    parse_canonical_conversion_stem,
    parse_legacy_chunk_name,
    parse_page_range_handle,
)


class ReturnNomenclatureState(StrEnum):
    """Observed naming state for a return/download/evidence object."""

    CANONICAL = "canonical"
    LEGACY_ALIAS = "legacy_alias"
    MISSING_PROJECT_IDENTITY = "missing_project_identity"
    MISSING_CHUNK_IDENTITY = "missing_chunk_identity"
    RETRY_REVISION_AMBIGUOUS = "retry_revision_ambiguous"
    RETURN_KIND_AMBIGUOUS = "return_kind_ambiguous"
    WRONG_PROJECT = "wrong_project"
    UNPARSEABLE = "unparseable"
    UNKNOWN = "unknown"


class ReturnNomenclatureGate(StrEnum):
    """Non-mutating naming gate used by recovery routing."""

    NONE = "none"
    CANONICAL_TARGET_AVAILABLE = "canonical_target_available"
    ALIAS_RECORD_REQUIRED = "alias_record_required"
    NOMENCLATURE_REVIEW_REQUIRED = "nomenclature_review_required"
    CANONICAL_TARGET_MISSING = "canonical_target_missing"


@dataclass(frozen=True)
class ReturnNomenclatureCheck:
    """Result of checking an observed return/download name."""

    state: ReturnNomenclatureState
    gate: ReturnNomenclatureGate
    observed_name: str = ""
    observed_project_id: str = ""
    observed_object_kind: str = ""
    observed_revision: str = ""
    expected_project_id: str = ""
    expected_object_kind: str = "return"
    expected_canonical_stem: str = ""
    reason_code: str = ""
    handles: tuple[str, ...] = ()
    notes: str = ""

    @property
    def automation_blocked(self) -> bool:
        """Return whether this naming state blocks automation."""
        return self.gate in {
            ReturnNomenclatureGate.NOMENCLATURE_REVIEW_REQUIRED,
            ReturnNomenclatureGate.CANONICAL_TARGET_MISSING,
        }

    def as_report_row(self) -> dict[str, str]:
        """Return compact values for docs/tests/future preview reports."""
        return {
            "observed_name": self.observed_name,
            "state": self.state.value,
            "gate": self.gate.value,
            "observed_project_id": self.observed_project_id,
            "observed_object_kind": self.observed_object_kind,
            "observed_revision": self.observed_revision,
            "expected_project_id": self.expected_project_id,
            "expected_object_kind": self.expected_object_kind,
            "expected_canonical_stem": self.expected_canonical_stem,
            "automation_blocked": "yes" if self.automation_blocked else "no",
            "reason_code": self.reason_code,
            "handles": ";".join(self.handles),
            "notes": self.notes,
        }


def _path_name(value: object) -> str:
    """Return only the final path component for nomenclature parsing."""
    text = str(value or "").strip()
    return Path(text).name if text else ""


def _coerce_page_range(value: PageRange | tuple[int, int] | str | None) -> PageRange | None:
    """Coerce a page-range handle/tuple into a PageRange."""
    if isinstance(value, PageRange):
        return value
    if isinstance(value, tuple) and len(value) == 2:
        try:
            return PageRange(int(value[0]), int(value[1]))
        except Exception:
            return None
    if isinstance(value, str):
        return parse_page_range_handle(value)
    return None


def expected_canonical_stem(
    *,
    project_id: str,
    object_kind: str,
    ordinal: str,
    page_range: PageRange | tuple[int, int] | str,
    lane: ConversionLane | str = ConversionLane.API_MANAGED,
    revision: str = "r01",
) -> str:
    """Build a canonical Section 3 target stem when identity is sufficient."""
    coerced = _coerce_page_range(page_range)
    if not project_id or not ordinal or coerced is None:
        return ""
    return format_canonical_conversion_stem(
        project_id=project_id,
        object_kind=object_kind,
        ordinal=str(ordinal).zfill(3) if str(ordinal).strip().isdigit() else str(ordinal),
        page_range=coerced,
        lane=lane,
        revision=revision or "r01",
    )


def expected_return_stem(
    *,
    project_id: str,
    ordinal: str,
    page_range: PageRange | tuple[int, int] | str,
    lane: ConversionLane | str = ConversionLane.API_MANAGED,
    revision: str = "r01",
) -> str:
    """Build the canonical return object stem."""
    return expected_canonical_stem(
        project_id=project_id,
        object_kind="return",
        ordinal=ordinal,
        page_range=page_range,
        lane=lane,
        revision=revision,
    )


def expected_evidence_stem(
    *,
    project_id: str,
    ordinal: str,
    page_range: PageRange | tuple[int, int] | str,
    lane: ConversionLane | str = ConversionLane.API_MANAGED,
    revision: str = "r01",
) -> str:
    """Build the canonical normalized evidence object stem."""
    return expected_canonical_stem(
        project_id=project_id,
        object_kind="evidence",
        ordinal=ordinal,
        page_range=page_range,
        lane=lane,
        revision=revision,
    )


def return_nomenclature_target_row(
    *,
    project_id: str,
    ordinal: str,
    page_range: PageRange | tuple[int, int] | str,
    lane: ConversionLane | str = ConversionLane.API_MANAGED,
    revision: str = "r01",
) -> dict[str, str]:
    """Return proposed canonical target names for future rename/adoption previews."""
    chunk = expected_canonical_stem(
        project_id=project_id,
        object_kind="chunk",
        ordinal=ordinal,
        page_range=page_range,
        lane=lane,
        revision=revision,
    )
    ret = expected_return_stem(
        project_id=project_id,
        ordinal=ordinal,
        page_range=page_range,
        lane=lane,
        revision=revision,
    )
    evidence = expected_evidence_stem(
        project_id=project_id,
        ordinal=ordinal,
        page_range=page_range,
        lane=lane,
        revision=revision,
    )
    return {
        "project_id": normalize_project_id(project_id),
        "ordinal": str(ordinal).zfill(3) if str(ordinal).strip().isdigit() else str(ordinal),
        "page_range": _coerce_page_range(page_range).handle if _coerce_page_range(page_range) else "",
        "lane": str(lane.value if isinstance(lane, ConversionLane) else lane or ConversionLane.API_MANAGED.value),
        "revision": revision or "r01",
        "chunk_pdf": f"{chunk}.pdf" if chunk else "",
        "return_zip": f"{ret}.zip" if ret else "",
        "evidence_folder": evidence,
        "status": "proposal_only_no_rename",
        "handles": "S3-LH-032;S3-LH-033;S3-LH-034;S3-LH-036",
    }


def _expected_from_observed_or_inputs(
    *,
    parsed: FileNomenclature | None,
    project_id: str,
    expected_object_kind: str,
    ordinal: str,
    page_range: PageRange | tuple[int, int] | str | None,
    lane: ConversionLane | str,
    revision: str,
) -> str:
    observed_ordinal = ordinal or (parsed.ordinal if parsed else "")
    observed_range = _coerce_page_range(page_range) or (parsed.page_range if parsed else None)
    return expected_canonical_stem(
        project_id=project_id,
        object_kind=expected_object_kind,
        ordinal=observed_ordinal,
        page_range=observed_range,
        lane=lane or (parsed.lane if parsed else ConversionLane.API_MANAGED),
        revision=revision or (parsed.revision if parsed else "r01") or "r01",
    )


def classify_return_nomenclature(
    observed_name: object = "",
    *,
    project_id: str = "",
    expected_object_kind: str = "return",
    ordinal: str = "",
    page_range: PageRange | tuple[int, int] | str | None = None,
    lane: ConversionLane | str = ConversionLane.API_MANAGED,
    revision: str = "r01",
    retry_or_repartition: bool = False,
) -> ReturnNomenclatureCheck:
    """Classify return/download/evidence naming without renaming files."""
    name = _path_name(observed_name)
    expected_project = normalize_project_id(project_id) if project_id else ""
    expected_kind = str(expected_object_kind or "return").strip().lower()
    expected_stem = expected_canonical_stem(
        project_id=project_id,
        object_kind=expected_kind,
        ordinal=ordinal,
        page_range=page_range,
        lane=lane,
        revision=revision,
    )

    if not name:
        gate = ReturnNomenclatureGate.CANONICAL_TARGET_AVAILABLE if expected_stem else ReturnNomenclatureGate.CANONICAL_TARGET_MISSING
        return ReturnNomenclatureCheck(
            state=ReturnNomenclatureState.UNKNOWN,
            gate=gate,
            expected_project_id=expected_project,
            expected_object_kind=expected_kind,
            expected_canonical_stem=expected_stem,
            reason_code="NO_OBSERVED_NAME_CANONICAL_TARGET_DERIVED" if expected_stem else "NO_OBSERVED_NAME_INSUFFICIENT_IDENTITY",
            handles=("S3-LH-032", "S3-LH-036"),
            notes="Architecture.10 only derives target names; it does not rename.",
        )

    canonical = parse_canonical_conversion_stem(name)
    if canonical is not None:
        derived_expected = _expected_from_observed_or_inputs(
            parsed=canonical,
            project_id=project_id or canonical.project_id,
            expected_object_kind=expected_kind,
            ordinal=ordinal,
            page_range=page_range,
            lane=lane or canonical.lane,
            revision=revision or canonical.revision,
        )
        observed_project = canonical.project_id
        if expected_project and observed_project != expected_project:
            return ReturnNomenclatureCheck(
                state=ReturnNomenclatureState.WRONG_PROJECT,
                gate=ReturnNomenclatureGate.NOMENCLATURE_REVIEW_REQUIRED,
                observed_name=name,
                observed_project_id=observed_project,
                observed_object_kind=canonical.object_kind,
                observed_revision=canonical.revision,
                expected_project_id=expected_project,
                expected_object_kind=expected_kind,
                expected_canonical_stem=derived_expected,
                reason_code="CANONICAL_NAME_WRONG_PROJECT",
                handles=("S3-LH-036",),
            )
        if canonical.object_kind != expected_kind:
            return ReturnNomenclatureCheck(
                state=ReturnNomenclatureState.RETURN_KIND_AMBIGUOUS,
                gate=ReturnNomenclatureGate.NOMENCLATURE_REVIEW_REQUIRED,
                observed_name=name,
                observed_project_id=observed_project,
                observed_object_kind=canonical.object_kind,
                observed_revision=canonical.revision,
                expected_project_id=expected_project,
                expected_object_kind=expected_kind,
                expected_canonical_stem=derived_expected,
                reason_code="CANONICAL_OBJECT_KIND_MISMATCH",
                handles=("S3-LH-032", "S3-LH-033", "S3-LH-036"),
            )
        if not canonical.ordinal:
            return ReturnNomenclatureCheck(
                state=ReturnNomenclatureState.MISSING_CHUNK_IDENTITY,
                gate=ReturnNomenclatureGate.NOMENCLATURE_REVIEW_REQUIRED,
                observed_name=name,
                observed_project_id=observed_project,
                observed_object_kind=canonical.object_kind,
                observed_revision=canonical.revision,
                expected_project_id=expected_project,
                expected_object_kind=expected_kind,
                expected_canonical_stem=derived_expected,
                reason_code="CANONICAL_NAME_MISSING_ORDINAL",
                handles=("S3-LH-032", "S3-LH-035", "S3-LH-036"),
            )
        expected_revision = revision or "r01"
        if retry_or_repartition and (canonical.revision in {"", "r01"} or canonical.revision != expected_revision):
            return ReturnNomenclatureCheck(
                state=ReturnNomenclatureState.RETRY_REVISION_AMBIGUOUS,
                gate=ReturnNomenclatureGate.NOMENCLATURE_REVIEW_REQUIRED,
                observed_name=name,
                observed_project_id=observed_project,
                observed_object_kind=canonical.object_kind,
                observed_revision=canonical.revision,
                expected_project_id=expected_project,
                expected_object_kind=expected_kind,
                expected_canonical_stem=derived_expected,
                reason_code="RETRY_OR_REPARTITION_REVISION_AMBIGUOUS",
                handles=("S3-LH-034", "S3-LH-036"),
            )
        return ReturnNomenclatureCheck(
            state=ReturnNomenclatureState.CANONICAL,
            gate=ReturnNomenclatureGate.NONE,
            observed_name=name,
            observed_project_id=observed_project,
            observed_object_kind=canonical.object_kind,
            observed_revision=canonical.revision,
            expected_project_id=expected_project,
            expected_object_kind=expected_kind,
            expected_canonical_stem=derived_expected,
            reason_code="CANONICAL_RETURN_NOMENCLATURE",
        )

    legacy = parse_legacy_chunk_name(name)
    if legacy is not None:
        derived_expected = _expected_from_observed_or_inputs(
            parsed=legacy,
            project_id=project_id,
            expected_object_kind=expected_kind,
            ordinal=ordinal,
            page_range=page_range,
            lane=lane,
            revision=revision,
        )
        state = ReturnNomenclatureState.LEGACY_ALIAS if project_id else ReturnNomenclatureState.MISSING_PROJECT_IDENTITY
        return ReturnNomenclatureCheck(
            state=state,
            gate=ReturnNomenclatureGate.ALIAS_RECORD_REQUIRED,
            observed_name=name,
            observed_object_kind=legacy.object_kind,
            observed_revision=legacy.revision,
            expected_project_id=expected_project,
            expected_object_kind=expected_kind,
            expected_canonical_stem=derived_expected,
            reason_code="LEGACY_ALIAS_ACCEPTED_CANONICAL_TARGET_SHOULD_BE_RECORDED",
            handles=("S3-LH-032", "S3-LH-033", "S3-LH-036"),
            notes="Accepted for compatibility; future normalization should record canonical alias.",
        )

    parsed_range = parse_page_range_handle(name)
    if parsed_range is not None:
        derived_expected = expected_canonical_stem(
            project_id=project_id,
            object_kind=expected_kind,
            ordinal=ordinal,
            page_range=page_range or parsed_range,
            lane=lane,
            revision=revision,
        )
        return ReturnNomenclatureCheck(
            state=ReturnNomenclatureState.MISSING_CHUNK_IDENTITY,
            gate=ReturnNomenclatureGate.NOMENCLATURE_REVIEW_REQUIRED,
            observed_name=name,
            expected_project_id=expected_project,
            expected_object_kind=expected_kind,
            expected_canonical_stem=derived_expected,
            reason_code="PAGE_RANGE_PRESENT_BUT_CHUNK_IDENTITY_MISSING",
            handles=("S3-LH-032", "S3-LH-035", "S3-LH-036"),
        )

    return ReturnNomenclatureCheck(
        state=ReturnNomenclatureState.UNPARSEABLE,
        gate=ReturnNomenclatureGate.NOMENCLATURE_REVIEW_REQUIRED,
        observed_name=name,
        expected_project_id=expected_project,
        expected_object_kind=expected_kind,
        expected_canonical_stem=expected_stem,
        reason_code="RETURN_NAME_UNPARSEABLE",
        handles=("S3-LH-032", "S3-LH-036"),
    )


def return_nomenclature_state_rows() -> list[dict[str, str]]:
    """Return the state vocabulary as compact rows."""
    descriptions = {
        ReturnNomenclatureState.CANONICAL: "Observed name already follows canonical Section 3 return/evidence nomenclature.",
        ReturnNomenclatureState.LEGACY_ALIAS: "Observed legacy chunk-style name is accepted as an alias.",
        ReturnNomenclatureState.MISSING_PROJECT_IDENTITY: "Observed name lacks project identity.",
        ReturnNomenclatureState.MISSING_CHUNK_IDENTITY: "Observed name lacks chunk/ordinal identity.",
        ReturnNomenclatureState.RETRY_REVISION_AMBIGUOUS: "Retry/repartition naming does not identify the intended revision.",
        ReturnNomenclatureState.RETURN_KIND_AMBIGUOUS: "Observed canonical object kind does not match expected return/evidence kind.",
        ReturnNomenclatureState.WRONG_PROJECT: "Observed canonical/project-scoped name belongs to another project.",
        ReturnNomenclatureState.UNPARSEABLE: "Observed name cannot be parsed as canonical or known legacy name.",
        ReturnNomenclatureState.UNKNOWN: "No observed name is available yet.",
    }
    return [
        {
            "state": state.value,
            "description": descriptions[state],
        }
        for state in ReturnNomenclatureState
    ]


def return_nomenclature_gate_rows() -> list[dict[str, str]]:
    """Return the gate vocabulary as compact rows."""
    descriptions = {
        ReturnNomenclatureGate.NONE: "No nomenclature gate blocks the recommendation.",
        ReturnNomenclatureGate.CANONICAL_TARGET_AVAILABLE: "No observed name yet, but a canonical target can be derived.",
        ReturnNomenclatureGate.ALIAS_RECORD_REQUIRED: "Legacy alias is accepted but should be recorded before migration.",
        ReturnNomenclatureGate.NOMENCLATURE_REVIEW_REQUIRED: "Observed name is ambiguous or unsafe for automation.",
        ReturnNomenclatureGate.CANONICAL_TARGET_MISSING: "Not enough identity is available to derive a canonical target.",
    }
    return [
        {
            "gate": gate.value,
            "description": descriptions[gate],
        }
        for gate in ReturnNomenclatureGate
    ]
