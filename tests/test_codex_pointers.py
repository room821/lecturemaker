"""Codex 길잡이(.codex-plugin/skills/<이름>/SKILL.md)가 맨 위 SKILL.md 의 이름·설명과 같은지.

SKILL.md 설명을 고치고 길잡이를 다시 만들지 않으면 Codex 에서만 옛 설명으로 스킬을 고른다."""
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class CodexPointers(unittest.TestCase):
    def test_pointers_match_skill_md(self):
        r = subprocess.run(
            [sys.executable, os.path.join(ROOT, "scripts", "sync_codex_skills.py"), "--check"],
            capture_output=True, text=True,
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
