"""gate.py: 넘길 교안(final/slides.html)을 만드는 유일한 문.

바닥(floor_check: 교재 그림·그림 속 말·교과서 대조·교재 오기·형식) 위에
G5 본보기 닮음(틀 실측과 대조), G6 렌더 측정(넘침·잘림·작은 글자), G7 눈 검수 기록을 건다.
어느 하나라도 못 넘으면 final/ 은 없다(이전 회차 것도 지운다).
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import gate  # noqa: E402
from shoot_figs import find_browser  # noqa: E402

FRAME = {
    "chrome": {"page_number": {"box": [0.92, 0.94, 0.93, 0.97], "size": 0.025, "color": "#2457A7", "share": 0.94},
               "running_head": {"box": [0.08, 0.06, 0.21, 0.09], "size": 0.026, "color": "#142B4A", "share": 0.8, "texts": ["Physics 4"]},
               "marks": []},
    "type": {"title": 0.067, "body": 0.031, "min": 0.024, "px1080": {"title": 72, "body": 33, "min": 26}},
    "density": {"chars": {"p10": 80, "median": 120, "p90": 210, "text_slides": 29}, "ink": {"p10": 0.06, "median": 0.1, "p90": 0.18}},
    "parts": {}, "sequence": [],
}


def span(t, x0, y0, size, x1=None, y1=None, color="rgb(20, 43, 74)"):
    return {"t": t, "box": [x0, y0, x1 or x0 + 0.1, y1 or y0 + size * 1.2], "size": size, "color": color}


def ok_slide(n, body=None):
    sp = [span("Physics 4", 0.08, 0.06, 0.026), span(str(n), 0.92, 0.94, 0.025), span("Title here", 0.05, 0.15, 0.067)]
    sp += body if body is not None else [span("본문 글이 여기 있어요 " * 4, 0.05, 0.4, 0.031)]
    return {"w": 1920, "h": 1080, "spans": sp, "over": []}


class Judge(unittest.TestCase):
    def codes(self, measure, frame=FRAME):
        return [p for p in gate.judge(measure, frame)]

    def test_clean_passes(self):
        self.assertEqual([p for p in self.codes([ok_slide(i) for i in range(1, 5)]) if p[0] == 1], [])

    def test_small_text_fails_against_reference_min(self):
        m = [ok_slide(i) for i in range(1, 5)]
        m[2]["spans"].append(span("아주 작은 글씨로 쓴 긴 설명 " * 6, 0.05, 0.7, 0.012))
        probs = self.codes(m)
        self.assertTrue(any(c == 1 and "G5" in msg and "작" in msg for c, n, msg in probs))

    def test_missing_page_numbers_fail(self):
        m = [ok_slide(i) for i in range(1, 6)]
        for s in m[1:]:
            s["spans"] = [x for x in s["spans"] if not x["t"].isdigit()]
        probs = self.codes(m)
        self.assertTrue(any(c == 1 and "쪽 번호" in msg for c, n, msg in probs))

    def test_missing_running_head_fails(self):
        m = [ok_slide(i) for i in range(1, 6)]
        for s in m:
            s["spans"] = [x for x in s["spans"] if x["t"] != "Physics 4"]
        self.assertTrue(any(c == 1 and "머리줄" in msg for c, n, msg in self.codes(m)))

    def test_too_dense_slide_fails(self):
        m = [ok_slide(i) for i in range(1, 4)]
        m[1]["spans"].append(span("가" * 400, 0.05, 0.5, 0.031))
        probs = self.codes(m)
        self.assertTrue(any(c == 1 and n == 2 and "글" in msg for c, n, msg in probs))

    def test_overflow_and_clip_fail(self):
        m = [ok_slide(i) for i in range(1, 3)]
        m[1]["over"] = [{"what": "out", "tag": "DIV", "text": "넘친 글"}, {"what": "clip", "tag": "P", "text": "잘린 글"}]
        probs = [p for p in self.codes(m) if p[0] == 1 and p[1] == 2]
        self.assertTrue(any("G6" in msg and "넘" in msg for _, _, msg in probs))
        self.assertTrue(any("G6" in msg and "잘" in msg for _, _, msg in probs))

    def test_no_reference_uses_marked_default_floor(self):
        m = [ok_slide(i) for i in range(1, 3)]
        m[0]["spans"].append(span("작은 글 " * 10, 0.05, 0.7, 0.012))
        probs = self.codes(m, frame=None)
        self.assertTrue(any(c == 1 and "[통념]" in msg for c, n, msg in probs))
        self.assertFalse(any("쪽 번호" in msg for _, _, msg in probs))  # 본보기 없으면 머리·꼬리는 안 봄


class Legible(unittest.TestCase):
    """본보기와 상관없이 읽히는 장인지: 빈 그림 자리, 글자·바탕 대비, 표 크기·비율."""

    def probs(self, m, frame=None):
        return gate.judge(m, frame)

    def test_placeholder_box_blocks(self):
        for label in ("그림 넣을 자리", "Figure to add", "사진 들어갈 자리"):
            m = [ok_slide(i) for i in range(1, 4)]
            m[1]["spans"].append(span(label, 0.3, 0.5, 0.03))
            self.assertTrue(any(c == 1 and n == 2 and "그림 자리" in msg for c, n, msg in self.probs(m)), label)
        m = [ok_slide(i) for i in range(1, 4)]
        m[1]["spans"].append(span("그림에서 오른쪽 자리를 봐요", 0.3, 0.5, 0.03))
        self.assertFalse(any("그림 자리" in msg for _, _, msg in self.probs(m)))

    def test_low_contrast_blocks(self):
        m = [ok_slide(i) for i in range(1, 3)]
        low = dict(span("옅은 회색 설명 글", 0.05, 0.6, 0.026), fg="rgb(190, 190, 190)", bg="rgb(255, 255, 255)")
        m[1]["spans"].append(low)
        self.assertTrue(any(c == 1 and n == 2 and "대비" in msg for c, n, msg in self.probs(m)))
        ok = dict(low, fg="rgb(82, 82, 91)")
        m[1]["spans"][-1] = ok
        self.assertFalse(any("대비" in msg for _, _, msg in self.probs(m)))

    def test_large_text_needs_less_contrast(self):
        m = [ok_slide(i) for i in range(1, 3)]
        m[1]["spans"].append(dict(span("큰 제목", 0.05, 0.2, 0.05), fg="rgb(130, 130, 130)", bg="rgb(255, 255, 255)"))  # 3.9:1
        self.assertFalse(any("대비" in msg for _, _, msg in self.probs(m)))

    def test_translucent_text_and_color_mix(self):
        self.assertLess(gate.contrast("rgba(0, 0, 0, 0.3)", "rgb(255, 255, 255)"), 3)
        self.assertGreater(gate.contrast("rgb(17, 17, 17)", "color(srgb 0.96 0.95 0.95)"), 15)
        self.assertIsNone(gate.contrast("rgb(0, 0, 0)", "oklch(0.9 0.1 30)"))

    def test_no_background_known_is_skipped(self):
        m = [ok_slide(i) for i in range(1, 3)]
        m[1]["spans"].append(dict(span("사진 위 글", 0.05, 0.6, 0.026), fg="rgb(200, 200, 200)", bg=None))
        self.assertFalse(any("대비" in msg for _, _, msg in self.probs(m)))

    def test_sentence_table_blocks_numeric_does_not(self):
        m = [ok_slide(i) for i in range(1, 3)]
        m[1]["tables"] = [[15, 12]]  # 문장 칸 12개
        self.assertTrue(any(c == 1 and n == 2 and "문장 칸 12" in msg for c, n, msg in self.probs(m)))
        m[1]["tables"] = [[60, 0]]  # 큰 숫자 계산표
        self.assertFalse(any("문장 칸" in msg for _, _, msg in self.probs(m)))

    def test_table_heavy_deck_warns(self):
        m = [ok_slide(i) for i in range(1, 11)]
        for s in m[1:5]:
            s["tables"] = [[12, 2]]
        ps = [p for p in self.probs(m) if "표 있는 장" in p[2]]
        self.assertTrue(ps and ps[0][0] == 0)
        for s in m[2:5]:
            s["tables"] = []
        self.assertFalse(any("표 있는 장" in msg for _, _, msg in self.probs(m)))


class Review(unittest.TestCase):
    def test_review_must_match_current_draft(self):
        tmp = tempfile.mkdtemp()
        try:
            draft = os.path.join(tmp, "draft.html")
            open(draft, "w").write("<html>a</html>")
            self.assertIn("없음", gate.review_problem(tmp, draft) or "")
            sha = hashlib.sha256(open(draft, "rb").read()).hexdigest()
            rv = {"draft_sha256": sha, "checks": {k: True for k in gate.REVIEW_ITEMS}, "notes": ""}
            json.dump(rv, open(os.path.join(tmp, "review.json"), "w"))
            self.assertIsNone(gate.review_problem(tmp, draft))
            open(draft, "w").write("<html>b</html>")
            self.assertIn("바뀜", gate.review_problem(tmp, draft))
        finally:
            shutil.rmtree(tmp)

    def test_review_item_false_blocks(self):
        tmp = tempfile.mkdtemp()
        try:
            draft = os.path.join(tmp, "draft.html")
            open(draft, "w").write("x")
            sha = hashlib.sha256(b"x").hexdigest()
            checks = {k: True for k in gate.REVIEW_ITEMS}
            checks[gate.REVIEW_ITEMS[0]] = False
            json.dump({"draft_sha256": sha, "checks": checks}, open(os.path.join(tmp, "review.json"), "w"))
            self.assertIn(gate.REVIEW_ITEMS[0], gate.review_problem(tmp, draft))
        finally:
            shutil.rmtree(tmp)


@unittest.skipUnless(find_browser(), "브라우저 없음")
class EndToEnd(unittest.TestCase):
    """실제 브라우저로 재고 final/ 계약을 본다."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.work = os.path.join(self.tmp, "work")
        json.dump({"pages": None}, open(os.path.join(self.tmp, "gate.json"), "w"))

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def deck(self, body_px=40, extra=""):
        sl = lambda n, inner: (f'<section class="slide" style="width:1920px;height:1080px;position:relative;overflow:hidden;background:#fff">'
                               f'<h2 style="font-size:72px;margin:80px">제목 {n}</h2><p style="font-size:{body_px}px;margin:0 80px">{inner}</p></section>')
        html = ("<!doctype html><html><head><meta charset='utf-8'><title>t</title></head><body>"
                + sl(1, "첫 장 본문 글이에요.") + sl(2, "둘째 장 본문 글이에요." + extra) + "</body></html>")
        p = os.path.join(self.tmp, "draft.html")
        open(p, "w", encoding="utf-8").write(html)
        return p

    def run_gate(self, draft):
        env = dict(os.environ, LECTURE_NO_SHOOT="1")
        return subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "gate.py"), draft, os.path.join(self.tmp, "gate.json"), "--work", self.work],
                              capture_output=True, text=True, env=env, timeout=180)

    def test_needs_review_then_writes_final(self):
        d = self.deck()
        r = self.run_gate(d)
        self.assertEqual(r.returncode, 5, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.work, "final")))
        sha = hashlib.sha256(open(d, "rb").read()).hexdigest()
        json.dump({"draft_sha256": sha, "checks": {k: True for k in gate.REVIEW_ITEMS}}, open(os.path.join(self.work, "review.json"), "w"))
        r = self.run_gate(d)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(os.path.exists(os.path.join(self.work, "final", "slides.html")))
        rep = json.load(open(os.path.join(self.work, "gate-report.json")))
        self.assertTrue(rep["pass"])

    def test_failure_removes_old_final(self):
        os.makedirs(os.path.join(self.work, "final"))
        open(os.path.join(self.work, "final", "slides.html"), "w").write("old")
        d = self.deck(body_px=10)  # 통념 하한(24px)보다 작은 본문
        r = self.run_gate(d)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.work, "final")))
        self.assertIn("G5", r.stdout)

    def test_builder_path_runs_builder_then_gates(self):
        deck = os.path.join(ROOT, "examples", "decks", "concept", "deck.json")
        r = self.run_gate(deck)
        self.assertEqual(r.returncode, 5, r.stdout + r.stderr)   # 빌더 통과, G5·G6 통과, 눈 검수 기록만 남음
        self.assertIn("바닥(빌더)", r.stdout)
        self.assertIn("[통념]", r.stdout)                        # 잰 근거 없는 글자 수는 알림만

    def test_overflowing_text_is_caught(self):
        d = self.deck(extra="<br>" * 60 + "끝")
        r = self.run_gate(d)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("G6", r.stdout)


if __name__ == "__main__":
    unittest.main()
