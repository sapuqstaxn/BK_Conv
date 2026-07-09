"""Patchable dry-run profiles for Section 3 API recovery previews.

Architecture.11 keeps the preview profile separate from the state routing
contract so future patches can swap judgement presentation without rewriting a
large state-machine object.

Legacy handles:
- S3-LH-037: dry-run preview is advisory, not a command queue.
- S3-LH-038: state-decision presentation must remain profile-switchable.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Mapping


class ApiRecoveryPreviewMode(StrEnum):
    """How a preview profile presents recovery routing."""

    OBSERVE_ONLY = "observe_only"
    RECOMMEND_DRY_RUN = "recommend_dry_run"
    ROUTING_EXPERIMENT = "routing_experiment"


@dataclass(frozen=True)
class ApiRecoveryPreviewProfile:
    """Switchable dry-run preview policy.

    The profile is intentionally small. It describes how recommendations should
    be presented; it does not own the state-machine rules themselves.
    """

    name: str
    version: str = "v1"
    status: str = "prototype"
    mode: ApiRecoveryPreviewMode = ApiRecoveryPreviewMode.RECOMMEND_DRY_RUN
    description: str = ""
    state_decision_authority: str = "prototype_only"
    emits_command_queue: bool = False
    permits_mutation: bool = False
    permits_token_spend: bool = False
    show_operations: bool = True
    show_nomenclature_gate: bool = True
    handles: tuple[str, ...] = ("S3-LH-037", "S3-LH-038")
    notes: str = ""

    def as_report_row(self) -> dict[str, str]:
        """Return compact profile metadata for preview reports/docs."""
        return {
            "profile_name": self.name,
            "profile_version": self.version,
            "profile_status": self.status,
            "mode": self.mode.value,
            "state_decision_authority": self.state_decision_authority,
            "emits_command_queue": yes_no(self.emits_command_queue),
            "permits_mutation": yes_no(self.permits_mutation),
            "permits_token_spend": yes_no(self.permits_token_spend),
            "show_operations": yes_no(self.show_operations),
            "show_nomenclature_gate": yes_no(self.show_nomenclature_gate),
            "handles": ";".join(self.handles),
            "description": self.description,
            "notes": self.notes,
        }


def yes_no(value: bool) -> str:
    """Return stable yes/no strings for compact report rows."""
    return "yes" if value else "no"


def _bool_from_mapping(value: object, default: bool = False) -> bool:
    if value is None:
        return default
    text = str(value).strip().lower()
    if text in {"yes", "true", "1", "y", "on"}:
        return True
    if text in {"no", "false", "0", "n", "off"}:
        return False
    return default


def _tuple_from_mapping(value: object, default: tuple[str, ...]) -> tuple[str, ...]:
    if value is None:
        return default
    if isinstance(value, str):
        return tuple(part.strip() for part in value.replace("|", ";").split(";") if part.strip())
    try:
        return tuple(str(part).strip() for part in value if str(part).strip())
    except TypeError:
        return default


def preview_profile_from_mapping(mapping: Mapping[str, object]) -> ApiRecoveryPreviewProfile:
    """Build a profile from a small mapping.

    Future patches or user-supplied JSON can use this without changing the core
    row builder. Unknown fields are intentionally ignored.
    """
    base = get_api_recovery_preview_profile(str(mapping.get("extends") or mapping.get("name") or "prototype_safe"))
    mode_text = str(mapping.get("mode") or base.mode.value).strip().lower()
    try:
        mode = ApiRecoveryPreviewMode(mode_text)
    except ValueError:
        mode = base.mode
    return replace(
        base,
        name=str(mapping.get("name") or base.name).strip() or base.name,
        version=str(mapping.get("version") or base.version).strip() or base.version,
        status=str(mapping.get("status") or base.status).strip() or base.status,
        mode=mode,
        description=str(mapping.get("description") or base.description).strip(),
        state_decision_authority=str(mapping.get("state_decision_authority") or base.state_decision_authority).strip()
        or base.state_decision_authority,
        emits_command_queue=_bool_from_mapping(mapping.get("emits_command_queue"), base.emits_command_queue),
        permits_mutation=_bool_from_mapping(mapping.get("permits_mutation"), base.permits_mutation),
        permits_token_spend=_bool_from_mapping(mapping.get("permits_token_spend"), base.permits_token_spend),
        show_operations=_bool_from_mapping(mapping.get("show_operations"), base.show_operations),
        show_nomenclature_gate=_bool_from_mapping(mapping.get("show_nomenclature_gate"), base.show_nomenclature_gate),
        handles=_tuple_from_mapping(mapping.get("handles"), base.handles),
        notes=str(mapping.get("notes") or base.notes).strip(),
    )


PROTOTYPE_SAFE_PROFILE = ApiRecoveryPreviewProfile(
    name="prototype_safe",
    version="v1",
    status="active_prototype",
    mode=ApiRecoveryPreviewMode.RECOMMEND_DRY_RUN,
    description="Show fixed workflow recommendations as dry-run advisory rows only.",
    notes="Default for architecture.11. It never emits an executable command queue.",
)

OBSERVE_ONLY_PROFILE = ApiRecoveryPreviewProfile(
    name="observe_only",
    version="v1",
    status="active_prototype",
    mode=ApiRecoveryPreviewMode.OBSERVE_ONLY,
    description="Show observed state and gates without presenting a workflow as actionable.",
    show_operations=False,
    notes="Useful when state judgement is too uncertain for route presentation.",
)

ROUTING_EXPERIMENT_PROFILE = ApiRecoveryPreviewProfile(
    name="routing_experiment",
    version="v1",
    status="provisional",
    mode=ApiRecoveryPreviewMode.ROUTING_EXPERIMENT,
    description="Expose the current recommendation matrix for comparison tests only.",
    handles=("S3-LH-037", "S3-LH-038", "S3-LH-039"),
    notes="Still report-only; future patches may replace this profile.",
)

BUILTIN_API_RECOVERY_PREVIEW_PROFILES: dict[str, ApiRecoveryPreviewProfile] = {
    PROTOTYPE_SAFE_PROFILE.name: PROTOTYPE_SAFE_PROFILE,
    OBSERVE_ONLY_PROFILE.name: OBSERVE_ONLY_PROFILE,
    ROUTING_EXPERIMENT_PROFILE.name: ROUTING_EXPERIMENT_PROFILE,
}


def list_api_recovery_preview_profiles() -> tuple[ApiRecoveryPreviewProfile, ...]:
    """Return built-in preview profiles."""
    return tuple(BUILTIN_API_RECOVERY_PREVIEW_PROFILES.values())


def get_api_recovery_preview_profile(name: str = "prototype_safe") -> ApiRecoveryPreviewProfile:
    """Return a built-in profile by name, defaulting safely."""
    key = str(name or "prototype_safe").strip().lower()
    if key in BUILTIN_API_RECOVERY_PREVIEW_PROFILES:
        return BUILTIN_API_RECOVERY_PREVIEW_PROFILES[key]
    return PROTOTYPE_SAFE_PROFILE


def api_recovery_preview_profile_rows() -> list[dict[str, str]]:
    """Return built-in profile rows for docs/tests/UI hints."""
    return [profile.as_report_row() for profile in list_api_recovery_preview_profiles()]
