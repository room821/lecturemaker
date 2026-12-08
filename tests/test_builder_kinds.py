"""빌더(build_deck.py) 시험: 화면 글의 수식 원문, 안 읽히는 그림의 대안 계산, 새 장 종류(stat·contrast·statement).

    python3 -W ignore -m unittest discover -s tests
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def build(edit=None, prep=None, env_shoot=False):
    """본보기 덱(examples/deck-json)을 복사해 고친 뒤 빌더를 돌린다 → (stdout, html, 종료 코드). 손그림 찍기는 env_shoot 일 때만(느림)."""
    tmp = tempfile.mkdtemp()
    try:
        d = os.path.join(tmp, "d")
        shutil.copytree(os.path.join(ROOT, "examples", "deck-json"), d)
        deck = json.load(open(os.path.join(d, "deck.json"), encoding="utf-8"))
        if prep:
            prep(d)
        if edit:
            edit(deck)
        json.dump(deck, open(os.path.join(d, "deck.json"), "w", encoding="utf-8"), ensure_ascii=False)
        env = dict(os.environ, LECTURE_NO_SHOOT="0" if env_shoot else "1")
        r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "build_deck.py"), "deck.json", "out.html"],
                           cwd=d, capture_output=True, text=True, env=env)
        html = open(os.path.join(d, "out.html"), encoding="utf-8").read() if os.path.exists(os.path.join(d, "out.html")) else ""
        return r.stdout + r.stderr, html, r.returncode
    finally:
        shutil.rmtree(tmp)


def lines_for(out, n):
    return [l for l in out.splitlines() if f" {n}장:" in l]


SCRIPT = ("결합에너지는 핵자를 떼어 놓는 데 드는 에너지이므로 질량 결손과 같은 양이에요. 그래서 핵자 하나당 결합에너지가 클수록 "
          "핵이 단단하고, 철 근처에서 가장 커요. 교재 표의 값으로 헬륨과 우라늄을 견주면 이 차이가 보여요. 앞 장의 질량 결손 식과 "
          "이어서, 이 장에서는 숫자 하나가 무엇을 뜻하는지 읽는 법을 봐요. 결합에너지는 질량 결손을 에너지로 바꾼 값이라 두 값은 같은 양을 "
          "다르게 쓴 것이에요. 철보다 가벼운 핵은 합쳐질 때, 무거운 핵은 쪼개질 때 결합에너지가 커져 에너지가 나와요.")


def body_slide(kind, **kw):
    s = {"kind": kind, "kicker": "04 · 결합에너지", "title": "핵자 하나당 결합에너지",
         "lead": "핵자 하나당 결합에너지가 클수록 핵이 단단하므로, 철 근처 핵이 가장 안정해요.",
         "notes": ["결합에너지는 질량 결손을 에너지로 바꾼 값이라 두 값은 같은 양을 다르게 쓴 것이에요.",
                   "철보다 가벼운 핵은 합쳐질 때, 무거운 핵은 쪼개질 때 결합에너지가 커져 에너지가 나와요."],
         "script": SCRIPT, "say": "20–24분 · 교재 3.2 · 철이 왜 꼭대기인지 묻는다. 예상 답: 핵자 하나당 결합에너지가 가장 큼."}
    s.update(kw)
    return s


def insert(*slides, at=2):
    def edit(deck):
        deck.setdefault("pages", [1, 99])  # 교재 그림을 쓰는 덱은 다루는 쪽 범위가 있어야 함
        for k, s in enumerate(slides):
            deck["slides"].insert(at + k, s)
    return edit


# ---------- 2. 화면 글의 TeX 원문 ----------
class RawTexOnScreen(unittest.TestCase):
    """12-04 ChatGPT 16장: 표 칸에 \\Delta m, M_{nuc}, m_p,m_n 이 날것으로 보였다.
    빌더는 어디가 수식인지 짐작해 그리지 않고(「m_p,m_n」의 쉼표가 수식 안인지 밖인지 모름) 꼴 오류로 막고 고친 문장을 준다."""

    def table(self, cells):
        return body_slide("table", head=["양", "기호", "뜻"], rows=[["질량 결손", cells[0], "핵이 가벼워진 만큼"],
                                                                 ["핵 질량", cells[1], "핵자 질량 합보다 작음"]])

    def test_raw_tex_in_table_cell_is_error_with_fix(self):
        out, _, code = build(edit=insert(self.table(["\\Delta m", "M_{nuc}"])))
        self.assertEqual(code, 1)
        msg = "\n".join(lines_for(out, 3))
        self.assertIn("수식 원문", msg)
        self.assertIn("\\( \\Delta m \\)", msg)
        self.assertIn("\\( M_{nuc} \\)", msg)

    def test_subscripts_split_by_comma_each_wrapped(self):
        out, _, _ = build(edit=insert(self.table(["m_p,m_n", "\\( M \\)"])))
        msg = "\n".join(lines_for(out, 3))
        self.assertIn("\\( m_p \\),\\( m_n \\)", msg)

    def test_raw_tex_in_lead_and_notes_too(self):
        s = body_slide("explain", paras=["질량 결손은 핵자 질량의 합에서 핵 질량을 뺀 값이에요."])
        s["lead"] = "질량 결손 \\Delta m 이 클수록 핵이 단단하므로 결합에너지도 커요."
        out, _, code = build(edit=insert(s))
        self.assertEqual(code, 1)
        self.assertIn("수식 원문", "\n".join(lines_for(out, 3)))

    def test_dollar_tex_is_error_with_fix(self):
        out, _, _ = build(edit=insert(self.table(["$\\Delta m$", "\\( M \\)"])))
        msg = "\n".join(lines_for(out, 3))
        self.assertIn("\\( \\Delta m \\)", msg)

    def test_wrapped_tex_passes_and_renders(self):
        out, html, _ = build(edit=insert(self.table(["\\( \\Delta m \\)", "\\( M_{nuc} \\)"])))
        self.assertNotIn("수식 원문", out)
        self.assertRegex(html, r'data-tex="\s*\\Delta m\s*"')

    def test_example_deck_has_no_raw_tex(self):
        out, _, _ = build()
        self.assertNotIn("수식 원문", out)

    def test_doubled_backslash_paren_is_error(self):
        """12-05 ChatGPT 경제 대학원: 파이썬으로 deck.json 을 쓰며 역슬래시를 겹쳐 「\\\\(p_i\\\\)」.
        빌더가 수식 끝을 「p_i\\」로 잘라 학생 화면에 빨간 원문이 보였다."""
        out, _, code = build(edit=insert(self.table(["\\\\(p_i\\\\)", "\\( M \\)"])))
        self.assertEqual(code, 1)
        self.assertIn("역슬래시가 겹침", "\n".join(lines_for(out, 3)))

    def test_latex_newline_inside_math_is_not_doubled_backslash(self):
        out, _, _ = build(edit=insert(self.table(["\\( a \\\\ b \\)", "\\( M \\)"])))
        self.assertNotIn("역슬래시가 겹침", out)


# ---------- 3. 안 읽히는 그림: 빌더가 대안을 계산 ----------
def media_prep(w, h, need, box=(0.1, 0.2, 0.9, 0.6), page=5, text_boxes=None):
    def prep(d):
        from PIL import Image
        os.makedirs(os.path.join(d, "book"), exist_ok=True)
        Image.new("RGB", (w, h), (240, 240, 240)).save(os.path.join(d, "book", "p05-fig1.webp"), "WEBP")
        entry = {"file": "book/p05-fig1.webp", "width": w, "height": h, "from": "p5-fig1", "page": page,
                 "box": list(box), "show_min_px": need, "text_boxes": text_boxes or []}
        json.dump({"source": "교재.pdf", "unit": "page", "images": {str(page): [entry]}},
                  open(os.path.join(d, "book", "index.json"), "w", encoding="utf-8"), ensure_ascii=False)
    return prep


def fig_slide(**kw):
    s = body_slide("figure", img="book/p05-fig1.webp", caption="Co-60 붕괴 도식",
                   marks=[{"x": 0.3, "y": 0.5, "text": "베타 붕괴 뒤 들뜬 Ni-60"}, {"x": 0.7, "y": 0.5, "text": "감마선 두 개"}], terms=[])
    s.update(kw)
    return s


class UnreadableFigureAlternatives(unittest.TestCase):
    """12-04 ChatGPT 시험 네 번 중 세 번이 「그림 속 글자 안 읽힘」을 남긴 채 냈다. 문구가 「잘라 크게」뿐이라
    어디를 어떻게 자를지 모델이 정해야 했다 — 빌더가 들어갈 자리와 바로 돌릴 --crop 명령을 계산해 준다."""

    def test_wide_figure_gets_full_width_layout(self):
        # 2단(1060px)에는 안 읽히지만 본문 폭에는 들어가는 그림: 빌더가 그림을 위에 넓게 놓는다
        out, html, _ = build(prep=media_prep(2400, 500, 1300), edit=insert(fig_slide()))
        self.assertNotIn("안 읽힘", out)
        self.assertIn("fig-wide", html)

    def test_too_big_figure_gets_crop_commands(self):
        out, _, code = build(prep=media_prep(1600, 1000, 1500), edit=insert(fig_slide()))
        self.assertEqual(code, 2)
        msg = "\n".join(lines_for(out, 3))
        self.assertIn("안 읽힘", msg)
        crops = re.findall(r"--crop 5:([\d.]+),([\d.]+),([\d.]+),([\d.]+)", msg)
        self.assertGreaterEqual(len(crops), 2)
        self.assertIn("extract_media.py 교재.pdf --out book", msg)
        for x0, y0, x1, y1 in crops:  # 조각은 모두 원래 그림 영역 안
            x0, y0, x1, y1 = map(float, (x0, y0, x1, y1))
            self.assertTrue(0.1 - 1e-6 <= x0 < x1 <= 0.9 + 1e-6, (x0, x1))
            self.assertTrue(0.2 - 1e-6 <= y0 < y1 <= 0.6 + 1e-6, (y0, y1))

    def test_crop_pieces_avoid_cutting_through_labels(self):
        # 그림 가운데(0.48~0.56)에 글자 상자가 있으면 그 위로 자르지 않는다
        tb = [[0.48, 0.1, 0.56, 0.2], [0.48, 0.6, 0.56, 0.7]]
        out, _, _ = build(prep=media_prep(1600, 400, 1500, box=(0.0, 0.0, 1.0, 0.25), text_boxes=tb), edit=insert(fig_slide()))
        crops = re.findall(r"--crop 5:([\d.]+),([\d.]+),([\d.]+),([\d.]+)", "\n".join(lines_for(out, 3)))
        self.assertGreaterEqual(len(crops), 2)
        for x0, _, x1, _ in crops:
            for edge in (float(x0), float(x1)):
                self.assertFalse(0.48 < edge < 0.56, edge)

    def test_explain_figure_suggests_figure_kind_when_wide_fits(self):
        s = body_slide("explain", paras=["Co-60 은 베타 붕괴 뒤 들뜬 Ni-60 이 감마선 두 개를 내며 바닥 상태로 가요."],
                       figure={"img": "book/p05-fig1.webp", "caption": "Co-60 붕괴 도식"})
        out, _, _ = build(prep=media_prep(2400, 500, 1300), edit=insert(s))
        msg = "\n".join(lines_for(out, 3))
        self.assertIn("안 읽힘", msg)
        self.assertIn("figure 장", msg)


# ---------- 4. 새 장 종류 ----------
class StatSlide(unittest.TestCase):
    """본보기 21장 「4.78 / 5점」「100%」: 숫자 하나를 크게 보여 주는 카드."""

    STATS = [{"value": "8.8", "unit": "MeV", "label": "Fe-56 핵자 하나당 결합에너지"},
             {"value": "7.6", "unit": "MeV", "label": "U-238 핵자 하나당 결합에너지"}]

    def test_stat_renders_cards(self):
        out, html, _ = build(edit=insert(body_slide("stat", stats=self.STATS)))
        self.assertNotIn("kind 「stat」 없음", out)
        self.assertEqual(html.count('class="stat-value"'), 2)
        self.assertIn('<span class="stat-unit">MeV</span>', html)
        self.assertEqual(lines_for(out, 3), [])

    def test_stat_count_limits(self):
        out, _, code = build(edit=insert(body_slide("stat", stats=self.STATS * 3)))
        self.assertEqual(code, 1)
        self.assertIn("stats", "\n".join(lines_for(out, 3)))

    def test_stat_value_must_be_short_number(self):
        bad = [{"value": "결합에너지가 가장 큼", "label": "철"}, self.STATS[0]]
        out, _, code = build(edit=insert(body_slide("stat", stats=bad)))
        self.assertEqual(code, 1)
        self.assertIn("value", "\n".join(lines_for(out, 3)))

    def test_stat_needs_lead(self):
        s = body_slide("stat", stats=self.STATS)
        s.pop("lead")
        out, _, code = build(edit=insert(s))
        self.assertIn("결론 줄(lead)이 없음", out)


class ContrastSlide(unittest.TestCase):
    """본보기 4장 「문제를 발견 >> 창의적 해결방안 제시」: 두 개념을 원 둘로 대비."""

    def test_contrast_renders_two_circles(self):
        s = body_slide("contrast", a={"name": "핵분열", "desc": "무거운 핵이 쪼개짐"},
                       b={"name": "핵융합", "desc": "가벼운 핵이 합쳐짐"}, rel="↔")
        out, html, _ = build(edit=insert(s))
        self.assertNotIn("kind 「contrast」 없음", out)
        self.assertEqual(html.count('class="ct-circle"'), 2)
        self.assertIn("ct-side b", html)
        self.assertIn('class="ct-rel">↔<', html)
        self.assertEqual(lines_for(out, 3), [])

    def test_contrast_default_relation(self):
        s = body_slide("contrast", a={"name": "질량 결손"}, b={"name": "결합에너지"})
        _, html, _ = build(edit=insert(s))
        self.assertIn('class="ct-rel">»<', html)

    def test_contrast_needs_both_sides(self):
        out, _, code = build(edit=insert(body_slide("contrast", a={"name": "핵분열"})))
        self.assertEqual(code, 1)
        self.assertIn("contrast", "\n".join(lines_for(out, 3)))

    def test_contrast_long_name_overflows(self):
        long = "무거운 원자핵이 중성자를 흡수한 뒤 두 개의 가벼운 핵으로 쪼개지며 에너지를 내는 반응"
        out, _, code = build(edit=insert(body_slide("contrast", a={"name": long}, b={"name": "핵융합"})))
        self.assertIn("[넘침] 3장", out)


class StatementSlide(unittest.TestCase):
    """본보기 31·32·34장: 가운데 한 문장(전환·마무리). 결론 줄·해설이 필요 없는 장."""

    def test_statement_renders_centered_text(self):
        out, html, _ = build(edit=insert({"kind": "statement", "text": "철보다 무거운 핵은 왜 ==쪼개질 때== 에너지를 낼까?",
                                          "say": "24–25분 · 다음 단원으로 넘어가며 물음만 던진다."}))
        self.assertNotIn("kind 「statement」 없음", out)
        self.assertIn('class="stmt-text"', html)
        self.assertIn('<em class="hi">쪼개질 때</em>', html)
        self.assertEqual(lines_for(out, 3), [])

    def test_statement_needs_text_and_stays_short(self):
        out, _, code = build(edit=insert({"kind": "statement", "say": "24–25분 · 넘어간다."}))
        self.assertEqual(code, 1)
        long = "결합에너지 " * 40
        out, _, _ = build(edit=insert({"kind": "statement", "text": long, "say": "24–25분 · 넘어간다."}))
        self.assertIn("[넘침] 3장", out)

    def test_statement_after_summary_is_fine_as_last(self):
        def edit(deck):
            deck["slides"].append({"kind": "statement", "text": "다음 시간에는 방사성 붕괴를 봐요.", "say": "49–50분 · 인사."})
        out, _, _ = build(edit=edit)
        self.assertNotIn("마지막 장은 정리", out)


if __name__ == "__main__":
    unittest.main()


class FormulaMatrixHeight(unittest.TestCase):
    """12-04 ChatGPT 선형대수 9장: 행렬식 + 기호 풀이 칸의 2×2 행렬 + 결과 줄 + 해설 둘이 꼬리 줄에 걸렸는데 빌더가 통과시킴."""

    def slide(self, **kw):
        a = dict(tex=r"\det\begin{pmatrix}2-\lambda&1\\1&2-\lambda\end{pmatrix}=(2-\lambda)^2-1=(\lambda-3)(\lambda-1)",
                 symbols=[[r"\lambda", "고유값 후보"], ["A", r"\(\begin{pmatrix}2&1\\1&2\end{pmatrix}\)"]],
                 example=r"\(\lambda=3,\ 1\)")
        a.update(kw)
        return body_slide("formula", **a)

    def test_matrix_symbols_overflow_is_caught(self):
        out, _, _ = build(insert(self.slide()))
        self.assertTrue(any("넘침" in l for l in lines_for(out, 3)), out[-1500:])

    def test_plain_symbols_still_fit(self):
        s = self.slide(tex=r"(A-\lambda I)v=0", symbols=[[r"\lambda", "고유값"], ["A", "주어진 행렬"]])
        out, _, _ = build(insert(s))
        self.assertFalse(any("넘침" in l for l in lines_for(out, 3)), out[-1500:])


class TemplatedNotesAcrossSlides(unittest.TestCase):
    """12-04 ChatGPT: 장 제목만 바꿔 끼운 같은 문장 틀이 원고·노트에 18/23장 — 장마다 노트 전체는 달라 기존 검사를 비켜 갔다."""

    def test_same_sentence_on_many_slides_is_error(self):
        def edit(deck):
            for s in deck["slides"]:
                s["say"] = "10–12분 · " + s.get("title", "") + "의 핵심 조건을 판서하고 학생에게 앞 장과의 연결을 설명하게 한다."
        out, _, code = build(edit)
        self.assertIn("장 모양 지문: 같은 문장", out)

    def test_example_deck_has_no_template(self):
        out, _, _ = build()
        self.assertNotIn("장 모양 지문", out)

    def test_same_screen_sentence_asks_reshoot(self):
        # 12-06 ChatGPT 해부학: 그림 장 11곳에 같은 해명 줄 「학습용 모식도 · 실제 비율과 다를 수 있음」 — 알림을 보고도 「유지」.
        # 학생 화면에 깔린 같은 문장은 다시 찍을 일로 마지막 줄에서 말함(노트·원고 되풀이는 지금처럼 살펴볼 것)
        def edit(deck):
            for s in deck["slides"]:
                if s.get("notes"):  # 있는 해설 한 줄을 바꿔 넘침 없이
                    s["notes"][-1] = "학습용 모식도로 실제 비율과 다를 수 있음을 알려 둡니다."
        out, _, code = build(edit)
        self.assertIn("화면에 같은 문장", out)
        last = [l for l in out.splitlines() if l.startswith("장 ")][-1]
        self.assertIn("다시 찍", last)
        self.assertEqual(code, 0)

    def test_same_say_sentence_not_reshoot(self):
        def edit(deck):
            for s in deck["slides"]:
                s["say"] = "10–12분 · " + s.get("title", "") + "의 핵심 조건을 판서하고 학생에게 앞 장과의 연결을 설명하게 한다."
        out, _, _ = build(edit)
        last = [l for l in out.splitlines() if l.startswith("장 ")][-1]
        self.assertNotIn("화면에 같은 문장", out)
        self.assertNotIn("다시 찍", last)


class StyleCssHeadHeight(unittest.TestCase):
    """12-04 방사선 본보기 style.css: 결론 줄 상자(padding 18)·꼭지 위 막대·머리 밑줄로 머리가 87px 커졌는데
    빌더는 기본 CSS 로 어림해 심리학 11장 그림이 결론 줄을 덮고 16장 해설이 꼬리 줄에 걸렸다."""
    CSS = (".head {border-bottom:3px solid #111;padding-bottom:18px;} .head .kicker:before{content:\"\";display:block;"
           "width:145px;height:12px;background:#E8000D;margin-bottom:18px;} .lead{background:#f4f5f7;border-left:5px solid #E8000D;padding:18px 24px;}")

    def slide(self):
        return body_slide("table", head=["방법", "실천"],
                          rows=[["반복학습", "잊기 전에 다시 학습"], ["깊은 처리", "의미 분석과 개인적 경험 연결"], ["분산학습", "시간 간격을 두고 학습"],
                                ["간섭 최소화", "학습 날짜와 과목 조절"], ["적절한 수면", "학습 후 충분한 휴식"]])

    def test_measures_extra(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import build_deck
        self.assertEqual(build_deck.css_head_extra(self.CSS), {"head": 51.0, "lead": 36.0})

    def test_tall_head_css_turns_fit_into_overflow(self):
        plain, _, _ = build(insert(self.slide()))
        self.assertFalse(any("넘침" in l for l in lines_for(plain, 3)), plain[-1200:])

        def edit(deck):
            insert(self.slide())(deck)
            deck.setdefault("style", {})["css"] = self.CSS
        styled, _, _ = build(edit)
        self.assertTrue(any("넘침" in l for l in lines_for(styled, 3)), styled[-1200:])


class DarkSlideTextColors(unittest.TestCase):
    """12-04 넥슨 본보기 활력징후: style.css 가 .slide 배경만 어둡게 칠하고 몇 class 만 밝은 글자로 덮어,
    단계 설명(.step .desc = var(--ink2) #3F3F46)·머리 줄 과목명(.top b = var(--ink))이 검은 바탕에 거의 안 보였다."""
    CSS = ".slide {background:#080d15;color:#f4f7fb;} h2 {color:#f4f7fb;} .step {background:#111c29;}"

    def test_dark_background_gets_light_palette(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import build_deck
        pal = build_deck.dark_palette(self.CSS)
        self.assertIn("--ink:#f4f7fb", pal)
        for var in ("--ink2", "--mute", "--line", "--sub", "--paper"):
            self.assertIn(var + ":", pal)
        lum = lambda h: build_deck._lum(h)
        bg = "#080d15"
        for var in ("--ink2", "--mute"):
            col = re.search(var + r":(#[0-9a-f]{6})", pal).group(1)
            self.assertGreaterEqual(build_deck.contrast(col, bg), 4.5, var)

    def test_light_or_own_vars_untouched(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import build_deck
        self.assertEqual(build_deck.dark_palette(".slide{background:#ffffff}"), "")
        self.assertEqual(build_deck.dark_palette(".slide{background:#000}:root{--ink:#eee}"), "")

    def test_palette_comes_before_style_css(self):
        def edit(deck):
            deck.setdefault("style", {})["css"] = self.CSS
        out, html, _ = build(edit)
        self.assertLess(html.index("--ink:#f4f7fb"), html.index("본보기를 따른 모양"))

    def test_low_contrast_override_is_flagged(self):
        def edit(deck):
            deck.setdefault("style", {})["css"] = self.CSS + " .notes li {color:#2a3340;}"
        out, _, _ = build(edit)
        self.assertIn("대비", out)
        ok, _, _ = build(lambda d: d.setdefault("style", {}).__setitem__("css", self.CSS))
        self.assertNotIn("대비", ok)


class NotesRepeatParas(unittest.TestCase):
    """12-04 유기화학(방사선 본보기): 그림 2단 8장에서 오른쪽 설명 문단(paras)과 해설 줄(notes)이 같은 문장이라
    한 화면에 같은 글이 두 번 보였다. 해설은 문단이 말하지 않은 것(왜·조건·이어짐)을 더한다."""
    P = ["알코올의 O–H는 수소 주개이고 산소의 비공유 전자쌍은 받개가 된다.",
         "물과 유기분자 사이에서도 주개와 받개를 찾아 점선으로 연결한다."]

    def test_duplicate_is_error(self):
        out, _, _ = build(insert(body_slide("explain", paras=self.P, notes=list(self.P))))
        self.assertTrue(any("되풀이" in l and "해설" in l for l in lines_for(out, 3)), out[-1500:])

    def test_distinct_notes_pass(self):
        out, _, _ = build(insert(body_slide("explain", paras=self.P)))
        self.assertFalse(any("해설" in l and "되풀이" in l for l in lines_for(out, 3)), out[-1500:])


class StyleCssFightsBuilderColors(unittest.TestCase):
    """12-04 한국사(피어멘토 본보기): style.css 가 th 바탕을 파랑으로 칠했는데 빌더의 비교표 머리
    (table.compare th:nth-child(2) = var(--acc))가 더 세서 파랑 위 파랑 글자, 지금 차례 번호도
    .sec-item.on .sec-num 글자를 바탕(var(--acc))과 같은 색으로 덮어 안 보였다."""

    def run_css(self, css, look=None):
        def edit(deck):
            deck.setdefault("style", {})["css"] = css
            deck["style"]["accent"] = "#0055A5"
            if look:
                deck["style"]["look"] = look
        out, _, _ = build(edit)
        return out

    def test_table_head_same_as_background(self):
        # 12-06 부터 비교표 머리는 빌더가 연한 강조색 바탕을 직접 줌(두 칸 판) — th 전체를 칠해도 비교표 머리엔 안 닿고, 그 칸을 콕 집어 칠하면 걸림
        self.assertIn("대비", self.run_css("table.compare th:nth-child(2){background:#0055A5}"))

    def test_current_section_number_hidden(self):
        # 둥근 칠 상자(card)에서 지금 차례 번호는 강조색 바탕 — 그 글자를 강조색으로 덮으면 안 보임
        self.assertIn("대비", self.run_css(".sec-item.on .sec-num{color:#0055A5}", {"shape": "card"}))

    def test_line_shape_current_number_is_accent_text(self):
        # 기본(line)은 번호 바탕을 칠하지 않으니 같은 규칙이 문제 없음
        self.assertNotIn("대비", self.run_css(".sec-item.on .sec-num{color:#0055A5}"))

    def test_readable_overrides_pass(self):
        self.assertNotIn("대비", self.run_css("th{background:#0055A5;color:white} table.compare th:nth-child(2), table.compare th:nth-child(3){color:white} .sec-num{color:#0055A5}"))


class LightAccentNumbers(unittest.TestCase):
    """12-04 넥슨 본보기(강조색 민트 #48DFC3)·통계(노랑 #FFD166): 단계 번호·짚기 표지·지금 차례 번호를
    흰 글자로 칠해 1.4~1.7:1. 강조색이 밝으면 그 위 글자를 짙게."""

    def html_for(self, accent):
        def edit(deck):
            deck.setdefault("style", {})["accent"] = accent
        return build(edit)[1]

    def test_light_accent_gets_dark_numbers(self):
        h = self.html_for("#48DFC3")
        on = re.search(r"--on-acc:(#[0-9a-fA-F]{6})", h).group(1)
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import build_deck
        self.assertGreaterEqual(build_deck.contrast(on, "#48DFC3"), 4.5)
        self.assertIn(".step .num { width:64px; height:64px; border-radius:50%; background:var(--acc); color:var(--on-acc);", h)

    def test_dark_accent_keeps_white(self):
        self.assertIn("--on-acc:#ffffff", self.html_for("#1E3A8A"))


class ContrastFixInSeparateRule(unittest.TestCase):
    def run_css(self, css):
        def edit(deck):
            deck.setdefault("style", {})["css"] = css
            deck["style"]["accent"] = "#0055A5"
        return build(edit)[0]

    def test_fix_in_separate_rule_passes(self):
        """12-04 파이썬: 모델이 고침 안내대로 th{background:파랑} 과 table.compare th:nth-child(2){color:#fff} 를 따로 썼는데
        단순 대비 검사가 뒤 규칙만 보고 흰 장 위 흰 글자(1:1)로 막아 모델이 검사를 통과 못 하고 넘겼다."""
        out = self.run_css("th {background:#0055A5;color:white;} table.compare th:nth-child(2), table.compare th:nth-child(3) {color:#fff;}")
        self.assertNotIn("대비", out)


class CodeSlide(unittest.TestCase):
    """12-04 파이썬 기초(ChatGPT): 코드 장 종류가 없어 코드가 모두 표 칸에 보통 글꼴로 들어갔다 — 들여쓰기·줄 차례가 안 보임.
    code 장: 고정폭 코드(줄 번호·지금 줄 강조) + 오른쪽 변수 추적표나 실행 결과."""
    CODE = "scores = [80, 90, 70]\ntotal = 0\nfor score in scores:\n    total = total + score  # 누적\nprint(total)"

    def slide(self, **kw):
        a = {"code": self.CODE, "lang": "python", "hl": [4],
             "trace": {"head": ["반복", "score", "total"], "rows": [["시작", "-", "0"], ["1회", "80", "80"], ["2회", "90", "170"], ["3회", "70", "240"]]}}
        a.update(kw)
        return body_slide("code", **a)

    def test_renders_mono_lines_and_trace(self):
        out, html, _ = build(insert(self.slide(code=self.CODE + "\nif total < 300: print('<300')")))
        self.assertIn('class="code', html)
        self.assertIn('<span class="ln">4</span>', html)
        self.assertRegex(html, r'<div class="cl on"><span class="ln">4</span>')
        self.assertIn("&lt;300", html)
        self.assertIn('class="trace"', html)
        self.assertIn("    total = total", html)  # 들여쓰기 그대로
        self.assertFalse(lines_for(out, 3), out[-1500:])

    def test_output_box(self):
        _, html, _ = build(insert(self.slide(trace=None, output="240")))
        self.assertIn("실행 결과", html)

    def test_short_code_gets_bigger_font(self):
        # 5줄 코드는 글자를 키워 빈 곳을 줄이고, 긴 코드는 기본 28px 그대로(12-04 파이썬 재실행)
        _, html, _ = build(insert(self.slide()))
        self.assertIn("font-size:34px", html)
        long_code = "\n".join(f"x{i} = {i}  # 줄 {i}" for i in range(14))
        _, html2, _ = build(insert(self.slide(code=long_code, hl=[1])))
        self.assertNotRegex(html2, r'class="code"[^>]*font-size')

    def test_long_line_overflows(self):
        long = "result = " + " + ".join(f"value_{i}" for i in range(12))
        out, _, _ = build(insert(self.slide(code=long)))
        self.assertTrue(any("넘" in l and "줄" in l for l in lines_for(out, 3)), out[-1500:])

    def test_too_many_lines_overflow(self):
        out, _, _ = build(insert(self.slide(code="\n".join(f"x{i} = {i}" for i in range(30)))))
        self.assertTrue(any("넘침" in l for l in lines_for(out, 3)), out[-1500:])

    def test_missing_code_is_error(self):
        out, _, _ = build(insert(self.slide(code="")))
        self.assertTrue(any("code" in l for l in lines_for(out, 3)), out[-1500:])

    def test_tabs_become_spaces(self):
        _, html, _ = build(insert(self.slide(code="for i in range(3):\n\tprint(i)")))
        self.assertIn("    print(i)", html)
        self.assertNotIn("\tprint", html)


class CodeInTableHint(unittest.TestCase):
    def test_code_in_table_cells_hint(self):
        rows = [["for n in range(3):", "반복"], ["    print(n)", "출력"], ["scores.append(100)", "추가"]]
        out, _, _ = build(insert(body_slide("table", head=["코드", "뜻"], rows=rows)))
        self.assertIn("code 장", out)


class QuestionAnswerBreaksTextRun(unittest.TestCase):
    """묻고 답하는 장은 글만 있어도 「글만 있는 장이 이어짐」으로 세지 않는다(12-04 파이썬·간호 교안 헛경고)."""

    def test_question_answer_reset_run(self):
        kinds = ["cover", "explain", "question", "answer", "explain", "explain", "question", "answer", "summary"]
        secs = "".join(f'<section class="slide k-{k}"><h2>제목 {i}</h2><p>글 {i}</p></section>' for i, k in enumerate(kinds))
        tmp = tempfile.mkdtemp()
        try:
            p = os.path.join(tmp, "qa.html")
            open(p, "w", encoding="utf-8").write(f"<html><body>{secs}</body></html>")
            for cmd in ([sys.executable, os.path.join(ROOT, "scripts", "check_deck.py"), p],
                        ["node", os.path.join(ROOT, "scripts", "check_deck.mjs"), p]):
                out = subprocess.run(cmd, capture_output=True, text=True).stdout
                self.assertIn("최대 2장 연속", out, cmd[-2])
                self.assertNotIn("SHOW-2", out, cmd[-2])
        finally:
            shutil.rmtree(tmp)


class CustomRepeatsLead(unittest.TestCase):
    """12-04 회로이론(ChatGPT): custom 장 html 첫 줄에 결론 줄을 다시 써서 18장 중 7장에 같은 문장이 두 번 보였다."""
    LEAD = "전하가 마디에 쌓이지 않으면 들어온 전류와 나간 전류의 합은 같아요."

    def run_html(self, h):
        return build(insert(body_slide("custom", lead=self.LEAD, html=h)))

    def test_lead_in_html_is_error(self):
        out, _, code = self.run_html(f'<p style="font-size:38px">{self.LEAD}</p><svg viewBox="0 0 10 10"></svg>')
        self.assertIn("결론 줄(lead)을 다시 씀", out)

    def test_other_text_passes(self):
        out, _, _ = self.run_html('<p style="font-size:34px">3 A가 들어오고 위쪽으로 1 A가 나가면 아래쪽은 2 A예요.</p>')
        self.assertNotIn("결론 줄(lead)을 다시 씀", out)


class ExplainDrawnSvg(unittest.TestCase):
    """교재 그림이 없을 때 손으로 그린 도식은 explain 의 figure.svg 로(12-04 회로이론: custom 7장으로 빠져 해설·넘침 검사를 못 받음)."""
    SVG = ('<svg viewBox="0 0 1000 600" style="width:100%" xmlns="http://www.w3.org/2000/svg"><line x1="0" y1="300" x2="1000" y2="300" stroke="#000"/>'
           '<text x="500" y="250" font-size="34">들어오는 전류 3 A</text></svg>')

    def test_svg_figure_renders_with_notes(self):
        out, html_, code = build(insert(body_slide("explain", paras=["3 A가 들어오고 1 A가 나가면 아래쪽은 2 A예요."], figure={"svg": self.SVG, "caption": "갈림길의 전류"})))
        self.assertRegex(html_, r'<svg width="\d+" height="\d+" viewBox="0 0 1000 600"')
        self.assertNotIn('style="width:100%"', html_)
        self.assertIn("갈림길의 전류", html_)
        self.assertNotIn("그림(img) 경로 없음", out)
        self.assertFalse(lines_for(out, 3), out[-1500:])

    def test_shrunk_text_overflows(self):
        big = self.SVG.replace('viewBox="0 0 1000 600"', 'viewBox="0 0 3000 1800"').replace('font-size="34"', 'font-size="24"')
        out, _, _ = build(insert(body_slide("explain", paras=["문장 하나."], figure={"svg": big})))
        self.assertIn("도식 글자가", out)


class LongTableAndCustomTable(unittest.TestCase):
    """12-04 회계원리: 9줄 시산표가 6줄 한도에 막혀 custom 표로 빠지고 합계 줄이 꼬리 줄 밑으로 잘렸다."""
    ROWS = [[n, f"{(i + 1) * 100:,}", "0"] for i, n in enumerate(["현금", "자본금", "비품", "원재료", "매입채무", "매출", "임차료", "매출채권"])] + [["합계", "6,900,000", "6,900,000"]]

    def test_nine_rows_dense_and_numbers_right(self):
        out, html_, _ = build(insert(body_slide("table", head=["계정", "차변", "대변"], rows=self.ROWS, notes=[])))
        self.assertIn('class="table dense"', html_)
        self.assertIn('<td class="num">6,900,000</td>', html_)
        self.assertIn("<td>합계</td>", html_)
        self.assertFalse([l for l in lines_for(out, 3) if "표(rows)" in l or "[넘침]" in l or "notes" in l], out[-1500:])

    def test_custom_table_overflow_caught(self):
        trs = "".join(f"<tr><td>{r[0]}</td><td>{r[1]}</td><td>{r[2]}</td></tr>" for r in self.ROWS)
        out, _, _ = build(insert(body_slide("custom", html=f'<table style="font-size:30px"><tr><th>계정</th><th>차변</th><th>대변</th></tr>{trs}</table>')))
        self.assertIn("custom 표가 넘침", out)


class ChoiceNumbersNotDoubled(unittest.TestCase):
    """12-04 대학영어: 보기를 「1. …」로 적어 화면에 「1. 1. …」로 찍혔다."""

    def test_leading_numbers_stripped(self):
        q = {"kind": "question", "q": "문장의 뼈대를 찾으세요.", "choices": ["1. 선행사를 표시하세요.", "2) 동사를 찾으세요.", "③ 옮기세요.", "A. 그대로 둠"]}
        _, html_, _ = build(insert(q))
        self.assertIn("<li>선행사를 표시하세요.</li>", html_)
        self.assertIn("<li>동사를 찾으세요.</li>", html_)
        self.assertIn("<li>옮기세요.</li>", html_)
        self.assertIn("<li>A. 그대로 둠</li>", html_)

    def test_decimal_numbers_kept(self):
        """12-05 경영통계: 보기 「0.128」「48.04~51.96」의 앞자리가 번호로 잘못 지워져 「128」「04~51.96」로 찍혔다."""
        q = {"kind": "question", "q": "확률은?", "choices": ["0.128", "48.04~51.96", "1.5배", "2. 0.25"]}
        _, html_, _ = build(insert(q))
        self.assertIn("<li>0.128</li>", html_)
        self.assertIn("<li>48.04~51.96</li>", html_)
        self.assertIn("<li>1.5배</li>", html_)
        self.assertIn("<li>0.25</li>", html_)


class AnswerLinesRepeatAcrossSlides(unittest.TestCase):
    """12-04 해부학: 해설 장 둘이 같은 까닭·다른 보기 문장을 써서, 정답이 1번인 문제에 「첫 번째 오답은…」이 붙었다."""
    WHY = ["심방은 혈액을 받고 심실은 혈액을 내보내므로 이 순서는 바뀌지 않습니다.", "정상 판막은 압력 차에 따라 열리고 닫혀 역류를 막습니다."]

    def deck(self, why2):
        a1 = {"kind": "answer", "q": "다음은?", "answer": "2번", "why": self.WHY}
        a2 = {"kind": "answer", "q": "그다음은?", "answer": "1번", "why": why2}
        return insert(a1, a2)

    def test_same_lines_error(self):
        out, _, code = build(self.deck(self.WHY))
        self.assertIn("해설 장끼리 같은 문장", out)
        self.assertNotEqual(code, 1, out[-800:])  # 12-05 줄인 판: 살펴볼 것으로만

    def test_different_lines_pass(self):
        out, _, _ = build(self.deck(["폐정맥 혈액은 왼심방으로 들어와 승모판을 지납니다.", "왼심실이 수축하면 대동맥판이 열립니다."]))
        self.assertNotIn("해설 장끼리 같은 문장", out)


class DeriveSlide(unittest.TestCase):
    """12-05 대학원 미시경제: 증명 15장을 「단계 | 논증」 표 칸에 넣어 장마다 같은 표, 식은 표 글자 크기."""
    STEPS = [{"tex": "h_i(p,u) = x_i(p, e(p,u))", "why": "쌍대성 항등식"},
             {"tex": "\\frac{\\partial h_i}{\\partial p_j} = \\frac{\\partial x_i}{\\partial p_j} + \\frac{\\partial x_i}{\\partial w}\\frac{\\partial e}{\\partial p_j}", "why": "양변을 p_j 로 미분(연쇄법칙)"},
             {"tex": "\\frac{\\partial e}{\\partial p_j} = h_j = x_j", "why": "셰퍼드 보조정리"}]

    def test_renders_lines_with_reasons(self):
        out, html_, _ = build(insert(body_slide("derive", steps=self.STEPS)))
        self.assertIn('class="slide k-derive"', html_)
        self.assertEqual(html_.count('class="dl"'), 3)
        self.assertIn("셰퍼드 보조정리", html_)
        self.assertFalse([l for l in lines_for(out, 3) if "유도" in l or "[넘침]" in l], out[-1500:])

    def test_too_many_lines(self):
        out, _, code = build(insert(body_slide("derive", steps=self.STEPS * 3)))
        self.assertEqual(code, 1)
        self.assertIn("유도(steps) 2~7줄", out)

    def test_wide_line_is_overflow(self):
        """식 칸은 넘치면 잘려 보이지 않는다(overflow hidden) — 폭을 어림해 넘침으로."""
        wide = {"tex": "x(p,w)=\\arg\\max_{x\\geq 0}\\{u(x):p\\cdot x\\leq w\\}=\\arg\\max_{x\\geq 0}\\{u(x):p\\cdot x\\leq w\\}", "why": "정의"}
        out, _, code = build(insert(body_slide("derive", steps=[self.STEPS[0], wide])))
        self.assertEqual(code, 2)
        self.assertIn("식이 칸보다 넓음", out)


class FormulaWidth(unittest.TestCase):
    """12-05 ChatGPT 경제 대학원 4장: 두 최적화 문제를 한 식 칸에 이어 써 오른쪽이 화면 밖으로 잘렸다."""

    def slide(self, tex):
        return body_slide("formula", tex=tex, symbols=[["p", "가격 벡터"], ["w", "소득"]])

    def test_two_problems_on_one_line_is_overflow(self):
        t = "x(p,w)=\\arg\\max_{x\\geq 0}\\{u(x):p\\cdot x\\leq w\\},\\qquad h(p,\\bar u)=\\arg\\min_{x\\geq 0}\\{p\\cdot x:u(x)\\geq\\bar u\\}"
        out, _, code = build(insert(self.slide(t)))
        self.assertEqual(code, 2)
        self.assertIn("식이 칸보다 넓음", out)

    def test_matrix_counts_widest_row_not_all_cells(self):
        t = "P=\\begin{pmatrix}0&6&0&0&0&0&0\\\\1&0&5&0&0&0&0\\\\0&2&0&4&0&0&0\\end{pmatrix}"
        out, _, _ = build(insert(self.slide(t)))
        self.assertNotIn("식이 칸보다 넓음", out)


class DiscussQuestion(unittest.TestCase):
    """12-05 경영전략 사례 토론: 토론 질문에 해설 장을 억지로 붙여 「정답은 하나가 아니다」가 답으로 찍혔다."""

    def test_discuss_needs_no_answer(self):
        q = {"kind": "question", "q": "2007년 경영진이라면 어느 전략을 고를까요?", "choices": ["A. DVD 유지", "B. 둘 다", "C. 스트리밍"],
             "discuss": ["개인 3분: 고른 전략과 근거 두 개", "조별 10분: 한 가지로 합의", "발표 조당 2분"],
             "say": "30–45분 · 조별 토론 진행."}
        out, html_, _ = build(insert(q))
        self.assertNotIn("질문 장 다음 장은 해설", out)
        self.assertIn('class="discuss"', html_)
        self.assertIn("조별 토론", html_)
        self.assertIn('<ol class="choices" type="A"><li>DVD 유지</li>', html_)

    def test_plain_question_still_needs_answer(self):
        q = {"kind": "question", "q": "어느 쪽일까요?", "say": "30–31분 · 묻기."}
        out, _, _ = build(insert(q))
        self.assertIn("질문 장 다음 장은 해설", out)


class Scope(unittest.TestCase):
    """12-07 Work 모드: 하위 주제 후보를 늘어놓지 않아 마네·전도계가 빠짐 — deck.scope 를 장 번호와 대조하고 한 줄로 돌려줌."""

    def test_scope_line_shows_in_and_out(self):
        out, _, code = build()
        self.assertEqual(code, 0, out)
        line = [l for l in out.splitlines() if l.startswith("[범위]")]
        self.assertTrue(line, out)
        self.assertIn("뺌 2", line[0])
        self.assertIn("PFK-1 의 알로스테릭 조절(4·6장)", line[0])

    def test_missing_scope_blocks(self):
        out, _, code = build(lambda d: d.pop("scope"))
        self.assertEqual(code, 1)
        self.assertIn("deck.scope(다룰 범위)가 없음", out)

    def test_scope_slide_out_of_range_and_empty_item(self):
        def edit(d):
            d["scope"][0]["slides"] = [99]
            d["scope"].append({"topic": "아무 자리 없음"})
        out, _, code = build(edit)
        self.assertEqual(code, 1)
        self.assertIn("장 번호 목록(1~12)", out)
        self.assertIn("「아무 자리 없음」 에 slides(넣은 장)도 out(뺀 까닭)도 없음", out)

    def test_after_slide_is_reading_not_dropped(self):
        """12-07 Work 모드: 50분에 활동을 넉넉히 넣고 남은 분만큼만 장을 만들어 전도계·심장막을 「시간」으로 뺌 —
        학생이 수업 뒤 넘겨 볼 자료에서도 사라졌다. 수업 시간은 안 쓰는 읽기용 장(after)으로 남긴다."""
        def edit(d):
            d["slides"].append(body_slide("explain", paras=["철보다 가벼운 핵은 합쳐질 때 에너지가 나와요."], after=True,
                                          say="수업에서는 넘김 · 학생이 수업 뒤 읽음"))
            d["scope"].append({"topic": "결합에너지 곡선", "slides": [13]})
        out, html_, code = build(edit)
        self.assertEqual(code, 0, out)
        sec = html_.split('<section')[13]
        self.assertIn("수업 뒤 읽기", sec)
        self.assertIn('data-after="1"', sec)
        self.assertNotIn("수업 뒤 읽기", html_.split('<section')[12])
        line = [l for l in out.splitlines() if l.startswith("[범위]")][0]
        self.assertIn("읽기 1: 결합에너지 곡선(13장)", line)
        self.assertNotIn("결합에너지 곡선", line.split("읽기")[0])

    def test_name_only_in_notes_is_flagged(self):
        """원고·노트에서 부른 책 이름이 화면에 없으면 알린다(막지는 않음). 화면에 있으면 조용."""
        miss = body_slide("explain", paras=["이 사람은 땅을 고르게 나누자고 했어요."],
                          script="이 주장은 『가나다록』에 정리돼 있어요.", say="0–3분 · 『가나다록』 표지를 짚는다")
        out, _, code = build(insert(miss))
        self.assertEqual(code, 0, out)
        self.assertIn("「가나다록」", out)
        ok = body_slide("explain", paras=["『가나다록』에서 땅을 고르게 나누자고 했어요."],
                        script="이 주장은 『가나다록』에 정리돼 있어요.")
        out2, _, _ = build(insert(ok))
        self.assertNotIn("원고에만 있는 책·작품 이름", out2)


class FigureTodo(unittest.TestCase):
    """12-05 서양미술사: 작품 그림 없이 이름·관찰 질문만 — 그림이 들어갈 자리를 장에 두고 교수에게 장 번호로 알린다."""

    def test_todo_box(self):
        fig = {"todo": "모네 《인상, 해돋이》 1872, 마르모탕 모네 미술관", "caption": "모네, 《인상, 해돋이》(1872)"}
        out, html_, _ = build(insert(body_slide("explain", paras=["항구의 안개와 해의 반사를 붓질 몇 번으로 남겼어요."], figure=fig)))
        self.assertIn("그림 넣을 자리", html_)
        self.assertIn("마르모탕 모네 미술관", html_)
        self.assertIn("3장에 이 그림을 넣어 주세요", out)
        self.assertNotIn("그림(img) 경로 없음", out)

    def test_vague_todo(self):
        out, _, code = build(insert(body_slide("explain", paras=["문장."], figure={"todo": "그림"})))
        self.assertEqual(code, 1)

    def test_todo_without_src_asks_to_search(self):
        """12-07 해부학: 그림 자리 4곳을 이름만 적고 끝냄 — 웹 검색은 됐는데(라이선스까지 확인) 찾지 않았다."""
        fig = {"todo": "심장 앞면 외부 구조 도판(대정맥·폐동맥줄기·대동맥)"}
        out, _, code = build(insert(body_slide("explain", paras=["큰 혈관 네 개가 심장 위쪽에 붙어요."], figure=fig)))
        self.assertEqual(code, 0)
        self.assertIn("찾은 그림 없음", out.splitlines()[-1])

    def test_todo_with_src_lists_for_professor(self):
        """찾았지만 받지 못한 그림(작업 환경이 바깥 주소를 못 엶): 주소·라이선스를 마지막 줄에 — 교수가 받아 올리면 넣는다."""
        fig = {"todo": "심장 앞면 외부 구조 도판", "src": "https://commons.wikimedia.org/wiki/File:Heart_anterior_exterior_view.jpg",
               "license": "CC BY 2.5"}
        out, html_, code = build(insert(body_slide("explain", paras=["큰 혈관 네 개가 심장 위쪽에 붙어요."], figure=fig)))
        self.assertEqual(code, 0)
        last = out.splitlines()[-1]
        self.assertIn("받아 올릴 그림 1장", last)
        self.assertNotIn("찾은 그림 없음", last)
        self.assertIn("Heart_anterior_exterior_view.jpg", out)
        self.assertIn("CC BY 2.5", html_)
        # 교수에게 전할 검사 문장이 그림 자리를 「모두 직접 그린 것」으로 덮지 않는다(12-07 ChatGPT 해부 답장)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "out.html")
            with open(p, "w", encoding="utf-8") as f:
                f.write(html_)
            chk = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "check_deck.py"), p],
                                 capture_output=True, text=True).stdout
        self.assertNotIn("모두 직접 그린 것", chk)
        self.assertIn("그림 자리 1곳", chk)

    def test_body_slide_without_script(self):
        """12-07 지구과학: 원고 없이 화면 글만 쓴 장(11·13장)에 이웃 장의 결론 줄·글머리가 들어가 장마다 한 칸씩 밀림.
        원고가 비면 화면 글을 무엇에서 줄였는지 대조할 것이 없다 — 본문 장 원고 빈 곳을 장 번호로 짚고 다시 찍게."""
        out, _, code = build(insert(body_slide("explain", paras=["판이 옆으로 스칠 때 지진이 나요."], script="")))
        self.assertEqual(code, 0)
        last = out.splitlines()[-1]
        self.assertIn("원고 빈 장 1곳", last)
        out2, _, _ = build(insert(body_slide("explain", paras=["판이 옆으로 스칠 때 지진이 나요."])))
        self.assertNotIn("원고 빈 장", out2.splitlines()[-1])

    def test_copied_slide_body(self):
        """12-07 지구과학: 13장 「판을 움직이는 힘」이 12장 그림·글머리를 그대로 복사(제목만 다름). 두 장에 같은 그림·같은 글머리면 다시 찍을 일."""
        svg = '<svg viewBox="0 0 800 400"><rect x="10" y="10" width="200" height="100" fill="#eee"/><text x="20" y="60" font-size="28">해령</text></svg>'
        a = body_slide("explain", paras=["지진은 경계를 따라 모여요."], figure={"svg": svg})
        b = body_slide("explain", title="판을 움직이는 힘", paras=["섭입판이 당겨요."], figure={"svg": svg})
        out, _, code = build(insert(a, b))
        self.assertIn("두 장에 같은", out.splitlines()[-1])
        c = body_slide("explain", title="판을 움직이는 힘", paras=["섭입판이 당겨요."], notes=["다른 글머리예요, 섭입판 당김이 가장 커요."],
                       figure={"svg": svg.replace("해령", "섭입")})
        out2, _, _ = build(insert(a, c))
        self.assertNotIn("두 장에 같은", out2.splitlines()[-1])

    def test_hand_drawn_figs_shot_for_look(self):
        """12-07 지구과학: 해구를 솟은 삼각형으로 그리고도 모름 — 손그림은 찍어 두고 열어 보라고 함. 받은 img 는 안 찍음."""
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import shoot_figs
        svg = '<svg viewBox="0 0 800 400"><rect x="10" y="10" width="200" height="100" fill="#eee"/><text x="20" y="60" font-size="28">해구</text></svg>'
        deck = {"slides": [{"title": "가", "figure": {"svg": svg}, "script": "해구는 깊게 파인 골짜기예요."},
                           {"title": "나", "figure": {"svg": svg, "img": "a.png"}},
                           {"title": "다", "kind": "explain"}]}
        self.assertEqual([n for n, _, _, _ in shoot_figs.hand_figs(deck)], [1])
        self.assertIn("1장 · 가", shoot_figs.sheet_html(shoot_figs.hand_figs(deck)))
        self.assertIn("깊게 파인 골짜기", shoot_figs.sheet_html(shoot_figs.hand_figs(deck)))
        if not shoot_figs.find_browser():
            self.skipTest("브라우저 없음")
        s = body_slide("explain", paras=["판이 내려가는 곳에 해구가 생겨요."], figure={"svg": svg})
        out, _, code = build(insert(s), env_shoot=True)
        self.assertEqual(code, 0, out)
        self.assertIn("손그림 2장(3장", out.splitlines()[-1])  # 넣은 장(3장) + 본보기의 손그림 하나
        self.assertIn("figs.png", out.splitlines()[-1])

    def test_figure_on_kind_without_figure_slot(self):
        """12-07 지구과학: process 장에 figure.todo(찾은 단면도)를 달았지만 process 는 그림 칸이 없어 조용히 사라짐."""
        fig = {"todo": "발산형 경계 단면 모식도", "src": "https://example.org/a.jpg", "license": "퍼블릭 도메인"}
        s = {"kind": "process", "title": "발산형 경계", "script": "두 판이 멀어져요.", "say": "1–2분",
             "steps": [{"title": "벌어짐", "desc": "멀어져요"}, {"title": "상승", "desc": "올라와요"}], "figure": fig}
        out, _, code = build(insert(s))
        self.assertEqual(code, 1, out)
        self.assertIn("figure 를 그리지 않아", out)

    def test_todo_names_other_work_than_script(self):
        """12-07 미술사: 2장 그림 자리는 《양산을 든 여인》인데 원고·화면 글은 《인상, 해돋이》를 설명. 그대로 받아 넣으면 그림과 글이 어긋남."""
        fig = {"todo": "클로드 모네 《양산을 든 여인》, 1875, 내셔널 갤러리 오브 아트"}
        s = body_slide("explain", paras=["항구의 배와 해가 흐릿해요."], figure=fig,
                       script="모네의 《인상, 해돋이》를 먼저 봅시다. 배와 해가 보이지만 세부 묘사는 거의 없어요.")
        out, _, _ = build(insert(s))
        self.assertIn("다른 작품", out)
        s2 = dict(s, script="모네의 《양산을 든 여인》을 봅시다. 바람과 빛이 옷자락에 보여요.")
        out2, _, _ = build(insert(s2))
        self.assertNotIn("다른 작품", out2)

    def test_todo_src_must_be_address(self):
        fig = {"todo": "심장 앞면 외부 구조 도판", "src": "위키미디어 공용"}
        out, _, code = build(insert(body_slide("explain", paras=["큰 혈관 네 개가 심장 위쪽에 붙어요."], figure=fig)))
        self.assertEqual(code, 1)


