"""Repository-facing Section 2 classification-registry assertions.

The detached-capsule-only assertion that root VERSION.json and book_pipeline.py
are absent intentionally remains in the canonical capsule test suite.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "integration" / "section2_legacy_workflow_classification.json"


def load_registry() -> dict[str, Any]:
    """Load the Section 2 legacy workflow classification registry."""
    return json.loads(REGISTRY.read_text(encoding="utf-8"))


def test_registry_classifies_all_targeted_functions() -> None:
    registry = load_registry()
    names = {row["name"] for row in registry["functions"]}
    required = {
        "score_toc_page",
        "get_page_text",
        "outline_to_rows",
        "heuristic_chapter_candidates",
        "command_inspect",
        "make_chapter_review_html",
        "build_chapter_plan_from_source",
        "command_chapter_plan_source",
        "merge_small_units",
    }
    assert required <= names


def test_registry_does_not_assign_post_conversion_evidence_to_section2() -> None:
    registry = load_registry()
    assert registry["post_conversion_evidence_owned_by_section2"] == []


def test_observation_artifacts_are_distinct_from_shared_control() -> None:
    registry = load_registry()
    roles = {row["path"]: row["role_class"] for row in registry["artifacts"]}
    assert roles["01_plan/pdf_outline.csv"] == "pre_conversion_source_observation"
    assert (
        roles["01_plan/chapter_candidates.csv"]
        == "pre_conversion_source_observation"
    )
    assert roles["01_plan/chapter_plan.csv"] == "shared_control_artifact"


def test_mixed_command_inspect_is_marked_suspicious() -> None:
    registry = load_registry()
    row = next(
        item
        for item in registry["functions"]
        if item["name"] == "command_inspect"
    )
    assert row["suspicious"] is True
    assert row["extraction_action"] == "do_not_extract_wholesale"


def test_low_toc_filter_is_marked_as_mixed_policy() -> None:
    registry = load_registry()
    row = next(
        item
        for item in registry["functions"]
        if item["name"] == "read_detected_heading_rows"
    )
    assert row["suspicious"] is True
    assert "filter" in row["role_class"]
