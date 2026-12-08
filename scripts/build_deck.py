#!/usr/bin/env python3
"""deck.json → slides.html (페디 교안 형식). 표준 라이브러리만 씀.

    python3 build_deck.py deck.json slides.html

장 종류(kind)마다 정해진 자리에 글을 놓고, 브라우저 없이 글 폭을 어림해
넘침(종료 코드 2)과 빈 곳(종료 코드 4)을 잰다. 꼴 오류는 종료 코드 1, 다 맞으면 0.
넘치거나 비어도 HTML 은 써 두므로 열어 볼 수 있다. 꼴은 reference/deck-json.md(지시문이면 3절)를 따른다.
"""
import base64
import html
import json
import math
import os
import re
import struct
import sys

W, H = 1920, 1080
X0, CW = 72, 1776           # 본문 왼쪽, 본문 폭
TOP, BOTTOM = 128, 970      # 본문 칸 위·아래(머리 줄 아래, 꼬리 줄 위)
GAP_MAIN = 28               # 결론 줄과 본문 사이, 본문과 해설 띠 사이
EMPTY_MAX = 0.25            # 본문 칸 높이의 25% 넘게 비면 「빔」(실제 교안으로 맞춘 값)
LEFT_W, RIGHT_X = 1060, 1180  # 그림 2단: 그림 칸 폭, 오른쪽 글 칸 시작
RIGHT_W = X0 + CW - RIGHT_X
ABC_TYPE = ' type="A"'  # 「A. …」로 적은 보기를 글자 번호 목록으로
DERIVE_WHY_W =round((CW - 56 - 64) / 2.25)  # derive 장 근거 칸 폭(번호 56px, 식 1.25 : 근거 1)
DERIVE_TEX_W = round((CW - 56 - 64) * 1.25 / 2.25)  # derive 장 식 칸 폭(넘치면 잘려 안 보임)

BODY_KINDS = {"explain", "map", "compare", "figure", "pair", "table", "process", "formula", "derive", "stat", "contrast", "code", "timeline", "cause"}
HOOK_TYPES = {"비유", "기억", "대비", "예"}
ALL_KINDS = BODY_KINDS | {"cover", "section", "statement", "question", "answer", "summary", "custom", "break"}
# 빌더가 화면에 찍는 꼬리표. 덱 lang 이 en 이면 영어로 — 「화면은 영어로」 교안에 한국어 꼬리표가 남지 않게
LABELS = {
    "ko": {"goals": "이번 시간 목표", "case": "사례", "why": "왜", "but": "다만", "discuss": "조별 토론", "think": "생각해 볼 질문",
           "answer": "답", "wrong": "다른 보기는", "check": "스스로 점검", "next": "다음 시간", "summary": "오늘 정리",
           "todo": "그림 넣을 자리", "after": "수업 뒤 읽기", "terms": "그림 속 말", "break": "쉬는 시간", "min": "분", "resume": "다시 시작",
           "hook": {"비유": "비유", "기억": "기억", "대비": "대비", "예": "예"}},
    "en": {"goals": "Learning goals", "case": "Case", "why": "Why", "but": "But", "discuss": "Group discussion", "think": "Think about it",
           "answer": "Answer", "wrong": "Other choices", "check": "Check yourself", "next": "Next class", "summary": "Today's summary",
           "todo": "Figure to add", "after": "Read after class", "terms": "Labels", "break": "Break", "min": " min", "resume": "When we come back",
           "hook": {"비유": "Analogy", "기억": "Remember", "대비": "Contrast", "예": "Example"}},
}
PARTICLE = re.compile(r"(으로|에서|에게|까지|부터|보다|처럼|이다|이며|하고|하며|하면|한다|된다|이고|으며|은|는|이|가|을|를|의|에|와|과|도|로|만)$")


def words(t):
    """해설·원고 대조용 낱말: 두 글자 이상, 끝 토씨 하나 뗌."""
    out = set()
    for w in re.findall(r"[가-힣A-Za-z0-9α-ωΑ-Ω·]+", plain(t)):
        w = PARTICLE.sub("", w)
        if len(w) >= 2:
            out.add(w)
    return out


# ---------- 글 폭 어림(Pretendard) ----------
def cw(ch):
    o = ord(ch)
    if 0xAC00 <= o <= 0xD7A3 or 0x3130 <= o <= 0x318F or 0x4E00 <= o <= 0x9FFF:
        return 0.93
    if ch == " ":
        return 0.26
    if ch.isdigit():
        return 0.58
    if "A" <= ch <= "Z":
        return 0.66
    if "a" <= ch <= "z":
        return 0.54
    if ch in ".,:;'\"!|":
        return 0.3
    if ch in "()[]{}":
        return 0.34
    if 0x0370 <= o <= 0x03FF:
        return 0.6
    return 0.8


def plain(s):
    """화면 글 어림용: 수식은 대략 그 글자 수, 굵게 표시는 뺌."""
    s = re.sub(r"\\\((.+?)\\\)", lambda m: re.sub(r"\\[a-zA-Z]+|[{}_^]", "x", m.group(1))[: max(2, len(m.group(1)) // 2)], s)
    return s.replace("**", "")


def text_w(s, px, bold=False):
    return sum(cw(c) for c in plain(s)) * px * (1.04 if bold else 1.0)


def lines(s, px, width, bold=False):
    """띄어쓰기 단위(keep-all)로 줄을 나눠 줄 수를 어림."""
    n, cur = 1, 0.0
    for tok in plain(s).split(" "):
        tw = text_w(tok, px, bold)
        sp = text_w(" ", px)
        if cur and cur + sp + tw > width:
            n += 1
            cur = tw
        else:
            cur = cur + (sp if cur else 0) + tw
        while cur > width:  # 한 낱말이 줄보다 길면 글자로 끊김
            n += 1
            cur -= width
    return n


CODE_PX = 28  # 코드 글자 크기(px). 고정폭이라 한 줄 폭 = 글자 수 × 0.6em(한글·전각은 1em)


def code_w(s, px=CODE_PX):
    """고정폭 코드 한 줄 폭(px): 영문·숫자·기호 0.6em, 한글·전각 1em."""
    return sum((1.0 if ord(c) > 0x2E7F else 0.6) for c in s) * px


ZOOM = [1.0]  # 본문을 키워 볼 때 어림 배율 — 본문(.main) 안 글만. 머리·해설 띠는 1


def text_h(s, px, width, lh=1.45, bold=False):
    px = px * ZOOM[0]
    return lines(s, px, width, bold) * px * lh


GROW_KINDS = {"explain", "map", "compare", "table", "process", "timeline", "cause"}  # 본문을 가운데 두고 자리가 남으면 키우는 종류
GROW_STEPS = (1.3, 1.25, 1.2, 1.15, 1.1)


class _unzoomed:
    """머리·해설 띠는 키우지 않으므로 그 높이는 배율 1 로 잰다."""
    def __enter__(self):
        self.z, ZOOM[0] = ZOOM[0], 1.0

    def __exit__(self, *a):
        ZOOM[0] = self.z


TEX_WORDS = {"arg": 3, "max": 3, "min": 3, "sup": 3, "inf": 3, "lim": 3, "log": 3, "ln": 2, "exp": 3, "sin": 3, "cos": 3, "tan": 3,
             "det": 3, "qquad": 2, "quad": 1, "frac": 0, "dfrac": 0, "bar": 0, "hat": 0, "tilde": 0, "vec": 0, "mathrm": 0,
             "text": 0, "mathbf": 0, "left": 0, "right": 0, "big": 0, "Big": 0, "bigl": 0, "bigr": 0, "displaystyle": 0,
             "operatorname": 0, ",": 0.2, ";": 0.3}
TEX_EM = 0.62  # 한 칸(글자·기호 하나)의 폭, 글자 크기 배수 — 실제 덱 실측으로 맞춤


def tex_units(t):
    """한 줄 수식의 폭을 글자 칸 수로 어림한다(분수는 위·아래 중 넓은 쪽, 행렬은 가장 넓은 줄, 첨자는 0.7칸)."""
    t = str(t)

    def frac(m):
        return "F" * int(max(tex_units(m.group(1)), tex_units(m.group(2))) + 0.5)

    def mat(m):
        rows = [r.split("&") for r in re.split(r"\\\\", m.group(1))]
        return "M" * int(max(sum(tex_units(c) for c in r) + len(r) for r in rows) + 1.5)
    t = re.sub(r"\\begin\{[pbvBV]?matrix\}(.*?)\\end\{[pbvBV]?matrix\}", mat, t, flags=re.S)
    for _ in range(3):
        t = re.sub(r"\\d?frac\{([^{}]*)\}\{([^{}]*)\}", frac, t)
    t = re.sub(r"\\d?frac(\d)(\d)", "F", t)
    t = re.sub(r"[_^]\{([^{}]*)\}", lambda m: "\x01" * int(len(re.sub(r"\\[a-zA-Z]+", "x", m.group(1))) * 0.7 + 0.5), t)
    t = re.sub(r"[_^](\\[a-zA-Z]+|.)", "\x01", t)
    n = 0.0
    for m in re.finditer(r"\\([a-zA-Z]+|.)|([{}])|(\s)|(.)", t, re.S):
        if m.group(1) is not None:
            n += TEX_WORDS.get(m.group(1), 1)
        elif m.group(4) is not None:
            n += 0.7 if m.group(4) == "\x01" else 1
    return n


# ---------- 글 → HTML ----------
def esc(s):
    return html.escape(str(s), quote=True)


def rich(s):
    """\\( … \\) 는 줄 안 수식, **…** 는 굵게, ==…== 는 둘째 강조색(style.accent2). 나머지는 글 그대로."""
    out, pos = [], 0
    for m in re.finditer(r"\\\((.+?)\\\)", s):
        out.append(_bold(esc(s[pos:m.start()])))
        out.append(f'<span data-tex="{esc(m.group(1))}"></span>')
        pos = m.end()
    out.append(_bold(esc(s[pos:])))
    return "".join(out)


def _bold(t):
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    return re.sub(r"==(.+?)==", r'<em class="hi">\1</em>', t)


# ---------- 그림 ----------
def img_size(raw):
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", raw[16:24])
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        c = raw[12:16]
        if c == b"VP8 ":
            w, h = struct.unpack("<HH", raw[26:30])
            return w & 0x3FFF, h & 0x3FFF
        if c == b"VP8L":
            b = raw[21:25]
            return 1 + (((b[1] & 0x3F) << 8) | b[0]), 1 + (((b[3] & 0xF) << 10) | (b[2] << 2) | ((b[1] & 0xC0) >> 6))
        if c == b"VP8X":
            return 1 + int.from_bytes(raw[24:27], "little"), 1 + int.from_bytes(raw[27:30], "little")
    if raw[:2] == b"\xff\xd8":
        i = 2
        while i < len(raw) - 9:
            if raw[i] != 0xFF:
                i += 1
                continue
            mk = raw[i + 1]
            if mk in (0xC0, 0xC1, 0xC2):
                h, w = struct.unpack(">HH", raw[i + 5:i + 9])
                return w, h
            i += 2 + struct.unpack(">H", raw[i + 2:i + 4])[0]
    return None


def load_img(ref, base):
    """그림 경로(deck.json 기준) 또는 data: 주소 → (data 주소, (폭, 높이), 읽히는 최소 폭)."""
    if ref.startswith("data:"):
        # data 주소로 넣으면 index.json 의 「읽히는 최소 폭」을 못 찾아 작은 글자 그림이 그냥 통과한다
        raise ValueError("그림(img)은 data 주소 말고 파일 경로(media/p47-1.webp)로 — 빌더가 그림 속 글자 크기를 재고 HTML 에 담음")
    path = ref if os.path.isabs(ref) else os.path.join(base, ref)
    with open(path, "rb") as fh:
        raw = fh.read()
    ext = os.path.splitext(path)[1].lower().lstrip(".")
    mime = {"jpg": "jpeg", "jpeg": "jpeg", "png": "png", "webp": "webp", "gif": "gif"}.get(ext, "webp")
    need, boxes, meta = None, [], {}
    idx = os.path.join(os.path.dirname(path), "index.json")
    if os.path.exists(idx):  # extract_media.py 가 적은 「읽히는 최소 폭」
        try:
            data = json.load(open(idx, encoding="utf-8"))
            for es in data.get("images", {}).values():
                for e in es:
                    if os.path.basename(e.get("file", "")) == os.path.basename(path):
                        need = e.get("show_min_px") or need
                        boxes = e.get("text_boxes") or boxes
                        meta = {"page": e.get("page"), "box": e.get("box"), "source": data.get("source"),
                                "dir": os.path.dirname(ref) or "."}
        except Exception:
            pass
    return f"data:image/{mime};base64," + base64.b64encode(raw).decode(), img_size(raw), need, boxes, meta


def short_path(p):
    """지금 폴더 기준 경로(멀리 돌아가면 절대 경로)."""
    r = os.path.relpath(p)
    return p if r.count("..") > 2 else r


def cut_points(k, boxes, axis):
    """0~1 을 k 조각으로 나눌 자리. 그림 속 글자 상자를 가로지르지 않게 가까운 빈 곳(±0.1)으로 비킴."""
    pos = [0.0]
    for i in range(1, k):
        t = i / k
        best = t
        for d in sorted((j * 0.005 for j in range(-20, 21)), key=abs):
            c = t + d
            if pos[-1] + 0.05 < c < 0.95 and not any(b[axis] < c < b[axis + 2] for b in boxes):
                best = c
                break
        pos.append(best)
    return pos + [1.0]


def crop_pieces(size, need, slot_w, slot_h, boxes):
    """그림을 몇 조각으로 잘라야 조각마다 slot 안에서 글자가 읽히나 — [(x0, y0, x1, y1)] 그림 안 0~1 비율.
    글자 크기는 그대로이므로 조각의 「읽히는 최소 폭」은 need × 조각 폭 비율이다."""
    w, h = size
    cols = max(1, math.ceil(need / (slot_w * 0.95)))
    rows = max(1, math.ceil(need * h / w / (slot_h * 0.95)))
    xs, ys = cut_points(cols, boxes, 0), cut_points(rows, boxes, 1)
    return [(xs[i], ys[j], xs[i + 1], ys[j + 1]) for j in range(rows) for i in range(cols)]


# 화면 글에 남은 TeX 원문: \( \) 밖에 있으면 학생 화면에 기호가 그대로 보인다
RAW_TEX = re.compile(r"\\[A-Za-z]+(?:\{[^{}]*\})*(?:\s?[A-Za-z0-9](?![A-Za-z0-9]))?|[A-Za-z0-9]+(?:[_^](?:\{[^{}]*\}|[A-Za-z0-9]+))+")
DOLLAR_TEX = re.compile(r"\$([^$\n]{1,200})\$")
TEX_SKIP = {"say", "script", "src", "kind", "img", "label", "widths", "style", "tex", "html", "svg", "file", "refs"}


def raw_tex_fix(t):
    """줄 안 수식 표시(역슬래시 괄호) 밖에 남은 TeX 원문·$…$ 를 감싼 문장. 원문이 없으면 None.
    어디까지가 수식인지는 짐작해 그리지 않는다 — 고친 문장을 보여 주고 모델이 deck.json 을 고친다."""
    t2 = DOLLAR_TEX.sub(lambda m: "\\( " + m.group(1).strip() + " \\)", t)
    parts = re.split(r"(\\\(.+?\\\))", t2)
    out = []
    for p in parts:
        if p.startswith("\\("):
            out.append(p)
        else:
            out.append(RAW_TEX.sub(lambda m: "\\( " + m.group(0) + " \\)", p))
    fixed = "".join(out)
    return fixed if fixed != t else None


def place_pin(x, y, w, h, boxes, r=28):
    """표지 가운데(px)를 그림 속 글자 상자와 겹치지 않는 가장 가까운 곳으로 옮긴다(그림 밖으로는 안 나감).
    돌려주는 것: (x, y, 옮긴 거리 px). 비킬 곳이 120px 안에 없으면 거리는 None."""
    px = [(b[0] * w - 4, b[1] * h - 4, b[2] * w + 4, b[3] * h + 4) for b in boxes]

    def hit(cx, cy):
        return any(cx + r > a and cx - r < c and cy + r > b_ and cy - r < d for a, b_, c, d in px)
    if not hit(x, y):
        return x, y, 0
    for dist in range(8, 121, 8):
        for k in range(16):
            cx, cy = x + dist * math.cos(k * math.pi / 8), y + dist * math.sin(k * math.pi / 8)
            if r <= cx <= w - r and r <= cy <= h - r and not hit(cx, cy):
                return cx, cy, dist
    return x, y, None


FIG_MAT = 20  # 어두운 장에서 그림을 받치는 흰 액자 안쪽 여백(px)


def dark_background(css):
    """style.css 가 .slide 배경을 어둡게 칠했는지. 교재 그림은 거의 흰 바탕이라 어두운 장에 그대로 놓으면
    흰 네모가 떠 보인다 — 빌더가 액자로 받친다."""
    bg = slide_bg(css)
    if not bg:
        return False
    r, g, b = _rgb(bg)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.35


def _hex6(h):
    h = h.lstrip("#").lower()
    return "#" + ("".join(c * 2 for c in h) if len(h) == 3 else h)


def _rgb(h):
    h = _hex6(h)
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))


def _lum(h):
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in _rgb(h)]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _mix(a, b, t):
    """a 를 t 만큼, b 를 1-t 만큼 섞은 #rrggbb."""
    return "#" + "".join(f"{round((x * t + y * (1 - t)) * 255):02x}" for x, y in zip(_rgb(a), _rgb(b)))


def _prop_hex(body, prop):
    m = re.search(r"(?<![\w-])" + prop + r"\s*:\s*(#[0-9a-fA-F]{6}|#[0-9a-fA-F]{3})\b", body)
    return _hex6(m.group(1)) if m else None


def slide_bg(css):
    """style.css 가 .slide 에 칠한 배경색(#rrggbb) — 없으면 None."""
    if not isinstance(css, str):
        return None
    for body in re.findall(r"\.slide\s*\{([^}]*)\}", css):
        bg = _prop_hex(body, r"background(?:-color)?")
        if bg:
            return bg
    return None


def dark_palette(css):
    """어두운 .slide 배경인데 style.css 가 글자색 변수(--ink 등)를 그대로 두면, 빌더 기본의 짙은 회색 글자
    (.step .desc·.top b·.stat-label …)가 검은 바탕에 묻힌다. 변수를 밝은 쪽으로 돌린다.
    style.css 보다 앞에 놓아 모델이 class 로 덮은 색은 그대로 이긴다. 모델이 변수를 직접 정했으면 손대지 않는다."""
    if not dark_background(css) or re.search(r"--(ink|ink2|mute|line|sub)\s*:", css):
        return ""
    bg = slide_bg(css)
    fg = None
    for body in re.findall(r"\.slide\s*\{([^}]*)\}", css):
        fg = _prop_hex(body, "color") or fg
    if not fg or contrast(fg, bg) < 7:
        fg = "#f4f7fb"
    v = {"ink": fg, "ink2": _mix(fg, bg, 0.86), "mute": _mix(fg, bg, 0.7), "line": _mix(fg, bg, 0.24),
         "sub": _mix(fg, bg, 0.07), "paper": bg}
    return ("\n/* 어두운 장: 글자색 변수를 밝게(빌더) */\n.slide { " + " ".join(f"--{k}:{c};" for k, c in v.items())
            + f" --accs:color-mix(in srgb, var(--acc) 16%, {bg}); color:var(--ink); }}\n")


# ---------- 모양 값(style.look) ----------
# 빌더는 깨지는 것만 막고 모양은 정하지 않는다. 기본은 선 위주의 중립 모양이고, 본보기를 따를 때는 아래 값을 고른다.
# 모두 자리·크기를 바꾸지 않는 값이라 빌더가 잰 높이·넘침이 그대로 맞는다(배치를 더 바꾸려면 style.css).
LOOK_SHAPES = {
    "line": "",  # 기본: 칸을 선으로 나눔(바탕 칠 없음)
    "card": """
.sec-item { background:var(--sub); border-top:0; border-radius:var(--r); padding:32px 24px; }
.sec-item.on { background:var(--accs); border-top:0; padding-top:32px; }
.sec-num { min-width:56px; height:40px; border-radius:20px; background:var(--line); display:inline-flex; align-items:center; justify-content:center; color:inherit; }
.sec-item.on .sec-num { background:var(--acc); color:var(--on-acc); }
.stat { background:var(--sub); border-top:0; border-radius:var(--r); }
.ct-circle { border:0; background:var(--accs); color:var(--acc); }
.ct-side.b .ct-circle { background:var(--acc); color:var(--on-acc); }
.col .q { border-top:0; border-radius:var(--r) var(--r) 0 0; }
.col .item { border:0; background:var(--sub); border-radius:var(--r); }
.step { border:0; background:var(--sub); border-radius:var(--r); padding:19px 24px 21px; }
.cs-box { border:0; background:var(--sub); border-radius:var(--r); padding:22px 26px 24px; }
.cs-result { border-radius:var(--r); }
.formula, .code { border-top:0; border-radius:var(--r); }
.out { border:0; background:var(--sub); border-radius:var(--r); }
.hook { border-left:0; border-radius:var(--r); }
.todo { border-radius:var(--r); }
""",
}
LOOK_HEADS = {
    "line": "",  # 기본: 머리·꼬리 줄에 얇은 선
    "none": ".top, .foot { border:0; }\n",
    "band": ".top { left:0; right:0; top:0; height:100px; padding:40px 72px 0; border:0; background:var(--acc); color:var(--on-acc); }\n.top b { color:var(--on-acc); }\n",
}
LOOK_TITLES = {"ink": "", "accent": "h2, h1 { color:var(--acc); }\n"}
LOOK_KEYS = {"paper", "ink", "shape", "radius", "head", "title"}


