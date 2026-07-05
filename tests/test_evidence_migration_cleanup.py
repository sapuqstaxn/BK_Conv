from pathlib import Path
import argparse
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import book_pipeline as bp  # noqa: E402


def make_project() -> Path:
    project = Path(tempfile.mkdtemp(prefix="book_pipeline_migration_test_"))
    for folder in bp.PROJECT_FOLDERS:
        (project / folder).mkdir(parents=True, exist_ok=True)
    return project


def write_min_png(path: Path, width: int = 10, height: int = 2) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Minimal PNG signature + IHDR width/height bytes are enough for pipeline size parsing.
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + b"\x00\x00\x00\rIHDR"
        + width.to_bytes(4, "big")
        + height.to_bytes(4, "big")
        + b"\x08\x02\x00\x00\x00"
        + b"\x00\x00\x00\x00"
    )


class EvidenceMigrationCleanupTests(unittest.TestCase):
    def test_client_compact_does_not_create_large_json_backup(self) -> None:
        project = make_project()
        folder = project / "03_return_inbox" / "client" / "001__pages_p0001-p0002__moderate"
        images = folder / "images"
        images.mkdir(parents=True, exist_ok=True)
        write_min_png(images / "very_long_image_name.png")
        bp.write_text_safely(folder / "full.md", "![](images/very_long_image_name.png)\n")
        bp.write_text_safely(folder / "layout.json", '{"img_path":"images/very_long_image_name.png"}')

        rows, summary = bp.compact_one_client_return_images_in_place(
            folder,
            project,
            operation="copy-delete",
            compact_scope="referenced",
            keep_original_images=False,
            dry_run=False,
        )

        self.assertEqual(summary["status"], "ok")
        self.assertTrue((folder / "full.md.bak_before_image_compact").exists())
        self.assertFalse((folder / "layout.json.bak_before_image_compact").exists())
        self.assertIn("0001_", bp.read_text_safely(folder / "layout.json"))

    def test_audit_and_cleanup_json_backup_duplicates(self) -> None:
        project = make_project()
        chunk = project / "04_normalized_mineru" / "001__pages_p0001-p0002__moderate"
        chunk.mkdir(parents=True, exist_ok=True)
        bp.write_text_safely(chunk / "001__pages_p0001-p0002__moderate.md", "# Chunk\n")
        bp.write_text_safely(chunk / "layout.json", '{"ok": true}')
        bp.write_text_safely(chunk / "layout.json.bak_before_image_compact", '{"ok": true}')

        bp.command_audit_evidence_storage(argparse.Namespace(project=str(project)))
        audit_rows = bp.read_csv(project / "07_reports" / "evidence_storage_audit.csv")
        backup_rows = [r for r in audit_rows if r["category"] == "json_backup_duplicate"]
        self.assertEqual(len(backup_rows), 1)
        self.assertEqual(backup_rows[0]["safe_to_delete"], "yes")

        bp.command_cleanup_evidence_duplicates(argparse.Namespace(
            project=str(project),
            apply=True,
            include_extracted=False,
        ))
        self.assertFalse((chunk / "layout.json.bak_before_image_compact").exists())
        cleanup_rows = bp.read_csv(project / "07_reports" / "evidence_duplicate_cleanup_report.csv")
        self.assertEqual(cleanup_rows[0]["status"], "deleted")

    def test_adopt_old_original_return_into_active_evidence_layout(self) -> None:
        project = make_project()
        chunk = project / "04_normalized_mineru" / "001__pages_p0001-p0002__moderate"
        old = chunk / "original_return"
        old.mkdir(parents=True, exist_ok=True)
        bp.write_text_safely(chunk / "001__pages_p0001-p0002__moderate.md", "# Chunk\n")
        bp.write_text_safely(old / "full.md", "# Chunk\n")
        bp.write_text_safely(old / "content_list.json", '[{"type":"text","text":"A"}]')
        (old / "origin.pdf").write_bytes(b"%PDF")
        (old / "original_return.zip").write_bytes(b"zip")

        bp.command_adopt_evidence_layout(argparse.Namespace(project=str(project), apply=True))

        paths = bp.active_chunk_paths(project, "001__pages_p0001-p0002__moderate")
        self.assertTrue((paths["evidence_json_dir"] / "content_list.json").exists())
        self.assertTrue((paths["evidence_dir"] / "origin.pdf").exists())
        self.assertTrue(paths["original_zip"].exists())
        self.assertTrue(paths["evidence_manifest"].exists())

        rows = bp.read_csv(project / "07_reports" / "evidence_layout_migration_plan.csv")
        self.assertTrue(any(r["item_kind"] == "manifest" and r["status"] == "written" for r in rows))


if __name__ == "__main__":
    unittest.main()
