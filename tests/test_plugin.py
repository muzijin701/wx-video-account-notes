import json
import tomllib
import unittest
from pathlib import Path


PLUGIN = Path(__file__).resolve().parents[1] / "plugin"


class PluginTests(unittest.TestCase):
    def test_plugin_package_contains_only_the_client_distribution(self) -> None:
        manifest = json.loads((PLUGIN / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["$schema"], "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json")
        self.assertEqual(manifest["name"], "wx-video-account-notes")
        interface = manifest["extensions"]["com.openai"]["interface"]
        self.assertEqual(interface["displayName"], manifest["name"])

        claude = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(claude["name"], manifest["name"])
        self.assertEqual(claude["version"], manifest["version"])
        author = {"name": "muzijin701", "url": "https://github.com/muzijin701"}
        self.assertEqual(manifest["author"], author)
        self.assertEqual(claude["author"], author)
        for relative in (".cursor-plugin", ".grok-plugin", ".codex-plugin", "server", "docs", "tests",
                         "skills/wx-video-account-notes/runtime/resolver_config.json"):
            self.assertFalse((PLUGIN / relative).exists(), relative)

        pyproject = tomllib.loads((PLUGIN / "skills/wx-video-account-notes/pyproject.toml").read_text(encoding="utf-8"))
        self.assertEqual(pyproject["project"]["version"], manifest["version"])

        for name in ("README.md", "README.en.md"):
            self.assertTrue((PLUGIN / name).is_file(), name)

    def test_plugin_declares_bundled_logo_variants(self) -> None:
        manifest = json.loads((PLUGIN / "plugin.json").read_text(encoding="utf-8"))
        interface = manifest["extensions"]["com.openai"]["interface"]
        claude = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(interface["composerIcon"], "./assets/logo.png")
        self.assertEqual(interface["logo"], "./assets/logo.png")
        self.assertEqual(interface["logoDark"], "./assets/logo-dark.png")
        self.assertEqual(claude["icon"], "./assets/logo.png")
        for relative in (interface["logo"], interface["logoDark"]):
            with self.subTest(asset=relative), (PLUGIN / relative).open("rb") as asset:
                self.assertEqual(asset.read(8), b"\x89PNG\r\n\x1a\n")
