from pathlib import Path
import fnmatch
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def gitignore_patterns() -> list[str]:
    lines = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.strip().startswith("#")]


def matched_by_gitignore(name: str) -> bool:
    return any(fnmatch.fnmatch(name, pattern) for pattern in gitignore_patterns())


class BookPipelineGitignoreTokenPatternTests(unittest.TestCase):
    def test_broad_token_pattern_is_not_present(self) -> None:
        self.assertNotIn("*_token*", gitignore_patterns())

    def test_token_docs_and_tests_are_not_ignored_by_project_patterns(self) -> None:
        self.assertFalse(matched_by_gitignore("tests/test_section3_partition_token_recovery.py"))
        self.assertFalse(matched_by_gitignore("README_SECTION3_PARTITION_TOKEN_RECOVERY_PATCH.md"))

    def test_secret_token_files_remain_ignored(self) -> None:
        self.assertTrue(matched_by_gitignore("my_token.txt"))
        self.assertTrue(matched_by_gitignore("my_token.json"))
        self.assertTrue(matched_by_gitignore("token_local.txt"))


if __name__ == "__main__":
    unittest.main()