class FillerOnScreenAcrossSlides(unittest.TestCase):
    """12-05 서양근대사 3시간: 같은 화면 문장 두 줄이 28장 중 18장 아래 띠에, 다른 두 문장이 8장 본문에 — 노트 검사만 있어 통과했다."""

    def test_same_screen_sentence_on_many_slides_is_error(self):
        def edit(deck):
            for s in deck["slides"]:
                if s["kind"] in ("explain", "compare", "table", "process", "formula", "figure", "pair", "map"):
                    s["notes"] = ["당시의 선택은 특정한 정치적 목표와 위기 인식 속에서 이루어졌습니다."]
        out, _, code = build(edit)
        self.assertIn("장 모양 지문: 화면에 같은 문장", out)
        self.assertNotEqual(code, 1, out[-800:])  # 12-05 줄인 판: 돌려보내지 않고 묶어 알림

    def test_example_deck_has_no_screen_filler(self):
        out, _, _ = build()
        self.assertNotIn("장 모양 지문", out)


class SameTableHeadFingerprint(unittest.TestCase):
    """12-05 서양근대사 재실행: 같은 문장을 막자 「쟁점 · 내용 · 역사적 의미」 표가 25장 중 14장으로 옮겨 갔다 — 같은 모양으로 묶어 알림."""

    def test_same_head_on_many_slides_noticed(self):
        def edit(deck):
            for s in deck["slides"]:
                if s["kind"] in ("explain", "compare", "process", "formula", "map"):
                    s.clear()
                    s.update(body_slide("table", head=["쟁점", "내용", "역사적 의미"],
                                        rows=[["가", "나", "다"], ["라", "마", "바"]]))
        out, _, code = build(edit)
        self.assertIn("장 모양 지문: 같은 표 머리", out)
        self.assertNotEqual(code, 1, out[-800:])


