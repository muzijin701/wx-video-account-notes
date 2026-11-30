import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


class DocsLayoutTests(unittest.TestCase):
    def test_project_level_docs_exist_for_human_facing_skill_docs(self) -> None:
        required = ("README.md", "README.en.md", "CHANGELOG.md", "docs/README.md",
                    "docs/test-cases.md", "tests/README.md")
        for name in required:
            with self.subTest(file=name):
                self.assertTrue((REPO_ROOT / name).is_file())

    def test_installation_guides_document_marketplace_migration(self) -> None:
        for filename in ("README.md", "README.en.md"):
            with self.subTest(file=filename):
                instructions = (REPO_ROOT / filename).read_text(encoding="utf-8")
                self.assertIn("https://github.com/muzijin701/agent-plugin-marketplace", instructions)
                self.assertIn("wx-video-account-notes@agent-plugin-marketplace", instructions)
                self.assertIn("wx-video-account-notes@wx-video-account-notes-dev", instructions)
