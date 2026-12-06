import unittest
from pathlib import Path


SKILLS = Path(__file__).resolve().parents[1] / "plugin/skills"


class SkillTests(unittest.TestCase):
    def test_standalone_skill_package_and_explicit_invocation(self) -> None:
        (skill,) = SKILLS.iterdir()
        self.assertEqual(skill.name, "wx-video-account-notes")
        skill_text = (skill / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("disable-model-invocation: true", skill_text)
        self.assertIn("元宝登录", skill_text)
        self.assertIn("login.ps1", skill_text)
        self.assertIn("login.sh", skill_text)
        self.assertNotIn("resolver_config.json", skill_text)
        self.assertNotIn("WX_VIDEO_ACCOUNT_RESOLVE_API", skill_text)
        metadata = (skill / "agents/openai.yaml").read_text(encoding="utf-8")
        self.assertRegex(metadata, r'(?m)^  default_prompt: "[^"\n]*\$wx-video-account-notes[^"\n]*"$')
        self.assertIn("allow_implicit_invocation: false", metadata)
        self.assertFalse((skill / "runtime/tests").exists())
        self.assertFalse((skill / "tests").exists())
