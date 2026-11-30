from __future__ import annotations

import json
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


class LegacyMarketplaceTests(unittest.TestCase):
    def test_legacy_marketplace_points_to_client_plugin(self) -> None:
        catalog = json.loads((REPO_ROOT / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
        (entry,) = catalog["plugins"]
        self.assertEqual(catalog["name"], "wx-video-account-notes-dev")
        self.assertEqual(entry["name"], "wx-video-account-notes")
        self.assertEqual(entry["source"], "./plugin")
        for removed in (".agents", ".grok-plugin", ".cursor-plugin", ".github/plugin"):
            self.assertFalse((REPO_ROOT / removed).exists(), removed)
