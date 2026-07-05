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

    def test_adopt_extensionless_json_and_checkpoint_allows_old_original_cleanup(self) -> None:
        project = make_project()
        chunk_id = "003__pages_p0401-p0426__pristine"
        chunk = project / "04_normalized_mineru" / chunk_id
        old = chunk / "original_return"
        images = old / "images"
        images.mkdir(parents=True, exist_ok=True)
        (chunk / "images").mkdir(parents=True, exist_ok=True)
        bp.write_text_safely(chunk / f"{chunk_id}.md", "# Chunk\n\n![](images/a.png)\n")
        write_min_png(chunk / "images" / "a.png", width=40, height=20)
        bp.write_text_safely(old / "full.md", "# Chunk\n\n![](images/a.png)\n")
        bp.write_text_safely(old / "lost_co_123456", '[{"type":"image","img_path":"images/a.png","page_idx":0}]')
        write_min_png(images / "a.png", width=40, height=20)

        bp.command_adopt_evidence_layout(argparse.Namespace(
            project=str(project),
            apply=True,
            no_create_source_zip=False,
        ))

        paths = bp.active_chunk_paths(project, chunk_id)
        json_names = {p.name for p in paths["evidence_json_dir"].glob("*.json")}
        self.assertTrue(any(name.endswith("_content_list.json") for name in json_names))
        self.assertTrue((paths["evidence_images_dir"] / "a.png").exists())
        self.assertTrue(paths["original_zip"].exists())

        bp.command_index_mineru_evidence(argparse.Namespace(
            project=str(project),
            in_dir="03_return_inbox/api",
            reports_dir="07_reports",
            include_client=False,
            exclude_normalized=False,
        ))
        index_rows = bp.read_csv(project / "07_reports" / "mineru_evidence_index.csv")
        self.assertEqual(index_rows[0]["status"], "ok")
        self.assertIn("content_list", index_rows[0]["content_list_json"])

        bp.command_cleanup_evidence_duplicates(argparse.Namespace(
            project=str(project),
            apply=True,
            include_extracted=False,
            include_old_original_return=True,
            include_client_return_source=False,
        ))
        self.assertFalse(old.exists())
        self.assertTrue(paths["original_zip"].exists())

    def test_client_source_folder_can_be_checkpointed_and_cleaned_after_adoption(self) -> None:
        project = make_project()
        chunk_id = "c003_p0401_p0426_493e2948"
        client = project / "03_return_inbox" / "client" / "003__pages_p0401-p0426__pristine.pdf-task"
        images = client / "images"
        images.mkdir(parents=True, exist_ok=True)
        bp.write_text_safely(client / "full.md", "# Chunk\n\n![](images/a.png)\n")
        bp.write_text_safely(client / "content_blob", '[{"type":"image","img_path":"images/a.png","page_idx":0}]')
        write_min_png(images / "a.png", width=40, height=20)
        chunk = project / "04_normalized_mineru" / chunk_id
        (chunk / "images").mkdir(parents=True, exist_ok=True)
        bp.write_text_safely(chunk / f"{chunk_id}.md", "# Chunk\n")
        bp.write_csv(project / "07_reports" / "client_normalize_report.csv", [{
            "source_folder": "03_return_inbox/client/003__pages_p0401-p0426__pristine.pdf-task",
            "clean_name": chunk_id,
        }], ["source_folder", "clean_name"])

        bp.command_adopt_evidence_layout(argparse.Namespace(
            project=str(project),
            apply=True,
            no_create_source_zip=False,
        ))
        paths = bp.active_chunk_paths(project, chunk_id)
        self.assertTrue(paths["original_zip"].exists())
        self.assertTrue((paths["evidence_images_dir"] / "a.png").exists())

        bp.command_audit_evidence_storage(argparse.Namespace(project=str(project)))
        audit_rows = bp.read_csv(project / "07_reports" / "evidence_storage_audit.csv")
        client_rows = [r for r in audit_rows if r["category"] == "client_full_return_source_dir"]
        self.assertEqual(client_rows[0]["safe_to_delete"], "yes")

        bp.command_cleanup_evidence_duplicates(argparse.Namespace(
            project=str(project),
            apply=True,
            include_extracted=False,
            include_old_original_return=False,
            include_client_return_source=True,
        ))
        self.assertFalse(client.exists())
        self.assertTrue(paths["original_zip"].exists())

    def test_audit_and_archive_stale_derived_reports(self) -> None:
        project = make_project()
        stale_report = project / "07_reports" / "client_unused_images.csv"
        bp.write_csv(stale_report, [{
            "clean_name": "c001",
            "source_folder": "03_return_inbox/client/missing-return",
            "unused_image": "03_return_inbox/client/missing-return/images/a.png",
        }], ["clean_name", "source_folder", "unused_image"])

        bp.command_audit_derived_reports(argparse.Namespace(project=str(project)))
        audit_rows = bp.read_csv(project / "07_reports" / "report_freshness_audit.csv")
        unused = [r for r in audit_rows if r["report_name"] == "client_unused_images.csv"][0]
        self.assertEqual(unused["stale"], "yes")

        bp.command_archive_stale_reports(argparse.Namespace(project=str(project), apply=True))
        archive_rows = bp.read_csv(project / "07_reports" / "report_freshness_audit.csv")
        archived = [r for r in archive_rows if r["report_name"] == "client_unused_images.csv"][0]
        self.assertEqual(archived["status"], "archived")
        self.assertFalse(stale_report.exists())
        self.assertTrue(Path(archived["archive_path"]).exists())


if __name__ == "__main__":
    unittest.main()
