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
        json.dump({"pages": None, "scope": {"from": "자료", "topics": []},
                   "asked": {"text": "요청", "sets": [{"what": "주제", "slides": [1]}]}}, open(os.path.join(self.tmp, "gate.json"), "w"))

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


class FigureCollisions(unittest.TestCase):
    """그림(svg) 안에서 글끼리 겹침, 이름표가 점을 덮음, 상자가 그림 틀에 걸려 잘림 — 실제 브라우저로 잰다."""

    @classmethod
    def setUpClass(cls):
        cls.browser = find_browser()
        if not cls.browser:
            raise unittest.SkipTest("브라우저 없음")

    def over(self, svg):
        tmp = tempfile.mkdtemp()
        try:
            p = os.path.join(tmp, "d.html")
            open(p, "w", encoding="utf-8").write(
                "<!doctype html><html><head><meta charset='utf-8'></head><body>"
                '<section class="slide" style="width:1920px;height:1080px;position:relative;overflow:hidden;background:#fff">'
                f'<div style="width:1200px;margin:80px">{svg}</div></section></body></html>')
            m = gate.measure(p, self.browser)
        finally:
            shutil.rmtree(tmp)
        return [o for o in m[0]["over"] if o["what"] in ("overlap", "figclip")]

    def test_rotated_axis_title_touching_tick_labels(self):
        svg = ('<svg viewBox="0 0 1000 700" width="1000" height="700">'
               '<text x="112" y="330" font-size="31" text-anchor="end">2,000</text>'
               '<text x="50" y="315" font-size="34" text-anchor="middle" transform="rotate(-90 50 315)">떨어진 거리(km)</text></svg>')
        self.assertTrue(any("2,000" in o["text"] for o in self.over(svg)))

    def test_label_covering_a_point(self):
        svg = ('<svg viewBox="0 0 1000 700" width="1000" height="700">'
               '<circle cx="300" cy="300" r="10" fill="#222"/><text x="290" y="312" font-size="30">하와이섬</text></svg>')
        self.assertTrue(any("하와이섬" in o["text"] for o in self.over(svg)))

    def test_box_stroke_cut_by_figure_edge(self):
        svg = ('<svg viewBox="0 0 1000 700" width="1000" height="700">'
               '<rect x="0" y="200" width="275" height="120" fill="#fff" stroke="#0B5D5E" stroke-width="4"/>'
               '<rect x="800" y="200" width="300" height="120" fill="#fff" stroke="#0B5D5E" stroke-width="3"/></svg>')
        self.assertEqual(len([o for o in self.over(svg) if o["what"] == "figclip"]), 2)

    def test_clean_figure_passes(self):
        # 두 줄 이름표(줄끼리 맞닿음), 지도 끝에 걸친 자료 점, 떨어진 글 — 모두 결함 아님
        svg = ('<svg viewBox="0 0 1000 700" width="1000" height="700">'
               '<rect x="10" y="10" width="980" height="680" fill="none" stroke="#999" stroke-width="2"/>'
               '<text x="300" y="200" font-size="31" text-anchor="middle">변환 단층</text>'
               '<text x="300" y="232" font-size="31" text-anchor="middle">반대로 어긋남 — 지진</text>'
               '<circle cx="999" cy="400" r="4" fill="#b40"/><circle cx="500" cy="500" r="6" fill="#222"/>'
               '<text x="515" y="510" font-size="28">하와이</text>'
               '<text x="112" y="176" font-size="31" text-anchor="end">2,000</text>'
               '<text x="40" y="400" font-size="34" text-anchor="middle" transform="rotate(-90 40 400)">거리</text></svg>')
        self.assertEqual(self.over(svg), [])

    def test_judge_reports_collisions(self):
        m = [ok_slide(1), ok_slide(2)]
        m[1]["over"] = [{"what": "overlap", "tag": "svg", "text": "2,000 / 떨어진 거리"},
                        {"what": "figclip", "tag": "rect", "text": ""}]
        probs = [p for p in gate.judge(m, FRAME) if p[0] == 1 and p[1] == 2]
        self.assertTrue(any("G6" in msg and "겹" in msg for _, _, msg in probs))
        self.assertTrue(any("G6" in msg and "그림 틀" in msg for _, _, msg in probs))


if __name__ == "__main__":
    unittest.main()


def text_slide(*lines):
    return {"w": 1920, "h": 1080, "spans": [span(t, 0.05, 0.2 + i * 0.1, 0.031) for i, t in enumerate(lines)], "over": []}


def topics(n, where="수업"):
    return [{"topic": f"주제{i}", "where": where} for i in range(n)]


