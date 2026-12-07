"""교과서를 넣었을 때 스킬 없이 만든 교안보다 못하지 않게 빌더가 고정하는 것들:
그림 속 이름표 한글 짝(terms), 다루는 쪽의 교재 그림 빠짐없이(pages·figures_out), 질문만 있는 빈 장 막기, 그려서 빈 곳 재기."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))
from test_builder_kinds import ROOT, body_slide, build, insert  # noqa: E402

sys.path.insert(0, os.path.join(ROOT, "scripts"))


def two_figs(d, pages=(5, 6)):
    from PIL import Image
    os.makedirs(os.path.join(d, "book"), exist_ok=True)
    entries = {}
    for i, pg in enumerate(pages, 1):
        name = f"p{pg:02d}-{i}.webp"
        Image.new("RGB", (800, 500), (230, 230, 230)).save(os.path.join(d, "book", name), "WEBP")
        entries.setdefault(str(pg), []).append({"file": f"book/{name}", "width": 800, "height": 500, "page": pg, "box": [0.1, 0.1, 0.9, 0.5]})
    json.dump({"source": "교재.pdf", "unit": "page", "images": entries}, open(os.path.join(d, "book", "index.json"), "w", encoding="utf-8"))


def fig(img, **kw):
    s = body_slide("figure", img=img, caption="교재 그림", marks=[{"x": 0.5, "y": 0.5, "text": "볼 곳"}])
    s.update(kw)
    return s


class Terms(unittest.TestCase):
    def test_missing_terms_is_error(self):
        out, _, code = build(prep=two_figs, edit=insert(fig("book/p05-1.webp"), fig("book/p06-2.webp", terms=[])))
        self.assertEqual(code, 1, out)
        self.assertIn("terms 없음", out)

    def test_terms_shown_under_figure(self):
        out, html, _ = build(prep=two_figs, edit=insert(fig("book/p05-1.webp", terms=[["Label one", "이름 하나"], ["Label two", "이름 둘"]]),
                                                        fig("book/p06-2.webp", terms=[])))
        self.assertNotIn("terms 없음", out)
        self.assertIn("그림 속 말", html)
        self.assertIn("이름 하나", html)

    def test_terms_go_right_column_when_room(self):
        _, html, _ = build(prep=two_figs, edit=insert(fig("book/p05-1.webp", terms=[["Label one", "이름 하나"]]), fig("book/p06-2.webp", terms=[])))
        side = html.split('<div class="side">', 1)[1].split("</section>", 1)[0]
        self.assertIn("그림 속 말", side)

    def test_terms_fall_back_under_figure_when_column_full(self):
        many = [{"x": 0.2 + 0.2 * i, "y": 0.5, "text": "볼 곳을 길게 적은 풀이 문장 " * 2} for i in range(4)]
        terms = [[f"Label {i}", f"이름 {i}"] for i in range(60)]
        out, html, _ = build(prep=two_figs, edit=insert(fig("book/p05-1.webp", terms=terms, marks=many), fig("book/p06-2.webp", terms=[])))
        self.assertNotIn("넘침", out.split("[교재 그림]")[1])
        sec = html.split('<div class="split"', 1)[1].split('<div class="side">', 1)[0]
        self.assertIn("그림 속 말", sec)

    def test_terms_need_korean(self):
        out, _, code = build(prep=two_figs, edit=insert(fig("book/p05-1.webp", terms=[["Label one", "Label one"]]), fig("book/p06-2.webp", terms=[])))
        self.assertEqual(code, 1)
        self.assertIn("한글 용어가 없음", out)


class TextbookFigures(unittest.TestCase):
    def test_unused_figure_in_pages_is_error(self):
        out, _, code = build(prep=two_figs, edit=insert(fig("book/p05-1.webp", terms=[])))
        self.assertEqual(code, 1, out)
        self.assertIn("1개를 안 씀", out)
        self.assertIn("p06-2.webp", out)

    def test_figures_out_with_reason_passes(self):
        def edit(deck):
            insert(fig("book/p05-1.webp", terms=[]))(deck)
            deck["figures_out"] = [{"file": "p06-2.webp", "why": "5쪽 그림과 같은 내용"}]
        out, _, _ = build(prep=two_figs, edit=edit)
        self.assertNotIn("안 씀", out)
        self.assertIn("넣음 1 · 뺌 1", out)

    def test_pages_required_with_textbook_figures(self):
        def edit(deck):
            insert(fig("book/p05-1.webp", terms=[]))(deck)
            del deck["pages"]
        out, _, code = build(prep=two_figs, edit=edit)
        self.assertEqual(code, 1)
        self.assertIn("pages 칸", out)


class QuestionNotEmpty(unittest.TestCase):
    def ans(self):
        return {"kind": "answer", "q": "질문", "answer": "답", "why": ["까닭 하나", "까닭 둘"], "say": "1분"}

    def test_question_alone_is_error(self):
        q = {"kind": "question", "q": "가운데 단계가 빠지면 어떻게 될까요?", "say": "1분"}
        out, _, code = build(edit=insert(q, self.ans()))
        self.assertEqual(code, 1)
        self.assertIn("질문만 있는 장", out)

    def test_question_with_figure_splits(self):
        svg = '<svg viewBox="0 0 1000 600"><rect x="10" y="10" width="300" height="200" fill="#eee"/><text x="20" y="80" font-size="40">단계</text></svg>'
        q = {"kind": "question", "q": "어디서 처음 바뀔까요?", "figure": {"svg": svg}, "say": "1분"}
        out, html, _ = build(edit=insert(q, self.ans()))
        self.assertNotIn("질문만 있는 장", out)
        self.assertIn('class="qsplit"', html)


class BlankRatio(unittest.TestCase):
    def test_blank_and_lines(self):
        import shoot_deck
        from PIL import Image, ImageDraw
        empty = Image.new("RGB", (1920, 1080), "white")
        self.assertGreater(shoot_deck.blank_ratio(empty), 0.95)
        lined = Image.new("RGB", (1920, 1080), "white")
        dr = ImageDraw.Draw(lined)
        for y in range(140, 960, 50):  # 글 줄 사이 틈은 빈 곳으로 안 셈
            dr.rectangle((100, y, 1500, y + 24), fill="black")
        self.assertLess(shoot_deck.blank_ratio(lined), 0.05)
        half = Image.new("RGB", (1920, 1080), "white")
        ImageDraw.Draw(half).rectangle((100, 140, 1500, 500), fill="black")
        self.assertGreater(shoot_deck.blank_ratio(half), 0.4)


def book_text(bodies):
    """교과서 글자층을 index.json pages[쪽].body 로(extract_media 가 적는 꼴)."""
    def prep(d):
        two_figs(d)
        p = os.path.join(d, "book", "index.json")
        idx = json.load(open(p, encoding="utf-8"))
        idx["pages"] = {str(k): {"text": "ok", "scan": False, "figures": 0, "body": v} for k, v in bodies.items()}
        json.dump(idx, open(p, "w", encoding="utf-8"), ensure_ascii=False)
    return prep


def small_deck(*middle, pages=(5, 6)):
    def edit(deck):
        deck.pop("scope", None)
        deck["pages"] = list(pages)
        deck["slides"] = [{"kind": "cover", "title": "단원", "subtitle": "부제", "goals": ["하나를 설명할 수 있다", "둘을 설명할 수 있다"]},
                          fig("book/p05-1.webp", terms=[]), fig("book/p06-2.webp", terms=[]), *middle,
                          {"kind": "summary", "points": ["정리 하나", "정리 둘"], "check": ["하나를 설명할 수 있나요?", "둘을 설명할 수 있나요?"]}]
    return edit


def num_slide(text, **kw):
    s = body_slide("explain", paras=[text, "두 번째 문장으로 까닭을 풀어요."], src="5쪽")
    s.update(kw)
    return s


class TextbookNumbers(unittest.TestCase):
    """화면의 숫자가 교과서 글에 있는지 대조 — 스킬 없는 교안은 숫자 출처를 확인하지 않는다."""
    BODIES = {5: "The range is 400 nm to 700 nm and the peak is at 680 nm.", 6: "About 10 percent of energy passes.", 9: "Value 3.5 appears here."}

    def test_number_in_textbook_passes(self):
        out, _, _ = build(prep=book_text(self.BODIES), edit=small_deck(num_slide("빛은 400–700 nm 구간을 써요.")))
        self.assertIn("[교과서 대조]", out)
        self.assertNotIn("교과서에 없음", out)

    def test_number_not_in_textbook_is_error(self):
        out, _, code = build(prep=book_text(self.BODIES), edit=small_deck(num_slide("빛은 250 nm 까지 써요.")))
        self.assertEqual(code, 1, out)
        self.assertIn("「250」", out)
        self.assertIn("교과서에 없음", out)

    def test_web_ref_allows_outside_number(self):
        ref = [{"url": "https://example.org/data", "what": "측정값 표"}]
        out, html, _ = build(prep=book_text(self.BODIES), edit=small_deck(num_slide("빛은 250 nm 까지 써요.", refs=ref)))
        self.assertNotIn("교과서에 없음", out)
        self.assertIn("https://example.org/data", html)

    def test_number_outside_pages_is_notice(self):
        out, _, _ = build(prep=book_text(self.BODIES), edit=small_deck(num_slide("값은 3.5 예요.")))
        self.assertNotIn("교과서에 없음", out)
        self.assertIn("9쪽", out)

    def test_section_and_figure_numbers_skipped(self):
        out, _, _ = build(prep=book_text(self.BODIES), edit=small_deck(num_slide("그림 12.34 와 7.2절, 3단계, 45분을 봐요.")))
        self.assertNotIn("교과서에 없음", out)

    def test_errata_fixed_value_passes_and_is_listed(self):
        def edit(deck):
            small_deck(num_slide("봉우리는 690 nm 예요."))(deck)
            deck["errata"] = [{"page": 5, "book": "680 nm", "fixed": "690 nm", "why": "6쪽 표와 앞 문단이 690 nm 로 맞음"}]
        out, _, code = build(prep=book_text(self.BODIES), edit=edit)
        self.assertNotIn("교과서에 없음", out)
        self.assertIn("[교재 오기] 1곳", out)
        self.assertIn("680 nm", out.split("[교재 오기]")[1])

    def test_errata_needs_page_and_why(self):
        def edit(deck):
            small_deck(num_slide("빛은 400–700 nm 구간을 써요."))(deck)
            deck["errata"] = [{"book": "680", "fixed": "690"}]
        out, _, code = build(prep=book_text(self.BODIES), edit=edit)
        self.assertEqual(code, 1, out)
        self.assertIn("errata", out)

    def test_errata_wrong_value_still_on_screen_is_notice(self):
        def edit(deck):
            small_deck(num_slide("봉우리는 685 nm 예요."))(deck)
            deck["errata"] = [{"page": 5, "where": "그림 속 봉우리", "book": "685 nm", "fixed": "690 nm", "why": "6쪽 표와 앞 문단이 690 nm 로 맞음"}]
        out, _, _ = build(prep=book_text(self.BODIES), edit=edit)
        self.assertIn("틀렸다고 적은 값", out)

    def test_errata_value_also_right_elsewhere_not_flagged(self):
        def edit(deck):
            small_deck(num_slide("봉우리는 680 nm 예요."))(deck)
            deck["errata"] = [{"page": 5, "where": "그림 속 다른 봉우리", "book": "680 nm", "fixed": "690 nm", "why": "그림 축과 6쪽 표가 690 nm"}]
        out, _, _ = build(prep=book_text(self.BODIES), edit=edit)
        self.assertNotIn("틀렸다고 적은 값", out)

    def test_unreadable_page_in_range_downgrades_to_notice(self):
        def prep(d):
            book_text(self.BODIES)(d)
            p = os.path.join(d, "book", "index.json")
            idx = json.load(open(p, encoding="utf-8"))
            idx["pages"]["6"] = {"text": "broken", "scan": False, "figures": 0}
            json.dump(idx, open(p, "w", encoding="utf-8"), ensure_ascii=False)
        out, _, code = build(prep=prep, edit=small_deck(num_slide("빛은 250 nm 까지 써요.")))
        self.assertNotIn("교과서에 없음", out)
        self.assertIn("대조하지 못한 쪽", out)
        self.assertIn("못 찾음 1(확인 필요)", out)

    def test_bad_ref_url_is_error(self):
        out, _, code = build(prep=book_text(self.BODIES), edit=small_deck(num_slide("빛은 250 nm 까지 써요.", refs=[{"url": "위키", "what": "표"}])))
        self.assertEqual(code, 1)
        self.assertIn("refs", out)


if __name__ == "__main__":
    unittest.main()
