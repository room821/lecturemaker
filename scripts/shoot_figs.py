"""손그림(figure.svg)을 장 번호·원고와 나란히 그림 파일로 찍는다.

모델이 SVG 좌표만 적고 그림을 안 보면 위아래·방향이 뒤집힌 그림을 낸다.
모델은 SVG 좌표만 적고 그림을 한 번도 보지 않으니 모양·이름표 자리가 틀려도 모른다. 찍어서 열어 보게 한다.

    python3 shoot_figs.py deck.json 폴더   → 폴더/figs.png (손그림이 6장 넘으면 figs-1.png, figs-2.png …)

브라우저(chromium·chrome)가 있으면 원고까지 함께, 없고 cairosvg 가 있으면 그림·제목만. 둘 다 없으면 찍지 않는다.
"""
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

PER_SHEET = 6
CELL_W, FIG_W, FIG_H = 900, 860, 470


def hand_figs(deck):
    """(장 번호, 제목, 원고, svg) — 손으로 그린 것만(받은 img 가 있으면 뺌)."""
    out = []
    for i, s in enumerate(deck.get("slides", []), 1):
        f = s.get("figure") if isinstance(s.get("figure"), dict) else {}
        svg = str(f.get("svg") or "").strip() if not f.get("img") else ""
        if not svg:
            svg = str(s.get("svg") or "").strip()
        if svg.startswith("<svg") and "viewBox" in svg:
            out.append((i, str(s.get("title", "")), str(s.get("script", "")), svg))
    return out


def _sized(svg, w, h):
    m = re.search(r'viewBox="\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)', svg)
    vw, vh = (float(m.group(1)), float(m.group(2))) if m else (w, h)
    k = min(w / vw, h / vh)
    opening = re.match(r"<svg\b[^>]*>", svg)
    tag = re.sub(r'\s(width|height|style)="[^"]*"', "", opening.group(0))
    return tag.replace("<svg", f'<svg width="{round(vw * k)}" height="{round(vh * k)}"', 1) + svg[opening.end():], vw * k, vh * k


def ko_font():
    """이 기계에 있는 한글 글꼴 이름. 어떤 작업 환경은 글꼴 목록에 나눔·Noto CJK 가 있는데도 지정한 이름과 안 맞아
    한글이 네모로 찍혔고, 모델이 이름표(「사과는 빨강」)를 못 읽어 그림·원고 어긋남을 못 봄."""
    try:
        out = subprocess.run(["fc-list", ":lang=ko", "family"], capture_output=True, text=True, timeout=10).stdout
    except Exception:
        return []
    fams = []
    for line in out.splitlines():
        for f in line.split(","):
            f = f.strip()
            if f and f.isascii() and f not in fams:
                fams.append(f)
    sans = [f for f in fams if re.search(r"Gothic|Sans|Dotum|Gulim|Square|Pretendard|Apple SD", f, re.I)]
    return sans + [f for f in fams if f not in sans]


def _font_stack():
    # 웹 글꼴 이름을 앞에 두면 그 이름이 없는 환경에서 네모 — 한글 고딕 이름을 먼저
    fams = ["Noto Sans CJK KR", "NanumGothic", "Nanum Gothic", "NanumSquare", "Apple SD Gothic Neo"] + ko_font()[:4] + ["sans-serif"]
    return ",".join(f if f == "sans-serif" else f'"{f}"' for f in dict.fromkeys(fams))


def sheet_html(items):
    cells = []
    for n, title, script, svg in items:
        body, _, _ = _sized(svg, FIG_W, FIG_H)
        cut = script if len(script) <= 260 else script[:260] + "…"
        cells.append(f'<div class="c"><h2>{n}장 · {html.escape(title)}</h2><div class="f">{body}</div>'
                     f'<p>원고: {html.escape(cut)}</p></div>')
    return ('<!DOCTYPE html><html lang="ko"><head><meta charset="UTF-8"><style>'
            'body{margin:0;background:#ddd;font-family:' + _font_stack() + '}svg text{font-family:' + _font_stack() + '!important}'
            f'.g{{display:grid;grid-template-columns:repeat(2,{CELL_W}px);gap:16px;padding:16px}}'
            '.c{background:#fff;padding:16px 20px;box-sizing:border-box;height:720px;overflow:hidden}'
            f'.f{{height:{FIG_H}px;display:flex;align-items:center;justify-content:center;border:1px solid #ccc}}'
            'h2{font-size:24px;margin:0 0 10px}p{font-size:17px;line-height:1.45;color:#333;margin:10px 0 0}'
            '</style></head><body><div class="g">' + "".join(cells) + "</div></body></html>")


_MAC_CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def _cache_candidates():
    """playwright 가 받아 둔 chromium(`npx playwright install chromium` · `python -m playwright install chromium`)."""
    import glob
    roots = [os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or "",
             os.path.expanduser("~/.cache/ms-playwright"), os.path.expanduser("~/Library/Caches/ms-playwright"),
             "/ms-playwright"]
    pats = ("chromium-*/chrome-linux*/chrome", "chromium-*/chrome-mac*/Chromium.app/Contents/MacOS/Chromium",
            "chromium_headless_shell-*/chrome-*/headless_shell", "chromium_headless_shell-*/chrome-*/chrome-headless-shell")
    out = []
    for root in roots:
        if not root or root == "0" or not os.path.isdir(root):
            continue
        for pat in pats:
            out += sorted(glob.glob(os.path.join(root, pat)), reverse=True)
    return out


