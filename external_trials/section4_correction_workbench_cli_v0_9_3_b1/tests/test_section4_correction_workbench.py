from pathlib import Path
import json
import csv
import io
import contextlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "section4_correction_workbench.py"
sys.path.insert(0, str(ROOT))

import section4_correction_workbench as sw  # noqa: E402


class Section4CorrectionWorkbenchTests(unittest.TestCase):
    def make_project(self) -> Path:
        project = Path(tempfile.mkdtemp(prefix="section4_correction_test_"))
        chunk = project / "04_normalized_mineru" / "004__ch03__p0046-p0071__pristine"
        evidence = chunk / "evidence" / "json"
        evidence.mkdir(parents=True, exist_ok=True)
        md = "# Ch 3\n\nFor every arc (??, ??) there also exists (??, ??).\n\nClean line.\n"
        (chunk / "004__ch03__p0046-p0071__pristine.md").write_text(md, encoding="utf-8")
        content = [
            {
                "type": "text",
                "text": "For every arc (i, j) there also exists (j, i).",
                "page_idx": 6,
                "bbox": [72.0, 100.0, 500.0, 130.0],
            }
        ]
        (evidence / "content_list.json").write_text(json.dumps(content), encoding="utf-8")
        return project

    def run_cli(self, *args: str) -> None:
        old_argv = sys.argv[:]
        try:
            sys.argv = [str(SCRIPT), *args]
            sw.main()
        finally:
            sys.argv = old_argv

    def make_pdf(self, project: Path, text: str) -> Path:
        try:
            import pymupdf  # type: ignore
        except Exception:
            try:
                import fitz as pymupdf  # type: ignore
            except Exception:
                self.skipTest("PyMuPDF not installed")
        pdf = project / "source.pdf"
        doc = pymupdf.open()
        page = doc.new_page(width=612, height=792)
        page.insert_text((72, 120), text, fontsize=12)
        doc.save(str(pdf))
        doc.close()
        return pdf

    def test_build_index_detect_packet_patch_apply(self) -> None:
        project = self.make_project()

        self.run_cli("build-index", "--project", str(project), "--chunk", "004")
        index = project / "08_correction_workbench" / "conversion_index.jsonl"
        self.assertTrue(index.exists())
        rows = [json.loads(line) for line in index.read_text(encoding="utf-8").splitlines()]
        self.assertTrue(any("??" in row.get("text", "") for row in rows))
        self.assertTrue(any("for every arc" in row.get("text", "").lower() and row.get("source_layer") == "mineru_json" for row in rows))

        self.run_cli("detect-issues", "--project", str(project), "--detector", "unknown-tokens", "--family-id", "math_unknown_tokens_001")
        issues_path = project / "08_correction_workbench" / "issues.jsonl"
        issues = [json.loads(line) for line in issues_path.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(issues), 1)
        issue = issues[0]
        self.assertEqual(issue["family_id"], "math_unknown_tokens_001")
        self.assertTrue(issue["evidence"]["markdown_range_available"])

        self.run_cli("build-packet", "--project", str(project), "--family-id", "math_unknown_tokens_001")
        summary = project / "08_correction_workbench" / "evidence_packets" / "math_unknown_tokens_001" / "family_summary.md"
        self.assertTrue(summary.exists())
        self.assertIn("math_unknown_tokens_001", summary.read_text(encoding="utf-8"))

        replacement = "For every arc (i, j) there also exists (j, i)."
        self.run_cli(
            "add-patch",
            "--project", str(project),
            "--issue-id", issue["issue_id"],
            "--replacement", replacement,
            "--approve",
        )
        self.run_cli("apply-patches", "--project", str(project))

        patched = project / "08_correction_workbench" / "patched" / "04_normalized_mineru" / "004__ch03__p0046-p0071__pristine" / "004__ch03__p0046-p0071__pristine.md"
        self.assertTrue(patched.exists())
        self.assertIn(replacement, patched.read_text(encoding="utf-8"))
        original = project / "04_normalized_mineru" / "004__ch03__p0046-p0071__pristine" / "004__ch03__p0046-p0071__pristine.md"
        self.assertIn("??", original.read_text(encoding="utf-8"))

    def test_find_returns_json_evidence(self) -> None:
        project = self.make_project()
        self.run_cli("build-index", "--project", str(project), "--chunk", "004")
        self.run_cli("find", "--project", str(project), "--query", "for every arc", "--mode", "contains")
        results = project / "08_correction_workbench" / "locator_results.jsonl"
        rows = [json.loads(line) for line in results.read_text(encoding="utf-8").splitlines()]
        self.assertTrue(rows)
        self.assertTrue(any(row.get("source_layer") == "mineru_json" for row in rows))

    def test_build_pdf_index_locate_requests_renders_text_backed_crop(self) -> None:
        project = self.make_project()
        pdf = self.make_pdf(project, "For every arc (i, j) there also exists (j, i).")
        self.run_cli("build-index", "--project", str(project), "--chunk", "004")
        self.run_cli(
            "build-pdf-index",
            "--project", str(project),
            "--chunk", "004__ch03__p0046-p0071__pristine",
            "--pdf", str(pdf),
            "--pdf-mode", "chunk",
        )
        request_path = project / "08_correction_workbench" / "locator_requests.jsonl"
        request_path.parent.mkdir(parents=True, exist_ok=True)
        request_path.write_text(json.dumps({
            "request_id": "req-0001",
            "query": "for every arc",
            "markdown_text": "For every arc (??, ??) there also exists (??, ??).",
            "preferred_chunk": "004__ch03",
            "search_layers": ["pdf_native", "markdown", "mineru_json"],
        }) + "\n", encoding="utf-8")

        self.run_cli("locate-requests", "--project", str(project), "--requests", str(request_path), "--with-crops")
        result_path = project / "08_correction_workbench" / "locator_results.jsonl"
        rows = [json.loads(line) for line in result_path.read_text(encoding="utf-8").splitlines()]
        self.assertIn(rows[0]["status"], {"matched", "multiple_candidates", "matched_markdown_and_pdf", "matched_high_confidence", "matched_page_hint"})
        match = rows[0]["matches"][0]
        self.assertEqual(match["crop_status"], "rendered")
        self.assertIn(match["bbox_source"], {"candidate_pdf_native", "related_pdf_native"})
        self.assertTrue((project / match["crop_path"]).exists())

    def test_locate_requests_does_not_crop_mineru_raw_bbox_without_pdf_evidence(self) -> None:
        project = self.make_project()
        self.run_cli("build-index", "--project", str(project), "--chunk", "004")
        request_path = project / "08_correction_workbench" / "locator_requests.jsonl"
        request_path.parent.mkdir(parents=True, exist_ok=True)
        request_path.write_text(json.dumps({
            "request_id": "req-raw-bbox",
            "query": "for every arc",
            "preferred_chunk": "004__ch03",
            "search_layers": ["mineru_json"],
        }) + "\n", encoding="utf-8")

        self.run_cli("locate-requests", "--project", str(project), "--requests", str(request_path), "--with-crops")
        rows = [json.loads(line) for line in (project / "08_correction_workbench" / "locator_results.jsonl").read_text(encoding="utf-8").splitlines()]
        match = rows[0]["matches"][0]
        self.assertEqual(match["crop_status"], "not_rendered")
        self.assertEqual(match["crop_decision"], "not_rendered_no_verified_pdf_bbox")
        self.assertFalse(match.get("crop_path"))

    def test_import_patches_appends_batch_rows(self) -> None:
        project = self.make_project()
        self.run_cli("build-index", "--project", str(project), "--chunk", "004")
        patches = project / "approved_patches.jsonl"
        patches.write_text(json.dumps({
            "patch_id": "patch-batch-001",
            "issue_id": "manual-001",
            "operation": "replace_exact_in_range",
            "target_file": "04_normalized_mineru/004__ch03__p0046-p0071__pristine/004__ch03__p0046-p0071__pristine.md",
            "md_start": 8,
            "md_end": 63,
            "old_text": "For every arc (??, ??) there also exists (??, ??).",
            "replacement": "For every arc (i, j) there also exists (j, i).",
            "status": "approved",
        }) + "\n", encoding="utf-8")
        self.run_cli("import-patches", "--project", str(project), "--patches", str(patches))
        imported = [json.loads(line) for line in (project / "08_correction_workbench" / "patches.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual(imported[0]["patch_id"], "patch-batch-001")

    def test_issues_to_requests_generates_stable_context_queries(self) -> None:
        project = self.make_project()
        self.run_cli("build-index", "--project", str(project), "--chunk", "004")
        self.run_cli("detect-issues", "--project", str(project), "--detector", "unknown-tokens", "--family-id", "math_unknown_tokens_001")
        self.run_cli("issues-to-requests", "--project", str(project), "--family-id", "math_unknown_tokens_001")

        requests_path = project / "08_correction_workbench" / "locator_requests.jsonl"
        rows = [json.loads(line) for line in requests_path.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["family_id"], "math_unknown_tokens_001")
        self.assertEqual(rows[0]["query_strategy"], "stable_context_around_unknown_token")
        self.assertNotEqual(rows[0]["query"], "??")
        self.assertIn(rows[0]["query"], {"there also exists", "For every arc"})

    def test_locator_writes_batch_summary_and_related_rows(self) -> None:
        project = self.make_project()
        pdf = self.make_pdf(project, "For every arc (i, j) there also exists (j, i).")
        self.run_cli("build-index", "--project", str(project), "--chunk", "004")
        self.run_cli(
            "build-pdf-index",
            "--project", str(project),
            "--chunk", "004__ch03__p0046-p0071__pristine",
            "--pdf", str(pdf),
            "--pdf-mode", "chunk",
        )
        request_path = project / "08_correction_workbench" / "locator_requests.jsonl"
        request_path.parent.mkdir(parents=True, exist_ok=True)
        request_path.write_text(json.dumps({
            "request_id": "req-0001",
            "family_id": "math_unknown_tokens_001",
            "query": "for every arc",
            "markdown_text": "For every arc (??, ??) there also exists (??, ??).",
            "preferred_chunk": "004__ch03",
            "search_layers": ["pdf_native", "markdown", "mineru_json"],
        }) + "\n", encoding="utf-8")

        self.run_cli("locate-requests", "--project", str(project), "--requests", str(request_path), "--with-crops")
        summary = project / "08_correction_workbench" / "locator_results_summary.csv"
        self.assertTrue(summary.exists())
        summary_text = summary.read_text(encoding="utf-8")
        self.assertIn("math_unknown_tokens_001", summary_text)

        rows = [json.loads(line) for line in (project / "08_correction_workbench" / "locator_results.jsonl").read_text(encoding="utf-8").splitlines()]
        match = rows[0]["matches"][0]
        self.assertIn("markdown_attach_status", match)
        self.assertIn("evidence_status", match)
        self.assertIn("possible_related_rows", match)



    def test_issues_to_requests_dedupe_groups_related_issue_ids(self) -> None:
        project = self.make_project()
        out = project / "08_correction_workbench"
        out.mkdir(parents=True, exist_ok=True)
        rows = [
            {
                "issue_id": "issue-000001",
                "family_id": "math_unknown_tokens_001",
                "problem_type": "unknown_token",
                "status": "candidate",
                "risk": "medium",
                "chunk_id": "004__ch03__p0046-p0071__pristine",
                "pdf_page": "46",
                "markdown_text": "Use exponential smoothing with the optimum value of ?? today.",
            },
            {
                "issue_id": "issue-000002",
                "family_id": "math_unknown_tokens_001",
                "problem_type": "unknown_token",
                "status": "candidate",
                "risk": "medium",
                "chunk_id": "004__ch03__p0046-p0071__pristine",
                "pdf_page": "46",
                "markdown_text": "Use exponential smoothing with the optimum value of ?? today.",
            },
        ]
        sw.write_jsonl(out / "issues.jsonl", rows)
        self.run_cli("issues-to-requests", "--project", str(project), "--family-id", "math_unknown_tokens_001", "--dedupe", "--prefer-page-hints")
        requests = [json.loads(line) for line in (out / "locator_requests.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0]["issue_count"], 2)
        self.assertEqual(set(requests[0]["related_issue_ids"]), {"issue-000001", "issue-000002"})
        self.assertTrue(requests[0]["dedupe_key"])

    def test_locate_requests_resume_batch_skips_existing(self) -> None:
        project = self.make_project()
        pdf = self.make_pdf(project, "For every arc (i, j) there also exists (j, i).")
        self.run_cli("build-index", "--project", str(project), "--chunk", "004")
        self.run_cli(
            "build-pdf-index",
            "--project", str(project),
            "--chunk", "004__ch03__p0046-p0071__pristine",
            "--pdf", str(pdf),
            "--pdf-mode", "chunk",
        )
        out = project / "08_correction_workbench"
        request_path = out / "locator_requests.jsonl"
        request_path.write_text(
            json.dumps({"request_id": "req-0001", "query": "for every arc", "preferred_chunk": "004__ch03", "search_layers": ["pdf_native"]}) + "\n" +
            json.dumps({"request_id": "req-0002", "query": "there also exists", "preferred_chunk": "004__ch03", "search_layers": ["pdf_native"]}) + "\n",
            encoding="utf-8",
        )
        self.run_cli("locate-requests", "--project", str(project), "--requests", str(request_path), "--batch-size", "1", "--resume")
        first = [json.loads(line) for line in (out / "locator_results.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(first), 1)
        self.run_cli("locate-requests", "--project", str(project), "--requests", str(request_path), "--batch-size", "1", "--resume", "--skip-existing")
        second = [json.loads(line) for line in (out / "locator_results.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(second), 2)
        self.assertEqual({row["request_id"] for row in second}, {"req-0001", "req-0002"})
        self.assertTrue((out / "locator_runs" / "latest_run_manifest.json").exists())

    def test_crop_controls_can_filter_by_status(self) -> None:
        project = self.make_project()
        pdf = self.make_pdf(project, "For every arc (i, j) there also exists (j, i).")
        self.run_cli("build-index", "--project", str(project), "--chunk", "004")
        self.run_cli(
            "build-pdf-index",
            "--project", str(project),
            "--chunk", "004__ch03__p0046-p0071__pristine",
            "--pdf", str(pdf),
            "--pdf-mode", "chunk",
        )
        out = project / "08_correction_workbench"
        request_path = out / "locator_requests.jsonl"
        request_path.write_text(json.dumps({
            "request_id": "req-0001",
            "query": "for every arc",
            "preferred_chunk": "004__ch03",
            "search_layers": ["pdf_native", "markdown"],
        }) + "\n", encoding="utf-8")
        self.run_cli(
            "locate-requests",
            "--project", str(project),
            "--requests", str(request_path),
            "--with-crops",
            "--crops-only-for-status", "weak_match",
        )
        rows = [json.loads(line) for line in (out / "locator_results.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertTrue(rows[0]["matches"])
        self.assertEqual(rows[0]["matches"][0]["crop_decision"], "not_rendered_status_filtered")



    def test_high_resolution_line_context_crop_records_quality_metadata(self) -> None:
        project = self.make_project()
        pdf = self.make_pdf(project, "For every arc (i, j) there also exists (j, i).")
        self.run_cli("build-index", "--project", str(project), "--chunk", "004")
        self.run_cli(
            "build-pdf-index",
            "--project", str(project),
            "--chunk", "004__ch03__p0046-p0071__pristine",
            "--pdf", str(pdf),
            "--pdf-mode", "chunk",
        )
        out = project / "08_correction_workbench"
        request_path = out / "locator_requests.jsonl"
        request_path.write_text(json.dumps({
            "request_id": "req-hires",
            "query": "arc",
            "preferred_chunk": "004__ch03",
            "search_layers": ["pdf_native"],
        }) + "\n", encoding="utf-8")
        self.run_cli(
            "locate-requests",
            "--project", str(project),
            "--requests", str(request_path),
            "--with-crops",
            "--crop-zoom", "4",
            "--min-crop-height-px", "160",
            "--min-crop-width-px", "600",
        )
        rows = [json.loads(line) for line in (out / "locator_results.jsonl").read_text(encoding="utf-8").splitlines()]
        match = rows[0]["matches"][0]
        self.assertEqual(match["crop_status"], "rendered")
        self.assertEqual(match["crop_render_mode"], "pdf_clip_high_resolution")
        self.assertEqual(match["crop_bbox_source"], "pdf_line_context")
        self.assertGreaterEqual(int(match["crop_height_px"]), 120)
        self.assertGreaterEqual(float(match["crop_zoom"]), 4.0)

    def test_init_reference_space_creates_ocr_orientation_files(self) -> None:
        project = self.make_project()
        self.run_cli("init-reference-space", "--project", str(project))
        reference = project / "08_correction_workbench" / "reference"
        self.assertTrue((reference / "README.md").exists())
        self.assertTrue((reference / "notation_index.md").exists())
        self.assertTrue((reference / "book_orientation.json").exists())
        self.assertTrue((reference / "reference_sources.jsonl").exists())
        orientation = json.loads((reference / "book_orientation.json").read_text(encoding="utf-8"))
        self.assertIn("query expansion", orientation["use_for"])
        self.assertIn("automatic correction", orientation["do_not_use_for"])



    def test_multiline_query_scope_includes_adjacent_pdf_lines(self) -> None:
        project = self.make_project()
        try:
            import pymupdf  # type: ignore
        except Exception:
            try:
                import fitz as pymupdf  # type: ignore
            except Exception:
                self.skipTest("PyMuPDF not installed")
        pdf = project / "source_multiline.pdf"
        doc = pymupdf.open()
        page = doc.new_page(width=612, height=792)
        page.insert_text((72, 120), "By multiplying Eq. (4.60) by (1 - lambda) and subtracting it from Eq. (4.59),", fontsize=12)
        page.insert_text((72, 138), "we obtain", fontsize=12)
        doc.save(str(pdf))
        doc.close()

        self.run_cli("build-index", "--project", str(project), "--chunk", "004")
        self.run_cli(
            "build-pdf-index",
            "--project", str(project),
            "--chunk", "004__ch03__p0046-p0071__pristine",
            "--pdf", str(pdf),
            "--pdf-mode", "chunk",
        )
        out = project / "08_correction_workbench"
        request_path = out / "locator_requests.jsonl"
        request_path.write_text(json.dumps({
            "request_id": "req-multiline",
            "query": "subtracting it from Eq 4.59 we obtain",
            "preferred_chunk": "004__ch03",
            "search_layers": ["pdf_native"],
        }) + "\n", encoding="utf-8")
        self.run_cli(
            "locate-requests",
            "--project", str(project),
            "--requests", str(request_path),
            "--with-crops",
            "--max-crops-per-request", "1",
            "--max-scope-lines", "3",
        )
        rows = [json.loads(line) for line in (out / "locator_results.jsonl").read_text(encoding="utf-8").splitlines()]
        match = rows[0]["matches"][0]
        self.assertEqual(match["evidence_scope"], "multi_line_window")
        self.assertGreaterEqual(int(match["lines_included"]), 2)
        self.assertGreaterEqual(float(match["query_coverage"]), 0.70)
        self.assertTrue(match["is_scope_sufficient"])
        self.assertEqual(match["crop_bbox_source"], "pdf_multiline_query_context")
        self.assertIn("we obtain", match["pdf_window_text"])

    def test_rerank_prefers_sufficient_context_over_generic_top_match(self) -> None:
        matches = [
            {
                "rank": 1,
                "original_candidate_rank": 1,
                "unit_id": "span-for",
                "confidence": 0.91,
                "pdf_text": "for",
                "query_coverage": 0.2,
                "rare_token_coverage": 0.0,
                "is_scope_sufficient": False,
                "evidence_scope": "span",
            },
            {
                "rank": 2,
                "original_candidate_rank": 2,
                "unit_id": "line-full",
                "confidence": 0.88,
                "pdf_text": "for every arc (i, j) there also exists (j, i)",
                "query_coverage": 1.0,
                "rare_token_coverage": 1.0,
                "is_scope_sufficient": True,
                "evidence_scope": "line",
            },
        ]
        reranked, needs_rerank, reason = sw.rerank_matches_for_evidence(matches)
        self.assertTrue(needs_rerank)
        self.assertEqual(reason, "tiny_generic_span_low_query_coverage")
        self.assertEqual(reranked[0]["unit_id"], "line-full")
        self.assertEqual(reranked[0]["crop_uses_candidate_rank"], 2)

    def test_mineru_page_provenance_flows_into_issue_and_request(self) -> None:
        project = self.make_project()
        evidence_json = project / "04_normalized_mineru" / "004__ch03__p0046-p0071__pristine" / "evidence" / "json" / "content_list.json"
        evidence_json.write_text(json.dumps([{
            "type": "text",
            "text": "For every arc (??, ??) there also exists (??, ??).",
            "page_idx": 6,
            "bbox": [72.0, 100.0, 500.0, 130.0],
        }]), encoding="utf-8")

        self.run_cli("build-index", "--project", str(project), "--chunk", "004")
        self.run_cli("detect-issues", "--project", str(project), "--detector", "unknown-tokens", "--family-id", "math_unknown_tokens_001")
        issues = [json.loads(line) for line in (project / "08_correction_workbench" / "issues.jsonl").read_text(encoding="utf-8").splitlines()]
        mineru_issue = next(issue for issue in issues if issue["source_layer"] == "mineru_json")
        self.assertEqual(mineru_issue["source_pdf_page"], 52)
        self.assertEqual(mineru_issue["chunk_pdf_page"], 7)
        self.assertEqual(mineru_issue["mineru_page_idx"], 6)
        self.assertEqual(mineru_issue["page_hint_type"], "source_pdf_page")

        sw.write_jsonl(project / "08_correction_workbench" / "issues.jsonl", [mineru_issue])
        self.run_cli("issues-to-requests", "--project", str(project), "--family-id", "math_unknown_tokens_001")
        requests = [json.loads(line) for line in (project / "08_correction_workbench" / "locator_requests.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual(requests[0]["page_hint"], 52)
        self.assertEqual(requests[0]["page_hint_type"], "source_pdf_page")
        self.assertEqual(requests[0]["page_hint_source"], "mineru_json")

    def test_strict_page_hint_filters_wrong_page_pdf_candidates(self) -> None:
        index_rows = [
            {
                "source_layer": "pdf_native",
                "unit_id": "wrong-page",
                "chunk_id": "004__ch03__p0046-p0071__pristine",
                "unit_kind": "pdf_line",
                "text": "important phrase appears here",
                "pdf_text": "important phrase appears here",
                "pdf_page": 7,
                "source_pdf_page": 7,
            },
            {
                "source_layer": "pdf_native",
                "unit_id": "right-page",
                "chunk_id": "004__ch03__p0046-p0071__pristine",
                "unit_kind": "pdf_line",
                "text": "important phrase appears here",
                "pdf_text": "important phrase appears here",
                "pdf_page": 12,
                "source_pdf_page": 12,
            },
        ]
        request = {
            "query": "important phrase",
            "page_hint": 12,
            "page_hint_type": "source_pdf_page",
            "search_layers": ["pdf_native"],
        }
        candidates = sw.candidate_rows_for_request(index_rows, request, strict_page_hints=True)
        self.assertEqual([row["unit_id"] for row in candidates], ["right-page"])

    def test_relaxed_wrong_page_candidate_is_downgraded_for_review(self) -> None:
        project = self.make_project()
        request = {
            "request_id": "req-page-mismatch",
            "query": "important phrase",
            "page_hint": 12,
            "page_hint_type": "source_pdf_page",
            "page_hint_source": "mineru_json",
            "_page_hint_policy": "relaxed",
            "search_layers": ["pdf_native"],
        }
        candidate = {
            "source_layer": "pdf_native",
            "unit_id": "wrong-page",
            "chunk_id": "004__ch03__p0046-p0071__pristine",
            "unit_kind": "pdf_line",
            "text": "important phrase appears here",
            "pdf_text": "important phrase appears here",
            "pdf_page": 7,
            "source_pdf_page": 7,
            "bbox_pdf": [72, 100, 200, 120],
            "bbox_space": "pdf_points",
            "_score": 0.95,
            "_reasons": ["query_contains"],
        }
        match = sw.build_match(
            project=project,
            out_dir=project / "08_correction_workbench",
            index_rows=[candidate],
            request=request,
            candidate=candidate,
            rank=1,
            with_crops=False,
        )
        self.assertFalse(match["page_hint_matched"])
        self.assertEqual(match["page_hint_delta"], -5)
        self.assertLessEqual(float(match["confidence"]), 0.44)
        self.assertEqual(sw.locator_status([match]), "manual_review_required")

    def test_v08_high_confidence_gate_blocks_page_correct_tiny_span(self) -> None:
        match = {
            "page_hint_matched": True,
            "is_scope_sufficient": False,
            "query_coverage": 0.0,
            "rare_token_coverage": 0.0,
            "ordered_token_coverage": 0.0,
            "pdf_text": "p",
            "pdf_line_text": "p",
        }
        sw.enrich_match_quality(match, {"query": "autoregressive distributed lag models"})
        self.assertEqual(match["page_identity"], "matched")
        self.assertIn(match["text_identity"], {"low", "failed"})
        self.assertEqual(match["review_class"], "D_bad_local_match")
        self.assertEqual(sw.locator_status([match]), "manual_review_required")

    def test_v08_adaptive_crops_emit_manifest_and_review_tables(self) -> None:
        project = self.make_project()
        pdf = self.make_pdf(project, "Autoregressive distributed lag models are useful for this chapter.")
        self.run_cli("build-index", "--project", str(project), "--chunk", "004")
        self.run_cli(
            "build-pdf-index",
            "--project", str(project),
            "--chunk", "004__ch03__p0046-p0071__pristine",
            "--pdf", str(pdf),
            "--pdf-mode", "chunk",
        )
        out = project / "08_correction_workbench"
        request_path = out / "locator_requests.jsonl"
        request_path.write_text(json.dumps({
            "request_id": "req-adaptive",
            "family_id": "math_unknown_tokens_001",
            "query": "autoregressive distributed lag models",
            "preferred_chunk": "004__ch03",
            "search_layers": ["pdf_native"],
        }) + "\n", encoding="utf-8")
        self.run_cli(
            "locate-requests",
            "--project", str(project),
            "--requests", str(request_path),
            "--with-crops",
            "--adaptive-crops",
            "--render-crop-roles", "evidence_crop,context_crop,focus_crop",
            "--max-crops-per-request", "2",
        )
        self.assertTrue((out / "crop_candidate_manifest.csv").exists())
        self.assertTrue((out / "low_coverage_review_table.csv").exists())
        self.assertTrue((out / "locator_crop_contact_sheet.jpg").exists())
        rows = [json.loads(line) for line in (out / "locator_results.jsonl").read_text(encoding="utf-8").splitlines()]
        top = rows[0]["matches"][0]
        self.assertIn("page_identity", top)
        self.assertIn("text_identity", top)
        self.assertIn("crop_evidence", top)
        self.assertIn("review_class", top)
        self.assertTrue(top.get("crop_candidates"))
        manifest_text = (out / "crop_candidate_manifest.csv").read_text(encoding="utf-8")
        self.assertIn("crop_role", manifest_text)

    def test_init_calibration_handles_creates_future_feedback_files(self) -> None:
        project = self.make_project()
        self.run_cli("init-calibration-handles", "--project", str(project))
        out = project / "08_correction_workbench"
        self.assertTrue((out / "locator_profile.yaml").exists())
        self.assertTrue((out / "review_feedback.jsonl").exists())
        self.assertTrue((out / "questions_for_ocr_assistant.md").exists())
        self.assertTrue((out / "profile_patch_log.jsonl").exists())



    def test_v09_vector_sidecars_and_review_panels_are_packaged(self) -> None:
        project = self.make_project()
        pdf = self.make_pdf(project, "Autoregressive distributed lag models are useful for this chapter.")
        self.run_cli("build-index", "--project", str(project), "--chunk", "004")
        self.run_cli(
            "build-pdf-index",
            "--project", str(project),
            "--chunk", "004__ch03__p0046-p0071__pristine",
            "--pdf", str(pdf),
            "--pdf-mode", "chunk",
        )
        out = project / "08_correction_workbench"
        request_path = out / "locator_requests.jsonl"
        request_path.write_text(json.dumps({
            "request_id": "req-vector",
            "family_id": "math_unknown_tokens_001",
            "query": "autoregressive distributed lag models",
            "preferred_chunk": "004__ch03",
            "search_layers": ["pdf_native"],
        }) + "\n", encoding="utf-8")
        self.run_cli(
            "locate-requests",
            "--project", str(project),
            "--requests", str(request_path),
            "--with-crops",
            "--adaptive-crops",
            "--render-crop-roles", "evidence_crop,context_crop,page_position_highlight",
            "--max-crops-per-request", "3",
            "--vector-crops",
            "--vector-crop-formats", "pdf",
            "--render-review-panels",
            "--review-panel-formats", "html,png,pdf",
            "--vector-contact-sheet",
        )
        rows = [json.loads(line) for line in (out / "locator_results.jsonl").read_text(encoding="utf-8").splitlines()]
        top = rows[0]["matches"][0]
        rendered = [c for c in top.get("crop_candidates", []) if c.get("crop_status") == "rendered"]
        self.assertTrue(rendered)
        self.assertTrue(any(c.get("crop_pdf_path") and (project / c["crop_pdf_path"]).exists() for c in rendered))
        self.assertTrue(any(c.get("canonical_crop_format") == "pdf" for c in rendered))
        self.assertTrue((out / "evidence_packets" / "req-vector" / "metadata.json").exists())
        self.assertTrue((out / "evidence_packets" / "req-vector" / "review_panel.html").exists())
        self.assertTrue((out / "evidence_packets" / "req-vector" / "review_panel.png").exists())
        self.assertTrue((out / "evidence_packets" / "req-vector" / "review_panel.pdf").exists())
        self.assertTrue((out / "vector_contact_sheet_manifest.json").exists())
        self.assertTrue((out / "vector_render_errors.jsonl").exists())
        manifest = (out / "crop_candidate_manifest.csv").read_text(encoding="utf-8")
        self.assertIn("crop_pdf_path", manifest)
        self.assertIn("canonical_crop_format", manifest)

    def test_v09_bad_local_match_remains_diagnostic_only_in_manifest(self) -> None:
        project = self.make_project()
        pdf = self.make_pdf(project, "p")
        self.run_cli("build-index", "--project", str(project), "--chunk", "004")
        self.run_cli(
            "build-pdf-index",
            "--project", str(project),
            "--chunk", "004__ch03__p0046-p0071__pristine",
            "--pdf", str(pdf),
            "--pdf-mode", "chunk",
        )
        out = project / "08_correction_workbench"
        request_path = out / "locator_requests.jsonl"
        request_path.write_text(json.dumps({
            "request_id": "req-bad-local",
            "family_id": "math_unknown_tokens_001",
            "query": "p autoregressive distributed lag models",
            "preferred_chunk": "004__ch03",
            "page_hint": 46,
            "page_hint_type": "source_pdf_page",
            "search_layers": ["pdf_native"],
        }) + "\n", encoding="utf-8")
        self.run_cli(
            "locate-requests",
            "--project", str(project),
            "--requests", str(request_path),
            "--with-crops",
            "--adaptive-crops",
            "--render-crop-roles", "context_crop,page_position_highlight",
            "--max-crops-per-request", "2",
            "--vector-crops",
            "--render-review-panels",
        )
        rows = [json.loads(line) for line in (out / "locator_results.jsonl").read_text(encoding="utf-8").splitlines()]
        top = rows[0]["matches"][0]
        self.assertEqual(top["review_class"], "D_bad_local_match")
        self.assertTrue(top.get("primary_is_diagnostic_only"))
        self.assertFalse(top.get("primary_is_patch_candidate_evidence"))
        with (out / "crop_candidate_manifest.csv").open(encoding="utf-8") as f:
            manifest_rows = list(csv.DictReader(f))
        self.assertTrue(manifest_rows)
        self.assertTrue(all(row["is_diagnostic_only"].lower() == "true" for row in manifest_rows if row["crop_status"] == "rendered"))

    def test_v091_init_evidence_profile_creates_knob_files(self) -> None:
        project = self.make_project()
        self.run_cli("init-evidence-profile", "--project", str(project))
        out = project / "08_correction_workbench"
        profile = out / "evidence_profile.yaml"
        self.assertTrue(profile.exists())
        data = json.loads(profile.read_text(encoding="utf-8"))
        self.assertIn("reading_context_crop", data["crop_roles"])
        self.assertTrue((out / "profile_patch_proposals.jsonl").exists())
        self.assertTrue((out / "review_feedback.jsonl").exists())
        self.assertTrue((out / "profile_patch_log.jsonl").exists())

    def test_v091_profile_patch_rerenders_reading_context_crop(self) -> None:
        project = self.make_project()
        try:
            import pymupdf  # type: ignore
        except Exception:
            try:
                import fitz as pymupdf  # type: ignore
            except Exception:
                self.skipTest("PyMuPDF not installed")
        pdf = project / "source.pdf"
        doc = pymupdf.open()
        page = doc.new_page(width=612, height=792)
        page.insert_text((72, 100), "Before context line", fontsize=12)
        page.insert_text((72, 120), "For every arc (i, j) there also exists (j, i).", fontsize=12)
        page.insert_text((72, 140), "After context line", fontsize=12)
        doc.save(str(pdf))
        doc.close()

        self.run_cli("build-index", "--project", str(project), "--chunk", "004")
        self.run_cli(
            "build-pdf-index",
            "--project", str(project),
            "--chunk", "004__ch03__p0046-p0071__pristine",
            "--pdf", str(pdf),
            "--pdf-mode", "chunk",
        )
        out = project / "08_correction_workbench"
        req = out / "locator_requests.jsonl"
        req.write_text(json.dumps({
            "request_id": "req-profile",
            "family_id": "math_unknown_tokens_001",
            "query": "For every arc there also exists",
            "preferred_chunk": "004__ch03",
            "page_hint": 46,
            "page_hint_type": "source_pdf_page",
            "search_layers": ["pdf_native"],
        }) + "\n", encoding="utf-8")

        self.run_cli(
            "locate-requests",
            "--project", str(project),
            "--requests", str(req),
            "--with-crops",
            "--adaptive-crops",
            "--render-review-panels",
            "--max-crops-per-request", "2",
        )
        self.run_cli("init-evidence-profile", "--project", str(project))
        patches = out / "profile_patch_proposals.jsonl"
        patches.write_text(json.dumps({
            "patch_id": "profile-patch-001",
            "profile_patch": {
                "request_overrides": {
                    "req-profile": {
                        "reading_context_crop": {
                            "lines_before": 1,
                            "lines_after": 1,
                            "padding_pt": 20
                        }
                    }
                }
            }
        }) + "\n", encoding="utf-8")
        self.run_cli("apply-profile-patches", "--project", str(project), "--patches", str(patches))
        self.run_cli(
            "render-evidence-panels",
            "--project", str(project),
            "--request-ids", "req-profile",
            "--max-crops-per-request", "4",
            "--render-crop-roles", "reading_context_crop,evidence_crop",
        )
        with (out / "crop_candidate_manifest.csv").open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        reading_rows = [row for row in rows if row["request_id"] == "req-profile" and row["crop_role"] == "reading_context_crop"]
        self.assertTrue(reading_rows)
        self.assertTrue(any(row["crop_profile_source"] == "request_override" for row in reading_rows))
        self.assertTrue(any(int(row["reading_context_lines"] or "0") >= 3 for row in reading_rows))
        self.assertTrue((out / "evidence_packets" / "req-profile" / "review_panel.html").exists())



    def test_v092_sandbox_smoke_creates_quickstart_and_templates(self) -> None:
        project = self.make_project()
        self.run_cli("sandbox-smoke", "--project", str(project))
        out = project / "08_correction_workbench"
        self.assertTrue((out / "OCR_ASSISTANT_QUICKSTART.md").exists())
        self.assertTrue((out / "profile_patch_proposals.template.jsonl").exists())
        self.assertTrue((out / "questions_for_ocr_assistant.md").exists())
        self.assertTrue((out / "ocr_sandbox_smoke_report.md").exists())

    def test_v092_run_ocr_sandbox_test_uses_isolated_output(self) -> None:
        project = self.make_project()
        pdf = self.make_pdf(project, "For every arc (i, j) there also exists (j, i).")
        self.run_cli("build-index", "--project", str(project))
        self.run_cli(
            "build-pdf-index",
            "--project", str(project),
            "--chunk", "004__ch03__p0046-p0071__pristine",
            "--pdf", str(pdf),
            "--pdf-mode", "chunk",
        )
        out = project / "08_correction_workbench"
        req = out / "locator_requests.jsonl"
        req.write_text(json.dumps({
            "request_id": "req-sandbox",
            "family_id": "math_unknown_tokens_001",
            "query": "there also exists",
            "preferred_chunk": "004__ch03__p0046-p0071__pristine",
            "search_layers": ["pdf_native"],
        }) + "\n", encoding="utf-8")
        self.run_cli("run-ocr-sandbox-test", "--project", str(project), "--limit", "1", "--no-crops")
        sandbox = out / "ocr_sandbox_test"
        self.assertTrue((sandbox / "sandbox_locator_requests.jsonl").exists())
        self.assertTrue((sandbox / "locator_results.jsonl").exists())
        self.assertTrue((sandbox / "ocr_sandbox_test_report.md").exists())
        self.assertFalse((out / "locator_results.jsonl").exists())

    def test_v092_export_ocr_review_package_includes_selected_packet_and_templates(self) -> None:
        project = self.make_project()
        out = project / "08_correction_workbench"
        packet = out / "evidence_packets" / "req-export"
        packet.mkdir(parents=True, exist_ok=True)
        (packet / "metadata.json").write_text("{}", encoding="utf-8")
        (out / "locator_results.jsonl").write_text(json.dumps({
            "request_id": "req-export",
            "family_id": "family",
            "matches": [],
        }) + "\n", encoding="utf-8")
        self.run_cli("export-ocr-review-package", "--project", str(project), "--request-ids", "req-export")
        package = out / "ocr_review_package.zip"
        self.assertTrue(package.exists())
        import zipfile
        with zipfile.ZipFile(package) as zf:
            names = set(zf.namelist())
        self.assertIn("OCR_ASSISTANT_QUICKSTART.md", names)
        self.assertIn("profile_patch_proposals.template.jsonl", names)
        self.assertIn("evidence_packets/req-export/metadata.json", names)


    def prepare_v093_sandbox_project(self, request_id: str = "req-v093") -> tuple[Path, Path]:
        project = self.make_project()
        pdf = self.make_pdf(project, "For every arc (i, j) there also exists (j, i).")
        self.run_cli("build-index", "--project", str(project))
        self.run_cli(
            "build-pdf-index",
            "--project", str(project),
            "--chunk", "004__ch03__p0046-p0071__pristine",
            "--pdf", str(pdf),
            "--pdf-mode", "chunk",
        )
        out = project / "08_correction_workbench"
        (out / "locator_requests.jsonl").write_text(json.dumps({
            "request_id": request_id,
            "family_id": "math_unknown_tokens_001",
            "query": "there also exists",
            "preferred_chunk": "004__ch03__p0046-p0071__pristine",
            "search_layers": ["pdf_native"],
        }) + "\n", encoding="utf-8")
        return project, out

    def test_v093_run_id_creates_unique_run_dirs_and_fresh_cleans_only_selected_run(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-v093-fresh")
        self.run_cli("run-ocr-sandbox-test", "--project", str(project), "--run-id", "run_a", "--limit", "1", "--no-crops")
        self.run_cli("run-ocr-sandbox-test", "--project", str(project), "--run-id", "run_b", "--limit", "1", "--no-crops")

        run_a = out / "ocr_sandbox_runs" / "run_a"
        run_b = out / "ocr_sandbox_runs" / "run_b"
        self.assertTrue((run_a / "sandbox_locator_requests.jsonl").exists())
        self.assertTrue((run_b / "sandbox_locator_requests.jsonl").exists())

        stale = run_a / "stale_artifact.txt"
        stale.write_text("stale", encoding="utf-8")
        self.run_cli("run-ocr-sandbox-test", "--project", str(project), "--run-id", "run_a", "--fresh", "--limit", "1", "--no-crops")

        self.assertFalse(stale.exists())
        self.assertTrue(run_b.exists())
        self.assertFalse((out / "locator_results.jsonl").exists())
        self.assertTrue((out / "ocr_sandbox_test" / "locator_results.jsonl").exists())

    def test_v093_latest_pointer_and_summary_schema_are_written(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-v093-summary")
        self.run_cli("run-ocr-sandbox-test", "--project", str(project), "--run-id", "run_latest", "--limit", "1", "--no-crops")

        pointer_path = out / "ocr_sandbox_runs" / "latest_sandbox_run.json"
        pointer = json.loads(pointer_path.read_text(encoding="utf-8"))
        self.assertEqual(pointer["run_id"], "run_latest")

        summary_path = out / "ocr_sandbox_runs" / "run_latest" / "locator_results_summary.csv"
        with summary_path.open(encoding="utf-8") as f:
            reader = csv.DictReader(f)
            self.assertIn("request_id", reader.fieldnames or [])
            self.assertIn("applied_evidence_budget_class", reader.fieldnames or [])
            self.assertIn("evidence_budget_reason", reader.fieldnames or [])
            rows = list(reader)
        self.assertTrue(rows)
        self.assertEqual(rows[0]["request_id"], "req-v093-summary")

    def test_v093_export_latest_sandbox_run_is_self_contained(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-v093-export")
        self.run_cli("run-ocr-sandbox-test", "--project", str(project), "--run-id", "run_export", "--limit", "1", "--no-crops")

        run_dir = out / "ocr_sandbox_runs" / "run_export"
        packet = run_dir / "evidence_packets" / "req-v093-export"
        packet.mkdir(parents=True, exist_ok=True)
        (packet / "review_panel.html").write_text("<img src='crop.png'>", encoding="utf-8")
        (packet / "crop.png").write_bytes(b"not-a-real-image-but-packaged")
        (packet / "metadata.json").write_text(json.dumps({
            "request_id": "req-v093-export",
            "artifacts": {
                "review_panel_html": "08_correction_workbench/ocr_sandbox_runs/run_export/evidence_packets/req-v093-export/review_panel.html",
                "primary_crop_path": "08_correction_workbench/ocr_sandbox_runs/run_export/evidence_packets/req-v093-export/crop.png",
            },
        }), encoding="utf-8")

        self.run_cli("export-ocr-review-package", "--project", str(project), "--latest-sandbox-run")
        package = run_dir / "ocr_review_package_run_export.zip"
        self.assertTrue(package.exists())

        import zipfile
        with zipfile.ZipFile(package) as zf:
            names = set(zf.namelist())
            manifest = json.loads(zf.read("ocr_review_package_manifest.json").decode("utf-8"))
        self.assertEqual(manifest["source_run_id"], "run_export")
        self.assertIn("sandbox_run_manifest.json", names)
        self.assertIn("locator_results.jsonl", names)
        self.assertIn("evidence_packets/req-v093-export/metadata.json", names)
        self.assertIn("evidence_packets/req-v093-export/crop.png", names)

    def test_v093_bad_local_match_remains_diagnostic_only_in_rows(self) -> None:
        result = {
            "request_id": "req-bad",
            "family_id": "family",
            "status": "manual_review_required",
            "matches": [{
                "rank": 1,
                "review_class": "D_bad_local_match",
                "page_identity": "matched",
                "text_identity": "low",
                "crop_evidence": "context_only",
                "crop_status": "rendered",
                "crop_role": "evidence_crop",
                "primary_is_patch_candidate_evidence": True,
                "primary_is_diagnostic_only": False,
                "query_coverage": 0.1,
                "rare_token_coverage": 0.1,
                "crop_candidates": [{
                    "crop_role": "evidence_crop",
                    "crop_status": "rendered",
                    "is_diagnostic_only": False,
                }],
            }],
        }

        summary = sw.locator_summary_rows([result])
        self.assertEqual(summary[0]["primary_is_patch_candidate_evidence"], "false")
        self.assertEqual(summary[0]["primary_is_diagnostic_only"], "true")

        candidate_row = sw.crop_candidate_row(result, result["matches"][0], result["matches"][0]["crop_candidates"][0])
        self.assertFalse(candidate_row["is_patch_candidate_evidence"])
        self.assertTrue(candidate_row["is_diagnostic_only"])


    def test_v093_beta_semantic_crop_names_and_landscape_panel_slots(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-beta-panel")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_beta_panel",
            "--limit", "1",
            "--fresh",
        )

        packet = out / "ocr_sandbox_runs" / "run_beta_panel" / "evidence_packets" / "req-beta-panel"
        self.assertTrue(packet.exists())
        png_names = {path.name for path in packet.glob("*.png")}
        self.assertTrue(any(name.startswith("rank01_primary_") for name in png_names))
        self.assertTrue(any("reading_context_crop" in name for name in png_names))
        self.assertTrue(any("tight_evidence_crop" in name for name in png_names))
        self.assertFalse(any(name.startswith("crop_") for name in png_names if name != "review_panel.png"))

        metadata = json.loads((packet / "metadata.json").read_text(encoding="utf-8"))
        roles = {row["crop_role"] for row in metadata["crop_artifacts"]}
        self.assertIn("reading_context_crop", roles)
        self.assertIn("tight_evidence_crop", roles)
        self.assertEqual(metadata["panel_layout"], "landscape_semantic_slots")

        html = (packet / "review_panel.html").read_text(encoding="utf-8")
        self.assertIn("Reading context", html)
        self.assertIn("Tight evidence", html)
        self.assertIn("Page position", html)

        from PIL import Image
        with Image.open(packet / "review_panel.png") as panel:
            self.assertGreater(panel.width, panel.height)
        self.assertTrue((packet / "review_panel.pdf").exists())

        with (out / "ocr_sandbox_runs" / "run_beta_panel" / "crop_candidate_manifest.csv").open(encoding="utf-8") as f:
            reader = csv.DictReader(f)
            self.assertIn("candidate_rank", reader.fieldnames or [])
            self.assertIn("candidate_role", reader.fieldnames or [])
            self.assertIn("artifact_path", reader.fieldnames or [])
            rows = list(reader)
        self.assertTrue(any(row["crop_role"] == "tight_evidence_crop" for row in rows))

    def test_v093_beta_sandbox_profile_patch_and_selected_rerender(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-beta-one")
        requests = out / "locator_requests.jsonl"
        requests.write_text(
            requests.read_text(encoding="utf-8") +
            json.dumps({
                "request_id": "req-beta-two",
                "family_id": "math_unknown_tokens_001",
                "query": "there also exists",
                "preferred_chunk": "004__ch03__p0046-p0071__pristine",
                "search_layers": ["pdf_native"],
            }) + "\n",
            encoding="utf-8",
        )
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_beta_rerender",
            "--limit", "2",
            "--fresh",
        )

        run_dir = out / "ocr_sandbox_runs" / "run_beta_rerender"
        packet_one = run_dir / "evidence_packets" / "req-beta-one"
        packet_two = run_dir / "evidence_packets" / "req-beta-two"
        stale_one = packet_one / "stale.txt"
        stale_two = packet_two / "stale.txt"
        stale_one.write_text("stale one", encoding="utf-8")
        stale_two.write_text("stale two", encoding="utf-8")

        self.run_cli(
            "propose-profile-patch",
            "--project", str(project),
            "--sandbox-run", "run_beta_rerender",
            "--request-id", "req-beta-one",
            "--reading-context-lines-before", "4",
            "--reading-context-lines-after", "1",
            "--padding-pt", "21",
            "--reason", "beta test wider context",
        )
        proposals = run_dir / "profile_patch_proposals.jsonl"
        self.assertTrue(proposals.exists())

        self.run_cli(
            "apply-profile-patches",
            "--project", str(project),
            "--sandbox-run", "run_beta_rerender",
            "--patches", str(proposals),
        )
        profile = json.loads((run_dir / "evidence_profile.yaml").read_text(encoding="utf-8"))
        override = profile["request_overrides"]["req-beta-one"]["reading_context_crop"]
        self.assertEqual(override["lines_before"], 4)
        self.assertEqual(override["lines_after"], 1)
        self.assertEqual(override["padding_pt"], 21.0)

        self.run_cli(
            "render-evidence-panels",
            "--project", str(project),
            "--sandbox-run", "run_beta_rerender",
            "--request-ids", "req-beta-one",
            "--fresh",
        )
        self.assertFalse(stale_one.exists())
        self.assertTrue(stale_two.exists())

        metadata = json.loads((packet_one / "metadata.json").read_text(encoding="utf-8"))
        self.assertTrue(any(row.get("crop_profile_source") == "request_override" for row in metadata["crops"]))
        manifest = json.loads((run_dir / "sandbox_run_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["last_rerendered_request_ids"], ["req-beta-one"])

    def test_beta2a_export_include_all_packets_manifest_matches_zip(self) -> None:
        project = self.make_project()
        out = project / "08_correction_workbench"
        run_dir = out / "ocr_sandbox_runs" / "run_manifest_count"
        packets = run_dir / "evidence_packets"
        packets.mkdir(parents=True, exist_ok=True)
        results = []
        for i in range(1, 25):
            request_id = f"cur-{i:03d}"
            results.append({"request_id": request_id, "family_id": "family", "matches": []})
            packet = packets / request_id
            packet.mkdir(parents=True, exist_ok=True)
            (packet / "metadata.json").write_text(json.dumps({"request_id": request_id}), encoding="utf-8")
        (run_dir / "locator_results.jsonl").write_text(
            "".join(json.dumps(row) + "\n" for row in results),
            encoding="utf-8",
        )
        (run_dir / "sandbox_run_manifest.json").write_text(json.dumps({"run_id": "run_manifest_count"}), encoding="utf-8")

        self.run_cli(
            "export-ocr-review-package",
            "--project", str(project),
            "--sandbox-run", "run_manifest_count",
            "--include-all-packets",
        )

        package = run_dir / "ocr_review_package_run_manifest_count.zip"
        self.assertTrue(package.exists())
        import zipfile
        with zipfile.ZipFile(package) as zf:
            names = set(zf.namelist())
            manifest = json.loads(zf.read("ocr_review_package_manifest.json").decode("utf-8"))

        included_packet_dirs = {
            name.split("/")[1]
            for name in names
            if name.startswith("evidence_packets/") and name.endswith("/metadata.json")
        }
        self.assertEqual(len(included_packet_dirs), 24)
        self.assertEqual(len(manifest["request_ids_included"]), 24)
        self.assertEqual(manifest["physical_packet_folder_count"], 24)
        self.assertEqual(manifest["request_ids_missing_packets"], [])
        self.assertIn("cur-021", manifest["request_ids_included"])

    def test_beta2a_export_does_not_reference_missing_run_manifest(self) -> None:
        project = self.make_project()
        out = project / "08_correction_workbench"
        run_dir = out / "ocr_sandbox_runs" / "run_no_manifest"
        packet = run_dir / "evidence_packets" / "req-no-manifest"
        packet.mkdir(parents=True, exist_ok=True)
        (run_dir / "locator_results.jsonl").write_text(json.dumps({
            "request_id": "req-no-manifest",
            "family_id": "family",
            "matches": [],
        }) + "\n", encoding="utf-8")
        (packet / "metadata.json").write_text(json.dumps({"request_id": "req-no-manifest"}), encoding="utf-8")

        self.run_cli(
            "export-ocr-review-package",
            "--project", str(project),
            "--sandbox-run", "run_no_manifest",
            "--request-ids", "req-no-manifest",
        )

        package = run_dir / "ocr_review_package_run_no_manifest.zip"
        import zipfile
        with zipfile.ZipFile(package) as zf:
            manifest = json.loads(zf.read("ocr_review_package_manifest.json").decode("utf-8"))
            names = set(zf.namelist())

        self.assertEqual(manifest["source_run_manifest"], "")
        self.assertNotIn("sandbox_run_manifest.json", names)
        self.assertTrue(any("Sandbox run manifest not found" in warning for warning in manifest["warnings"]))

    def test_beta2a_locate_requests_direct_sandbox_writes_minimal_manifest(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-direct-route")
        run_dir = out / "ocr_sandbox_runs" / "direct_route"
        self.run_cli(
            "locate-requests",
            "--project", str(project),
            "--out-dir", str(run_dir),
            "--index", str(out / "conversion_index.jsonl"),
            "--requests", str(out / "locator_requests.jsonl"),
            "--run-id", "direct_route",
            "--batch-size", "1",
        )

        manifest = json.loads((run_dir / "sandbox_run_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["manifest_kind"], "direct_locate_requests")
        self.assertEqual(manifest["run_id"], "direct_route")
        self.assertEqual(manifest["locator_results_path"], "08_correction_workbench/ocr_sandbox_runs/direct_route/locator_results.jsonl")
        pointer = json.loads((out / "ocr_sandbox_runs" / "latest_sandbox_run.json").read_text(encoding="utf-8"))
        self.assertEqual(pointer["run_id"], "direct_route")

    def test_beta2a_run_ocr_sandbox_batch_resume(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-resume-one")
        requests = out / "locator_requests.jsonl"
        requests.write_text(
            requests.read_text(encoding="utf-8") +
            json.dumps({
                "request_id": "req-resume-two",
                "family_id": "math_unknown_tokens_001",
                "query": "there also exists",
                "preferred_chunk": "004__ch03__p0046-p0071__pristine",
                "search_layers": ["pdf_native"],
            }) + "\n",
            encoding="utf-8",
        )

        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_resume",
            "--limit", "2",
            "--batch-size", "1",
            "--fresh",
            "--no-crops",
        )
        run_dir = out / "ocr_sandbox_runs" / "run_resume"
        first_results = [json.loads(line) for line in (run_dir / "locator_results.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(first_results), 1)

        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_resume",
            "--limit", "2",
            "--batch-size", "1",
            "--resume",
            "--no-crops",
        )
        second_results = [json.loads(line) for line in (run_dir / "locator_results.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(second_results), 2)
        manifest = json.loads((run_dir / "sandbox_run_manifest.json").read_text(encoding="utf-8"))
        self.assertTrue(manifest["resume"])
        self.assertEqual(manifest["batch_size"], 1)

    def test_beta2a_profile_hash_changes_when_request_knob_changes(self) -> None:
        base = sw.default_evidence_profile()
        result = {"request_id": "req-hash", "family_id": "family", "matches": []}
        resolved_a = sw.resolve_evidence_profile_for_result(base, result)
        patched = sw.deep_merge_dict(base, {
            "request_overrides": {
                "req-hash": {
                    "reading_context_crop": {
                        "lines_before": 7,
                    },
                },
            },
        })
        resolved_b = sw.resolve_evidence_profile_for_result(patched, result)
        self.assertNotEqual(
            resolved_a["_resolved_profile_metadata"]["profile_hash"],
            resolved_b["_resolved_profile_metadata"]["profile_hash"],
        )
        self.assertEqual(resolved_b["_resolved_profile_metadata"]["profile_source"], "request_override")

    def test_beta2a_packet_metadata_and_summary_record_resolved_profile(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-profile-meta")
        profile = sw.default_evidence_profile()
        profile["profile_id"] = "test-profile"
        profile["request_overrides"] = {
            "req-profile-meta": {
                "reading_context_crop": {
                    "lines_before": 3,
                    "lines_after": 1,
                },
            },
        }
        (out / "evidence_profile.yaml").write_text(json.dumps(profile), encoding="utf-8")

        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_profile_meta",
            "--limit", "1",
            "--fresh",
        )

        run_dir = out / "ocr_sandbox_runs" / "run_profile_meta"
        packet = run_dir / "evidence_packets" / "req-profile-meta"
        metadata = json.loads((packet / "metadata.json").read_text(encoding="utf-8"))
        self.assertEqual(metadata["profile_id"], "test-profile")
        self.assertEqual(metadata["profile_source"], "request_override")
        self.assertEqual(metadata["request_override_id"], "req-profile-meta")
        self.assertTrue(metadata["profile_hash"])

        with (run_dir / "locator_results_summary.csv").open(encoding="utf-8") as f:
            reader = csv.DictReader(f)
            self.assertIn("profile_id", reader.fieldnames or [])
            self.assertIn("profile_hash", reader.fieldnames or [])
            rows = list(reader)
        self.assertTrue(rows)
        self.assertEqual(rows[0]["profile_id"], "test-profile")
        self.assertTrue(rows[0]["profile_hash"])



    def test_beta2b1_artifact_manifests_and_panel_model_are_written(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-beta2b1-model")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_beta2b1_model",
            "--limit", "1",
            "--fresh",
            "--vector-contact-sheet",
        )

        run_dir = out / "ocr_sandbox_runs" / "run_beta2b1_model"
        packet = run_dir / "evidence_packets" / "req-beta2b1-model"
        candidate_plan = run_dir / "candidate_crop_plan.csv"
        rendered_manifest = run_dir / "rendered_artifact_manifest.csv"
        crop_manifest = run_dir / "crop_candidate_manifest.csv"
        panel_model_path = packet / "panel_model.json"

        self.assertTrue(candidate_plan.exists())
        self.assertTrue(rendered_manifest.exists())
        self.assertTrue(crop_manifest.exists())
        self.assertTrue(panel_model_path.exists())

        with candidate_plan.open(encoding="utf-8") as f:
            plan_rows = list(csv.DictReader(f))
        self.assertTrue(plan_rows)
        self.assertIn("artifact_status", plan_rows[0])
        self.assertIn("capture_knobs_json", plan_rows[0])
        self.assertTrue(all(row["artifact_status"] for row in plan_rows))

        with rendered_manifest.open(encoding="utf-8") as f:
            rendered_rows = list(csv.DictReader(f))
        self.assertTrue(rendered_rows)
        self.assertTrue(all(row["artifact_status"] for row in rendered_rows))
        self.assertTrue(any(row["artifact_kind"] == "panel_model" for row in rendered_rows))
        self.assertTrue(any(row["artifact_kind"] == "contact_sheet" and row["is_preview_only"] == "true" for row in rendered_rows))
        self.assertTrue(any(row["artifact_kind"] == "vector_contact_sheet" and row["review_surface_role"] == "serious_overview_vector_atlas" for row in rendered_rows))

        with crop_manifest.open(encoding="utf-8") as f:
            crop_reader = csv.DictReader(f)
            self.assertIn("artifact_status", crop_reader.fieldnames or [])
            crop_rows = list(crop_reader)
        self.assertTrue(crop_rows)
        self.assertTrue(all(row["artifact_status"] for row in crop_rows))

        panel_model = json.loads(panel_model_path.read_text(encoding="utf-8"))
        self.assertEqual(panel_model["schema_version"], "section4.panel_model.v0.9.3-beta2b2")
        self.assertEqual(panel_model["render_policy"]["pdf_mode"], "vector_preferred_from_sidecar_pdf")
        self.assertFalse(panel_model["render_policy"]["strict_base_page_specs"])
        slot_ids = {slot["slot_id"] for slot in panel_model["slots"]}
        self.assertEqual({"page_position", "reading_context", "tight_evidence"}, slot_ids)
        reading_slot = next(slot for slot in panel_model["slots"] if slot["slot_id"] == "reading_context")
        self.assertTrue(reading_slot["vector_required_for_serious_review"])

        metadata = json.loads((packet / "metadata.json").read_text(encoding="utf-8"))
        self.assertIn("panel_model", metadata["artifacts"])
        self.assertTrue(any("artifact_status" in row for row in metadata["crop_artifacts"]))

    def test_beta2b1_export_includes_new_manifests_and_feedback_templates(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-beta2b1-export")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_beta2b1_export",
            "--limit", "1",
            "--fresh",
        )
        self.run_cli("export-ocr-review-package", "--project", str(project), "--sandbox-run", "run_beta2b1_export")

        run_dir = out / "ocr_sandbox_runs" / "run_beta2b1_export"
        package = run_dir / "ocr_review_package_run_beta2b1_export.zip"
        self.assertTrue(package.exists())

        import zipfile
        with zipfile.ZipFile(package) as zf:
            names = set(zf.namelist())
            package_manifest = json.loads(zf.read("ocr_review_package_manifest.json").decode("utf-8"))

        self.assertIn("candidate_crop_plan.csv", names)
        self.assertIn("rendered_artifact_manifest.csv", names)
        self.assertIn("review_feedback.template.jsonl", names)
        self.assertIn("profile_patch_proposals.template.jsonl", names)
        self.assertIn("evidence_packets/req-beta2b1-export/panel_model.json", names)
        self.assertIn("artifact_counts_by_status", package_manifest)
        self.assertIn("artifact_counts_by_role", package_manifest)
        self.assertTrue(package_manifest["profile_hashes_included"])

    def test_beta2b1_review_feedback_and_profile_patch_templates_are_structured(self) -> None:
        project = self.make_project()
        self.run_cli("sandbox-smoke", "--project", str(project), "--overwrite-templates")
        out = project / "08_correction_workbench"

        feedback_rows = [
            json.loads(line)
            for line in (out / "review_feedback.template.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        patch_rows = [
            json.loads(line)
            for line in (out / "profile_patch_proposals.template.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

        self.assertTrue(feedback_rows)
        self.assertTrue(patch_rows)
        self.assertTrue(all("feedback_class" in row for row in feedback_rows))
        self.assertTrue(all("feedback_class" in row for row in patch_rows))
        self.assertTrue(any(row.get("feedback_class") == "slot_too_small" for row in patch_rows))
        self.assertTrue(any(row.get("feedback_class") == "vector_panel_needed" for row in feedback_rows))

    def test_beta2b1_panel_model_records_relaxed_layout_warning_for_tiny_slot(self) -> None:
        project = self.make_project()
        packet = project / "08_correction_workbench" / "evidence_packets" / "req-tiny-slot"
        packet.mkdir(parents=True, exist_ok=True)
        result = {
            "request_id": "req-tiny-slot",
            "query": "A very long query that could make a header unreadable " * 20,
            "resolved_panel_knobs": {
                "panel": {
                    "width_pt": 600,
                    "height_pt": 400,
                    "strict_base_page_specs": False,
                    "header": {"query_wrap_chars": 30},
                    "slots": {
                        "reading_context_crop": {"min_width_pt": 300},
                    },
                }
            },
            "matches": [{
                "rank": 1,
                "review_class": "A_patch_candidate",
                "matched_page": 1,
                "query_coverage": 1.0,
                "rare_token_coverage": 1.0,
            }],
        }
        crops = [{
            "crop_role": "reading_context_crop",
            "candidate_rank": 1,
            "candidate_role": "primary",
            "crop_pdf_path": "08_correction_workbench/evidence_packets/req-tiny-slot/reading.pdf",
            "crop_png_path": "08_correction_workbench/evidence_packets/req-tiny-slot/reading.png",
            "display": {"slot": "main_evidence", "slot_width_pct": 5},
            "crop_width_px": 5000,
            "crop_height_px": 400,
            "is_diagnostic_only": False,
        }]

        model = sw.build_panel_model(project, packet, result, crops, artifacts={})
        warning_codes = {row["warning_code"] for row in model["warnings"]}
        self.assertIn("slot_below_min_width", warning_codes)
        self.assertIn("extreme_crop_aspect_ratio", warning_codes)
        self.assertIn("header_query_long", warning_codes)
        self.assertEqual(model["render_policy"]["slot_overflow_policy"], "if a vector crop would become unreadable, expand/reflow page and record the change instead of forcing the prescribed division")


    def test_beta2b2_prototype_writes_isolated_outputs_and_preserves_production(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-beta2b2-proto")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_beta2b2_proto",
            "--limit", "1",
            "--fresh",
        )
        run_dir = out / "ocr_sandbox_runs" / "run_beta2b2_proto"
        packet = run_dir / "evidence_packets" / "req-beta2b2-proto"
        production_png = packet / "review_panel.png"
        production_pdf = packet / "review_panel.pdf"
        before_png = production_png.read_bytes()
        before_pdf = production_pdf.read_bytes()

        self.run_cli(
            "render-review-panel-prototype",
            "--project", str(project),
            "--sandbox-run", "run_beta2b2_proto",
            "--request-id", "req-beta2b2-proto",
            "--prototype-id", "proto_b2",
            "--mode", "both",
            "--fresh",
            "--debug-overlays",
            "--include-current-comparison",
        )

        proto = packet / "panel_prototype" / "proto_b2"
        self.assertTrue((proto / "prototype_panel.pdf").exists())
        self.assertTrue((proto / "prototype_panel_preview.png").exists())
        self.assertTrue((proto / "prototype_panel_debug_overlay.png").exists())
        self.assertTrue((proto / "current_vs_prototype.png").exists())
        self.assertTrue((proto / "prototype_panel_model_snapshot.json").exists())
        self.assertTrue((proto / "prototype_render_manifest.json").exists())
        self.assertTrue((proto / "prototype_render_report.md").exists())
        self.assertEqual(before_png, production_png.read_bytes())
        self.assertEqual(before_pdf, production_pdf.read_bytes())

        run_proto = run_dir / "panel_prototypes" / "proto_b2"
        self.assertTrue((run_proto / "prototype_index.html").exists())
        self.assertTrue((run_proto / "prototype_render_manifest.csv").exists())
        self.assertTrue((run_proto / "prototype_review_checklist.md").exists())
        self.assertTrue((run_proto / "prototype_visual_contact_sheet.png").exists())
        self.assertTrue((run_proto / "prototype_vector_contact_sheet.pdf").exists())

        manifest = json.loads((proto / "prototype_render_manifest.json").read_text(encoding="utf-8"))
        self.assertTrue(manifest["production_panel_untouched"])
        self.assertIn(manifest["pdf_status"], sw.PROTOTYPE_PDF_STATUS_VALUES)
        self.assertIn("prototype_panel_pdf", manifest["output_files"])

    def test_beta2b2_prototype_pdf_prefers_vector_sidecars_and_has_selectable_header(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-beta2b2-vector")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_beta2b2_vector",
            "--limit", "1",
            "--fresh",
        )
        self.run_cli(
            "render-review-panel-prototype",
            "--project", str(project),
            "--sandbox-run", "run_beta2b2_vector",
            "--request-id", "req-beta2b2-vector",
            "--prototype-id", "proto_vector",
            "--mode", "both",
            "--fresh",
        )
        packet = out / "ocr_sandbox_runs" / "run_beta2b2_vector" / "evidence_packets" / "req-beta2b2-vector"
        proto = packet / "panel_prototype" / "proto_vector"
        manifest = json.loads((proto / "prototype_render_manifest.json").read_text(encoding="utf-8"))
        self.assertTrue(manifest["used_vector_sidecars"])
        self.assertEqual(manifest["used_raster_fallbacks"], [])

        try:
            import pymupdf  # type: ignore
        except Exception:
            import fitz as pymupdf  # type: ignore
        doc = pymupdf.open(str(proto / "prototype_panel.pdf"))
        try:
            text = doc[0].get_text()
        finally:
            doc.close()
        self.assertIn("req-beta2b2-vector", text)
        self.assertIn("Query:", text)

    def test_beta2b2_export_includes_prototypes_only_when_requested(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-beta2b2-export")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_beta2b2_export",
            "--limit", "1",
            "--fresh",
        )
        self.run_cli(
            "render-review-panel-prototype",
            "--project", str(project),
            "--sandbox-run", "run_beta2b2_export",
            "--request-id", "req-beta2b2-export",
            "--prototype-id", "proto_export",
            "--mode", "both",
            "--fresh",
        )
        run_dir = out / "ocr_sandbox_runs" / "run_beta2b2_export"
        no_proto = run_dir / "package_no_proto.zip"
        with_proto = run_dir / "package_with_proto.zip"
        self.run_cli(
            "export-ocr-review-package",
            "--project", str(project),
            "--sandbox-run", "run_beta2b2_export",
            "--output", str(no_proto),
        )
        self.run_cli(
            "export-ocr-review-package",
            "--project", str(project),
            "--sandbox-run", "run_beta2b2_export",
            "--include-panel-prototypes",
            "--prototype-id", "proto_export",
            "--output", str(with_proto),
        )

        import zipfile
        with zipfile.ZipFile(no_proto) as zf:
            no_names = set(zf.namelist())
            no_manifest = json.loads(zf.read("ocr_review_package_manifest.json").decode("utf-8"))
        with zipfile.ZipFile(with_proto) as zf:
            yes_names = set(zf.namelist())
            yes_manifest = json.loads(zf.read("ocr_review_package_manifest.json").decode("utf-8"))

        self.assertFalse(any("panel_prototype" in name for name in no_names))
        self.assertFalse(no_manifest["include_panel_prototypes"])
        self.assertTrue(any("panel_prototype/proto_export/prototype_panel.pdf" in name for name in yes_names))
        self.assertTrue(any(name.startswith("panel_prototypes/proto_export/") for name in yes_names))
        self.assertTrue(yes_manifest["include_panel_prototypes"])
        self.assertEqual(yes_manifest["prototype_ids_included"], ["proto_export"])

    def test_beta2b2_layout_relaxation_records_warning_for_tiny_vector_slot(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-beta2b2-relax")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_beta2b2_relax",
            "--limit", "1",
            "--fresh",
        )
        packet = out / "ocr_sandbox_runs" / "run_beta2b2_relax" / "evidence_packets" / "req-beta2b2-relax"
        panel_model_path = packet / "panel_model.json"
        panel_model = json.loads(panel_model_path.read_text(encoding="utf-8"))
        panel_model["render_policy"]["width_pt"] = 220
        panel_model["render_policy"]["height_pt"] = 220
        for slot in panel_model["slots"]:
            if slot["slot_id"] == "reading_context":
                slot["slot_ratio"] = 0.05
                slot["min_width_pt"] = 320
        panel_model_path.write_text(json.dumps(panel_model, ensure_ascii=False, indent=2), encoding="utf-8")

        self.run_cli(
            "render-review-panel-prototype",
            "--project", str(project),
            "--sandbox-run", "run_beta2b2_relax",
            "--request-id", "req-beta2b2-relax",
            "--prototype-id", "proto_relax",
            "--mode", "both",
            "--fresh",
        )
        manifest = json.loads((packet / "panel_prototype" / "proto_relax" / "prototype_render_manifest.json").read_text(encoding="utf-8"))
        self.assertTrue(manifest["layout_relaxation_applied"])
        self.assertTrue(any("expanded" in step for step in manifest["layout_relaxation_steps"]))
        warning_codes = {warning.get("warning_code") for warning in manifest["warnings"]}
        self.assertIn("prototype_layout_relaxed", warning_codes)

    def test_beta2b2_vector_mode_missing_sidecar_is_explicit(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-beta2b2-missing")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_beta2b2_missing",
            "--limit", "1",
            "--fresh",
        )
        packet = out / "ocr_sandbox_runs" / "run_beta2b2_missing" / "evidence_packets" / "req-beta2b2-missing"
        panel_model_path = packet / "panel_model.json"
        panel_model = json.loads(panel_model_path.read_text(encoding="utf-8"))
        for slot in panel_model["slots"]:
            if slot["slot_id"] == "reading_context":
                slot["project_artifact_path"] = ""
                slot["artifact_path"] = ""
                slot["project_fallback_image_path"] = ""
                slot["fallback_image_path"] = ""
        panel_model_path.write_text(json.dumps(panel_model, ensure_ascii=False, indent=2), encoding="utf-8")

        self.run_cli(
            "render-review-panel-prototype",
            "--project", str(project),
            "--sandbox-run", "run_beta2b2_missing",
            "--request-id", "req-beta2b2-missing",
            "--prototype-id", "proto_missing",
            "--mode", "vector",
            "--fresh",
        )
        manifest = json.loads((packet / "panel_prototype" / "proto_missing" / "prototype_render_manifest.json").read_text(encoding="utf-8"))
        missing_slots = {row.get("slot_id") for row in manifest["missing_sidecars"]}
        self.assertIn("reading_context", missing_slots)
        self.assertIn(manifest["pdf_status"], sw.PROTOTYPE_PDF_STATUS_VALUES)



    def test_beta2b3a_sandbox_emits_semantic_state_by_default(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-beta2b3a-state")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_beta2b3a_state",
            "--limit", "1",
            "--no-crops",
        )
        run_dir = out / "ocr_sandbox_runs" / "run_beta2b3a_state"
        for name in [
            "mineru_semantic_index.jsonl",
            "semantic_anchor_map.jsonl",
            "semantic_evidence_state.jsonl",
            "semantic_mismatch_warnings.jsonl",
            "semantic_state_summary.csv",
            "semantic_state_report.md",
        ]:
            self.assertTrue((run_dir / name).exists(), name)
        state_rows = [json.loads(line) for line in (run_dir / "semantic_evidence_state.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(state_rows), 1)
        self.assertIn(state_rows[0]["semantic_family"], sw.SEMANTIC_FAMILIES)
        packet_state = run_dir / "evidence_packets" / "req-beta2b3a-state" / "semantic_state.json"
        self.assertTrue(packet_state.exists())

    def test_beta2b3a_summary_csv_records_semantic_columns(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-beta2b3a-summary")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_beta2b3a_summary",
            "--limit", "1",
            "--no-crops",
        )
        summary_path = out / "ocr_sandbox_runs" / "run_beta2b3a_summary" / "locator_results_summary.csv"
        with summary_path.open(encoding="utf-8") as f:
            reader = csv.DictReader(f)
            fields = reader.fieldnames or []
            rows = list(reader)
        self.assertIn("semantic_family", fields)
        self.assertIn("primary_mineru_type", fields)
        self.assertIn("semantic_anchor_status", fields)
        self.assertIn("semantic_warning_count", fields)
        self.assertTrue(rows)
        self.assertIn(rows[0]["semantic_family"], sw.SEMANTIC_FAMILIES)

    def test_beta2b3a_build_semantic_state_command_rebuilds_without_rendering(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-beta2b3a-rebuild")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_beta2b3a_rebuild",
            "--limit", "1",
            "--no-crops",
            "--no-semantic-state",
        )
        run_dir = out / "ocr_sandbox_runs" / "run_beta2b3a_rebuild"
        self.assertFalse((run_dir / "semantic_evidence_state.jsonl").exists())
        self.run_cli(
            "build-semantic-state",
            "--project", str(project),
            "--sandbox-run", "run_beta2b3a_rebuild",
            "--all",
        )
        self.assertTrue((run_dir / "semantic_evidence_state.jsonl").exists())
        state = json.loads((run_dir / "evidence_packets" / "req-beta2b3a-rebuild" / "semantic_state.json").read_text(encoding="utf-8"))
        self.assertIn("recommended_evidence_families", state)

    def test_beta2b3a_semantic_family_classifier_core_types(self) -> None:
        self.assertEqual(sw.semantic_family_for_type("title", text_level=1), "title_heading")
        self.assertEqual(sw.semantic_family_for_type("inline_equation"), "inline_math_high_attention")
        self.assertEqual(sw.semantic_family_for_type("equation_interline"), "interline_equation")
        self.assertEqual(sw.semantic_family_for_type("table"), "table_structured")
        self.assertEqual(sw.semantic_family_for_type("header", discarded=True), "auxiliary_page_block")

    def test_beta2b3a_inline_math_warning_is_high_severity(self) -> None:
        result = {"request_id": "req-inline", "query": "Let \\mathbb{R} be complete."}
        match = {"rank": 1, "review_class": "A_patch_candidate", "markdown_text": "Let R be complete."}
        node = {
            "semantic_node_id": "node-inline",
            "mineru_type": "inline_equation",
            "node_level": "span",
            "text": "\\mathbb{R}",
        }
        state = {
            "request_id": "req-inline",
            "review_class": "A_patch_candidate",
            "semantic_family": "inline_math_high_attention",
            "primary_mineru_type": "inline_equation",
            "semantic_anchor_status": "mapped",
        }
        warnings = sw.semantic_warning_rows_for_state(result, match, node, state)
        high = [row for row in warnings if row["warning_type"] == "inline_math_degradation_possible"]
        self.assertTrue(high)
        self.assertEqual(high[0]["severity"], "high")

    def test_beta2b3a_auxiliary_warning_is_diagnostic_only(self) -> None:
        result = {"request_id": "req-header", "query": "Chapter header"}
        match = {"rank": 1, "review_class": "A_patch_candidate"}
        node = {
            "semantic_node_id": "node-header",
            "mineru_type": "header",
            "node_level": "block",
            "text": "Chapter header",
        }
        state = {
            "request_id": "req-header",
            "review_class": "A_patch_candidate",
            "semantic_family": "auxiliary_page_block",
            "primary_mineru_type": "header",
            "semantic_anchor_status": "mapped",
        }
        warnings = sw.semantic_warning_rows_for_state(result, match, node, state)
        self.assertTrue(any(row["diagnostic_only"] for row in warnings))
        self.assertTrue(any(row["warning_type"] == "repeated_header_false_match" for row in warnings))

    def test_beta2b3a_export_includes_semantic_state_files(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-beta2b3a-export")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_beta2b3a_export",
            "--limit", "1",
            "--no-crops",
        )
        self.run_cli(
            "export-ocr-review-package",
            "--project", str(project),
            "--sandbox-run", "run_beta2b3a_export",
            "--include-all-packets",
        )
        package = out / "ocr_sandbox_runs" / "run_beta2b3a_export" / "ocr_review_package_run_beta2b3a_export.zip"
        self.assertTrue(package.exists())
        import zipfile
        with zipfile.ZipFile(package) as zf:
            names = set(zf.namelist())
            manifest = json.loads(zf.read("ocr_review_package_manifest.json").decode("utf-8"))
        self.assertIn("semantic_evidence_state.jsonl", names)
        self.assertIn("semantic_state_summary.csv", names)
        self.assertIn("evidence_packets/req-beta2b3a-export/semantic_state.json", names)
        self.assertEqual(manifest["semantic_state_generation_status"], "written")
        self.assertGreaterEqual(manifest["semantic_warning_count"], 0)


    def test_beta2b3a1_semantic_index_preserves_bbox_provenance_and_page_size(self) -> None:
        project = self.make_project()
        row = sw.row_base(project, "chunk_p1-p1", "mineru_json", project / "layout.json", "json_block", 0, 1)
        row.update({
            "type": "text",
            "block_type": "text",
            "block_source": "para_blocks",
            "mineru_text": "Trusted page-size row",
            "text": "Trusted page-size row",
            "page_size": [1000.0, 1500.0],
        })
        sw.set_raw_bbox(row, [10, 20, 300, 80], "mineru_json_raw", pdf_normalized=False)
        row = sw.finalize_index_row(row)

        semantic = sw.build_mineru_semantic_index(project, [row])
        self.assertEqual(len(semantic), 1)
        node = semantic[0]
        self.assertEqual(node["raw_bbox"], [10.0, 20.0, 300.0, 80.0])
        self.assertEqual(node["raw_bbox_coordinate_system"], "mineru_json_raw")
        self.assertEqual(node["render_bbox_pdf_points"], "")
        self.assertFalse(node["bbox_trusted_for_render"])
        self.assertEqual(node["page_size"], [1000.0, 1500.0])
        self.assertFalse(node["page_boundary_metrics_trusted"])

    def test_beta2b3a1_page_split_warning_requires_trusted_boundary_metrics(self) -> None:
        result = {"request_id": "req-boundary", "query": "near boundary"}
        match = {"rank": 1, "review_class": "A_patch_candidate"}
        node = {
            "semantic_node_id": "node-boundary",
            "mineru_type": "text",
            "node_level": "block",
            "text": "near boundary",
        }
        state = {
            "request_id": "req-boundary",
            "review_class": "A_patch_candidate",
            "semantic_family": "body_text",
            "primary_mineru_type": "text",
            "semantic_anchor_status": "mapped",
            "page_boundary_position": "unknown_untrusted",
        }
        warnings = sw.semantic_warning_rows_for_state(result, match, node, state)
        self.assertFalse(any(row["warning_type"] == "page_split_context_possible" for row in warnings))

    def test_beta2b3a1_title_overlay_promotes_low_level_text_anchor(self) -> None:
        project = self.make_project()
        title_parent = {
            "schema_version": sw.SCHEMA_VERSION,
            "generated_at": sw.now(),
            "chunk_id": "chunk_p1-p1",
            "source_layer": "mineru_json",
            "source_path": "04_normalized_mineru/chunk_p1-p1/content_list_v2.json",
            "source_role": "content_list_v2",
            "unit_id": "title-parent",
            "unit_kind": "json_block",
            "page_idx": 0,
            "mineru_page_idx": 0,
            "source_pdf_page": 1,
            "block_index": 1,
            "line_index": "",
            "span_index": "",
            "type": "title",
            "block_type": "title",
            "block_source": "content_list_v2",
            "text_level": 1,
            "mineru_text": "MODELS WITH TREND",
            "text": "MODELS WITH TREND",
            "bbox_raw": [90, 90, 410, 140],
            "raw_bbox": [90, 90, 410, 140],
            "bbox_space": "mineru_json_raw",
            "raw_bbox_coordinate_system": "mineru_json_raw",
            "bbox_pdf": None,
            "render_bbox_pdf_points": None,
            "page_size": [1000, 1500],
            "image_path": "",
            "export_status": "included",
            "confidence": "high",
        }
        low_line = dict(title_parent)
        low_line.update({
            "unit_id": "low-line",
            "unit_kind": "json_line",
            "source_path": "04_normalized_mineru/chunk_p1-p1/layout.json",
            "source_role": "layout",
            "type": "text",
            "block_type": "text",
            "block_source": "para_blocks.lines",
            "text_level": "",
            "bbox_raw": [100, 100, 390, 125],
            "raw_bbox": [100, 100, 390, 125],
        })
        results = [{
            "request_id": "req-title",
            "family_id": "probe",
            "query": "MODELS WITH TREND",
            "matches": [{
                "rank": 1,
                "unit_id": "low-line",
                "review_class": "A_patch_candidate",
                "mineru_text": "MODELS WITH TREND",
                "markdown_text": "MODELS WITH TREND",
            }],
        }]
        built = sw.build_semantic_state_rows(project, project / "out", [low_line, title_parent], results)
        state = built["state_rows"][0]
        self.assertEqual(state["semantic_family"], "title_heading")
        self.assertEqual(state["matched_semantic_node_id"], sw.build_mineru_semantic_index(project, [low_line])[0]["semantic_node_id"])
        self.assertTrue(state["semantic_promotion_applied"])
        self.assertTrue(state["semantic_parent_node_id"])



    def test_beta2b3b_warning_rows_inherit_diagnostic_only(self) -> None:
        project = self.make_project()
        row = {
            "schema_version": sw.SCHEMA_VERSION,
            "generated_at": sw.now(),
            "chunk_id": "chunk_math",
            "source_layer": "mineru_json",
            "source_path": "04_normalized_mineru/chunk_math/content_list.json",
            "source_role": "content_list",
            "unit_id": "inline-math-node",
            "unit_kind": "json_span",
            "page_idx": 0,
            "mineru_page_idx": 0,
            "source_pdf_page": 1,
            "block_index": 1,
            "line_index": 1,
            "span_index": 1,
            "type": "inline_equation",
            "block_type": "inline_equation",
            "text": r"\mathbb{R}",
            "mineru_text": r"\mathbb{R}",
            "bbox_raw": [100, 100, 180, 120],
            "raw_bbox": [100, 100, 180, 120],
            "bbox_space": "mineru_json_raw",
            "raw_bbox_coordinate_system": "mineru_json_raw",
            "page_size": [600, 800],
        }
        results = [{
            "request_id": "req-inline-d",
            "family_id": "math",
            "query": r"\mathbb{R}",
            "matches": [{
                "rank": 1,
                "unit_id": "inline-math-node",
                "review_class": "D_bad_local_match",
                "mineru_text": r"\mathbb{R}",
                "markdown_text": "R",
            }],
        }]
        built = sw.build_semantic_state_rows(project, project / "out", [row], results)
        self.assertTrue(built["state_rows"][0]["diagnostic_only"])
        self.assertTrue(built["warning_rows"])
        self.assertTrue(all(sw.bool_value(w["diagnostic_only"]) for w in built["warning_rows"]))
        self.assertTrue(all(not sw.bool_value(w["patch_candidate_allowed"]) for w in built["warning_rows"]))
        self.assertTrue(all(w["warning_patch_policy"] == "review_only" for w in built["warning_rows"]))

    def test_beta2b3b_capture_plan_written_and_blocks_untrusted_bbox(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-beta2b3b-plan")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_beta2b3b_plan",
            "--limit", "1",
            "--no-crops",
        )
        run_dir = out / "ocr_sandbox_runs" / "run_beta2b3b_plan"
        plan_path = run_dir / "semantic_capture_plan.jsonl"
        summary_path = run_dir / "semantic_capture_plan_summary.csv"
        report_path = run_dir / "semantic_capture_plan_report.md"
        policy_path = run_dir / "capture_policy_resolution.json"
        for path in [plan_path, summary_path, report_path, policy_path]:
            self.assertTrue(path.exists(), path)
        plan_rows = [json.loads(line) for line in plan_path.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(plan_rows), 1)
        self.assertIn("planned_layers", plan_rows[0])
        statuses = {layer["status"] for layer in plan_rows[0]["planned_layers"]}
        self.assertTrue(statuses)
        self.assertTrue(any(layer["requires_bbox_conversion"] for layer in plan_rows[0]["planned_layers"] if layer["source_kind"] == "source_pdf"))
        packet_plan = run_dir / "evidence_packets" / "req-beta2b3b-plan" / "semantic_capture_plan.json"
        self.assertTrue(packet_plan.exists())

    def test_beta2b3b_build_capture_plan_command_rebuilds_without_locator(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-beta2b3b-rebuild")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_beta2b3b_rebuild",
            "--limit", "1",
            "--no-crops",
            "--no-capture-plan",
        )
        run_dir = out / "ocr_sandbox_runs" / "run_beta2b3b_rebuild"
        self.assertFalse((run_dir / "semantic_capture_plan.jsonl").exists())
        self.run_cli(
            "build-capture-plan",
            "--project", str(project),
            "--sandbox-run", "run_beta2b3b_rebuild",
            "--all",
        )
        self.assertTrue((run_dir / "semantic_capture_plan.jsonl").exists())
        manifest = json.loads((run_dir / "sandbox_run_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["semantic_capture_plan_generation_status"], "written")
        self.assertEqual(manifest["semantic_capture_plan_row_count"], 1)

    def test_beta2b3b_no_semantic_state_suppresses_capture_plan(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-beta2b3b-nos")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_beta2b3b_no_semantic",
            "--limit", "1",
            "--no-crops",
            "--no-semantic-state",
        )
        run_dir = out / "ocr_sandbox_runs" / "run_beta2b3b_no_semantic"
        self.assertFalse((run_dir / "semantic_evidence_state.jsonl").exists())
        self.assertFalse((run_dir / "semantic_capture_plan.jsonl").exists())
        manifest = json.loads((run_dir / "sandbox_run_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["semantic_capture_plan_generation_status"], "disabled")

    def test_beta2b3b_export_includes_capture_plan_files(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-beta2b3b-export")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_beta2b3b_export",
            "--limit", "1",
            "--no-crops",
        )
        package_path = out / "ocr_sandbox_runs" / "run_beta2b3b_export" / "pkg.zip"
        self.run_cli(
            "export-ocr-review-package",
            "--project", str(project),
            "--sandbox-run", "run_beta2b3b_export",
            "--output", str(package_path),
            "--include-all-packets",
        )
        with zipfile.ZipFile(package_path) as zf:
            names = set(zf.namelist())
            self.assertIn("semantic_capture_plan.jsonl", names)
            self.assertIn("semantic_capture_plan_summary.csv", names)
            self.assertIn("semantic_capture_plan_report.md", names)
            self.assertIn("capture_policy_resolution.json", names)
            manifest = json.loads(zf.read("ocr_review_package_manifest.json").decode("utf-8"))
        self.assertEqual(manifest["capture_plan_row_count"], 1)
        self.assertTrue(manifest["semantic_capture_plan_files_included"])
        self.assertTrue(manifest["capture_plan_status_counts"])

    def test_beta2b3c0_flattened_layer_files_written_and_match_nested_layers(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-beta2b3c0-flat")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_beta2b3c0_flat",
            "--limit", "1",
            "--no-crops",
        )
        run_dir = out / "ocr_sandbox_runs" / "run_beta2b3c0_flat"
        nested_rows = [json.loads(line) for line in (run_dir / "semantic_capture_plan.jsonl").read_text(encoding="utf-8").splitlines()]
        layer_rows = [json.loads(line) for line in (run_dir / "semantic_capture_plan_layers.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertTrue((run_dir / "semantic_capture_plan_layers.csv").exists())
        nested_count = sum(len(row.get("planned_layers", [])) + len(row.get("skipped_layers", [])) for row in nested_rows)
        self.assertEqual(len(layer_rows), nested_count)
        self.assertTrue(all("render_readiness_status" in row for row in layer_rows))
        self.assertTrue(all("resolved_capture_policy_hash" in row for row in layer_rows))
        self.assertTrue(any(isinstance(row.get("diagnostic_only"), bool) for row in layer_rows))
        self.assertTrue(all(isinstance(row.get("all_blockers"), list) for row in layer_rows))

    def test_beta2b3c0_layer_views_present_and_documented(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-beta2b3c0-views")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_beta2b3c0_views",
            "--limit", "1",
            "--no-crops",
        )
        run_dir = out / "ocr_sandbox_runs" / "run_beta2b3c0_views"
        plan = json.loads((run_dir / "semantic_capture_plan.jsonl").read_text(encoding="utf-8").splitlines()[0])
        self.assertIn("layer_views", plan)
        self.assertIn("skipped_layers_are_separate_unselected_candidate_layers", plan["layer_view_semantics"])
        blocked_ids = {layer["layer_id"] for layer in plan["layer_views"]["blocked"]}
        planned_ids = {layer["layer_id"] for layer in plan["planned_layers"]}
        self.assertTrue(blocked_ids.issubset(planned_ids))
        report = (run_dir / "semantic_capture_plan_report.md").read_text(encoding="utf-8")
        self.assertIn("Layer-view semantics", report)

    def test_beta2b3c0_diagnostic_layer_keeps_bbox_secondary_blocker(self) -> None:
        project = self.make_project()
        state = {
            "request_id": "req-d-inline",
            "candidate_rank": 1,
            "review_class": "D_bad_local_match",
            "diagnostic_only": True,
            "semantic_family": "inline_math_high_attention",
            "primary_mineru_type": "inline_equation",
            "semantic_node_id": "node-inline",
            "escalation_reasons": ["inline_math_sensitive"],
        }
        node = {
            "semantic_node_id": "node-inline",
            "raw_bbox": [100, 100, 200, 120],
            "raw_bbox_coordinate_system": "mineru_json_raw",
            "bbox_trusted_for_render": False,
        }
        built = sw.build_capture_plan_rows(project, project / "out", [state], [node])
        layer = next(layer for layer in built["plan_rows"][0]["planned_layers"] if layer["source_kind"] == "source_pdf")
        self.assertEqual(layer["primary_blocker"], "diagnostic_only_review_class_or_policy")
        self.assertIn("bbox_coordinate_conversion_not_trusted", layer["secondary_blockers"])
        self.assertEqual(layer["render_readiness_status"], "blocked_diagnostic_only")
        self.assertTrue(layer["requires_bbox_conversion"])

    def test_beta2b3c0_visual_asset_layer_marked_visual_asset_ready(self) -> None:
        project = self.make_project()
        state = {
            "request_id": "req-equation",
            "candidate_rank": 1,
            "review_class": "A_patch_candidate",
            "diagnostic_only": False,
            "semantic_family": "interline_equation",
            "primary_mineru_type": "equation",
            "semantic_node_id": "node-eq",
        }
        node = {
            "semantic_node_id": "node-eq",
            "image_path": "images/equation_001.png",
            "raw_bbox": [100, 100, 200, 150],
            "raw_bbox_coordinate_system": "mineru_json_raw",
            "bbox_trusted_for_render": False,
        }
        built = sw.build_capture_plan_rows(project, project / "out", [state], [node])
        layer = next(layer for layer in built["plan_rows"][0]["planned_layers"] if layer["layer_id"] == "mineru_visual_asset")
        self.assertEqual(layer["render_readiness_status"], "visual_asset_ready")
        self.assertEqual(layer["status"], "planned_visual_asset_available")

    def test_beta2b3c0_source_pdf_layer_blocked_until_bbox_conversion(self) -> None:
        project = self.make_project()
        state = {
            "request_id": "req-body",
            "candidate_rank": 1,
            "review_class": "A_patch_candidate",
            "diagnostic_only": False,
            "semantic_family": "body_text",
            "primary_mineru_type": "text",
            "semantic_node_id": "node-body",
        }
        node = {
            "semantic_node_id": "node-body",
            "raw_bbox": [100, 100, 200, 150],
            "raw_bbox_coordinate_system": "mineru_json_raw",
            "bbox_trusted_for_render": False,
        }
        built = sw.build_capture_plan_rows(project, project / "out", [state], [node])
        layer = next(layer for layer in built["plan_rows"][0]["planned_layers"] if layer["source_kind"] == "source_pdf")
        self.assertEqual(layer["render_readiness_status"], "blocked_until_bbox_conversion")
        self.assertEqual(layer["bbox_conversion_status"], "not_attempted")
        self.assertFalse(sw.bool_value(layer["rendering_allowed_now"]))

    def test_beta2b3c0_policy_hash_levels_recorded(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-beta2b3c0-hash")
        policy = {
            "policy_id": "hash_policy_v1",
            "request_overrides": {
                "req-beta2b3c0-hash": {
                    "semantic_capture_policy": {
                        "body_text": {
                            "default_layers": ["matched_line"]
                        }
                    }
                }
            }
        }
        policy_path = project / "policy.json"
        policy_path.write_text(json.dumps(policy), encoding="utf-8")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_beta2b3c0_hash",
            "--limit", "1",
            "--no-crops",
            "--no-capture-plan",
        )
        self.run_cli(
            "build-capture-plan",
            "--project", str(project),
            "--sandbox-run", "run_beta2b3c0_hash",
            "--all",
            "--policy", str(policy_path),
        )
        run_dir = out / "ocr_sandbox_runs" / "run_beta2b3c0_hash"
        resolution = json.loads((run_dir / "capture_policy_resolution.json").read_text(encoding="utf-8"))
        self.assertIn("loaded_policy_hash", resolution)
        self.assertIn("request_resolved_policy_hashes", resolution)
        plan = json.loads((run_dir / "semantic_capture_plan.jsonl").read_text(encoding="utf-8").splitlines()[0])
        self.assertIn("loaded_policy_hash", plan)
        self.assertIn("resolved_capture_policy_hash", plan)

    def test_beta2b3c0_export_includes_flattened_layer_files_and_manifest_counts(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-beta2b3c0-export")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_beta2b3c0_export",
            "--limit", "1",
            "--no-crops",
        )
        package_path = out / "ocr_sandbox_runs" / "run_beta2b3c0_export" / "pkg.zip"
        self.run_cli(
            "export-ocr-review-package",
            "--project", str(project),
            "--sandbox-run", "run_beta2b3c0_export",
            "--output", str(package_path),
            "--include-all-packets",
        )
        with zipfile.ZipFile(package_path) as zf:
            names = set(zf.namelist())
            self.assertIn("semantic_capture_plan_layers.jsonl", names)
            self.assertIn("semantic_capture_plan_layers.csv", names)
            self.assertIn("sample_locator_requests.semantic_probe.jsonl", names)
            manifest = json.loads(zf.read("ocr_review_package_manifest.json").decode("utf-8"))
        self.assertTrue(manifest["capture_plan_layer_files_included"])
        self.assertGreater(manifest["capture_plan_layer_row_count"], 0)
        self.assertTrue(manifest["capture_plan_render_readiness_counts"])


    def test_beta2b3c0_1_skipped_layers_are_separate_candidates(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-beta2b3c01-skip")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_beta2b3c01_skip",
            "--limit", "1",
            "--no-crops",
        )
        run_dir = out / "ocr_sandbox_runs" / "run_beta2b3c01_skip"
        plan = json.loads((run_dir / "semantic_capture_plan.jsonl").read_text(encoding="utf-8").splitlines()[0])
        planned_ids = {layer["layer_id"] for layer in plan["planned_layers"]}
        blocked_ids = {layer["layer_id"] for layer in plan["blocked_layers"]}
        skipped_ids = {layer["layer_id"] for layer in plan["skipped_layers"]}
        self.assertTrue(blocked_ids.issubset(planned_ids))
        self.assertTrue(skipped_ids.isdisjoint(planned_ids))
        self.assertEqual(len(plan["all_layer_rows"]), len(plan["planned_layers"]) + len(plan["skipped_layers"]))
        self.assertIn("skipped_layers_are_separate_unselected_candidate_layers", plan["layer_view_semantics"])
        self.assertIn("skipped_candidate_layers", plan)

    def test_beta2b3c0_1_flattened_jsonl_preserves_native_types_and_csv_stringifies(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-beta2b3c01-types")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_beta2b3c01_types",
            "--limit", "1",
            "--no-crops",
        )
        run_dir = out / "ocr_sandbox_runs" / "run_beta2b3c01_types"
        jsonl_row = json.loads((run_dir / "semantic_capture_plan_layers.jsonl").read_text(encoding="utf-8").splitlines()[0])
        self.assertIsInstance(jsonl_row["diagnostic_only"], bool)
        self.assertIsInstance(jsonl_row["all_blockers"], list)
        with (run_dir / "semantic_capture_plan_layers.csv").open("r", encoding="utf-8", newline="") as f:
            csv_rows = list(csv.DictReader(f))
        self.assertIsInstance(csv_rows[0]["diagnostic_only"], str)
        self.assertIsInstance(csv_rows[0]["all_blockers"], str)

    def test_beta2b3c0_1_build_capture_plan_stdout_lists_flattened_files(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-beta2b3c01-stdout")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_beta2b3c01_stdout",
            "--limit", "1",
            "--no-crops",
            "--no-capture-plan",
        )
        captured = io.StringIO()
        with contextlib.redirect_stdout(captured):
            self.run_cli(
                "build-capture-plan",
                "--project", str(project),
                "--sandbox-run", "run_beta2b3c01_stdout",
                "--all",
            )
        stdout = captured.getvalue()
        self.assertIn("Flattened layers JSONL:", stdout)
        self.assertIn("Flattened layers CSV:", stdout)
        self.assertIn("Capture plan report:", stdout)

    def test_beta2b3c0_1_sandbox_report_lists_flattened_files(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-beta2b3c01-report")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_beta2b3c01_report",
            "--limit", "1",
            "--no-crops",
        )
        report = (out / "ocr_sandbox_runs" / "run_beta2b3c01_report" / "ocr_sandbox_test_report.md").read_text(encoding="utf-8")
        self.assertIn("semantic_capture_plan_layers.jsonl", report)
        self.assertIn("semantic_capture_plan_layers.csv", report)
        self.assertIn("capture_policy_resolution.json", report)



    def test_beta2b3c0_2_export_manifest_counts_native_secondary_and_all_blocker_lists(self) -> None:
        project = self.make_project()
        out = project / "08_correction_workbench"
        run_dir = out / "ocr_sandbox_runs" / "run_beta2b3c02_manifest"
        packet = run_dir / "evidence_packets" / "req-native-blockers"
        packet.mkdir(parents=True, exist_ok=True)
        (packet / "metadata.json").write_text("{}", encoding="utf-8")
        (run_dir / "locator_results.jsonl").write_text(json.dumps({
            "request_id": "req-native-blockers",
            "family_id": "family",
            "matches": [],
        }) + "\n", encoding="utf-8")
        layer_row = {
            "request_id": "req-native-blockers",
            "layer_id": "source_pdf_vector_crop",
            "layer_status": "diagnostic_only_planned",
            "render_readiness_status": "blocked_diagnostic_only",
            "requires_bbox_conversion": True,
            "secondary_blockers": ["bbox_coordinate_conversion_not_trusted"],
            "all_blockers": ["diagnostic_only_review_class_or_policy", "bbox_coordinate_conversion_not_trusted"],
        }
        (run_dir / "semantic_capture_plan_layers.jsonl").write_text(json.dumps(layer_row) + "\n", encoding="utf-8")
        (run_dir / "semantic_capture_plan.jsonl").write_text(json.dumps({
            "request_id": "req-native-blockers",
            "planned_layers": [{"status": "diagnostic_only_planned"}],
            "capture_policy_hash": "hash-native",
        }) + "\n", encoding="utf-8")
        package_path = run_dir / "pkg.zip"
        self.run_cli(
            "export-ocr-review-package",
            "--project", str(project),
            "--sandbox-run", "run_beta2b3c02_manifest",
            "--output", str(package_path),
            "--include-all-packets",
        )
        with zipfile.ZipFile(package_path) as zf:
            manifest = json.loads(zf.read("ocr_review_package_manifest.json").decode("utf-8"))
        self.assertEqual(manifest["capture_plan_secondary_blocker_counts"]["bbox_coordinate_conversion_not_trusted"], 1)
        self.assertEqual(manifest["capture_plan_all_blocker_counts"]["diagnostic_only_review_class_or_policy"], 1)
        self.assertEqual(manifest["capture_plan_all_blocker_counts"]["bbox_coordinate_conversion_not_trusted"], 1)

    def test_beta2b3c0_2_sandbox_reports_limit_and_batch_semantics(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-beta2b3c02-limit-a")
        request_path = out / "locator_requests.jsonl"
        with request_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps({
                "request_id": "req-beta2b3c02-limit-b",
                "family_id": "math_unknown_tokens_001",
                "query": "there also exists",
                "preferred_chunk": "004__ch03__p0046-p0071__pristine",
                "search_layers": ["pdf_native"],
            }) + "\n")
        captured = io.StringIO()
        with contextlib.redirect_stdout(captured):
            self.run_cli(
                "run-ocr-sandbox-test",
                "--project", str(project),
                "--run-id", "run_beta2b3c02_limit",
                "--limit", "1",
                "--batch-size", "2",
                "--no-crops",
            )
        stdout = captured.getvalue()
        self.assertIn("selected 1 of 2 available request(s)", stdout)
        self.assertIn("batch size: 2", stdout.lower())
        report = (out / "ocr_sandbox_runs" / "run_beta2b3c02_limit" / "ocr_sandbox_test_report.md").read_text(encoding="utf-8")
        self.assertIn("Active selection limit: `1`", report)
        self.assertIn("Batch size: `2`", report)
        manifest = json.loads((out / "ocr_sandbox_runs" / "run_beta2b3c02_limit" / "sandbox_run_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["available_request_count"], 2)
        self.assertEqual(manifest["active_selection_limit"], 1)
        self.assertIn("batch_size controls processing chunk size only", manifest["selection_limit_note"])

    def write_c1_mineru_request(self, out: Path, request_id: str) -> None:
        (out / "locator_requests.jsonl").write_text(json.dumps({
            "request_id": request_id,
            "family_id": "math_unknown_tokens_001",
            "query": "For every arc",
            "preferred_chunk": "004__ch03__p0046-p0071__pristine",
            "search_layers": ["mineru_json"],
        }) + "\n", encoding="utf-8")

    def test_c1_build_bbox_conversion_command_writes_files(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-c1-command")
        self.write_c1_mineru_request(out, "req-c1-command")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_c1_command",
            "--limit", "1",
            "--no-crops",
            "--no-bbox-conversion",
        )
        self.run_cli(
            "build-bbox-conversion",
            "--project", str(project),
            "--sandbox-run", "run_c1_command",
            "--all",
        )
        run_dir = out / "ocr_sandbox_runs" / "run_c1_command"
        self.assertTrue((run_dir / "bbox_conversion_manifest.jsonl").exists())
        self.assertTrue((run_dir / "bbox_conversion_summary.csv").exists())
        self.assertTrue((run_dir / "bbox_conversion_report.md").exists())
        rows = [json.loads(line) for line in (run_dir / "bbox_conversion_manifest.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertTrue(rows)
        self.assertIn("conversion_method", rows[0])
        self.assertIn("trust_level", rows[0])

    def test_c1_sandbox_emits_bbox_conversion_by_default(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-c1-default")
        self.write_c1_mineru_request(out, "req-c1-default")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_c1_default",
            "--limit", "1",
            "--no-crops",
        )
        run_dir = out / "ocr_sandbox_runs" / "run_c1_default"
        self.assertTrue((run_dir / "bbox_conversion_manifest.jsonl").exists())
        manifest = json.loads((run_dir / "sandbox_run_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["bbox_conversion_generation_status"], "written")
        self.assertGreaterEqual(manifest["bbox_conversion_row_count"], 1)

    def test_c1_untrusted_mineru_bbox_converted_geometry_not_render_ready(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-c1-untrusted")
        self.write_c1_mineru_request(out, "req-c1-untrusted")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_c1_untrusted",
            "--limit", "1",
            "--no-crops",
        )
        run_dir = out / "ocr_sandbox_runs" / "run_c1_untrusted"
        rows = [json.loads(line) for line in (run_dir / "bbox_conversion_manifest.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertTrue(rows)
        self.assertTrue(all(row["trust_level"] == "T2_converted_geometry_plausible" for row in rows))
        self.assertTrue(all(row["bbox_trusted_for_render"] is False for row in rows))
        self.assertTrue(all(row["rendering_allowed_now"] is False for row in rows))
        self.assertTrue(all(row["render_readiness_status"] == "converted_unvalidated_or_low_confidence" for row in rows))

    def test_c1_pdf_points_trivial_case_can_be_render_trusted(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-c1-pdfpoints")
        self.write_c1_mineru_request(out, "req-c1-pdfpoints")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_c1_pdfpoints",
            "--limit", "1",
            "--no-crops",
            "--no-bbox-conversion",
        )
        run_dir = out / "ocr_sandbox_runs" / "run_c1_pdfpoints"
        plan_rows = [json.loads(line) for line in (run_dir / "semantic_capture_plan.jsonl").read_text(encoding="utf-8").splitlines()]
        semantic_rows = [json.loads(line) for line in (run_dir / "mineru_semantic_index.jsonl").read_text(encoding="utf-8").splitlines()]
        for node in semantic_rows:
            node["page_idx"] = 0
            node["source_pdf_page"] = 46
            node["page_size"] = [612.0, 792.0]
        (run_dir / "mineru_semantic_index.jsonl").write_text("\n".join(json.dumps(row) for row in semantic_rows) + "\n", encoding="utf-8")
        for plan in plan_rows:
            for layer in plan.get("planned_layers", []):
                if layer.get("requires_bbox_conversion"):
                    layer["raw_bbox_coordinate_system"] = "pdf_points"
                    layer["bbox_trusted_for_render"] = True
        (run_dir / "semantic_capture_plan.jsonl").write_text("\n".join(json.dumps(row) for row in plan_rows) + "\n", encoding="utf-8")
        self.run_cli(
            "build-bbox-conversion",
            "--project", str(project),
            "--sandbox-run", "run_c1_pdfpoints",
            "--all",
        )
        rows = [json.loads(line) for line in (run_dir / "bbox_conversion_manifest.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertTrue(rows)
        self.assertTrue(any(row["trust_level"] == "T4_render_trusted" for row in rows))
        self.assertTrue(any(row["bbox_trusted_for_render"] is True for row in rows))

    def test_c1_export_includes_bbox_conversion_files(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-c1-export")
        self.write_c1_mineru_request(out, "req-c1-export")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_c1_export",
            "--limit", "1",
            "--no-crops",
        )
        package_path = out / "ocr_sandbox_runs" / "run_c1_export" / "pkg.zip"
        self.run_cli(
            "export-ocr-review-package",
            "--project", str(project),
            "--sandbox-run", "run_c1_export",
            "--output", str(package_path),
            "--include-all-packets",
        )
        with zipfile.ZipFile(package_path) as zf:
            names = set(zf.namelist())
            manifest = json.loads(zf.read("ocr_review_package_manifest.json").decode("utf-8"))
        self.assertIn("bbox_conversion_manifest.jsonl", names)
        self.assertIn("bbox_conversion_summary.csv", names)
        self.assertIn("bbox_conversion_report.md", names)
        self.assertGreaterEqual(manifest["bbox_conversion_row_count"], 1)
        self.assertTrue(manifest["bbox_conversion_status_counts"])


    def test_c1b_validate_bbox_conversion_command_writes_files_and_rules(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-c1b-command")
        self.write_c1_mineru_request(out, "req-c1b-command")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_c1b_command",
            "--limit", "1",
            "--no-crops",
            "--no-bbox-validation",
        )
        self.run_cli(
            "validate-bbox-conversion",
            "--project", str(project),
            "--sandbox-run", "run_c1b_command",
            "--all",
        )
        run_dir = out / "ocr_sandbox_runs" / "run_c1b_command"
        self.assertTrue((run_dir / "bbox_validation_manifest.jsonl").exists())
        self.assertTrue((run_dir / "bbox_validation_summary.csv").exists())
        report = (run_dir / "bbox_validation_report.md").read_text(encoding="utf-8")
        self.assertIn("Family-specific trust rules", report)
        rows = [json.loads(line) for line in (run_dir / "bbox_validation_manifest.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertTrue(rows)
        self.assertIn("family_trust_rule_summary", rows[0])

    def test_c1b_sandbox_emits_bbox_validation_by_default(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-c1b-default")
        self.write_c1_mineru_request(out, "req-c1b-default")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_c1b_default",
            "--limit", "1",
            "--no-crops",
        )
        run_dir = out / "ocr_sandbox_runs" / "run_c1b_default"
        self.assertTrue((run_dir / "bbox_validation_manifest.jsonl").exists())
        manifest = json.loads((run_dir / "sandbox_run_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["bbox_validation_generation_status"], "written")
        self.assertGreaterEqual(manifest["bbox_validation_row_count"], 1)

    def test_c1b_low_confidence_page_caps_validated_bbox_at_t3(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-c1b-t3")
        self.write_c1_mineru_request(out, "req-c1b-t3")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_c1b_t3",
            "--limit", "1",
            "--no-crops",
        )
        run_dir = out / "ocr_sandbox_runs" / "run_c1b_t3"
        rows = [json.loads(line) for line in (run_dir / "bbox_validation_manifest.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertTrue(rows)
        self.assertTrue(any(row["trust_level"] == "T3_converted_semantic_supported" for row in rows))
        self.assertTrue(all(row["bbox_trusted_for_render"] is False for row in rows if row["trust_level"] == "T3_converted_semantic_supported"))

    def test_c1b_exact_pdf_points_can_be_render_trusted_after_validation(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-c1b-pdfpoints")
        self.write_c1_mineru_request(out, "req-c1b-pdfpoints")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_c1b_pdfpoints",
            "--limit", "1",
            "--no-crops",
            "--no-bbox-conversion",
        )
        run_dir = out / "ocr_sandbox_runs" / "run_c1b_pdfpoints"
        plan_rows = [json.loads(line) for line in (run_dir / "semantic_capture_plan.jsonl").read_text(encoding="utf-8").splitlines()]
        semantic_rows = [json.loads(line) for line in (run_dir / "mineru_semantic_index.jsonl").read_text(encoding="utf-8").splitlines()]
        for node in semantic_rows:
            node["page_idx"] = 0
            node["source_pdf_page"] = 46
            node["page_size"] = [612.0, 792.0]
        (run_dir / "mineru_semantic_index.jsonl").write_text("\n".join(json.dumps(row) for row in semantic_rows) + "\n", encoding="utf-8")
        for plan in plan_rows:
            for layer in plan.get("planned_layers", []):
                if layer.get("requires_bbox_conversion"):
                    layer["raw_bbox_coordinate_system"] = "pdf_points"
                    layer["bbox_trusted_for_render"] = True
        (run_dir / "semantic_capture_plan.jsonl").write_text("\n".join(json.dumps(row) for row in plan_rows) + "\n", encoding="utf-8")
        self.run_cli("build-bbox-conversion", "--project", str(project), "--sandbox-run", "run_c1b_pdfpoints", "--all")
        self.run_cli("validate-bbox-conversion", "--project", str(project), "--sandbox-run", "run_c1b_pdfpoints", "--all")
        rows = [json.loads(line) for line in (run_dir / "bbox_validation_manifest.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertTrue(rows)
        self.assertTrue(any(row["trust_level"] in {"T4_render_trusted", "T5_render_trusted_high_confidence"} for row in rows))
        self.assertTrue(any(row["bbox_trusted_for_render"] is True for row in rows))

    def test_c1b_export_includes_bbox_validation_files(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-c1b-export")
        self.write_c1_mineru_request(out, "req-c1b-export")
        self.run_cli("run-ocr-sandbox-test", "--project", str(project), "--run-id", "run_c1b_export", "--limit", "1", "--no-crops")
        package_path = out / "ocr_sandbox_runs" / "run_c1b_export" / "pkg.zip"
        self.run_cli(
            "export-ocr-review-package",
            "--project", str(project),
            "--sandbox-run", "run_c1b_export",
            "--output", str(package_path),
            "--include-all-packets",
        )
        with zipfile.ZipFile(package_path) as zf:
            names = set(zf.namelist())
            manifest = json.loads(zf.read("ocr_review_package_manifest.json").decode("utf-8"))
        self.assertIn("bbox_validation_manifest.jsonl", names)
        self.assertIn("bbox_validation_summary.csv", names)
        self.assertIn("bbox_validation_report.md", names)
        self.assertGreaterEqual(manifest["bbox_validation_row_count"], 1)
        self.assertTrue(manifest["bbox_validation_status_counts"])


    def test_c1b1_render_ready_rows_clear_stale_blockers(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-c1b1-ready")
        self.write_c1_mineru_request(out, "req-c1b1-ready")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_c1b1_ready",
            "--limit", "1",
            "--no-crops",
            "--no-bbox-conversion",
        )
        run_dir = out / "ocr_sandbox_runs" / "run_c1b1_ready"
        plan_rows = [json.loads(line) for line in (run_dir / "semantic_capture_plan.jsonl").read_text(encoding="utf-8").splitlines()]
        semantic_rows = [json.loads(line) for line in (run_dir / "mineru_semantic_index.jsonl").read_text(encoding="utf-8").splitlines()]
        for node in semantic_rows:
            node["page_idx"] = 0
            node["source_pdf_page"] = 46
            node["page_size"] = [612.0, 792.0]
        (run_dir / "mineru_semantic_index.jsonl").write_text("\n".join(json.dumps(row) for row in semantic_rows) + "\n", encoding="utf-8")
        for plan in plan_rows:
            for layer in plan.get("planned_layers", []):
                if layer.get("requires_bbox_conversion"):
                    layer["raw_bbox_coordinate_system"] = "pdf_points"
                    layer["bbox_trusted_for_render"] = True
        (run_dir / "semantic_capture_plan.jsonl").write_text("\n".join(json.dumps(row) for row in plan_rows) + "\n", encoding="utf-8")
        self.run_cli("build-bbox-conversion", "--project", str(project), "--sandbox-run", "run_c1b1_ready", "--all")
        self.run_cli("validate-bbox-conversion", "--project", str(project), "--sandbox-run", "run_c1b1_ready", "--all")
        rows = [json.loads(line) for line in (run_dir / "semantic_capture_plan_layers.jsonl").read_text(encoding="utf-8").splitlines()]
        ready_rows = [row for row in rows if row.get("render_readiness_status") == "render_ready"]
        self.assertTrue(ready_rows)
        for row in ready_rows:
            self.assertEqual(row.get("layer_status"), "render_ready")
            self.assertEqual(row.get("current_layer_status"), "render_ready")
            self.assertEqual(row.get("primary_blocker"), "")
            self.assertEqual(row.get("current_primary_blocker"), "")
            self.assertEqual(row.get("all_blockers"), [])
            self.assertIn("capture_plan_layer_status", row)
            self.assertIn("capture_plan_primary_blocker", row)
            self.assertEqual(row.get("readiness_authority"), "render_readiness_status")
            self.assertEqual(row.get("text_correction_authority"), "not_granted_by_bbox_validation")

    def test_c1b1_capture_report_declares_readiness_authority(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-c1b1-report")
        self.write_c1_mineru_request(out, "req-c1b1-report")
        self.run_cli("run-ocr-sandbox-test", "--project", str(project), "--run-id", "run_c1b1_report", "--limit", "1", "--no-crops")
        report = (out / "ocr_sandbox_runs" / "run_c1b1_report" / "semantic_capture_plan_report.md").read_text(encoding="utf-8")
        self.assertIn("render_readiness_status", report)
        self.assertIn("capture_plan_layer_status", report)
        self.assertIn("bbox-placement trust only", report)


    def test_c1b2_render_ready_nested_layers_clear_stale_status_and_blockers(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-c1b2-ready")
        self.write_c1_mineru_request(out, "req-c1b2-ready")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_c1b2_ready",
            "--limit", "1",
            "--no-crops",
            "--no-bbox-conversion",
        )
        run_dir = out / "ocr_sandbox_runs" / "run_c1b2_ready"
        plan_rows = [json.loads(line) for line in (run_dir / "semantic_capture_plan.jsonl").read_text(encoding="utf-8").splitlines()]
        semantic_rows = [json.loads(line) for line in (run_dir / "mineru_semantic_index.jsonl").read_text(encoding="utf-8").splitlines()]
        for node in semantic_rows:
            node["page_idx"] = 0
            node["source_pdf_page"] = 46
            node["page_size"] = [612.0, 792.0]
        (run_dir / "mineru_semantic_index.jsonl").write_text("\n".join(json.dumps(row) for row in semantic_rows) + "\n", encoding="utf-8")
        for plan in plan_rows:
            for layer in plan.get("planned_layers", []):
                if layer.get("requires_bbox_conversion"):
                    layer["raw_bbox_coordinate_system"] = "pdf_points"
                    layer["bbox_trusted_for_render"] = True
        (run_dir / "semantic_capture_plan.jsonl").write_text("\n".join(json.dumps(row) for row in plan_rows) + "\n", encoding="utf-8")
        self.run_cli("build-bbox-conversion", "--project", str(project), "--sandbox-run", "run_c1b2_ready", "--all")
        self.run_cli("validate-bbox-conversion", "--project", str(project), "--sandbox-run", "run_c1b2_ready", "--all")

        nested_rows = [json.loads(line) for line in (run_dir / "semantic_capture_plan.jsonl").read_text(encoding="utf-8").splitlines()]
        render_ready_layers = [
            layer
            for plan in nested_rows
            for layer in plan.get("planned_layers", [])
            if layer.get("render_readiness_status") == "render_ready"
        ]
        self.assertTrue(render_ready_layers)
        for layer in render_ready_layers:
            self.assertEqual(layer.get("status"), "render_ready")
            self.assertEqual(layer.get("layer_status"), "render_ready")
            self.assertEqual(layer.get("current_layer_status"), "render_ready")
            self.assertEqual(layer.get("rendering_blocker"), "")
            self.assertEqual(layer.get("blocker_summary"), "")
            self.assertEqual(layer.get("primary_blocker"), "")
            self.assertEqual(layer.get("current_primary_blocker"), "")
            self.assertEqual(layer.get("all_blockers"), [])
            self.assertEqual(layer.get("current_all_blockers"), [])
            self.assertEqual(layer.get("capture_plan_layer_status"), "planned_blocked")
            self.assertEqual(layer.get("capture_plan_primary_blocker"), "bbox_coordinate_conversion_not_trusted")

        for plan in nested_rows:
            blocked_ids = {layer.get("layer_id") for layer in plan.get("layer_views", {}).get("blocked", [])}
            ready_ids = {layer.get("layer_id") for layer in plan.get("layer_views", {}).get("render_ready", [])}
            self.assertFalse(blocked_ids & ready_ids)

    def test_c1b2_capture_report_labels_current_and_provenance_statuses(self) -> None:
        project = self.make_project()
        plan_rows = [{
            "request_id": "req-c1b2-report-direct",
            "candidate_rank": 1,
            "semantic_family": "body_text",
            "diagnostic_only": False,
            "planned_layers": [{
                "layer_id": "matched_line",
                "evidence_role": "line_evidence",
                "source_kind": "source_pdf",
                "status": "planned_blocked",
                "layer_status": "render_ready",
                "current_layer_status": "render_ready",
                "primary_blocker": "",
                "current_primary_blocker": "",
                "all_blockers": [],
                "current_all_blockers": [],
                "capture_plan_layer_status": "planned_blocked",
                "capture_plan_primary_blocker": "bbox_coordinate_conversion_not_trusted",
                "requires_bbox_conversion": True,
                "bbox_trusted_for_render": True,
                "render_readiness_status": "render_ready",
                "semantic_validation_status": "semantic_overlap_strong",
            }],
            "skipped_layers": [],
        }]
        report = sw.build_capture_plan_report(project, project / "out", plan_rows)
        self.assertIn("Current/provenance status semantics", report)
        self.assertIn("## Current layer statuses", report)
        self.assertIn("- render_ready: 1", report)
        self.assertIn("## Capture-plan statuses (provenance)", report)
        self.assertIn("- planned_blocked: 1", report)
        self.assertIn("## Current blockers", report)
        self.assertIn("- none", report)
        self.assertIn("## Capture-plan blockers (provenance)", report)
        self.assertIn("- bbox_coordinate_conversion_not_trusted: 1", report)
        self.assertNotIn("## Layer statuses", report)


    def test_c2_crop_alias_contract_maps_to_inherited_roles(self) -> None:
        self.assertEqual(sw.normalize_crop_role("focus_crop"), "tight_evidence_crop")
        self.assertEqual(sw.normalize_crop_role("context_crop"), "reading_context_crop")
        self.assertEqual(sw.normalize_crop_role("line_window_crop"), "reading_context_crop")
        self.assertEqual(sw.normalize_crop_role("block_crop"), "reading_context_crop")
        self.assertEqual(sw.normalize_crop_role("equation_strip_crop"), "tight_evidence_crop")
        self.assertEqual(sw.normalize_crop_role("table_visual_crop"), "tight_evidence_crop")
        self.assertEqual(sw.normalize_crop_role("chart_visual_crop"), "tight_evidence_crop")
        self.assertEqual(sw.normalize_crop_role("page_position"), "page_position_highlight")

        renderer_roles = sw.renderer_crop_roles_for_review_roles([
            "focus_crop",
            "line_window_crop",
            "block_crop",
            "diagnostic_crop",
            "page_position",
        ])
        self.assertEqual(renderer_roles, [
            "tight_evidence_crop",
            "reading_context_crop",
            "diagnostic_crop",
            "page_position_highlight",
        ])

    def test_c2_packet_blocks_raw_mineru_bbox_without_trusted_conversion(self) -> None:
        project = self.make_project()
        layer = {
            "request_id": "req-c2-raw",
            "candidate_rank": 1,
            "layer_id": "matched_line",
            "evidence_role": "matched_line_context",
            "layer_collection": "planned_layers",
            "semantic_family": "body_text",
            "primary_mineru_type": "text",
            "source_kind": "source_pdf",
            "requires_bbox_conversion": True,
            "raw_bbox": [72, 100, 500, 130],
            "raw_bbox_coordinate_system": "mineru_normalized_or_unknown",
            "bbox_trusted_for_render": False,
            "rendering_allowed_now": False,
            "render_readiness_status": "blocked_until_bbox_conversion",
            "patch_candidate_allowed": True,
            "capture_plan_layer_status": "planned_blocked",
            "capture_plan_primary_blocker": "bbox_coordinate_conversion_not_trusted",
            "capture_plan_all_blockers": ["bbox_coordinate_conversion_not_trusted"],
            "current_layer_status": "planned_blocked",
            "current_primary_blocker": "bbox_coordinate_conversion_not_trusted",
            "current_all_blockers": ["bbox_coordinate_conversion_not_trusted"],
            "plan_reason": "semantic_family=body_text",
            "expected_review_value": "line evidence for OCR review",
        }
        packet = sw.build_semantic_review_packet_row(project, project / "out", layer)
        self.assertEqual(packet["review_packet_status"], "blocked_no_trusted_bbox")
        self.assertFalse(packet["render_adapter_allowed_when_requested"])
        self.assertFalse(packet["default_in_render_queue"])
        self.assertIn("raw_mineru_bbox_not_renderable", packet["render_gate_reason"])
        self.assertEqual(packet["capture_plan_primary_blocker"], "bbox_coordinate_conversion_not_trusted")
        self.assertEqual(packet["current_primary_blocker"], "bbox_coordinate_conversion_not_trusted")
        self.assertEqual(packet["text_correction_authority"], "not_granted_by_c2_review_packet")
        self.assertIn("capture_plan", packet["why_this_crop_exists"])

    def test_c2_packet_special_cases_and_cross_page_context(self) -> None:
        project = self.make_project()
        layer = {
            "request_id": "req-c2-inline",
            "candidate_rank": 1,
            "layer_id": "matched_span",
            "evidence_role": "inline_math_span",
            "layer_collection": "planned_layers",
            "semantic_family": "inline_math_high_attention",
            "primary_mineru_type": "inline_equation",
            "source_kind": "source_pdf",
            "bbox_trusted_for_render": True,
            "rendering_allowed_now": True,
            "render_readiness_status": "render_ready",
            "patch_candidate_allowed": True,
            "render_bbox_pdf_points": [72.0, 10.0, 240.0, 28.0],
            "capture_plan_layer_status": "planned_blocked",
            "capture_plan_primary_blocker": "bbox_coordinate_conversion_not_trusted",
            "current_layer_status": "render_ready",
            "current_primary_blocker": "",
        }
        conversion = {
            "request_id": "req-c2-inline",
            "layer_id": "matched_span",
            "selected_hypothesis_id": "h001",
            "bbox_trusted_for_render": True,
            "rendering_allowed_now": True,
            "render_bbox_pdf_points": [72.0, 10.0, 240.0, 28.0],
            "page_resolution": {
                "source_pdf_path": "source.pdf",
                "pdf_page_idx": 1,
                "pdf_page_size_pt": [612.0, 792.0],
                "page_resolution_status": "page_resolved_exact",
            },
        }
        validation = {
            "request_id": "req-c2-inline",
            "layer_id": "matched_span",
            "validation_reason": "inline_math_context_supported",
            "validation_confidence": 0.91,
            "validation_channels_passed": ["semantic_overlap", "context_support"],
            "bbox_trusted_for_render": True,
            "rendering_allowed_now": True,
            "render_readiness_status": "render_ready",
        }
        state = {
            "request_id": "req-c2-inline",
            "semantic_family": "inline_math_high_attention",
            "primary_mineru_type": "inline_equation",
            "top_semantic_warning": "inline_math_degradation_possible",
        }
        packet = sw.build_semantic_review_packet_row(project, project / "out", layer, {}, conversion, validation, state, [])
        self.assertEqual(packet["semantic_risk_class"], "inline_math_sensitive")
        self.assertIn("line_window_crop", packet["requested_crop_roles"])
        self.assertIn("reading_context_crop", packet["renderer_crop_roles"])
        self.assertEqual(packet["page_boundary_position"], "near_top")
        self.assertTrue(packet["cross_page_context_recommended"])
        self.assertEqual(packet["cross_page_context_direction"], "previous_page_tail")
        self.assertTrue(packet["default_in_render_queue"])
        self.assertTrue(packet["patch_candidate_allowed"])
        self.assertIn("semantic_warning:inline_math_degradation_possible", packet["why_this_crop_exists"])

        diagnostic_layer = dict(layer)
        diagnostic_layer.update({
            "request_id": "req-c2-diagnostic",
            "render_readiness_status": "diagnostic_render_ready",
            "diagnostic_only": True,
            "patch_candidate_allowed": True,
        })
        diagnostic_conversion = dict(conversion)
        diagnostic_conversion["request_id"] = "req-c2-diagnostic"
        diagnostic_packet = sw.build_semantic_review_packet_row(project, project / "out", diagnostic_layer, {}, diagnostic_conversion, validation, {}, [])
        self.assertEqual(diagnostic_packet["review_packet_status"], "diagnostic_packet_ready")
        self.assertFalse(diagnostic_packet["default_in_render_queue"])
        self.assertTrue(diagnostic_packet["render_adapter_allowed_when_requested"])
        self.assertFalse(diagnostic_packet["patch_candidate_allowed"])
        self.assertTrue(diagnostic_packet["diagnostic_only"])

    def test_c2_build_semantic_review_packets_command_writes_contract_files(self) -> None:
        project, out = self.prepare_v093_sandbox_project("req-c2-command")
        self.write_c1_mineru_request(out, "req-c2-command")
        self.run_cli(
            "run-ocr-sandbox-test",
            "--project", str(project),
            "--run-id", "run_c2_command",
            "--limit", "1",
            "--no-crops",
            "--no-bbox-conversion",
        )
        run_dir = out / "ocr_sandbox_runs" / "run_c2_command"
        plan_rows = [json.loads(line) for line in (run_dir / "semantic_capture_plan.jsonl").read_text(encoding="utf-8").splitlines()]
        semantic_rows = [json.loads(line) for line in (run_dir / "mineru_semantic_index.jsonl").read_text(encoding="utf-8").splitlines()]
        for node in semantic_rows:
            node["page_idx"] = 0
            node["source_pdf_page"] = 46
            node["page_size"] = [612.0, 792.0]
        (run_dir / "mineru_semantic_index.jsonl").write_text("\n".join(json.dumps(row) for row in semantic_rows) + "\n", encoding="utf-8")
        for plan in plan_rows:
            for layer in plan.get("planned_layers", []):
                if layer.get("requires_bbox_conversion"):
                    layer["raw_bbox_coordinate_system"] = "pdf_points"
                    layer["bbox_trusted_for_render"] = True
        (run_dir / "semantic_capture_plan.jsonl").write_text("\n".join(json.dumps(row) for row in plan_rows) + "\n", encoding="utf-8")

        self.run_cli("build-bbox-conversion", "--project", str(project), "--sandbox-run", "run_c2_command", "--all")
        self.run_cli("validate-bbox-conversion", "--project", str(project), "--sandbox-run", "run_c2_command", "--all")
        self.run_cli("build-semantic-review-packets", "--project", str(project), "--sandbox-run", "run_c2_command", "--all")
        self.run_cli("build-semantic-render-plan", "--project", str(project), "--sandbox-run", "run_c2_command", "--all")
        self.run_cli("render-semantic-crops", "--project", str(project), "--sandbox-run", "run_c2_command", "--all", "--fresh")

        packets_path = run_dir / "semantic_review_packets.jsonl"
        csv_path = run_dir / "semantic_review_packets.csv"
        compact_csv_path = run_dir / "semantic_review_packets_compact.csv"
        catalog_path = run_dir / "semantic_review_packet_column_catalog.csv"
        profile_template_path = run_dir / "semantic_review_profile_template.yaml"
        ocr_compact_profile_path = run_dir / "semantic_review_profile_ocr_compact.yaml"
        profile_applied_path = run_dir / "semantic_review_profile_applied.json"
        profile_report_path = run_dir / "semantic_review_profile_report.md"
        report_path = run_dir / "semantic_review_packet_report.md"
        render_plan_path = run_dir / "semantic_render_adapter_plan.jsonl"
        render_plan_csv_path = run_dir / "semantic_render_adapter_plan.csv"
        render_plan_report_path = run_dir / "semantic_render_adapter_plan_report.md"
        semantic_render_manifest_path = run_dir / "semantic_render" / "semantic_render_manifest.jsonl"
        semantic_render_csv_path = run_dir / "semantic_render" / "semantic_render_manifest.csv"
        semantic_render_report_path = run_dir / "semantic_render" / "semantic_render_report.md"
        self.assertTrue(packets_path.exists())
        self.assertTrue(csv_path.exists())
        self.assertTrue(compact_csv_path.exists())
        self.assertTrue(catalog_path.exists())
        self.assertTrue(profile_template_path.exists())
        self.assertTrue(ocr_compact_profile_path.exists())
        self.assertTrue(profile_applied_path.exists())
        self.assertTrue(profile_report_path.exists())
        self.assertTrue(report_path.exists())
        self.assertTrue(render_plan_path.exists())
        self.assertTrue(render_plan_csv_path.exists())
        self.assertTrue(render_plan_report_path.exists())
        self.assertTrue(semantic_render_manifest_path.exists())
        self.assertTrue(semantic_render_csv_path.exists())
        self.assertTrue(semantic_render_report_path.exists())
        packets = [json.loads(line) for line in packets_path.read_text(encoding="utf-8").splitlines()]
        self.assertTrue(packets)
        packet = packets[0]
        self.assertEqual(packet["review_packet_status"], "render_packet_ready")
        self.assertTrue(packet["default_in_render_queue"])
        self.assertTrue(packet["render_adapter_allowed_when_requested"])
        self.assertEqual(packet["source_pdf_path"], "source.pdf")
        self.assertIn("bbox_conversion_manifest.jsonl", packet["bbox_conversion_ref"])
        self.assertIn("bbox_validation_manifest.jsonl", packet["bbox_validation_ref"])
        self.assertIn("renderer_crop_roles", packet)
        self.assertIn("why_this_crop_exists", packet)
        self.assertIn("validation_reason", packet)
        self.assertEqual(packet["text_correction_authority"], "not_granted_by_c2_review_packet")
        with csv_path.open("r", encoding="utf-8", newline="") as f:
            full_fields = list(csv.DictReader(f).fieldnames or [])
        with compact_csv_path.open("r", encoding="utf-8", newline="") as f:
            compact_fields = list(csv.DictReader(f).fieldnames or [])
        self.assertLess(len(compact_fields), len(full_fields))
        self.assertIn("why_short", compact_fields)
        self.assertIn("ocr_review_hint", compact_fields)
        self.assertIn("correction_boundary", compact_fields)
        profile_metadata = json.loads(profile_applied_path.read_text(encoding="utf-8"))
        self.assertEqual(profile_metadata["profile_name"], "builtin_default")
        self.assertEqual(profile_metadata["safety_boundary"], "profile_controls_review_presentation_only_not_trust_or_patch_authority")
        self.assertEqual(profile_metadata["profile_validation_status"], "ok")
        self.assertTrue(profile_metadata["profile_hash"])
        ocr_profile_text = ocr_compact_profile_path.read_text(encoding="utf-8")
        self.assertIn("patch_candidate_allowed", ocr_profile_text)
        self.assertIn("Patch candidate?", ocr_profile_text)
        profile_report = profile_report_path.read_text(encoding="utf-8")
        self.assertIn("reviewer profile controls presentation", profile_report)
        report = report_path.read_text(encoding="utf-8")
        self.assertIn("C2.0 emits non-rendering review-packet contracts", report)
        self.assertIn("Compact reviewer view", report)
        render_plan_rows = [json.loads(line) for line in render_plan_path.read_text(encoding="utf-8").splitlines()]
        self.assertTrue(render_plan_rows)
        plan_row = render_plan_rows[0]
        self.assertEqual(plan_row["render_adapter_status"], "render_plan_ready")
        self.assertFalse(plan_row["rendered_now"])
        self.assertIn("adapter_match_object", plan_row)
        self.assertEqual(plan_row["adapter_match_object"]["crop_pdf_source"], "source.pdf")
        self.assertIn(plan_row["renderer_crop_role"], {"reading_context_crop", "tight_evidence_crop"})
        render_plan_report = render_plan_report_path.read_text(encoding="utf-8")
        self.assertIn("C2.1a is a non-rendering adapter contract", render_plan_report)
        semantic_render_rows = [json.loads(line) for line in semantic_render_manifest_path.read_text(encoding="utf-8").splitlines()]
        self.assertTrue(semantic_render_rows)
        render_row = semantic_render_rows[0]
        self.assertEqual(render_row["render_status"], "rendered")
        self.assertEqual(render_row["preview_format"], "png")
        self.assertEqual(render_row["preview_status"], "rendered")
        self.assertIn(render_row["preferred_panel_open_format"], {"png", "pdf"})
        self.assertTrue((project / render_row["preview_file"]).exists())
        self.assertEqual(render_row["correction_boundary"], "review_evidence_only_not_patch_authority")
        semantic_render_report = semantic_render_report_path.read_text(encoding="utf-8")
        self.assertIn("C2.1b renders preview/fidelity evidence", semantic_render_report)

        package_path = run_dir / "pkg_c2.zip"
        self.run_cli(
            "export-ocr-review-package",
            "--project", str(project),
            "--sandbox-run", "run_c2_command",
            "--output", str(package_path),
            "--include-all-packets",
        )
        with zipfile.ZipFile(package_path) as zf:
            names = set(zf.namelist())
            manifest = json.loads(zf.read("ocr_review_package_manifest.json").decode("utf-8"))
        self.assertIn("semantic_review_packets.jsonl", names)
        self.assertIn("semantic_review_packets.csv", names)
        self.assertIn("semantic_review_packets_compact.csv", names)
        self.assertIn("semantic_review_packet_column_catalog.csv", names)
        self.assertIn("semantic_review_profile_template.yaml", names)
        self.assertIn("semantic_review_profile_ocr_compact.yaml", names)
        self.assertIn("semantic_review_profile_applied.json", names)
        self.assertIn("semantic_review_profile_report.md", names)
        self.assertIn("semantic_review_packet_report.md", names)
        self.assertIn("semantic_render_adapter_plan.jsonl", names)
        self.assertIn("semantic_render_adapter_plan.csv", names)
        self.assertIn("semantic_render_adapter_plan_report.md", names)
        self.assertIn("semantic_render/semantic_render_manifest.jsonl", names)
        self.assertIn("semantic_render/semantic_render_manifest.csv", names)
        self.assertIn("semantic_render/semantic_render_report.md", names)
        self.assertGreaterEqual(manifest["semantic_review_packet_count"], 1)
        self.assertTrue(manifest["semantic_review_packet_status_counts"])
        self.assertGreaterEqual(manifest["semantic_render_adapter_plan_row_count"], 1)
        self.assertTrue(manifest["semantic_render_adapter_plan_status_counts"])
        self.assertGreaterEqual(manifest["semantic_render_row_count"], 1)
        self.assertTrue(manifest["semantic_render_status_counts"])


    def test_c2_ergo_fields_split_trace_from_reviewer_summary_and_dedupe(self) -> None:
        project = self.make_project()
        base_layer = {
            "request_id": "req-c2-ergo",
            "candidate_rank": 1,
            "layer_id": "matched_line",
            "evidence_role": "matched_line_context",
            "layer_collection": "planned_layers",
            "semantic_family": "body_text",
            "primary_mineru_type": "text",
            "source_kind": "source_pdf",
            "bbox_trusted_for_render": True,
            "rendering_allowed_now": True,
            "render_readiness_status": "render_ready",
            "patch_candidate_allowed": True,
            "render_bbox_pdf_points": [72.0, 100.0, 360.0, 128.0],
            "expected_review_value": "Check exact text against source crop.",
        }
        conversion = {
            "request_id": "req-c2-ergo",
            "layer_id": "matched_line",
            "bbox_trusted_for_render": True,
            "rendering_allowed_now": True,
            "render_bbox_pdf_points": [72.0, 100.0, 360.0, 128.0],
            "page_resolution": {
                "source_pdf_path": "source.pdf",
                "pdf_page_idx": 0,
                "pdf_page_size_pt": [612.0, 792.0],
                "page_resolution_status": "page_resolved_exact",
            },
        }
        validation = {
            "request_id": "req-c2-ergo",
            "layer_id": "matched_line",
            "validation_reason": "body_text_text_or_semantic_support_v1",
            "validation_channels_passed": ["semantic_overlap", "pdf_text_overlap_partial"],
            "bbox_trusted_for_render": True,
            "rendering_allowed_now": True,
            "render_readiness_status": "render_ready",
        }
        packet_a = sw.build_semantic_review_packet_row(project, project / "out", base_layer, {}, conversion, validation, {}, [])
        layer_b = dict(base_layer)
        layer_b.update({"layer_id": "containing_block", "evidence_role": "containing_block"})
        conversion_b = dict(conversion)
        conversion_b["layer_id"] = "containing_block"
        validation_b = dict(validation)
        validation_b["layer_id"] = "containing_block"
        packet_b = sw.build_semantic_review_packet_row(project, project / "out", layer_b, {}, conversion_b, validation_b, {}, [])
        sw.annotate_semantic_review_packet_dedupe_groups([packet_a, packet_b])

        self.assertEqual(packet_a["why_trace"], packet_a["why_this_crop_exists"])
        self.assertIn("validated by semantic overlap", packet_a["why_short"])
        self.assertIn("exact local text evidence", packet_a["why_this_layer_exists"])
        self.assertEqual(packet_a["ocr_review_hint"], "Check exact text against source crop.")
        self.assertEqual(packet_a["correction_boundary"], "review_evidence_only_not_patch_authority")
        self.assertEqual(packet_a["crop_group_id"], packet_b["crop_group_id"])
        self.assertEqual(packet_a["dedupe_group_size"], 2)
        self.assertEqual(packet_b["dedupe_group_size"], 2)

    def test_c2_compact_csv_columns_can_be_selected_and_renamed(self) -> None:
        project = self.make_project()
        packet = {
            "request_id": "req-c2-custom",
            "why_short": "body text validated by semantic overlap",
            "source_layer_id": "matched_line",
            "review_packet_status": "render_packet_ready",
        }
        csv_path = project / "compact.csv"
        columns = sw.semantic_review_compact_columns("request_id=OCR request,why_short=Why selected")
        sw.write_semantic_review_compact_csv(csv_path, [packet], columns)

        with csv_path.open("r", encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(rows[0]["OCR request"], "req-c2-custom")
        self.assertEqual(rows[0]["Why selected"], "body text validated by semantic overlap")

        catalog = sw.semantic_review_packet_column_catalog_rows()
        self.assertTrue(any(row["field_name"] == "why_short" and row["include_in_compact"] for row in catalog))
        self.assertTrue(any(row["field_name"] == "validation_reason" and not row["include_in_compact"] for row in catalog))
        self.assertTrue(all("display_order" in row for row in catalog))

        profile_csv = project / "column_profile.csv"
        with profile_csv.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["include_in_compact", "display_order", "field_name", "output_name"])
            writer.writeheader()
            writer.writerow({"include_in_compact": "true", "display_order": "20", "field_name": "why_short", "output_name": "Why"})
            writer.writerow({"include_in_compact": "true", "display_order": "10", "field_name": "request_id", "output_name": "Req"})
        self.assertEqual(sw.semantic_review_compact_columns("", profile_csv), [("request_id", "Req"), ("why_short", "Why")])



    def test_c2_review_profile_controls_display_without_authority_drift(self) -> None:
        project = self.make_project()
        profile_path = project / "semantic_review_profile.yaml"
        profile_path.write_text(
            """
profile_name: ocr_math_review
profile_version: c2.0-profile-surface
display_mode: compact
rows:
  include_diagnostic_ready: true
  include_blocked: false
  collapse_duplicate_crop_groups: true
sorting:
  - source_pdf_page
  - request_id
columns:
  - field_name: request_id
    include: true
    display_order: 20
    output_name: Request
  - field_name: why_short
    include: true
    display_order: 10
    output_name: Why
  - field_name: ocr_review_hint
    include: true
    display_order: 30
    output_name: OCR hint
review_hints:
  inline_math_sensitive: Check inline math carefully using line context.
crop_preferences:
  inline_math_sensitive:
    requested_crop_roles: [line_window_crop, context_crop]
limits:
  max_context_lines_before: 2
  max_context_lines_after: 2
""",
            encoding="utf-8",
        )
        profile = sw.load_semantic_review_profile(profile_path)
        self.assertEqual(profile["profile_name"], "ocr_math_review")
        self.assertEqual(
            sw.semantic_review_profile_columns(profile),
            [("why_short", "Why"), ("request_id", "Request"), ("ocr_review_hint", "OCR hint")],
        )
        packets = [
            {
                "request_id": "req-b",
                "semantic_risk_class": "ordinary_text",
                "ocr_review_hint": "Original text hint",
                "source_pdf_page": 2,
                "crop_group_id": "grp-2",
            },
            {
                "request_id": "req-a",
                "semantic_risk_class": "inline_math_sensitive",
                "ocr_review_hint": "Original math hint",
                "source_pdf_page": 1,
                "crop_group_id": "grp-1",
            },
            {
                "request_id": "req-a-dup",
                "semantic_risk_class": "inline_math_sensitive",
                "ocr_review_hint": "Original math hint",
                "source_pdf_page": 1,
                "crop_group_id": "grp-1",
            },
        ]
        display_rows, metadata = sw.apply_semantic_review_profile_to_display_rows(packets, profile)
        self.assertEqual(len(display_rows), 2)
        self.assertEqual(metadata["collapsed_duplicate_rows"], 1)
        self.assertEqual(display_rows[0]["request_id"], "req-a")
        self.assertEqual(display_rows[0]["ocr_review_hint"], "Check inline math carefully using line context.")
        self.assertEqual(packets[1]["ocr_review_hint"], "Original math hint")

        applied = sw.build_semantic_review_profile_applied_metadata(
            profile=profile,
            profile_path=profile_path,
            compact_column_pairs=sw.semantic_review_profile_columns(profile),
            selected_packet_count=len(packets),
            compact_display_row_count=len(display_rows),
            include_diagnostic_effective=True,
            include_blocked_effective=False,
            display_metadata=metadata,
        )
        self.assertEqual(applied["safety_boundary"], "profile_controls_review_presentation_only_not_trust_or_patch_authority")
        self.assertIn("render_readiness_status", applied["locked_value_fields"])
        self.assertTrue(applied["profile_hash"])

    def test_c2_review_profile_reports_friendly_warnings_for_review_furniture_mistakes(self) -> None:
        project = self.make_project()
        profile_path = project / "semantic_review_profile.yaml"
        profile_path.write_text(
            """
profile_name: ocr_buffet_review
profile_version: c2.0.1-profile-polish
display_mode: compact
favorite_dish: reviewer_aliases_are_allowed_only_in_known_places
sorting:
  - source_pdf_page
  - not_a_packet_field
columns:
  - field_name: why_short
    include: true
    display_order: 10
    output_name: Why
  - field_name: missing_future_field
    include: true
    display_order: 20
    output_name: Missing
  - field_name: request_id
    include: true
    display_order: 10
    output_name: Req
""",
            encoding="utf-8",
        )
        profile = sw.load_semantic_review_profile(profile_path)
        self.assertEqual(sw.semantic_review_profile_columns(profile), [("why_short", "Why"), ("request_id", "Req")])
        self.assertEqual(profile["sorting"], ["source_pdf_page"])
        warnings = profile.get("_profile_validation_warnings", [])
        categories = {warning.get("category") for warning in warnings}
        self.assertIn("unknown_top_level_key", categories)
        self.assertIn("unknown_sorting_field", categories)
        self.assertIn("unknown_column_field", categories)
        self.assertIn("duplicate_display_order", categories)

        applied = sw.build_semantic_review_profile_applied_metadata(
            profile=profile,
            profile_path=profile_path,
            compact_column_pairs=sw.semantic_review_profile_columns(profile),
            selected_packet_count=2,
            compact_display_row_count=2,
            include_diagnostic_effective=False,
            include_blocked_effective=False,
            display_metadata={"collapsed_duplicate_rows": 0},
        )
        self.assertEqual(applied["profile_validation_status"], "warnings_present")
        self.assertEqual(applied["profile_validation_warning_count"], 4)
        report = sw.build_semantic_review_profile_report(applied)
        self.assertIn("Profile validation notes", report)
        self.assertIn("unknown_column_field", report)
        self.assertIn("Duplicate display_order", report)

    def test_c2_review_profile_rejects_unsafe_override_surface(self) -> None:
        project = self.make_project()
        unsafe_path = project / "unsafe_profile.json"
        unsafe_path.write_text(
            json.dumps({
                "profile_name": "unsafe",
                "field_overrides": {"render_readiness_status": "render_ready"},
            }),
            encoding="utf-8",
        )
        with self.assertRaises(SystemExit) as ctx:
            sw.load_semantic_review_profile(unsafe_path)
        self.assertIn("presentation furniture only", str(ctx.exception))
        self.assertIn("patch authority", str(ctx.exception))


    def test_c2_1a_render_adapter_builds_inherited_renderer_match_contract(self) -> None:
        project = self.make_project()
        packet = {
            "run_id": "run_c2_1a",
            "packet_id": "c2pkt-req-c2-1a-matched-line-abc",
            "request_id": "req-c2-1a",
            "candidate_rank": 1,
            "source_layer_id": "matched_line",
            "semantic_family": "body_text",
            "primary_mineru_type": "text",
            "semantic_risk_class": "ordinary_text",
            "review_case": "ordinary_text",
            "requested_crop_roles": ["context_crop", "focus_crop"],
            "renderer_crop_roles": ["reading_context_crop", "tight_evidence_crop"],
            "render_readiness_status": "render_ready",
            "review_packet_status": "render_packet_ready",
            "bbox_trusted_for_render": True,
            "rendering_allowed_now": True,
            "default_in_render_queue": True,
            "render_adapter_allowed_when_requested": True,
            "render_bbox_pdf_points_available": True,
            "render_bbox_pdf_points": [72.0, 100.0, 360.0, 128.0],
            "source_pdf_path": "source.pdf",
            "pdf_doc_page_index": 0,
            "source_pdf_page": 1,
            "page_resolution_status": "page_resolved_exact",
            "render_bbox_hash": "bboxhash001",
            "crop_group_id": "cropgrp-bboxhash001",
            "patch_candidate_allowed": True,
            "text_correction_authority": "not_granted_by_c2_review_packet",
            "correction_boundary": "review_evidence_only_not_patch_authority",
            "validation_confidence": 0.93,
        }
        rows = sw.build_semantic_render_adapter_plan_rows(
            project,
            project / "08_correction_workbench",
            [packet],
            profile_metadata={"profile_name": "ocr_compact_profile", "profile_hash": "profile123", "profile_path": "semantic_review_profile_ocr_compact.yaml"},
        )
        self.assertEqual([row["renderer_crop_role"] for row in rows], ["reading_context_crop", "tight_evidence_crop"])
        for row in rows:
            self.assertEqual(row["render_adapter_status"], "render_plan_ready")
            self.assertTrue(row["render_adapter_allowed_when_requested"])
            self.assertFalse(row["rendered_now"])
            self.assertEqual(row["profile_hash"], "profile123")
            self.assertEqual(row["packet_id"], packet["packet_id"])
            self.assertEqual(row["crop_group_id"], packet["crop_group_id"])
            match = row["adapter_match_object"]
            self.assertEqual(match["crop_pdf_source"], "source.pdf")
            self.assertEqual(match["crop_pdf_doc_page_index"], 0)
            self.assertEqual(match["crop_bbox_pdf"], [72.0, 100.0, 360.0, 128.0])
            self.assertEqual(match["semantic_review_packet_id"], packet["packet_id"])
            self.assertEqual(match["text_correction_authority"], "not_granted_by_c2_review_packet")

    def test_c2_1a_render_adapter_blocks_untrusted_packet_contract(self) -> None:
        project = self.make_project()
        packet = {
            "packet_id": "c2pkt-raw",
            "request_id": "req-raw",
            "source_layer_id": "matched_line",
            "semantic_risk_class": "ordinary_text",
            "requested_crop_roles": ["focus_crop"],
            "renderer_crop_roles": ["tight_evidence_crop"],
            "review_packet_status": "blocked_no_trusted_bbox",
            "render_readiness_status": "blocked_until_bbox_conversion",
            "bbox_trusted_for_render": False,
            "rendering_allowed_now": False,
            "render_adapter_allowed_when_requested": False,
            "default_in_render_queue": False,
            "render_bbox_pdf_points_available": False,
            "render_bbox_pdf_points": "",
            "source_pdf_path": "source.pdf",
            "pdf_doc_page_index": 0,
            "source_pdf_page": 1,
            "render_gate_reason": "raw_mineru_bbox_not_renderable_without_trusted_conversion",
        }
        rows = sw.build_semantic_render_adapter_plan_rows(
            project,
            project / "08_correction_workbench",
            [packet],
            include_blocked=True,
        )
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["render_adapter_status"], "blocked_by_packet_gate")
        self.assertFalse(row["render_adapter_allowed_when_requested"])
        self.assertEqual(row["planned_crop_png_path"], "")
        self.assertEqual(row["adapter_match_object"], {})
        self.assertIn("raw_mineru_bbox_not_renderable", row["render_adapter_gate_reason"])

    def test_c2_1a_review_profile_crop_preferences_apply_without_authority_drift(self) -> None:
        project = self.make_project()
        packet = {
            "packet_id": "c2pkt-inline",
            "request_id": "req-inline",
            "candidate_rank": 2,
            "source_layer_id": "matched_span",
            "semantic_family": "inline_math_high_attention",
            "primary_mineru_type": "inline_equation",
            "semantic_risk_class": "inline_math_sensitive",
            "review_case": "inline_math_sensitive",
            "requested_crop_roles": ["focus_crop"],
            "renderer_crop_roles": ["tight_evidence_crop"],
            "review_packet_status": "render_packet_ready",
            "render_readiness_status": "render_ready",
            "bbox_trusted_for_render": True,
            "rendering_allowed_now": True,
            "default_in_render_queue": True,
            "render_adapter_allowed_when_requested": True,
            "render_bbox_pdf_points_available": True,
            "render_bbox_pdf_points": [72.0, 10.0, 240.0, 28.0],
            "source_pdf_path": "source.pdf",
            "pdf_doc_page_index": 1,
            "source_pdf_page": 2,
            "render_bbox_hash": "inlinehash",
            "patch_candidate_allowed": True,
            "text_correction_authority": "not_granted_by_c2_review_packet",
        }
        profile = {
            "profile_name": "ocr_math_render_preferences",
            "crop_preferences": {
                "inline_math_sensitive": {
                    "requested_crop_roles": ["line_window_crop", "context_crop"]
                }
            },
        }
        rows = sw.build_semantic_render_adapter_plan_rows(
            project,
            project / "08_correction_workbench",
            [packet],
            review_profile=profile,
            profile_metadata={"profile_name": "ocr_math_render_preferences", "profile_hash": "mathhash"},
        )
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["crop_role_source"], "profile_crop_preferences:inline_math_sensitive")
        self.assertEqual(row["effective_requested_crop_roles"], ["line_window_crop", "context_crop"])
        self.assertEqual(row["effective_renderer_crop_roles"], ["reading_context_crop"])
        self.assertEqual(row["renderer_crop_role"], "reading_context_crop")
        self.assertTrue(row["patch_candidate_allowed"])
        self.assertEqual(row["text_correction_authority"], "not_granted_by_c2_review_packet")


    def test_c2_1b_semantic_render_outputs_preview_and_high_detail_pdf_fidelity(self) -> None:
        project = self.make_project()
        self.make_pdf(project, "Inline math Y = X - M should stay readable.")
        out = project / "08_correction_workbench"
        packet = {
            "run_id": "run_c2_1b",
            "packet_id": "c2pkt-inline-render",
            "request_id": "req-inline-render",
            "candidate_rank": 1,
            "source_layer_id": "matched_span",
            "semantic_family": "inline_math_high_attention",
            "primary_mineru_type": "inline_equation",
            "semantic_risk_class": "inline_math_sensitive",
            "review_case": "inline_math_sensitive",
            "requested_crop_roles": ["line_window_crop"],
            "renderer_crop_roles": ["reading_context_crop"],
            "render_readiness_status": "render_ready",
            "review_packet_status": "render_packet_ready",
            "bbox_trusted_for_render": True,
            "rendering_allowed_now": True,
            "default_in_render_queue": True,
            "render_adapter_allowed_when_requested": True,
            "render_bbox_pdf_points_available": True,
            "render_bbox_pdf_points": [72.0, 100.0, 360.0, 132.0],
            "source_pdf_path": "source.pdf",
            "pdf_doc_page_index": 0,
            "source_pdf_page": 1,
            "page_resolution_status": "page_resolved_exact",
            "render_bbox_hash": "inlinebbox",
            "crop_group_id": "cropgrp-inline",
            "dedupe_group_size": 1,
            "patch_candidate_allowed": True,
            "text_correction_authority": "not_granted_by_c2_review_packet",
            "correction_boundary": "review_evidence_only_not_patch_authority",
            "why_short": "inline math requires visual confirmation",
        }
        plan_rows = sw.build_semantic_render_adapter_plan_rows(project, out, [packet])
        sw.write_jsonl(out / "semantic_review_packets.jsonl", [packet])
        sw.write_jsonl(out / "semantic_render_adapter_plan.jsonl", plan_rows)

        outputs = sw.write_semantic_render_outputs(project, out, preview_dpi=288, pdf_sidecar_policy="auto")
        self.assertEqual(outputs["semantic_render_row_count"], 1)
        rows = sw.read_jsonl(out / "semantic_render" / "semantic_render_manifest.jsonl")
        row = rows[0]
        self.assertEqual(row["render_status"], "rendered")
        self.assertEqual(row["preview_status"], "rendered")
        self.assertEqual(row["preview_format"], "png")
        self.assertGreaterEqual(int(row["preview_dpi"]), 288)
        self.assertTrue((project / row["preview_file"]).exists())
        self.assertEqual(row["fidelity_status"], "rendered")
        self.assertEqual(row["fidelity_format"], "pdf")
        self.assertIn("semantic_risk_class:inline_math_sensitive", row["fidelity_reason"])
        self.assertTrue((project / row["fidelity_file"]).exists())
        self.assertEqual(row["render_queue_class"], "review_ready")
        self.assertEqual(row["text_correction_authority"], "not_granted_by_c2_review_packet")
        self.assertEqual(row["correction_boundary"], "review_evidence_only_not_patch_authority")

    def test_c2_1b_diagnostic_rows_require_explicit_include_and_use_diagnostic_folder(self) -> None:
        project = self.make_project()
        self.make_pdf(project, "Diagnostic page-band review.")
        out = project / "08_correction_workbench"
        packet = {
            "run_id": "run_c2_1b_diag",
            "packet_id": "c2pkt-diagnostic-render",
            "request_id": "req-diagnostic-render",
            "candidate_rank": 1,
            "source_layer_id": "page_band_diagnostic",
            "semantic_family": "auxiliary_page_block",
            "primary_mineru_type": "header",
            "semantic_risk_class": "auxiliary_page_furniture",
            "review_case": "auxiliary_page_furniture",
            "requested_crop_roles": ["diagnostic_crop"],
            "renderer_crop_roles": ["diagnostic_crop"],
            "render_readiness_status": "diagnostic_render_ready",
            "review_packet_status": "diagnostic_packet_ready",
            "bbox_trusted_for_render": True,
            "rendering_allowed_now": True,
            "default_in_render_queue": False,
            "render_adapter_allowed_when_requested": True,
            "render_bbox_pdf_points_available": True,
            "render_bbox_pdf_points": [72.0, 90.0, 420.0, 150.0],
            "source_pdf_path": "source.pdf",
            "pdf_doc_page_index": 0,
            "source_pdf_page": 1,
            "page_resolution_status": "page_resolved_exact",
            "render_bbox_hash": "diagbbox",
            "crop_group_id": "cropgrp-diag",
            "diagnostic_only": True,
            "patch_candidate_allowed": False,
            "text_correction_authority": "not_granted_by_c2_review_packet",
            "correction_boundary": "review_evidence_only_not_patch_authority",
            "why_short": "diagnostic page furniture requires visual separation",
        }
        plan_rows = sw.build_semantic_render_adapter_plan_rows(project, out, [packet], include_diagnostic=True)
        sw.write_jsonl(out / "semantic_review_packets.jsonl", [packet])
        sw.write_jsonl(out / "semantic_render_adapter_plan.jsonl", plan_rows)

        outputs = sw.write_semantic_render_outputs(project, out, include_diagnostic=False)
        row = sw.read_jsonl(out / "semantic_render" / "semantic_render_manifest.jsonl")[0]
        self.assertEqual(row["render_status"], "skipped")
        self.assertIn("diagnostic_render_plan_ready", row["render_skip_reason"])

        outputs = sw.write_semantic_render_outputs(project, out, include_diagnostic=True, fresh=True)
        row = sw.read_jsonl(out / "semantic_render" / "semantic_render_manifest.jsonl")[0]
        self.assertEqual(row["render_status"], "rendered")
        self.assertEqual(row["render_queue_class"], "diagnostic")
        self.assertFalse(row["patch_candidate_allowed"])
        self.assertEqual(row["fidelity_status"], "rendered")
        self.assertIn("/diagnostic/", row["preview_file"])
        self.assertTrue((project / row["preview_file"]).exists())



    def test_c2_1b1_artifact_deduplication_is_separate_from_semantic_grouping(self) -> None:
        project = self.make_project()
        self.make_pdf(project, "One rendered crop can carry several semantic role references.")
        out = project / "08_correction_workbench"

        def packet(packet_id: str, layer_id: str, requested_roles: list[str], renderer_roles: list[str]) -> dict:
            return {
                "run_id": "run_c2_1b1_dedupe",
                "packet_id": packet_id,
                "request_id": "req-c2-1b1-dedupe",
                "candidate_rank": 1,
                "source_layer_id": layer_id,
                "semantic_family": "body_text",
                "primary_mineru_type": "text",
                "semantic_risk_class": "ordinary_text",
                "review_case": "ordinary_text",
                "requested_crop_roles": requested_roles,
                "renderer_crop_roles": renderer_roles,
                "render_readiness_status": "render_ready",
                "review_packet_status": "render_packet_ready",
                "bbox_trusted_for_render": True,
                "rendering_allowed_now": True,
                "default_in_render_queue": True,
                "render_adapter_allowed_when_requested": True,
                "render_bbox_pdf_points_available": True,
                "render_bbox_pdf_points": [72.0, 100.0, 500.0, 130.0],
                "source_pdf_path": "source.pdf",
                "pdf_doc_page_index": 0,
                "source_pdf_page": 1,
                "page_resolution_status": "page_resolved_exact",
                "render_bbox_hash": "samebbox",
                "crop_group_id": "cropgrp-samebbox",
                "dedupe_group_size": 3,
                "patch_candidate_allowed": True,
                "text_correction_authority": "not_granted_by_c2_review_packet",
                "correction_boundary": "review_evidence_only_not_patch_authority",
                "why_short": "same visual evidence supports several semantic roles",
            }

        packets = [
            packet(
                "c2pkt-dedupe-matched",
                "matched_line",
                ["focus_crop", "context_crop"],
                ["tight_evidence_crop", "reading_context_crop"],
            ),
            packet(
                "c2pkt-dedupe-block",
                "containing_block",
                ["context_crop"],
                ["reading_context_crop"],
            ),
            packet(
                "c2pkt-dedupe-neighbors",
                "neighboring_blocks",
                ["context_crop"],
                ["reading_context_crop"],
            ),
        ]
        plan_rows = sw.build_semantic_render_adapter_plan_rows(project, out, packets)
        self.assertEqual(len(plan_rows), 4)
        sw.write_jsonl(out / "semantic_review_packets.jsonl", packets)
        sw.write_jsonl(out / "semantic_render_adapter_plan.jsonl", plan_rows)

        sw.write_semantic_render_outputs(project, out, preview_dpi=288, pdf_sidecar_policy="never")
        rows = sw.read_jsonl(out / "semantic_render" / "semantic_render_manifest.jsonl")
        self.assertEqual(len(rows), 4)
        self.assertEqual({row["semantic_group_size"] for row in rows}, {3})
        self.assertEqual({row["dedupe_group_size"] for row in rows}, {3})
        self.assertEqual({row["render_duplicate_count"] for row in rows}, {4})
        self.assertEqual(len({row["render_content_hash"] for row in rows}), 1)
        self.assertEqual(len({row["render_duplicate_group_id"] for row in rows}), 1)
        self.assertEqual({row["render_content_hash_source"] for row in rows}, {"preview"})
        for row in rows:
            self.assertEqual(row["semantic_crop_group_id"], "cropgrp-samebbox")
            self.assertEqual(row["crop_group_id"], row["semantic_crop_group_id"])
            self.assertTrue(row["preview_file_project_relative"])
            self.assertTrue(row["preview_file_artifact_relative"].startswith("crops/"))
            self.assertTrue((project / row["preview_file_project_relative"]).exists())
            artifact_root = project / row["artifact_root"]
            self.assertTrue((artifact_root / row["preview_file_artifact_relative"]).exists())

    def test_c2_1b1_preview_detail_split_and_profile_crop_role_labels(self) -> None:
        project = self.make_project()
        self.make_pdf(project, "Inline math Y = X - M should open with vector fidelity.")
        out = project / "08_correction_workbench"
        packet = {
            "run_id": "run_c2_1b1_formats",
            "packet_id": "c2pkt-c2-1b1-formats",
            "request_id": "req-c2-1b1-formats",
            "candidate_rank": 1,
            "source_layer_id": "matched_span",
            "semantic_family": "inline_math_high_attention",
            "primary_mineru_type": "inline_equation",
            "semantic_risk_class": "inline_math_sensitive",
            "review_case": "inline_math_sensitive",
            "requested_crop_roles": ["line_window_crop"],
            "renderer_crop_roles": ["reading_context_crop"],
            "render_readiness_status": "render_ready",
            "review_packet_status": "render_packet_ready",
            "bbox_trusted_for_render": True,
            "rendering_allowed_now": True,
            "default_in_render_queue": True,
            "render_adapter_allowed_when_requested": True,
            "render_bbox_pdf_points_available": True,
            "render_bbox_pdf_points": [72.0, 100.0, 360.0, 132.0],
            "source_pdf_path": "source.pdf",
            "pdf_doc_page_index": 0,
            "source_pdf_page": 1,
            "page_resolution_status": "page_resolved_exact",
            "render_bbox_hash": "inlinebbox-c2-1b1",
            "crop_group_id": "cropgrp-inline-c2-1b1",
            "dedupe_group_size": 1,
            "patch_candidate_allowed": True,
            "text_correction_authority": "not_granted_by_c2_review_packet",
            "correction_boundary": "review_evidence_only_not_patch_authority",
        }
        profile = sw.validate_semantic_review_profile({
            "profile_name": "ocr_math_labels",
            "display_labels": {
                "crop_roles": {
                    "reading_context_crop": "Formula context",
                    "line_window_crop": "OCR math line",
                }
            },
            "rendering": {
                "panel_preview_format": "png",
                "preferred_detail_open_format": "auto",
                "pdf_sidecar_policy": "auto",
            },
        })
        plan_rows = sw.build_semantic_render_adapter_plan_rows(
            project,
            out,
            [packet],
            review_profile=profile,
            profile_metadata={
                "profile_name": "ocr_math_labels",
                "profile_hash": sw.semantic_review_profile_hash(profile),
            },
        )
        rows, _options = sw.build_semantic_render_manifest_rows(
            project,
            out,
            plan_rows,
            [packet],
            review_profile=profile,
        )
        row = rows[0]
        self.assertEqual(row["panel_preview_format"], "png")
        self.assertEqual(row["preferred_detail_open_format"], "pdf")
        self.assertEqual(row["preferred_panel_open_format"], "pdf")
        self.assertEqual(row["profile_panel_preview_format"], "png")
        self.assertEqual(row["profile_preferred_detail_open_format"], "auto")
        self.assertEqual(row["renderer_crop_role_label"], "Formula context")
        self.assertEqual(row["ocr_facing_crop_role_label"], "OCR math line")
        self.assertEqual(row["fidelity_status"], "rendered")
        self.assertEqual(row["fidelity_target_format"], "pdf")
        self.assertTrue(row["fidelity_file_artifact_relative"].startswith("crops/"))



    def test_c2_1c_a_page_and_safety_aware_duplicate_collapsing(self) -> None:
        project = self.make_project()
        out = project / "08_correction_workbench"

        def render_row(
            artifact_id: str,
            *,
            page: int = 1,
            queue: str = "review_ready",
            diagnostic: bool = False,
            patch_candidate: bool = True,
        ) -> dict:
            return {
                "run_id": "run-c2-1c-a",
                "render_artifact_id": artifact_id,
                "adapter_plan_id": f"plan-{artifact_id}",
                "packet_id": f"packet-{artifact_id}",
                "request_id": "req-contact-dedupe",
                "source_layer_id": "matched_line",
                "source_pdf_path": "source.pdf",
                "source_pdf_page": page,
                "pdf_doc_page_index": page - 1,
                "semantic_risk_class": "ordinary_text",
                "renderer_crop_role": "tight_evidence_crop",
                "ocr_facing_crop_role": "focus_crop",
                "render_queue_class": queue,
                "diagnostic_only": diagnostic,
                "patch_candidate_allowed": patch_candidate,
                "correction_boundary": "review_evidence_only_not_patch_authority",
                "render_status": "rendered",
                "preview_status": "rendered",
                "preview_format": "png",
                "preview_file": f"semantic_render/crops/{artifact_id}.png",
                "preview_file_project_relative": f"08_correction_workbench/semantic_render/crops/{artifact_id}.png",
                "preview_file_artifact_relative": f"crops/{artifact_id}.png",
                "preview_width_px": 1600,
                "preview_height_px": 240,
                "preview_dpi": 288,
                "panel_preview_format": "png",
                "preferred_detail_open_format": "png",
                "fidelity_status": "not_requested",
                "render_duplicate_group_id": "renderdup-same-content",
                "render_duplicate_count": 6,
                "semantic_crop_group_id": "semantic-same",
                "crop_rect_pdf": [72.0, 100.0, 500.0, 140.0],
            }

        rows = [
            render_row("a1"),
            render_row("a2"),
            render_row("a3"),
            render_row("a4"),
            render_row("page2", page=2),
            render_row(
                "diag",
                queue="diagnostic",
                diagnostic=True,
                patch_candidate=False,
            ),
        ]
        planned, _options = sw.build_semantic_contact_sheet_plan_rows(
            project,
            out,
            rows,
        )
        self.assertEqual(len(planned), 3)

        page1_review = next(
            row
            for row in planned
            if row["source_pdf_page"] == 1 and row["sheet_target"] == "review_ready"
        )
        self.assertEqual(page1_review["member_count"], 4)
        self.assertTrue(page1_review["duplicate_collapsed"])
        self.assertEqual(len(page1_review["member_render_artifact_ids"]), 4)

        page2_review = next(row for row in planned if row["source_pdf_page"] == 2)
        self.assertEqual(page2_review["member_count"], 1)

        diagnostic = next(row for row in planned if row["diagnostic_only"])
        self.assertEqual(diagnostic["sheet_target"], "diagnostic")
        self.assertTrue(diagnostic["diagnostic_marker_required"])
        self.assertFalse(diagnostic["patch_candidate_allowed"])
        self.assertTrue(
            any(
                badge["value"] == "diagnostic" and badge["immutable"]
                for badge in diagnostic["safety_status_badges"]
            )
        )

    def test_c2_1c_a_expand_all_members_and_display_labels_do_not_change_canonical_values(self) -> None:
        project = self.make_project()
        out = project / "08_correction_workbench"
        rows = []
        for artifact_id, layer in (("a1", "matched_line"), ("a2", "containing_block")):
            rows.append({
                "run_id": "run-c2-1c-a-labels",
                "render_artifact_id": artifact_id,
                "adapter_plan_id": f"plan-{artifact_id}",
                "packet_id": f"packet-{artifact_id}",
                "request_id": "req-labels",
                "source_layer_id": layer,
                "source_pdf_path": "source.pdf",
                "source_pdf_page": 1,
                "pdf_doc_page_index": 0,
                "semantic_risk_class": "ordinary_text",
                "renderer_crop_role": "tight_evidence_crop",
                "ocr_facing_crop_role": "focus_crop",
                "render_queue_class": "review_ready",
                "diagnostic_only": False,
                "patch_candidate_allowed": True,
                "correction_boundary": "review_evidence_only_not_patch_authority",
                "render_status": "rendered",
                "preview_status": "rendered",
                "preview_format": "png",
                "preview_file": f"semantic_render/crops/{artifact_id}.png",
                "preview_width_px": 1400,
                "preview_height_px": 220,
                "preview_dpi": 288,
                "panel_preview_format": "png",
                "preferred_detail_open_format": "png",
                "render_duplicate_group_id": "renderdup-labels",
                "render_duplicate_count": 2,
                "semantic_crop_group_id": "semantic-labels",
                "crop_rect_pdf": [72.0, 100.0, 480.0, 145.0],
            })
        canonical_before = json.loads(json.dumps(rows))
        profile = sw.validate_semantic_review_profile({
            "profile_name": "ocr-contact-labels",
            "display_labels": {
                "crop_roles": {"tight_evidence_crop": "Primary proof"},
                "semantic_layers": {
                    "matched_line": "Exact line",
                    "containing_block": "Paragraph frame",
                },
                "safety_status": {"review_ready": "Ready for OCR review"},
                "actions": {"open_png": "Inspect PNG"},
            },
            "contact_sheet": {
                "duplicates": {
                    "collapse_render_duplicates": True,
                    "expand_all_members": True,
                }
            },
        })
        planned, _options = sw.build_semantic_contact_sheet_plan_rows(
            project,
            out,
            rows,
            review_profile=profile,
        )
        self.assertEqual(len(planned), 2)
        self.assertEqual({row["member_count"] for row in planned}, {1})
        self.assertEqual(
            {row["crop_role_badges"][0]["label"] for row in planned},
            {"Primary proof"},
        )
        self.assertEqual(
            {row["safety_status_badges"][0]["label"] for row in planned},
            {"Ready for OCR review"},
        )
        self.assertEqual(rows, canonical_before)
        self.assertTrue(all(row["canonical_render_manifest_unchanged"] for row in planned))

    def test_c2_1c_a_physical_readability_promotes_wide_strip_and_recommends_detail(self) -> None:
        project = self.make_project()
        out = project / "08_correction_workbench"
        render_row = {
            "run_id": "run-c2-1c-a-wide",
            "render_artifact_id": "wide-artifact",
            "adapter_plan_id": "wide-plan",
            "packet_id": "wide-packet",
            "request_id": "req-wide",
            "source_layer_id": "matched_line",
            "source_pdf_path": "source.pdf",
            "source_pdf_page": 1,
            "pdf_doc_page_index": 0,
            "semantic_risk_class": "interline_equation_visual",
            "renderer_crop_role": "tight_evidence_crop",
            "ocr_facing_crop_role": "equation_strip_crop",
            "render_queue_class": "review_ready",
            "diagnostic_only": False,
            "patch_candidate_allowed": True,
            "correction_boundary": "review_evidence_only_not_patch_authority",
            "render_status": "rendered",
            "preview_status": "rendered",
            "preview_format": "png",
            "preview_file": "semantic_render/crops/wide.png",
            "preview_file_project_relative": "08_correction_workbench/semantic_render/crops/wide.png",
            "preview_file_artifact_relative": "crops/wide.png",
            "preview_width_px": 2400,
            "preview_height_px": 80,
            "preview_dpi": 288,
            "panel_preview_format": "png",
            "preferred_detail_open_format": "pdf",
            "fidelity_status": "rendered",
            "fidelity_format": "pdf",
            "fidelity_file": "semantic_render/crops/wide.pdf",
            "fidelity_file_project_relative": "08_correction_workbench/semantic_render/crops/wide.pdf",
            "fidelity_file_artifact_relative": "crops/wide.pdf",
            "fidelity_reason": "semantic_risk_class:interline_equation_visual",
            "render_duplicate_group_id": "renderdup-wide",
            "render_duplicate_count": 1,
            "semantic_crop_group_id": "semantic-wide",
            "crop_rect_pdf": [0.0, 100.0, 1000.0, 120.0],
        }
        planned, _options = sw.build_semantic_contact_sheet_plan_rows(
            project,
            out,
            [render_row],
        )
        row = planned[0]
        self.assertEqual(row["planned_layout_class"], "full_width_strip")
        self.assertEqual(row["panel_quality_status"], "detail_open_recommended")
        self.assertTrue(row["detail_open_recommended"])
        self.assertEqual(row["preferred_detail_open_format"], "pdf")
        self.assertEqual(row["detail_open_file"], render_row["fidelity_file"])
        self.assertLess(row["content_scale_ratio"], 0.60)
        self.assertLess(row["planned_panel_height_mm"], 12)
        self.assertIn("display_height_below_threshold", row["panel_quality_warning"])
        self.assertGreater(row["source_crop_width_pt"], 0)
        self.assertGreater(row["planned_panel_width_mm"], 0)

    def test_c2_1c_a_inline_math_uses_png_tile_and_pdf_detail_when_panel_is_readable(self) -> None:
        project = self.make_project()
        out = project / "08_correction_workbench"
        render_row = {
            "run_id": "run-c2-1c-a-math",
            "render_artifact_id": "math-artifact",
            "adapter_plan_id": "math-plan",
            "packet_id": "math-packet",
            "request_id": "req-math",
            "source_layer_id": "matched_span",
            "source_pdf_path": "source.pdf",
            "source_pdf_page": 3,
            "pdf_doc_page_index": 2,
            "semantic_risk_class": "inline_math_sensitive",
            "renderer_crop_role": "reading_context_crop",
            "renderer_crop_role_label": "Formula context",
            "ocr_facing_crop_role": "line_window_crop",
            "ocr_facing_crop_role_label": "OCR math line",
            "render_queue_class": "review_ready",
            "diagnostic_only": False,
            "patch_candidate_allowed": True,
            "correction_boundary": "review_evidence_only_not_patch_authority",
            "render_status": "rendered",
            "preview_status": "rendered",
            "preview_format": "png",
            "preview_file": "semantic_render/crops/math.png",
            "preview_file_project_relative": "08_correction_workbench/semantic_render/crops/math.png",
            "preview_file_artifact_relative": "crops/math.png",
            "preview_width_px": 1600,
            "preview_height_px": 360,
            "preview_dpi": 288,
            "panel_preview_format": "png",
            "preferred_detail_open_format": "pdf",
            "fidelity_status": "rendered",
            "fidelity_format": "pdf",
            "fidelity_file": "semantic_render/crops/math.pdf",
            "fidelity_file_project_relative": "08_correction_workbench/semantic_render/crops/math.pdf",
            "fidelity_file_artifact_relative": "crops/math.pdf",
            "fidelity_reason": "semantic_risk_class:inline_math_sensitive",
            "render_duplicate_group_id": "renderdup-math",
            "render_duplicate_count": 1,
            "semantic_crop_group_id": "semantic-math",
            "crop_rect_pdf": [72.0, 100.0, 420.0, 180.0],
        }
        planned, _options = sw.build_semantic_contact_sheet_plan_rows(
            project,
            out,
            [render_row],
        )
        row = planned[0]
        self.assertEqual(row["panel_preview_format"], "png")
        self.assertEqual(row["panel_preview_file"], render_row["preview_file"])
        self.assertEqual(row["preferred_detail_open_format"], "pdf")
        self.assertEqual(row["detail_open_file"], render_row["fidelity_file"])
        self.assertEqual(row["detail_open_action_label"], "Open fidelity PDF")

    def test_c2_1c_a_output_writer_preserves_canonical_manifest_and_emits_contract_files(self) -> None:
        project = self.make_project()
        out = project / "08_correction_workbench"
        render_root = out / "semantic_render"
        render_row = {
            "run_id": "run-c2-1c-a-output",
            "render_artifact_id": "output-artifact",
            "adapter_plan_id": "output-plan",
            "packet_id": "output-packet",
            "request_id": "req-output",
            "source_layer_id": "matched_line",
            "source_pdf_path": "source.pdf",
            "source_pdf_page": 1,
            "pdf_doc_page_index": 0,
            "semantic_risk_class": "ordinary_text",
            "renderer_crop_role": "tight_evidence_crop",
            "ocr_facing_crop_role": "focus_crop",
            "render_queue_class": "review_ready",
            "diagnostic_only": False,
            "patch_candidate_allowed": True,
            "correction_boundary": "review_evidence_only_not_patch_authority",
            "render_status": "rendered",
            "preview_status": "rendered",
            "preview_format": "png",
            "preview_file": "08_correction_workbench/semantic_render/crops/output.png",
            "preview_file_project_relative": "08_correction_workbench/semantic_render/crops/output.png",
            "preview_file_artifact_relative": "crops/output.png",
            "preview_width_px": 1400,
            "preview_height_px": 260,
            "preview_dpi": 288,
            "panel_preview_format": "png",
            "preferred_detail_open_format": "png",
            "fidelity_status": "not_requested",
            "render_duplicate_group_id": "renderdup-output",
            "render_duplicate_count": 1,
            "semantic_crop_group_id": "semantic-output",
            "crop_rect_pdf": [72.0, 100.0, 480.0, 160.0],
        }
        sw.write_jsonl(render_root / "semantic_render_manifest.jsonl", [render_row])
        canonical_before = (render_root / "semantic_render_manifest.jsonl").read_bytes()
        outputs = sw.write_semantic_contact_sheet_plan_outputs(project, out)
        canonical_after = (render_root / "semantic_render_manifest.jsonl").read_bytes()
        self.assertEqual(canonical_before, canonical_after)
        for path in outputs["paths"].values():
            self.assertTrue(path.exists())
        rows = sw.read_jsonl(outputs["paths"]["semantic_contact_sheet_plan_jsonl"])
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]["canonical_render_manifest_unchanged"])
        report = outputs["paths"]["semantic_contact_sheet_plan_report"].read_text(encoding="utf-8")
        self.assertIn(
            "A technically sharp native preview is not necessarily a readable panel tile",
            report,
        )
        template = outputs["paths"]["semantic_contact_sheet_profile_template"].read_text(encoding="utf-8")
        self.assertIn("wide_strip_aspect_ratio: 5.0", template)
        self.assertIn("min_display_height_mm: 12", template)


    def make_c2_1c_a1_render_row(
        self,
        artifact_id: str,
        *,
        request_id: str = "req-c2-1c-a1",
        page: int = 1,
        risk: str = "ordinary_text",
        layer: str = "matched_line",
        renderer_role: str = "tight_evidence_crop",
        ocr_role: str = "focus_crop",
        duplicate_group: str = "renderdup-c2-1c-a1",
        duplicate_count: int = 1,
        semantic_group: str = "semantic-c2-1c-a1",
        diagnostic: bool = False,
        patch_candidate: bool | None = None,
        correction_boundary: str = "review_evidence_only_not_patch_authority",
        crop_rect: list[float] | None = None,
        why_short: str = "",
        review_case: str = "",
        preview_available: bool = True,
    ) -> dict:
        if patch_candidate is None:
            patch_candidate = not diagnostic
        return {
            "run_id": "run-c2-1c-a1",
            "render_artifact_id": artifact_id,
            "adapter_plan_id": f"plan-{artifact_id}",
            "packet_id": f"packet-{artifact_id}",
            "request_id": request_id,
            "source_layer_id": layer,
            "source_pdf_path": "source.pdf",
            "source_pdf_page": page,
            "pdf_doc_page_index": page - 1,
            "semantic_risk_class": risk,
            "review_case": review_case,
            "why_short": why_short,
            "renderer_crop_role": renderer_role,
            "ocr_facing_crop_role": ocr_role,
            "render_queue_class": "diagnostic" if diagnostic else "review_ready",
            "diagnostic_only": diagnostic,
            "patch_candidate_allowed": patch_candidate,
            "correction_boundary": correction_boundary,
            "render_status": "rendered",
            "preview_status": "rendered",
            "preview_format": "png",
            "preview_file": (
                f"semantic_render/crops/{artifact_id}.png"
                if preview_available
                else ""
            ),
            "preview_file_project_relative": (
                f"08_correction_workbench/semantic_render/crops/{artifact_id}.png"
                if preview_available
                else ""
            ),
            "preview_file_artifact_relative": (
                f"crops/{artifact_id}.png"
                if preview_available
                else ""
            ),
            "preview_width_px": 1600,
            "preview_height_px": 240,
            "preview_dpi": 288,
            "panel_preview_format": "png",
            "preferred_detail_open_format": "png",
            "fidelity_status": "not_requested",
            "render_duplicate_group_id": duplicate_group,
            "render_duplicate_count": duplicate_count,
            "semantic_crop_group_id": semantic_group,
            "crop_rect_pdf": crop_rect or [72.0, 100.0, 420.0, 180.0],
        }

    def test_c2_1c_a1_profile_rejects_authority_identity_and_manifest_truth_overrides(
        self,
    ) -> None:
        unsafe_profiles = [
            {"patch_candidate_allowed": True},
            {"contact_sheet": {"bbox_trusted_for_render": True}},
            {"contact_sheet": {"layout": {"source_pdf_page": 99}}},
            {"contact_sheet": {"duplicates": {"render_duplicate_count": 1}}},
            {"contact_sheet": {"correction_boundary": "patch_authority"}},
            {"contact_sheet": {"render_artifact_id": "forged-id"}},
            {"contact_sheet": {"canonical_render_manifest_unchanged": False}},
        ]
        for profile in unsafe_profiles:
            with self.subTest(profile=profile):
                with self.assertRaises(SystemExit):
                    sw.validate_semantic_review_profile(profile)

    def test_c2_1c_a1_duplicate_collapse_respects_page_risk_and_boundary(
        self,
    ) -> None:
        project = self.make_project()
        out = project / "08_correction_workbench"
        rows = [
            self.make_c2_1c_a1_render_row(
                "base",
                duplicate_count=4,
            ),
            self.make_c2_1c_a1_render_row(
                "different-page",
                page=2,
                duplicate_count=4,
            ),
            self.make_c2_1c_a1_render_row(
                "different-risk",
                risk="inline_math_sensitive",
                duplicate_count=4,
            ),
            self.make_c2_1c_a1_render_row(
                "different-boundary",
                correction_boundary="review_evidence_only_alternate_boundary",
                duplicate_count=4,
            ),
        ]
        planned, _options = sw.build_semantic_contact_sheet_plan_rows(
            project,
            out,
            rows,
        )
        self.assertEqual(len(planned), 4)
        self.assertEqual({row["tile_member_count"] for row in planned}, {1})
        self.assertEqual(
            {row["global_render_duplicate_count"] for row in planned},
            {4},
        )

    def test_c2_1c_a1_diagnostic_profile_cannot_create_review_authority(
        self,
    ) -> None:
        project = self.make_project()
        out = project / "08_correction_workbench"
        row = self.make_c2_1c_a1_render_row(
            "diagnostic-only",
            diagnostic=True,
            duplicate_group="renderdup-diagnostic-only",
        )
        profile = sw.validate_semantic_review_profile({
            "profile_name": "diagnostic-furniture",
            "display_labels": {
                "safety_status": {
                    "diagnostic": "Inspect this diagnostic",
                    "review_only": "Reviewer evidence",
                    "patch_candidate": "Misleading label is never used",
                }
            },
            "contact_sheet": {
                "diagnostics": {
                    "include": True,
                    "mode": "appendix",
                }
            },
        })
        planned, _options = sw.build_semantic_contact_sheet_plan_rows(
            project,
            out,
            [row],
            review_profile=profile,
        )
        plan = planned[0]
        self.assertTrue(plan["diagnostic_only"])
        self.assertEqual(plan["sheet_target"], "diagnostic_appendix")
        self.assertFalse(plan["patch_candidate_allowed"])
        self.assertFalse(
            any(
                badge["value"] == "patch_candidate"
                for badge in plan["safety_status_badges"]
            )
        )
        self.assertTrue(plan["correction_boundary_badge_required"])
        self.assertTrue(plan["correction_boundary_badge"]["immutable"])

    def test_c2_1c_a1_physical_and_raster_statuses_are_independent(
        self,
    ) -> None:
        project = self.make_project()
        out = project / "08_correction_workbench"
        row = self.make_c2_1c_a1_render_row(
            "readable-low-raster",
            crop_rect=[72.0, 100.0, 420.0, 180.0],
        )
        low_threshold_profile = sw.validate_semantic_review_profile({
            "profile_name": "low-raster-threshold",
            "contact_sheet": {
                "readability": {
                    "preferred_raster_tile_height_px": 16,
                }
            },
        })
        high_threshold_profile = sw.validate_semantic_review_profile({
            "profile_name": "high-raster-threshold",
            "contact_sheet": {
                "readability": {
                    "preferred_raster_tile_height_px": 1000,
                }
            },
        })
        low_plan, _ = sw.build_semantic_contact_sheet_plan_rows(
            project,
            out,
            [row],
            review_profile=low_threshold_profile,
        )
        high_plan, _ = sw.build_semantic_contact_sheet_plan_rows(
            project,
            out,
            [row],
            review_profile=high_threshold_profile,
        )
        low = low_plan[0]
        high = high_plan[0]
        self.assertEqual(
            low["physical_readability_status"],
            high["physical_readability_status"],
        )
        self.assertEqual(
            low["planned_layout_class"],
            high["planned_layout_class"],
        )
        self.assertEqual(low["contact_sheet_raster_status"], "preferred")
        self.assertEqual(
            high["contact_sheet_raster_status"],
            "below_preferred_height",
        )
        self.assertFalse(low["contact_sheet_raster_warning_label"])
        self.assertIn(
            "below the preferred raster height",
            high["contact_sheet_raster_warning_label"],
        )
        self.assertNotIn(
            "too small at the planned physical panel scale",
            high["contact_sheet_raster_warning_label"],
        )

    def test_c2_1c_a1_compact_summary_projects_validated_plan_without_regrouping(
        self,
    ) -> None:
        project = self.make_project()
        out = project / "08_correction_workbench"
        rows = [
            self.make_c2_1c_a1_render_row(
                "summary-a",
                layer="containing_block",
                renderer_role="reading_context_crop",
                duplicate_count=2,
            ),
            self.make_c2_1c_a1_render_row(
                "summary-b",
                layer="matched_line",
                renderer_role="tight_evidence_crop",
                duplicate_count=2,
            ),
        ]
        planned, _options = sw.build_semantic_contact_sheet_plan_rows(
            project,
            out,
            rows,
        )
        with mock.patch.object(
            sw,
            "_c2_contact_group_key",
            side_effect=AssertionError("summary must not regroup"),
        ):
            summary = sw.build_semantic_contact_sheet_plan_summary_rows(planned)
        self.assertEqual(len(summary), 1)
        self.assertEqual(
            summary[0]["tile_member_count"],
            planned[0]["tile_member_count"],
        )
        self.assertEqual(
            summary[0]["global_render_duplicate_count"],
            planned[0]["global_render_duplicate_count"],
        )
        self.assertTrue(
            summary[0]["semantic_layer_badges"].startswith("Matched line")
        )
        self.assertTrue(
            summary[0]["crop_role_badges"].startswith("Focus evidence")
        )

        invalid = json.loads(json.dumps(planned))
        invalid[0]["tile_member_count"] = 999
        with self.assertRaises(ValueError):
            sw.build_semantic_contact_sheet_plan_summary_rows(invalid)

    def test_c2_1c_a1_writer_hashes_manifest_and_emits_official_summary(
        self,
    ) -> None:
        project = self.make_project()
        out = project / "08_correction_workbench"
        render_root = out / "semantic_render"
        render_row = self.make_c2_1c_a1_render_row("hash-output")
        sw.write_jsonl(
            render_root / "semantic_render_manifest.jsonl",
            [render_row],
        )
        manifest_path = render_root / "semantic_render_manifest.jsonl"
        before = sw.semantic_render_file_sha256(project, manifest_path)
        outputs = sw.write_semantic_contact_sheet_plan_outputs(project, out)
        after = sw.semantic_render_file_sha256(project, manifest_path)
        self.assertEqual(before, after)
        self.assertEqual(
            outputs["source_render_manifest_sha256_before"],
            before,
        )
        self.assertEqual(
            outputs["source_render_manifest_sha256_after"],
            after,
        )
        self.assertTrue(outputs["source_render_manifest_unchanged"])
        self.assertEqual(outputs["plan_validation_status"], "pass")
        self.assertEqual(outputs["summary_projection_status"], "pass")
        self.assertEqual(outputs["contact_sheet_plan_row_count"], 1)
        self.assertEqual(outputs["contact_sheet_summary_row_count"], 1)
        summary_path = outputs["paths"]["contact_sheet_plan_summary_csv"]
        self.assertTrue(summary_path.exists())
        summary_rows = sw.read_csv_rows(summary_path)
        self.assertEqual(len(summary_rows), 1)
        self.assertEqual(
            summary_rows[0]["panel_tile_id"],
            sw.read_jsonl(
                outputs["paths"]["semantic_contact_sheet_plan_jsonl"]
            )[0]["panel_tile_id"],
        )

    def test_c2_1c_a1_export_includes_authority_projections_profile_and_checks(
        self,
    ) -> None:
        project = self.make_project()
        out = project / "08_correction_workbench"
        packet = out / "evidence_packets" / "req-c2-1c-a1"
        packet.mkdir(parents=True, exist_ok=True)
        (packet / "metadata.json").write_text("{}", encoding="utf-8")
        (out / "locator_results.jsonl").write_text(
            json.dumps({
                "request_id": "req-c2-1c-a1",
                "family_id": "family",
                "matches": [],
            })
            + "\n",
            encoding="utf-8",
        )
        render_root = out / "semantic_render"
        sw.write_jsonl(
            render_root / "semantic_render_manifest.jsonl",
            [self.make_c2_1c_a1_render_row("export-output")],
        )
        sw.write_semantic_contact_sheet_plan_outputs(project, out)

        self.run_cli(
            "export-ocr-review-package",
            "--project",
            str(project),
            "--request-ids",
            "req-c2-1c-a1",
        )
        package = out / "ocr_review_package.zip"
        with zipfile.ZipFile(package) as zf:
            names = set(zf.namelist())
            manifest = json.loads(
                zf.read("ocr_review_package_manifest.json").decode("utf-8")
            )
        expected = {
            "semantic_contact_sheet/semantic_contact_sheet_plan.jsonl",
            "semantic_contact_sheet/semantic_contact_sheet_plan.csv",
            "semantic_contact_sheet/contact_sheet_plan_summary.csv",
            "semantic_contact_sheet/semantic_contact_sheet_plan_report.md",
            "semantic_contact_sheet/semantic_contact_sheet_profile_template.yaml",
        }
        self.assertTrue(expected <= names)
        self.assertEqual(
            manifest["semantic_contact_sheet_plan_authority_file"],
            "semantic_contact_sheet/semantic_contact_sheet_plan.jsonl",
        )
        self.assertEqual(
            manifest["semantic_contact_sheet_compact_summary_role"],
            "reviewer_facing_derived_projection",
        )
        self.assertEqual(
            manifest["semantic_contact_sheet_plan_validation_status"],
            "pass",
        )
        self.assertEqual(
            manifest["semantic_contact_sheet_summary_projection_status"],
            "pass",
        )
        self.assertEqual(
            manifest["semantic_contact_sheet_plan_row_count"],
            manifest["semantic_contact_sheet_summary_row_count"],
        )
        self.assertTrue(
            manifest["semantic_contact_sheet_source_manifest_hash_check"]
        )


    def test_c2_1c_a2_carries_source_review_context_into_plan_and_summary(
        self,
    ) -> None:
        project = self.make_project()
        out = project / "08_correction_workbench"
        context_reason = " Context from the surrounding source block. "
        focus_reason = "Check the uncertain OCR token against the source line."
        rows = [
            self.make_c2_1c_a1_render_row(
                "context-artifact",
                layer="containing_block",
                renderer_role="reading_context_crop",
                duplicate_count=2,
                why_short=context_reason,
                review_case="ordinary_text_review",
            ),
            self.make_c2_1c_a1_render_row(
                "focus-artifact",
                layer="matched_line",
                renderer_role="tight_evidence_crop",
                duplicate_count=2,
                why_short=focus_reason,
                review_case="ordinary_text_review",
            ),
        ]

        planned, _options = sw.build_semantic_contact_sheet_plan_rows(
            project,
            out,
            rows,
        )
        self.assertEqual(len(planned), 1)
        plan = planned[0]
        self.assertEqual(plan["tile_review_reason"], focus_reason)
        self.assertEqual(
            plan["member_why_short"],
            [context_reason, focus_reason],
        )
        self.assertEqual(
            [context["render_artifact_id"] for context in plan["member_review_contexts"]],
            ["context-artifact", "focus-artifact"],
        )
        self.assertEqual(
            [context["why_short"] for context in plan["member_review_contexts"]],
            [context_reason, focus_reason],
        )
        self.assertTrue(plan["review_context_available"])
        self.assertEqual(
            plan["review_prompt"],
            "Inspect the selected evidence against its source context.",
        )
        self.assertTrue(plan["detail_open_available"])

        summary = sw.build_semantic_contact_sheet_plan_summary_rows(planned)[0]
        self.assertEqual(summary["semantic_risk_class"], "ordinary_text")
        self.assertEqual(summary["tile_review_reason"], focus_reason)
        self.assertEqual(
            summary["member_why_short"],
            f"{context_reason} | {focus_reason}",
        )
        self.assertEqual(summary["review_prompt"], plan["review_prompt"])
        self.assertTrue(summary["review_context_available"])
        self.assertTrue(summary["detail_open_available"])

    def test_c2_1c_a2_profile_mediates_context_display_without_rewriting_source(
        self,
    ) -> None:
        project = self.make_project()
        out = project / "08_correction_workbench"
        source_reason = "Source-authored review reason."
        row = self.make_c2_1c_a1_render_row(
            "profile-context",
            why_short=source_reason,
            review_case="ordinary_text_review",
        )
        profile = sw.validate_semantic_review_profile({
            "profile_name": "context-furniture",
            "display_labels": {
                "review_prompts": {
                    "ordinary_text": "Reviewer-selected prompt wording.",
                    "default": "Fallback prompt.",
                },
            },
            "contact_sheet": {
                "review_context": {
                    "show_reason": False,
                    "show_prompt": True,
                    "show_risk_class": False,
                    "member_reason_mode": "hidden",
                },
            },
        })

        planned, _options = sw.build_semantic_contact_sheet_plan_rows(
            project,
            out,
            [row],
            review_profile=profile,
        )
        plan = planned[0]
        self.assertEqual(plan["tile_review_reason"], source_reason)
        self.assertEqual(plan["member_why_short"], [source_reason])
        self.assertEqual(
            plan["member_review_contexts"][0]["why_short"],
            source_reason,
        )
        self.assertEqual(
            plan["review_prompt"],
            "Reviewer-selected prompt wording.",
        )
        self.assertFalse(plan["review_reason_display_enabled"])
        self.assertFalse(plan["semantic_risk_class_display_enabled"])
        self.assertEqual(plan["member_review_context_display_mode"], "hidden")

        summary = sw.build_semantic_contact_sheet_plan_summary_rows(planned)[0]
        self.assertEqual(summary["tile_review_reason"], "")
        self.assertEqual(summary["member_why_short"], "")
        self.assertEqual(summary["semantic_risk_class"], "")
        self.assertEqual(
            summary["review_prompt"],
            "Reviewer-selected prompt wording.",
        )

        unsafe_profiles = [
            {"tile_review_reason": "forged"},
            {"semantic_risk_class": "forged"},
            {"contact_sheet": {"review_context": {"why_short": "forged"}}},
            {"contact_sheet": {"review_context": {"review_prompt": "forged"}}},
            {"contact_sheet": {"review_context": {"detail_open_available": True}}},
        ]
        for unsafe_profile in unsafe_profiles:
            with self.subTest(profile=unsafe_profile):
                with self.assertRaises(SystemExit):
                    sw.validate_semantic_review_profile(unsafe_profile)

    def test_c2_1c_a2_review_context_is_stable_under_input_reordering(
        self,
    ) -> None:
        project = self.make_project()
        out = project / "08_correction_workbench"
        rows = [
            self.make_c2_1c_a1_render_row(
                "artifact-z",
                layer="containing_block",
                renderer_role="reading_context_crop",
                duplicate_count=2,
                why_short="Context reason.",
            ),
            self.make_c2_1c_a1_render_row(
                "artifact-a",
                layer="matched_line",
                renderer_role="tight_evidence_crop",
                duplicate_count=2,
                why_short="Focus reason.",
            ),
        ]

        first, _ = sw.build_semantic_contact_sheet_plan_rows(project, out, rows)
        second, _ = sw.build_semantic_contact_sheet_plan_rows(
            project,
            out,
            list(reversed(rows)),
        )
        stable_fields = (
            "panel_tile_id",
            "representative_render_artifact_id",
            "tile_review_reason",
            "member_why_short",
            "member_review_contexts",
            "review_prompt",
            "review_context_available",
        )
        for field in stable_fields:
            with self.subTest(field=field):
                self.assertEqual(first[0][field], second[0][field])

    def test_c2_1c_a2_summary_projects_validated_context_without_recomputation(
        self,
    ) -> None:
        project = self.make_project()
        out = project / "08_correction_workbench"
        row = self.make_c2_1c_a1_render_row(
            "summary-context",
            why_short="Inspect this source-derived reason.",
        )
        planned, _ = sw.build_semantic_contact_sheet_plan_rows(
            project,
            out,
            [row],
        )

        with (
            mock.patch.object(
                sw,
                "_c2_contact_group_key",
                side_effect=AssertionError("summary must not regroup"),
            ),
            mock.patch.object(
                sw,
                "_c2_contact_member_review_contexts",
                side_effect=AssertionError("summary must not reread context"),
            ),
            mock.patch.object(
                sw,
                "_c2_contact_review_prompt",
                side_effect=AssertionError("summary must not resolve prompts"),
            ),
        ):
            summary = sw.build_semantic_contact_sheet_plan_summary_rows(planned)
        self.assertEqual(
            summary[0]["tile_review_reason"],
            planned[0]["tile_review_reason"],
        )

        invalid = json.loads(json.dumps(planned))
        invalid[0]["member_review_contexts"][0]["why_short"] = "tampered"
        with self.assertRaises(ValueError):
            sw.build_semantic_contact_sheet_plan_summary_rows(invalid)

    def test_c2_1c_a2_detail_open_availability_is_independent_from_recommendation(
        self,
    ) -> None:
        project = self.make_project()
        out = project / "08_correction_workbench"
        available_row = self.make_c2_1c_a1_render_row(
            "detail-available",
            crop_rect=[72.0, 100.0, 420.0, 180.0],
        )
        unavailable_row = self.make_c2_1c_a1_render_row(
            "detail-unavailable",
            duplicate_group="detail-unavailable-group",
            crop_rect=[72.0, 100.0, 420.0, 180.0],
            preview_available=False,
        )
        low_threshold = sw.validate_semantic_review_profile({
            "contact_sheet": {
                "readability": {
                    "preferred_raster_tile_height_px": 16,
                },
            },
        })
        high_threshold = sw.validate_semantic_review_profile({
            "contact_sheet": {
                "readability": {
                    "preferred_raster_tile_height_px": 1000,
                },
            },
        })

        low_plan, _ = sw.build_semantic_contact_sheet_plan_rows(
            project,
            out,
            [available_row, unavailable_row],
            review_profile=low_threshold,
        )
        low_by_id = {
            row["representative_render_artifact_id"]: row for row in low_plan
        }
        self.assertTrue(low_by_id["detail-available"]["detail_open_available"])
        self.assertFalse(low_by_id["detail-available"]["detail_open_recommended"])
        self.assertFalse(low_by_id["detail-unavailable"]["detail_open_available"])
        self.assertFalse(low_by_id["detail-unavailable"]["detail_open_recommended"])

        high_plan, _ = sw.build_semantic_contact_sheet_plan_rows(
            project,
            out,
            [available_row],
            review_profile=high_threshold,
        )
        self.assertTrue(high_plan[0]["detail_open_available"])
        self.assertTrue(high_plan[0]["detail_open_recommended"])



    def test_c2_1c_a2_export_includes_context_projection_and_availability_counts(
        self,
    ) -> None:
        project = self.make_project()
        out = project / "08_correction_workbench"
        packet = out / "evidence_packets" / "req-c2-1c-a1"
        packet.mkdir(parents=True, exist_ok=True)
        (packet / "metadata.json").write_text("{}", encoding="utf-8")
        (out / "locator_results.jsonl").write_text(
            json.dumps({
                "request_id": "req-c2-1c-a1",
                "family_id": "family",
                "matches": [],
            })
            + "\n",
            encoding="utf-8",
        )
        render_root = out / "semantic_render"
        sw.write_jsonl(
            render_root / "semantic_render_manifest.jsonl",
            [
                self.make_c2_1c_a1_render_row(
                    "export-context",
                    why_short="Exported source review context.",
                )
            ],
        )
        sw.write_semantic_contact_sheet_plan_outputs(project, out)

        self.run_cli(
            "export-ocr-review-package",
            "--project",
            str(project),
            "--request-ids",
            "req-c2-1c-a1",
        )
        package = out / "ocr_review_package.zip"
        with zipfile.ZipFile(package) as zf:
            manifest = json.loads(
                zf.read("ocr_review_package_manifest.json").decode("utf-8")
            )
            plan_rows = [
                json.loads(line)
                for line in zf.read(
                    "semantic_contact_sheet/semantic_contact_sheet_plan.jsonl"
                ).decode("utf-8").splitlines()
                if line.strip()
            ]
            summary_text = zf.read(
                "semantic_contact_sheet/contact_sheet_plan_summary.csv"
            ).decode("utf-8")
            summary_rows = list(csv.DictReader(io.StringIO(summary_text)))

        self.assertEqual(
            manifest["semantic_contact_sheet_plan_review_context_available_count"],
            1,
        )
        self.assertEqual(
            manifest["semantic_contact_sheet_plan_detail_open_available_count"],
            1,
        )
        self.assertEqual(
            plan_rows[0]["tile_review_reason"],
            "Exported source review context.",
        )
        self.assertEqual(
            plan_rows[0]["member_review_contexts"][0]["why_short"],
            "Exported source review context.",
        )
        self.assertEqual(
            summary_rows[0]["tile_review_reason"],
            "Exported source review context.",
        )
        self.assertEqual(
            summary_rows[0]["review_prompt"],
            "Inspect the selected evidence against its source context.",
        )



    def test_c2_1c_a3_ready_case_has_source_converted_and_issue_context(
        self,
    ) -> None:
        project = self.make_project()
        source_pdf = self.make_pdf(
            project,
            "For every arc (i, j) there also exists (j, i).",
        )
        out = project / "08_correction_workbench"
        render_row = self.make_c2_1c_a1_render_row(
            "comparison-ready",
            request_id="req-comparison-ready",
            why_short="Check the uncertain token against the source.",
        )
        plan_rows, _options = sw.build_semantic_contact_sheet_plan_rows(
            project,
            out,
            [render_row],
        )
        plan_rows[0]["issue_id"] = "issue-comparison-ready"
        converted_path = (
            project
            / "04_normalized_mineru"
            / "004__ch03__p0046-p0071__pristine"
            / "004__ch03__p0046-p0071__pristine.md"
        )
        converted_text = converted_path.read_text(encoding="utf-8")
        snippet = "For every arc (??, ??) there also exists (??, ??)."
        start = converted_text.index(snippet)
        end = start + len(snippet)
        locator_results = [{
            "request_id": "req-comparison-ready",
            "matches": [{
                "source_pdf_page": 1,
                "pdf_doc_page_index": 0,
                "md_path": sw.rel_to_project(project, converted_path),
                "md_start": start,
                "md_end": end,
                "markdown_text": snippet,
            }],
        }]
        requests = [{
            "request_id": "req-comparison-ready",
            "source_text": snippet,
        }]
        issues = [{
            "issue_id": "issue-comparison-ready",
            "symptom": "Unknown OCR token in converted Markdown.",
            "suspected_difference": "The converted token ?? may represent source symbols.",
            "target_token_or_range": "??",
            "md_path": sw.rel_to_project(project, converted_path),
            "md_start": start,
            "md_end": end,
            "markdown_text": snippet,
        }]

        rows = sw.build_review_case_comparison_context_rows(
            project,
            project,
            plan_rows,
            locator_results,
            requests,
            issues,
            source_contact_sheet_plan_ref=(
                "08_correction_workbench/semantic_contact_sheet/"
                "semantic_contact_sheet_plan.jsonl"
            ),
            source_contact_sheet_plan_sha256="plan-sha",
        )

        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["issue_id"], "issue-comparison-ready")
        self.assertEqual(
            row["readiness"]["comparison_status"],
            "comparison_ready",
        )
        self.assertTrue(row["readiness"]["comparison_ready"])
        self.assertTrue(row["source"]["source_page_available"])
        self.assertEqual(row["source"]["source_page_count"], 1)
        self.assertEqual(
            row["converted"]["converted_snippet"],
            snippet,
        )
        self.assertEqual(
            row["converted"]["converted_anchor_kind"],
            "line_range",
        )
        self.assertEqual(
            row["issue"]["issue_context_status"],
            "available",
        )
        self.assertEqual(
            row["source"]["source_pdf"],
            source_pdf.name,
        )

    def test_c2_1c_a3_missing_converted_output_blocks_comparison(
        self,
    ) -> None:
        project = self.make_project()
        self.make_pdf(project, "Source evidence.")
        out = project / "08_correction_workbench"
        plan_rows, _options = sw.build_semantic_contact_sheet_plan_rows(
            project,
            out,
            [self.make_c2_1c_a1_render_row(
                "missing-converted",
                request_id="req-missing-converted",
            )],
        )
        rows = sw.build_review_case_comparison_context_rows(
            project,
            project,
            plan_rows,
            [{"request_id": "req-missing-converted", "issue_id": "issue-1", "matches": []}],
            [{"request_id": "req-missing-converted", "issue_id": "issue-1"}],
            [{"issue_id": "issue-1", "symptom": "Suspected conversion problem."}],
        )
        self.assertEqual(
            rows[0]["readiness"]["comparison_status"],
            "missing_converted_output",
        )
        self.assertIn(
            "missing_converted_output",
            rows[0]["readiness"]["comparison_blockers"],
        )

    def test_c2_1c_a3_missing_issue_statement_blocks_comparison(
        self,
    ) -> None:
        project = self.make_project()
        self.make_pdf(project, "Source evidence.")
        converted_path = project / "converted_missing_issue.md"
        converted_path.write_text(
            "Converted output is available.\n",
            encoding="utf-8",
        )
        out = project / "08_correction_workbench"
        plan_rows, _options = sw.build_semantic_contact_sheet_plan_rows(
            project,
            out,
            [self.make_c2_1c_a1_render_row(
                "missing-issue",
                request_id="req-missing-issue",
            )],
        )
        rows = sw.build_review_case_comparison_context_rows(
            project,
            project,
            plan_rows,
            [{
                "request_id": "req-missing-issue",
                "matches": [{
                    "source_pdf_page": 1,
                    "pdf_doc_page_index": 0,
                    "md_path": sw.rel_to_project(project, converted_path),
                    "converted_start_line": 1,
                    "converted_end_line": 1,
                }],
            }],
            [{"request_id": "req-missing-issue"}],
            [],
        )
        self.assertEqual(
            rows[0]["readiness"]["comparison_status"],
            "missing_issue_statement",
        )
        self.assertIn(
            "missing_issue_statement",
            rows[0]["readiness"]["comparison_blockers"],
        )


    def test_c2_1c_a3_invalid_packaged_source_page_is_blocked(
        self,
    ) -> None:
        project = self.make_project()
        self.make_pdf(project, "Only one source page is packaged.")
        out = project / "08_correction_workbench"
        plan_rows, _options = sw.build_semantic_contact_sheet_plan_rows(
            project,
            out,
            [self.make_c2_1c_a1_render_row(
                "missing-page",
                request_id="req-missing-page",
                page=2,
            )],
        )
        rows = sw.build_review_case_comparison_context_rows(
            project,
            project,
            plan_rows,
            [{
                "request_id": "req-missing-page",
                "issue_id": "issue-page",
                "matches": [{
                    "source_pdf_page": 2,
                    "pdf_doc_page_index": 1,
                    "markdown_text": "Converted output.",
                }],
            }],
            [{"request_id": "req-missing-page", "issue_id": "issue-page"}],
            [{"issue_id": "issue-page", "symptom": "Suspected problem."}],
        )
        self.assertEqual(
            rows[0]["source"]["source_integrity_status"],
            "missing_page",
        )
        self.assertFalse(rows[0]["source"]["source_page_available"])
        self.assertEqual(
            rows[0]["readiness"]["comparison_status"],
            "missing_source_page",
        )

    def test_c2_1c_a3_diagnostic_case_has_concrete_non_authoritative_purpose(
        self,
    ) -> None:
        project = self.make_project()
        self.make_pdf(project, "Diagnostic source evidence.")
        out = project / "08_correction_workbench"
        plan_rows, _options = sw.build_semantic_contact_sheet_plan_rows(
            project,
            out,
            [self.make_c2_1c_a1_render_row(
                "diagnostic-context",
                request_id="req-diagnostic-context",
                diagnostic=True,
                why_short="Inspect source identity because the local match is uncertain.",
                review_case="diagnostic_investigation",
            )],
        )
        rows = sw.build_review_case_comparison_context_rows(
            project,
            project,
            plan_rows,
            [{
                "request_id": "req-diagnostic-context",
                "issue_id": "issue-diagnostic",
                "matches": [{
                    "source_pdf_page": 1,
                    "pdf_doc_page_index": 0,
                    "markdown_text": "Converted diagnostic context.",
                }],
            }],
            [{"request_id": "req-diagnostic-context", "issue_id": "issue-diagnostic"}],
            [{"issue_id": "issue-diagnostic", "symptom": "Investigate uncertain source identity."}],
        )
        row = rows[0]
        self.assertEqual(
            row["readiness"]["comparison_status"],
            "diagnostic_context_only",
        )
        self.assertFalse(row["readiness"]["comparison_ready"])
        self.assertEqual(
            row["diagnostic"]["diagnostic_explanation_status"],
            "available",
        )
        self.assertIn(
            "context_only_not_patch_candidate",
            row["diagnostic"]["diagnostic_blocker"],
        )
        self.assertIn(
            "diagnostic_only_not_review_authoritative",
            row["readiness"]["comparison_blockers"],
        )

    def test_c2_1c_a3_generic_diagnostic_reason_alone_is_insufficient(
        self,
    ) -> None:
        diagnostic = sw._comparison_diagnostic_context({
            "diagnostic_only": True,
            "diagnostic_reason": "same evidence",
            "patch_candidate_allowed": True,
            "global_render_duplicate_count": 1,
            "tile_member_count": 1,
            "review_prompt": "",
        })
        self.assertEqual(
            diagnostic["diagnostic_explanation_status"],
            "missing",
        )

    def test_c2_1c_a3_duplicate_tile_preserves_all_member_provenance(
        self,
    ) -> None:
        project = self.make_project()
        self.make_pdf(project, "Duplicate source evidence.")
        out = project / "08_correction_workbench"
        render_rows = [
            self.make_c2_1c_a1_render_row(
                "duplicate-member-a",
                request_id="req-duplicate-provenance",
                duplicate_count=2,
                layer="matched_line",
                renderer_role="tight_evidence_crop",
                why_short="Focus member.",
            ),
            self.make_c2_1c_a1_render_row(
                "duplicate-member-b",
                request_id="req-duplicate-provenance",
                duplicate_count=2,
                layer="containing_block",
                renderer_role="reading_context_crop",
                why_short="Context member.",
            ),
        ]
        plan_rows, _options = sw.build_semantic_contact_sheet_plan_rows(
            project,
            out,
            render_rows,
        )
        self.assertEqual(len(plan_rows), 1)
        rows = sw.build_review_case_comparison_context_rows(
            project,
            project,
            plan_rows,
            [{
                "request_id": "req-duplicate-provenance",
                "issue_id": "issue-duplicate",
                "matches": [{
                    "source_pdf_page": 1,
                    "pdf_doc_page_index": 0,
                    "markdown_text": "Converted duplicate context.",
                }],
            }],
            [{"request_id": "req-duplicate-provenance", "issue_id": "issue-duplicate"}],
            [{"issue_id": "issue-duplicate", "symptom": "Review duplicate evidence."}],
        )
        provenance = rows[0]["member_provenance"]
        self.assertEqual(
            set(provenance["member_render_artifact_ids"]),
            {"duplicate-member-a", "duplicate-member-b"},
        )
        self.assertEqual(len(provenance["member_review_contexts"]), 2)

    def test_c2_1c_a3_export_includes_context_counts_and_preserves_plan_hash(
        self,
    ) -> None:
        project = self.make_project()
        self.make_pdf(project, "Comparison source evidence.")
        out = project / "08_correction_workbench"
        request_id = "req-c2-1c-a3-export"
        packet = out / "evidence_packets" / request_id
        packet.mkdir(parents=True, exist_ok=True)
        (packet / "metadata.json").write_text("{}", encoding="utf-8")
        converted_path = (
            project
            / "04_normalized_mineru"
            / "004__ch03__p0046-p0071__pristine"
            / "004__ch03__p0046-p0071__pristine.md"
        )
        converted_text = converted_path.read_text(encoding="utf-8")
        snippet = "For every arc (??, ??) there also exists (??, ??)."
        start = converted_text.index(snippet)
        end = start + len(snippet)
        sw.write_jsonl(out / "locator_requests.jsonl", [{
            "request_id": request_id,
            "issue_id": "issue-export-a3",
            "source_text": snippet,
            "md_path": sw.rel_to_project(project, converted_path),
            "md_start": start,
            "md_end": end,
        }])
        sw.write_jsonl(out / "issues.jsonl", [{
            "issue_id": "issue-export-a3",
            "symptom": "Unknown OCR token.",
            "suspected_difference": "The converted ?? token may differ from the source.",
            "target_token_or_range": "??",
            "md_path": sw.rel_to_project(project, converted_path),
            "md_start": start,
            "md_end": end,
            "markdown_text": snippet,
        }])
        sw.write_jsonl(out / "locator_results.jsonl", [{
            "request_id": request_id,
            "issue_id": "issue-export-a3",
            "family_id": "family",
            "matches": [{
                "source_pdf_page": 1,
                "pdf_doc_page_index": 0,
                "markdown_text": snippet,
                "md_path": sw.rel_to_project(project, converted_path),
                "md_start": start,
                "md_end": end,
            }],
        }])
        render_root = out / "semantic_render"
        sw.write_jsonl(
            render_root / "semantic_render_manifest.jsonl",
            [self.make_c2_1c_a1_render_row(
                "export-a3",
                request_id=request_id,
                why_short="Compare converted token against source.",
            )],
        )
        sw.write_semantic_contact_sheet_plan_outputs(project, out)
        plan_path = (
            out
            / "semantic_contact_sheet"
            / "semantic_contact_sheet_plan.jsonl"
        )
        before = sw._comparison_file_sha256(plan_path)

        self.run_cli(
            "export-ocr-review-package",
            "--project",
            str(project),
            "--request-ids",
            request_id,
        )

        after = sw._comparison_file_sha256(plan_path)
        self.assertEqual(before, after)
        package = out / "ocr_review_package.zip"
        with zipfile.ZipFile(package) as zf:
            names = set(zf.namelist())
            context_rows = [
                json.loads(line)
                for line in zf.read(
                    "review_case_comparison_context.jsonl"
                ).decode("utf-8").splitlines()
                if line.strip()
            ]
            manifest = json.loads(
                zf.read("ocr_review_package_manifest.json").decode("utf-8")
            )
        self.assertIn("review_case_comparison_context.jsonl", names)
        self.assertIn("review_case_comparison_context.csv", names)
        self.assertIn("review_case_comparison_context_report.md", names)
        self.assertIn("review_case_comparison_index.csv", names)
        self.assertIn("review_case_comparison_review.md", names)
        self.assertIn("review_case_comparison_review.html", names)
        self.assertIn("source.pdf", names)
        self.assertIn(sw.rel_to_project(project, converted_path), names)
        self.assertEqual(len(context_rows), 1)
        self.assertEqual(
            context_rows[0]["readiness"]["comparison_status"],
            "comparison_ready",
        )
        self.assertEqual(
            manifest["review_case_comparison_context_row_count"],
            1,
        )
        self.assertEqual(
            manifest["review_case_comparison_ready_count"],
            1,
        )
        self.assertEqual(
            manifest["review_case_comparison_review_surface_row_count"],
            1,
        )
        self.assertEqual(
            manifest["review_case_comparison_review_surface_role"],
            "derived_presentation_not_authority",
        )
        self.assertGreaterEqual(
            manifest["review_case_comparison_artifact_file_count"],
            2,
        )
        self.assertEqual(
            manifest["review_case_comparison_package_status"],
            "ready",
        )
        self.assertTrue(
            manifest["review_case_comparison_source_plan_unchanged"]
        )

        provisional_package = out / "ocr_review_package_provisional.zip"
        self.run_cli(
            "export-ocr-review-package",
            "--project",
            str(project),
            "--request-ids",
            request_id,
            "--comparison-provisional-fixture",
            "--output",
            str(provisional_package),
        )
        with zipfile.ZipFile(provisional_package) as zf:
            provisional_rows = [
                json.loads(line)
                for line in zf.read(
                    "review_case_comparison_context.jsonl"
                ).decode("utf-8").splitlines()
                if line.strip()
            ]
            provisional_manifest = json.loads(
                zf.read("ocr_review_package_manifest.json").decode("utf-8")
            )
        self.assertEqual(
            provisional_rows[0]["readiness"]["comparison_status"],
            "provisional_fixture_only",
        )
        self.assertFalse(
            provisional_rows[0]["readiness"]["comparison_ready"]
        )
        self.assertTrue(
            provisional_rows[0]["readiness"]["comparison_evidence_complete"]
        )
        self.assertEqual(
            provisional_manifest["review_case_comparison_package_status"],
            "provisional_fixture_only",
        )
        self.assertEqual(
            provisional_rows[0]["evidence_maturity"]["value"],
            "provisional_fixture",
        )

        deterministic_package = out / "ocr_review_package_deterministic.zip"
        self.run_cli(
            "export-ocr-review-package",
            "--project",
            str(project),
            "--request-ids",
            request_id,
            "--comparison-deterministic-gate4-fixture",
            "--output",
            str(deterministic_package),
        )
        with zipfile.ZipFile(deterministic_package) as zf:
            deterministic_rows = [
                json.loads(line)
                for line in zf.read(
                    "review_case_comparison_context.jsonl"
                ).decode("utf-8").splitlines()
                if line.strip()
            ]
            deterministic_manifest = json.loads(
                zf.read("ocr_review_package_manifest.json").decode("utf-8")
            )
            deterministic_html = zf.read(
                "review_case_comparison_review.html"
            ).decode("utf-8")
        self.assertTrue(
            deterministic_rows[0]["readiness"]["comparison_ready"]
        )
        self.assertEqual(
            deterministic_rows[0]["evidence_maturity"]["value"],
            "deterministic_gate4_fixture",
        )
        self.assertEqual(
            deterministic_manifest[
                "review_case_comparison_evidence_maturity_counts"
            ],
            {"deterministic_gate4_fixture": 1},
        )
        self.assertEqual(
            deterministic_manifest[
                "review_case_comparison_noncanonical_qualification_count"
            ],
            1,
        )
        self.assertIn(
            "Deterministic Gate 4 fixture",
            deterministic_html,
        )

    def test_c2_1c_a3_writer_generates_authority_projection_report_and_hash_check(
        self,
    ) -> None:
        project = self.make_project()
        self.make_pdf(project, "Writer source evidence.")
        converted_path = project / "converted_writer.md"
        converted_path.write_text(
            "Converted writer context.\n",
            encoding="utf-8",
        )
        out = project / "08_correction_workbench"
        request_id = "req-c2-1c-a3-writer"
        sw.write_jsonl(out / "locator_results.jsonl", [{
            "request_id": request_id,
            "issue_id": "issue-writer",
            "matches": [{
                "source_pdf_page": 1,
                "pdf_doc_page_index": 0,
                "md_path": sw.rel_to_project(project, converted_path),
                "converted_start_line": 1,
                "converted_end_line": 1,
            }],
        }])
        sw.write_jsonl(out / "locator_requests.jsonl", [{
            "request_id": request_id,
            "issue_id": "issue-writer",
        }])
        sw.write_jsonl(out / "issues.jsonl", [{
            "issue_id": "issue-writer",
            "symptom": "Writer comparison issue.",
        }])
        render_root = out / "semantic_render"
        sw.write_jsonl(
            render_root / "semantic_render_manifest.jsonl",
            [self.make_c2_1c_a1_render_row(
                "writer-a3",
                request_id=request_id,
            )],
        )
        sw.write_semantic_contact_sheet_plan_outputs(project, out)
        plan_path = (
            out
            / "semantic_contact_sheet"
            / "semantic_contact_sheet_plan.jsonl"
        )
        before = sw._comparison_file_sha256(plan_path)
        outputs = sw.write_review_case_comparison_context_outputs(
            project,
            out,
            out,
        )
        after = sw._comparison_file_sha256(plan_path)

        self.assertEqual(before, after)
        self.assertTrue(outputs["plan_unchanged"])
        self.assertEqual(outputs["row_count"], 1)
        self.assertEqual(outputs["comparison_ready_count"], 1)
        self.assertEqual(outputs["review_surface_row_count"], 1)
        self.assertIn(
            "review_case_comparison_review_html",
            outputs["paths"],
        )
        for path in outputs["paths"].values():
            self.assertTrue(path.exists())


    def test_c2_1c_a4_provisional_fixture_never_becomes_production_ready(
        self,
    ) -> None:
        project = self.make_project()
        self.make_pdf(project, "Source says efficient.")
        converted_path = project / "raw_full.md"
        converted_path.write_text(
            "Converted says eficient.\n",
            encoding="utf-8",
        )
        out = project / "08_correction_workbench"
        request_id = "req-a4-provisional"
        plan_rows, _options = sw.build_semantic_contact_sheet_plan_rows(
            project,
            out,
            [self.make_c2_1c_a1_render_row(
                "a4-provisional",
                request_id=request_id,
            )],
        )
        rows = sw.build_review_case_comparison_context_rows(
            project,
            out,
            plan_rows,
            [{
                "request_id": request_id,
                "issue_id": "issue-a4-provisional",
                "matches": [{
                    "source_pdf_page": 1,
                    "pdf_doc_page_index": 0,
                    "md_path": sw.rel_to_project(project, converted_path),
                    "converted_start_line": 1,
                    "converted_end_line": 1,
                }],
            }],
            [{"request_id": request_id, "issue_id": "issue-a4-provisional"}],
            [{
                "issue_id": "issue-a4-provisional",
                "issue_statement": "Compare source and converted spelling.",
                "suspected_difference": "efficient versus eficient",
            }],
            provisional_fixture=True,
        )
        row = rows[0]
        self.assertEqual(
            row["readiness"]["comparison_status"],
            "provisional_fixture_only",
        )
        self.assertTrue(
            row["readiness"]["comparison_evidence_complete"]
        )
        self.assertFalse(row["readiness"]["comparison_ready"])
        self.assertIn(
            "provisional_fixture_not_production_authority",
            row["readiness"]["comparison_blockers"],
        )

    def test_c2_1c_a4_out_of_bounds_converted_line_range_blocks_readiness(
        self,
    ) -> None:
        project = self.make_project()
        self.make_pdf(project, "Source evidence.")
        converted_path = project / "converted_bounds.md"
        converted_path.write_text("Only one line.\n", encoding="utf-8")
        out = project / "08_correction_workbench"
        request_id = "req-a4-invalid-line"
        plan_rows, _options = sw.build_semantic_contact_sheet_plan_rows(
            project,
            out,
            [self.make_c2_1c_a1_render_row(
                "a4-invalid-line",
                request_id=request_id,
            )],
        )
        rows = sw.build_review_case_comparison_context_rows(
            project,
            out,
            plan_rows,
            [{
                "request_id": request_id,
                "issue_id": "issue-a4-invalid-line",
                "matches": [{
                    "source_pdf_page": 1,
                    "pdf_doc_page_index": 0,
                    "md_path": sw.rel_to_project(project, converted_path),
                    "converted_start_line": 9,
                    "converted_end_line": 9,
                }],
            }],
            [{"request_id": request_id, "issue_id": "issue-a4-invalid-line"}],
            [{
                "issue_id": "issue-a4-invalid-line",
                "issue_statement": "Inspect converted output.",
            }],
        )
        row = rows[0]
        self.assertEqual(
            row["converted"]["converted_resolution_status"],
            "invalid_line_range",
        )
        self.assertEqual(
            row["readiness"]["comparison_status"],
            "missing_converted_output",
        )
        self.assertIn(
            "invalid_line_range",
            row["readiness"]["comparison_blockers"],
        )

    def test_c2_1c_a4_review_surface_aligns_existing_crop_and_converted_context(
        self,
    ) -> None:
        project = self.make_project()
        self.make_pdf(project, "Source says efficient.")
        converted_path = project / "converted_surface.md"
        converted_path.write_text(
            "The approach is eficient.\n",
            encoding="utf-8",
        )
        out = project / "08_correction_workbench"
        request_id = "req-a4-surface"
        artifact_id = "a4-surface"
        crop_path = out / "semantic_render" / "crops" / f"{artifact_id}.png"
        crop_path.parent.mkdir(parents=True, exist_ok=True)
        if sw.Image is not None:
            sw.Image.new("RGB", (320, 80), "white").save(crop_path)
        else:
            crop_path.write_bytes(b"existing-source-crop")
        plan_rows, _options = sw.build_semantic_contact_sheet_plan_rows(
            project,
            out,
            [self.make_c2_1c_a1_render_row(
                artifact_id,
                request_id=request_id,
            )],
        )
        rows = sw.build_review_case_comparison_context_rows(
            project,
            out,
            plan_rows,
            [{
                "request_id": request_id,
                "issue_id": "issue-a4-surface",
                "matches": [{
                    "source_pdf_page": 1,
                    "pdf_doc_page_index": 0,
                    "md_path": sw.rel_to_project(project, converted_path),
                    "converted_start_line": 1,
                    "converted_end_line": 1,
                }],
            }],
            [{"request_id": request_id, "issue_id": "issue-a4-surface"}],
            [{
                "issue_id": "issue-a4-surface",
                "issue_statement": "Compare the source and converted word.",
                "suspected_difference": "efficient versus eficient",
                "target_token_or_range": "eficient",
                "diagnostic_hypothesis": "possible_ligature_decomposition_loss",
            }],
        )
        row = rows[0]
        self.assertTrue(row["source"]["source_crop_available"])
        markdown = sw.build_review_case_comparison_review_markdown(
            rows,
            project,
            out,
        )
        html_text = sw.build_review_case_comparison_review_html(
            rows,
            project,
            out,
        )
        self.assertIn("The approach is eficient.", markdown)
        self.assertIn("Prepared source evidence", markdown)
        self.assertIn("Review evidence only — not patch authority", markdown)
        self.assertIn("<img", html_text)
        self.assertIn("possible_ligature_decomposition_loss", html_text)
        self.assertEqual(row["authority"]["correction_authority"], "none")
        self.assertEqual(row["authority"]["patch_authority"], "none")

    def test_c2_1c_a4_review_projection_cannot_grant_authority(
        self,
    ) -> None:
        project = self.make_project()
        self.make_pdf(project, "Authority source.")
        converted_path = project / "converted_authority.md"
        converted_path.write_text("Converted evidence.\n", encoding="utf-8")
        out = project / "08_correction_workbench"
        request_id = "req-a4-authority"
        plan_rows, _options = sw.build_semantic_contact_sheet_plan_rows(
            project,
            out,
            [self.make_c2_1c_a1_render_row(
                "a4-authority",
                request_id=request_id,
            )],
        )
        rows = sw.build_review_case_comparison_context_rows(
            project,
            out,
            plan_rows,
            [{
                "request_id": request_id,
                "issue_id": "issue-a4-authority",
                "matches": [{
                    "source_pdf_page": 1,
                    "pdf_doc_page_index": 0,
                    "md_path": sw.rel_to_project(project, converted_path),
                    "converted_start_line": 1,
                    "converted_end_line": 1,
                }],
            }],
            [{"request_id": request_id, "issue_id": "issue-a4-authority"}],
            [{
                "issue_id": "issue-a4-authority",
                "issue_statement": "Review the evidence.",
                "diagnostic_hypothesis": "possible_ligature_decomposition_loss",
            }],
        )
        forged = json.loads(json.dumps(rows[0]))
        forged["authority"]["patch_authority"] = "approved"
        with self.assertRaises(ValueError):
            sw.validate_review_case_comparison_context_row(forged)
        self.assertEqual(rows[0]["authority"]["patch_authority"], "none")
        self.assertEqual(
            rows[0]["issue"]["diagnostic_hypothesis"],
            "possible_ligature_decomposition_loss",
        )


    def _make_c2_1c_a5_comparison_rows(
        self,
        *,
        evidence_maturity_value: str = "deterministic_gate4_fixture",
        provisional_fixture: bool = False,
        converted_start_line: int = 1,
        converted_end_line: int = 1,
    ) -> tuple[Path, Path, list[dict[str, object]]]:
        project = self.make_project()
        self.make_pdf(project, "Source says efficient.")
        converted_path = project / "converted_a5.md"
        converted_path.write_text(
            "The approach is eficient.\nSecond line.\n",
            encoding="utf-8",
        )
        out = project / "08_correction_workbench"
        request_id = "req-a5-fixture"
        artifact_id = "a5-fixture"
        crop_path = out / "semantic_render" / "crops" / f"{artifact_id}.png"
        crop_path.parent.mkdir(parents=True, exist_ok=True)
        if sw.Image is not None:
            sw.Image.new("RGB", (320, 80), "white").save(crop_path)
        else:
            crop_path.write_bytes(b"prepared-source-crop")
        plan_rows, _options = sw.build_semantic_contact_sheet_plan_rows(
            project,
            out,
            [self.make_c2_1c_a1_render_row(
                artifact_id,
                request_id=request_id,
            )],
        )
        rows = sw.build_review_case_comparison_context_rows(
            project,
            out,
            plan_rows,
            [{
                "request_id": request_id,
                "issue_id": "issue-a5-fixture",
                "matches": [{
                    "source_pdf_page": 1,
                    "pdf_doc_page_index": 0,
                    "md_path": sw.rel_to_project(project, converted_path),
                    "converted_start_line": converted_start_line,
                    "converted_end_line": converted_end_line,
                }],
            }],
            [{"request_id": request_id, "issue_id": "issue-a5-fixture"}],
            [{
                "issue_id": "issue-a5-fixture",
                "issue_statement": "Compare the source and converted word.",
                "suspected_difference": "efficient versus eficient",
                "target_token_or_range": "eficient",
            }],
            provisional_fixture=provisional_fixture,
            evidence_maturity_value=evidence_maturity_value,
        )
        return project, out, rows

    def test_c2_1c_a5_fixture_banner_visible_in_html(self) -> None:
        project, out, rows = self._make_c2_1c_a5_comparison_rows()
        html_text = sw.build_review_case_comparison_review_html(
            rows,
            project,
            out,
        )
        maturity = rows[0]["evidence_maturity"]
        self.assertEqual(
            maturity["value"],
            "deterministic_gate4_fixture",
        )
        self.assertFalse(maturity["canonical_book_project_acceptance"])
        self.assertFalse(maturity["disableable"])
        self.assertIn("Evidence qualification", html_text)
        self.assertIn(
            "Deterministic Gate 4 fixture",
            html_text,
        )
        self.assertIn(
            "not canonical book-project acceptance evidence",
            html_text,
        )

    def test_c2_1c_a5_fixture_banner_visible_in_markdown_and_report(
        self,
    ) -> None:
        project, out, rows = self._make_c2_1c_a5_comparison_rows()
        markdown = sw.build_review_case_comparison_review_markdown(
            rows,
            project,
            out,
        )
        report = sw.build_review_case_comparison_context_report(rows)
        self.assertIn("**Evidence qualification:**", markdown)
        self.assertIn("Deterministic Gate 4 fixture", markdown)
        self.assertIn("## Evidence maturity", report)
        self.assertIn("`deterministic_gate4_fixture`: 1", report)

    def test_c2_1c_a5_display_settings_cannot_hide_fixture_banner(
        self,
    ) -> None:
        project, out, rows = self._make_c2_1c_a5_comparison_rows()
        rows[0]["display_settings"] = {
            "show_evidence_maturity": False,
            "evidence_maturity_label": "Production accepted",
        }
        html_text = sw.build_review_case_comparison_review_html(
            rows,
            project,
            out,
        )
        markdown = sw.build_review_case_comparison_review_markdown(
            rows,
            project,
            out,
        )
        self.assertIn("Deterministic Gate 4 fixture", html_text)
        self.assertIn("Deterministic Gate 4 fixture", markdown)
        self.assertNotIn("Production accepted", html_text)
        self.assertNotIn("Production accepted", markdown)

    def test_c2_1c_a5_fixture_metadata_does_not_change_readiness_or_authority(
        self,
    ) -> None:
        _project, _out, rows = self._make_c2_1c_a5_comparison_rows()
        row = rows[0]
        self.assertTrue(row["readiness"]["comparison_ready"])
        self.assertEqual(
            row["readiness"]["comparison_status"],
            "comparison_ready",
        )
        self.assertEqual(row["fixture_status"], "production_candidate")
        self.assertEqual(row["authority"]["correction_authority"], "none")
        self.assertEqual(row["authority"]["patch_authority"], "none")

        forged = json.loads(json.dumps(row))
        forged["evidence_maturity"]["label"] = "Canonical production accepted"
        with self.assertRaises(ValueError):
            sw.validate_review_case_comparison_context_row(forged)

        forged = json.loads(json.dumps(row))
        forged["evidence_maturity"]["disableable"] = True
        with self.assertRaises(ValueError):
            sw.validate_review_case_comparison_context_row(forged)

        forged = json.loads(json.dumps(row))
        forged["evidence_maturity"][
            "canonical_book_project_acceptance"
        ] = True
        with self.assertRaises(ValueError):
            sw.validate_review_case_comparison_context_row(forged)

    def test_c2_1c_a5_machine_readable_maturity_is_in_projections(
        self,
    ) -> None:
        _project, _out, rows = self._make_c2_1c_a5_comparison_rows()
        full_row = sw.review_case_comparison_context_csv_rows(rows)[0]
        index_row = sw.review_case_comparison_index_rows(rows)[0]
        for projected in (full_row, index_row):
            self.assertEqual(
                projected["evidence_maturity_value"],
                "deterministic_gate4_fixture",
            )
            self.assertIn(
                "validates reviewer movement only",
                projected["evidence_maturity_label"],
            )
            self.assertFalse(
                projected["canonical_book_project_acceptance"]
            )
            self.assertFalse(projected["evidence_maturity_disableable"])

    def test_c2_1c_a5_one_line_range_label_uses_singular(self) -> None:
        project, out, rows = self._make_c2_1c_a5_comparison_rows(
            converted_start_line=1,
            converted_end_line=1,
        )
        self.assertEqual(
            sw._comparison_line_range_label(rows[0]["converted"]),
            "Line 1",
        )
        markdown = sw.build_review_case_comparison_review_markdown(
            rows,
            project,
            out,
        )
        html_text = sw.build_review_case_comparison_review_html(
            rows,
            project,
            out,
        )
        self.assertIn("- Line 1", markdown)
        self.assertIn("<p>Line 1</p>", html_text)
        self.assertNotIn("Lines 1–1", markdown)
        self.assertNotIn("Lines 1–1", html_text)

    def test_c2_1c_a5_multiline_range_label_remains_plural(self) -> None:
        project, out, rows = self._make_c2_1c_a5_comparison_rows(
            converted_start_line=1,
            converted_end_line=2,
        )
        self.assertEqual(
            sw._comparison_line_range_label(rows[0]["converted"]),
            "Lines 1–2",
        )
        html_text = sw.build_review_case_comparison_review_html(
            rows,
            project,
            out,
        )
        self.assertIn("<p>Lines 1–2</p>", html_text)



    def _make_c2_1c_a6_gate1_fixture_outputs(
        self,
    ) -> tuple[Path, Path, dict[str, object]]:
        project = Path(
            tempfile.mkdtemp(prefix="section4_c2_1c_a6_fixture_")
        )
        out = project / "08_correction_workbench"
        outputs = sw.write_review_panel_fixture_outputs(
            project,
            out,
            fresh=True,
        )
        return project, out, outputs

    def test_c2_1c_a6_builds_four_deterministic_fixture_plans(
        self,
    ) -> None:
        project, _out, outputs = (
            self._make_c2_1c_a6_gate1_fixture_outputs()
        )
        plan_path = Path(outputs["review_panel_plan_path"])
        plan_rows = sw.read_jsonl(plan_path)
        self.assertEqual(len(plan_rows), 4)
        self.assertEqual(
            {row["semantic_family"] for row in plan_rows},
            {
                "body_text",
                "inline_math_high_attention",
                "table_structured",
                "diagnostic_page_context",
            },
        )
        for row in plan_rows:
            consumed = row["consumed_comparison_authority"]
            maturity = consumed["evidence_maturity"]
            self.assertEqual(
                maturity["value"],
                "deterministic_gate1_fixture",
            )
            self.assertFalse(
                maturity["canonical_book_project_acceptance"]
            )
            self.assertFalse(maturity["disableable"])
            self.assertEqual(
                row["authority"]["patch_authority"],
                "none",
            )
            self.assertFalse(
                row["renderer_routing"][
                    "production_html_renderer"
                ]
            )
        manifest = json.loads(
            Path(outputs["manifest_path"]).read_text(
                encoding="utf-8"
            )
        )
        self.assertFalse(manifest["raw_visual_asset_path_bypass"])
        self.assertFalse(manifest["production_renderer_implemented"])
        self.assertEqual(manifest["candidate_visible_control_count"], 5)
        self.assertTrue(Path(outputs["zip_path"]).exists())
        self.assertTrue(
            (project / "fixture_evidence" / "RP-FX-003" / "source.pdf").exists()
        )

    def test_c2_1c_a6_input_dock_is_read_only_and_preflighted(
        self,
    ) -> None:
        project, _out, outputs = (
            self._make_c2_1c_a6_gate1_fixture_outputs()
        )
        dock_path = Path(outputs["dock_path"])
        before = sw._review_panel_file_sha256(dock_path)
        dock = json.loads(dock_path.read_text(encoding="utf-8"))
        result = sw.validate_section4_input_dock(project, dock)
        after = sw._review_panel_file_sha256(dock_path)
        self.assertEqual(result["status"], "ready")
        self.assertEqual(result["unit_count"], 4)
        self.assertEqual(before, after)

        forged = json.loads(json.dumps(dock))
        forged["evidence_units"][0]["source_pdf"]["sha256"] = "forged"
        forged["evidence_units"][0]["readiness"] = {
            "status": "blocked",
            "blockers": ["source_pdf_hash_mismatch"],
            "warnings": [],
        }
        forged["readiness"] = {
            "status": "blocked",
            "blockers": ["source_pdf_hash_mismatch"],
            "warnings": [],
        }
        with self.assertRaises(ValueError):
            sw.validate_section4_input_dock(project, forged)

    def test_c2_1c_a6_plan_copies_authority_and_rejects_forgery(
        self,
    ) -> None:
        _project, _out, outputs = (
            self._make_c2_1c_a6_gate1_fixture_outputs()
        )
        render_rows = sw.read_jsonl(
            Path(outputs["render_manifest_path"])
        )
        comparison_rows = sw.read_jsonl(
            Path(outputs["comparison_context_path"])
        )
        plan_rows = sw.read_jsonl(
            Path(outputs["review_panel_plan_path"])
        )
        sw.validate_review_panel_plan_rows(
            plan_rows,
            render_rows,
            comparison_rows,
        )

        forged = json.loads(json.dumps(plan_rows[0]))
        forged["consumed_comparison_authority"][
            "comparison_ready"
        ] = False
        with self.assertRaises(ValueError):
            sw.validate_review_panel_plan_rows(
                [forged],
                render_rows,
                comparison_rows,
            )

        forged = json.loads(json.dumps(plan_rows[0]))
        forged["authority"]["patch_authority"] = "approved"
        with self.assertRaises(ValueError):
            sw.validate_review_panel_plan_rows(
                [forged],
                render_rows,
                comparison_rows,
            )

    def test_c2_1c_a6_raw_visual_asset_path_is_blocked(
        self,
    ) -> None:
        _project, _out, outputs = (
            self._make_c2_1c_a6_gate1_fixture_outputs()
        )
        render_rows = sw.read_jsonl(
            Path(outputs["render_manifest_path"])
        )
        comparison_rows = sw.read_jsonl(
            Path(outputs["comparison_context_path"])
        )
        plan_rows = sw.read_jsonl(
            Path(outputs["review_panel_plan_path"])
        )
        forged = json.loads(json.dumps(plan_rows[0]))
        forged["selected_views"][0][
            "artifact_class"
        ] = "raw_mineru_asset"
        forged["selected_views"][0][
            "preview_path"
        ] = "../../raw-assets/table.png"
        with self.assertRaisesRegex(ValueError, "raw visual assets"):
            sw.validate_review_panel_plan_rows(
                [forged],
                render_rows,
                comparison_rows,
            )

    def test_c2_1c_a6_presentation_controls_cannot_hide_authority(
        self,
    ) -> None:
        self.assertEqual(
            len(sw.REVIEW_PANEL_PRESENTATION_DEFAULTS),
            5,
        )
        unsafe = [
            {"evidence_maturity": "production accepted"},
            {"correction_boundary": "hidden"},
            {"patch_authority": "approved"},
            {"source_identity": "other-book"},
            {"comparison_ready": True},
        ]
        for settings in unsafe:
            with self.subTest(settings=settings):
                with self.assertRaises(ValueError):
                    sw.review_panel_presentation_settings(settings)

    def test_c2_1c_a6_context_selection_requires_actual_context_layer(
        self,
    ) -> None:
        project, _out, outputs = (
            self._make_c2_1c_a6_gate1_fixture_outputs()
        )
        dock = json.loads(
            Path(outputs["dock_path"]).read_text(encoding="utf-8")
        )
        render_rows = sw.read_jsonl(
            Path(outputs["render_manifest_path"])
        )
        comparison_rows = sw.read_jsonl(
            Path(outputs["comparison_context_path"])
        )
        plan_rows = sw.read_jsonl(
            Path(outputs["review_panel_plan_path"])
        )
        body_plan = next(
            row
            for row in plan_rows
            if row["semantic_family"] == "body_text"
        )
        primary_id = next(
            view["render_artifact_id"]
            for view in body_plan["selected_views"]
            if view["view_role"] == "primary"
        )
        spec = {
            "case_id": body_plan["case_id"],
            "evidence_unit_id": body_plan["evidence_unit_id"],
            "semantic_family": "body_text",
            "selected_views": [
                {
                    "view_role": "primary",
                    "render_artifact_id": primary_id,
                },
                {
                    "view_role": "ordinary_context",
                    "render_artifact_id": primary_id,
                },
            ],
        }
        with self.assertRaisesRegex(
            ValueError,
            "does not match semantic recipe",
        ):
            sw.build_review_panel_plan_rows(
                dock,
                render_rows,
                comparison_rows,
                [spec],
                input_dock_sha256=sw._review_panel_file_sha256(
                    Path(outputs["dock_path"])
                ),
                semantic_render_manifest_sha256=(
                    sw._review_panel_file_sha256(
                        Path(outputs["render_manifest_path"])
                    )
                ),
                comparison_context_sha256=(
                    sw._review_panel_file_sha256(
                        Path(outputs["comparison_context_path"])
                    )
                ),
            )

    def test_c2_1c_a6_planning_does_not_mutate_source_authorities(
        self,
    ) -> None:
        _project, _out, outputs = (
            self._make_c2_1c_a6_gate1_fixture_outputs()
        )
        manifest = json.loads(
            Path(outputs["manifest_path"]).read_text(
                encoding="utf-8"
            )
        )
        self.assertTrue(outputs["authority_hashes_unchanged"])
        self.assertEqual(
            manifest["authority_hashes"]["input_dock_sha256"],
            sw._review_panel_file_sha256(Path(outputs["dock_path"])),
        )
        self.assertEqual(
            manifest["authority_hashes"][
                "semantic_render_manifest_sha256"
            ],
            sw._review_panel_file_sha256(
                Path(outputs["render_manifest_path"])
            ),
        )
        self.assertEqual(
            manifest["authority_hashes"][
                "comparison_context_sha256"
            ],
            sw._review_panel_file_sha256(
                Path(outputs["comparison_context_path"])
            ),
        )

    def test_c2_1c_a6_fixture_harness_is_derived_not_renderer(
        self,
    ) -> None:
        _project, _out, outputs = (
            self._make_c2_1c_a6_gate1_fixture_outputs()
        )
        html_text = Path(outputs["review_html_path"]).read_text(
            encoding="utf-8"
        )
        markdown = Path(outputs["review_markdown_path"]).read_text(
            encoding="utf-8"
        )
        self.assertIn(
            "Laboratory fixture surface — not the production review-panel renderer",
            html_text,
        )
        self.assertIn(
            "Deterministic Gate 1 fixture",
            html_text,
        )
        self.assertIn(
            "Review evidence only — not patch authority",
            html_text,
        )
        self.assertIn("Candidate reviewer furniture", html_text)
        self.assertIn(
            "This report does not select views",
            markdown,
        )





    def test_c2_1c_a7_table_converted_evidence_contains_header_and_target_row(
        self,
    ) -> None:
        project, _out, outputs = (
            self._make_c2_1c_a6_gate1_fixture_outputs()
        )
        comparison_rows = sw.read_jsonl(
            Path(outputs["comparison_context_path"])
        )
        table_row = next(
            row
            for row in comparison_rows
            if row["request_id"] == "req-rp-fx-003"
        )
        converted = table_row["converted"]
        self.assertEqual(
            converted["converted_evidence_shape"],
            "table_header_plus_target_row",
        )
        self.assertEqual(converted["converted_start_line"], 1)
        self.assertEqual(converted["converted_end_line"], 3)

        converted_path = (
            project / "fixture_evidence" / "RP-FX-003" / "converted.md"
        )
        converted_lines = converted_path.read_text(
            encoding="utf-8"
        ).splitlines()
        expected = "\n".join(converted_lines[:3])
        self.assertEqual(converted["converted_snippet"], expected)
        self.assertIn("| State | t1 | t2 | t3 |", expected)
        self.assertIn("| A | 12 | a | 18 |", expected)

        html_text = Path(outputs["review_html_path"]).read_text(
            encoding="utf-8"
        )
        markdown = Path(outputs["review_markdown_path"]).read_text(
            encoding="utf-8"
        )
        for surface in (html_text, markdown):
            self.assertIn("table_header_plus_target_row", surface)
            self.assertIn("| State | t1 | t2 | t3 |", surface)
            self.assertIn("| A | 12 | a | 18 |", surface)

    def test_c2_1c_a7_table_target_value_is_in_t2_context(
        self,
    ) -> None:
        _project, _out, outputs = (
            self._make_c2_1c_a6_gate1_fixture_outputs()
        )
        comparison_rows = sw.read_jsonl(
            Path(outputs["comparison_context_path"])
        )
        table_row = next(
            row
            for row in comparison_rows
            if row["request_id"] == "req-rp-fx-003"
        )
        snippet = table_row["converted"]["converted_snippet"]
        lines = [
            line for line in snippet.splitlines() if line.strip()
        ]
        header = sw._review_panel_markdown_table_cells(lines[0])
        target = sw._review_panel_markdown_table_cells(lines[2])
        self.assertEqual(header.index("t2"), 2)
        self.assertEqual(target[0], "A")
        self.assertEqual(target[header.index("t2")], "a")

    def test_c2_1c_a7_table_source_recipe_and_recovery_are_unchanged(
        self,
    ) -> None:
        _project, _out, outputs = (
            self._make_c2_1c_a6_gate1_fixture_outputs()
        )
        plan_rows = sw.read_jsonl(
            Path(outputs["review_panel_plan_path"])
        )
        table_plan = next(
            row
            for row in plan_rows
            if row["request_id"] == "req-rp-fx-003"
        )
        selected = {
            view["view_role"]: view
            for view in table_plan["selected_views"]
        }
        self.assertEqual(
            selected["primary"]["source_layer_id"],
            "table_affected_region",
        )
        self.assertEqual(
            selected["ordinary_context"]["source_layer_id"],
            "table_header_context",
        )
        self.assertEqual(
            selected["recovery"]["source_layer_id"],
            "table_full_context",
        )
        self.assertEqual(
            selected["recovery"]["detail_status"],
            "rendered",
        )

    def test_c2_1c_a7_fixture_validation_rejects_header_only_table_snippet(
        self,
    ) -> None:
        project, _out, outputs = (
            self._make_c2_1c_a6_gate1_fixture_outputs()
        )
        comparison_rows = sw.read_jsonl(
            Path(outputs["comparison_context_path"])
        )
        forged = json.loads(json.dumps(comparison_rows))
        table_row = next(
            row
            for row in forged
            if row["request_id"] == "req-rp-fx-003"
        )
        table_row["converted"]["converted_end_line"] = 1
        table_row["converted"]["converted_snippet"] = (
            "| State | t1 | t2 | t3 |"
        )
        definitions = sw._review_panel_fixture_definitions()
        render_rows, case_specs = sw._review_panel_fixture_render_rows(
            project,
            Path(outputs["fixture_root"]),
            definitions,
        )
        self.assertTrue(render_rows)
        with self.assertRaisesRegex(
            ValueError,
            "converted snippet does not match selected Markdown range",
        ):
            sw.validate_review_panel_fixture_converted_evidence(
                project,
                definitions,
                case_specs,
                forged,
            )

    def test_c2_1c_a7_other_fixture_converted_evidence_is_not_regressed(
        self,
    ) -> None:
        _project, _out, outputs = (
            self._make_c2_1c_a6_gate1_fixture_outputs()
        )
        rows = {
            row["request_id"]: row
            for row in sw.read_jsonl(
                Path(outputs["comparison_context_path"])
            )
        }
        self.assertIn(
            "eficient",
            rows["req-rp-fx-001"]["converted"]["converted_snippet"],
        )
        self.assertIn(
            "a_i",
            rows["req-rp-fx-002"]["converted"]["converted_snippet"],
        )
        self.assertIn(
            "capacity α",
            rows["req-rp-fx-004"]["converted"]["converted_snippet"],
        )


    def _make_c2_1c_b0_contract_outputs(
        self,
    ) -> tuple[Path, Path, dict[str, object]]:
        cached = getattr(
            type(self),
            "_c2_1c_b0_contract_cache",
            None,
        )
        if cached is None:
            project = Path(
                tempfile.mkdtemp(
                    prefix="section4_c2_1c_b0_contract_"
                )
            )
            out = project / "08_correction_workbench"
            outputs = (
                sw.write_review_panel_renderer_contract_fixture_outputs(
                    project,
                    out,
                    fresh=True,
                )
            )
            cached = (project, out, outputs)
            setattr(
                type(self),
                "_c2_1c_b0_contract_cache",
                cached,
            )
        return cached

    def test_c2_1c_b0_builds_contract_input_and_nine_scenarios(
        self,
    ) -> None:
        _project, _out, outputs = (
            self._make_c2_1c_b0_contract_outputs()
        )
        renderer_input = json.loads(
            Path(outputs["renderer_input_path"]).read_text(
                encoding="utf-8"
            )
        )
        manifest = json.loads(
            Path(outputs["manifest_path"]).read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(
            renderer_input["schema_version"],
            sw.REVIEW_PANEL_RENDERER_INPUT_SCHEMA_VERSION,
        )
        self.assertEqual(len(renderer_input["panels"]), 4)
        self.assertEqual(manifest["scenario_count"], 9)
        self.assertTrue(manifest["authority_inputs_unchanged"])
        self.assertEqual(
            manifest["authority_hashes_before"],
            manifest["authority_hashes_after"],
        )
        self.assertFalse(manifest["production_renderer_implemented"])
        self.assertFalse(
            manifest["raw_visual_asset_loading_authorized"]
        )
        for panel in renderer_input["panels"]:
            furniture_kinds = {
                item["furniture_kind"]
                for item in panel["panel_furniture"]
            }
            self.assertTrue(
                sw.REVIEW_PANEL_RENDER_REQUIRED_FURNITURE.issubset(
                    furniture_kinds
                )
            )
            self.assertTrue(
                all(
                    item["disableable"] is False
                    for item in panel["panel_furniture"]
                )
            )

    def test_c2_1c_b0_complete_fixture_has_exact_parity(
        self,
    ) -> None:
        _project, _out, outputs = (
            self._make_c2_1c_b0_contract_outputs()
        )
        renderer_input = json.loads(
            Path(outputs["renderer_input_path"]).read_text(
                encoding="utf-8"
            )
        )
        status_path = (
            Path(outputs["contract_root"])
            / "scenarios"
            / "RC-FX-001-complete-parity"
            / "review_panel_render_status.jsonl"
        )
        rows = sw.read_jsonl(status_path)
        result = sw.validate_review_panel_render_status_rows(
            renderer_input,
            rows,
        )
        self.assertEqual(result["overall_status"], "complete")
        self.assertEqual(
            result["panel_count"],
            len(renderer_input["panels"]),
        )
        self.assertEqual(
            result["slot_count"],
            sum(
                len(panel["slots"])
                for panel in renderer_input["panels"]
            ),
        )
        self.assertEqual(
            result["furniture_count"],
            sum(
                len(panel["panel_furniture"])
                for panel in renderer_input["panels"]
            ),
        )

    def test_c2_1c_b0_required_optional_and_furniture_statuses(
        self,
    ) -> None:
        _project, _out, outputs = (
            self._make_c2_1c_b0_contract_outputs()
        )
        manifest = json.loads(
            Path(outputs["manifest_path"]).read_text(
                encoding="utf-8"
            )
        )
        results = {
            row["scenario_id"]: row["actual"]
            for row in manifest["scenario_results"]
        }
        self.assertEqual(
            results["RC-FX-002-missing-required-primary"],
            "blocked",
        )
        self.assertEqual(
            results["RC-FX-003-optional-context-missing"],
            "partial",
        )
        self.assertEqual(
            results["RC-FX-009-missing-required-furniture"],
            "blocked",
        )

    def test_c2_1c_b0_vector_fallback_is_authorized_and_visible(
        self,
    ) -> None:
        _project, _out, outputs = (
            self._make_c2_1c_b0_contract_outputs()
        )
        status_path = (
            Path(outputs["contract_root"])
            / "scenarios"
            / "RC-FX-004-vector-fallback"
            / "review_panel_render_status.jsonl"
        )
        rows = sw.read_jsonl(status_path)
        fallback = next(
            row
            for row in rows
            if row.get("row_type") == "slot"
            and row.get("slot_status") == "fallback_used"
        )
        self.assertEqual(
            fallback["fallback_reason"],
            "vector_insert_failed",
        )
        self.assertTrue(fallback["fallback_artifact_id"])
        self.assertEqual(fallback["actual_format"], "png")

    def test_c2_1c_b0_unplanned_slot_is_rejected(
        self,
    ) -> None:
        _project, _out, outputs = (
            self._make_c2_1c_b0_contract_outputs()
        )
        renderer_input = json.loads(
            Path(outputs["renderer_input_path"]).read_text(
                encoding="utf-8"
            )
        )
        status_path = (
            Path(outputs["contract_root"])
            / "scenarios"
            / "RC-FX-001-complete-parity"
            / "review_panel_render_status.jsonl"
        )
        rows = sw.read_jsonl(status_path)
        panel_id = renderer_input["panels"][0]["panel_id"]
        rows.insert(0, {
            "schema_version": (
                sw.REVIEW_PANEL_RENDER_STATUS_SCHEMA_VERSION
            ),
            "row_type": "slot",
            "renderer_run_id": renderer_input[
                "renderer_request_id"
            ],
            "panel_id": panel_id,
            "slot_id": panel_id + ":unplanned",
            "slot_role": "primary",
            "required": True,
            "planned_artifact_id": "unplanned",
            "authority_record_type": "semantic_render_manifest",
            "authority_record_id": "unplanned",
            "slot_status": "rendered",
            "planned_format": "png",
            "actual_format": "png",
        })
        with self.assertRaisesRegex(
            ValueError,
            "no-extra-slot",
        ):
            sw.validate_review_panel_render_status_rows(
                renderer_input,
                rows,
            )

    def test_c2_1c_b0_input_hash_mismatch_blocks_preflight(
        self,
    ) -> None:
        project, _out, outputs = (
            self._make_c2_1c_b0_contract_outputs()
        )
        renderer_input = json.loads(
            Path(outputs["renderer_input_path"]).read_text(
                encoding="utf-8"
            )
        )
        fixture_root = (
            Path(outputs["contract_root"]).parent
            / "review_panel_gate1_fixtures"
        )
        dock = json.loads(
            (fixture_root / "section4_input_dock.json").read_text(
                encoding="utf-8"
            )
        )
        panel_rows = sw.read_jsonl(
            fixture_root / "review_panel_plan.jsonl"
        )
        comparison_rows = sw.read_jsonl(
            fixture_root / "review_case_comparison_context.jsonl"
        )
        render_rows = sw.read_jsonl(
            fixture_root / "semantic_render_manifest.jsonl"
        )
        forged = json.loads(json.dumps(renderer_input))
        forged["authority_inputs"]["input_dock"]["sha256"] = "forged"
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            sw.validate_review_panel_renderer_input_contract(
                project,
                forged,
                panel_rows,
                comparison_rows,
                render_rows,
                dock,
            )

    def test_c2_1c_b0_package_links_distinguish_blocked_and_failed(
        self,
    ) -> None:
        package_root = Path(
            tempfile.mkdtemp(prefix="section4_b0_links_")
        )
        required_missing = sw.validate_review_panel_package_links(
            package_root,
            [{
                "path": "missing-required.png",
                "required": True,
                "sha256": "",
            }],
        )
        self.assertEqual(required_missing["status"], "blocked")

        optional_missing = sw.validate_review_panel_package_links(
            package_root,
            [{
                "path": "missing-optional.png",
                "required": False,
                "sha256": "",
            }],
        )
        self.assertEqual(optional_missing["status"], "partial")

        escaped = sw.validate_review_panel_package_links(
            package_root,
            [{
                "path": "../escape.png",
                "required": True,
                "sha256": "",
            }],
        )
        self.assertEqual(escaped["status"], "failed")

    def test_c2_1c_b0_status_manifest_cannot_elevate_authority(
        self,
    ) -> None:
        _project, _out, outputs = (
            self._make_c2_1c_b0_contract_outputs()
        )
        renderer_input = json.loads(
            Path(outputs["renderer_input_path"]).read_text(
                encoding="utf-8"
            )
        )
        status_path = (
            Path(outputs["contract_root"])
            / "scenarios"
            / "RC-FX-001-complete-parity"
            / "review_panel_render_status.jsonl"
        )
        rows = sw.read_jsonl(status_path)
        run_row = next(
            row for row in rows
            if row.get("row_type") == "run"
        )
        run_row["patch_authority"] = "approved"
        with self.assertRaisesRegex(
            ValueError,
            "cannot grant or rewrite authority",
        ):
            sw.validate_review_panel_render_status_rows(
                renderer_input,
                rows,
            )

    def test_c2_1c_b0_layout_warning_does_not_reclassify_quality(
        self,
    ) -> None:
        _project, _out, outputs = (
            self._make_c2_1c_b0_contract_outputs()
        )
        renderer_input = json.loads(
            Path(outputs["renderer_input_path"]).read_text(
                encoding="utf-8"
            )
        )
        status_path = (
            Path(outputs["contract_root"])
            / "scenarios"
            / "RC-FX-001-complete-parity"
            / "review_panel_render_status.jsonl"
        )
        rows = sw.read_jsonl(status_path)
        slot_row = next(
            row for row in rows
            if row.get("row_type") == "slot"
        )
        slot_row["layout_deviation_status"] = "warning"
        slot_row["layout_deviation_reasons"] = [
            "minor_rounding"
        ]
        result = sw.validate_review_panel_render_status_rows(
            renderer_input,
            rows,
        )
        self.assertEqual(result["overall_status"], "complete")
        self.assertNotIn(
            "physical_readability_status",
            slot_row,
        )
        self.assertNotIn(
            "raster_adequacy_status",
            slot_row,
        )

        forged = json.loads(json.dumps(rows))
        forged_slot = next(
            row for row in forged
            if row.get("row_type") == "slot"
        )
        forged_slot["physical_readability_status"] = "readable"
        with self.assertRaisesRegex(
            ValueError,
            "cannot grant or rewrite authority",
        ):
            sw.validate_review_panel_render_status_rows(
                renderer_input,
                forged,
            )

    def test_c2_1c_b0_optional_not_applicable_does_not_mark_partial(
        self,
    ) -> None:
        _project, _out, outputs = (
            self._make_c2_1c_b0_contract_outputs()
        )
        renderer_input = json.loads(
            Path(outputs["renderer_input_path"]).read_text(
                encoding="utf-8"
            )
        )
        first_panel = next(
            panel
            for panel in renderer_input["panels"]
            if any(
                slot["slot_role"] == "recovery"
                and not slot["required"]
                for slot in panel["slots"]
            )
        )
        recovery = next(
            slot
            for slot in first_panel["slots"]
            if slot["slot_role"] == "recovery"
            and not slot["required"]
        )
        package_root = Path(
            tempfile.mkdtemp(prefix="section4_b0_not_applicable_")
        )
        rows, _links = sw.build_review_panel_contract_status_rows(
            renderer_input,
            package_root,
            slot_overrides={
                (
                    first_panel["panel_id"],
                    recovery["slot_id"],
                ): {
                    "slot_status": "not_applicable",
                    "actual_format": "",
                    "reason_code": (
                        "output_target_does_not_support_"
                        "interactive_action"
                    ),
                }
            },
        )
        result = sw.validate_review_panel_render_status_rows(
            renderer_input,
            rows,
        )
        self.assertEqual(
            result["panel_statuses"][first_panel["panel_id"]],
            "complete",
        )


    def _make_c2_1c_b1_html_outputs(
        self,
    ) -> tuple[Path, Path, dict[str, object]]:
        cached = getattr(
            type(self),
            "_c2_1c_b1_html_cache",
            None,
        )
        if cached is None:
            project = Path(
                tempfile.mkdtemp(
                    prefix="section4_c2_1c_b1_html_"
                )
            )
            out = project / "08_correction_workbench"
            outputs = sw.write_review_panel_html_prototype_outputs(
                project,
                out,
                fresh=True,
            )
            cached = (project, out, outputs)
            setattr(
                type(self),
                "_c2_1c_b1_html_cache",
                cached,
            )
        return cached

    def _c2_1c_b1_contract_inputs(
        self,
    ) -> tuple[
        Path,
        dict[str, object],
        list[dict[str, object]],
        list[dict[str, object]],
        list[dict[str, object]],
        dict[str, object],
    ]:
        project, _out, outputs = (
            self._make_c2_1c_b1_html_outputs()
        )
        renderer_input = json.loads(
            Path(outputs["renderer_input_path"]).read_text(
                encoding="utf-8"
            )
        )
        fixture_root = Path(outputs["fixture_root"])
        panel_rows = sw.read_jsonl(
            fixture_root / "review_panel_plan.jsonl"
        )
        comparison_rows = sw.read_jsonl(
            fixture_root / "review_case_comparison_context.jsonl"
        )
        render_rows = sw.read_jsonl(
            fixture_root / "semantic_render_manifest.jsonl"
        )
        input_dock = json.loads(
            (fixture_root / "section4_input_dock.json").read_text(
                encoding="utf-8"
            )
        )
        return (
            project,
            renderer_input,
            panel_rows,
            comparison_rows,
            render_rows,
            input_dock,
        )

    def test_c2_1c_b1_html_prototype_is_complete_and_nonproduction(
        self,
    ) -> None:
        _project, _out, outputs = (
            self._make_c2_1c_b1_html_outputs()
        )
        manifest = json.loads(
            Path(outputs["manifest_path"]).read_text(
                encoding="utf-8"
            )
        )
        rows = sw.read_jsonl(Path(outputs["status_path"]))
        run_row = next(
            row for row in rows if row.get("row_type") == "run"
        )
        self.assertEqual(outputs["overall_status"], "complete")
        self.assertEqual(run_row["overall_status"], "complete")
        self.assertTrue(run_row["html_renderer_prototype_implemented"])
        self.assertFalse(run_row["production_renderer_implemented"])
        self.assertTrue(manifest["laboratory_prototype"])
        self.assertFalse(manifest["production_renderer_implemented"])
        self.assertFalse(manifest["final_visual_design_selected"])
        self.assertFalse(
            manifest["raw_visual_asset_loading_authorized"]
        )

    def test_c2_1c_b1_html_renders_only_authorized_slots_and_furniture(
        self,
    ) -> None:
        (
            _project,
            renderer_input,
            _panel_rows,
            _comparison_rows,
            _render_rows,
            _input_dock,
        ) = self._c2_1c_b1_contract_inputs()
        _p, _o, outputs = self._make_c2_1c_b1_html_outputs()
        html_text = Path(outputs["html_path"]).read_text(
            encoding="utf-8"
        )
        result = sw.validate_review_panel_html_authorization(
            renderer_input,
            html_text,
        )
        self.assertEqual(
            result["slot_count"],
            sum(
                len(panel["slots"])
                for panel in renderer_input["panels"]
            ),
        )
        self.assertEqual(
            result["furniture_count"],
            sum(
                len(panel["panel_furniture"])
                for panel in renderer_input["panels"]
            ),
        )
        self.assertEqual(
            html_text.count('class="evidence-card'),
            result["slot_count"],
        )

    def test_c2_1c_b1_html_records_exact_status_parity(
        self,
    ) -> None:
        (
            _project,
            renderer_input,
            _panel_rows,
            _comparison_rows,
            _render_rows,
            _input_dock,
        ) = self._c2_1c_b1_contract_inputs()
        _p, _o, outputs = self._make_c2_1c_b1_html_outputs()
        rows = sw.read_jsonl(Path(outputs["status_path"]))
        result = sw.validate_review_panel_render_status_rows(
            renderer_input,
            rows,
        )
        self.assertEqual(result["panel_count"], 4)
        self.assertEqual(result["slot_count"], 15)
        self.assertEqual(result["furniture_count"], 13)

    def test_c2_1c_b1_html_blocks_missing_required_furniture(
        self,
    ) -> None:
        (
            project,
            renderer_input,
            panel_rows,
            comparison_rows,
            render_rows,
            input_dock,
        ) = self._c2_1c_b1_contract_inputs()
        panel = renderer_input["panels"][0]
        furniture = panel["panel_furniture"][0]
        result = sw.render_review_panel_html_prototype(
            project,
            renderer_input,
            panel_rows,
            comparison_rows,
            render_rows,
            input_dock,
            Path(tempfile.mkdtemp(prefix="section4_b1_furniture_"))
            / "package",
            furniture_outcome_overrides={
                (
                    panel["panel_id"],
                    furniture["furniture_id"],
                ): {
                    "furniture_status": "missing_artifact",
                    "reason_code": "required_furniture_missing",
                }
            },
        )
        self.assertEqual(result["overall_status"], "blocked")

    def test_c2_1c_b1_html_blocks_missing_required_primary(
        self,
    ) -> None:
        (
            project,
            renderer_input,
            panel_rows,
            comparison_rows,
            render_rows,
            input_dock,
        ) = self._c2_1c_b1_contract_inputs()
        panel = renderer_input["panels"][0]
        primary = next(
            slot for slot in panel["slots"]
            if slot["slot_role"] == "primary"
        )
        result = sw.render_review_panel_html_prototype(
            project,
            renderer_input,
            panel_rows,
            comparison_rows,
            render_rows,
            input_dock,
            Path(tempfile.mkdtemp(prefix="section4_b1_primary_"))
            / "package",
            slot_outcome_overrides={
                (
                    panel["panel_id"],
                    primary["slot_id"],
                ): {
                    "slot_status": "missing_artifact",
                    "reason_code": "required_primary_missing",
                }
            },
        )
        self.assertEqual(result["overall_status"], "blocked")

    def test_c2_1c_b1_html_marks_optional_context_missing_partial(
        self,
    ) -> None:
        (
            project,
            renderer_input,
            panel_rows,
            comparison_rows,
            render_rows,
            input_dock,
        ) = self._c2_1c_b1_contract_inputs()
        panel = next(
            item for item in renderer_input["panels"]
            if any(
                slot["slot_role"] == "ordinary_context"
                and not slot["required"]
                for slot in item["slots"]
            )
        )
        context = next(
            slot for slot in panel["slots"]
            if slot["slot_role"] == "ordinary_context"
            and not slot["required"]
        )
        result = sw.render_review_panel_html_prototype(
            project,
            renderer_input,
            panel_rows,
            comparison_rows,
            render_rows,
            input_dock,
            Path(tempfile.mkdtemp(prefix="section4_b1_context_"))
            / "package",
            slot_outcome_overrides={
                (
                    panel["panel_id"],
                    context["slot_id"],
                ): {
                    "slot_status": "missing_artifact",
                    "reason_code": "optional_context_missing",
                }
            },
        )
        self.assertEqual(result["overall_status"], "partial")

    def test_c2_1c_b1_html_records_fallback_without_identity_change(
        self,
    ) -> None:
        _p, _o, outputs = self._make_c2_1c_b1_html_outputs()
        rows = sw.read_jsonl(Path(outputs["status_path"]))
        fallbacks = [
            row for row in rows
            if row.get("row_type") == "slot"
            and row.get("slot_status") == "fallback_used"
        ]
        self.assertTrue(fallbacks)
        for row in fallbacks:
            self.assertTrue(row["planned_artifact_id"])
            self.assertTrue(row["fallback_artifact_id"])
            self.assertEqual(row["actual_format"], "png")
            self.assertEqual(
                row["fallback_reason"],
                "html_uses_plan_authorized_raster_preview",
            )

    def test_c2_1c_b1_html_rejects_raw_visual_asset_reference(
        self,
    ) -> None:
        (
            project,
            renderer_input,
            panel_rows,
            comparison_rows,
            render_rows,
            input_dock,
        ) = self._c2_1c_b1_contract_inputs()
        forged = json.loads(json.dumps(renderer_input))
        forged["panels"][0]["slots"][0][
            "artifact_class"
        ] = "raw_mineru_visual_asset"
        with self.assertRaisesRegex(
            ValueError,
            "authorized authorities|Raw or unsupported",
        ):
            sw.render_review_panel_html_prototype(
                project,
                forged,
                panel_rows,
                comparison_rows,
                render_rows,
                input_dock,
                Path(
                    tempfile.mkdtemp(
                        prefix="section4_b1_raw_asset_"
                    )
                )
                / "package",
            )

    def test_c2_1c_b1_html_does_not_mutate_authority_inputs(
        self,
    ) -> None:
        _p, _o, outputs = self._make_c2_1c_b1_html_outputs()
        manifest = json.loads(
            Path(outputs["manifest_path"]).read_text(
                encoding="utf-8"
            )
        )
        self.assertTrue(manifest["authority_inputs_unchanged"])
        self.assertEqual(
            manifest["authority_hashes_before"],
            manifest["authority_hashes_after"],
        )

    def test_c2_1c_b1_html_package_links_resolve(
        self,
    ) -> None:
        _p, _o, outputs = self._make_c2_1c_b1_html_outputs()
        report = json.loads(
            Path(outputs["link_report_path"]).read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(report["validation"]["status"], "pass")
        self.assertFalse(report["validation"]["failures"])
        self.assertFalse(report["validation"]["blockers"])
        self.assertFalse(report["validation"]["partials"])

    def test_c2_1c_b1_html_status_cannot_grant_authority(
        self,
    ) -> None:
        (
            _project,
            renderer_input,
            _panel_rows,
            _comparison_rows,
            _render_rows,
            _input_dock,
        ) = self._c2_1c_b1_contract_inputs()
        _p, _o, outputs = self._make_c2_1c_b1_html_outputs()
        rows = sw.read_jsonl(Path(outputs["status_path"]))
        forged = json.loads(json.dumps(rows))
        run_row = next(
            row for row in forged if row.get("row_type") == "run"
        )
        run_row["patch_authority"] = "approved"
        with self.assertRaisesRegex(
            ValueError,
            "cannot grant or rewrite authority",
        ):
            sw.validate_review_panel_render_status_rows(
                renderer_input,
                forged,
            )


    def _make_build_index_from_dock_fixture(
        self,
        conversion_run_id=None,
        *,
        mineru_bbox_space=None,
    ):
        project = Path(
            tempfile.mkdtemp(prefix="section4_dock_index_test_")
        )
        pdf = self.make_pdf(project, "Dock source page")
        markdown = project / "converted.md"
        markdown.write_text(
            "# Dock fixture\n\nFor every arc (i, j).\n",
            encoding="utf-8",
        )
        evidence = project / "opaque_payload.json"
        evidence.write_text(
            json.dumps([
                {
                    "type": "text",
                    "text": "For every arc (i, j).",
                    "page_idx": 0,
                    "bbox": [72.0, 100.0, 300.0, 130.0],
                }
            ]),
            encoding="utf-8",
        )

        file_sha = sw._review_panel_file_sha256
        dock = {
            "schema_version": sw.SECTION4_INPUT_DOCK_SCHEMA_VERSION,
            "dock_id": "",
            "project_id": "project-dock-test",
            "book_id": "book-dock-test",
            "section3_contract_version": "section3.test.v1",
            "evidence_units": [
                {
                    "unit_id": "s4dock-unit-004",
                    "unit_id_semantics": "section4_input_dock_local",
                    "chunk_id": "004__ch03__p0046-p0046__pristine",
                    "evidence_unit_id": (
                        "004__ch03__p0046-p0046__pristine"
                    ),
                    "evidence_unit_id_basis": {
                        "relation": "alias_of",
                        "source_field": "chunk_id",
                        "compatibility_version": "v0",
                    },
                    "section3_unit_id": "ch03",
                    "document_id": "doc-dock-test",
                    "revision_id": "revision-dock-test",
                    "conversion_run_id": conversion_run_id,
                    "source_pdf": {
                        "path": pdf.name,
                        "sha256": file_sha(pdf),
                        "sha256_custody": "adapter_computed",
                        "upstream_fingerprint": {
                            "namespace": "section3",
                            "value": "opaque-pdf-fingerprint",
                        },
                        "page_count": 1,
                    },
                    "converted_markdown": {
                        "path": markdown.name,
                        "sha256": file_sha(markdown),
                        "sha256_custody": "adapter_computed",
                        "upstream_fingerprint": {
                            "namespace": "section3",
                            "value": "opaque-md-fingerprint",
                        },
                        "encoding": "utf-8",
                    },
                    "capabilities": {
                        "bbox_bearing_evidence": False,
                    },
                    "indexing": {
                        "schema_version": (
                            sw.SECTION4_INDEX_INPUT_SCHEMA_VERSION
                        ),
                        "canonicalization_version": (
                            sw.SECTION4_INDEX_INPUT_CANONICALIZATION_VERSION
                        ),
                        "index_input_sha256": "",
                        "page_mapping": {
                            "mode": "contiguous",
                            "source_page_start": 46,
                            "source_page_end": 46,
                            "source_page_base": 1,
                            "evidence_page_index_base": 0,
                            "source_pdf_mode": "chunk",
                        },
                        "coordinate_declarations": {
                            "mineru_bbox_space": mineru_bbox_space,
                            "pdf_bbox_space": None,
                            "page_index_base": 0,
                            "source_pdf_page_base": 1,
                        },
                        "evidence_json": [
                            {
                                "role": "content_list",
                                "path": evidence.name,
                                "sha256": file_sha(evidence),
                                "sha256_custody": "adapter_computed",
                                "upstream_fingerprint": {
                                    "namespace": "section3",
                                    "value": "opaque-json-fingerprint",
                                },
                                "schema_version": (
                                    "mineru.content_list.test"
                                ),
                                "include_in_index": True,
                            }
                        ],
                        "extensions": {},
                    },
                }
            ],
        }
        dock["dock_id"] = sw.section4_input_dock_id(dock)
        dock["evidence_units"][0]["indexing"][
            "index_input_sha256"
        ] = sw.section4_index_input_sha256(dock)
        dock_path = project / "section4_input_dock.json"
        dock_path.write_text(
            json.dumps(dock, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return project, dock_path, dock

    def test_build_index_from_dock_accepts_null_conversion_run(
        self,
    ) -> None:
        project, dock_path, dock = (
            self._make_build_index_from_dock_fixture(None)
        )
        before = {
            path.name: sw._review_panel_file_sha256(path)
            for path in [
                project / "source.pdf",
                project / "converted.md",
                project / "opaque_payload.json",
            ]
        }
        self.run_cli(
            "build-index-from-dock",
            "--project",
            str(project),
            "--input-dock",
            str(dock_path),
        )
        rows = sw.read_jsonl(
            project
            / "08_correction_workbench"
            / "conversion_index.jsonl"
        )
        self.assertTrue(rows)
        for row in rows:
            self.assertEqual(
                row["chunk_id"],
                dock["evidence_units"][0]["chunk_id"],
            )
            self.assertEqual(
                row["evidence_unit_id"],
                dock["evidence_units"][0]["chunk_id"],
            )
            self.assertEqual(row["section3_unit_id"], "ch03")
            self.assertIsNone(row["conversion_run_id"])
            self.assertTrue(row["index_input_sha256"])
            self.assertNotEqual(
                row["unit_id"],
                dock["evidence_units"][0]["unit_id"],
            )
        json_row = next(
            row
            for row in rows
            if row.get("source_layer") == "mineru_json"
        )
        self.assertEqual(json_row["source_role"], "content_list")
        self.assertEqual(json_row["source_pdf_page"], 46)
        self.assertEqual(json_row["pdf_doc_page_index"], 0)
        self.assertIsNone(json_row["declared_mineru_bbox_space"])

        receipt = json.loads(
            (
                project
                / "08_correction_workbench"
                / "index_input_receipt.json"
            ).read_text(encoding="utf-8")
        )
        self.assertEqual(receipt["status"], "ready")
        self.assertIsNone(receipt["conversion_run_id"])
        self.assertTrue(receipt["input_files_unchanged"])
        verified_by_role = {
            item["role"]: item
            for item in receipt["verified_artifacts"]
        }
        self.assertEqual(
            verified_by_role["content_list"]["sha256_custody"],
            "adapter_computed",
        )
        self.assertEqual(
            verified_by_role["content_list"]["upstream_fingerprint"][
                "value"
            ],
            "opaque-json-fingerprint",
        )

        after = {
            path.name: sw._review_panel_file_sha256(path)
            for path in [
                project / "source.pdf",
                project / "converted.md",
                project / "opaque_payload.json",
            ]
        }
        self.assertEqual(before, after)

    def test_build_index_from_dock_preserves_real_conversion_run(
        self,
    ) -> None:
        project, dock_path, _dock = (
            self._make_build_index_from_dock_fixture("s3-run-0007")
        )
        self.run_cli(
            "build-index-from-dock",
            "--project",
            str(project),
            "--input-dock",
            str(dock_path),
        )
        rows = sw.read_jsonl(
            project
            / "08_correction_workbench"
            / "conversion_index.jsonl"
        )
        self.assertTrue(rows)
        self.assertEqual(
            {row["conversion_run_id"] for row in rows},
            {"s3-run-0007"},
        )

    def test_build_index_from_dock_hash_is_path_independent(
        self,
    ) -> None:
        project, _dock_path, dock = (
            self._make_build_index_from_dock_fixture(None)
        )
        original_hash = sw.section4_index_input_sha256(dock)
        copy_dir = project / "relocated"
        copy_dir.mkdir()
        for filename in [
            "source.pdf",
            "converted.md",
            "opaque_payload.json",
        ]:
            (copy_dir / filename).write_bytes(
                (project / filename).read_bytes()
            )
        relocated = json.loads(json.dumps(dock))
        unit = relocated["evidence_units"][0]
        unit["source_pdf"]["path"] = "relocated/source.pdf"
        unit["converted_markdown"]["path"] = (
            "relocated/converted.md"
        )
        unit["indexing"]["evidence_json"][0]["path"] = (
            "relocated/content_list.json"
        )
        self.assertEqual(
            sw.section4_index_input_sha256(relocated),
            original_hash,
        )

    def test_build_index_from_dock_rejects_hash_mismatch(
        self,
    ) -> None:
        project, dock_path, dock = (
            self._make_build_index_from_dock_fixture(None)
        )
        dock["evidence_units"][0]["indexing"][
            "index_input_sha256"
        ] = "0" * 64
        dock_path.write_text(
            json.dumps(dock, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(
            SystemExit,
            "index_input_sha256 mismatch",
        ):
            self.run_cli(
                "build-index-from-dock",
                "--project",
                str(project),
                "--input-dock",
                str(dock_path),
            )
        receipt = json.loads(
            (
                project
                / "08_correction_workbench"
                / "index_input_receipt.json"
            ).read_text(encoding="utf-8")
        )
        self.assertEqual(receipt["status"], "blocked")

    def test_build_index_from_dock_rejects_ambiguous_mapping(
        self,
    ) -> None:
        project, dock_path, dock = (
            self._make_build_index_from_dock_fixture(None)
        )
        dock["evidence_units"][0]["indexing"]["page_mapping"][
            "source_page_end"
        ] = 47
        dock["evidence_units"][0]["indexing"][
            "index_input_sha256"
        ] = sw.section4_index_input_sha256(dock)
        dock_path.write_text(
            json.dumps(dock, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(
            SystemExit,
            "page count does not match",
        ):
            self.run_cli(
                "build-index-from-dock",
                "--project",
                str(project),
                "--input-dock",
                str(dock_path),
            )

    def test_build_index_from_dock_rejects_identity_alias_drift(
        self,
    ) -> None:
        project, dock_path, dock = (
            self._make_build_index_from_dock_fixture(None)
        )
        dock["evidence_units"][0]["evidence_unit_id"] = (
            "different-evidence-unit"
        )
        dock["evidence_units"][0]["indexing"][
            "index_input_sha256"
        ] = sw.section4_index_input_sha256(dock)
        dock_path.write_text(
            json.dumps(dock, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(
            SystemExit,
            "must explicitly alias",
        ):
            self.run_cli(
                "build-index-from-dock",
                "--project",
                str(project),
                "--input-dock",
                str(dock_path),
            )

    def test_build_index_from_dock_rejects_unknown_field_and_role(
        self,
    ) -> None:
        project, dock_path, dock = (
            self._make_build_index_from_dock_fixture(None)
        )
        dock["evidence_units"][0]["indexing"]["typo_field"] = True
        dock_path.write_text(
            json.dumps(dock, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(
            SystemExit,
            "unsupported field",
        ):
            self.run_cli(
                "build-index-from-dock",
                "--project",
                str(project),
                "--input-dock",
                str(dock_path),
            )

        project2, dock_path2, dock2 = (
            self._make_build_index_from_dock_fixture(None)
        )
        dock2["evidence_units"][0]["indexing"]["evidence_json"][0][
            "role"
        ] = "unsupported_role"
        dock2["evidence_units"][0]["indexing"][
            "index_input_sha256"
        ] = sw.section4_index_input_sha256(dock2)
        dock_path2.write_text(
            json.dumps(dock2, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(
            SystemExit,
            "Unsupported indexing evidence role",
        ):
            self.run_cli(
                "build-index-from-dock",
                "--project",
                str(project2),
                "--input-dock",
                str(dock_path2),
            )

    def test_build_index_from_dock_rejects_local_unit_identity_collapse(
        self,
    ) -> None:
        project, dock_path, dock = (
            self._make_build_index_from_dock_fixture(None)
        )
        unit = dock["evidence_units"][0]
        unit["unit_id"] = unit["chunk_id"]
        dock["dock_id"] = sw.section4_input_dock_id(dock)
        unit["indexing"]["index_input_sha256"] = (
            sw.section4_index_input_sha256(dock)
        )
        dock_path.write_text(
            json.dumps(dock, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(
            SystemExit,
            "must remain distinct",
        ):
            self.run_cli(
                "build-index-from-dock",
                "--project",
                str(project),
                "--input-dock",
                str(dock_path),
            )

    def test_build_index_from_dock_legacy_projection_compatible(
        self,
    ) -> None:
        project, dock_path, dock = (
            self._make_build_index_from_dock_fixture(None)
        )
        self.run_cli(
            "build-index-from-dock",
            "--project",
            str(project),
            "--input-dock",
            str(dock_path),
        )
        dock_rows = sw.read_jsonl(
            project
            / "08_correction_workbench"
            / "conversion_index.jsonl"
        )

        legacy = Path(
            tempfile.mkdtemp(prefix="section4_dock_legacy_test_")
        )
        chunk_id = dock["evidence_units"][0]["chunk_id"]
        chunk = legacy / "04_normalized_mineru" / chunk_id
        evidence_dir = chunk / "evidence" / "json"
        evidence_dir.mkdir(parents=True)
        (chunk / f"{chunk_id}.md").write_bytes(
            (project / "converted.md").read_bytes()
        )
        (evidence_dir / "content_list.json").write_bytes(
            (project / "opaque_payload.json").read_bytes()
        )
        self.run_cli(
            "build-index",
            "--project",
            str(legacy),
        )
        legacy_rows = sw.read_jsonl(
            legacy
            / "08_correction_workbench"
            / "conversion_index.jsonl"
        )

        def canonical(rows):
            return sorted(
                [
                    {
                        "chunk_id": row.get("chunk_id"),
                        "source_layer": row.get("source_layer"),
                        "source_role": row.get("source_role"),
                        "page_idx": row.get("page_idx"),
                        "source_pdf_page": row.get("source_pdf_page"),
                        "block_index": row.get("block_index"),
                        "line_index": row.get("line_index"),
                        "span_index": row.get("span_index"),
                        "text": row.get("text"),
                        "raw_bbox": row.get("raw_bbox"),
                        "md_start": row.get("md_start"),
                        "md_end": row.get("md_end"),
                    }
                    for row in rows
                ],
                key=lambda row: json.dumps(
                    row,
                    sort_keys=True,
                    ensure_ascii=False,
                ),
            )

        self.assertEqual(canonical(dock_rows), canonical(legacy_rows))



    def test_build_index_from_dock_normalizes_empty_run_to_null(
        self,
    ) -> None:
        project, dock_path, _dock = (
            self._make_build_index_from_dock_fixture("")
        )
        self.run_cli(
            "build-index-from-dock",
            "--project",
            str(project),
            "--input-dock",
            str(dock_path),
        )
        receipt = json.loads(
            (
                project
                / "08_correction_workbench"
                / "index_input_receipt.json"
            ).read_text(encoding="utf-8")
        )
        self.assertIsNone(receipt["conversion_run_id"])

    def test_build_index_from_dock_rejects_artifact_hash_mismatch(
        self,
    ) -> None:
        project, dock_path, _dock = (
            self._make_build_index_from_dock_fixture(None)
        )
        (project / "opaque_payload.json").write_text(
            json.dumps([
                {
                    "type": "text",
                    "text": "Changed after dock declaration.",
                    "page_idx": 0,
                    "bbox": [1, 2, 3, 4],
                }
            ]),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(
            SystemExit,
            "Indexing evidence hash mismatch",
        ):
            self.run_cli(
                "build-index-from-dock",
                "--project",
                str(project),
                "--input-dock",
                str(dock_path),
            )

    def test_build_index_from_dock_rejects_duplicate_role(
        self,
    ) -> None:
        project, dock_path, dock = (
            self._make_build_index_from_dock_fixture(None)
        )
        entry = json.loads(json.dumps(
            dock["evidence_units"][0]["indexing"]["evidence_json"][0]
        ))
        entry["include_in_index"] = False
        dock["evidence_units"][0]["indexing"]["evidence_json"].append(
            entry
        )
        dock["evidence_units"][0]["indexing"][
            "index_input_sha256"
        ] = sw.section4_index_input_sha256(dock)
        dock_path.write_text(
            json.dumps(dock, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(
            SystemExit,
            "Duplicate/conflicting indexing evidence role",
        ):
            self.run_cli(
                "build-index-from-dock",
                "--project",
                str(project),
                "--input-dock",
                str(dock_path),
            )




if __name__ == "__main__":
    unittest.main()