class BreakSlide(unittest.TestCase):
    """12-05 서양근대사 3시간 연강: 「쉬는 시간 두 번」이라 했는데 쉬는 장이 없었다."""

    def test_break_renders(self):
        b = {"kind": "break", "minutes": 10, "resume": "다시 시작하면 국민의회 선언부터 봐요.", "say": "60–70분 · 쉬는 시간."}
        out, html_, code = build(insert(b, at=6))
        self.assertIn('class="brk"', html_)
        self.assertIn("쉬는 시간", html_)
        self.assertIn("10분", html_)
        self.assertNotIn("장: break", out)

    def test_long_class_without_break_warns(self):
        def edit(deck):
            deck["slides"][-1]["say"] = "170–180분 · 점검 질문."
        out, _, _ = build(edit)
        self.assertIn("쉬는 시간(break) 장이 없음", out)

    def test_short_class_no_warning(self):
        out, _, _ = build()
        self.assertNotIn("쉬는 시간(break)", out)


class EnglishDeckLabels(unittest.TestCase):
    """12-05 마케팅원론 EMI: 「화면은 영어로」인데 빌더 꼬리표(이번 시간 목표·왜·답·다른 보기는·스스로 점검)가 한국어로 찍혔다."""

    @staticmethod
    def en_deck(deck):
        deck["lang"] = "en"
        deck["slides"] = [
            {"kind": "cover", "title": "STP", "goals": ["Explain segmentation", "Choose a target"], "say": "0–2분 · 소개."},
            {"kind": "explain", "kicker": "01", "title": "Segments group customers", "lead": "A segment groups customers who respond in similar ways.",
             "why_box": {"q": "Why not serve everyone?", "a": "Needs differ, so one offer cannot fit all."},
             "hook": {"type": "비유", "text": "Sorting books by what readers need, not by color.", "limit": "readers can belong to many groups."},
             "paras": ["Firms look for differences that change buying."], "say": "2–10분 · 설명."},
            {"kind": "question", "q": "Which strategy fits a small start-up?", "choices": ["Mass", "Niche"], "say": "10–12분 · 묻기."},
            {"kind": "answer", "answer": "Niche", "why": ["Limited budget.", "Clear skills."], "wrong": ["Mass wastes budget."], "say": "12–14분 · 답."},
            {"kind": "summary", "points": ["Segment", "Target"], "check": ["Can you define a segment?", "Can you pick a target?"], "next": "Marketing mix", "say": "14–15분 · 정리."},
        ]

    def test_labels_in_english(self):
        out, html_, _ = build(self.en_deck)
        for ko in ("이번 시간 목표", ">왜<", ">답<", "다른 보기는", "스스로 점검", "다음 시간", ">비유<", "다만 "):
            self.assertNotIn(ko, html_, ko)
        for en in ("Learning goals", ">Why<", ">Answer<", "Other choices", "Check yourself", "Next class", ">Analogy<"):
            self.assertIn(en, html_, en)

    def test_korean_on_english_screen_is_error(self):
        def edit(deck):
            self.en_deck(deck)
            deck["slides"][1]["why_box"]["a"] = "고객마다 필요가 달라 한 제안으로 다 맞출 수 없어요."
        out, _, code = build(edit)
        self.assertIn("영어 교안 화면에 한글", out)
        self.assertEqual(code, 1)

    def test_korean_notes_allowed(self):
        out, _, _ = build(self.en_deck)
        self.assertNotIn("영어 교안 화면에 한글", out)

    def test_korean_deck_unchanged(self):
        _, html_, _ = build()
        self.assertIn("이번 시간 목표", html_)


