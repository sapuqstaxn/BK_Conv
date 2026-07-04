from pathlib import Path
import argparse
import json
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import book_pipeline as bp  # noqa: E402


def make_project() -> Path:
    project = Path(tempfile.mkdtemp(prefix="book_pipeline_trace_test_"))
    for folder in bp.PROJECT_FOLDERS:
        (project / folder).mkdir(parents=True, exist_ok=True)
    return project


def make_return_folder(project: Path) -> Path:
    folder = project / "03_return_inbox" / "api" / "batch_001" / "001__pages_p0001-p0004__moderate" / "extracted"
    (folder / "images").mkdir(parents=True, exist_ok=True)
    bp.write_text_safely(folder / "full.md", "# Chapter 1\n\nThis is a suspicious sentence with ?? tokens.\n\nA clean paragraph follows.\n")
    (folder / "images" / "keep.png").write_bytes(b"fake")
    bp.write_text_safely(folder / "content_list.json", json.dumps([
        {"type": "title", "text": "Chapter 1", "text_level": 1, "page_idx": 0, "bbox": [100, 100, 500, 150]},
        {"type": "text", "text": "This is a suspicious sentence with ?? tokens.", "page_idx": 0, "bbox": [100, 200, 900, 230]},
        {"type": "text", "text": "A clean paragraph follows.", "page_idx": 1, "bbox": [100, 300, 800, 330]},
    ]))
    bp.write_text_safely(folder / "middle.json", json.dumps({
        "pdf_info": [{
            "page_idx": 0,
            "para_blocks": [{
                "type": "text",
                "bbox": [72, 144, 420, 160],
                "lines": [{
                    "bbox": [72, 144, 420, 160],
                    "spans": [{"bbox": [72, 144, 420, 160], "content": "This is a suspicious sentence with ?? tokens."}]
                }]
            }]
        }]
    }))
    return folder


class ProvenanceTraceTests(unittest.TestCase):
    def test_trace_folder_outputs_mapping_and_anomalies(self) -> None:
        project = make_project()
        folder = make_return_folder(project)
        bp.command_trace_mineru_evidence(argparse.Namespace(
            project=str(project),
            input=str(folder),
            chunk="",
            pdf=None,
            out_dir="07_reports/provenance",
            match_threshold=0.55,
            render_crops=False,
            pdf_text=False,
            max_crops=10,
            source_unmapped_limit=20,
            overwrite=True,
            include_client=False,
            client_only=False,
        ))

        out = project / "07_reports" / "provenance" / "extracted"
        if not out.exists():
            out = project / "07_reports" / "provenance" / "001__pages_p0001-p0004__moderate"
        self.assertTrue((out / "source_blocks.jsonl").exists())
        self.assertTrue((out / "markdown_map.jsonl").exists())
        self.assertTrue((out / "anomalies.jsonl").exists())
        self.assertTrue((out / "full.debug.md").exists())

        maps = [json.loads(line) for line in (out / "markdown_map.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertTrue(any(row["markdown_text"] == "# Chapter 1" and row["page_idx"] == 0 for row in maps))
        self.assertTrue(any("suspicious sentence" in row["markdown_text"] and row["match_confidence"] >= 0.55 for row in maps))

        anomalies = [json.loads(line) for line in (out / "anomalies.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertTrue(any("suspicious_question_tokens" in row.get("review_reason", []) for row in anomalies))

    def test_trace_zip_input_extracts_and_traces(self) -> None:
        project = make_project()
        folder = make_return_folder(project)
        zip_path = project / "return.zip"
        with zipfile.ZipFile(zip_path, "w") as z:
            for item in folder.rglob("*"):
                if item.is_file():
                    z.write(item, item.relative_to(folder).as_posix())

        bp.command_trace_mineru_evidence(argparse.Namespace(
            project=str(project),
            input=str(zip_path),
            chunk="",
            pdf=None,
            out_dir="07_reports/provenance",
            match_threshold=0.55,
            render_crops=False,
            pdf_text=False,
            max_crops=10,
            source_unmapped_limit=20,
            overwrite=True,
            include_client=False,
            client_only=False,
        ))

        summary = project / "07_reports" / "provenance" / "trace_summary.jsonl"
        self.assertTrue(summary.exists())
        rows = [json.loads(line) for line in summary.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(rows), 1)
        self.assertGreaterEqual(rows[0]["markdown_mappings"], 3)


if __name__ == "__main__":
    unittest.main()
