"""찍은 slides.html 을 브라우저로 그려 장마다 빈 곳을 재고, 모든 장을 모아 보기 그림(sheet.jpg)으로 남긴다.

빌더의 넘침·빈 곳 어림은 글 폭 계산이라, 그림이 작게 들어가거나 가운데 몇 줄만 남은 장을 놓친다.
실제로 그려 보면 바로 보인다 — 모델이 모아 보기를 열어 보고 고치게 한다.

    python3 shoot_deck.py slides.html [폴더]   → 폴더/sheet.jpg, 장마다 빈 비율

브라우저(chromium·chrome)와 Pillow 가 있어야 한다. 없으면 아무것도 찍지 않고 None.
"""
import os
import re
import subprocess
import sys
import tempfile

from shoot_figs import find_browser

W, H, GAP = 1920, 1080, 40
TOP, BOTTOM, X0, X1 = 128, 970, 72, 1848  # 본문 칸(머리 줄 아래, 꼬리 줄 위)
PER_SHOT = 6
EMPTY_LIMIT = 0.4  # 본문 칸 가운데 큰 빈 띠가 이만큼 넘으면 「빈 장」(줄 사이 틈은 안 셈)
SKIP_KINDS = {"cover", "section", "statement", "break"}


def _split(doc):
    m = re.search(r'<div class="viewport">\n', doc)
    secs = re.findall(r"<section\b[^>]*class=\"slide\b.*?</section>", doc, re.S)
    # 직접 쓴 교안(floor_check)은 viewport 가 없다 — 첫 장 앞까지가 머리
    first = re.search(r"<section\b[^>]*class=\"slide\b", doc)
    head = doc[:m.end()] if m else doc[:first.start()] if first else doc
    end = doc.rfind("</section>")
    # 넘기기 스크립트는 한 장만 보이게 하므로 끄고, 수식(KaTeX)은 그리게 둠
    tail = doc[end + len("</section>"):].replace("document.documentElement.classList.add('deck-js');", "") if end >= 0 else "</div></body></html>"
    style = ("<style>body{margin:0!important;background:#888}.slide{margin:0 0 %dpx 0!important;display:block!important;"
             "visibility:visible!important;opacity:1!important;transform:none!important;position:relative!important}</style>") % GAP
    return head.replace("</head>", style + "</head>", 1), secs, tail


def _shoot(browser, html_text, png, n):
    with tempfile.TemporaryDirectory() as tmp:
        page = os.path.join(tmp, "s.html")
        with open(page, "w", encoding="utf-8") as fh:
            fh.write(html_text)
        cmd = [browser, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
               f"--user-data-dir={os.path.join(tmp, 'p')}", "--virtual-time-budget=8000",
               f"--window-size={W},{n * (H + GAP)}", f"--screenshot={png}", "file://" + page]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    return os.path.exists(png) and os.path.getsize(png) > 0


NEAR = 40  # 글 줄 사이·칸 사이 틈(이 px 안)은 빈 곳으로 세지 않음


def blank_ratio(im):
    """본문 칸에서 큰 빈 띠(바탕색만 있는 가로줄이 NEAR 넘게 이어진 곳)의 비율. 줄 사이 틈은 뺀다."""
    bg = im.getpixel((8, 600))
    px = im.load()
    ys = list(range(TOP, BOTTOM, 2))
    ink = []
    for y in ys:
        hit = False
        for x in range(X0, X1, 3):
            p = px[x, y]
            if abs(p[0] - bg[0]) + abs(p[1] - bg[1]) + abs(p[2] - bg[2]) > 40:
                hit = True
                break
        ink.append(hit)
    k = NEAR // 2
    near = [any(ink[max(0, i - k):i + k + 1]) for i in range(len(ys))]
    return sum(1 for v in near if not v) / len(ys)


def shoot(html_path, folder, kinds=None):
    """[(장 번호, 빈 비율)] 과 모아 보기 경로 목록. 찍을 도구가 없으면 None."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return None
    browser = find_browser()
    if not browser:
        return None
    doc = open(html_path, encoding="utf-8").read()
    head, secs, tail = _split(doc)
    if not secs:
        return None
    shots = []
    with tempfile.TemporaryDirectory() as tmp:
        for k in range(0, len(secs), PER_SHOT):
            part = secs[k:k + PER_SHOT]
            png = os.path.join(tmp, f"{k}.png")
            if not _shoot(browser, head + "\n".join(part) + tail, png, len(part)):
                return None
            big = Image.open(png).convert("RGB")
            for j in range(len(part)):
                y = j * (H + GAP)
                if y + H > big.height:
                    return None
                shots.append(big.crop((0, y, W, y + H)))
    result = []
    for i, im in enumerate(shots, 1):
        kind = kinds[i - 1] if kinds and i - 1 < len(kinds) else None
        result.append((i, None if kind in SKIP_KINDS else blank_ratio(im)))
    cols, tw, th = 4, 480, 270
    rows = (len(shots) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * (th + 6)), "#777777")
    dr = ImageDraw.Draw(sheet)
    for i, im in enumerate(shots):
        x, y = (i % cols) * tw, (i // cols) * (th + 6)
        sheet.paste(im.resize((tw - 4, th - 2)), (x + 2, y + 2))
        dr.rectangle((x + 2, y + 2, x + 42, y + 30), fill="#000000")
        dr.text((x + 8, y + 8), str(i + 1), fill="#ffffff")
    out = os.path.join(folder, "sheet.jpg")
    sheet.save(out, quality=80)
    return result, [out]


if __name__ == "__main__":
    r = shoot(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(sys.argv[1])))
    if r is None:
        print("찍을 도구(chromium·chrome, Pillow)가 없음")
    else:
        for n, b in r[0]:
            print(n, "-" if b is None else f"{round(b * 100)}% 빔")
        print(r[1][0])