class LookValues(unittest.TestCase):
    """12-06: 본보기를 줘도 강조색만 바뀌고 모양은 빌더 기본(피어멘토단 장표를 본뜬 둥근 칠 상자) 그대로였다.
    기본은 선 위주로 두고, 본보기를 따를 때는 style.look 값(바탕·글자색·칸 모양·머리 줄·제목색)을 고른다."""

    def run_look(self, look, prof=None):
        def edit(deck):
            deck.setdefault("style", {})["look"] = look

        def prep(d):
            if prof:
                json.dump(prof, open(os.path.join(d, "style_profile.json"), "w", encoding="utf-8"))
        return build(edit, prep if prof else None)

    def test_default_is_line_shape(self):
        _, h, _ = build()
        self.assertNotIn("style.look", h)
        self.assertIn(".stat { border-top:2px solid var(--ink);", h)

    def test_card_shape_adds_rounded_fills(self):
        out, h, code = self.run_look({"shape": "card", "radius": 12})
        self.assertIn("--r:12px", h)
        self.assertIn(".stat { background:var(--sub); border-top:0; border-radius:var(--r); }", h)
        self.assertNotIn("[꼴]", out)

    def test_dark_paper_sets_light_ink(self):
        _, h, _ = self.run_look({"paper": "#03070C"})
        self.assertRegex(h, r"\.slide \{ background:#03070c; color:#f4f7fb; --ink:#f4f7fb;")

    def test_bad_values_are_form_errors(self):
        out, _, code = self.run_look({"shape": "round", "head": "bar", "paper": "navy", "font": "serif"})
        self.assertEqual(code, 1)
        for k in ("shape", "head", "paper", "font"):
            self.assertIn(k, out)

    def test_low_contrast_ink_is_error(self):
        out, _, code = self.run_look({"paper": "#FFFFFF", "ink": "#BBBBBB"})
        self.assertEqual(code, 1)
        self.assertIn("대비", out)

    def test_band_head_and_accent_title(self):
        _, h, _ = self.run_look({"head": "band", "title": "accent"})
        self.assertIn(".top { left:0; right:0; top:0; height:100px;", h)
        self.assertIn("h2, h1 { color:var(--acc); }", h)

    def test_profile_without_look_is_flagged(self):
        def prep(d):
            json.dump({"source": "x.pptx", "background": "#03070C"}, open(os.path.join(d, "style_profile.json"), "w", encoding="utf-8"))
        out, _, _ = build(None, prep)
        self.assertIn("style.look", out)
        self.assertIn("어두움", out)

    def test_profile_with_matching_look_is_quiet(self):
        out, _, _ = self.run_look({"paper": "#03070C"}, {"source": "x.pptx", "background": "#03070C"})
        self.assertNotIn("본보기가 있는데", out)
        self.assertNotIn("본보기 바탕은", out)


