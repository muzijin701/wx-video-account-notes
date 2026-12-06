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
        bilingual_pairs = (
            ("README.md", "README.en.md"),
            ("CHANGELOG.md", "CHANGELOG.en.md"),
            ("GLOSSARY.md", "GLOSSARY.en.md"),
            ("docs/README.md", "docs/README.en.md"),
            ("docs/test-cases.md", "docs/test-cases.en.md"),
            ("docs/agents/domain.md", "docs/agents/domain.en.md"),
            ("docs/agents/issue-tracker.md", "docs/agents/issue-tracker.en.md"),
            ("docs/agents/triage-labels.md", "docs/agents/triage-labels.en.md"),
            ("tests/README.md", "tests/README.en.md"),
        )
        for zh_name, en_name in bilingual_pairs:
            zh_path = REPO_ROOT / zh_name
            en_path = REPO_ROOT / en_name
            with self.subTest(pair=(zh_name, en_name)):
                self.assertTrue(zh_path.is_file(), zh_name)
                self.assertTrue(en_path.is_file(), en_name)
                self.assertIn(f"({en_path.name})", zh_path.read_text(encoding="utf-8"))
                self.assertIn(f"({zh_path.name})", en_path.read_text(encoding="utf-8"))

    def test_core_docs_links_ci_badge_and_renamed_images(self) -> None:
        self.assertTrue((REPO_ROOT / ".github/workflows/ci.yml").is_file())
        self.assertFalse((REPO_ROOT / ".github/workflows/tests.yml").exists())
        for image in ("docs/images/usage-flow.png", "docs/images/output-artifacts.png"):
            self.assertTrue((REPO_ROOT / image).is_file(), image)
        for old_image in ("docs/images/使用过程.png", "docs/images/产物.png"):
            self.assertFalse((REPO_ROOT / old_image).exists(), old_image)

        expected_links = {
            "README.md": (
                "(docs/README.md)",
                "(CHANGELOG.md)",
                "actions/workflows/ci.yml/badge.svg",
                "actions/workflows/ci.yml",
                "(docs/images/usage-flow.png)",
                "(docs/images/output-artifacts.png)",
            ),
            "README.en.md": (
                "(docs/README.en.md)",
                "(CHANGELOG.en.md)",
                "actions/workflows/ci.yml/badge.svg",
                "actions/workflows/ci.yml",
                "(docs/images/usage-flow.png)",
                "(docs/images/output-artifacts.png)",
            ),
            "docs/README.md": ("(../README.md)", "(../tests/README.md)", "(test-cases.md)", "(../GLOSSARY.md)"),
            "docs/README.en.md": ("(../README.en.md)", "(../tests/README.en.md)", "(test-cases.en.md)", "(../GLOSSARY.en.md)"),
            "docs/test-cases.md": ("(../tests/README.md)",),
            "docs/test-cases.en.md": ("(../tests/README.en.md)",),
            "tests/README.md": ("(../docs/README.md#本地开发)", "(../.github/workflows/ci.yml)", "(../docs/test-cases.md)"),
            "tests/README.en.md": ("(../docs/README.en.md#local-development)", "(../.github/workflows/ci.yml)", "(../docs/test-cases.en.md)"),
            "docs/agents/domain.md": ("(../../GLOSSARY.md)",),
            "docs/agents/domain.en.md": ("(../../GLOSSARY.en.md)",),
            "docs/agents/issue-tracker.md": ("(triage-labels.md)",),
            "docs/agents/issue-tracker.en.md": ("(triage-labels.en.md)",),
            "docs/agents/triage-labels.md": ("(issue-tracker.md)",),
            "docs/agents/triage-labels.en.md": ("(issue-tracker.en.md)",),
        }
        for filename, snippets in expected_links.items():
            text = (REPO_ROOT / filename).read_text(encoding="utf-8")
            with self.subTest(file=filename):
                for snippet in snippets:
                    self.assertIn(snippet, text)

        for filename in ("README.md", "README.en.md", "tests/README.md", "tests/README.en.md"):
            text = (REPO_ROOT / filename).read_text(encoding="utf-8")
            with self.subTest(no_stale_ci=filename):
                self.assertNotIn("tests.yml", text)
                self.assertNotIn("../README.md#本地开发", text)

    def test_installation_guides_use_public_marketplace(self) -> None:
        for removed in (".claude-plugin/marketplace.json", ".agents", ".grok-plugin", ".cursor-plugin", ".github/plugin"):
            self.assertFalse((REPO_ROOT / removed).exists(), removed)

        for filename in ("README.md", "README.en.md"):
            with self.subTest(file=filename):
                instructions = (REPO_ROOT / filename).read_text(encoding="utf-8")
                self.assertIn("https://github.com/muzijin701/agent-plugin-marketplace", instructions)
                self.assertLess(instructions.index("skills add "), instructions.index("agent-plugin-marketplace"))
                self.assertIn("skills update wx-video-account-notes -g", instructions)
                for cli, action, suffix in (
                    ("codex", "add", "@agent-plugin-marketplace"),
                    ("claude", "install", "@agent-plugin-marketplace"),
                    ("copilot", "install", "@agent-plugin-marketplace"),
                    ("grok", "install", ""),
                ):
                    self.assertIn(f"`{cli} plugin marketplace add muzijin701/agent-plugin-marketplace`", instructions)
                    self.assertIn(f"`{cli} plugin {action} wx-video-account-notes{suffix}`", instructions)
                self.assertIn("agy plugin install https://github.com/muzijin701/wx-video-account-notes", instructions)
                self.assertIn("macOS 14", instructions)
                self.assertNotIn("resolver-deployment.md", instructions)

        self.assertFalse((REPO_ROOT / "docs/resolver-deployment.md").exists())
        self.assertFalse((REPO_ROOT / "server/upstream_main.go").exists())