def look_css(style, err):
    """style.look → 빌더 CSS 뒤에 붙일 CSS. 값이 틀리면 err(1, …) 로 알리고 그 값은 기본으로."""
    lk = (style or {}).get("look")
    if lk is None:
        return ""
    if not isinstance(lk, dict):
        err(1, None, "style.look 은 {paper, ink, shape, radius, head, title} 가운데 고른 값 묶음")
        return ""
    bad = sorted(set(lk) - LOOK_KEYS)
    if bad:
        err(1, None, f"style.look 에 모르는 값 {', '.join(bad)} — paper·ink·shape·radius·head·title 만. 그 밖의 배치는 style.css 로")
    out = []
    paper, ink = lk.get("paper"), lk.get("ink")
    for k, v in (("paper", paper), ("ink", ink)):
        if v is not None and not re.match(r"^#[0-9A-Fa-f]{6}$", str(v)):
            err(1, None, f"style.look.{k} 「{v}」 — #RRGGBB 꼴")
    paper = _hex6(paper) if paper and re.match(r"^#[0-9A-Fa-f]{6}$", str(paper)) else None
    ink = _hex6(ink) if ink and re.match(r"^#[0-9A-Fa-f]{6}$", str(ink)) else None
    if paper or ink:
        bg = paper or "#ffffff"
        fg = ink or ("#f4f7fb" if _lum(bg) < 0.18 else "#111111")
        c = contrast(fg, bg)
        if c < 7:
            err(1 if c < 4.5 else 0, None, f"style.look 글자색 {fg} 와 바탕 {bg} 대비 {c:.1f}:1 — 본문 글은 7:1 이상이어야 교실 화면에서 읽힘")
        v = {"ink": fg, "ink2": _mix(fg, bg, 0.86), "mute": _mix(fg, bg, 0.7), "line": _mix(fg, bg, 0.24), "sub": _mix(fg, bg, 0.06), "paper": bg}
        out.append(".slide { background:" + bg + "; color:" + fg + "; " + " ".join(f"--{k}:{x};" for k, x in v.items())
                   + f" --accs:color-mix(in srgb, var(--acc) {16 if _lum(bg) < 0.18 else 10}%, {bg}); }}\n")
    shape = lk.get("shape", "line")
    if shape not in LOOK_SHAPES:
        err(1, None, f"style.look.shape 「{shape}」 — line(선으로 나눔)·card(둥근 칠 상자) 가운데 하나")
        shape = "line"
    r = lk.get("radius", 20 if shape == "card" else 0)
    if not isinstance(r, (int, float)) or not 0 <= r <= 40:
        err(1, None, f"style.look.radius 「{r}」 — 0~40 사이 숫자(px)")
        r = 20
    out.append(f".slide {{ --r:{r:g}px; }}\n" + LOOK_SHAPES[shape])
    head = lk.get("head", "line")
    if head not in LOOK_HEADS:
        err(1, None, f"style.look.head 「{head}」 — line(머리·꼬리 줄에 선)·none(선 없음)·band(머리 줄을 강조색 띠로) 가운데 하나")
        head = "line"
    out.append(LOOK_HEADS[head])
    title = lk.get("title", "ink")
    if title not in LOOK_TITLES:
        err(1, None, f"style.look.title 「{title}」 — ink(글자색)·accent(강조색) 가운데 하나")
        title = "ink"
    out.append(LOOK_TITLES[title])
    return "\n/* style.look — 고른 모양 값 */\n" + "".join(out)


def fit(size, bw, bh):
    if not size:
        return bw, bh
    w, h = size
    s = min(bw / w, bh / h)
    return w * s, h * s