class RoomyBody(unittest.TestCase):
    """12-06 ChatGPT 맞대기: 지시문 없는 교안은 칸·도식이 장을 채웠고, 빌더 장은 글을 위로 몰아 아래 절반이 비었다.
    본문(표·단계·지도·설명 문단)을 결론 줄과 해설 띠 사이 가운데에 두고, 자리가 남으면 통째로 키운다(넘침 어림은 키운 크기로)."""

    def main_of(self, html, title):
        sec = re.search(r'<section[^>]*data-title="' + re.escape(title) + r'".*?</section>', html, re.S).group(0)
        m = re.search(r'<div class="main"(?: style="zoom:([\d.]+);width:(\d+)px")?>', sec)
        return sec, m

    def test_short_process_grows(self):
        s = body_slide("process", title="짧은 단계", notes=[],
                       steps=[{"title": "부호화", "desc": "넣기"}, {"title": "저장", "desc": "두기"}, {"title": "인출", "desc": "꺼내기"}])
        out, html, code = build(insert(s))
        sec, m = self.main_of(html, "짧은 단계")
        self.assertIsNotNone(m)
        self.assertGreater(float(m.group(1)), 1.0)
        self.assertLessEqual(float(m.group(1)), 1.3)
        self.assertEqual(round(float(m.group(1)) * int(m.group(2))), 1776)  # 키워도 보이는 폭은 본문 폭 그대로

    def test_full_table_does_not_grow(self):
        rows = [[f"기준 {i}", "단기기억은 정보를 잠깐 붙잡아 두는 칸으로 용량과 시간이 모두 짧아요", "작업기억은 붙잡은 정보를 조작하고 계산하는 데 쓰는 칸이에요"] for i in range(6)]
        s = body_slide("table", title="꽉 찬 표", head=["", "단기기억", "작업기억"], rows=rows)
        out, html, code = build(insert(s))
        sec, m = self.main_of(html, "꽉 찬 표")
        self.assertIsNotNone(m)
        self.assertIsNone(m.group(1))

    def test_main_centered_in_css(self):
        _, html, _ = build()
        self.assertRegex(html, r"\.main \{[^}]*margin:auto 0")

    def test_answer_centered_no_underfill(self):
        # 12-06 ChatGPT 6과목 모두 해설 장 아래 39% 빔 알림 — 문제 장(.qbox)처럼 가운데 두면 빈 곳이 아님
        _, html, _ = build()
        self.assertRegex(html, r"\.abox \{[^}]*margin:auto 0")
        ans = {"kind": "answer", "q": "짧은 문제?", "answer": "B", "why": ["까닭 하나.", "까닭 둘."], "say": "2분"}
        out, _, _ = build(insert(ans))
        self.assertNotIn("3장: 아래가", out)  # insert 는 셋째 장에 넣음

    def test_process_drawn_as_boxes_with_arrows(self):
        _, html, _ = build()
        self.assertRegex(html, r"\.step \{[^}]*border:2px solid")
        self.assertIn(".step + .step::before", html)

    def test_compare_as_two_panes(self):
        s = body_slide("compare", title="두 칸 비교", a="단기기억", b="작업기억",
                       rows=[["초점", "잠깐 붙잡기", "붙잡고 조작"], ["예", "번호 외우기", "암산"]])
        _, html, _ = build(insert(s))
        self.assertIn('<table class="compare">', html)
        self.assertRegex(html, r"table\.compare \{[^}]*border-collapse:separate")