def _playwright_paths():
    """설치된 playwright(Node·파이썬)에게 자기 chromium 자리를 묻는다. 없으면 빈 목록."""
    asks = []
    if shutil.which("node"):
        asks.append(["node", "--input-type=module", "-e",
                     "const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright');"
                     "console.log(chromium.executablePath())"])
    asks.append([sys.executable, "-c",
                 "from playwright.sync_api import sync_playwright\n"
                 "with sync_playwright() as p: print(p.chromium.executable_path)"])
    out = []
    for cmd in asks:
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        except Exception:
            continue
        p = r.stdout.strip().splitlines()[-1] if r.returncode == 0 and r.stdout.strip() else ""
        if p and os.path.exists(p):
            out.append(p)
    return out


def _runs(path):
    """켜지는지 본다. 본체 없는 껍데기(켜자마자 127)를 거른다."""
    try:
        return subprocess.run([path, "--version"], capture_output=True, timeout=30).returncode == 0
    except Exception:
        return False


def find_browser():
    cands = [shutil.which(n) for n in ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable", "chrome")]
    cands.append(_MAC_CHROME if os.path.exists(_MAC_CHROME) else None)
    seen = set()
    for group in (cands, _cache_candidates()):
        for p in group:
            if p and p not in seen:
                seen.add(p)
                if _runs(p):
                    return p
    for p in _playwright_paths():
        if p not in seen and _runs(p):
            return p
    return None


def _shoot_browser(items, png, browser):
    rows = (len(items) + 1) // 2
    with tempfile.TemporaryDirectory() as tmp:
        page = os.path.join(tmp, "figs.html")
        with open(page, "w", encoding="utf-8") as fh:
            fh.write(sheet_html(items))
        cmd = [browser, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
               f"--user-data-dir={os.path.join(tmp, 'p')}",
               f"--window-size={CELL_W * 2 + 48},{rows * 736 + 16}", f"--screenshot={png}", "file://" + page]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
    return os.path.exists(png) and os.path.getsize(png) > 0


def _wrap(t, n=46, rows=5):
    """원고를 줄 나눔(한글 한 글자 ≈ 17px 글자 크기의 폭, 860px 에 46자 안팎)."""
    out, cur = [], ""
    for w in t.split():
        if len(cur) + len(w) + 1 > n and cur:
            out.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        out.append(cur)
    return out[:rows - 1] + ([" ".join(out[rows - 1:])[:n - 1] + "…"] if len(out) > rows else out[rows - 1:rows])


def _shoot_cairo(items, png):
    # chromium 찍기가 안 되는 환경은 여기로 옴 — 원고 줄이 없으면 그림만 보고 원고와 대조를 못 함
    import cairosvg  # noqa: 있는 환경에서만
    CH = 680
    rows = (len(items) + 1) // 2
    W, H = CELL_W * 2 + 48, rows * (CH + 16) + 16
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
             f'<style>text{{font-family:{html.escape(_font_stack())}!important}}</style><rect width="{W}" height="{H}" fill="#ddd"/>']
    for k, (n, title, script, svg) in enumerate(items):
        x, y = 16 + (k % 2) * (CELL_W + 16), 16 + (k // 2) * (CH + 16)
        body, w, h = _sized(svg, FIG_W, FIG_H)
        body = body.replace("<svg", f'<svg x="{x + 20 + (FIG_W - w) / 2:.0f}" y="{y + 60 + (FIG_H - h) / 2:.0f}"', 1)
        lines = "".join(f'<text x="{x + 20}" y="{y + 60 + FIG_H + 32 + i * 25}" font-size="17" fill="#333">{html.escape(("원고: " if i == 0 else "") + l)}</text>'
                        for i, l in enumerate(_wrap(script)))
        parts.append(f'<rect x="{x}" y="{y}" width="{CELL_W}" height="{CH}" fill="#fff"/>'
                     f'<text x="{x + 20}" y="{y + 40}" font-size="24" font-weight="bold">{n}장 · {html.escape(title)}</text>{body}{lines}')
    parts.append("</svg>")
    cairosvg.svg2png(bytestring="".join(parts).encode("utf-8"), write_to=png)
    return os.path.exists(png)


def shoot(deck, folder):
    """찍은 파일 경로 목록. 손그림이 없거나 찍을 도구가 없으면 []."""
    items = hand_figs(deck)
    if not items:
        return []
    groups = [items[i:i + PER_SHEET] for i in range(0, len(items), PER_SHEET)]
    names = ["figs.png"] if len(groups) == 1 else [f"figs-{k}.png" for k in range(1, len(groups) + 1)]
    browser = find_browser()
    done = []
    for g, name in zip(groups, names):
        png = os.path.join(folder, name)
        if os.path.exists(png):
            os.remove(png)
        ok = False
        try:
            if browser:
                ok = _shoot_browser(g, png, browser)
            if not ok:
                ok = _shoot_cairo(g, png)
        except Exception:
            ok = False
        if ok:
            done.append(png)
    return done


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("쓰는 법: python3 shoot_figs.py deck.json 폴더", file=sys.stderr)
        sys.exit(1)
    d = json.load(open(sys.argv[1], encoding="utf-8"))
    got = shoot(d, sys.argv[2])
    print("\n".join(got) if got else "손그림이 없거나 찍을 도구(chromium·chrome·cairosvg)가 없음")