# ---------- 장 만들기 ----------
class Deck:
    def __init__(self, deck, base):
        self.d, self.base = deck, base
        self.L = LABELS["en" if str(deck.get("lang", "ko")).lower().startswith("en") else "ko"]
        self.problems = []  # (코드, 장 번호, 글)
        self.todo_found, self.todo_bare = [], []  # 그림 자리: 찾은 주소가 있는 것(장, 주소, 라이선스) / 이름만 있는 것(장)
        self.fits = []  # 이 장에서 잰 (어림 높이, 자리) — grow 가 키울 배율을 고를 때
        self.verb = deck.get("verbosity", "standard")
        self.sections = None  # 앞 section 장의 목차 — 뒤 section 장은 current 만 적어도 됨
        self.cur = None  # 지금 찍는 장(그림 대안 계산용)
        self.look = look_css(deck.get("style", {}), self.err)  # style.look 고른 모양 값 → CSS
        self.mat = FIG_MAT if dark_background(self.look + str(deck.get("style", {}).get("css", "") or "")) else 0  # 어두운 장이면 그림에 흰 액자
        self.hx = css_head_extra(deck.get("style", {}).get("css", ""))  # style.css 가 머리에 더한 세로 높이
        self.used_imgs = {}  # 쓴 그림 파일(절대 경로) → 장 번호 — 교재 쪽 범위의 그림을 빠뜨렸는지 대조
        self.ko = self.L is LABELS["ko"]

    def err(self, code, n, msg):
        if (code, n, msg) not in self.problems:  # 그림 칸을 두 번 재 볼 때(그림 속 말 자리) 같은 알림이 겹치지 않게
            self.problems.append((code, n, msg))

    def header(self, s):
        with _unzoomed():
            return self._header(s)

    def _header(self, s):
        kick = f'<div class="kicker">{rich(s["kicker"])}</div>' if s.get("kicker") else ""
        title = s.get("title", "")
        h = (34 + 8 if kick else 0) + text_h(title, 54, CW, 1.2, True) + self.hx["head"]
        if lines(title, 54, CW, True) > 2:
            self.err(2, self.n, f"제목이 3줄 넘음 — 어떻게: 같은 뜻의 짧은 명사구로")
        out = f'<div class="head">{kick}<h2>{rich(title)}</h2></div>'
        lead = s.get("lead", "")
        if lead:
            lh = text_h(lead, 36, CW, 1.45, True)
            if lines(lead, 36, CW, True) > 2:
                self.err(2, self.n, "결론 줄(lead)이 2줄 넘음 — 어떻게: 한 문장, 56자 안팎으로")
            out += f'<p class="lead">{rich(lead)}</p>'
            h += 22 + lh + self.hx["lead"]
        wy = s.get("why_box")
        if wy:
            q, a = str(wy.get("q", "")).strip(), str(wy.get("a", "")).strip()
            out += f'<div class="why"><b>{self.L["why"]}</b><div><p class="wq">{rich(q)}</p><p class="wa">{rich(a)}</p></div></div>'
            h += 22 + 24 + text_h(q, 30, CW - 110, 1.45, True) + 6 + text_h(a, 30, CW - 110, 1.45)
        hk = s.get("hook")
        if hk:
            t, txt, lim = hk.get("type", ""), hk.get("text", ""), hk.get("limit", "")
            if t not in HOOK_TYPES:
                self.err(1, self.n, f"hook.type 「{t}」 — {'·'.join(sorted(HOOK_TYPES))} 중 하나")
            body = rich(txt) + (f'<span class="lim">{self.L["but"]} {rich(lim)}</span>' if lim else "")
            out += f'<div class="hook"><b>{esc(self.L["hook"].get(t, t))}</b><span>{body}</span></div>'
            h += 20 + text_h(txt + (" 다만 " + lim if lim else ""), 30, CW - 150, 1.45) + 28
        return out, TOP + h + GAP_MAIN

    def header_h(self, s):
        """header 와 같은 높이를 알림 없이 잼."""
        k = len(self.problems)
        out = self.header(s)
        del self.problems[k:]
        return out

    def notes_band(self, notes, width=CW, px=30):
        if not notes:
            return "", 0
        with _unzoomed():
            return self._notes_band(notes, width, px)

    def _notes_band(self, notes, width, px):
        h = 18 + sum(text_h(t, px, width - 34) + 8 for t in notes)
        items = "".join(f"<li>{rich(t)}</li>" for t in notes)
        return f'<ul class="notes">{items}</ul>', h

    def need_body(self, s, kind):
        """깨지는 것만 잰다. 원고 길이·「왜」 낱말·해설 개수 같은 개수 맞추기는 하지 않는다(틀을 찾아 칸을 채우게 함)."""
        if kind not in BODY_KINDS:
            return
        if not str(s.get("lead", "")).strip():
            self.err(0, self.n, f"{kind} 장에 결론 줄(lead)이 없음 — 이 장에서 학생이 가져갈 한 문장")
        wy = s.get("why_box")
        if wy is not None and not (str((wy or {}).get("q", "")).strip() and str((wy or {}).get("a", "")).strip()):
            self.err(1, self.n, "why_box 는 q(물음)와 a(답) 둘 다 — 쓸 말이 없으면 why_box 를 뺌")
        notes = s.get("notes", [])
        norm = lambda x: re.sub(r"[\s·,.\-–~:;()「」'\"]+", "", str(x))
        shown = [norm(x) for x in list(s.get("paras", [])) + [s.get("lead", "")] if len(norm(x)) >= 12]
        dup = [t for t in notes if len(norm(t)) >= 12 and any(norm(t) in p or p in norm(t) for p in shown)]
        if dup:
            self.err(0, self.n, f"해설 줄 「{str(dup[0])[:30]}…」이 같은 장의 결론 줄·문단을 되풀이함 — 한 화면에 같은 글이 두 번 보임")
        for t in notes:
            if len(t) > 90:
                self.err(2, self.n, f"해설 하나가 {len(t)}자 — 90자 안으로 나누기")

    def tex_check(self, s):
        """학생 화면 글(표 칸·결론 줄·해설 …)에 TeX 원문이 남았으면 꼴 오류 — 고친 문장을 같이 준다."""
        found, doubled = [], []

        def walk(v, k=None):
            if k in TEX_SKIP:
                return
            if isinstance(v, str):
                if re.search(r"\\\\[()]", v):
                    doubled.append(v)
                    return
                fixed = raw_tex_fix(v)
                if fixed:
                    found.append((v, fixed))
            elif isinstance(v, dict):
                for kk, vv in v.items():
                    walk(vv, kk)
            elif isinstance(v, list):
                for x in v:
                    if k == "symbols" and isinstance(x, list) and x:  # [기호 tex, 뜻] — 기호 칸은 원래 tex
                        walk(x[1:], k)
                    else:
                        walk(x, k)
        walk(s)
        for raw in doubled[:2]:
            self.err(1, self.n, f"줄 안 수식 표시에 역슬래시가 겹침 「{raw[:50]}」 — 수식이 깨져 원문이 빨갛게 보임. "
                                "불러온 글 안에서 여는 표시는 역슬래시 하나와 괄호(파이썬으로 쓰면 raw 문자열이나 json.dump 에 그대로 맡김)")
        for raw, fixed in found[:4]:
            self.err(1, self.n, f"화면 글에 수식 원문 「{raw[:50]}」 — 학생 화면에 기호가 글자 그대로 보임. "
                                f"「{fixed[:80]}」처럼 줄 안 수식으로 감쌈(deck.json 안에서는 역슬래시 두 번)")

    def tex_width(self, tex, px, width, where):
        w = tex_units(tex) * TEX_EM * px
        if w > width:
            self.err(2, self.n, f"{where}: 식이 칸보다 넓음(어림 {round(w)}px, 칸 {round(width)}px) — 오른쪽이 잘려 안 보임. "
                                "등호 앞뒤로 줄을 나누거나(derive 한 줄씩) 두 식은 두 장·두 줄로")

    def underfill(self, used_bottom, exempt=False):
        if exempt:
            return
        empty = (BOTTOM - used_bottom) / (BOTTOM - TOP)
        if empty > EMPTY_MAX:
            self.err(0, self.n, f"아래가 {round(empty * 100)}% 빔 — 이 장에서 할 말이 그만큼이면 그대로 둬요. 채우려고 문장을 지어 넣지 않음(보여 줄 그림·표가 있을 때만 넣음)")

    def overflow(self, need_h, avail, what):
        self.fits.append((need_h, avail))
        if need_h > avail + 4:
            self.err(2, self.n, f"{what}이 넘침(어림 {round(need_h)}px > 자리 {round(avail)}px) — 어떻게: 글자를 줄이지 말고 장을 둘로 나누거나 항목을 줄임")

    # --- 종류별 본문 ---
    def build(self, s, n, total):
        self.n, self.cur = n, s
        kind = s.get("kind")
        if kind not in ALL_KINDS:
            self.err(1, n, f"kind 「{kind}」 없음 — {', '.join(sorted(ALL_KINDS))} 중 하나")
            return ""
        if not str(s.get("say", "")).strip():
            self.err(0, n, "발표자 노트(say) 없음 — 시간(「12–16분」)·교재 쪽·발문")
        self.need_body(s, kind)
        self.tex_check(s)
        self.fits = []
        body = getattr(self, "k_" + kind)(s)
        # 그림 칸이 없는 종류에 figure 를 달면 조용히 사라지고 빈 장이 된다
        if isinstance(s.get("figure"), dict) and s["figure"] and "<figure" not in body:
            self.err(1, n, f"「{kind}」 장은 figure 를 그리지 않아 그림(자리)이 화면에서 사라짐 — 그림을 보일 장이면 그림 칸이 있는 종류(explain 등)로 바꾸고 단계는 글머리로, 아니면 figure 를 뺌")
        if kind in GROW_KINDS and not s.get("figure"):
            body = self.grow(s, kind, body)
        # 읽기용 장(after): 수업 시간은 안 쓰고 학생이 수업 뒤 넘겨 봄 — 머리 줄에 표시만, 본문 자리는 그대로
        unit = esc(self.d.get("unit", "")) + (f' · <b>{esc(self.L["after"])}</b>' if s.get("after") else "")
        top = f'<div class="top"><span><b>{esc(self.d.get("course", ""))}</b></span><span>{unit}</span></div>'
        src = self.d.get("source", "")  # 쪽·절(src)은 발표자 노트로만 — 학생 화면엔 교재 이름만
        foot = f'<div class="foot"><span>{esc(src)}</span><span>{n:02d} / {total:02d}</span></div>'
        say = (("자료: " + s["src"] + "\n") if s.get("src") else "") + s.get("say", "") + (("\n원고: " + s["script"]) if s.get("script") else "")
        refs = [r for r in (s.get("refs") or []) if isinstance(r, dict)]
        if refs:  # 교과서 밖에서 가져온 숫자·사실의 출처 — 교수가 발표자 노트에서 확인
            say += "\n출처: " + " / ".join(f"{r.get('what', '')} {r.get('url', '')}".strip() for r in refs)
        notes = f'<aside class="slide-notes">{esc(say)}</aside>'
        title = s.get("title") or s.get("q") or s.get("text") or self.d.get("unit", "")
        after = ' data-after="1"' if s.get("after") else ""
        return (f'<section class="slide k-{kind}"{after} data-title="{esc(re.sub(r"[*]", "", title))}" style="width:1920px;height:1080px">'
                f"{top}<div class=\"body\">{body}</div>{foot}{notes}</section>")

    def grow(self, s, kind, body):
        """본문(머리와 해설 띠 사이)을 .main 으로 감싸 가운데 두고, 자리가 남으면 zoom 으로 키운다(아래 절반이 비지 않게).
        키운 크기로 종류 함수를 다시 돌려 어림 높이 × 배율이 자리 안일 때만 — 칸 안 여백도 같이 커지므로 배율을 한 번 더 곱해 넉넉히 잰다.
        글자를 줄이지는 않는다(배율 1 아래 없음)."""
        head, nb = self.header_h(s)[0], self.notes_band(s.get("notes", []))[0]
        if not (body.startswith(head) and body.endswith(nb)):
            return body
        main = body[len(head):len(body) - len(nb)] if nb else body[len(head):]
        z = 1.0
        full = not self.fits or any(c == 2 and n == self.n for c, n, _ in self.problems)  # 넘친 장은 키우지 않고 가운데만
        for t in () if full else GROW_STEPS:
            k, ZOOM[0], self.fits = len(self.problems), t, []
            try:
                getattr(self, "k_" + kind)(s)
            finally:
                ZOOM[0] = 1.0
                del self.problems[k:]
            if self.fits and all(need * t <= avail for need, avail in self.fits):
                z = t
                break
        if z > 1:  # 키워서 채웠으면 「아래가 빔」 알림은 맞지 않음
            self.problems = [p for p in self.problems if not (p[1] == self.n and p[0] == 0 and p[2].startswith("아래가"))]
        style = f' style="zoom:{z:g};width:{round(CW / z)}px"' if z > 1 else ""
        return head + f'<div class="main"{style}>{main}</div>' + nb

    def k_cover(self, s):
        goals = s.get("goals", [])
        if not 2 <= len(goals) <= 3:
            self.err(1, self.n, "표지 학습목표(goals) 2~3개 — 「수업 끝에 ~을 설명할 수 있다」")
        g = "".join(f"<li>{rich(x)}</li>" for x in goals)
        sub = f'<p class="sub">{rich(s["subtitle"])}</p>' if s.get("subtitle") else ""
        return (f'<div class="cover"><div class="kicker">{rich(s.get("kicker", self.d.get("course", "")))}</div>'
                f'<h1>{rich(s.get("title", ""))}</h1>{sub}<div class="goals"><div class="label">{self.L["goals"]}</div><ol>{g}</ol></div></div>')

    def k_explain(self, s):
        head, y = self.header(s)
        paras = s.get("paras", [])
        if not paras and not s.get("figure"):
            self.err(1, self.n, "explain 장에 설명 문단(paras) 없음 — 2~4문장")
        fig = s.get("figure")
        if fig:  # 2단: 왼쪽 그림, 오른쪽 설명+해설
            ph = sum(text_h(p, 32, RIGHT_W) + 16 for p in paras)
            nb, nh = self.notes_band(s.get("notes", []), RIGHT_W, 28)
            fh, fw, figure = self.figure_box(fig, LEFT_W, BOTTOM - y, side=True)
            tl, th = self.side_terms
            if th and ph + nh + (20 if nb else 0) + th > BOTTOM - y:  # 오른쪽 칸에 자리가 없으면 그림 아래로
                fh, fw, figure = self.figure_box(fig, LEFT_W, BOTTOM - y)
                tl, th = "", 0
            self.overflow(ph + nh + (20 if nb else 0) + th, BOTTOM - y, "오른쪽 설명·그림 속 말")
            self.underfill(y + max(fh, ph + nh + th))
            pp = "".join(f"<p>{rich(p)}</p>" for p in paras)
            return head + f'<div class="split" style="top:{round(y - TOP)}px">{figure}<div class="side"><div class="paras">{pp}</div>{nb}{tl}</div></div>'
        nb, nh = self.notes_band(s.get("notes", []))
        ph = sum(text_h(p, 36, CW) + 18 for p in paras)
        avail = BOTTOM - nh - GAP_MAIN - y
        self.overflow(ph, avail, "설명 문단")
        self.underfill(BOTTOM - (avail - ph))
        pp = "".join(f"<p>{rich(p)}</p>" for p in paras)
        return head + f'<div class="paras wide">{pp}</div>' + nb

    def k_map(self, s):
        head, y = self.header(s)
        br = s.get("branches", [])
        if not 2 <= len(br) <= 4:
            self.err(1, self.n, "분류 지도(branches) 2~4갈래 — 갈래마다 기준 질문(q)과 항목(items) 2~3개")
        nb, nh = self.notes_band(s.get("notes", []))
        n = max(1, len(br))
        colw = (CW - 32 * (n - 1)) / n
        root = s.get("root", "")
        rh = 84 if root else 0
        colh = 0
        cols = []
        for b in br:
            items = b.get("items", [])
            if not 1 <= len(items) <= 3:
                self.err(1, self.n, f"갈래 「{b.get('q', '')}」 항목 {len(items)}개 — 1~3개")
            h = text_h(b.get("q", ""), 32, colw - 40, 1.3, True) + 32
            it = ""
            for x in items:
                h += 16 + text_h(x.get("name", ""), 32, colw - 40, 1.3, True) + (text_h(x.get("ex", ""), 26, colw - 40, 1.35) if x.get("ex") else 0) + 28
                ex = f'<div class="ex">{rich(x["ex"])}</div>' if x.get("ex") else ""
                it += f'<div class="item"><div class="name">{rich(x.get("name", ""))}</div>{ex}</div>'
            colh = max(colh, h)
            cols.append(f'<div class="col"><div class="q">{rich(b.get("q", ""))}</div>{it}</div>')
        avail = BOTTOM - nh - GAP_MAIN - y
        self.overflow(rh + colh, avail, "분류 지도")
        self.underfill(BOTTOM - (avail - rh - colh))
        rt = f'<div class="root">{rich(root)}</div>' if root else ""
        return head + f'<div class="map">{rt}<div class="cols" style="grid-template-columns:repeat({n},1fr)">{"".join(cols)}</div></div>' + nb

    def k_compare(self, s):
        rows = s.get("rows", [])
        if not 2 <= len(rows) <= 5:
            self.err(1, self.n, "비교(rows) 2~5줄 — 줄마다 [견줄 점, 왼쪽, 오른쪽]")
        tbl = {"head": ["", s.get("a", ""), s.get("b", "")], "rows": rows, "widths": [0.24, 0.38, 0.38]}
        return self._table(s, tbl, "compare")

    def k_table(self, s):
        rows = s.get("rows", [])
        # 7~10줄 표(시산표·분개장처럼 나누면 합계가 떨어지는 표)는 촘촘한 줄(28px)로 — 6줄 한도에 막혀 custom 표로 빠지자 넘침을 못 재
        # 합계 줄이 꼬리 줄 밑으로 잘리지 않게
        if not 2 <= len(rows) <= 10:
            self.err(1, self.n, "표(rows) 2~10줄 — 넘으면 장을 나눔")
        return self._table(s, {"head": s.get("head", []), "rows": rows, "widths": s.get("widths")}, "table dense" if len(rows) > 6 else "table")

    def _table(self, s, t, cls):
        head, y = self.header(s)
        nb, nh = self.notes_band(s.get("notes", []))
        ncol = max(len(t["head"]), max((len(r) for r in t["rows"]), default=1))
        widths = t.get("widths") or ([0.28] + [0.72 / (ncol - 1)] * (ncol - 1) if ncol > 1 else [1.0])
        fs, lh_, pad = (28, 1.3, 20) if "dense" in cls else (32, 1.35, 34)
        tw = CW - 16 if "compare" in cls else CW  # compare 는 두 칸 판 사이 띄움(16px 둘, 표 폭 +32)
        def row_h(cells, bold=False):
            return max(text_h(str(c), fs, tw * widths[min(i, len(widths) - 1)] - 36, lh_, bold or i == 0) for i, c in enumerate(cells)) + pad
        th = (row_h(t["head"], True) if any(t["head"]) else 0) + sum(row_h(r) for r in t["rows"])
        avail = BOTTOM - nh - GAP_MAIN - y
        if "dense" in cls and nh and th > avail and th <= BOTTOM - y:
            self.err(2, self.n, f"긴 표({len(t['rows'])}줄)와 해설 띠가 함께 안 들어감(표 {round(th)}px, 해설 띠를 빼면 자리 {round(BOTTOM - y)}px) — 이 장은 notes 를 비우고 해설은 원고(script)로")
        else:
            self.overflow(th, avail, "표")
        self.underfill(BOTTOM - (avail - th))
        cg = "".join(f'<col style="width:{round(w * 100, 2)}%">' for w in widths)
        isnum = lambda i, c: i > 0 and re.fullmatch(r"[−\-+]?[\d][\d,]*(?:\.\d+)?\s*(?:%|원|명|개|점)?", str(c).strip())
        numcol = {i for i in range(ncol) if t["rows"] and all(i < len(r) and isnum(i, r[i]) for r in t["rows"])}
        hd = "<tr>" + "".join(('<th class="num">' if i in numcol else "<th>") + rich(str(c)) + "</th>" for i, c in enumerate(t["head"])) + "</tr>" if any(t["head"]) else ""
        # 금액·수치 칸은 오른쪽 맞춤(자릿수가 세로로 맞아야 합계를 눈으로 따라감)
        def td(i, c):
            return ('<td class="num">' if isnum(i, c) else "<td>") + rich(str(c)) + "</td>"
        bd = "".join("<tr>" + "".join(td(i, c) for i, c in enumerate(r)) + "</tr>" for r in t["rows"])
        return head + f'<table class="{cls}"><colgroup>{cg}</colgroup>{hd}{bd}</table>' + nb

    def k_process(self, s):
        head, y = self.header(s)
        st = s.get("steps", [])
        if not 2 <= len(st) <= 5:
            self.err(1, self.n, "단계(steps) 2~5개")
        nb, nh = self.notes_band(s.get("notes", []))
        n = max(1, len(st))
        colw = (CW - 56 * (n - 1)) / n  # 칸 사이 56px 에 화살표
        sh = max((64 + 16 + text_h(x.get("title", ""), 32, colw - 48, 1.3, True) + 10 + text_h(x.get("desc", ""), 28, colw - 48, 1.4) + 40 for x in st), default=0)
        avail = BOTTOM - nh - GAP_MAIN - y
        self.overflow(sh, avail, "단계")
        self.underfill(BOTTOM - (avail - sh))
        cells = "".join(f'<div class="step"><div class="num">{i}</div><div class="name">{rich(x.get("title", ""))}</div><div class="desc">{rich(x.get("desc", ""))}</div></div>' for i, x in enumerate(st, 1))
        return head + f'<div class="steps" style="grid-template-columns:repeat({n},1fr)">{cells}</div>' + nb

    def k_formula(self, s):
        head, y = self.header(s)
        sy = s.get("symbols", [])
        if not s.get("tex"):
            self.err(1, self.n, "식(tex) 없음")
        if len(sy) < 2:
            self.err(1, self.n, "기호 풀이(symbols) 2개 이상 — 식에 나온 기호마다 [기호, 뜻]")
        nb, nh = self.notes_band(s.get("notes", []))
        # 기호 풀이 칸에 행렬이 있으면 한 줄(70px)보다 높다(해설이 꼬리 줄에 걸리지 않게)
        def sym_h(pair):
            t = " ".join(str(x) for x in pair)
            mr = max([m.count("\\\\") + 1 for m in re.findall(r"\\begin\{[pbvBV]?matrix\}(.*?)\\end", t, re.S)] or [1])
            return 70 if mr <= 1 else 40 + mr * 46
        rows = [max(sym_h(p) for p in sy[k:k + 2]) for k in range(0, len(sy), 2)]
        mr = max([m.count("\\\\") + 1 for m in re.findall(r"\\begin\{[pbvBV]?matrix\}(.*?)\\end", str(s.get("tex", "")), re.S)] or [1])
        fh = max(270, 170 + mr * 90) + 24 + sum(rows) + (text_h(s["example"], 32, CW - 60) + 30 if s.get("example") else 0)
        avail = BOTTOM - nh - GAP_MAIN - y
        self.overflow(fh, avail, "식과 기호 풀이")
        self.tex_width(s.get("tex", ""), 60, CW - 60, "식")
        self.underfill(BOTTOM - (avail - fh))
        sym = "".join(f'<div class="sym"><span data-tex="{esc(a)}"></span><span>{rich(b)}</span></div>' for a, b in sy)
        ex = f'<p class="example">{rich(s["example"])}</p>' if s.get("example") else ""
        return head + f'<div class="formula"><div data-tex="{esc(s.get("tex", ""))}"></div></div><div class="syms">{sym}</div>{ex}' + nb

    def k_derive(self, s):
        """증명·유도를 한 줄씩: 왼쪽 식, 오른쪽 그 줄의 근거. 증명을 「단계 | 논증」 표 칸에 넣으면 여러 장이 같은 표가 되고
        식이 표 글자 크기로 작아진다."""
        head, y = self.header(s)
        st = s.get("steps", [])
        if not 2 <= len(st) <= 7:
            self.err(1, self.n, "유도(steps) 2~7줄 — 줄마다 {tex: 식, why: 그 줄로 넘어온 근거}. 넘으면 장을 나눔")
        for i, x in enumerate(st, 1):
            if not str(x.get("tex", "")).strip():
                self.err(1, self.n, f"유도 {i}줄에 식(tex) 없음")
            if not str(x.get("why", "")).strip() and i > 1:
                self.err(0, self.n, f"유도 {i}줄에 근거(why) 없음 — 「(쓴 법칙)」 「(n)줄을 (변수)로 미분」처럼 앞 줄에서 넘어온 까닭")
        nb, nh = self.notes_band(s.get("notes", []))
        def row_h(x):
            t = str(x.get("tex", ""))
            mr = max([m.count("\\\\") + 1 for m in re.findall(r"\\begin\{[pbvBV]?matrix\}(.*?)\\end", t, re.S)] or [1])
            tall = 1.6 if re.search(r"\\(frac|sum|int|prod)", t) else 1.0
            return max(56 * tall + (mr - 1) * 50, text_h(str(x.get("why", "")), 28, DERIVE_WHY_W, 1.4)) + 28
        dh = 28 + sum(row_h(x) for x in st)
        avail = BOTTOM - nh - GAP_MAIN - y
        self.overflow(dh, avail, "유도")
        for i, x in enumerate(st, 1):
            self.tex_width(x.get("tex", ""), 40, DERIVE_TEX_W, f"유도 {i}줄")
        self.underfill(BOTTOM - (avail - dh))
        rows = "".join(f'<div class="dl"><span class="dn">{i}</span><div class="dt" data-tex="{esc(x.get("tex", ""))}"></div>'
                       f'<div class="dw">{rich(x.get("why", ""))}</div></div>' for i, x in enumerate(st, 1))
        return head + f'<div class="derive">{rows}</div>' + nb

    def k_pair(self, s):
        """교재 원본 그림(왼쪽)과 줄여 그린 도식(오른쪽, 장 안 SVG)을 나란히 — 원본은 실물, 도식은 볼 뼈대."""
        head, y = self.header(s)
        svg = s.get("svg", "").strip()
        if not svg.startswith("<svg") or "viewBox" not in svg:
            self.err(1, self.n, "pair 장 svg 는 viewBox 가 있는 <svg>…</svg> — 원본 그림에서 볼 뼈대만 화면 글자(24px 이상)로 다시 그림")
        if re.search(r"<(script|foreignObject|image)\b", svg):
            self.err(1, self.n, "pair 장 svg 안에 script·foreignObject·image 는 못 씀")
        nb, nh = self.notes_band(s.get("notes", []))
        avail = BOTTOM - nh - GAP_MAIN - y - 34
        pw = (CW - 60) / 2
        fh, fw, figure = self.figure_box(s.get("img", ""), round(pw), avail, None, None, terms=s.get("terms"), need_read=False)
        m = re.search(r'viewBox="\s*[-\d.]+\s+[-\d.]+\s+([\d.]+)\s+([\d.]+)', svg)
        vw, vh = (float(m.group(1)), float(m.group(2))) if m else (pw, avail)
        sw, sh = fit((vw, vh), pw, avail)
        if m and sw / vw * 24 < 22:
            self.err(2, self.n, f"도식 글자가 작아짐(viewBox 폭 {round(vw)} 이 칸 {round(pw)}px 로 줄어듦) — viewBox 를 칸 크기에 맞춰 그림")
        opening = re.match(r"<svg\b[^>]*>", svg)
        if opening:  # 여는 태그의 width·height 만 갈아 끼움(안쪽 rect 의 크기는 건드리지 않음)
            tag = re.sub(r'\s(width|height)="[^"]*"', "", opening.group(0))
            svg2 = tag.replace("<svg", f'<svg width="{round(sw)}" height="{round(sh)}"', 1) + svg[opening.end():]
        else:
            svg2 = svg
        self.underfill(y + 34 + max(fh, sh) + GAP_MAIN + nh)
        l1, l2 = s.get("labels", ["교재 그림", "뼈대만 다시 그림"])[:2] if s.get("labels") else ("교재 그림", "뼈대만 다시 그림")
        return head + (f'<div class="pair"><div class="pane"><div class="tag">{esc(l1)}</div>{figure}</div>'
                       f'<div class="pane"><div class="tag">{esc(l2)}</div>{svg2}</div></div>') + nb

    def k_figure(self, s):
        head, y = self.header(s)
        marks = s.get("marks", [])
        if not marks:
            self.err(1, self.n, "figure 장에 짚을 곳(marks) 없음 — 그림에서 볼 곳 1~4개를 번호로 짚음(그냥 붙이기만 하면 학생은 어디를 볼지 모름)")
        if len(marks) > 4:
            self.err(1, self.n, "짚을 곳(marks) 4개까지 — 넘으면 그림을 잘라 두 장으로")
        legend = "".join(f'<li><span class="mk">{i}</span>{rich(m.get("text", ""))}</li>' for i, m in enumerate(marks, 1))
        wide = self.wide_slot(s, y, s.get("img", ""), s.get("caption"))
        if wide:  # 2단(1060px)에서는 그림 속 글자가 안 읽히지만 본문 폭에서는 읽힘 — 그림을 위에 넓게, 짚기는 아래 두 칸
            bw, bh, lgh = wide
            fh, fw, figure = self.figure_box(s.get("img", ""), bw, bh, marks, s.get("caption"), terms=s.get("terms"))
            nb, nh = self.notes_band(s.get("notes", []))
            self.underfill(y + fh + 24 + lgh + nh + GAP_MAIN)
            return head + f'<div class="fig-wide">{figure}<ol class="legend legend-wide">{legend}</ol></div>' + nb
        lh = sum(text_h(m.get("text", ""), 30, RIGHT_W - 70) + 14 for m in marks)
        nb, nh = self.notes_band(s.get("notes", []), RIGHT_W, 28)
        fh, fw, figure = self.figure_box(s.get("img", ""), LEFT_W, BOTTOM - y, marks, s.get("caption"), alt_wide=False, terms=s.get("terms"), side=True)
        tl, th = self.side_terms
        if th and lh + nh + 24 + th > BOTTOM - y:  # 오른쪽 칸에 자리가 없으면 그림 아래로
            fh, fw, figure = self.figure_box(s.get("img", ""), LEFT_W, BOTTOM - y, marks, s.get("caption"), alt_wide=False, terms=s.get("terms"))
            tl, th = "", 0
        self.overflow(lh + nh + 24 + th, BOTTOM - y, "오른쪽 짚기·해설·그림 속 말")
        self.underfill(y + max(fh, lh + nh + 24 + th))
        return head + f'<div class="split" style="top:{round(y - TOP)}px">{figure}<div class="side"><ol class="legend">{legend}</ol>{nb}{tl}</div></div>'

    def wide_slot(self, s, y, fig, caption, marks=None):
        """figure 장의 넓은 배치(그림 위 본문 폭, 짚기 아래 두 칸)에서 그림이 읽히면 (칸 폭, 칸 높이, 짚기 높이), 아니면 None.
        2단에서 이미 읽히는 그림이면 None(2단이 기본)."""
        terms = s.get("terms")
        if isinstance(fig, dict):
            caption = fig.get("caption", caption)
            terms = fig.get("terms", terms)
            fig = fig.get("img", "")
        try:
            _, size, need, _, _ = load_img(fig, self.base)
        except Exception:
            return None
        if not need or not size:
            return None
        tt = " · ".join(f"{t[0]} {t[1]}" for t in terms if isinstance(t, list) and len(t) == 2) if self.ko and isinstance(terms, list) else ""
        caph = (40 if caption else 0) + (text_h(tt, 26, CW - 150, 1.4) + 14 if tt else 0)
        if fit(size, LEFT_W, BOTTOM - y - caph)[0] + 1 >= need:
            return None
        ms = s.get("marks", []) if marks is None else marks
        lgh = sum(max(text_h(m.get("text", ""), 30, CW / 2 - 70) + 14 for m in ms[i:i + 2]) for i in range(0, len(ms), 2))
        nh = self.notes_band(s.get("notes", []))[1]
        bh = BOTTOM - y - 24 - lgh - nh - GAP_MAIN
        if fit(size, CW, bh - caph)[0] + 1 >= need:
            return CW, bh, lgh
        return None

    def terms_line(self, terms, fig, bw):
        """그림 속 외국어 이름표를 한글과 짝지은 줄. 교재 그림 이름표는 그림 픽셀이라 덮어 쓰지 못하므로 그림 바로 아래에 둔다.
        모델 재량에 맡기면 어떤 판은 한글로 옮기고 어떤 판은 영어 그대로 냈다 — 그림마다 칸을 비우지 못하게 한다."""
        if not self.ko:
            return "", 0
        if terms is None:
            self.err(1, self.n, f"그림 「{os.path.basename(str(fig))}」에 terms 없음 — 그림을 열어 이름표·축 글자를 [[\"영어\", \"한글\"], …]로 "
                                "(학생이 영어 이름표를 우리말 용어와 잇게 그림 아래에 찍힘). 글자 없는 사진·이미 한글인 그림이면 terms: []")
            return "", 0
        if not isinstance(terms, list) or any(not (isinstance(t, list) and len(t) == 2) for t in terms):
            self.err(1, self.n, "terms 는 [[\"영어 이름표\", \"한글 용어\"], …] 꼴")
            return "", 0
        bad = [t[0] for t in terms if not re.search(r"[가-힣]", str(t[1]))]
        if bad:
            self.err(1, self.n, f"terms 「{str(bad[0])[:20]}」의 둘째 칸에 한글 용어가 없음 — 교재·국내 교과서가 쓰는 우리말 용어로")
        if not terms:
            return "", 0
        txt = " · ".join(f"{t[0]} {t[1]}" for t in terms)
        h = text_h(txt, 26, bw - 150, 1.4) + 14
        items = " · ".join(f'<span class="te">{esc(str(t[0]))}</span> {esc(str(t[1]))}' for t in terms)
        return f'<p class="terms"><b>{self.L["terms"]}</b>{items}</p>', h

    def figure_box(self, fig, bw, bh, marks=None, caption=None, alt_wide=None, terms=None, side=False, need_read=True):
        """alt_wide: 그림이 안 읽힐 때 「figure 장으로 바꾸면 넓게 들어감」을 알릴지(None 이면 재 봄, False 면 안 알림 — figure 장 자신)."""
        # side: 2단 배치 — 「그림 속 말」 줄을 그림 아래가 아니라 오른쪽 칸에 둔다(self.side_terms 로 돌려줌). 그림 아래에 두면
        # 용어가 많은 그림이 칸 높이를 빼앗겨 왼쪽 칸 4분의 1 크기로 줄고 오른쪽 칸은 비었다.
        self.side_terms = ("", 0)
        if isinstance(fig, dict):
            caption = fig.get("caption", caption)
            terms = fig.get("terms", terms)
            if fig.get("svg") and not fig.get("img"):
                return self.svg_box(fig["svg"], bw, bh, caption)
            if fig.get("todo") and not fig.get("img"):
                return self.todo_box(str(fig["todo"]), bw, bh, caption, fig.get("src"), fig.get("license"))
            fig = fig.get("img", "")
        if not fig:
            self.err(1, self.n, "그림(img) 경로 없음")
            return 0, 0, ""
        try:
            data, size, need, boxes, meta = load_img(fig, self.base)
        except Exception as e:
            self.err(1, self.n, f"그림 「{fig[:40]}」를 못 읽음({e})")
            return 0, 0, ""
        self.used_imgs.setdefault(os.path.normpath(fig if os.path.isabs(fig) else os.path.join(self.base, fig)), self.n)
        tl, th = self.terms_line(terms, fig, RIGHT_W + 150 if side else bw)
        if side:
            self.side_terms, tl, th = (tl, th), "", 0
        caph = (40 if caption else 0) + th
        pad = self.mat  # 어두운 장: 흰 액자 여백만큼 그림을 줄여 자리를 잰다
        w, h = fit(size, bw - 2 * pad, bh - caph - 2 * pad)
        if need and w + 1 < need and need_read:  # pair 장의 원본은 옆 도식이 읽히게 하므로 원본 글자 크기를 따지지 않음
            self.unreadable(fig, size, need, w, bw - 2 * pad, bh - caph - 2 * pad, boxes, meta, alt_wide)
        pins = ""
        for i, m in enumerate(marks or [], 1):
            # 표지가 그림 속 글자(이름표·눈금)를 가리면 학생이 그 글자를 못 읽는다 — 가까운 빈 곳으로 비켜 놓음
            cx, cy, moved = place_pin(m.get("x", 0.5) * w, m.get("y", 0.5) * h, w, h, boxes)
            if moved is None:
                self.err(2, self.n, f"짚을 곳 {i} 「{m.get('text', '')[:16]}」 표지가 그림 속 글자를 가리고 120px 안에 비킬 곳이 없음 — x·y 를 그 대상 옆 빈 곳으로")
            pins += f'<span class="pin" style="left:{round(cx - 28 + pad)}px;top:{round(cy - 28 + pad)}px">{i}</span>'
        cap = tl + (f'<figcaption>{rich(caption)}</figcaption>' if caption else "")
        cls = "imgwrap mat" if pad else "imgwrap"
        box = (f'<figure class="fig" style="width:{bw}px"><div class="{cls}" style="width:{round(w) + 2 * pad}px;height:{round(h) + 2 * pad}px">'
               f'<img src="{data}" alt="" style="width:{round(w)}px;height:{round(h)}px">{pins}</div>{cap}</figure>')
        return h + caph + 2 * pad, w + 2 * pad, box

    def svg_box(self, svg, bw, bh, caption=None):
        """손으로 그린 도식(회로도·구조도·그래프)을 그림 칸에. 교재 그림이 없을 때 custom 으로 빠지면 해설·넘침 검사를 못 받았다
        (custom 으로 짜면 결론 줄이 두 번 찍힘). 글자가 칸에 줄여 들어가 24px 아래가 되면 넘침으로 돌려보냄."""
        svg = str(svg).strip()
        if not svg.startswith("<svg") or "viewBox" not in svg:
            self.err(1, self.n, "figure.svg 는 viewBox 가 있는 <svg>…</svg>")
            return 0, 0, ""
        if re.search(r"<(script|foreignObject|image)\b", svg):
            self.err(1, self.n, "figure.svg 안에 script·foreignObject·image 는 못 씀 — 교재 그림은 figure.img 로")
        caph = 40 if caption else 0
        m = re.search(r'viewBox="\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)', svg)
        vw, vh = (float(m.group(1)), float(m.group(2))) if m else (bw, bh - caph)
        w, h = fit((vw, vh), bw, bh - caph)
        fs = [float(x) for x in re.findall(r'font-size\s*[:=]\s*["\']?(\d+(?:\.\d+)?)', svg)] or [24.0]
        if min(fs) * w / vw < 24:
            self.err(2, self.n, f"도식 글자가 {round(min(fs) * w / vw)}px 로 작아짐(viewBox {round(vw)}×{round(vh)} 이 칸 {round(w)}×{round(h)} 로 줄어듦) — viewBox 를 칸 크기({bw}×{round(bh - caph)})에 맞춰 그리거나 글자를 키움")
        opening = re.match(r"<svg\b[^>]*>", svg)
        tag = re.sub(r'\s(width|height|style)="[^"]*"', "", opening.group(0))
        svg2 = tag.replace("<svg", f'<svg width="{round(w)}" height="{round(h)}"', 1) + svg[opening.end():]
        cap = f'<figcaption>{rich(caption)}</figcaption>' if caption else ""
        return h + caph, w, f'<figure class="fig" style="width:{bw}px"><div style="width:{round(w)}px;height:{round(h)}px">{svg2}</div>{cap}</figure>'

    def todo_box(self, what, bw, bh, caption=None, src=None, license=None):
        """작품·표본·사료 그림이 없을 때 그 그림이 들어갈 자리. 교안이 실물 그림 하나 없이 이름과 관찰 질문만 늘어놓아
        교수가 어느 장 어디에 넣을지 몰랐다."""
        if len(what) < 6:
            self.err(1, self.n, "figure.todo 에 넣을 그림을 정확히 — 만든 이·그림 이름·연도·소장처(「만든 이, 《그림 이름》, 연도, 소장처」)")
        # 웹 검색·라이선스 확인이 돼도 이름만 적고 끝내기 쉽다. 작업 환경이 바깥 주소를 못 열어 받지 못해도
        # 찾은 그림의 주소·라이선스를 적으면 교수 할 일이 「찾기」에서 「받아 올리기」로 줄어든다.
        if src and not re.match(r"https?://\S+$", str(src).strip()):
            self.err(1, self.n, "figure.src 는 찾은 그림의 주소(https://… 파일 쪽) — 이름·사이트 이름만 적지 않음")
        if src:
            self.todo_found.append((self.n, str(src).strip(), license or "라이선스 모름"))
            self.err(0, self.n, f"받아 올릴 그림 「{what[:40]}」 {src} ({license or '라이선스 모름'}) — 먼저 직접 받아 img 로. "
                                "자리 상자는 미리 보기용이라 게이트가 넘기지 않음: 못 받으면 figure 를 빼고 이 장을 그림 없이 서게 다시 짜고, "
                                "deck.json wanted 에 {slide, what, src, license} 로 옮겨 교수에게 답장으로")
        else:
            self.todo_bare.append(self.n)
            self.err(0, self.n, f"그림 넣을 자리 「{what[:40]}」 — 교수에게 「{self.n}장에 이 그림을 넣어 주세요」로 알림(지어 그리지 않음). "
                                "웹 검색이 되면 공개 소장처에서 찾아 src·license 를 적거나, 받을 수 있으면 받아 img 로. "
                                "자리 상자는 게이트가 넘기지 않음 — 끝내 못 받으면 figure 를 빼고 장을 다시 짜고 deck.json wanted 로")
        caph = 40 if caption else 0
        h = min(bh - caph, round(bw * 0.7))
        cap = f'<figcaption>{rich(caption)}</figcaption>' if caption else ""
        return h + caph, bw, (f'<figure class="fig" style="width:{bw}px"><div class="todo" style="width:{bw}px;height:{h}px">'
                              f'<div class="todo-label">{self.L["todo"]}</div><div class="todo-what">{rich(what)}</div>'
                              + (f'<div class="todo-src">{esc(license or "")}</div>' if src else "") + f'</div>{cap}</figure>')

    def unreadable(self, fig, size, need, w, slot_w, slot_h, boxes, meta, alt_wide):
        """그림 속 글자가 안 읽힐 때, 고칠 길을 빌더가 계산해 적는다(「잘라 크게」 문구만으로는 넘침을 남긴 채 냄).
        ① 이 그림이 읽히는 장 종류(figure 장의 넓은 배치) ② 이 자리에서 읽히는 조각으로 자르는 --crop 명령 ③ 뼈대만 다시 그리기."""
        ways = []
        if alt_wide is None and self.cur is not None:
            s = self.cur
            _, y = self.header_h(s)
            ws = self.wide_slot(s, y, fig, None, marks=[{"text": "짚을 곳"}])
            if ws:
                ways.append(f"이 장을 figure 장(marks 로 짚기)으로 바꿈 — 빌더가 그림을 본문 폭 {ws[0]}px 로 넓게 놓아 읽힘")
        pieces = crop_pieces(size, need, slot_w, slot_h, boxes or [])
        if len(pieces) > 1:
            n = len(pieces)
            box, page, src = meta.get("box"), meta.get("page"), meta.get("source")
            if box and page and src and str(src).lower().endswith(".pdf"):
                bx0, by0, bx1, by1 = box
                cmds = " ".join(f"--crop {page}:{round(bx0 + (bx1 - bx0) * a, 3)},{round(by0 + (by1 - by0) * b, 3)},"
                                f"{round(bx0 + (bx1 - bx0) * c, 3)},{round(by0 + (by1 - by0) * d, 3)}" for a, b, c, d in pieces)
                # 경로는 지금 폴더 기준: 플러그인은 scripts/ 아래, 지시문(ChatGPT)은 빌더와 같은 폴더에 extract_media.py 를 둔다
                tool = short_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "extract_media.py"))
                outd = short_path(os.path.join(self.base, meta.get("dir", "media")))
                ways.append(f"그림을 {n}조각으로 잘라 조각마다 장 하나에(조각은 이 자리에서 읽힘, 글자 사이로 자름): "
                            f"python3 {tool} {src} --out {outd} {cmds} — 말하려는 곳이 한 조각이면 그 조각만 씀")
            else:
                desc = ", ".join(f"({round(a, 2)},{round(b, 2)})–({round(c, 2)},{round(d, 2)})" for a, b, c, d in pieces)
                ways.append(f"그림을 {n}조각으로 잘라 조각마다 장 하나에(그림 안 비율 {desc}) — 원본이 PDF 면 extract_media.py --crop 으로, 말하려는 곳이 한 조각이면 그 조각만")
        ways.append("말하려는 뼈대만 화면 글자로 다시 그림(pair 장의 svg 에 원본과 나란히)")
        self.err(2, self.n, f"그림 속 글자가 안 읽힘: 그림 「{os.path.basename(fig)}」은 폭 {need}px 이상 필요, 이 자리에는 {round(w)}px — 어떻게(하나 고름): "
                            + " / ".join(f"{'①②③④'[i]} {t}" for i, t in enumerate(ways)))

    def k_question(self, s):
        q = s.get("q", "")
        if not q:
            self.err(1, self.n, "질문(q) 없음")
        # 보기 앞 번호는 빌더가 붙인다 — 「1. …」로 적으면 「1. 1. …」로 두 번 찍힌다
        ch = [re.sub(r"^\s*(?:\d{1,2}\s*[.)](?!\d)|[①-⑩])\s*", "", str(c)) for c in s.get("choices", [])]
        # 「A. …」「B. …」로 적은 보기는 글자 번호로 찍는다 — 숫자 번호를 앞에 또 붙여 「1. A. …」가 된다
        abc = len(ch) >= 2 and all(re.match(rf"^\s*{chr(65 + i)}\s*[.)]\s", c) for i, c in enumerate(ch))
        if abc:
            ch = [re.sub(r"^\s*[A-Z]\s*[.)]\s*", "", c) for c in ch]
        # case: 적용 문제의 새 사례·자료(배운 틀을 처음 보는 상황에 써 보게) — 질문 위 상자로. 수업 중 연습이 회상 퀴즈 하나뿐이었다
        case = str(s.get("case", "")).strip()
        cbox = f'<div class="case"><div class="label">{self.L["case"]}</div><p>{rich(case)}</p></div>' if case else ""
        h = 36 + 38 + text_h(q, 54, CW, 1.35, True) + (40 if ch else 0) + sum(text_h(c, 40, CW - 120, 1.4) + 40 + 14 for c in ch)
        h += (text_h(case, 32, CW - 60, 1.45) + 90) if case else 0
        self.overflow(h, BOTTOM - TOP - 120, "질문")
        cc = "".join(f"<li>{rich(c)}</li>" for c in ch)
        # 토론 질문은 답 장이 없다 — 진행 순서(개인→조→발표)를 질문 아래에. 정답 장을 억지로 붙여 「정답은 하나가 아니다」가
        # 답으로 찍혔다
        ds = s.get("discuss") if isinstance(s.get("discuss"), list) else []
        if s.get("discuss") and not 2 <= len(ds) <= 5:
            self.err(1, self.n, "토론 질문(discuss)은 진행 순서 2~5줄 — 「개인 3분: 근거 두 개 적기」 「조별 10분: …」 「발표 조당 2분」")
        h += (50 + sum(text_h(d, 32, CW - 70) + 12 for d in ds)) if ds else 0
        if ds:
            self.overflow(h, BOTTOM - TOP - 120, "토론 질문")
        dd = "".join(f'<li><span class="dn">{i}</span><span>{rich(d)}</span></li>' for i, d in enumerate(ds, 1))
        lab = s.get("label", self.L["discuss"] if ds else self.L["think"])
        fig = s.get("figure")
        # 질문 한 줄만 있는 장은 화면 대부분이 빈다 — 학생이 무엇을 보고 답할지(그림·보기)가 화면에 있어야 한다
        if not fig and len(ch) < 2 and not ds and not case:
            self.err(1, self.n, "질문만 있는 장 — 학생이 보고 답할 것을 화면에: 보기(choices) 2~4개, 또는 생각할 그림(figure: {img, terms} · {svg})")
        if fig:
            fh, fw, figure = self.figure_box(fig, LEFT_W, BOTTOM - TOP - 40, side=True)
            tl, th = self.side_terms
            qh = th + 40 + text_h(q, 40, RIGHT_W, 1.35, True) + sum(text_h(c, 32, RIGHT_W - 56) + 12 for c in ch) + (30 if ch else 0)
            qh += (40 + sum(text_h(d, 30, RIGHT_W - 70) + 12 for d in ds)) if ds else 0
            qh += (text_h(case, 28, RIGHT_W - 50, 1.45) + 80) if case else 0
            self.overflow(qh, BOTTOM - TOP - 40, "그림 옆 질문")
            return (f'<div class="qsplit">{figure}<div class="qside">{cbox}<div class="label">{rich(lab)}</div><p class="qtext">{rich(q)}</p>'
                    + (f'<ol class="choices"{ABC_TYPE if abc else ""}>{cc}</ol>' if cc else "")
                    + (f'<ol class="discuss">{dd}</ol>' if dd else "") + tl + "</div></div>")
        return (f'<div class="qbox">{cbox}<div class="label">{rich(lab)}</div><p class="qtext">{rich(q)}</p>' + (f'<ol class="choices"{ABC_TYPE if abc else ""}>{cc}</ol>' if cc else "")
                + (f'<ol class="discuss">{dd}</ol>' if dd else "") + "</div>")

    def k_answer(self, s):
        a = s.get("answer", "")
        why = s.get("why", [])
        if not a or len(why) < 2:
            self.err(1, self.n, "해설 장은 답(answer)과 까닭(why) 2개 이상")
        wrong = s.get("wrong", [])
        if isinstance(wrong, str):
            wrong = [wrong] if wrong.strip() else []
        q = f'<p class="qsmall">{rich(s["q"])}</p>' if s.get("q") else ""
        h = ((text_h(s.get("q", ""), 30, CW) + 20) if q else 0) + 38 + text_h(a, 44, CW, 1.4, True) + 50 + sum(text_h(w, 34, CW - 34) + 14 for w in why)
        h += (70 + sum(text_h(w, 30, CW - 34) + 10 for w in wrong)) if wrong else 0
        self.overflow(h, BOTTOM - TOP, "해설")
        # 해설은 문제 장(.qbox)처럼 가운데 — 위아래 여백은 빈 곳이 아님
        ww = "".join(f"<li>{rich(w)}</li>" for w in why)
        wr = (f"<div class=\"wrong\"><div class=\"label\">{self.L['wrong']}</div><ul>" + "".join(f"<li>{rich(w)}</li>" for w in wrong) + "</ul></div>") if wrong else ""
        return f'<div class="abox">{q}<div class="label">{self.L["answer"]}</div><p class="atext">{rich(a)}</p><ul class="reasons">{ww}</ul>{wr}</div>'

    def k_summary(self, s):
        pts, chk = s.get("points", []), s.get("check", [])
        if not 2 <= len(pts) <= 4:
            self.err(1, self.n, "정리(points) 2~4줄")
        if len(chk) < 2:
            self.err(1, self.n, "스스로 점검(check) 질문 2~3개 — 「~을 설명할 수 있나요?」")
        head, y = self.header({"kicker": s.get("kicker"), "title": s.get("title", self.L["summary"])})
        h = sum(text_h(p, 34, CW - 70) + 16 for p in pts) + 70 + sum(text_h(c, 30, CW - 40) + 10 for c in chk) + (60 if s.get("next") else 0)
        self.overflow(h, BOTTOM - y, "정리")
        pp = "".join(f"<li>{rich(p)}</li>" for p in pts)
        cc = "".join(f"<li>{rich(c)}</li>" for c in chk)
        nx = f'<p class="next">{self.L["next"]} · {rich(s["next"])}</p>' if s.get("next") else ""
        return head + f'<ol class="points">{pp}</ol><div class="check"><div class="label">{self.L["check"]}</div><ul>{cc}</ul></div>{nx}'

    def k_section(self, s):
        """단원 사이 목차 장: 단원 이름을 한 줄로 늘어놓고 지금 단원만 진하게."""
        secs = s.get("sections") or self.sections
        if not secs:
            self.err(1, self.n, "목차(sections) 없음 — 첫 section 장에 단원 이름 목록(2~6개)을 적음. 뒤 section 장은 current 만 적으면 앞 목록을 씀")
            return ""
        if s.get("sections"):
            if not 2 <= len(secs) <= 6:
                self.err(1, self.n, f"목차(sections) {len(secs)}개 — 2~6개")
            self.sections = secs
        cur = s.get("current")
        if not isinstance(cur, int) or not 1 <= cur <= len(secs):
            self.err(1, self.n, f"current {cur!r} — 1~{len(secs)} 가운데 이 장 뒤에 시작하는 단원 번호")
        w = CW // max(1, len(secs)) - 72
        for name in secs:
            if lines(name, 32, w, True) > 2:
                self.err(2, self.n, f"목차 이름 「{name}」이 칸에서 3줄 넘음 — 어떻게: 짧은 명사구로")
        items = "".join(f'<div class="sec-item{" on" if i == cur else ""}"><span class="sec-num">{i:02d}</span>'
                        f'<span class="sec-name">{rich(x)}</span></div>' for i, x in enumerate(secs, 1))
        sub = f'<p class="sec-lead">{rich(s["lead"])}</p>' if s.get("lead") else ""
        return f'<div class="sec-wrap"><div class="sec" style="grid-template-columns:repeat({len(secs)},1fr)">{items}</div>{sub}</div>'

    def k_code(self, s):
        """코드 장(표 칸에 보통 글꼴로 넣으면 들여쓰기·줄 차례가 안 보인다).
        고정폭 코드에 줄 번호, hl 줄은 강조. trace(변수 추적표)나 output(실행 결과)이 있으면 오른쪽 칸에.
        코드는 줄을 바꾸지 않으므로(바꾸면 뜻이 달라짐) 긴 줄은 넘침으로 막는다."""
        head, y = self.header(s)
        code = str(s.get("code") or "").replace("\t", "    ").rstrip("\n")
        if not code.strip():
            self.err(1, self.n, "code 장에 code(코드 글) 없음")
        lines_ = code.split("\n")
        tr, out = s.get("trace") or None, s.get("output")
        side = bool(tr or (out not in (None, "")))
        nb, nh = self.notes_band(s.get("notes", []))
        avail = BOTTOM - nh - GAP_MAIN - y
        box_w = LEFT_W if side else CW
        # 짧은 코드는 글자를 키워 빈 곳 대신 읽기 쉽게. 폭·높이에 다 들어가는 가장 큰 크기
        def fits(p):
            r = box_w - 2 * 28 - (30 + len(str(len(lines_))) * p * 0.6)
            return all(code_w(ln, p) <= r for ln in lines_) and 2 * 28 + len(lines_) * p * 1.5 <= avail
        px = next((p for p in (34, 31) if fits(p)), CODE_PX)
        lh = px * 1.5
        num_w = 30 + len(str(len(lines_))) * px * 0.6
        room = box_w - 2 * 28 - num_w
        for k, ln in enumerate(lines_, 1):
            if code_w(ln, px) > room:
                self.err(2, self.n, f"코드 {k}번째 줄이 칸 폭을 넘음({round(code_w(ln, px))}px > {round(room)}px) — 코드는 줄을 바꿔 보여 줄 수 없음. 변수 이름을 줄이거나 두 줄로 나눠 씀"
                         + (", 또는 오른쪽 칸(trace·output)을 빼면 본문 폭을 다 씀" if side else ""))
                break
        ch = 2 * 28 + len(lines_) * lh
        self.overflow(ch, avail, "코드")
        hl = {int(x) for x in (s.get("hl") or []) if str(x).isdigit()}
        comment = "#" if str(s.get("lang", "python")).lower() in ("python", "py", "r", "bash", "sh", "ruby") else "//"
        def colour(ln):
            # 주석만 흐리게(따옴표 안의 # 은 그대로) — 색을 많이 쓰면 강조(지금 줄)가 묻힌다
            q, i = None, 0
            while i < len(ln):
                c = ln[i]
                if q:
                    q = None if c == q else q
                elif c in "'\"":
                    q = c
                elif ln.startswith(comment, i):
                    return esc(ln[:i]) + f'<span class="cm">{esc(ln[i:])}</span>'
                i += 1
            return esc(ln)
        rows = "".join(f'<div class="cl{" on" if k in hl else ""}"><span class="ln">{k}</span>{colour(ln) or " "}</div>' for k, ln in enumerate(lines_, 1))
        box = f'<div class="code" style="width:{box_w}px' + (f';font-size:{px}px' if px != CODE_PX else "") + f'">{rows}</div>'
        if not side:
            self.underfill(BOTTOM - (avail - ch))
            return head + box + nb
        parts, sh = [], 0
        if tr:
            th_, tb = tr.get("head", []), tr.get("rows", [])
            if not 1 <= len(tb) <= 8:
                self.err(1, self.n, f"trace rows {len(tb)}줄 — 1~8줄(넘으면 장을 나눔)")
            ncol = max(1, len(th_), max((len(r) for r in tb), default=1))
            cw_ = (RIGHT_W - 8) / ncol - 24
            rh = lambda r: max([text_h(str(c), 28, cw_, 1.3) for c in r] or [28]) + 24
            sh += (rh(th_) if th_ else 0) + sum(rh(r) for r in tb)
            hd = "<tr>" + "".join(f"<th>{rich(str(c))}</th>" for c in th_) + "</tr>" if th_ else ""
            bd = "".join("<tr>" + "".join(f"<td>{rich(str(c))}</td>" for c in r) + "</tr>" for r in tb)
            parts.append(f'<table class="trace">{hd}{bd}</table>')
        if out not in (None, ""):
            ol = str(out).replace("\t", "    ").rstrip("\n").split("\n")
            sh += (24 if parts else 0) + 40 + 2 * 20 + len(ol) * lh
            parts.append(f'<div class="out"><div class="out-label">실행 결과</div><pre>{esc(chr(10).join(ol))}</pre></div>')
        self.overflow(sh, avail, "오른쪽 추적표·결과")
        self.underfill(BOTTOM - (avail - max(ch, sh)))
        return head + f'<div class="code-split">{box}<div class="code-side">{"".join(parts)}</div></div>' + nb

    def k_stat(self, s):
        """숫자 강조 카드: 수치 1~4개를 크게, 그 수치가 무엇인지 아래 한 줄.
        숫자가 결론인 장 — 결론 줄(lead)이 그 숫자가 왜 중요한지 말한다."""
        head, y = self.header(s)
        st = s.get("stats", [])
        if not 1 <= len(st) <= 4:
            self.err(1, self.n, f"stats {len(st)}개 — 1~4개. 넘으면 표(table)로")
        nb, nh = self.notes_band(s.get("notes", []))
        n = max(1, len(st))
        colw = (CW - 28 * (n - 1)) / n
        h = 0
        for x in st:
            v = plain(str(x.get("value", "")))
            if not re.search(r"\d", v) or len(v) > 8:
                self.err(1, self.n, f"stats value 「{v[:20]}」 — 숫자 하나(「4.78」「100%」「1/3」, 8자 안). 단위는 unit, 무엇인지는 label 로")
            if not str(x.get("label", "")).strip():
                self.err(1, self.n, f"stats 「{v[:10]}」에 label(이 숫자가 무엇인지 한 줄) 없음")
            vw = text_w(v, 96, True) + (text_w(str(x.get("unit", "")), 40, True) + 8 if x.get("unit") else 0)
            if vw > colw - 64:
                self.err(2, self.n, f"숫자 「{v}」가 카드 폭을 넘음 — 카드 수를 줄이거나 단위를 짧게")
            h = max(h, 72 + 106 + 16 + text_h(str(x.get("label", "")), 30, colw - 64, 1.4))
        avail = BOTTOM - nh - GAP_MAIN - y
        self.overflow(h, avail, "숫자 카드")
        cards = "".join(f'<div class="stat"><div class="stat-value">{rich(str(x.get("value", "")))}'
                        + (f'<span class="stat-unit">{rich(str(x["unit"]))}</span>' if x.get("unit") else "")
                        + f'</div><div class="stat-label">{rich(str(x.get("label", "")))}</div></div>' for x in st)
        # 카드가 남는 높이를 채워 늘어나므로 빈 곳은 재지 않음
        return head + f'<div class="stats" style="grid-template-columns:repeat({n},1fr)">{cards}</div>' + nb

    def k_contrast(self, s):
        """두 개념 대비: 원 둘과 그 사이 관계 기호.
        짝의 차이를 여러 기준으로 견주면 compare(표), 두 개념의 관계(원인→결과, 이전→이후, A 와 B 는 반대)를 한눈에 보일 때 contrast."""
        head, y = self.header(s)
        a, b = s.get("a"), s.get("b")
        if not (isinstance(a, dict) and a.get("name") and isinstance(b, dict) and b.get("name")):
            self.err(1, self.n, "contrast 장은 a·b 둘 다 {\"name\": 개념 이름, \"desc\": 한 줄(선택)}")
            return head
        rel = str(s.get("rel", "»"))
        if len(rel) > 3:
            self.err(1, self.n, f"rel 「{rel}」 — 관계 기호 하나(», →, ↔, ≠, vs). 관계 설명은 lead 로")
        nb, nh = self.notes_band(s.get("notes", []))
        avail = BOTTOM - nh - GAP_MAIN - y
        dh = max((text_h(x.get("desc", ""), 28, 560, 1.45) + 20) if x.get("desc") else 0 for x in (a, b))
        d = min(360, avail - dh)
        if d < 240:
            self.overflow(240 + dh, avail, "원 둘")
            d = 240
        for x in (a, b):
            if lines(x["name"], 40, d * 0.72, True) * 52 > d * 0.72:
                self.err(2, self.n, f"원 안 이름 「{x['name'][:20]}」이 원({round(d)}px)을 넘음 — 어떻게: 이름은 짧은 명사구, 풀이는 desc 로")
        def side(x, cls):
            desc = f'<div class="ct-desc">{rich(x["desc"])}</div>' if x.get("desc") else ""
            return (f'<div class="ct-side {cls}"><div class="ct-circle" style="width:{round(d)}px;height:{round(d)}px">'
                    f'{rich(x["name"])}</div>{desc}</div>')
        rel_html = f'<div class="ct-mid" style="height:{round(d)}px"><span class="ct-rel">{esc(rel)}</span></div>'
        return head + f'<div class="ct">{side(a, "a")}{rel_html}{side(b, "b")}</div>' + nb

    def k_timeline(self, s):
        """연표: 사건을 선 하나 위에 늘어놓음(시간 흐름을 process 칸으로만 옮기지 않게).
        간격은 고르게(세기 구분처럼 숫자가 아닌 때도 쓰므로 비례 축이 아님). 지금 볼 사건 하나는 on(1부터)."""
        head, y = self.header(s)
        ev = s.get("events", [])
        if not 2 <= len(ev) <= 6:
            self.err(1, self.n, f"사건(events) {len(ev)}개 — 2~6개. 더 많으면 시기로 장을 나눔")
        for e in ev:
            if not e.get("when") or not e.get("title"):
                self.err(1, self.n, "사건마다 when(때)·title(무슨 일)")
            elif len(str(e["when"])) > 12:
                self.err(1, self.n, f"when 「{str(e['when'])[:20]}」 — 때는 12자 안(「(연도)」「(세기 구분)」). 풀이는 desc 로")
        nb, nh = self.notes_band(s.get("notes", []))
        n = max(1, len(ev))
        tw = CW / n - 32
        h = 48 + 16 + 28 + 24 + max((text_h(e.get("title", ""), 32, tw, 1.3, True) + (8 + text_h(e["desc"], 26, tw, 1.4) if e.get("desc") else 0) for e in ev), default=0)
        avail = BOTTOM - nh - GAP_MAIN - y
        self.overflow(h, avail, "연표")
        self.underfill(BOTTOM - (avail - h))
        on = s.get("on")
        cells = "".join(
            f'<div class="tl-ev{" on" if on == i else ""}"><div class="tl-when">{rich(e.get("when", ""))}</div><div class="tl-dot"></div>'
            f'<div class="tl-title">{rich(e.get("title", ""))}</div>' + (f'<div class="tl-desc">{rich(e["desc"])}</div>' if e.get("desc") else "") + "</div>"
            for i, e in enumerate(ev, 1))
        edge = round(CW / n / 2)
        return head + (f'<div class="tl" style="grid-template-columns:repeat({n},1fr)"><div class="tl-line" style="left:{edge}px;right:{edge}px"></div>'
                       f'{cells}</div>') + nb

    def k_cause(self, s):
        """원인 여럿 → 결과 → (그 결과가 낳은 것): 역사·정책·법·임상 경과에서 글 장으로 풀던 인과를 한 장 도식으로."""
        head, y = self.header(s)
        ca, ef, re_ = s.get("causes", []), s.get("effects", []) or [], s.get("result")
        if not 2 <= len(ca) <= 4:
            self.err(1, self.n, f"원인(causes) {len(ca)}개 — 2~4개. 하나면 contrast(→)")
        if len(ef) > 3:
            self.err(1, self.n, f"결과가 낳은 것(effects) {len(ef)}개 — 3개까지")
        if not (isinstance(re_, dict) and re_.get("title")):
            self.err(1, self.n, "cause 장은 result: {\"title\": 모이는 결과, \"desc\": 한 줄(선택)}")
            return head
        nb, nh = self.notes_band(s.get("notes", []))
        sw, rw = (500, 520) if ef else (760, 896)
        def box_h(x, w):
            return 20 + text_h(x.get("title", ""), 30, w - 52, 1.3, True) + (8 + text_h(x["desc"], 26, w - 52, 1.4) if x.get("desc") else 0) + 22
        def col_h(xs, w):
            return sum(box_h(x, w) for x in xs) + 20 * max(0, len(xs) - 1)
        rh = 40 + text_h(re_["title"], 40, rw - 64, 1.25, True) + (12 + text_h(re_["desc"], 28, rw - 64, 1.4) if re_.get("desc") else 0) + 40
        h = max(col_h(ca, sw), col_h(ef, sw) if ef else 0, rh)
        avail = BOTTOM - nh - GAP_MAIN - y
        self.overflow(h, avail, "원인·결과 도식")
        self.underfill(BOTTOM - (avail - h))
        def col(xs):
            return f'<div class="cs-col" style="width:{sw}px">' + "".join(
                f'<div class="cs-box"><div class="cs-t">{rich(x.get("title", ""))}</div>' + (f'<div class="cs-d">{rich(x["desc"])}</div>' if x.get("desc") else "") + "</div>"
                for x in xs) + "</div>"
        arrow = '<div class="cs-arrow">→</div>'
        mid = (f'<div class="cs-result" style="width:{rw}px"><div class="cs-rt">{rich(re_["title"])}</div>'
               + (f'<div class="cs-rd">{rich(re_["desc"])}</div>' if re_.get("desc") else "") + "</div>")
        return head + f'<div class="cs">{col(ca)}{arrow}{mid}' + (f'{arrow}{col(ef)}' if ef else "") + "</div>" + nb

    def k_statement(self, s):
        """가운데 한 문장: 단원을 여는 물음, 수업을 맺는 한 문장. 결론 줄·해설 없이 그 한 문장만."""
        t = str(s.get("text", "")).strip()
        if not t:
            self.err(1, self.n, "statement 장은 text(가운데 놓을 한 문장)가 필요")
            return ""
        if lines(t, 60, 1500, True) > 3:
            self.err(2, self.n, f"가운데 문장이 3줄 넘음({len(t)}자) — 어떻게: 한 문장, 40자 안팎으로. 설명이 필요하면 explain 장으로")
        sub = f'<p class="stmt-sub">{rich(s["sub"])}</p>' if s.get("sub") else ""
        return f'<div class="stmt"><p class="stmt-text">{rich(t)}</p>{sub}</div>'

    def k_break(self, s):
        """쉬는 시간 장: 연강 중 쉬는 몇 분과 다시 시작할 때 볼 것 한 줄(연강에 쉬는 시간을 말하고 장이 없으면 교수가 끊을 곳을 모름)."""
        m = s.get("minutes")
        if not isinstance(m, int) or not 3 <= m <= 30:
            self.err(1, self.n, f"break 장의 minutes {m!r} — 쉬는 분(3~30, 숫자)")
            m = m if isinstance(m, int) else 10
        rs = str(s.get("resume", "")).strip()
        sub = f'<p class="brk-next"><b>{self.L["resume"]}</b> {rich(rs)}</p>' if rs else ""
        return f'<div class="brk"><p class="brk-label">{self.L["break"]}</p><p class="brk-min">{m}{self.L["min"]}</p>{sub}</div>'

    def k_custom(self, s):
        if not s.get("html"):
            self.err(1, self.n, "custom 장은 html 이 필요")
        # custom 안 그림은 글자 크기를 못 재 작은 글자 그림이 그대로 나간다
        if re.search(r"<img\b|<image\b|url\(\s*['\"]?data:", s.get("html", ""), re.I):
            self.err(1, self.n, "custom 장에 교재 그림(img)을 넣지 않음 — 그림은 figure(짚기)·explain(figure 칸)·pair(원본+도식)로 넣어야 빌더가 그림 속 글자 크기를 잼. 손으로 그린 SVG 도식은 explain 의 figure: {svg, caption} 에")
        self.custom_style(s.get("html", ""))
        # 결론 줄은 빌더가 제목 아래 찍는다 — html 에 또 쓰면 한 화면에 같은 문장이 두 번
        norm = lambda x: re.sub(r"[\s·,.\-–~:;()「」'\"]+", "", html.unescape(re.sub(r"<[^>]+>", " ", str(x))))
        lead = norm(s.get("lead", ""))
        if s.get("title") and len(lead) >= 12 and lead in norm(re.sub(r"<svg\b.*?</svg>", " ", s.get("html", ""), flags=re.S)):
            self.err(0, self.n, "custom 장 html 에 결론 줄(lead)을 다시 씀 — 빌더가 제목 아래 이미 찍으므로 html 에서 그 문장을 뺌")
        head, y = self.header(s) if s.get("title") else ("", TOP)
        # custom 표는 넘침을 못 쟀다 — 줄 수로 어림해 꼬리 줄 밑으로 잘리는 표를 막는다
        for tb in re.findall(r"<table\b.*?</table>", s.get("html", ""), re.S | re.I):
            fs = float((re.search(r"font-size\s*:\s*(\d+(?:\.\d+)?)px", tb) or [None, 32])[1])
            est = len(re.findall(r"<tr\b", tb, re.I)) * (fs * 1.35 + 34) + 28
            if y + est > BOTTOM:
                self.err(2, self.n, f"custom 표가 넘침(어림 {round(est)}px, 남은 칸 {round(BOTTOM - y)}px) — table 장(10줄까지, 7줄부터 촘촘한 줄)으로 바꾸거나 장을 나눔")
        return head + s.get("html", "")

    def custom_style(self, h):
        """custom 은 넘침·빈 곳을 못 잰다. 적어도 글자가 브라우저 기본(16px)으로 떨어지는 것은 막는다 —
        「이 스타일대로」에서 custom 으로 짜며 정의 없는 class 를 쓰면 글이 16px 로 나온다."""
        own = set(re.findall(r"\.([A-Za-z][\w-]*)", " ".join(re.findall(r"<style[^>]*>(.*?)</style>", h, re.S | re.I)) + " " + str(self.d.get("style", {}).get("css", ""))))
        used = set()
        for cl in re.findall(r'class\s*=\s*["\']([^"\']+)["\']', h):
            used.update(cl.split())
        unknown = sorted(used - BUILDER_CLASSES - own)
        if unknown:
            self.err(1, self.n, f"custom 장 html 에 정의되지 않은 class {', '.join(unknown[:6])} — 글이 브라우저 기본 16px 로 나옴. 빌더 class 를 쓰거나 html 안 <style> 에 정의(글자 24px 이상)")
        small = sorted({int(x) for x in re.findall(r"font-size\s*:\s*(\d+(?:\.\d+)?)px", h) if float(x) < 24}) if h else []
        if small:
            self.err(1, self.n, f"custom 장 글자 {', '.join(f'{x}px' for x in small)} — 24px 아래는 교실 화면에서 안 읽힘")


