"""Section 3 conversion exchange lanes.

The lanes separate who controls the conversion middle-state diagram.
"""

from __future__ import annotations

from enum import StrEnum


class ConversionLane(StrEnum):
    """High-level acquisition lanes for conversion evidence."""

    API_MANAGED = "api"
    PLANNED_MANUAL = "manual"
    EXTERNAL_ADOPTION = "external_adoption"


LANE_LABELS = {
    ConversionLane.API_MANAGED: "API-managed conversion",
    ConversionLane.PLANNED_MANUAL: "planned manual conversion",
    ConversionLane.EXTERNAL_ADOPTION: "external/ad-hoc adoption",
}
