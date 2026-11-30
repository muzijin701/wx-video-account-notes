import unittest
from pathlib import Path


SKILLS = Path(__file__).resolve().parents[1] / "plugin/skills"


class SkillTests(unittest.TestCase):
    def test_standalone_skill_package_and_explicit_invocation(self) -> None:
        (skill,) = SKILLS.iterdir()
        self.assertEqual(skill.name, "wx-video-account-notes")
        self.assertIn("disable-model-invocation: true", (skill / "SKILL.md").read_text(encoding="utf-8"))
        metadata = (skill / "agents/openai.yaml").read_text(encoding="utf-8")
        self.assertIn("allow_implicit_invocation: false", metadata)
        self.assertFalse((skill / "runtime/tests").exists())
        self.assertFalse((skill / "tests").exists())
