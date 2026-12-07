"""본보기 모양을 따르려고 모델이 HTML 을 직접 쓴 교안에도 바닥(교재 그림 다 넣기, 그림 속 말, 교과서 숫자 대조, 교재 오기)을 거는 floor_check.py."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BODIES = {5: "The range is 400 nm to 700 nm and the peak is at 680 nm.", 6: "About 10 percent of energy passes."}


def book(d, pages=(5, 6)):
    from PIL import Image
    os.makedirs(os.path.join(d, "media"))
    images = {}
    for i, pg in enumerate(pages, 1):
        name = f"p{pg:02d}-{i}.webp"
        Image.new("RGB", (800, 500), (230, 230, 230)).save(os.path.join(d, "media", name), "WEBP")
        images[str(pg)] = [{"file": f"media/{name}", "width": 800, "height": 500, "page": pg}]
    idx = {"source": "교재.pdf", "unit": "page", "images": images,
           "pages": {str(k): {"text": "ok", "scan": False, "figures": 1, "body": v} for k, v in BODIES.items()}}
    with open(os.path.join(d, "media", "index.json"), "w", encoding="utf-8") as fh:
        json.dump(idx, fh, ensure_ascii=False)


def slide(inner, attrs=""):
    return f'<section class="slide" style="width:1920px;height:1080px"{attrs}><div style="font-size:40px">{inner}</div></section>'


def img(name, terms='Label one=이름 하나'):
    t = "" if terms is None else f' data-terms="{terms}"'
    return f'<img src="media/{name}"{t} style="width:900px">'


FIG5 = slide(img("p05-1.webp") + "<p>이름 하나를 봐요.</p>")
FIG6 = slide(img("p06-2.webp", terms="") + "<p>사진이에요.</p>")


def run(slides, floor=None, prep=book):
    tmp = tempfile.mkdtemp()
    try:
        prep(tmp)
        doc = '<!DOCTYPE html><html lang="ko"><head><meta charset="UTF-8"><style>.slide{position:relative;overflow:hidden}</style></head><body>' + "".join(slides) + "</body></html>"
        with open(os.path.join(tmp, "draft.html"), "w", encoding="utf-8") as fh:
            fh.write(doc)
        fl = {"pages": [5, 6], "media": "media"}
        fl.update(floor or {})
        with open(os.path.join(tmp, "floor.json"), "w", encoding="utf-8") as fh:
            json.dump(fl, fh, ensure_ascii=False)
        r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "floor_check.py"), "draft.html", "floor.json", "--out", "slides.html"],
                           cwd=tmp, capture_output=True, text=True, env=dict(os.environ, LECTURE_NO_SHOOT="1"))
        out = os.path.join(tmp, "slides.html")
        html = open(out, encoding="utf-8").read() if os.path.exists(out) else ""
        return r.stdout + r.stderr, html, r.returncode
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


class FloorCheck(unittest.TestCase):
    def test_clean_draft_passes_and_inlines_images(self):
        out, html, code = run([FIG5, FIG6, slide("<p>빛은 400–700 nm 구간을 써요.</p>")])
        self.assertEqual(code, 0, out)
        self.assertIn("data:image/webp;base64,", html)
        self.assertNotIn('src="media/', html)
        self.assertIn("[교재 그림]", out)
        self.assertIn("[교과서 대조]", out)

    def test_missing_textbook_figure_is_error(self):
        out, _, code = run([FIG5])
        self.assertEqual(code, 1, out)
        self.assertIn("p06-2.webp", out)

    def test_figures_out_allows_skip(self):
        out, _, code = run([FIG5], {"figures_out": [{"file": "p06-2.webp", "why": "5쪽 그림과 같은 내용"}]})
        self.assertEqual(code, 0, out)

    def test_img_without_terms_is_error(self):
        out, _, code = run([slide(img("p05-1.webp", terms=None)), FIG6])
        self.assertEqual(code, 1, out)
        self.assertIn("data-terms", out)

    def test_korean_term_must_be_on_screen(self):
        out, _, code = run([slide(img("p05-1.webp") + "<p>다른 말만 있어요.</p>"), FIG6])
        self.assertEqual(code, 1, out)
        self.assertIn("이름 하나", out)

    def test_number_not_in_textbook_is_error(self):
        out, _, code = run([FIG5, FIG6, slide("<p>빛은 250 nm 까지 써요.</p>")])
        self.assertEqual(code, 1, out)
        self.assertIn("「250」", out)

    def test_data_refs_allow_outside_number(self):
        out, _, code = run([FIG5, FIG6, slide("<p>빛은 250 nm 까지 써요.</p>", ' data-refs="https://example.org/data"')])
        self.assertEqual(code, 0, out)

    def test_errata_fixed_value_passes(self):
        out, _, code = run([FIG5, FIG6, slide("<p>봉우리는 690 nm 예요.</p>")],
                           {"errata": [{"page": 5, "book": "680 nm", "fixed": "690 nm", "why": "6쪽 표와 앞 문단이 690 nm 로 맞음"}]})
        self.assertEqual(code, 0, out)
        self.assertIn("[교재 오기] 1곳", out)

    def test_notes_numbers_not_checked(self):
        out, _, code = run([FIG5, FIG6, slide('<p>빛을 봐요.</p><aside class="slide-notes">20–24분, 250 nm 이야기</aside>')])
        self.assertEqual(code, 0, out)

    def test_format_blocker_fails(self):
        bad = '<section class="slide" style="width:1600px;height:900px"><p>크기 틀림</p></section>'
        out, _, code = run([FIG5, FIG6, bad])
        self.assertEqual(code, 1, out)
        self.assertIn("DECK-2", out)


if __name__ == "__main__":
    unittest.main()
