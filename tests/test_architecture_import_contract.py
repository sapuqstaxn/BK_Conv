from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


class ArchitectureImportContractTests(unittest.TestCase):
    def test_book_pipeline_imports_after_package_skeleton_install(self) -> None:
        import book_pipeline  # noqa: F401

    def test_package_skeleton_imports(self) -> None:
        import book_pipeline_core
        self.assertEqual(book_pipeline_core.ARCHITECTURE_SKELETON_VERSION, "3.4.8.9-architecture.1")

    def test_section3_orchestration_module_is_available_for_current_partial_install_repair(self) -> None:
        import section3_api_orchestration as orchestration
        handle = orchestration.extract_page_range_handle("001__mineru_p0001-p0040__moderate.pdf")
        self.assertEqual(handle["status"], "ok")
        self.assertEqual(handle["page_count"], 40)


if __name__ == "__main__":
    unittest.main()
