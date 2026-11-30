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

    def test_installation_guides_use_public_marketplace(self) -> None:
        for removed in (".claude-plugin/marketplace.json", ".agents", ".grok-plugin", ".cursor-plugin", ".github/plugin"):
            self.assertFalse((REPO_ROOT / removed).exists(), removed)

        for filename in ("README.md", "README.en.md"):
            with self.subTest(file=filename):
                instructions = (REPO_ROOT / filename).read_text(encoding="utf-8")
                self.assertIn("https://github.com/muzijin701/agent-plugin-marketplace", instructions)
                for command in (
                    'codex plugin marketplace add muzijin701/agent-plugin-marketplace',
                    'codex plugin add wx-video-account-notes@agent-plugin-marketplace',
                    'claude plugin marketplace add muzijin701/agent-plugin-marketplace',
                    'claude plugin install wx-video-account-notes@agent-plugin-marketplace',
                    'grok plugin marketplace add muzijin701/agent-plugin-marketplace',
                    'grok plugin install wx-video-account-notes',
                    'copilot plugin marketplace add muzijin701/agent-plugin-marketplace',
                    'copilot plugin install wx-video-account-notes@agent-plugin-marketplace',
                ):
                    self.assertIn(command, instructions)
                self.assertIn("agy plugin install https://github.com/muzijin701/wx-video-account-notes", instructions)

        deployment = (REPO_ROOT / "docs/resolver-deployment.md").read_text(encoding="utf-8")
        self.assertIn("plugins/cache/agent-plugin-marketplace/wx-video-account-notes/", deployment)
        self.assertNotIn("plugins/cache/wx-video-account-notes-dev/", deployment)
