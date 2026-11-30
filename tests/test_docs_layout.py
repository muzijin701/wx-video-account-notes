import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from urllib.parse import unquote, urlsplit


REPO_ROOT = Path(__file__).resolve().parents[1]


def repository_markdown(root: Path) -> list[Path]:
    paths = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "*.md"], cwd=root,
    )
    candidates = [root / os.fsdecode(path) for path in paths.split(b"\0") if path]
    return [path for path in candidates if path.is_file()]


class DocsLayoutTests(unittest.TestCase):
    def test_repository_markdown_links_resolve_locally(self) -> None:
        link_pattern = re.compile(r"(?<!!)\[[^\]]*\]\(([^)]+)\)")
        for markdown_file in repository_markdown(REPO_ROOT):
            text = markdown_file.read_text(encoding="utf-8")
            for target in link_pattern.findall(text):
                target = target.strip().split(maxsplit=1)[0].strip("<>")
                parsed = urlsplit(target)
                if not parsed.path or parsed.scheme or target.startswith("//"):
                    continue
                destination = (markdown_file.parent / unquote(parsed.path)).resolve()
                with self.subTest(file=markdown_file.relative_to(REPO_ROOT), target=target):
                    self.assertTrue(destination.exists(), f"Missing local Markdown link target: {target}")

    def test_markdown_selection_includes_new_docs_and_excludes_ignored_drafts(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.check_output(["git", "init", "-q"], cwd=root)
            (root / ".gitignore").write_text("tmp_*/\n", encoding="utf-8")
            (root / "tmp_drafts").mkdir()
            (root / "docs").mkdir()
            for file in ("README.md", "docs/新文档.md", "tmp_drafts/note.md"):
                (root / file).write_text("# Fixture\n", encoding="utf-8")
            subprocess.check_output(["git", "add", "--", "README.md"], cwd=root)
            self.assertEqual(set(repository_markdown(root)), {root / "README.md", root / "docs/新文档.md"})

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
