import os
import re
import unittest
from pathlib import Path
from urllib.parse import unquote, urlsplit


REPO_ROOT = Path(__file__).resolve().parents[1]


class DocsLayoutTests(unittest.TestCase):
    def test_repository_markdown_links_resolve_locally(self) -> None:
        ignored_directories = {".git", ".runtime", ".venv", "__pycache__", "node_modules", "site-packages"}
        markdown_files = []
        for directory, subdirectories, filenames in os.walk(REPO_ROOT):
            subdirectories[:] = [name for name in subdirectories if name not in ignored_directories]
            markdown_files.extend(Path(directory) / name for name in filenames if name.endswith(".md"))

        link_pattern = re.compile(r"(?<!!)\[[^\]]*\]\(([^)]+)\)")
        for markdown_file in markdown_files:
            text = markdown_file.read_text(encoding="utf-8")
            for target in link_pattern.findall(text):
                target = target.strip().split(maxsplit=1)[0].strip("<>")
                parsed = urlsplit(target)
                if not parsed.path or parsed.scheme or target.startswith("//"):
                    continue
                destination = (markdown_file.parent / unquote(parsed.path)).resolve()
                with self.subTest(file=markdown_file.relative_to(REPO_ROOT), target=target):
                    self.assertTrue(destination.exists(), f"Missing local Markdown link target: {target}")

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
                self.assertIn("macOS 14", instructions)
                self.assertNotIn("resolver-deployment.md", instructions)

        self.assertFalse((REPO_ROOT / "docs/resolver-deployment.md").exists())
        self.assertFalse((REPO_ROOT / "server/upstream_main.go").exists())
