
from pathlib import Path
import argparse
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import book_pipeline as bp  # noqa: E402


def make_project() -> Path:
    project = Path(tempfile.mkdtemp(prefix="book_pipeline_section3_contract_"))
    for folder in bp.PROJECT_FOLDERS:
        (project / folder).mkdir(parents=True, exist_ok=True)
    return project


def write_min_png(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + b"\x00\x00\x00\rIHDR"
        + (10).to_bytes(4, "big")
        + (10).to_bytes(4, "big")
        + b"\x08\x02\x00\x00\x00"
        + b"\x00\x00\x00\x00"
    )


class Section3StorageContractTests(unittest.TestCase):
    def test_adoption_reports_group_image_moves_not_one_row_per_image(self) -> None:
        project = make_project()
        chunk_id = "001__pages_p0001-p0010__moderate"
        chunk = project / "04_normalized_mineru" / chunk_id
        old = chunk / "original_return"
        images = old / "images"
        images.mkdir(parents=True, exist_ok=True)
        bp.write_text_safely(chunk / f"{chunk_id}.md", "# Chunk\n")
        refs = []
        for idx in range(20):
            name = f"img_{idx:04d}.png"
            refs.append({"type": "image", "img_path": f"images/{name}", "page_idx": 0})
            write_min_png(images / name)
        bp.write_text_safely(old / "content_list.json", bp.json.dumps(refs))

        bp.command_adopt_evidence_layout(argparse.Namespace(
            project=str(project),
            apply=False,
            no_create_source_zip=False,
            verbose_file_log=False,
        ))

        op_rows = bp.read_csv(project / "07_reports" / "section3_operation_groups.csv")
        chunk_rows = bp.read_csv(project / "07_reports" / "section3_chunk_group_summary.csv")
        legacy_rows = bp.read_csv(project / "07_reports" / "evidence_layout_migration_plan.csv")
        image_ops = [r for r in op_rows if r["evidence_role"] == "json_referenced_images"]
        image_chunks = [r for r in chunk_rows if r["operation_group_id"] == image_ops[0]["operation_group_id"]]

        self.assertEqual(len(image_ops), 1)
        self.assertEqual(image_ops[0]["file_count"], "20")
        self.assertEqual(len(image_chunks), 1)
        self.assertEqual(image_chunks[0]["file_count"], "20")
        self.assertNotIn("04_normalized_mineru", image_chunks[0]["source_suffix"])
        self.assertLessEqual(len(legacy_rows), 4)


if __name__ == "__main__":
    unittest.main()
