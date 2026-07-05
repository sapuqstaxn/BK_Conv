from pathlib import Path
import argparse
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import book_pipeline as bp  # noqa: E402


def make_project() -> Path:
    project = Path(tempfile.mkdtemp(prefix="book_pipeline_active_evidence_"))
    for folder in bp.PROJECT_FOLDERS:
        (project / folder).mkdir(parents=True, exist_ok=True)
    return project


def png_bytes(width: int, height: int) -> bytes:
    return (
        b"\x89PNG\r\n\x1a\n"
        + (13).to_bytes(4, "big")
        + b"IHDR"
        + int(width).to_bytes(4, "big")
        + int(height).to_bytes(4, "big")
        + b"\x08\x02\x00\x00\x00"
        + b"\x00\x00\x00\x00"
    )


class ActiveEvidenceLayoutTests(unittest.TestCase):
    def test_promote_active_evidence_package_uses_layout_and_classifies_json_only_images(self) -> None:
        project = make_project()
        layout = bp.default_project_storage_layout()
        layout["roles"]["normalized_dir"] = "04_active_mineru"
        bp.write_json_safely(project / "01_plan" / "project_storage_layout.json", layout)

        data_id = "001__pages_p0001-p0002__moderate"
        return_root = project / "03_return_inbox" / "api" / "api_batch_001" / data_id
        extracted = return_root / "extracted"
        images = extracted / "images"
        images.mkdir(parents=True)
        (return_root / "original_return.zip").write_bytes(b"zip-placeholder")
        bp.write_text_safely(extracted / "full.md", "# Unit\n\n![](images/md.png)\n")
        (images / "md.png").write_bytes(png_bytes(300, 120))
        (images / "json_eq.png").write_bytes(png_bytes(500, 35))
        (images / "noise.png").write_bytes(png_bytes(20, 20))
        bp.write_text_safely(
            extracted / "content_list.json",
            '[{"type":"equation","img_path":"images/json_eq.png","page_idx":0,"bbox":[1,2,3,4]}]'
        )
        bp.write_text_safely(extracted / "origin_file.html", '<img src="images/json_eq.png">')
        (extracted / "origin.pdf").write_bytes(b"%PDF")

        bp.command_normalize_api_returns(argparse.Namespace(
            project=str(project),
            in_dir="",
            out_dir="04_normalized_mineru",
            reports_dir="07_reports",
            storage_mode="promote",
            image_scope="referenced-evidence",
            image_name_mode="compact",
            image_ref_sources="md,json,html",
            no_keep_original_zip=False,
            cleanup_source_extracted=False,
            write_debug_rename_map=False,
            overwrite=True,
        ))

        chunk_dir = project / "04_active_mineru" / data_id
        self.assertTrue((chunk_dir / f"{data_id}.md").exists())
        self.assertTrue((chunk_dir / "evidence" / "evidence_manifest.json").exists())
        self.assertTrue((chunk_dir / "evidence" / "image_evidence_inventory.csv").exists())
        self.assertTrue((chunk_dir / "evidence" / "original_return.zip").exists())
        self.assertFalse(list(chunk_dir.rglob("*.bak*")))

        inventory = bp.read_csv(chunk_dir / "evidence" / "image_evidence_inventory.csv")
        by_kind = {row["candidate_kind"] for row in inventory}
        self.assertIn("equation_or_expression", by_kind)
        self.assertTrue(any(row["usage_bucket"] == "markdown_asset" and row["keep_decision"] == "keep" for row in inventory))
        self.assertTrue(any(row["usage_bucket"] == "evidence_only" and row["keep_decision"] == "keep" for row in inventory))
        self.assertTrue(any(row["usage_bucket"] == "omitted_noise" and row["keep_decision"] == "omit" for row in inventory))

        rewritten_jsons = list((chunk_dir / "evidence" / "json").glob("*.json"))
        self.assertTrue(rewritten_jsons)
        self.assertIn("../images/", bp.read_text_safely(rewritten_jsons[0]))

        manifest = bp.read_json_safely(chunk_dir / "evidence" / "evidence_manifest.json")
        self.assertEqual(manifest["storage_mode"], "promote")
        self.assertEqual(manifest["image_scope"], "referenced-evidence")
        self.assertEqual(manifest["backup_policy"], "original_zip_only")

        status_rows = bp.read_csv(project / "07_reports" / "api_normalize_report.csv")
        self.assertEqual(status_rows[0]["image_inventory"], f"04_active_mineru/{data_id}/evidence/image_evidence_inventory.csv")


if __name__ == "__main__":
    unittest.main()
