from pathlib import Path
import argparse
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import book_pipeline as bp  # noqa: E402


def make_project() -> Path:
    project = Path(tempfile.mkdtemp(prefix="book_pipeline_return_autodetect_"))
    for folder in bp.PROJECT_FOLDERS:
        (project / folder).mkdir(parents=True, exist_ok=True)
    return project


class ReturnShapeAutoDetectTests(unittest.TestCase):
    def make_full_evidence_zip(self, project: Path) -> Path:
        src = project / "_full_evidence_src"
        (src / "images").mkdir(parents=True)
        bp.write_text_safely(src / "full.md", "# Unit\n\n![](images/a.png)\n")
        (src / "images" / "a.png").write_bytes(b"a")
        bp.write_text_safely(src / "content_list.json", '[{"type":"text","text":"Unit"}]')
        bp.write_text_safely(src / "block_list.json", "[]")
        (src / "origin.pdf").write_bytes(b"%PDF")
        zip_path = project / "001__pages_p0001-p0010__moderate.zip"
        with zipfile.ZipFile(zip_path, "w") as z:
            for item in src.rglob("*"):
                if item.is_file():
                    z.write(item, item.relative_to(src).as_posix())
        return zip_path

    def test_zip_shape_uses_full_evidence_path_not_web_or_raw(self) -> None:
        project = make_project()
        zip_path = self.make_full_evidence_zip(project)

        info = bp.inspect_zip_return_kind(zip_path)
        self.assertEqual(info["kind"], "full_evidence_zip")
        self.assertTrue(info["has_full_md"])
        self.assertGreaterEqual(int(info["json_count"]), 2)

        rows = bp.copy_return_source_into_inbox(zip_path, project, kind="auto", overwrite=True)
        self.assertEqual(rows[0]["kind"], "full_evidence_zip")
        self.assertEqual(rows[0]["status"], "extracted_evidence")

        api_root = project / "03_return_inbox" / "api"
        extracted_full_md = list(api_root.rglob("full.md"))
        self.assertEqual(len(extracted_full_md), 1)
        self.assertTrue((extracted_full_md[0].parents[1] / "original_return.zip").exists())

    def test_normalize_api_returns_scans_client_and_api_full_returns_by_default(self) -> None:
        project = make_project()
        client_folder = project / "03_return_inbox" / "client" / "001__pages_p0001-p0010__moderate"
        (client_folder / "images").mkdir(parents=True)
        bp.write_text_safely(client_folder / "full.md", "# Unit\n\n![](images/a.png)\n")
        (client_folder / "images" / "a.png").write_bytes(b"a")
        bp.write_text_safely(client_folder / "content_list.json", '[{"type":"text","text":"Unit"}]')

        bp.command_normalize_api_returns(argparse.Namespace(
            project=str(project),
            in_dir="03_return_inbox/api;03_return_inbox/client",
            out_dir="04_normalized_mineru",
            reports_dir="07_reports",
            overwrite=True,
        ))

        out = project / "04_normalized_mineru" / "001__pages_p0001-p0010__moderate"
        self.assertTrue((out / "001__pages_p0001-p0010__moderate.md").exists())
        self.assertTrue((out / "_mineru_evidence.json").exists())
        report = bp.read_csv(project / "07_reports" / "api_normalize_report.csv")
        self.assertEqual(report[0]["status"], "ok")

    def test_web_zip_without_full_md_stays_web_package(self) -> None:
        project = make_project()
        zip_path = project / "MinerU_markdown_001__pages_p0001-p0010__moderate_1234567890.zip"
        with zipfile.ZipFile(zip_path, "w") as z:
            z.writestr("MinerU_markdown_001__pages_p0001-p0010__moderate_1234567890.md", "# Unit\n")

        info = bp.inspect_zip_return_kind(zip_path)
        self.assertEqual(info["kind"], "web_zip")

        rows = bp.copy_return_source_into_inbox(zip_path, project, kind="auto", overwrite=True)
        self.assertEqual(rows[0]["kind"], "web_zip")
        self.assertEqual(rows[0]["status"], "extracted_web_package")
        self.assertTrue(list((project / "03_return_inbox" / "web").rglob("*.md")))


if __name__ == "__main__":
    unittest.main()