class ThinScreenText(unittest.TestCase):
    """12-06 다시 맞대기(심리학 「기억」): 본문 장 15개 모두 화면 설명이 80자 안(중간값 25자)인데, 경고가 「모두 통과」 줄과
    함께 나와 모델이 그대로 냈다. 경고는 장마다 그 장 원고에서 옮길 문장을 짚고, 마지막 줄은 살펴볼 것이 남았다고 말한다."""

    def thin(self, i):
        return {"kind": "process", "title": f"짧은 장 {i}", "lead": "기억은 세 과정이다.",
                "steps": [{"title": "부호화", "desc": "넣기"}, {"title": "저장", "desc": "두기"}],
                "script": f"정보를 넣고 두고 꺼내는 세 과정 가운데 하나라도 막히면 기억이 안 난다고 느끼므로, 잊은 까닭을 과정마다 따로 찾아봐요 {i}. 다음 장에서 이어요.",
                "say": "10–12분"}

    def test_warning_points_to_own_script(self):
        out, _, _ = build(insert(*[self.thin(i) for i in range(6)]))
        line = next(l for l in out.splitlines() if "EXPL-1" in l)
        self.assertIn("원고", line)
        self.assertIn("잊은 까닭을 과정마다", line)

    def test_last_line_not_all_pass_when_notices_left(self):
        out, _, code = build(insert(*[self.thin(i) for i in range(6)]))
        last = out.strip().splitlines()[-1] if "교수에게" not in out.strip().splitlines()[-1] else [l for l in out.splitlines() if l.startswith("장 ")][-1]
        self.assertNotIn("모두 통과", last)
        self.assertIn("살펴볼 것", last)
        self.assertEqual(code, 0)  # 막지는 않음 — 판단 거리

    def test_last_line_asks_reshoot_for_thin(self):
        # 16:20 ChatGPT 다시 돌림: 「살펴볼 것 3곳」을 교수에게 알리기만 하고 다시 찍지 않음 — 설명 짧음은 다시 찍을 일로 따로 말함
        out, _, code = build(insert(*[self.thin(i) for i in range(6)]))
        last = [l for l in out.splitlines() if l.startswith("장 ")][-1]
        self.assertIn("다시 찍", last)
        self.assertIn("원고", last)
        self.assertEqual(code, 0)

    def test_clean_deck_still_all_pass(self):
        out, _, code = build()
        self.assertIn("모두 통과", [l for l in out.splitlines() if l.startswith("장 ")][-1])

    def test_statement_and_question_not_counted(self):
        # 가운데 한 문장·문제 장은 원래 짧다 — 설명 길이 셈에 넣으면 본보기마저 경고를 받는다(12-06)
        st = [{"kind": "statement", "text": f"끝없이 더해도 합이 정해질까 {i}?", "say": "1분"} for i in range(6)]
        out, _, _ = build(insert(*st))
        self.assertNotIn("EXPL-1", out)


