"""내보내는 파일(스킬 문서·지시문 묶음·코드 묶음)에 사고 기록이 쌓이지 않게.

고칠 때마다 「12-07 ○○학: …」처럼 날짜·과목·사례를 주석과 문구에 적어 왔다. 모델은 그 코드를 열어 읽으므로
지난 측정 과목의 내용이 다음 덱의 힌트가 되고, 스킬이 특정 과목 쪽으로 기운다. 사고 기록은 plans/ 에만 둔다.
여기서는 날짜 꼬리표(MM-DD)만 잰다 — 낱말 목록으로 과목을 막지 않는다."""
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import build_onefile  # noqa: E402

DOCS = ["SKILL.md", "reference/format.md", "reference/craft.md", "reference/deck-json.md"]
# 2026-11-30 같은 온전한 날짜(문서 판 표시)는 두고, 앞뒤가 숫자가 아닌 「12-07」 꼴만
DATED = re.compile(r"(?<![\d-])1[012]-[0-3]\d(?![\d])")


class ShippedClean(unittest.TestCase):
    def test_no_dated_incident_notes(self):
        found = []
        for rel in sorted(set(build_onefile.PACKED) | set(DOCS)):
            with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
                for i, line in enumerate(f, 1):
                    if DATED.search(line):
                        found.append(f"{rel}:{i}: {line.strip()[:80]}")
        self.assertEqual(found, [], "사고 기록은 plans/ 로 옮기고 여기엔 까닭만:\n" + "\n".join(found))


if __name__ == "__main__":
    unittest.main()
