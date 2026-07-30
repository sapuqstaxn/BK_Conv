from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from book_pipeline_core.sections.section3_conversion_exchange.downstream_artifact_dock import (  # noqa: E402
    C4_TEXT_ONLY_V0,
    DockBlocker,
    DockProjectionPolicy,
    EvidenceJsonObservation,
    Section3IdentityAuthority,
    Section3MaterialObservation,
    project_downstream_artifact_dock,
)


CHUNK = "001__pages_p0001-p0010__moderate"


def strict_identity(**overrides) -> Section3IdentityAuthority:
    values = {
        "project_id": "fixture-book",
        "book_id": "fixture-book",
        "chunk_id": CHUNK,
        "source_page_start": 1,
        "source_page_end": 10,
        "source_page_base": 1,
        "lane": "api",
        "revision": None,
        "origin": None,
        "authority_sources": (
            "01_plan/book_manifest.yaml",
            "01_plan/section3_upload_partition_plan.csv",
        ),
    }
    values.update(overrides)
    return Section3IdentityAuthority(**values)


def legacy_identity(**overrides) -> Section3IdentityAuthority:
    values = {
        **strict_identity().__dict__,
        "authority_sources": ("01_plan/upload_manifest.csv",),
        "authority_basis": "legacy_upload_manifest_fixture",
    }
    values.update(overrides)
    return Section3IdentityAuthority(**values)


def material(root: str = "C:/fixture/project", **overrides) -> Section3MaterialObservation:
    values = {
        "project_root": root,
        "normalized_chunk_path": f"04_normalized_mineru/{CHUNK}",
        "markdown_path": f"04_normalized_mineru/{CHUNK}/{CHUNK}.md",
        "markdown_sha256": "markdown-observation-sha",
        "markdown_encoding": "utf-8",
        "evidence_manifest_path": f"04_normalized_mineru/{CHUNK}/evidence/evidence_manifest.json",
        "evidence_manifest_sha256": None,
        "evidence_manifest_schema": "fixture.evidence_manifest.v0",
    }
    values.update(overrides)
    return Section3MaterialObservation(**values)


def content_candidate(**overrides) -> EvidenceJsonObservation:
    values = {
        "path": f"04_normalized_mineru/{CHUNK}/evidence/001_content_list.json",
        "sha256": "content-list-observation-sha",
        "filename_role": "content_list",
        "structural_role": "content_list",
        "structure_kind": "nested_page_lists",
        "page_index_field": None,
        "page_index_values": (0, 1),
        "page_index_basis": "adapter_outer_list_position",
        "coordinate_declaration": None,
        "normalized_basename": "001_content_list.json",
        "read_error": None,
    }
    values.update(overrides)
    return EvidenceJsonObservation(**values)