CSS = """
:root { --ink:#111111; --ink2:#3F3F46; --mute:#52525B; --line:#D4D4D8; --sub:#F4F4F5; --paper:#fff; --acc:%(accent)s; --on-acc:%(on_acc)s; --acc2:%(accent2)s; --accs:color-mix(in srgb, var(--acc) 9%%, white); }
* { box-sizing:border-box; margin:0; padding:0; }
body { background:#E4E4E7; font-family:'Pretendard Variable','Pretendard',sans-serif; word-break:keep-all; color:var(--ink); }
.slide { display:block; position:relative; width:1920px; height:1080px; margin:0 auto 40px; background:var(--paper); overflow:hidden; }
.slide-notes { display:none; }
.top { position:absolute; left:72px; right:72px; top:40px; height:60px; display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--line); font-size:24px; color:var(--mute); }
.top b { color:var(--ink); }
.foot { position:absolute; left:72px; right:72px; bottom:30px; height:56px; display:flex; justify-content:space-between; align-items:center; border-top:1px solid var(--line); font-size:24px; color:var(--mute); }
.body { position:absolute; left:72px; right:72px; top:128px; bottom:110px; display:flex; flex-direction:column; }
.head .kicker { font-size:26px; font-weight:700; color:var(--acc); margin-bottom:8px; }
h2 { font-size:54px; font-weight:800; line-height:1.2; letter-spacing:-0.02em; }
.lead { margin-top:22px; font-size:36px; font-weight:700; line-height:1.45; color:var(--ink2); }
.main { margin:auto 0; flex:none; }
.notes { margin-top:auto; list-style:none; border-top:2px solid var(--ink); padding-top:18px; }
.notes li { position:relative; padding-left:34px; font-size:30px; line-height:1.45; margin-bottom:8px; color:var(--ink2); }
.notes li::before { content:''; position:absolute; left:4px; top:19px; width:12px; height:12px; background:var(--acc); }
.why { margin-top:20px; display:flex; gap:28px; align-items:flex-start; border-top:1px solid var(--line); border-bottom:1px solid var(--line); padding:12px 0; }
.why > b { flex:none; width:56px; font-size:30px; font-weight:800; color:var(--acc); line-height:1.45; }
.why .wq { font-size:30px; font-weight:700; line-height:1.45; }
.why .wa { font-size:30px; line-height:1.45; color:var(--ink2); margin-top:6px; }
.hook { margin-top:20px; display:flex; gap:22px; align-items:baseline; background:var(--accs); border-left:6px solid var(--acc); padding:12px 22px; font-size:30px; line-height:1.45; }
.hook b { flex:none; color:var(--acc); font-weight:800; }
.hook .lim { color:var(--mute); margin-left:12px; }
em.hi { font-style:normal; font-weight:700; color:var(--acc2); }
.pair { display:flex; gap:60px; margin-top:28px; }
.pair .pane { flex:1; display:flex; flex-direction:column; }
.pair .pane .tag { font-size:24px; font-weight:800; color:var(--mute); margin-bottom:10px; }
.pair svg { display:block; }
.paras { margin-top:28px; }
.paras p { font-size:36px; line-height:1.45; margin-bottom:18px; }
.split { position:absolute; left:0; right:0; bottom:0; display:flex; gap:120px; }
.split .side { width:%(rightw)dpx; display:flex; flex-direction:column; }
.split .side .paras { margin-top:0; }
.split .side .paras p { font-size:32px; margin-bottom:16px; }
.split .side .notes li { font-size:28px; }
.fig { flex:none; }
.imgwrap { position:relative; }
.imgwrap img { display:block; }
.imgwrap.mat { box-sizing:border-box; padding:20px; background:#fff; border-radius:16px; }
.pin { position:absolute; width:56px; height:56px; border-radius:50%%; background:var(--acc); color:var(--on-acc); font-size:30px; font-weight:800; display:flex; align-items:center; justify-content:center; border:3px solid #fff; }
figcaption { font-size:24px; color:var(--mute); margin-top:12px; }
.terms { font-size:26px; line-height:1.4; margin-top:14px; color:var(--ink2); }
.terms b { font-size:24px; font-weight:800; color:var(--acc); margin-right:14px; }
.terms .te { color:var(--mute); }
.side .terms, .qside .terms { margin-top:auto; padding-top:24px; }
.legend { list-style:none; }
.legend li { display:flex; gap:16px; font-size:30px; line-height:1.45; margin-bottom:14px; }
.mk { flex:none; width:48px; height:48px; border-radius:50%%; background:var(--acc); color:var(--on-acc); font-size:26px; font-weight:800; display:flex; align-items:center; justify-content:center; }
table { margin-top:28px; width:100%%; border-collapse:collapse; table-layout:fixed; font-size:32px; line-height:1.35; border-top:2px solid var(--ink); border-bottom:2px solid var(--ink); }
th, td { padding:17px 18px; text-align:left; vertical-align:top; border-bottom:1px solid var(--line); }
th { font-weight:800; border-bottom:1px solid var(--ink); }
td:first-child { font-weight:700; }
table.compare { border-collapse:separate; border-spacing:16px 0; width:calc(100%% + 32px); margin-left:-16px; margin-right:-16px; border:0; }
table.compare th:nth-child(2), table.compare th:nth-child(3) { color:var(--acc); background:var(--accs); border-bottom:3px solid var(--acc); }
table.compare td:nth-child(2), table.compare td:nth-child(3) { background:var(--sub); }
table.compare th:first-child { border-bottom:0; }
table.dense { font-size:28px; line-height:1.3; }
td.num, th.num { text-align:right; font-variant-numeric:tabular-nums; }
table.dense th, table.dense td { padding:10px 18px; }
.map { margin-top:28px; }
.root { width:420px; margin:0 auto 24px; background:var(--ink); color:var(--paper); font-size:34px; font-weight:800; text-align:center; padding:14px; }
.cols { display:grid; gap:32px; }
.col .q { border-top:4px solid var(--acc); background:var(--accs); font-size:32px; font-weight:800; line-height:1.3; padding:14px 20px 18px; color:var(--acc); }
.col .item { margin-top:16px; border:1px solid var(--line); padding:14px 20px; }
.col .name { font-size:32px; font-weight:800; line-height:1.3; }
.col .ex { font-size:26px; color:var(--mute); line-height:1.35; margin-top:4px; }
.steps { margin-top:28px; display:grid; gap:56px; }
.step { position:relative; border:2px solid var(--line); border-top:4px solid var(--acc); padding:16px 22px 18px; }
.step + .step::before { content:''; position:absolute; left:-44px; top:50%%; margin-top:-16px; border-style:solid; border-width:16px 0 16px 22px; border-color:transparent transparent transparent var(--acc); }
.step .num { width:64px; height:64px; border-radius:50%%; background:var(--acc); color:var(--on-acc); font-size:32px; font-weight:800; display:flex; align-items:center; justify-content:center; margin-bottom:16px; }
.step .name { font-size:32px; font-weight:800; line-height:1.3; margin-bottom:10px; }
.step .desc { font-size:28px; line-height:1.4; color:var(--ink2); }
.formula { margin-top:28px; background:var(--sub); border-top:2px solid var(--ink); padding:30px; text-align:center; font-size:60px; }
.code { margin-top:28px; background:var(--sub); border-top:2px solid var(--ink); padding:28px 28px; font-family:'D2Coding','JetBrains Mono',ui-monospace,Menlo,Consolas,monospace; font-size:28px; line-height:1.5; white-space:pre; color:var(--ink); }
.code .cl { position:relative; }
.code .cl.on { background:var(--accs); margin:0 -28px; padding:0 28px; }
.code .cl.on::before { content:''; position:absolute; left:0; top:0; bottom:0; width:6px; background:var(--acc); }
.code .ln { display:inline-block; min-width:2ch; margin-right:30px; text-align:right; color:var(--mute); user-select:none; }
.code .cm { color:var(--mute); }
.code-split { display:flex; gap:48px; align-items:flex-start; }
.code-split .code { flex:none; }
.code-side { flex:1; margin-top:28px; }
table.trace { margin-top:0; font-size:28px; line-height:1.3; }
table.trace th, table.trace td { padding:12px 12px; }
.out { margin-top:24px; border:2px solid var(--line); }
.out:first-child { margin-top:0; }
.out-label { font-size:24px; font-weight:800; color:var(--mute); padding:8px 20px 0; }
.out pre { font-family:'D2Coding','JetBrains Mono',ui-monospace,Menlo,Consolas,monospace; font-size:28px; line-height:1.5; padding:0 20px 20px; white-space:pre; }
.syms { display:grid; grid-template-columns:1fr 1fr; gap:12px 48px; margin-top:24px; }
.sym { display:flex; gap:24px; align-items:baseline; font-size:32px; }
.sym [data-tex] { min-width:90px; font-size:38px; }
.derive { margin-top:28px; border-top:2px solid var(--ink); }
.dl { display:grid; grid-template-columns:56px 1.25fr 1fr; gap:32px; align-items:center; padding:14px 0; border-bottom:1px solid var(--line); }
.dn { width:44px; height:44px; border-radius:50%%; background:var(--accs); color:var(--acc); font-size:24px; font-weight:800; display:flex; align-items:center; justify-content:center; }
.dt { font-size:40px; overflow:hidden; }
.dt .katex-display { margin:0; text-align:left; }
.dt .katex-display > .katex { text-align:left; }
.dw { font-size:28px; line-height:1.4; color:var(--ink2); }
.todo { border:3px dashed var(--line); background:var(--sub); display:flex; flex-direction:column; align-items:center; justify-content:center; text-align:center; padding:32px; }
.todo-label { font-size:26px; font-weight:800; color:var(--mute); }
.todo-src { margin-top:12px; font-size:24px; color:var(--mute); }
.todo-what { margin-top:14px; font-size:32px; font-weight:700; line-height:1.4; color:var(--ink2); }
.discuss { margin-top:30px; list-style:none; border-top:2px solid var(--line); padding-top:20px; }
.discuss li { display:flex; gap:20px; font-size:32px; line-height:1.45; margin-bottom:12px; }
.discuss .dn { flex:none; margin-top:2px; }
.example { margin-top:20px; font-size:32px; line-height:1.45; border-left:4px solid var(--acc); padding-left:22px; }
.cover { margin:auto 0; }
.sec-wrap { margin:auto 0; }
.sec { display:grid; gap:24px; }
.sec-item { border-top:2px solid var(--line); padding:28px 16px 0; text-align:center; color:var(--mute); }
.sec-num { display:inline-block; font-size:24px; font-weight:800; }
.sec-name { display:block; margin-top:16px; font-size:32px; font-weight:700; line-height:1.3; }
.sec-item.on { border-top:6px solid var(--acc); padding-top:24px; color:var(--ink); }
.sec-item.on .sec-num { color:var(--acc); }
.sec-lead { margin-top:40px; text-align:center; font-size:36px; line-height:1.45; color:var(--ink2); }
.stats { flex:1; display:grid; gap:28px; margin-top:28px; margin-bottom:28px; }
.stat { border-top:2px solid var(--ink); padding:36px 32px; display:flex; flex-direction:column; justify-content:center; text-align:center; }
.stat-value { font-size:96px; font-weight:800; line-height:1.1; letter-spacing:-0.02em; color:var(--acc); }
.stat-unit { font-size:40px; font-weight:700; margin-left:8px; letter-spacing:0; }
.stat-label { margin-top:16px; font-size:30px; line-height:1.4; color:var(--ink2); }
.ct { flex:1; display:flex; justify-content:center; align-items:center; gap:48px; margin-top:28px; margin-bottom:28px; }
.ct-side { width:560px; display:flex; flex-direction:column; align-items:center; }
.ct-circle { border-radius:50%%; display:flex; align-items:center; justify-content:center; text-align:center; padding:0 14%%; font-size:40px; font-weight:800; line-height:1.3; border:3px solid var(--line); color:var(--ink); }
.ct-side.b .ct-circle { border-color:var(--acc); color:var(--acc); }
.ct-mid { display:flex; align-items:center; align-self:flex-start; }
.ct-rel { font-size:64px; font-weight:800; color:var(--acc); }
.ct-desc { margin-top:20px; font-size:28px; line-height:1.45; text-align:center; color:var(--ink2); }
.tl { position:relative; margin-top:28px; display:grid; }
.tl-line { position:absolute; top:74px; height:4px; background:var(--line); }
.tl-ev { position:relative; padding:0 16px; text-align:center; }
.tl-when { height:48px; font-size:34px; font-weight:800; color:var(--acc); line-height:48px; white-space:nowrap; }
.tl-dot { width:28px; height:28px; margin:12px auto 24px; border-radius:50%%; background:var(--paper); border:5px solid var(--acc); position:relative; }
.tl-ev.on .tl-dot { background:var(--acc); box-shadow:none; transform:scale(1.25); }
.tl-title { font-size:32px; font-weight:800; line-height:1.3; }
.tl-ev.on .tl-title { color:var(--acc); }
.tl-desc { margin-top:8px; font-size:26px; line-height:1.4; color:var(--ink2); }
.cs { margin-top:28px; display:flex; align-items:center; justify-content:space-between; }
.cs-col { display:flex; flex-direction:column; gap:20px; }
.cs-box { border:2px solid var(--line); border-left:6px solid var(--acc); padding:20px 24px 22px; }
.cs-t { font-size:30px; font-weight:800; line-height:1.3; }
.cs-d { margin-top:8px; font-size:26px; line-height:1.4; color:var(--ink2); }
.cs-arrow { flex:1; text-align:center; font-size:64px; font-weight:800; color:var(--acc); }
.cs-result { background:var(--acc); color:var(--on-acc); padding:40px 32px; text-align:center; }
.cs-rt { font-size:40px; font-weight:800; line-height:1.25; }
.cs-rd { margin-top:12px; font-size:28px; line-height:1.4; }
.stmt { margin:auto; max-width:1500px; text-align:center; }
.stmt-text { font-size:60px; font-weight:800; line-height:1.35; letter-spacing:-0.02em; }
.brk { margin:auto; text-align:center; }
.brk-label { font-size:40px; font-weight:700; color:var(--ink2); }
.brk-min { font-size:140px; font-weight:800; line-height:1.1; color:var(--acc); letter-spacing:-0.03em; margin-top:12px; }
.brk-next { margin-top:40px; font-size:34px; line-height:1.45; max-width:1400px; }
.brk-next b { color:var(--acc); margin-right:12px; }
.stmt-sub { margin-top:28px; font-size:34px; line-height:1.45; color:var(--ink2); }
.fig-wide { margin-top:24px; }
.fig-wide .fig { width:auto !important; }
.legend-wide { display:grid; grid-template-columns:1fr 1fr; gap:0 48px; margin-top:24px; }
.cover .kicker { font-size:30px; font-weight:700; color:var(--acc); }
h1 { font-size:80px; font-weight:800; line-height:1.15; letter-spacing:-0.03em; margin-top:16px; }
.sub { font-size:38px; color:var(--ink2); margin-top:20px; }
.goals { margin-top:56px; border-top:2px solid var(--ink); padding-top:22px; }
.label { font-size:26px; font-weight:800; color:var(--acc); margin-bottom:12px; }
.goals ol { padding-left:44px; }
.goals li { font-size:34px; line-height:1.5; }
.qbox { margin:auto 0; border-top:4px solid var(--acc); padding-top:36px; }
.case { background:var(--sub); padding:22px 30px 24px; margin-bottom:30px; }
.case p { font-size:32px; line-height:1.45; color:var(--ink); }
.qside .case p { font-size:28px; }
.qtext { font-size:48px; font-weight:800; line-height:1.35; }
.choices { margin-top:30px; padding-left:56px; }
.choices li { font-size:36px; line-height:1.5; margin-bottom:14px; }
.qbox .qtext { font-size:54px; }
.qbox .choices { padding-left:0; list-style-position:inside; display:grid; gap:14px; margin-top:40px; }
.qbox .choices li { font-size:40px; line-height:1.4; margin:0; padding:18px 34px; border:2px solid var(--line); border-radius:12px; }
.qsplit { margin:auto 0; display:flex; gap:120px; align-items:center; }
.qside { width:%(rightw)dpx; border-top:4px solid var(--acc); padding-top:30px; }
.qside .qtext { font-size:40px; }
.qside .choices li { font-size:32px; }
.abox { margin:auto 0; }
.qsmall { font-size:30px; color:var(--mute); margin-bottom:20px; }
.atext { font-size:44px; font-weight:800; line-height:1.4; color:var(--acc); }
.reasons { margin-top:30px; list-style:none; border-top:2px solid var(--ink); padding-top:20px; }
.reasons li { position:relative; padding-left:34px; font-size:34px; line-height:1.45; margin-bottom:14px; }
.reasons li::before { content:''; position:absolute; left:4px; top:21px; width:12px; height:12px; background:var(--acc); }
.points { margin-top:28px; padding-left:52px; }
.points li { font-size:34px; line-height:1.45; margin-bottom:16px; font-weight:600; }
.check { margin-top:auto; border-top:2px solid var(--ink); padding-top:18px; }
.check ul { list-style:none; }
.check li { font-size:30px; line-height:1.45; margin-bottom:8px; padding-left:44px; position:relative; }
.check li::before { content:''; position:absolute; left:4px; top:9px; width:26px; height:26px; border:2px solid var(--ink2); }
.wrong { margin-top:26px; }
.wrong ul { list-style:none; }
.wrong li { font-size:30px; line-height:1.45; margin-bottom:10px; color:var(--ink2); padding-left:34px; position:relative; }
.wrong li::before { content:''; position:absolute; left:4px; top:20px; width:14px; height:2px; background:var(--ink2); }
.next { margin-top:16px; font-size:28px; color:var(--mute); }
strong { color:var(--acc); }
html.deck-js, html.deck-js body { width:100%%; height:100%%; overflow:hidden; background:#0E1014; }
html.deck-js .viewport { width:100vw; height:100vh; display:flex; align-items:center; justify-content:center; }
html.deck-js .slide { display:none; margin:0; flex:none; }
html.deck-js .slide.is-current { display:block; }
@media print { @page { size:1920px 1080px; margin:0; } html.deck-js .slide, .slide { display:block !important; transform:none !important; margin:0; break-after:page; } }
"""

