"""그림 꺼내기(extract_media.py) 시험: 교재 글 상자가 그림에 섞이는 것, --crop 결과의 기록.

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
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import extract_media  # noqa: E402

PARA = ("The shell model treats each nucleon as moving in an average potential made by all the others, "
        "so nucleons fill energy levels much like electrons do in atoms. Closed shells give extra stability.")


def make_pdf(path):
    """한 쪽(600×800pt): 왼쪽에 선으로 그린 에너지준위 그림, 바로 오른쪽(8pt 옆)에 분홍 바탕 설명 상자(문단 글).
    12-04 ChatGPT 교안 10장: Co-60 그림에 교재의 분홍 「각껍질 모형」 상자가 같이 잘려 들어갔다."""
    import fitz
    doc = fitz.open()
    p = doc.new_page(width=600, height=800)
    p.insert_text((50, 60), "Chapter 3. Nuclear structure", fontsize=14)
    # 그림: 준위 가로줄 넷, 붕괴 화살표(사선), 곡선 하나
    for y in (140, 200, 260, 330):
        p.draw_line((60, y), (290, y), width=1.5)
    p.draw_line((90, 140), (150, 200), width=1.2)
    p.draw_line((150, 200), (150, 330), width=1.2)
    p.draw_bezier((200, 140), (220, 180), (240, 220), (260, 260), width=1.2)
    p.insert_text((230, 195), "1.17 MeV", fontsize=8)
    p.insert_text((230, 255), "1.33 MeV", fontsize=8)
    # 분홍 설명 상자(그림과 8pt 떨어짐) — 교재 본문 글
    p.draw_rect((298, 130, 560, 330), color=None, fill=(1.0, 0.85, 0.9))
    p.insert_textbox((308, 140, 550, 320), PARA, fontsize=11)
    # 그림 아래 본문
    p.insert_textbox((50, 400, 560, 520), PARA + " " + PARA, fontsize=11)
    doc.save(path)


def make_pdf_lines(path):
    """방사선물리학 30쪽 꼴: 분홍 상자가 그림 위에 붙어 있고, 상자 글은 줄마다 따로 찍힘(블록 하나에 줄 하나).
    아래에는 줄로 짠 표(칸 글이 여러 줄) — 표는 문단으로 보고 자르면 안 됨."""
    import fitz
    doc = fitz.open()
    p = doc.new_page(width=550, height=746)
    p.draw_rect((139, 339, 484, 395), color=None, fill=(0.99, 0.85, 0.93))
    p.insert_text((149, 355), "Shell model of the nucleus", fontsize=10)
    p.insert_text((149, 371), "Nuclei with special numbers of protons or neutrons are very stable ones.", fontsize=9)
    p.insert_text((149, 386), "These are 2, 8, 20, 28, 50, 82 and are called magic numbers here.", fontsize=9)
    for y in (420, 470, 520, 560):  # 준위 가로줄
        p.draw_line((330, y), (470, y), width=1.5)
    p.draw_line((300, 405), (330, 420), width=1)
    p.draw_bezier((400, 420), (405, 450), (405, 480), (400, 520), width=1)
    p.insert_text((480, 470), "1.33", fontsize=8)
    # 표: 바깥 줄 + 가로줄 + 세로줄, 칸마다 글
    x0, x1, ys = 100, 480, [600, 618, 636, 654, 672]
    for y in ys:
        p.draw_line((x0, y), (x1, y), width=1)
    for x in (100, 250, 330, 400, 480):
        p.draw_line((x, ys[0]), (x, ys[-1]), width=1)
    for i, y in enumerate(ys[:-1]):
        p.insert_text((104, y + 13), f"Isotope kind number {i} row", fontsize=9)
        p.insert_text((254, y + 13), "same", fontsize=9)
        p.insert_text((334, y + 13), "differs", fontsize=9)
    doc.save(path)


class TextBoxNotInFigure(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.pdf = os.path.join(cls.tmp, "book.pdf")
        make_pdf(cls.pdf)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def test_auto_figure_leaves_out_text_box(self):
        found, states = extract_media.pdf_figures(self.pdf, "1")
        figs = [n for _, _, n in found if "fig" in n]
        self.assertEqual(len(figs), 1, found)
        box = states[1]["boxes"][figs[0]]
        self.assertLess(box[2], 0.5, box)  # 오른쪽 경계가 분홍 상자(x 298/600=0.497) 앞
        self.assertGreater(box[2], 0.4, box)  # 그림(x 290)은 다 들어옴

    def test_line_by_line_box_above_figure_is_left_out(self):
        path = os.path.join(self.tmp, "lines.pdf")
        make_pdf_lines(path)
        found, states = extract_media.pdf_figures(path, "1")
        boxes = states[1]["boxes"]
        figs = [n for n in boxes if "fig" in n]
        self.assertEqual(len(figs), 1, boxes)
        b = boxes[figs[0]]
        self.assertGreater(b[1], 395 / 746, b)  # 위 경계가 분홍 상자 아래
        self.assertGreater(b[0], 0.45, b)  # 상자 폭만큼 남은 왼쪽 빈 곳도 좁힘(그림은 x 300 부터)
        tables = [n for n in boxes if "table" in n]
        self.assertEqual(len(tables), 1, boxes)
        t = boxes[tables[0]]
        self.assertLess(t[0], 0.2, t)  # 표는 칸 글이 있어도 자르지 않음
        self.assertGreater(t[2], 0.85, t)

    def run_cli(self, *args, out="media"):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "extract_media.py"), self.pdf, "--out", out, *args],
                           cwd=self.tmp, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_crop_with_text_box_warns_and_gives_trimmed_crop(self):
        out = self.run_cli("--crop", "1:0.05,0.15,0.95,0.43", out="c1")
        self.assertIn("[글 문단 섞임]", out)
        m = re.search(r"--crop 1:([\d.]+),([\d.]+),([\d.]+),([\d.]+)", out.split("[글 문단 섞임]", 1)[1])
        self.assertTrue(m, out)
        x0, y0, x1, y1 = map(float, m.groups())
        self.assertLessEqual(x1, 0.497)
        self.assertGreaterEqual(x1, 0.45)

    def test_clean_crop_does_not_warn(self):
        out = self.run_cli("--crop", "1:0.08,0.15,0.49,0.43", out="c2")
        self.assertNotIn("[글 문단 섞임]", out)

    def test_crop_is_added_to_existing_index(self):
        self.run_cli("--pages", "1", out="c3")
        before = json.load(open(os.path.join(self.tmp, "c3", "index.json"), encoding="utf-8"))
        n_before = sum(len(v) for v in before["images"].values())
        self.run_cli("--crop", "1:0.08,0.15,0.49,0.43", out="c3")
        self.run_cli("--crop", "1:0.08,0.15,0.30,0.43", out="c3")
        idx = json.load(open(os.path.join(self.tmp, "c3", "index.json"), encoding="utf-8"))
        entries = [e for v in idx["images"].values() for e in v]
        self.assertEqual(len(entries), n_before + 2)  # 앞서 꺼낸 그림이 지워지지 않음
        crops = [e for e in entries if e["from"].startswith("crop")]
        self.assertEqual(len({e["file"] for e in crops}), 2)  # 두 번째 자르기가 첫 번째 파일을 덮지 않음
        for e in crops:
            self.assertEqual(e["page"], 1)
            self.assertEqual(len(e["box"]), 4)
            self.assertTrue(os.path.exists(os.path.join(self.tmp, e["file"])))

    def test_index_entries_carry_page_and_box(self):
        self.run_cli("--pages", "1", out="c4")
        idx = json.load(open(os.path.join(self.tmp, "c4", "index.json"), encoding="utf-8"))
        self.assertEqual(idx["source"], "book.pdf")
        for e in idx["images"]["1"]:
            self.assertEqual(e["page"], 1)
            self.assertEqual(len(e["box"]), 4)


if __name__ == "__main__":
    unittest.main()