class DownstreamArtifactDockTests(unittest.TestCase):
    def test_valid_strict_projection_is_section3_owned_and_non_mutating(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sentinel = root / "sentinel.txt"
            sentinel.write_text("unchanged", encoding="utf-8")
            before = sorted(str(p.relative_to(root)) for p in root.rglob("*"))

            result = project_downstream_artifact_dock(
                identity=strict_identity(),
                material=material(str(root)),
                evidence_candidates=(content_candidate(), EvidenceJsonObservation(
                    path=f"04_normalized_mineru/{CHUNK}/evidence/001_model.json",
                    sha256="model-observation-sha",
                    filename_role="model",
                    structural_role="model",
                    structure_kind="object",
                    normalized_basename="001_model.json",
                )),
            )

            self.assertTrue(result.accepted)
            self.assertEqual(result.blockers, ())
            self.assertEqual(result.text_readiness, "ready")
            self.assertEqual(result.evidence_index_readiness, "ready")
            self.assertEqual(result.coordinate_readiness, "unknown")
            self.assertEqual(result.dock["schema_version"], "section3.downstream_artifact_dock.v0")
            self.assertEqual(result.dock["producer"], "section3_downstream_projector")
            self.assertEqual(result.dock["chunk_id"], CHUNK)
            self.assertEqual(result.dock["evidence_unit_id_basis"], "chunk_id_alias")
            self.assertIsNone(result.dock["conversion_run_id"])
            self.assertEqual(result.dock["fixture_kind"], "connector_mechanics")
            self.assertFalse(result.dock["workflow_evidence"])
            self.assertEqual(result.dock["authority_scope"], "test_only")
            rows = result.dock["evidence_json"]
            self.assertEqual(sum(1 for row in rows if row["include_in_index"]), 1)
            self.assertEqual(rows[0]["selection_status"], "selected")
            self.assertEqual(rows[1]["selection_status"], "disabled")

            after = sorted(str(p.relative_to(root)) for p in root.rglob("*"))
            self.assertEqual(before, after)
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "unchanged")

    def test_legacy_authority_requires_explicit_fixture_marker(self) -> None:
        marked = project_downstream_artifact_dock(
            identity=legacy_identity(),
            material=material(),
            evidence_candidates=(content_candidate(),),
        )
        self.assertTrue(marked.accepted)
        self.assertEqual(marked.dock["authority_basis"], "legacy_upload_manifest_fixture")

        unmarked = project_downstream_artifact_dock(
            identity=strict_identity(authority_sources=("01_plan/upload_manifest.csv",)),
            material=material(),
            evidence_candidates=(content_candidate(),),
        )
        self.assertIn(DockBlocker.MISSING_AUTHORITATIVE_PARTITION.value, unmarked.blockers)

        strict_policy = DockProjectionPolicy(allow_legacy_fixture=False)
        disallowed = project_downstream_artifact_dock(
            identity=legacy_identity(),
            material=material(),
            evidence_candidates=(content_candidate(),),
            policy=strict_policy,
        )
        self.assertIn(DockBlocker.LEGACY_AUTHORITY_NOT_ALLOWED.value, disallowed.blockers)

    def test_competing_content_lists_fail_closed_and_select_none(self) -> None:
        result = project_downstream_artifact_dock(
            identity=strict_identity(),
            material=material(),
            evidence_candidates=(
                content_candidate(),
                content_candidate(
                    path=f"04_normalized_mineru/{CHUNK}/evidence/001_content_list_v2.json",
                    sha256="content-list-v2-observation-sha",
                    filename_role="content_list_v2",
                    structural_role="content_list_v2",
                    normalized_basename="001_content_list_v2.json",
                ),
            ),
        )
        self.assertIn(DockBlocker.MULTIPLE_CONTENT_LIST_CANDIDATES.value, result.blockers)
        self.assertEqual(sum(1 for row in result.dock["evidence_json"] if row["include_in_index"]), 0)
        self.assertEqual(result.evidence_index_readiness, "blocked")

    def test_classifier_disagreement_is_not_two_votes(self) -> None:
        result = project_downstream_artifact_dock(
            identity=strict_identity(),
            material=material(),
            evidence_candidates=(content_candidate(structural_role="model"),),
        )
        self.assertIn(DockBlocker.ROLE_CLASSIFIER_CONFLICT.value, result.blockers)
        self.assertEqual(result.dock["evidence_json"][0]["include_in_index"], False)

    def test_unknown_role_and_basename_collision_are_visible_rejections(self) -> None:
        result = project_downstream_artifact_dock(
            identity=strict_identity(),
            material=material(),
            evidence_candidates=(
                content_candidate(),
                EvidenceJsonObservation(
                    path=f"04_normalized_mineru/{CHUNK}/evidence/other.json",
                    sha256="other-sha",
                    filename_role="mystery",
                    structural_role="mystery",
                    structure_kind="object",
                    normalized_basename="001_content_list.json",
                ),
            ),
        )
        self.assertIn(DockBlocker.UNSUPPORTED_EVIDENCE_ROLE.value, result.blockers)
        self.assertIn(DockBlocker.NORMALIZED_BASENAME_COLLISION.value, result.blockers)
        self.assertEqual(sum(1 for row in result.dock["evidence_json"] if row["include_in_index"]), 0)

    def test_flat_page_index_requires_explicit_test_or_producer_basis(self) -> None:
        unknown = project_downstream_artifact_dock(
            identity=strict_identity(),
            material=material(),
            evidence_candidates=(content_candidate(
                structure_kind="flat_list",
                page_index_field="page_idx",
                page_index_basis="flat_explicit_field_without_public_producer_contract",
            ),),
        )
        self.assertIn(DockBlocker.PAGE_INDEX_BASE_UNPROVEN.value, unknown.blockers)
        self.assertEqual(unknown.text_readiness, "ready")
        self.assertEqual(unknown.evidence_index_readiness, "blocked")

        declared = project_downstream_artifact_dock(
            identity=strict_identity(),
            material=material(),
            evidence_candidates=(content_candidate(
                structure_kind="flat_list",
                page_index_field="page_idx",
                page_index_basis="fixture_declared_zero_based",
            ),),
        )
        self.assertTrue(declared.accepted)
        self.assertEqual(declared.dock["evidence_json"][0]["page_index_base"], 0)

    def test_page_index_out_of_range_and_path_escape_block(self) -> None:
        out_of_range = project_downstream_artifact_dock(
            identity=strict_identity(),
            material=material(),
            evidence_candidates=(content_candidate(page_index_values=(0, 10)),),
        )
        self.assertIn(DockBlocker.PAGE_INDEX_OUT_OF_RANGE.value, out_of_range.blockers)

        escaped = project_downstream_artifact_dock(
            identity=strict_identity(),
            material=material(markdown_path="../outside.md"),
            evidence_candidates=(content_candidate(path="../outside.json"),),
        )
        self.assertIn(DockBlocker.PATH_OUTSIDE_PROJECT.value, escaped.blockers)

    def test_candidate_from_another_chunk_is_not_accepted_by_project_containment(self) -> None:
        other_chunk = "002__pages_p0011-p0020__moderate"
        result = project_downstream_artifact_dock(
            identity=strict_identity(),
            material=material(),
            evidence_candidates=(content_candidate(
                path=f"04_normalized_mineru/{other_chunk}/evidence/002_content_list.json",
                normalized_basename="002_content_list.json",
            ),),
        )
        self.assertIn(DockBlocker.PROJECT_CHUNK_IDENTITY_MISMATCH.value, result.blockers)
        self.assertEqual(result.dock["evidence_json"][0]["include_in_index"], False)

    def test_declared_material_read_failures_are_typed_blockers(self) -> None:
        markdown_failed = project_downstream_artifact_dock(
            identity=strict_identity(),
            material=material(markdown_read_error="decode failed"),
            evidence_candidates=(content_candidate(),),
        )
        self.assertIn(DockBlocker.MARKDOWN_UNREADABLE.value, markdown_failed.blockers)

        manifest_failed = project_downstream_artifact_dock(
            identity=strict_identity(),
            material=material(evidence_manifest_readable=False),
            evidence_candidates=(content_candidate(),),
        )
        self.assertIn(DockBlocker.EVIDENCE_MANIFEST_UNREADABLE.value, manifest_failed.blockers)

    def test_missing_authority_does_not_become_a_default(self) -> None:
        result = project_downstream_artifact_dock(
            identity=strict_identity(authority_sources=()),
            material=material(),
            evidence_candidates=(content_candidate(),),
        )
        self.assertIn(DockBlocker.MISSING_AUTHORITATIVE_PARTITION.value, result.blockers)
        self.assertEqual(result.dock["authority_sources"], [])

    def test_explicit_upstream_conversion_run_is_preserved_without_surrogate(self) -> None:
        result = project_downstream_artifact_dock(
            identity=strict_identity(conversion_run_id="api-run-001"),
            material=material(),
            evidence_candidates=(content_candidate(),),
        )
        self.assertTrue(result.accepted)
        self.assertEqual(result.dock["conversion_run_id"], "api-run-001")
        self.assertNotIn("conversion_run_identity_absent", result.warnings)


if __name__ == "__main__":
    unittest.main()