SCRIPT = """<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js"></script>
<script>
(function () {
  document.documentElement.classList.add('deck-js');
  var slides = Array.prototype.slice.call(document.querySelectorAll('section.slide')), cur = 0;
  function fit() { var s = Math.min(innerWidth / 1920, innerHeight / 1080); slides.forEach(function (el) { el.style.transform = 'scale(' + s + ')'; }); }
  function show(i) { cur = Math.max(0, Math.min(slides.length - 1, i)); slides.forEach(function (el, k) { el.classList.toggle('is-current', k === cur); }); }
  function tex() { if (!window.katex) return; document.querySelectorAll('[data-tex]').forEach(function (el) { if (!el.childNodes.length) try { katex.render(el.getAttribute('data-tex'), el, { displayMode: el.tagName === 'DIV', throwOnError: false }); } catch (e) {} }); }
  addEventListener('keydown', function (e) { if (e.key === 'ArrowRight' || e.key === ' ') { e.preventDefault(); show(cur + 1); } if (e.key === 'ArrowLeft') show(cur - 1); });
  addEventListener('resize', fit); addEventListener('load', tex); show(0); fit();
})();
</script>"""


BUILDER_CLASSES = set(re.findall(r"\.([A-Za-z][\w-]*)", CSS))


def scope_checks(deck, dk):
    """다룰 범위(deck.scope)를 장 번호와 대조하고, 넣음·뺌을 한 줄로 돌려준다.
    하위 주제 후보를 늘어놓지 않고 장 계획부터 짜면 교과서 그 절의 하위 주제 몇 개가 후보에도 오르지 않는다.
    개수는 세지 않는다 — 후보를 적는 자리만 있으면 표준 교과서 절과 대 보게 된다.
    후보를 적어도 수업 시간에 맞춰 장을 줄이면 하위 주제를 「시간」으로 뺀다.
    덱은 학생이 수업 뒤 넘겨 보는 자료이기도 해서, 시간이 모자란 주제는 읽기용 장(after)으로 남기고 「읽기」로 따로 보여 준다."""
    sl = deck.get("slides", [])
    if len(sl) < 6:
        return None
    sc = deck.get("scope")
    how = ('[{"topic": "하위 주제", "slides": [장 번호]}, {"topic": "하위 주제", "out": "뺀 까닭(다음 주차·선수 과목)"}] — '
           '수업 시간이 모자라 못 다루는 주제는 빼지 말고 읽기용 장(장에 "after": true)으로 넣어요')
    if not isinstance(sc, list) or not sc:
        dk.err(1, None, "deck.scope(다룰 범위)가 없음 — 장을 짜기 전에 이 시간 주제를 표준 교과서 그 절이 보통 다루는 하위 주제로 늘어놓고 "
               "(받은 자료가 내용 자료면 그 소제목으로) 하나씩 넣음·뺌을 적어요: " + how)
        return None
    ins, reads, outs = [], [], []
    for i, it in enumerate(sc, 1):
        if not isinstance(it, dict) or not str(it.get("topic", "")).strip():
            dk.err(1, None, f"scope {i}번째에 topic 이 없음 — " + how)
            continue
        t = str(it["topic"]).strip()
        nums = it.get("slides")
        if nums:
            if not isinstance(nums, list) or not all(isinstance(x, int) and 1 <= x <= len(sl) for x in nums):
                dk.err(1, None, f"scope 「{t}」 의 slides 는 이 덱의 장 번호 목록(1~{len(sl)})")
                continue
            # 장이 모두 읽기용(after)이면 수업에선 안 다루고 학생 자료에만 남은 주제
            (reads if all(sl[x - 1].get("after") for x in nums) else ins).append(f"{t}({'·'.join(map(str, nums))}장)")
        elif str(it.get("out", "")).strip():
            outs.append(f"{t}({str(it['out']).strip()})")
        else:
            dk.err(1, None, f"scope 「{t}」 에 slides(넣은 장)도 out(뺀 까닭)도 없음")
    # 읽기용 장은 넓히기(더 깊은 예·사례·더 읽을 것)만. 이번 시간 목표에 든 주제를 읽기로 돌리면 수업에서 핵심이 빠진다 —
    # 시간이 모자라면 덜 중요한 주제를 읽기로 보내고 목표 주제는 수업 장에 남긴다
    goals = " ".join(str(g) for x in sl if isinstance(x, dict) for g in (x.get("goals") or []))
    gnorm = re.sub(r"\s+", "", goals)
    for it in sc:
        if not isinstance(it, dict) or not it.get("slides") or not isinstance(it["slides"], list):
            continue
        nums = [x for x in it["slides"] if isinstance(x, int) and 1 <= x <= len(sl)]
        if not nums or not all(sl[x - 1].get("after") for x in nums):
            continue
        t = str(it.get("topic", "")).strip()
        core = re.sub(r"\s+", "", re.sub(r"\(.*?\)", "", t))
        if len(core) >= 2 and core in gnorm:
            dk.err(1, None, f"읽기용 장으로 돌린 「{t}」 가 표지의 이번 시간 목표에 있음 — 목표에 든 주제는 수업 장에서 다뤄요"
                            "(after 를 빼고, 시간이 모자라면 목표 밖 주제를 읽기로)")
    # 범위는 넓이부터: 한 주제를 그림·사례로 여러 장 파는 사이 다른 하위 주제가 장 하나 없이 빠지기 쉽다.
    # 덜어 낼 곳으로 수업 장이 가장 많은 주제를 이름 대 준다(넓이를 깊이와 맞바꾸는 자리를 보이게)
    depth = []
    for it in sc:
        if isinstance(it, dict) and isinstance(it.get("slides"), list):
            cls = {x for x in it["slides"] if isinstance(x, int) and 1 <= x <= len(sl) and not sl[x - 1].get("after")}
            if cls:
                depth.append((len(cls), str(it.get("topic", "")).strip()))
    depth.sort(key=lambda d: -d[0])
    deep = depth[0] if depth and depth[0][0] >= 3 else None
    trim = (f"장이 가장 많은 「{deep[1]}」({deep[0]}장)에서 한 장을 덜어 수업 장으로 넣어요" if deep
            else "한 장에 두 주제를 묶어서라도 수업 장으로 넣어요")
    n_after = sum(1 for x in sl if isinstance(x, dict) and x.get("after"))
    read_full = len(reads) >= max(1, (len(ins) + len(reads)) // 4) or n_after >= max(2, len(sl) // 4)
    if reads and (len(reads) > max(1, (len(ins) + len(reads)) // 4) or n_after > max(2, len(sl) // 4)):
        dk.err(1, None, f"읽기용 주제 {len(reads)}개·읽기용 장 {n_after}장 — 수업에서 다룰 것이 읽기로 많이 빠짐(주제의 4분의 1, 장의 4분의 1 안). "
                        f"읽기용 장은 넓히기(더 깊은 예·사례·더 읽을 것)만 남기고, 핵심 주제는 {trim}")
    # 「뺌」은 다른 주차·선수 과목으로 가는 주제만. 시간이 모자라 뺀 주제는 범위를 좁힌 것 — 읽기용 장이나 깊게 판 주제를 덜어 넣는다
    for it in sc:
        if not isinstance(it, dict) or it.get("slides"):
            continue
        why = str(it.get("out", "")).strip()
        if why and re.search(r"시간|분량|모자|부족|빠듯|time|length", why, re.I):
            t = str(it.get("topic", "")).strip()
            dk.err(1, None, f"「{t}」 를 시간 때문에 뺌 — 뺌은 다른 주차·선수 과목으로 가는 주제만. "
                            + (trim if read_full else f"읽기용 장(\"after\": true)으로 남기거나, {trim}"))
    # 적용 사례 장은 덤 장이 아니라 범위 주제 하나를 사례로 가르치는 자리 — 어느 주제에도 안 묶이면 그만큼 주제 장이 줄었다
    covered = {x for it in sc if isinstance(it, dict) and isinstance(it.get("slides"), list) for x in it["slides"]}
    for n, x in enumerate(sl, 1):
        if isinstance(x, dict) and x.get("kind") == "question" and str(x.get("case", "")).strip() and n not in covered:
            dk.err(1, n, "사례 장이 어느 범위 주제에도 묶이지 않음 — 사례 장은 덤이 아니라 주제 하나를 처음 보는 사례로 가르치는 장이에요. "
                         "그 주제의 scope slides 에 이 장 번호를 넣고, 되도록 아직 장이 적은 주제를 사례로 삼아요")
    return (f"넣음 {len(ins)}: " + ", ".join(ins) + (f" / 읽기 {len(reads)}: " + ", ".join(reads) if reads else "")
            + (f" / 뺌 {len(outs)}: " + ", ".join(outs) if outs else " / 뺌 없음"))


def wanted_checks(deck, dk):
    """deck.wanted: 받지 못해 장에 넣지 않은 그림 — 화면에 자리 상자를 남기지 않고 교수에게 알릴 목록으로만.
    [{"slide": 장 번호, "what": "만든 이, 그림 이름, 연도, 소장처", "src": "https://…(찾았으면)", "license": "…"}]
    마지막 줄의 「받아 올릴 그림」·「찾은 그림 없음」에 장 번호로 모인다."""
    w = deck.get("wanted")
    if w is None:
        return
    sl = deck.get("slides", [])
    if not isinstance(w, list):
        dk.err(1, None, "wanted 는 목록 — [{\"slide\": 장 번호, \"what\": \"…\", \"src\": \"https://…\", \"license\": \"…\"}]")
        return
    for i, it in enumerate(w, 1):
        n = it.get("slide") if isinstance(it, dict) else None
        what = str(it.get("what", "")).strip() if isinstance(it, dict) else ""
        if not isinstance(n, int) or not 1 <= n <= len(sl) or len(what) < 6:
            dk.err(1, None, f"wanted {i}번째: slide(이 덱의 장 번호)와 what(만든 이·그림 이름·연도·소장처)이 필요")
            continue
        src = str(it.get("src") or "").strip()
        if src and not re.match(r"https?://\S+$", src):
            dk.err(1, n, "wanted.src 는 찾은 그림의 주소(https://… 파일 쪽) — 이름·사이트 이름만 적지 않음")
            continue
        if src:
            dk.todo_found.append((n, src, it.get("license") or "라이선스 모름"))
        else:
            dk.todo_bare.append(n)


FIG_MIN_W = 250  # 이보다 좁은 그림은 아이콘·장식으로 보고 범위 대조에서 뺌


def media_checks(deck, dk):
    """교재 쪽 범위(deck.pages) 안의 교재 그림을 다 썼는지. 스킬 없이 만든 교안이 교재 그림을 더 많이 넣었다 —
    모델이 고른 몇 개만 넣으면 학생은 교재에서 본 그림을 교안에서 못 찾는다. 안 쓸 그림은 figures_out 에 까닭과 함께."""
    idx_dirs = {os.path.dirname(p) for p in dk.used_imgs if os.path.exists(os.path.join(os.path.dirname(p), "index.json"))}
    if not idx_dirs:
        return None
    pages = deck.get("pages")
    if isinstance(pages, str) and re.match(r"^\s*\d+\s*-\s*\d+\s*$", pages):
        pages = [int(x) for x in pages.split("-")]
    if not (isinstance(pages, list) and len(pages) == 2 and all(isinstance(x, int) for x in pages)):
        dk.err(1, None, "교재 그림을 쓰는 덱은 pages 칸에 이번 수업이 다루는 교재 쪽(PDF 쪽 번호 [처음, 끝], 앞뒤 절에서 이어 쓰는 쪽까지) — "
                        "빌더가 그 쪽들의 그림을 다 썼는지 대조함")
        return None
    lo, hi = min(pages), max(pages)
    out = {}
    for o in deck.get("figures_out", []) or []:
        f, why = str((o or {}).get("file", "")), str((o or {}).get("why", "")).strip()
        if len(why) < 6:
            dk.err(1, None, f"figures_out 「{f}」 의 why 가 짧음 — 왜 안 넣는지 한 줄(「(다른 그림)과 같은 내용」 「다음 주차 범위」)")
        out[os.path.basename(f)] = why
    missing, total, used, skipped = [], 0, 0, 0
    for d in sorted(idx_dirs):
        try:
            data = json.load(open(os.path.join(d, "index.json"), encoding="utf-8"))
        except Exception:
            continue
        for es in data.get("images", {}).values():
            for e in es:
                pg = e.get("page")
                if not isinstance(pg, int) or not lo <= pg <= hi or (e.get("width") or 0) < FIG_MIN_W:
                    continue
                total += 1
                name = os.path.basename(e.get("file", ""))
                if os.path.normpath(os.path.join(d, name)) in dk.used_imgs:
                    used += 1
                elif name in out:
                    skipped += 1
                else:
                    missing.append((pg, name))
    if missing:
        dk.err(1, None, f"교재 {lo}~{hi}쪽 그림 {total}개 가운데 {len(missing)}개를 안 씀(" + ", ".join(f"{p}쪽 {f}" for p, f in missing[:8])
               + ("…" if len(missing) > 8 else "") + ") — 그 그림을 짚는 장(figure·explain·pair, 질문 장의 그림)을 넣거나, "
               "안 쓸 까닭이 있으면 figures_out: [{\"file\": \"(파일)\", \"why\": \"(까닭)\"}]")
    return f"교재 {lo}~{hi}쪽 그림 {total}개 · 넣음 {used} · 뺌 {skipped}" + (f" · 빠짐 {len(missing)}" if missing else "")


def deck_checks(deck, dk, prof=None):
    """덱 전체에서 깨지는 것(질문 뒤 해설, 영어 화면의 한글)만 돌려보내고, 나머지는 「살펴볼 것」으로만 알린다.
    개수 맞추기(지도·비유·why_box 개수, 중간 질문, 표지·정리 자리)는 하지 않는다 — 모델이 통과할 틀을 찾아 칸을 채우게 했다.
    prof 는 예전 호출과 맞추려고 받기만 한다."""
    sl = deck.get("slides", [])
    kinds = [s.get("kind") for s in sl]
    for i, k in enumerate(kinds):
        if k == "question" and not sl[i].get("discuss") and (i + 1 >= len(kinds) or kinds[i + 1] != "answer"):
            dk.err(1, i + 1, "질문 장 다음 장은 해설(answer) — 한 장에 같이 두면 학생이 답을 먼저 봄")
    # 코드를 표 칸에 넣으면 보통 글꼴·줄바꿈으로 들여쓰기와 줄 차례가 안 보인다
    codey = re.compile(r"\bfor\s+\w+\s+in\s+.+:|\bprint\(|\brange\(|\.append\(|\bdef\s+\w+\(|\bwhile\s+.+:|^\s{4}\S|\w+\s*=\s*\[")
    in_cells = [i + 1 for i, s in enumerate(sl) if s.get("kind") in ("table", "compare")
                for r in s.get("rows", []) for c in r if codey.search(str(c))]
    if len(in_cells) >= 3 and "code" not in kinds:
        dk.err(0, None, f"코드가 표 칸에 {len(in_cells)}곳({', '.join(str(x) for x in sorted(set(in_cells))[:6])}장) — code 장(고정폭·줄 번호·trace·output)으로")
    # custom 은 넘침·빈 곳을 재지 못한다 — 많으면 빌더를 쓴 뜻이 없어진다
    nc = [i + 1 for i, k in enumerate(kinds) if k == "custom"]
    if len(nc) > max(2, round(0.15 * len(sl))) and not deck.get("custom_reason"):
        dk.err(0, nc[0], f"custom 장이 {len(nc)}개({', '.join(map(str, nc[:8]))}) — 그림+설명은 explain·figure, 원본+도식은 pair, 표는 table 로 넣으면 넘침을 잼. 교수가 원한 배치면 덱 칸 custom_reason")
    shape_checks(sl, dk)
    # 연강은 쉬는 시간 장이 있어야 교수가 끊을 곳을 안다
    ends = [int(m) for s in sl for m in re.findall(r"\d+\s*[–~-]\s*(\d+)\s*분", str(s.get("say", "")))]
    if ends and max(ends) > 100 and "break" not in kinds:
        dk.err(0, None, f"수업이 {max(ends)}분인데 쉬는 시간(break) 장이 없음 — 끊는 자리에 break 장(minutes, resume)")
    # 영어 교안은 학생 화면이 모두 영어. 발표자 노트·원고는 한국어여도 됨
    if str(deck.get("lang", "ko")).lower().startswith("en"):
        ko = [i + 1 for i, s in enumerate(sl) if re.search(r"[가-힣]", screen_text(s, keep_label=True))]
        if ko:
            dk.err(1, ko[0], f"영어 교안 화면에 한글 — {', '.join(map(str, ko[:8]))}장. 화면 글은 영어로, 한국어는 발표자 노트(say·script)에만")


def shape_checks(sl, dk):
    """「장 모양 지문」 — 여러 장이 같은 틀(같은 표 머리, 같은 문장)이면 하나로 묶어 알린다(살펴볼 것).
    틀 하나를 막으면 다른 틀로 옮겨 간다(같은 아래 띠 문장을 막으면 같은 3칸 표로).
    그래서 「무엇을 막을지」가 아니라 「같은 모양이 몇 장인지」만 보여 주고, 판단은 장마다 할 말로 하게 둔다."""
    n = len(sl)
    found = []
    # 같은 표 머리
    heads = {}
    for i, s in enumerate(sl):
        h = s.get("head")
        if s.get("kind") in ("table", "compare") and h:
            heads.setdefault(tuple(plain(str(x)) for x in h), []).append(i + 1)
    for h, ns in heads.items():
        if len(ns) >= max(4, n // 4):
            found.append((len(ns), ns, f"같은 표 머리 「{' · '.join(h)[:40]}」"))
    # 같은 문장(화면·원고·발표자 노트). 제목·머리말은 빼고 견줌
    sent = {}
    on_screen = {}  # 학생 화면에 있는 문장 → 장 번호
    for i, s in enumerate(sl):
        xs = set(screen_sentences(s))
        if s.get("kind") != "code":  # 코드 줄은 장을 넘겨 같은 줄을 짚는 게 정상
            for x in xs:
                on_screen.setdefault(x, set()).add(i + 1)
        cut = [str(x) for x in (s.get("title", ""), s.get("kicker", "")) if len(str(x)) >= 2]
        for t in (say_body(s.get("say", "")), str(s.get("script", ""))):
            for x in re.split(r"(?<=[.?!다요])\s+|\n+", t):
                for c in cut:
                    x = x.replace(c, "")
                x = re.sub(r"[\d\s·–~\-:,.()「」]+", "", x)
                if len(x) >= 12:
                    xs.add(x)
        for x in xs:
            sent.setdefault(x, set()).add(i + 1)
    lim = max(3, n // 6)
    groups = {}  # 같은 장들에 함께 깔린 문장은 한 줄로
    for x, ns in sent.items():
        if len(ns) >= lim:
            groups.setdefault(tuple(sorted(ns)), []).append(x)
    for ns, xs in groups.items():
        more = f" 외 {len(xs) - 1}문장" if len(xs) > 1 else ""
        scr = [x for x in xs if set(ns) <= on_screen.get(x, set())]
        if scr:
            # 학생이 장마다 보는 같은 줄(해명·안내) — 노트 되풀이와 달리 다시 찍을 일
            dk.screen_repeat = True
            found.append((len(ns), list(ns), f"화면에 같은 문장 「{min(scr, key=len)[:30]}…」{more}"))
        else:
            found.append((len(ns), list(ns), f"같은 문장 「{min(xs, key=len)[:30]}…」{more}"))
    # 해설 장끼리 같은 까닭·다른 보기 문장 — 다른 문제에 붙으면 틀린 말이 됨
    seen = {}
    for i, s in enumerate(sl):
        if s.get("kind") == "answer":
            for x in list(s.get("why", [])) + list(s.get("wrong", [])):
                k = re.sub(r"[\s·,.\-–~:;()「」]+", "", str(x))
                if len(k) >= 12:
                    seen.setdefault(k, set()).add(i + 1)
    for k, ns in seen.items():
        if len(ns) >= 2:
            found.append((len(ns), sorted(ns), f"해설 장끼리 같은 문장 「{k[:24]}…」"))
            break
    for cnt, ns, what in sorted(found, key=lambda r: -r[0])[:4]:
        dk.err(0, ns[0], f"장 모양 지문: {what}이 {cnt}장({', '.join(map(str, ns[:8]))}{'…' if cnt > 8 else ''}) — "
               "같은 틀을 장마다 채운 것인지 봄. 그 장에서만 할 말이 무엇인지로 장 종류와 칸을 다시 고름")


SCREEN_SKIP = {"say", "script", "src", "kind", "img", "label", "widths", "style", "refs"}
SENT_SKIP = SCREEN_SKIP | {"title", "kicker", "sections", "current", "q", "tex", "svg", "html", "hook"}


def screen_sentences(slide):
    """여러 장에 되풀이되는지 볼 화면 문장 — 제목·머리말·목차·질문 되풀이(해설 장)는 빼고, 15자 넘는 문장만."""
    out = set()

    def walk(v, k=None):
        if k in SENT_SKIP:
            return
        if isinstance(v, str):
            for x in re.split(r"(?<=[.?!다요])\s+|\n+", plain(v)):
                x = re.sub(r"[\d\s·–~\-:,.()「」]+", "", x)
                if len(x) >= 15:
                    out.add(x)
        elif isinstance(v, dict):
            for kk, vv in v.items():
                walk(vv, kk)
        elif isinstance(v, list):
            for x in v:
                walk(x, k)
    walk(slide)
    return out


REASON_FILLER = re.compile(r"(따라서|그래서|때문|므로|결과|이유|까닭|의해|인해|있다|있게|된다|한다|하는|하여|이것|그것|처음|또한|하지만|그러나)")


def screen_text(slide, keep_label=False):
    """학생 화면에 보이는 글(발표자 노트·원고·쪽 빼고). SVG·HTML 은 글자만."""
    out = []
    skip = (SCREEN_SKIP - {"label"}) | {"type"} if keep_label else SCREEN_SKIP  # hook.type(「비유」 등)은 이름표 키 — 화면엔 lang 꼬리표로 찍힘

    def walk(v, k=None):
        if k in skip:
            return
        if isinstance(v, str):
            out.append(re.sub(r"<[^>]+>", " ", v) if k in ("svg", "html") else v)
        elif isinstance(v, dict):
            for kk, vv in v.items():
                walk(vv, kk)
        elif isinstance(v, list):
            for x in v:
                walk(x, k)
    walk(slide)
    return re.sub(r"\s+", "", plain(" ".join(out)))


# 대조에서 빼는 칸: 발표자 노트·원고, 그림 설명(그림 번호), 보기(지어낸 오답 보기), 그림 속 말, 다음 시간, 출처
NUM_SKIP = SCREEN_SKIP | {"caption", "choices", "terms", "next", "svg", "html", "tex", "code", "output", "trace", "kicker", "label", "q"}
# 교과서 사실이 아닌 숫자: 장·절·쪽·주차·시간·차례·개수, 그림·표 번호, 수업 안 번호
NUM_NOT_FACT = re.compile(r"(?:그림|표|Figure|Table|Fig\.)\s*\d+(?:[.\-]\d+)*|\d+(?:\.\d+)?\s*(?:장|절|쪽|주차|주|분|초|번|개|차|단계|가지|명|시간|째|교시|학년|학기|줄|칸)")
NUM_TOKEN = re.compile(r"(?<![\d.])\d{1,3}(?:,\d{3})+(?:\.\d+)?|(?<![\d.])\d+(?:\.\d+)?")


def _nums(text):
    text = NUM_NOT_FACT.sub(" ", re.sub(r"\\\((.+?)\\\)", r" \1 ", text))
    out = set()
    for t in NUM_TOKEN.findall(text):
        t = t.replace(",", "")
        if "." not in t and len(t) < 2:  # 한 자리 정수(첫째, 2배, H₂ 의 2)는 대조하지 않음
            continue
        out.add(t.rstrip("0").rstrip(".") if "." in t else t)
    return out


def errata_values(deck, dk):
    """교재 오기(errata): [{page, book, fixed, why}]. 고친 값은 교과서 대조에서 통과, 틀린 값이 화면에 남으면 알림.
    스킬 없이 만든 교안이 그림 속 숫자까지 읽어 교재 오기를 잡았다 — 「교과서에 있다」는 「맞다」가 아니다."""
    fixed, wrong = set(), set()
    for e in deck.get("errata") or []:
        e = e if isinstance(e, dict) else {}
        if not isinstance(e.get("page"), int) or not str(e.get("book", "")).strip() or not str(e.get("fixed", "")).strip() or len(str(e.get("why", "")).strip()) < 6:
            dk.err(1, None, "errata 는 [{\"page\": (교재 쪽 번호), \"where\": \"어디(그림·예제·식 번호와 항목)\", \"book\": \"교재에 찍힌 값만\", \"fixed\": \"고친 값만\", \"why\": \"맞다고 본 근거(다른 쪽·식·단위)\"}] 꼴")
            continue
        f = _nums(str(e["fixed"]))
        fixed |= f
        wrong |= _nums(str(e["book"])) - f
    return fixed, wrong


def errata_line(deck):
    es = [e for e in deck.get("errata") or [] if isinstance(e, dict) and e.get("book") and e.get("fixed")]
    if not es:
        return None
    return f"{len(es)}곳 — " + " / ".join(f"{e.get('page')}쪽{' ' + str(e['where']) if e.get('where') else ''} 「{e['book']}」→「{e['fixed']}」({e.get('why', '')})" for e in es)


def textbook_checks(deck, dk):
    """화면 숫자가 교과서 글(extract_media 가 index.json pages.body 에 적은 글자층)에 있는지. 스킬 없이 만든 교안은 숫자를 어디서
    가져왔는지 확인하지 않는다 — 교과서 범위에 있으면 통과, 다른 쪽에만 있으면 알림, 어디에도 없으면 웹 출처(refs) 없이는 돌려보냄."""
    dirs = {os.path.dirname(p) for p in dk.used_imgs if os.path.exists(os.path.join(os.path.dirname(p), "index.json"))}
    if deck.get("media"):
        dirs.add(os.path.normpath(os.path.join(dk.base, str(deck["media"]))))
    bodies, broken = {}, set()
    for d in sorted(dirs):
        try:
            data = json.load(open(os.path.join(d, "index.json"), encoding="utf-8"))
        except Exception:
            continue
        for k, v in (data.get("pages") or {}).items():
            if isinstance(v, dict) and v.get("body") and str(k).isdigit():
                bodies[int(k)] = bodies.get(int(k), "") + " " + v["body"]
            elif isinstance(v, dict) and str(k).isdigit():
                broken.add(int(k))
    if not bodies:
        return None
    pages = deck.get("pages")
    if isinstance(pages, str) and re.match(r"^\s*\d+\s*-\s*\d+\s*$", pages):
        pages = [int(x) for x in pages.split("-")]
    lo, hi = (min(pages), max(pages)) if isinstance(pages, list) and len(pages) == 2 and all(isinstance(x, int) for x in pages) else (min(bodies), max(bodies))
    book = {pg: _nums(t) for pg, t in bodies.items()}
    inside = set().union(*[v for pg, v in book.items() if lo <= pg <= hi] or [set()])
    fixed, wrong = errata_values(deck, dk)
    wrong -= inside  # 교재 글의 다른 곳에 바른 값으로 나오는 숫자는 알리지 않음(같은 숫자가 다른 핵종·항목의 바른 값)
    inside |= fixed
    total = in_n = web = 0
    outside, missing = [], []
    for n, sl in enumerate(deck.get("slides", []), 1):
        refs = sl.get("refs") or []
        good_refs = [r for r in refs if isinstance(r, dict) and re.match(r"^https?://\S+$", str(r.get("url", "")).strip())]
        if refs and (not isinstance(refs, list) or len(good_refs) != len(refs)):
            dk.err(1, n, "refs 는 [{\"url\": \"https://… (찾아 확인한 쪽 주소)\", \"what\": \"무엇을 가져왔나\"}] 꼴 — 이름·사이트 이름만 적지 않음")
        out = []

        def walk(v, k=None):
            if k in NUM_SKIP:
                return
            if isinstance(v, str):
                out.append(v)
            elif isinstance(v, dict):
                for kk, vv in v.items():
                    walk(vv, kk)
            elif isinstance(v, list):
                for x in v:
                    walk(x, k)
        walk(sl)
        shown = _nums(" ".join(out))
        for t in sorted(shown & wrong):
            dk.err(0, n, f"화면 숫자 「{t}」는 errata 에 교재가 틀렸다고 적은 값 — 고친 값으로 바꾸거나, 교재 값을 일부러 보이는 것이면(오기 짚기) 그대로")
        for t in sorted(shown):
            total += 1
            if t in inside:
                in_n += 1
                continue
            if good_refs:
                web += 1
                continue
            where = sorted(pg for pg, v in book.items() if t in v)
            if where:
                outside.append((n, t, where))
            else:
                missing.append((n, t))
    for n, t, where in outside:
        dk.err(0, n, f"화면 숫자 「{t}」가 이번 범위({lo}~{hi}쪽)가 아닌 교과서 {', '.join(map(str, where[:3]))}쪽에 있음 — 그 쪽 내용이 맞는지 보고, 맞으면 src 에 그 쪽을 적음")
    blind = sorted(pg for pg in broken - set(bodies) if lo <= pg <= hi)
    if blind and missing:  # 범위 안에 글자층이 깨진 쪽(스캔·글꼴 깨짐)이 있으면 거기 있을 수 있음 — 돌려보내지 않고 한 줄 알림
        by = {}
        for n, t in missing:
            by.setdefault(n, []).append(t)
        dk.err(0, None, f"교과서 글에서 못 찾은 화면 숫자 {len(missing)}개(" + ", ".join(f"{n}장 {'·'.join(ts[:4])}" for n, ts in list(by.items())[:8])
               + f") — 글자층이 깨진 쪽({', '.join(map(str, blind[:6]))}쪽)이나 그림 글자로 찍힌 숫자일 수 있음. 그 쪽 그림을 열어 확인하고, 교과서에 없으면 고치거나 refs")
        unsure, missing = len(missing), []
    else:
        unsure = 0
    for n, t in missing:
        dk.err(1, n, f"화면 숫자 「{t}」가 교과서에 없음({min(bodies)}~{max(bodies)}쪽 글자층 대조) — 교과서 숫자로 고치거나, "
                     "교과서 밖에서 찾아 확인한 숫자면 그 장 refs 에 [{\"url\": \"https://…\", \"what\": \"…\"}], 근거가 없으면 지움")
    tail = f" · 대조하지 못한 쪽 {', '.join(map(str, blind))}(글자층 깨짐)" if blind else ""
    tail = (f" · 못 찾음 {unsure}(확인 필요)" if unsure else "") + tail
    return f"화면 숫자 {total}개 · 교과서 범위 {in_n} · 웹 출처 {web} · 범위 밖 {len(outside)} · 없음 {len(missing)}" + tail


def reason_checks(deck, dk, base):
    """교재가 「왜」를 설명한 문장(extract_media 의 textbook_reasons.json)이 화면에 풀려 있는지 — 알림만.
    교재를 옮겨 적으라는 것이 아니다. 교재 옮기기를 막으면 덱이 짧아지며 교재의 까닭까지 빠진다."""
    path = find_side(base, "textbook_reasons.json")
    if not path:
        return
    try:
        items = json.load(open(path, encoding="utf-8")).get("items", [])
    except Exception:
        return
    screens = [screen_text(s) for s in deck.get("slides", [])]
    joined = [screens[i] + (screens[i + 1] if i + 1 < len(screens) else "") for i in range(len(screens))]
    missing = []
    for it in items:
        ws = [w for w in words(it.get("text", "")) if not REASON_FILLER.search(w) and not re.fullmatch(r"[\d.]+", w)]
        if len(ws) < 3:
            continue
        need = max(2, -(-len(ws) * 2 // 5))  # 낱말 40% — 풀어 쓴 화면도 통과
        if not any(sum(1 for w in ws if w in sc) >= need for sc in joined):
            missing.append(it)
    if missing:
        listed = " / ".join(f"p{it.get('page', '?')} {it['text'][:50]}" for it in missing[:10])
        dk.err(0, None, f"교재가 설명한 까닭 {len(missing)}개가 화면에 안 보임 — {listed}{' …' if len(missing) > 10 else ''}. "
               "이 단원에서 다루는 내용이면 그 장의 해설이나 why_box 에 학생 말로 풀어 씀(교재 문장을 옮길 필요는 없음). 다루지 않는 내용이면 그대로 둠")
    print(f"[교재 까닭] {len(items)}개 중 화면에 풀린 것 {len(items) - len(missing)}개")


def css_checks(css, dk, page_bg=None):
    """style.css: 본보기를 보고 빌더 class 모양을 바꾸는 CSS. 모양은 모델이 정하고, 빌더는 깨지는 것만 막는다."""
    if not css:
        return ""
    if not isinstance(css, str):
        dk.err(1, None, "style.css 는 CSS 글 하나")
        return ""
    if re.search(r"position\s*:\s*fixed|@import|<\s*/?\s*style", css, re.I):
        dk.err(1, None, "style.css 에 position:fixed·@import·<style> 을 쓰지 않음 — 페디가 그 스타일을 지움")
    small = sorted({float(x) for x in re.findall(r"font-size\s*:\s*(\d+(?:\.\d+)?)px", css) if float(x) < 24})
    if small:
        dk.err(1, None, f"style.css 글자 {', '.join(f'{x:g}px' for x in small)} — 24px 아래는 교실 화면에서 안 읽힘")
    if re.search(r"\.(slide|viewport)\b[^{]*\{[^}]*\b(width|height|transform)\s*:", css):
        dk.err(1, None, "style.css 로 .slide·.viewport 크기·transform 을 바꾸지 않음 — 1920×1080 장과 넘기기가 깨짐")
    # 그림 크기·자리는 빌더가 그림 속 글자 크기·짚기 표지 자리·넘침을 재서 정한 값이다. CSS 로 덮으면 잰 것과 화면이 어긋난다
    # (그림 크기를 css 로 키우면 표지가 엉뚱한 곳을 짚고 넘침 검사가 헛돈다)
    geo = r"(?:width|height|max-width|max-height|min-width|min-height|top|left|right|bottom|margin[\w-]*|transform|object-fit|zoom|scale)\s*:"
    for sel, body in re.findall(r"([^{}]+)\{([^}]*)\}", css):
        if re.search(r"\.(fig|imgwrap|pin|split|fig-wide)\b|\bimg\b", sel) and re.search(r"(?<![\w-])" + geo, body):
            dk.err(1, None, f"style.css 「{sel.strip()[:40]}」 — 그림·짚기 표지·2단 칸의 크기와 자리는 바꾸지 않음. 빌더가 그 크기로 그림 속 글자·표지 자리·넘침을 쟀어요. "
                   "그림을 키우려면 figure 장(빌더가 읽히면 본문 폭으로 넓게 놓음)이나 extract_media --crop 으로 필요한 곳만 잘라 씀. 색·테두리·배경은 바꿔도 됨")
            break
    # 글자색과 바탕 대비: 그 규칙이 바탕도 칠했으면 그 바탕, 아니면 .slide 바탕(없으면 흰색)과 잰다. 3:1 아래는 교실 화면에서 안 읽힘
    page = slide_bg(css) or page_bg or "#ffffff"
    low = []
    # 다른 규칙이 바탕을 칠한 요소(th{background:파랑} 뒤 table.compare th:nth-child(2){color:#fff})는 장 바탕과 재지 않는다 —
    # 그 쌍은 color_fights 가 빌더 CSS 까지 합쳐 잰다(빌더 CSS 를 빼고 재면 고친 규칙을 흰 장 위 흰 글자로 오탐)
    painted = [_last(s) for ss, b in re.findall(r"([^{}]+)\{([^}]*)\}", css) if re.search(r"background(?:-color)?\s*:", b)
               for s in ss.split(",") if s.strip() and not re.search(r"\.slide\b|\bbody\b|\bhtml\b", s)]
    for sels, body in re.findall(r"([^{}]+)\{([^}]*)\}", css):
        fg = _prop_hex(body, "color")
        if not fg:
            continue
        own = _prop_hex(body, r"background(?:-color)?")
        for sel in sels.split(","):
            sel = sel.strip()
            if not sel or "::" in sel or ":before" in sel or ":after" in sel:
                continue
            if not own and any(p and p <= _last(sel) for p in painted):
                continue
            bg = own or page
            if contrast(fg, bg) < 3:
                low.append((contrast(fg, bg), f"{sel[:30]} {fg}/{bg} {contrast(fg, bg):.1f}:1"))
    if low:  # 2:1 아래는 거의 안 보임(꼴), 2~3:1 은 흐린 칸(지나간 차례 등)일 수 있어 살펴볼 것
        dk.err(1 if min(c for c, _ in low) < 2 else 0, None, f"style.css 글자색과 바탕 대비가 3:1 아래 — {'; '.join(m for _, m in low[:4])}. 교실 화면에서 안 읽힘, 글자를 더 밝게(어두운 바탕) 또는 더 짙게(밝은 바탕)")
    if re.search(r"!\s*important", css):
        dk.err(1, None, "style.css 에 !important 를 쓰지 않음 — style.css 는 빌더 CSS 뒤에 붙어 이미 이긴다. 그래도 안 바뀌면 빌더가 장마다 잰 값(그림 크기 등)이라서임")
    return css


NAMED = {"white": "#ffffff", "black": "#000000", "#fff": "#ffffff", "#000": "#000000"}


def _spec(sel):
    s = re.sub(r"::?(before|after)", "", sel)
    ids = len(re.findall(r"#[\w-]+", s))
    cls = len(re.findall(r"\.[\w-]+|\[[^\]]*\]|:(?!:)[\w-]+(?:\([^)]*\))?", s))
    tags = len(re.findall(r"(?:^|[\s>+~])([a-zA-Z][\w-]*)", s))
    return (ids, cls, tags)


def _last(sel):
    """선택자의 마지막 요소 칸을 낱말 묶음으로(「table.compare th:nth-child(2)」 → {th, :nth-child(2)})."""
    last = re.split(r"[\s>+~]+", sel.strip())[-1]
    return set(re.findall(r"[.#:]?[\w-]+(?:\([^)]*\))?", last))


def color_fights(base_css, style_css):
    """빌더 CSS + style.css 를 합쳐, 같은 요소에 실제로 걸리는 글자색과 바탕색 쌍의 대비를 잰다.
    style.css 의 바탕을 빌더의 더 센 글자색 규칙이 덮거나(비교표 머리), style.css 글자색이 빌더 바탕과 같아지는 것(지금 차례 번호)을 찾는다.
    → [(대비, 설명)] — 바탕을 칠한 규칙이 있는 요소만 본다(.slide 바탕 위 글자는 css_checks 가 잰다)."""
    vars_ = {}
    rules = []
    for o, css in enumerate((base_css, style_css or "")):
        for k, (sels, body) in enumerate(re.findall(r"([^{}]+)\{([^}]*)\}", re.sub(r"/\*.*?\*/", "", css, flags=re.S))):
            for name, val in re.findall(r"--([\w-]+)\s*:\s*([^;]+)", body):
                vars_[name] = val.strip()
            for sel in sels.split(","):
                sel = sel.strip()
                if not sel or "::" in sel or ":before" in sel or ":after" in sel or sel.startswith("@") or _last(sel) & {"body", "html", ":root"}:
                    continue  # 장 밖(페이지 바탕)은 학생 화면이 아님
                d = {p.strip().lower(): v.strip() for p, v in re.findall(r"([\w-]+)\s*:\s*([^;]+)", body)}
                rules.append({"sel": sel, "rank": (_spec(sel), o, k), "last": _last(sel), "d": d})

    def val(v, depth=0):
        v = (v or "").strip().lower()
        m = re.match(r"var\(--([\w-]+)\)", v)
        if m and depth < 5:
            return val(vars_.get(m.group(1), ""), depth + 1)
        v = NAMED.get(v, v)
        return _hex6(v) if re.fullmatch(r"#[0-9a-f]{6}|#[0-9a-f]{3}", v) else None

    def raw(r, prop):
        return r["d"].get("color") if prop == "color" else (r["d"].get("background-color") or r["d"].get("background"))

    def anc(r):
        parts = re.split(r"[\s>+~]+", r["sel"].strip())[:-1]
        return set(re.findall(r"[.#:]?[\w-]+", " ".join(parts)))

    def covers(q, r):
        """q 가 r 이 고르는 요소를 다 고르는가(q 가 더 넓거나 같음)."""
        return q["last"] <= r["last"] and anc(q) <= anc(r)

    def effective(prop):
        out = []
        for r in rules:
            c = val(raw(r, prop)) if raw(r, prop) else None
            if c and not any(q is not r and raw(q, prop) and q["rank"] > r["rank"] and covers(q, r) for q in rules):
                out.append((r, c))
        return out

    bgs, fgs, seen, res = effective("background"), effective("color"), set(), []
    for rb, b in bgs:
        for rc, c in fgs:
            # 같은 요소에 함께 걸릴 수 있는 쌍만: 마지막 칸이 한쪽을 품고, 조상 조건도 한쪽이 다른 쪽을 품음
            if not (rb["last"] & rc["last"]) or not (rb["last"] <= rc["last"] or rc["last"] <= rb["last"]):
                continue
            if not (anc(rb) <= anc(rc) or anc(rc) <= anc(rb)):
                continue
            # 글자색 규칙보다 더 세고 그 요소를 덮는 바탕 없는 규칙은 신경 쓰지 않음. 바탕 쪽이 글자 쪽보다 좁으면(글자가 넓음) 글자색이 더 센 바탕 규칙 요소에 실제로 걸리는지 확인
            if rb["last"] > rc["last"] or anc(rb) > anc(rc):
                if any(raw(q, "color") and q["rank"] > rc["rank"] and covers(q, rb) for q in rules):
                    continue
            elif rc["last"] > rb["last"] or anc(rc) > anc(rb):
                if any(raw(q, "background") and q["rank"] > rb["rank"] and covers(q, rc) for q in rules):
                    continue
            k = (rb["sel"], rc["sel"])
            if k in seen:
                continue
            seen.add(k)
            ratio = contrast(c, b)
            if ratio < 3:
                res.append((ratio, f"{rc['sel'][:34]} 글자 {c} / {rb['sel'][:30]} 바탕 {b} {ratio:.1f}:1"))
    return res


def _vbox(body, base_margin_top=0):
    """한 CSS 규칙이 세로로 더하는 px(padding·border·margin 위아래, 블록 ::before 의 높이). em·% 는 못 재므로 뺌."""
    d = {k.strip().lower(): v.strip() for k, v in re.findall(r"([\w-]+)\s*:\s*([^;]+)", body)}
    px = lambda v: [float(x) for x in re.findall(r"(-?\d+(?:\.\d+)?)px", v)]

    def tb(prop):
        t = b = 0.0
        if prop in d:
            v = px(d[prop]) or [0]
            t, b = v[0], v[2] if len(v) >= 3 else v[0]
        t = (px(d.get(prop + "-top", "")) or [t])[0]
        b = (px(d.get(prop + "-bottom", "")) or [b])[0]
        return t, b
    pt, pb = tb("padding")
    mt, mb = tb("margin")
    bw = lambda side: max([x for x in px(d.get("border-" + side, "") or d.get("border", "")) if x < 20] or [0])
    out = pt + pb + bw("top") + bw("bottom") + mb + max(0.0, mt - base_margin_top)
    return out, d


def css_head_extra(css):
    """style.css 가 머리(꼭지·제목·결론 줄)에 더한 세로 높이. 빌더는 기본 CSS 로 머리 높이를 어림하므로
    본보기를 따라 결론 줄에 상자·여백을 씌우면 그만큼 본문이 내려가 그림이 결론 줄을 덮거나 해설이 꼬리 줄에 걸린다
    (머리 꾸밈의 padding·막대·선이 더해지면 그림이 결론 줄을 덮고 해설이 꼬리 줄에 걸린다)."""
    if not isinstance(css, str) or not css:
        return {"head": 0.0, "lead": 0.0}
    extra = {"head": 0.0, "lead": 0.0}
    for sel, body in re.findall(r"([^{}]+)\{([^}]*)\}", css):
        for one in sel.split(","):
            one = one.strip()
            pseudo = re.search(r"::?(before|after)\s*$", one)
            key = "lead" if re.search(r"\.lead\b", one) else ("head" if re.search(r"\.head\b|\.kicker\b|(^|[\s>])h2\b", one) else None)
            if not key:
                continue
            v, d = _vbox(body, 22 if key == "lead" and not pseudo else 0)
            if pseudo:
                if not re.search(r"block|flex|grid", d.get("display", "")):
                    continue
                v += (([float(x) for x in re.findall(r"(\d+(?:\.\d+)?)px", d.get("height", ""))] or [0])[0])
            extra[key] += v
    return extra


def find_side(base, name):
    """deck.json 폴더나 그 바로 아래 폴더에서 이름이 name 인 파일."""
    paths = [os.path.join(base, name)] + [os.path.join(base, d, name) for d in sorted(os.listdir(base)) if os.path.isdir(os.path.join(base, d))]
    return next((p for p in paths if os.path.exists(p)), None)


def load_profile(base):
    path = find_side(base, "style_profile.json")
    if not path:
        return None
    try:
        return json.load(open(path, encoding="utf-8"))
    except Exception:
        return None


def say_body(say):
    """「12–16분 · 교재 37쪽 · 」 같은 머리를 뗀 노트 본문."""
    parts = [p.strip() for p in re.split(r"\s*·\s*", str(say).strip())]
    while parts and re.match(r"^(\d+\s*[–~-]\s*\d+\s*분|(교재|자료|PDF|그림|표)[^,.]{0,20}(쪽|\d))", parts[0]):
        parts.pop(0)
    return " · ".join(parts).strip()


def main():
    if len(sys.argv) < 3:
        print("쓰는 법: python3 build_deck.py deck.json slides.html", file=sys.stderr)
        sys.exit(1)
    src, out = sys.argv[1], sys.argv[2]
    try:
        deck = json.load(open(src, encoding="utf-8"))
    except Exception as e:
        print(f"[꼴] deck.json 을 못 읽음: {e}")
        sys.exit(1)
    base = os.path.dirname(os.path.abspath(src))
    dk = Deck(deck, base)
    sl = deck.get("slides", [])
    parts = [dk.build(s, i, len(sl)) for i, s in enumerate(sl, 1)]
    prof = load_profile(base)
    deck_checks(deck, dk, prof)
    scope_line = scope_checks(deck, dk)
    if scope_line:
        print(f"[범위] {scope_line} — 이 줄을 수업 계획표의 다룰 범위로 교수에게 보여 줘요. 표준 교과서 그 절에 있는데 여기 없는 하위 주제가 떠오르면 넣거나(시간이 모자라면 읽기용 장 after) 뺌 까닭을 적고 다시 찍어요")
    wanted_checks(deck, dk)
    reason_checks(deck, dk, base)
    media_line = media_checks(deck, dk)
    book_line = textbook_checks(deck, dk)
    if media_line:
        print(f"[교재 그림] {media_line}")
    if book_line:
        print(f"[교과서 대조] {book_line}")
    err_line = errata_line(deck)
    if err_line:
        print(f"[교재 오기] {err_line} — 이 표를 교수에게 그대로 전해요(학생 책과 화면이 다르니 수업 전에 확인)")
    if prof:
        print(f"[본보기] {prof.get('source', 'style_profile.json')} — 모양은 style.look(바탕·글자색·칸 모양·머리 줄·제목색)과 필요하면 style.css 로 본보기를 따름")
        st = deck.get("style", {})
        if not st.get("look") and not st.get("css"):
            dk.err(0, None, "본보기가 있는데 style.look·style.css 가 없음 — 강조색만 바꾸면 빌더 기본 모양 그대로라 어느 본보기를 줘도 같은 교안처럼 보여요. "
                   "style_sheet.jpg 를 보고 바탕(paper)·칸 모양(shape: line|card)·머리 줄(head: line|none|band)·제목색(title)을 고름")
        pbg = prof.get("background")
        if pbg and re.match(r"^#[0-9A-Fa-f]{6}$", pbg):
            mine = slide_bg(dk.look + str(st.get("css", "") or "")) or "#ffffff"
            if (_lum(pbg) < 0.18) != (_lum(mine) < 0.18):
                dk.err(0, None, f"본보기 바탕은 {pbg}({'어두움' if _lum(pbg) < 0.18 else '밝음'})인데 교안 바탕은 {mine} — 본보기를 따르려면 style.look.paper")
    accent = deck.get("style", {}).get("accent", "#1E3A8A")
    if not re.match(r"^#[0-9A-Fa-f]{6}$", accent):
        dk.err(1, None, f"style.accent 「{accent}」 — #RRGGBB 꼴")
        accent = "#1E3A8A"
    accent2 = deck.get("style", {}).get("accent2", accent)
    if not re.match(r"^#[0-9A-Fa-f]{6}$", accent2):
        dk.err(1, None, f"style.accent2 「{accent2}」 — #RRGGBB 꼴")
        accent2 = accent
    on_acc = "#ffffff" if contrast("#ffffff", accent) >= 3 else "#111111"  # 밝은 강조색(민트·노랑) 위 번호는 짙게
    look = dk.look
    if look and contrast(accent, slide_bg(look) or "#ffffff") < 3:
        dk.err(0, None, f"강조색 {accent} 가 바탕 {slide_bg(look)} 위에서 대비 {contrast(accent, slide_bg(look) or '#ffffff'):.1f}:1 — 꼭지·번호가 흐림. 본보기 강조색 가운데 바탕과 3:1 넘는 것으로")
    extra_css = css_checks(deck.get("style", {}).get("css", ""), dk, slide_bg(look))
    extra_css = ("\n/* style.css — 본보기를 따른 모양 */\n" + extra_css) if extra_css else ""
    extra_css = look + dark_palette(look + str(deck.get("style", {}).get("css", "") or "")) + extra_css
    if deck.get("style", {}).get("css") or look:
        fights = sorted(color_fights(CSS % {'accent': accent, 'accent2': accent2, 'rightw': RIGHT_W, 'on_acc': on_acc}, extra_css))
        if fights:
            dk.err(1 if fights[0][0] < 2 else 0, None, "style.css 가 빌더 모양과 겹쳐 글자와 바탕 대비가 3:1 아래 — " + "; ".join(m for _, m in fights[:3])
                   + ". 그 글자 칸(빌더 class 그대로)에 글자색을 같이 정해 줌. 만든 slides.html 의 <style> 에서 같은 class 를 찾아 보면 빌더가 무슨 색을 주는지 보여요")
    lang = deck.get("lang", "ko")
    title = esc(f'{deck.get("course", "")} · {deck.get("unit", "")}')
    doc = (f'<!DOCTYPE html>\n<html lang="{esc(lang)}">\n<head>\n<meta charset="UTF-8">\n<meta name="generator" content="phedy build_deck">\n<title>{title}</title>\n'
           '<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">\n'
           '<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css">\n'
           f"<style>{CSS % {'accent': accent, 'accent2': accent2, 'rightw': RIGHT_W, 'on_acc': on_acc}}{extra_css}</style>\n</head>\n<body>\n<div class=\"viewport\">\n"
           + "\n".join(parts) + "\n</div>\n" + SCRIPT + "\n</body>\n</html>\n")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(doc)
    # 그려 보고 빈 장을 잰다(스킬 없이 만든 교안도 그려 보고 빈 장을 채웠다). 꼴·넘침이 남았으면 다시 찍을 테니 건너뜀
    sheet_note = ""
    if not any(c in (1, 2) for c, _, _ in dk.problems) and os.environ.get("LECTURE_NO_SHOOT") != "1":
        try:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import shoot_deck
            r = shoot_deck.shoot(out, os.path.dirname(os.path.abspath(out)), [s.get("kind") for s in sl])
        except Exception:
            r = None
        if r:
            for n, b in r[0]:
                if b is not None and b > shoot_deck.EMPTY_LIMIT:
                    dk.err(4, n, f"그려 보니 본문 칸의 {round(b * 100)}%가 빔 — 그 장에서 보일 그림(교재 그림·figure.svg)을 넣거나, 그림이 작으면 "
                                 "figure 장(넓은 배치)으로, 할 말이 적으면 앞뒤 장과 합침. 문장을 지어 채우지 않음")
            sheet_note = (f"모든 장을 {', '.join(os.path.basename(p) for p in r[1])} 에 모아 찍었어요: 열어서 작은 그림·빈 곳·잘린 글·겹침을 학생 눈으로 보고 "
                          "고칠 장은 고쳐 다시 찍어요 · ")
        else:
            sheet_note = "브라우저가 없어 장을 그려 보지 못했어요(빈 곳·잘림 확인 안 됨) · "
    names = {1: "꼴", 2: "넘침", 4: "빔", 0: "살펴볼 것"}
    for code, n, msg in dk.problems:
        print(f"[{names[code]}] " + (f"{n}장: " if n else "") + msg)
    codes = {c for c, _, _ in dk.problems if c}
    # 형식 검사(check_deck.py)가 옆에 있으면 이어서 돌림
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import check_deck
        nsl, found = check_deck.check(doc)
        hard = [f for f in found if f[0] == "blocker"]
        for f in found:
            print(f"[형식 {'꼭' if f[0] == 'blocker' else '경고'}] {f[1]}" + (f" {f[2]}장" if f[2] else "") + f": {f[3]}")
        if hard:
            codes.add(1)
        soft = len(found) - len(hard)
        thin = any(f[1] == "EXPL-1" for f in found)
    except ImportError:
        soft, thin = 0, False
    soft += sum(1 for c, _, _ in dk.problems if c == 0)
    # 살펴볼 것이 남았는데 「모두 통과」라고 끝맺자 모델이 경고를 건너뛰고 낸다 — 막지는 않되 남았다고 말함
    tail = ("모두 통과" if not soft else f"꼴·넘침 없음, 살펴볼 것 {soft}곳(위 [살펴볼 것]·[형식 경고] — 판단해서 고치거나 그대로 둔 까닭을 교수에게)")
    # 16:20 ChatGPT: 설명 짧음을 교수에게 알리기만 하고 냄 — 이건 판단 거리가 아니라 원고에서 옮겨 다시 찍을 일(막지는 않음)
    if getattr(dk, "screen_repeat", False):
        tail = "화면에 같은 문장이 여러 장: 그 장에서만 할 말로 바꾸거나 한 번만(표지·첫 그림 장) 두고 다시 찍어요 · " + tail
    if dk.todo_found:
        tail = (f"받아 올릴 그림 {len(dk.todo_found)}장(" + ", ".join(f"{n}장" for n, _, _ in dk.todo_found)
                + "): 먼저 직접 받아 봐요 — 터미널·파이썬에서 그 그림 파일 주소를 `curl -L -o media/이름.jpg` 로(400·403 이면 같은 그림의 원본이나 다른 크기 주소로), "
                  "받으면 figure.img 로 바꾸고 caption 에 작가·라이선스를 적어 다시 찍어요. 바깥 주소가 안 열리는 환경이면 그 장 figure 를 빼고 그림 없이 서게 다시 짜고"
                  "(자리 상자는 게이트가 넘기지 않음) 주소·라이선스를 wanted 에 두어 답장으로 교수에게(못 받은 사정은 화면에 안 씀) — 받아 올려 주면 img 로 넣어 다시 찍어요 · " + tail)
    # 바깥 주소가 막힌 작업 환경도 있고 열린 환경도 있다 — 받을 수 있는 환경이면 시키지 않아도 받게
    if dk.todo_bare:
        tail = (f"그림 자리 {len(dk.todo_bare)}곳 찾은 그림 없음(" + ", ".join(f"{n}장" for n in dk.todo_bare)
                + "): 웹 검색이 되면 찾아 src·license 를 적고 다시 찍어요. 끝내 못 받으면 장을 그림 없이 다시 짜고 wanted 로 교수에게 · " + tail)
    # 원고 없이 화면 글만 쓴 장에는 이웃 장의 결론 줄·글머리가 들어가 한 칸씩 밀리기 쉽다.
    # 원고(원칙 3)가 있어야 화면 글이 그 장 말인지 대조된다 — 본문 장에서 빈 원고를 짚는다
    bare = [i + 1 for i, s in enumerate(sl)
            if s.get("kind") not in ("cover", "title", "question", "answer", "summary", "section", "break", "statement")
            and not str(s.get("script", "")).strip()]
    # 한 장이 앞 장 그림·글머리를 통째로 복사하고 제목만 바꾸기도 한다. 같은 그림이나 같은 글머리 묶음이 두 장에
    seen_body, copied = {}, []
    for i, s in enumerate(sl):
        f = s.get("figure") if isinstance(s.get("figure"), dict) else {}
        for k in (("svg", str(f.get("svg", ""))), ("notes", json.dumps(s.get("notes") or [], ensure_ascii=False))):
            if len(k[1]) >= 40:
                if k in seen_body and seen_body[k] != i + 1:
                    copied.append((seen_body[k], i + 1))
                seen_body.setdefault(k, i + 1)
    copied = sorted(set(copied))
    for a, b in copied[:3]:
        dk.err(0, b, f"{a}장과 같은 그림·글머리 — 복사해 둔 장이면 이 장 제목에 맞는 내용으로")
    if copied:
        tail = ("두 장에 같은 그림·글머리(" + ", ".join(f"{a}·{b}장" for a, b in copied[:3])
                + "): 뒤 장을 그 장 제목·원고에 맞게 다시 써서 찍어요 · " + tail)
    # 그림 자리는 그림 A, 원고·화면 글은 그림 B 이면 — 받아 넣으면 그림과 글이 어긋남
    other = []
    for i, s in enumerate(sl):
        f = s.get("figure") if isinstance(s.get("figure"), dict) else {}
        todo, script = str(f.get("todo", "")), str(s.get("script", ""))
        tw = set(re.findall(r"《([^》]+)》", todo))
        sw = set(re.findall(r"《([^》]+)》", script))
        if tw and sw and not (tw & sw):
            other.append(i + 1)
            dk.err(0, i + 1, f"그림 자리는 《{min(tw)}》, 원고는 《{min(sw)}》 — 다른 작품. 그 장에서 말하는 작품으로 맞춰요")
    # 원고·노트에서 부른 책·작품 이름이 화면에 없으면 수업 뒤 장만 넘겨 보는 학생은 그 이름을 못 본다 — 알림만
    noted = []
    for i, s in enumerate(sl):
        spoken = str(s.get("script", "")) + " " + str(s.get("say", ""))
        titled = set(re.findall(r"[『《]([^』》]{1,40})[』》]", spoken))
        if not titled:
            continue
        scr = screen_text(s)
        miss = sorted(nm for nm in titled if re.sub(r"\s+", "", nm) not in scr)
        if miss:
            noted.append((i + 1, miss[0]))
            dk.err(0, i + 1, f"원고에서 부른 「{miss[0]}」이(가) 화면에 없음 — 학생이 외울 이름이면 그 장 화면 글에도 넣어요")
    if noted:
        tail = ("원고에만 있는 책·작품 이름(" + ", ".join(f"{n}장 「{t}」" for n, t in noted[:4]) + ("…" if len(noted) > 4 else "")
                + "): 학생이 외울 이름이면 그 장 화면 글에 넣어 다시 찍어요 · " + tail)
    if other:
        tail = ("그림 자리와 원고가 다른 작품(" + ", ".join(f"{n}장" for n in other)
                + "): 그 장 원고가 말하는 작품으로 맞춰 다시 찍어요 · " + tail)
    if bare:
        tail = (f"원고 빈 장 {len(bare)}곳(" + ", ".join(f"{n}장" for n in bare[:10]) + ("…" if len(bare) > 10 else "")
                + "): 그 장 원고를 쓰고 화면 글(lead·notes)이 원고에서 줄인 그 장 말인지 맞춰 다시 찍어요 · " + tail)
    if thin:
        tail = "화면 설명 짧음(EXPL-1): 짚은 원고 문장을 lead·notes 로 옮겨 다시 찍어요 · " + tail
    # 모델이 SVG 좌표만 적고 그림을 한 번도 안 보면 위아래·방향이 뒤집힌 그림을 낸다. 손그림을 장 원고와 나란히 찍어 두고 열어 보게 한다(찍을 도구가 없으면 조용히 건너뜀)
    if not codes and os.environ.get("LECTURE_NO_SHOOT") != "1":
        try:
            import shoot_figs
            hand = [n for n, _, _, _ in shoot_figs.hand_figs(deck)]
            shots = shoot_figs.shoot(deck, os.path.dirname(os.path.abspath(out))) if hand else []
        except Exception:
            hand, shots = [], []
        if shots:
            tail = (f"손그림 {len(hand)}장(" + ", ".join(f"{n}장" for n in hand[:12]) + ("…" if len(hand) > 12 else "")
                    + f")을 {', '.join(os.path.basename(p) for p in shots)} 에 원고와 나란히 찍었어요: 열어서 그림이 그 장 원고와 맞는지 봐요"
                    "(위아래·안팎·높낮이, 이름표가 가리키는 것, 화살표 방향, 이름표끼리·선과 겹침). 틀린 곳은 고쳐 다시 찍고, "
                    "모양 자체가 정답인 그림을 바르게 못 그리겠으면 찾은 도판(figure.todo)으로 · " + tail)
    tail = sheet_note + tail
    print(f"장 {len(sl)}개 → {out} · " + (tail if not codes else sheet_note + "고칠 것: " + ", ".join(names[c] for c in sorted(codes))))
    sys.exit(1 if 1 in codes else 2 if 2 in codes else 4 if 4 in codes else 0)


def run(src, out="slides.html"):
    """파이썬 도구(노트북) 안에서 찍기: import build_deck; build_deck.run("deck.json", "slides.html") → 종료 코드.
    손그림을 figs.png 로 찍고 「열어 봐요」라고만 하면 열지 않고 낸다(이름표가 말한 색과 그린 색이 달라도).
    노트북에서 띄운 그림은 모델 입력으로 들어가므로, 찍은 손그림 판을 여기서 바로 띄운다."""
    argv = sys.argv
    sys.argv = ["build_deck.py", src, out]
    try:
        main()
        code = 0
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 1
    finally:
        sys.argv = argv
    folder = os.path.dirname(os.path.abspath(out))
    shots = sorted(f for f in os.listdir(folder) if re.match(r"figs(-\d+)?\.png$", f))
    if code in (0, 4) and os.path.exists(os.path.join(folder, "sheet.jpg")):  # 모아 보기는 꼴·넘침이 없을 때 새로 찍힘
        shots = ["sheet.jpg"] + (shots if code == 0 else [])
    if shots and code in (0, 4):  # 손그림은 꼴·넘침이 없을 때만 새로 찍힘 — 그 밖엔 옛 판일 수 있음
        try:
            from IPython.display import Image, display
            for f in shots:
                display(Image(filename=os.path.join(folder, f)))
        except Exception:
            pass
    return code


if __name__ == "__main__":
    main()
