"""본보기 PDF 를 재서 게이트가 대 볼 틀(frame)을 내는 style_profile.measure_frame 시험.

틀: 장마다 되풀이되는 머리줄·쪽 번호·표시(머리·꼬리), 글자 크기(제목·본문·가장 작은 것, 장 높이 대비),
장당 글자·잉크 범위, 부품(왼쪽 띠 카드·둥근 카드·판·번호 목록·그림)과 장 차례.
"""
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import style_profile  # noqa: E402

NAVY = (0.08, 0.17, 0.29)
BLUE = (0.14, 0.34, 0.65)
RED = (0.78, 0.24, 0.27)
GREY = (0.8, 0.83, 0.88)
PALE = (0.97, 0.98, 0.99)


def chrome(p, n):
    p.draw_rect(fitz_rect(48, 29, 69, 50), color=None, fill=BLUE)          # 머리 아이콘
    p.insert_text((79, 46), "Physics 4", fontsize=14, color=NAVY)          # 머리줄
    p.draw_rect(fitz_rect(48, 495, 912, 496), color=None, fill=GREY)      # 꼬리 선
    p.insert_text((885, 520), str(n), fontsize=13.6, color=BLUE)          # 쪽 번호
    p.draw_rect(fitz_rect(50, 89, 86, 92), color=None, fill=RED)          # 제목 밑 짧은 막대


def fitz_rect(*a):
    import fitz
    return fitz.Rect(*a)


def make_ref(path, pages=6):
    import fitz
    doc = fitz.open()
    for n in range(1, pages + 1):
        p = doc.new_page(width=960, height=540)
        chrome(p, n)
        p.insert_text((46, 80), f"Title of slide {n}", fontsize=36, color=NAVY)
        if n == 2:  # 왼쪽 띠 카드 둘
            for x in (48, 498):
                p.draw_rect(fitz_rect(x, 200, x + 414, 390), color=None, fill=PALE)
                p.draw_rect(fitz_rect(x, 200, x + 4, 390), color=None, fill=BLUE if x == 48 else RED)
            p.insert_text((70, 250), "Body text on the card is here", fontsize=18, color=NAVY)
            p.insert_text((520, 250), "Body text on the other card", fontsize=18, color=NAVY)
        elif n == 3:  # 번호 목록
            for i, y in enumerate((200, 260, 320), 1):
                p.insert_text((72, y), str(i), fontsize=24, color=RED)
                p.insert_text((115, y), f"Item number {i} text", fontsize=20, color=NAVY)
        elif n == 4:  # 둥근 카드
            p.draw_rect(fitz_rect(48, 161, 462, 468), color=None, fill=PALE, radius=0.08)
            p.insert_text((70, 250), "Question in a round card", fontsize=18, color=NAVY)
            p.insert_text((70, 440), "small source note", fontsize=10, color=NAVY)
        else:
            p.insert_text((60, 200), "Body paragraph line one here", fontsize=18, color=NAVY)
            p.insert_text((60, 230), "Body paragraph line two here", fontsize=18, color=NAVY)
    doc.save(path)


class Frame(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.path = os.path.join(cls.tmp, "ref.pdf")
        make_ref(cls.path)
        cls.f = style_profile.measure_frame(cls.path)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def test_page_number_found_bottom_right(self):
        pn = self.f["chrome"]["page_number"]
        self.assertGreaterEqual(pn["share"], 0.99)
        self.assertGreater(pn["box"][0], 0.85)   # 오른쪽
        self.assertGreater(pn["box"][1], 0.85)   # 아래
        self.assertEqual(pn["color"], "#2457A6")

    def test_running_head_found_top_left(self):
        rh = self.f["chrome"]["running_head"]
        self.assertGreaterEqual(rh["share"], 0.99)
        self.assertLess(rh["box"][0], 0.15)
        self.assertLess(rh["box"][1], 0.12)
        self.assertIn("Physics 4", rh["texts"])

    def test_recurring_marks(self):
        boxes = [m["box"] for m in self.f["chrome"]["marks"]]
        self.assertGreaterEqual(len(boxes), 3)   # 아이콘·꼬리 선·제목 막대
        self.assertTrue(any(b[3] - b[1] < 0.01 and b[2] - b[0] > 0.8 for b in boxes))  # 꼬리 선

    def test_type_sizes_relative_to_height(self):
        t = self.f["type"]
        self.assertAlmostEqual(t["title"], 36 / 540, places=3)
        self.assertAlmostEqual(t["body"], 18 / 540, places=2)
        self.assertAlmostEqual(t["min"], 10 / 540, places=3)   # 머리·꼬리·쪽 번호는 빼고 잼
        self.assertEqual(t["px1080"]["title"], 72)

    def test_parts_detected_on_right_slides(self):
        parts = self.f["parts"]
        self.assertEqual(parts["strip_card"]["slides"], [2])
        self.assertEqual(parts["numbered"]["slides"], [3])
        self.assertEqual(parts["round_card"]["slides"], [4])

    def test_sequence_and_density(self):
        seq = self.f["sequence"]
        self.assertEqual(len(seq), 6)
        self.assertEqual(seq[1]["title"], "Title of slide 2")
        self.assertIn("strip_card", seq[1]["parts"])
        d = self.f["density"]
        self.assertLessEqual(d["chars"]["p10"], d["chars"]["p90"])
        self.assertTrue(0 < d["ink"]["median"] < 1)

    def test_profile_carries_frame_for_pdf(self):
        p = style_profile.profile(self.path)
        self.assertIn("frame", p)
        self.assertTrue(any("쪽 번호" in s for s in p["summary"]))


class FrameMissingChrome(unittest.TestCase):
    def test_no_chrome_when_not_repeated(self):
        import fitz
        tmp = tempfile.mkdtemp()
        try:
            path = os.path.join(tmp, "bare.pdf")
            doc = fitz.open()
            for n in range(4):
                p = doc.new_page(width=960, height=540)
                p.insert_text((60, 80 + n * 30), f"Different title {n}", fontsize=32)
                p.insert_text((60, 300), "Some body words", fontsize=18)
            doc.save(path)
            f = style_profile.measure_frame(path)
            self.assertIsNone(f["chrome"]["page_number"])
            self.assertIsNone(f["chrome"]["running_head"])
            self.assertEqual(f["chrome"]["marks"], [])
        finally:
            shutil.rmtree(tmp)


if __name__ == "__main__":
    unittest.main()