class TimelineSlide(unittest.TestCase):
    """12-06 ChatGPT 한국사 「조선 후기 실학」: 그릴 실물이 적은 과목에서 시간 흐름을 process 칸으로만 옮김 — 연표를 그리는 종류가 없었음.
    원칙 2 「시간이면 연표」를 모델이 SVG 로 그리지 않아도 되게, 사건을 선 하나 위에 늘어놓는 종류."""

    EV = [{"when": "1592", "title": "임진왜란", "desc": "농토가 줄고 국가 재정이 흔들림"},
          {"when": "1670", "title": "반계수록", "desc": "유형원이 균전론을 제시"},
          {"when": "1778", "title": "북학의", "desc": "박제가가 소비와 유통을 강조"},
          {"when": "1817", "title": "경세유표", "desc": "정약용이 국가 제도 개혁안을 정리"}]

    def test_timeline_renders_events_on_line(self):
        out, html, _ = build(edit=insert(body_slide("timeline", events=self.EV)))
        self.assertNotIn("kind 「timeline」 없음", out)
        self.assertEqual(html.count('class="tl-ev'), 4)
        self.assertIn('class="tl-when">1670<', html)
        self.assertIn('class="tl-line"', html)
        self.assertEqual(lines_for(out, 3), [])

    def test_timeline_highlight(self):
        _, html, _ = build(edit=insert(body_slide("timeline", events=self.EV, on=2)))
        self.assertEqual(html.count('tl-ev on'), 1)

    def test_timeline_count_limits(self):
        out, _, code = build(edit=insert(body_slide("timeline", events=self.EV[:1])))
        self.assertEqual(code, 1)
        self.assertIn("events", "\n".join(lines_for(out, 3)))
        out, _, code = build(edit=insert(body_slide("timeline", events=self.EV * 2)))
        self.assertEqual(code, 1)

    def test_timeline_when_short(self):
        bad = [dict(self.EV[0], when="조선 후기 사회가 크게 흔들리던 때"), self.EV[1], self.EV[2]]
        out, _, code = build(edit=insert(body_slide("timeline", events=bad)))
        self.assertEqual(code, 1)
        self.assertIn("when", "\n".join(lines_for(out, 3)))

    def test_timeline_long_desc_overflows(self):
        long = "토지를 잃은 농민이 늘고 지주가 땅을 모으면서 국가가 세금을 거둘 바탕이 무너졌다는 점을 여러 자료로 확인할 수 있다" * 4
        ev = [dict(e, desc=long) for e in self.EV]
        out, _, _ = build(edit=insert(body_slide("timeline", events=ev)))
        self.assertIn("[넘침] 3장", out)


