import json
import tempfile
import unittest
from pathlib import Path

from scripts.extract_release_notes import check_versions, extract_section, release_notes


class ReleaseNotesTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def test_extracts_only_requested_version_in_chinese_then_english(self) -> None:
        for filename, body in (
            ("CHANGELOG.md", "### 新功能\n\n- 中文条目"),
            ("CHANGELOG.en.md", "### Features\n\n- English entry"),
        ):
            (self.root / filename).write_text(
                f"# Changelog\n\n## [Unreleased]\n\n- Pending\n\n"
                f"## v0.3.0 (2026-12-01)\n\n{body}\n\n## v0.2.6\n\n- Older\n",
                encoding="utf-8",
            )
        self.assertEqual(
            release_notes(self.root, "v0.3.0"),
            "## 简体中文\n\n### 新功能\n\n- 中文条目\n\n## English\n\n### Features\n\n- English entry\n",
        )

    def test_rejects_missing_empty_and_duplicate_sections(self) -> None:
        path = self.root / "CHANGELOG.md"
        for text in (
            "## v0.3.00\n\n- Different tag\n",
            "## v0.3.0\n\n## v0.2.6\n\n- Older\n",
            "## v0.3.0\n\n- One\n\n## v0.3.0\n\n- Two\n",
        ):
            with self.subTest(text=text):
                path.write_text(text, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "exactly one nonempty section"):
                    extract_section(path, "v0.3.0")

    def test_checks_all_three_package_versions(self) -> None:
        manifests = ("plugin/plugin.json", "plugin/.claude-plugin/plugin.json")
        pyproject = "plugin/skills/wx-video-account-notes/pyproject.toml"
        for name in (*manifests, pyproject):
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
        for changed in (None, *manifests, pyproject):
            with self.subTest(changed=changed):
                for name in manifests:
                    version = "0.2.6" if name == changed else "0.3.0"
                    (self.root / name).write_text(json.dumps({"version": version}), encoding="utf-8")
                version = "0.2.6" if pyproject == changed else "0.3.0"
                (self.root / pyproject).write_text(f'[project]\nversion = "{version}"\n', encoding="utf-8")

                if changed is None:
                    check_versions(self.root, "v0.3.0")
                else:
                    with self.assertRaises(ValueError) as error:
                        check_versions(self.root, "v0.3.0")
                    self.assertIn(changed, str(error.exception))
