"""본보기 교안 스타일 뽑기(style_profile.py)와 빌더의 본보기 따르기 시험.

    python3 -m unittest discover -s tests
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import style_profile  # noqa: E402

NS = ('xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"')


def run(text, color=None, bold=False, font=None):
    b = ' b="1"' if bold else ""
    rpr = f'<a:rPr lang="ko-KR"{b}>'
    if color:
        rpr += f'<a:solidFill><a:srgbClr val="{color}"/></a:solidFill>'
    if font:
        rpr += f'<a:latin typeface="{font}"/><a:ea typeface="{font}"/>'
    rpr += "</a:rPr>"
    return f"<a:r>{rpr}<a:t>{text}</a:t></a:r>"


def sp(runs, title=False):
    ph = '<p:nvPr><p:ph type="title"/></p:nvPr>' if title else "<p:nvPr/>"
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="2" name="t"/><p:cNvSpPr/>{ph}</p:nvSpPr><p:spPr/>'
            f'<p:txBody><a:bodyPr/><a:p>{"".join(runs)}</a:p></p:txBody></p:sp>')


PIC = ('<p:pic><p:nvPicPr><p:cNvPr id="3" name="pic"/><p:cNvPicPr/><p:nvPr/></p:nvPicPr><p:blipFill/>'
       '<p:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="6000000" cy="4000000"/></a:xfrm></p:spPr></p:pic>')


def make_pptx(path):
    """세 장: 1장 제목+그림, 2장 빨강 강조·화살표, 3장 질문. 장 순서는 presentation.xml 이 정한다(파일 이름 순서와 다르게)."""
    slides = {
        "slide3.xml": sp([run("1. 혈압이란?", bold=True)], title=True) + PIC
        + sp([run("혈압은 혈액이 혈관 벽에 미치는 압력이다", font="맑은 고딕")]),
        "slide1.xml": sp([run("2) 혈압조절", bold=True)], title=True)
        + sp([run("혈액량", font="맑은 고딕"), run("↓ → 혈압 ↓", color="FF0000", bold=True)])
        + sp([run("흡연 → 혈관수축 ↑ → ", font="맑은 고딕"), run("혈압 ↑", color="FF0000")]),
        "slide2.xml": sp([run("확인 문제", bold=True)], title=True)
        + sp([run("맥박이 빨라지면 왜 혈압이 떨어질까?", font="맑은 고딕")]),
    }
    order = ["slide3.xml", "slide1.xml", "slide2.xml"]
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        ids = "".join(f'<p:sldId id="{256 + i}" r:id="rId{i + 1}"/>' for i in range(3))
        z.writestr("ppt/presentation.xml",
                   f'<p:presentation {NS}><p:sldIdLst>{ids}</p:sldIdLst><p:sldSz cx="12192000" cy="6858000"/></p:presentation>')
        rels = "".join(f'<Relationship Id="rId{i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/{f}"/>'
                       for i, f in enumerate(order))
        z.writestr("ppt/_rels/presentation.xml.rels",
                   f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{rels}</Relationships>')
        for f, body in slides.items():
            z.writestr(f"ppt/slides/{f}", f"<p:sld {NS}><p:cSld><p:spTree>{body}</p:spTree></p:cSld></p:sld>")


def make_pdf(path):
    import fitz
    doc = fitz.open()
    p = doc.new_page(width=960, height=540)
    p.insert_text((60, 80), "1. Blood pressure", fontsize=32, color=(0, 0, 0))
    p.insert_text((60, 160), "volume down -> pressure down", fontsize=20, color=(0.9, 0.1, 0.1))
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 60, 40), 0)
    pix.set_rect(pix.irect, (30, 90, 200))
    pix.set_rect(fitz.IRect(0, 0, 30, 40), (240, 220, 40))  # 두 색 — 한 색 판(카드 바탕)은 그림으로 안 셈
    p.insert_image(fitz.Rect(500, 150, 900, 450), pixmap=pix)
    p2 = doc.new_page(width=960, height=540)
    p2.insert_text((60, 80), "2. Quiz", fontsize=32)
    p2.insert_text((60, 160), "Why does it drop?", fontsize=20)
    doc.save(path)


class ProfilePptx(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.path = os.path.join(cls.tmp, "ref.pptx")
        make_pptx(cls.path)
        cls.p = style_profile.profile(cls.path)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def test_slide_count_and_order(self):
        self.assertEqual(self.p["slides"], 3)
        self.assertEqual(self.p["titles"][0], "1. 혈압이란?")  # presentation.xml 순서

    def test_figure_ratio(self):
        self.assertAlmostEqual(self.p["figure_ratio"], 1 / 3, places=2)

    def test_palette_finds_red_not_black(self):
        hexes = [c["hex"] for c in self.p["palette"]]
        self.assertEqual(hexes[0], "#FF0000")
        self.assertNotIn("#000000", hexes)

    def test_color_emphasis_and_arrows(self):
        self.assertGreater(self.p["color_emphasis_ratio"], 0)
        self.assertAlmostEqual(self.p["arrow_ratio"], 1 / 3, places=2)

    def test_question_and_numbered_titles(self):
        self.assertAlmostEqual(self.p["question_ratio"], 2 / 3, places=2)
        self.assertAlmostEqual(self.p["title_numbered_ratio"], 2 / 3, places=2)

    def test_fonts_and_chars(self):
        self.assertEqual(self.p["fonts"][0], "맑은 고딕")
        self.assertGreater(self.p["chars_per_slide"]["median"], 5)

    def test_summary_lines_korean(self):
        self.assertTrue(any("장" in s for s in self.p["summary"]))


class ProfileImageOnly(unittest.TestCase):
    def test_image_only_slides_are_named(self):
        # 12-04 피어멘토단 특강 PPTX: 34장 모두 장 하나 크기 그림, 글자 0 — 숫자만 보면 「장당 0자」로 잘못 읽힌다
        tmp = tempfile.mkdtemp()
        try:
            path = os.path.join(tmp, "img.pptx")
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("ppt/presentation.xml", f'<p:presentation {NS}><p:sldIdLst><p:sldId id="256" r:id="rId1"/></p:sldIdLst><p:sldSz cx="12192000" cy="6858000"/></p:presentation>')
                z.writestr("ppt/_rels/presentation.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="x" Target="slides/slide1.xml"/></Relationships>')
                big = PIC.replace('cx="6000000" cy="4000000"', 'cx="12192000" cy="6858000"')
                z.writestr("ppt/slides/slide1.xml", f"<p:sld {NS}><p:cSld><p:spTree>{big}</p:spTree></p:cSld></p:sld>")
            p = style_profile.profile(path)
            self.assertEqual(p["image_only_ratio"], 1.0)
            self.assertTrue(any("그림 한 장" in s for s in p["summary"]))
        finally:
            shutil.rmtree(tmp)


class ContactSheet(unittest.TestCase):
    """본보기 전체를 그림 한 장(style_sheet.jpg)으로. 12-04: 피어멘토단 34장을 장 그림마다 열다가 ChatGPT 가
    첫 답에서 시간을 다 써 「HTML 생성은 완료하지 못했습니다」로 두 번 멈춤."""

    def png(self, rgb):
        from PIL import Image
        import io
        b = io.BytesIO()
        Image.new("RGB", (320, 180), rgb).save(b, "PNG")
        return b.getvalue()

    def test_pptx_image_slides_make_one_sheet(self):
        from PIL import Image
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        path = os.path.join(tmp, "img.pptx")
        big = PIC.replace('cx="6000000" cy="4000000"', 'cx="12192000" cy="6858000"').replace(
            "<p:blipFill/>", '<p:blipFill><a:blip r:embed="rIdI"/></p:blipFill>')
        ids = "".join(f'<p:sldId id="{256 + i}" r:id="rId{i + 1}"/>' for i in range(3))
        rels = "".join(f'<Relationship Id="rId{i + 1}" Type="x" Target="slides/slide{i + 1}.xml"/>' for i in range(3))
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("ppt/presentation.xml", f'<p:presentation {NS}><p:sldIdLst>{ids}</p:sldIdLst><p:sldSz cx="12192000" cy="6858000"/></p:presentation>')
            z.writestr("ppt/_rels/presentation.xml.rels", f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{rels}</Relationships>')
            for i, c in enumerate([(200, 30, 30), (30, 200, 30), (30, 30, 200)], 1):
                z.writestr(f"ppt/media/image{i}.png", self.png(c))
                z.writestr(f"ppt/slides/_rels/slide{i}.xml.rels",
                           f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rIdI" Type="x" Target="../media/image{i}.png"/></Relationships>')
                z.writestr(f"ppt/slides/slide{i}.xml", f"<p:sld {NS}><p:cSld><p:spTree>{big}</p:spTree></p:cSld></p:sld>")
        out = os.path.join(tmp, "sheet.jpg")
        n, _ = style_profile.contact_sheet(path, out)
        self.assertEqual(n, 3)
        im = Image.open(out).convert("RGB")
        self.assertLessEqual(im.width, 2600)
        # 2번 장(초록) 그림이 시트 어딘가에 들어 있다
        self.assertTrue(any(g > 150 and r < 80 for r, g, b in im.getdata()))

    def test_pdf_pages_make_one_sheet(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        path = os.path.join(tmp, "ref.pdf")
        make_pdf(path)
        out = os.path.join(tmp, "sheet.jpg")
        self.assertEqual(style_profile.contact_sheet(path, out)[0], 2)
        self.assertTrue(os.path.getsize(out) > 0)

    def test_text_pptx_without_renderer_makes_no_blank_sheet(self):
        # 12-04 넥슨 키노트 PPTX: 글자 장 40장이 빈 칸·깨진 글자로 나왔다 — 그런 시트는 안 만들고 그렇다고 말한다
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        path = os.path.join(tmp, "t.pptx")
        make_pptx(path)
        out = os.path.join(tmp, "sheet.jpg")
        old = os.environ.get("PATH", "")
        os.environ["PATH"] = tmp  # soffice 없음
        try:
            with self.assertRaises(RuntimeError) as cm:
                style_profile.contact_sheet(path, out)
        finally:
            os.environ["PATH"] = old
        self.assertFalse(os.path.exists(out))
        self.assertIn("PDF", str(cm.exception))

    def test_text_pptx_rendered_through_soffice(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        path = os.path.join(tmp, "t.pptx")
        make_pptx(path)
        pdf = os.path.join(tmp, "ready.pdf")
        make_pdf(pdf)
        bindir = os.path.join(tmp, "bin")
        os.mkdir(bindir)
        fake = os.path.join(bindir, "soffice")
        with open(fake, "w") as fh:  # --outdir 뒤 폴더에 <이름>.pdf 를 놓는 가짜 soffice
            fh.write('#!/bin/sh\nwhile [ "$1" != "--outdir" ]; do shift; done\ncp "%s" "$2/t.pdf"\n' % pdf)
        os.chmod(fake, 0o755)
        out = os.path.join(tmp, "sheet.jpg")
        old = os.environ.get("PATH", "")
        os.environ["PATH"] = bindir + os.pathsep + old
        try:
            n, _ = style_profile.contact_sheet(path, out)
        finally:
            os.environ["PATH"] = old
        self.assertEqual(n, 2)
        self.assertTrue(os.path.exists(out))

    def test_cli_writes_sheet_and_says_so(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        path = os.path.join(tmp, "ref.pdf")
        make_pdf(path)
        r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "style_profile.py"), path, "--out", "p.json"],
                           cwd=tmp, capture_output=True, text=True)
        self.assertTrue(os.path.exists(os.path.join(tmp, "style_sheet.jpg")), r.stdout + r.stderr)
        self.assertIn("style_sheet.jpg", r.stdout)


class ProfilePdf(unittest.TestCase):
    def test_pdf_profile(self):
        tmp = tempfile.mkdtemp()
        try:
            path = os.path.join(tmp, "ref.pdf")
            make_pdf(path)
            p = style_profile.profile(path)
            self.assertEqual(p["slides"], 2)
            self.assertAlmostEqual(p["figure_ratio"], 0.5, places=2)
            self.assertTrue(p["palette"])
            self.assertGreater(p["color_emphasis_ratio"], 0)
            self.assertEqual(p["titles"][0], "1. Blood pressure")
        finally:
            shutil.rmtree(tmp)


class BuilderFollowsProfile(unittest.TestCase):
    """style_profile.json 이 덱 폴더에 있으면 빌더는 우리 집 스타일 알림(비유·why_box 개수, 지도, custom 개수) 대신 본보기 수치로 알린다."""

    def build(self, profile=None, style=None, edit=None):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        src = os.path.join(ROOT, "examples", "deck-json")
        shutil.copytree(src, os.path.join(tmp, "d"))
        d = os.path.join(tmp, "d")
        deck = json.load(open(os.path.join(d, "deck.json"), encoding="utf-8"))
        if style is not None:
            deck["style"] = style
        if edit:
            edit(deck)
        json.dump(deck, open(os.path.join(d, "deck.json"), "w", encoding="utf-8"), ensure_ascii=False)
        if profile is not None:
            json.dump(profile, open(os.path.join(d, "style_profile.json"), "w", encoding="utf-8"), ensure_ascii=False)
        r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "build_deck.py"), "deck.json", "out.html"],
                           cwd=d, capture_output=True, text=True, env=dict(os.environ, LECTURE_NO_SHOOT="1"))
        html = open(os.path.join(d, "out.html"), encoding="utf-8").read()
        return r.stdout, html

    PROFILE = {"source": "ref.pptx", "slides": 40, "chars_per_slide": {"median": 60, "p25": 40, "p75": 90},
               "figure_ratio": 0.9, "table_ratio": 0.0, "question_ratio": 0.1, "arrow_ratio": 0.4,
               "color_emphasis_ratio": 0.3, "palette": [{"hex": "#C00000", "share": 0.6}, {"hex": "#1F3864", "share": 0.3}],
               "fonts": ["맑은 고딕"], "titles": [], "summary": []}

    def test_without_profile_keeps_house_notices(self):
        def strip(deck):
            for s in deck["slides"]:
                s.pop("hook", None)
                s.pop("why_box", None)
        out, _ = self.build(edit=strip)
        self.assertNotIn("why_box)이 본문", out)  # 12-05 줄인 판: 개수 맞추기 알림 없음
        self.assertNotIn("[본보기]", out)

    def test_profile_replaces_house_notices(self):
        def strip(deck):
            for s in deck["slides"]:
                s.pop("hook", None)
                s.pop("why_box", None)
        out, _ = self.build(profile=self.PROFILE, style={"accent": "#C00000"}, edit=strip)
        self.assertIn("[본보기]", out)
        self.assertNotIn("화면 「왜」 칸(why_box)이 본문", out)
        self.assertNotIn("비유(hook.type", out)

    def test_profile_adds_no_style_warnings(self):
        # 본보기와 다르다는 경고를 덧대지 않는다 — 모델이 본보기 쪽 그림을 보고 style.css 로 옮긴다(12-04 「환경 조성」)
        out, _ = self.build(profile=self.PROFILE, style={"accent": "#2E8B57"})
        for w in ("본보기 장당", "본보기 그림", "본보기 색", "화살표"):
            self.assertNotIn(w, out)

    def test_style_css_is_applied(self):
        css = ".head h2::before{content:'';display:block;width:64px;height:8px;background:var(--acc);margin-bottom:16px}"
        _, html = self.build(style={"accent": "#C00000", "css": css})
        self.assertIn("width:64px;height:8px", html)

    def test_style_css_small_font_is_error(self):
        out, _ = self.build(style={"accent": "#C00000", "css": ".notes li{font-size:18px}"})
        self.assertIn("18px", out)
        self.assertIn("고칠 것: 꼴", out)

    def test_style_css_forbidden_rules_are_error(self):
        out, _ = self.build(style={"accent": "#C00000", "css": ".top{position:fixed}"})
        self.assertIn("position:fixed", out)
        self.assertIn("고칠 것: 꼴", out)

    def test_custom_may_use_class_from_style_css(self):
        def edit(deck):
            deck["style"] = {"accent": "#C00000", "css": ".card{border-top:6px solid var(--acc);padding:24px}.card p{font-size:32px}"}
            self.custom_deck('<div class="card"><p>동위원소: Z 같고 N 다름</p></div>')(deck)
        out, _ = self.build(edit=edit)
        self.assertNotIn("정의되지 않은 class", out)

    def custom_deck(self, html, n=1):
        def edit(deck):
            for k in range(n):
                deck["slides"].insert(2, {"kind": "custom", "title": f"직접 짠 장 {k}", "html": html,
                                          "script": "원고 " * 60, "say": "2분. 세 칸을 왼쪽부터 짚고 차이를 묻는다. 기대 답: 중성자 수만 다름."})
        return edit

    def test_custom_undefined_class_is_error(self):
        # 12-04 ChatGPT: 「이 스타일대로」에서 17장 중 11장을 custom 으로, 정의 없는 class(panels)라 글이 16px 로 나옴
        r_out, _ = self.build(edit=self.custom_deck('<div class="panels"><div><h3>H</h3><p>Z = 1 / N = 0</p></div></div>'))
        self.assertIn("panels", r_out)
        self.assertIn("고칠 것: 꼴", r_out)

    def test_custom_small_font_is_error(self):
        out, _ = self.build(edit=self.custom_deck('<p style="font-size:14px">작은 글자로 쓴 설명 문장입니다</p>'))
        self.assertIn("14px", out)
        self.assertIn("고칠 것: 꼴", out)

    def test_custom_with_own_style_passes(self):
        html = ('<style>.cards{display:flex;gap:40px}.cards p{font-size:32px}</style>'
                '<div class="cards"><p>동위원소: Z 같고 N 다름</p><p>동중원소: A 같고 Z 다름</p></div>')
        out, _ = self.build(edit=self.custom_deck(html))
        self.assertNotIn("정의되지 않은 class", out)
        self.assertNotIn("24px 아래", out)

    def test_profile_still_flags_many_custom(self):
        html = '<p style="font-size:32px">설명 문장 하나</p>'
        out, _ = self.build(profile=self.PROFILE, style={"accent": "#C00000"}, edit=self.custom_deck(html, n=5))
        self.assertIn("custom 장이", out)

    def test_accent2_and_highlight_markup(self):
        def mark(deck):
            for s in deck["slides"]:
                if s.get("lead"):
                    s["lead"] = "==혈압== " + s["lead"]
                    break
        _, html = self.build(style={"accent": "#1F3864", "accent2": "#C00000"}, edit=mark)
        self.assertIn("--acc2:#C00000", html)
        self.assertIn('<em class="hi">혈압</em>', html)


class SectionSlide(unittest.TestCase):
    """단원 사이에 넣는 목차 장(section). 12-04 피어멘토단 본보기: 단원마다 4칸 목차에서 지금 단원만 진하게 —
    빌더에 그 꼴이 없어 ChatGPT 가 「목차 전환 장 유지」라고 말하고도 한 장도 못 만들었다."""

    build = BuilderFollowsProfile.build

    SECS = ["핵종의 표시", "에너지준위", "결합에너지", "안정성"]

    def add(self, *slides):
        def edit(deck):
            for k, s in enumerate(slides):
                deck["slides"].insert(1 + k * 2, dict(s))
        return edit

    def test_section_renders_items_and_current(self):
        out, html = self.build(edit=self.add({"kind": "section", "sections": self.SECS, "current": 2,
                                              "say": "0–1분. 두 번째 단원으로 넘어간다."}))
        self.assertNotIn("kind 「section」 없음", out)
        self.assertEqual(html.count('class="sec-item'), 4)
        self.assertIn('class="sec-item on"', html)
        on = html.split('class="sec-item on"', 1)[1][:200]
        self.assertIn("에너지준위", on)

    def test_section_needs_no_lead_or_notes(self):
        out, _ = self.build(edit=self.add({"kind": "section", "sections": self.SECS, "current": 1,
                                           "say": "0–1분. 첫 단원."}))
        for line in out.splitlines():
            if line.startswith("[") and " 2장" in line:
                self.assertNotIn("lead", line)
                self.assertNotIn("notes", line)
                self.assertNotIn("빔", line)

    def test_later_section_reuses_list(self):
        out, html = self.build(edit=self.add(
            {"kind": "section", "sections": self.SECS, "current": 1, "say": "0–1분. 첫 단원."},
            {"kind": "section", "current": 3, "say": "20–21분. 세 번째 단원."}))
        self.assertEqual(html.count('class="sec-item'), 8)
        self.assertNotIn("목차(sections)", out)

    def test_section_current_out_of_range_is_error(self):
        out, _ = self.build(edit=self.add({"kind": "section", "sections": self.SECS, "current": 5,
                                           "say": "0–1분. 넘어간다."}))
        self.assertIn("current", out)
        self.assertIn("고칠 것: 꼴", out)

    def test_section_without_any_list_is_error(self):
        out, _ = self.build(edit=self.add({"kind": "section", "current": 1, "say": "0–1분. 넘어간다."}))
        self.assertIn("sections", out)
        self.assertIn("고칠 것: 꼴", out)


class AnswerReasonsLayout(unittest.TestCase):
    """12-04 미적분·병리 교안: 해설 장 까닭 목록이 개념 장 「왜」 상자와 class(.why)를 같이 써서
    그 상자의 display:flex 를 물려받아 까닭 8줄이 8칸 세로 기둥으로 갈라졌다."""

    build = SectionSlide.build
    add = SectionSlide.add

    def test_answer_reasons_do_not_share_why_box_class(self):
        out, html = self.build(edit=self.add({
            "kind": "answer", "q": "무엇인가?", "answer": "델타는 엡실론의 3분의 1",
            "why": ["임의의 양수 엡실론에 대해 델타를 그렇게 둔다.", "입력 조건에서 출력 조건이 나온다.",
                    "따라서 정의를 만족한다."],
            "say": "0–1분. 답을 맞춘다."}))
        ul = html.split('<div class="abox">', 1)[1].split("</ul>", 1)[0]
        self.assertNotIn('class="why"', ul)
        self.assertIn('<ul class="reasons">', ul)
        self.assertEqual(ul.count("<li>"), 3)


class DarkThemeFigures(unittest.TestCase):
    """12-04 넥슨 본보기: 어두운 장에 교재 그림(흰 바탕)이 흰 네모로 떠 보였다. 어두운 배경이면 빌더가 흰 액자로 받친다."""

    build = BuilderFollowsProfile.build

    def test_dark_slide_puts_figures_on_mat(self):
        out, html = self.build(style={"accent": "#48DFC3", "css": ".slide{background:#03070C;color:#F7F9FC}"})
        self.assertIn('class="imgwrap mat"', html)
        self.assertNotIn('class="imgwrap"', html)
        self.assertNotIn("넘침", out)

    def test_light_slide_keeps_plain_figures(self):
        _, html = self.build(style={"accent": "#1E3A8A", "css": ".slide{background:#FFFFFF}"})
        self.assertIn('class="imgwrap"', html)
        self.assertNotIn("imgwrap mat", html)

    def test_mat_shrinks_image_and_moves_pins_inside(self):
        _, light = self.build(style={"accent": "#1E3A8A"})
        _, dark = self.build(style={"accent": "#1E3A8A", "css": ".slide{background:#111}"})
        wrap = r'class="imgwrap[^"]*" style="width:(\d+)px;height:(\d+)px"><img src="[^"]+" alt="" style="width:(\d+)px'
        lw = [int(m[2]) for m in re.findall(wrap, light)]
        dw = [(int(m[0]), int(m[2])) for m in re.findall(wrap, dark)]
        self.assertTrue(dw)
        for outer, inner in dw:
            self.assertEqual(outer, inner + 40)  # 액자 여백 20px 양쪽
        self.assertLessEqual(max(o for o, _ in dw), max(lw) + 1)  # 액자까지 같은 칸 안


class CssCannotResizeFigures(unittest.TestCase):
    """12-04 넥슨 본보기: .split img{height:740px!important} 로 그림을 키워 빌더가 잰 크기·표지 자리와 화면이 어긋났다."""

    build = BuilderFollowsProfile.build

    def test_resizing_figure_by_css_is_error(self):
        out, _ = self.build(style={"accent": "#1E3A8A", "css": ".k-explain .split img{height:740px}"})
        self.assertIn("크기와 자리는 바꾸지 않음", out)
        self.assertIn("고칠 것: 꼴", out)

    def test_important_is_error(self):
        out, _ = self.build(style={"accent": "#1E3A8A", "css": ".lead{color:#333 !important}"})
        self.assertIn("!important", out)
        self.assertIn("고칠 것: 꼴", out)

    def test_figure_colors_are_allowed(self):
        out, _ = self.build(style={"accent": "#1E3A8A", "css": ".k-figure .imgwrap{background:white;border-radius:12px} figcaption{color:#555}"})
        self.assertNotIn("크기와 자리는 바꾸지 않음", out)
        self.assertNotIn("!important", out)


if __name__ == "__main__":
    unittest.main()