class Scope(unittest.TestCase):
    """G0 범위: 계획표의 다룰 범위를 gate.json scope 에 적고, 넣는다고 한 주제가 정말 장에 있는지 대 본다."""

    def codes(self, scope, slides):
        return [(c, msg) for c, _, msg in gate.scope_check({"scope": scope} if scope is not None else {}, slides)]

    def test_missing_scope_blocks(self):
        out = self.codes(None, [text_slide("아무 글")])
        self.assertTrue(any(c == 1 and "scope" in m for c, m in out))

    def test_too_few_topics_without_material(self):
        sc = {"from": "통념", "topics": topics(5)}
        slides = [text_slide(*[f"주제{i}" for i in range(5)])]
        self.assertTrue(any(c == 1 and "주제 5개" in m for c, m in self.codes(sc, slides)))

    def test_material_scope_may_be_short(self):
        sc = {"from": "자료", "topics": topics(4)}
        slides = [text_slide(*[f"주제{i}" for i in range(4)])]
        self.assertEqual([c for c, _ in self.codes(sc, slides) if c == 1], [])

    def test_promised_topic_absent_from_slides(self):
        sc = {"from": "통념", "topics": topics(8) + [{"topic": "선구 학자", "keys": ["이수광", "한백겸"], "where": "읽기"}]}
        slides = [text_slide(*[f"주제{i}" for i in range(8)])]
        out = self.codes(sc, slides)
        self.assertTrue(any(c == 1 and "선구 학자" in m for c, m in out))

    def test_key_match_ignores_spacing(self):
        sc = {"from": "통념", "topics": topics(8) + [{"topic": "선구 학자", "keys": ["이수광", "한백겸"], "where": "읽기"}]}
        slides = [text_slide(*[f"주제{i}" for i in range(8)]), text_slide("한 백겸의 역사 지리")]
        self.assertEqual([m for c, m in self.codes(sc, slides) if c == 1], [])

    def test_drop_needs_request_or_material(self):
        base = topics(8)
        slides = [text_slide(*[f"주제{i}" for i in range(8)])]
        guessed = self.codes({"from": "통념", "topics": base + [{"topic": "추론", "where": "뺌", "why": "다음 주차"}]}, slides)
        self.assertTrue(any(c == 1 and "추론" in m and "근거" in m for c, m in guessed))      # 짐작한 「다음 주차」
        asked = self.codes({"from": "통념", "topics": base + [{"topic": "추론", "where": "뺌", "why": "「추론은 빼 줘」", "by": "요청"}]}, slides)
        self.assertEqual([m for c, m in asked if c == 1], [])
        syllabus = self.codes({"from": "통념", "topics": base + [{"topic": "추론", "where": "뺌", "why": "강의계획서 11주차", "by": "자료"}]}, slides)
        self.assertEqual([m for c, m in syllabus if c == 1], [])

    def test_bad_where(self):
        out = self.codes({"from": "통념", "topics": topics(8) + [{"topic": "x", "where": "나중"}]},
                         [text_slide(*[f"주제{i}" for i in range(8)], "x")])
        self.assertTrue(any(c == 1 and "where" in m for c, m in out))


class Asked(unittest.TestCase):
    """G0 요청: 요청이 정한 것마다 그것이 드러난 장을 적게 하고, 장 수를 [요청] 줄로 보여 준다."""

    def run_(self, asked, slides):
        probs, line = gate.asked_check({"asked": asked} if asked is not None else {}, slides)
        return [m for c, _, m in probs if c == 1], line

    def test_missing_asked_blocks(self):
        errs, _ = self.run_(None, [text_slide("x")])
        self.assertTrue(any("요청 없음" in m for m in errs))
        errs, _ = self.run_({"text": "요청", "sets": []}, [text_slide("x")])
        self.assertTrue(any("요청 없음" in m for m in errs))

    def test_set_without_slides_blocks(self):
        errs, _ = self.run_({"text": "요청", "sets": [{"what": "수업 꼴", "slides": []}, {"what": "주제", "slides": [9]}]},
                            [text_slide("x"), text_slide("y")])
        self.assertEqual(len(errs), 2)

    def test_keys_must_be_on_listed_slides(self):
        sl = [text_slide("개념"), text_slide("항공 산업 분석")]
        errs, _ = self.run_({"text": "요청", "sets": [{"what": "꼴", "slides": [1], "keys": ["산업분석"]}]}, sl)
        self.assertTrue(errs)
        errs, line = self.run_({"text": "요청", "sets": [{"what": "꼴", "slides": [2], "keys": ["산업 분석"]}]}, sl)
        self.assertEqual(errs, [])
        self.assertIn("꼴 1/2장", line)


class DeckScope(unittest.TestCase):
    """빌더 길: gate.json 에 scope 가 없으면 deck.json scope 를 읽어 같은 범위 검사를 건다."""

    def test_reads_deck_scope(self):
        tmp = tempfile.mkdtemp()
        try:
            p = os.path.join(tmp, "deck.json")
            deck = {"slides": [{}, {}, {"after": True}],
                    "scope": [{"topic": "가", "slides": [1]}, {"topic": "나", "slides": [3]}, {"topic": "다", "out": "다음 주차에서"}]}
            json.dump(deck, open(p, "w", encoding="utf-8"), ensure_ascii=False)
            sc = gate.deck_scope(p)
            self.assertEqual(sc["from"], "통념")
            self.assertEqual([t["where"] for t in sc["topics"]], ["수업", "읽기", "뺌"])
            msgs = [m for c, _, m in gate.scope_check({"scope": sc}, [text_slide("x")]) if c == 1]
            self.assertTrue(any("주제 3개" in m for m in msgs))          # 자료 없이 3개뿐
            self.assertTrue(any("「다」 를 뺀 근거" in m for m in msgs))   # 요청·자료 근거 없이 뺌
            self.assertFalse(any("장에 없음" in m for m in msgs))         # 장 번호는 빌더가 대 봄
        finally:
            shutil.rmtree(tmp)