class CauseSlide(unittest.TestCase):
    """원인 여럿이 한 결과로 모이고 그 결과가 다시 무엇을 낳는지 — 역사·정책·법·임상 경과에서 글 장으로 풀던 것을 한 장 도식으로."""

    CA = [{"title": "전쟁 뒤 농토 감소", "desc": "세금 바탕이 줄어듦"},
          {"title": "토지 집중", "desc": "지주에게 땅이 몰림"},
          {"title": "청의 문물 유입", "desc": "새 지식의 자극"}]
    RE = {"title": "실학의 등장", "desc": "현실 문제를 고칠 학문"}
    EF = [{"title": "토지 개혁론"}, {"title": "북학론"}]

    def test_cause_renders_three_columns(self):
        out, html, _ = build(edit=insert(body_slide("cause", causes=self.CA, result=self.RE, effects=self.EF)))
        self.assertNotIn("kind 「cause」 없음", out)
        self.assertEqual(html.count('class="cs-box"'), 5)
        self.assertEqual(html.count('class="cs-result"'), 1)
        self.assertEqual(html.count('class="cs-arrow"'), 2)
        self.assertEqual(lines_for(out, 3), [])

    def test_cause_without_effects(self):
        _, html, _ = build(edit=insert(body_slide("cause", causes=self.CA, result=self.RE)))
        self.assertEqual(html.count('class="cs-arrow"'), 1)

    def test_cause_needs_result_and_two_causes(self):
        out, _, code = build(edit=insert(body_slide("cause", causes=self.CA[:1], result=self.RE)))
        self.assertEqual(code, 1)
        out, _, code = build(edit=insert(body_slide("cause", causes=self.CA)))
        self.assertEqual(code, 1)
        self.assertIn("result", "\n".join(lines_for(out, 3)))

    def test_cause_overflow(self):
        long = "토지를 잃은 농민이 늘고 지주가 땅을 모으면서 국가가 세금을 거둘 바탕이 무너졌다는 점을 여러 자료로 확인할 수 있다" * 2
        ca = [dict(c, desc=long) for c in self.CA] + [dict(self.CA[0], desc=long)]
        out, _, _ = build(edit=insert(body_slide("cause", causes=ca, result=self.RE, effects=self.EF)))
        self.assertIn("[넘침] 3장", out)


class WantedFigures(unittest.TestCase):
    """받지 못한 그림은 화면에 자리 상자를 남기지 않고 deck.wanted 로 — 마지막 줄에 장 번호로 모여 교수에게 간다."""

    def test_wanted_listed_without_box(self):
        def edit(deck):
            deck["wanted"] = [{"slide": 3, "what": "구조 도판, 만든 이, 연도, 소장처", "src": "https://example.org/file.jpg", "license": "CC BY 4.0"},
                              {"slide": 4, "what": "사료 사진, 소장처 이름"}]
        out, html_, code = build(edit)
        self.assertEqual(code, 0, out)
        last = out.splitlines()[-1]
        self.assertIn("받아 올릴 그림 1장(3장)", last)
        self.assertIn("찾은 그림 없음(4장)", last)
        self.assertNotIn("그림 넣을 자리", html_)

    def test_wanted_needs_slide_and_name(self):
        for bad in ([{"slide": 99, "what": "구조 도판, 소장처 이름"}], [{"slide": 3, "what": "그림"}],
                    [{"slide": 3, "what": "구조 도판, 소장처 이름", "src": "공개 소장처"}], {"slide": 3}):
            out, _, code = build(lambda d, b=bad: d.__setitem__("wanted", b))
            self.assertEqual(code, 1, (bad, out[-300:]))


class AfterClassReading(unittest.TestCase):
    """읽기용 장(after)은 넓히기만 — 표지 목표에 든 주제를 읽기로 돌리거나, 읽기로 빠진 것이 많으면 막는다."""

    def test_extension_topic_after_is_fine(self):
        def edit(deck):
            deck["slides"][10]["after"] = True
        out, _, code = build(edit)
        self.assertNotIn("읽기용 장으로 돌린", out)
        self.assertNotIn("읽기로 많이 빠짐", out)
        self.assertIn("읽기 1:", out)

    def test_goal_topic_after_blocks(self):
        def edit(deck):
            deck["slides"][10]["after"] = True
            deck["slides"][0]["goals"][2] = "포도당 신생합성의 우회 단계가 왜 필요한지 설명할 수 있다"
        out, _, code = build(edit)
        self.assertEqual(code, 1)
        self.assertIn("목표에 있음", out)

    def test_too_much_after_blocks(self):
        def edit(deck):
            for i in (8, 9, 10):
                deck["slides"][i]["after"] = True
        out, _, code = build(edit)
        self.assertEqual(code, 1)
        self.assertIn("읽기로 많이 빠짐", out)


class ApplyCase(unittest.TestCase):
    """적용 문제: question.case 의 새 사례가 질문 위 상자로 찍히고, 사례만 있어도 「질문만 있는 장」이 아니다."""

    def q(self, **kw):
        s = {"kind": "question", "q": "이 사례에서 먼저 따질 것은 무엇인가요?", "label": "짝과 3분"}
        s.update(kw)
        a = {"kind": "answer", "q": "먼저 따질 것", "answer": "조건부터 확인해요.", "why": ["첫째 까닭이에요.", "둘째 까닭이에요."]}
        return s, a

    def test_case_box_rendered(self):
        s, a = self.q(case="가 회사는 지난해 값을 두 번 올렸고 손님 수는 그대로였어요. 같은 동네에 새 가게 세 곳이 생겼어요.")
        out, html_, code = build(insert(s, a))
        self.assertEqual(code, 0, out)
        self.assertIn('class="case"', html_)
        self.assertIn("새 가게 세 곳", html_)
        self.assertNotIn("질문만 있는 장", out)

    def test_question_only_still_blocks(self):
        s, a = self.q()
        out, _, code = build(insert(s, a))
        self.assertEqual(code, 1)
        self.assertIn("질문만 있는 장", out)


class ScopeBreadth(unittest.TestCase):
    """범위를 좁히지 않게: 시간 때문에 뺀 주제는 읽기용 장이나 깊게 판 주제를 덜어 넣고, 적용 사례 장은 범위 주제 하나에 묶는다."""

    def test_time_out_blocks_with_deepest_topic(self):
        def edit(deck):
            deck["scope"].append({"topic": "덧붙인 하위 주제", "out": "수업 시간이 모자라서"})
        out, _, code = build(edit)
        self.assertEqual(code, 1)
        msg = "\n".join(l for l in out.splitlines() if "덧붙인 하위 주제" in l and "시간" in l)
        self.assertIn("after", msg)
        self.assertIn("되돌릴 수 없는 세 단계", msg)  # 장이 가장 많은 주제(4·5·6장)를 덜 곳으로 이름 댄다

    def test_out_to_other_week_is_fine(self):
        out, _, code = build()
        self.assertNotIn("시간 때문에 뺌", out)

    def test_too_much_after_names_deepest_topic(self):
        def edit(deck):
            for i in (8, 9, 10):
                deck["slides"][i]["after"] = True
        out, _, code = build(edit)
        self.assertEqual(code, 1)
        line = next(l for l in out.splitlines() if "읽기로 많이 빠짐" in l)
        self.assertIn("되돌릴 수 없는 세 단계", line)

    def test_case_outside_scope_blocks(self):
        s = {"kind": "question", "q": "이 사례에서 먼저 따질 것은 무엇인가요?", "label": "짝과 3분",
             "case": "가 회사는 지난해 값을 두 번 올렸고 손님 수는 그대로였어요. 같은 동네에 새 가게 세 곳이 생겼어요."}
        a = {"kind": "answer", "q": "먼저 따질 것", "answer": "조건부터 확인해요.", "why": ["첫째 까닭이에요.", "둘째 까닭이에요."]}

        def edit(deck):
            insert(s, a, at=11)(deck)
        out, _, code = build(edit)
        self.assertEqual(code, 1)
        self.assertIn("어느 범위 주제에도", out)

    def test_case_inside_scope_is_fine(self):
        s = {"kind": "question", "q": "이 사례에서 먼저 따질 것은 무엇인가요?", "label": "짝과 3분",
             "case": "가 회사는 지난해 값을 두 번 올렸고 손님 수는 그대로였어요. 같은 동네에 새 가게 세 곳이 생겼어요."}
        a = {"kind": "answer", "q": "먼저 따질 것", "answer": "조건부터 확인해요.", "why": ["첫째 까닭이에요.", "둘째 까닭이에요."]}

        def edit(deck):
            insert(s, a, at=11)(deck)
            deck["scope"][6]["slides"].append(12)
        out, _, code = build(edit)
        self.assertNotIn("어느 범위 주제에도", out)
