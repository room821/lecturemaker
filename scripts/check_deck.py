#!/usr/bin/env python3
"""
교안 형식 검사 — 파이썬 판(표준 라이브러리만, 브라우저 없음).

node 가 없는 실행 환경(ChatGPT 의 코드 실행 등)용. check_deck.mjs 의 글 검사와 같은 항목·같은 말이다.
브라우저로 화면을 재는 검사(잘린 글, 가려진 제목, 수식 넘침)는 하지 않으므로, 마지막 줄의
「교수에게 그대로 전할 검사 결과」도 그렇게 말한다.

    python3 scripts/check_deck.py slides.html
끝 코드: 꼭 고칠 것이 있으면 1, 아니면 0.
"""
import html as _html
import re
import sys

ALLOWED = (
    "https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/",
    "https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/",
    "https://fonts.googleapis.com/css2?",
    "https://fonts.gstatic.com/",
)
EMOJI = re.compile("[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F2FF\U00002B50\U00002B55\U0000231A-\U0000231B\U000023E9-\U000023FA]")
MARKDOWN = re.compile(r"\*\*[^*\n]+\*\*|(?:^|\n)\s*#{1,6}\s|`{3}|(?:^|\n)\s*\[[^\]\n]+\]\([^)\n]+\)")
LEFTOVER = re.compile(r"\((?:이하|위|아래)?\s*(?:기존|원래|이전)\s*내용[^)]*\)|이하\s*(?:기존\s*내용|생략|동일|중략)|\((?:중략|생략|하략)\)|(?:\.{2,}|…)\s*(?:중략|생략|하략)|(?:중략|생략|하략)\s*(?:\.{2,}|…)|\bTODO\b|\bTBD\b|\bFIXME\b|\[(?:여기에|여기|TODO)[^\]]*\]")
# 페디가 장 안 SVG 에서 남기는 것. 나머지는 지워져 그림이 깨진다
SVG_TAGS = {"svg", "path", "rect", "circle", "ellipse", "line", "polyline", "polygon", "g", "text"}
SVG_ATTRS = {"viewbox", "preserveaspectratio", "d", "cx", "cy", "r", "rx", "ry", "x", "y", "x1", "y1", "x2", "y2", "width", "height", "points", "transform",
             "fill", "fill-opacity", "fill-rule", "stroke", "stroke-width", "stroke-opacity", "stroke-linecap", "stroke-linejoin", "stroke-dasharray", "opacity",
             "text-anchor", "dominant-baseline", "font-size", "font-weight", "font-family", "id", "class", "style", "aria-label", "title", "role", "xmlns", "data-tex"}
UNSAFE_TAGS = ["script", "iframe", "object", "embed", "link", "form", "input", "button", "video", "audio", "meta", "base"]
NET = [r"\bfetch\s*\(", r"\bXMLHttpRequest\b", r"\bnew\s+WebSocket\b", r"\bEventSource\b", r"\bsendBeacon\s*\(", r"\bimport\s*\(", r"\bnavigator\.serviceWorker\b", r"\bnew\s+Worker\s*\("]
FILE_NAME = re.compile(r"[^\s]*\.(?:txt|pdf|docx?|hwpx?|pptx?|md|json|html?|png|jpe?g)\b", re.I)


def text(html):
    html = re.sub(r'<aside class="slide-notes"[\s\S]*?</aside>', " ", html)
    html = re.sub(r"<style[\s\S]*?</style>", " ", html)
    html = re.sub(r"<[^>]+>", " ", html)
    html = html.replace("&nbsp;", " ").replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
    return re.sub(r"[ \t]+", " ", html)


def split_slides(html):
    """최상위 section.slide 를 순서대로(class 에 다른 이름이 더 붙어도 장)."""
    out, pos = [], 0
    opener = re.compile(r"<section\b[^>]*>", re.I)
    tag = re.compile(r"</?section\b[^>]*>", re.I)
    while True:
        m = opener.search(html, pos)
        if not m:
            break
        if not re.search(r"""\bclass\s*=\s*["'](?:[^"']*\s)?slide(?:\s[^"']*)?["']""", m.group(0), re.I):
            pos = m.end()
            continue
        depth, end = 1, len(html)
        for t in tag.finditer(html, m.end()):
            depth += -1 if t.group(0)[1] == "/" else 1
            if depth == 0:
                end = t.end()
                break
        out.append((m.group(0), html[m.start():end]))
        pos = end
    return out


def check(html):
    f = []
    add = lambda level, cid, slide, msg: f.append((level, cid, slide, msg))
    slides = split_slides(html)
    if not slides:
        add("blocker", "DECK-1", None, 'section class="slide" 가 없어요. 장마다 <section class="slide" style="width:1920px;height:1080px"> 로 감싸요.')

    urls = set(re.findall(r"""\b(?:src|href|action|poster|data)\s*=\s*["']\s*((?:https?:)?//[^"'\s>]+)""", html, re.I))
    urls |= set(re.findall(r"""@import\s+(?:url\()?["']?((?:https?:)?//[^"')\s]+)""", html, re.I))
    urls |= set(re.findall(r"""url\(\s*["']?((?:https?:)?//[^"')\s]+)""", html, re.I))
    for u in sorted(urls):
        if not u.startswith(ALLOWED):
            add("blocker", "EXT-1", None, f"허용 목록 밖 바깥 주소: {u[:100]} — 학생 화면에서 막혀요.")
    for pat in NET:
        if re.search(pat, html):
            add("blocker", "NET-1", None, f"바깥 데이터 요청 코드({pat}) — 학생 화면에서 막혀요.")

    css = "\n".join(re.findall(r"<style[^>]*>([\s\S]*?)</style>", html, re.I))
    for sel, body in re.findall(r"([^{}]+)\{([^}]*)\}", css):
        sel = sel.strip()
        if re.search(r"display\s*:\s*none", body) and any(re.search(r"(^|\s)\.slide\s*$", s.strip()) and not re.search(r"deck-js|\.is-|\[data-", s) for s in sel.split(",")):
            add("blocker", "DECK-3", None, f"스크립트 없이 장이 숨어요: 「{sel}」 {{ display:none }}. 숨김은 스크립트가 붙이는 표시 아래에서만(html.deck-js .slide).")
    if re.search(r"position\s*:\s*fixed|@import|expression\(", css):
        add("warning", "SEC-1", None, "<style> 에 position:fixed·@import 가 있어요 — 페디가 그 스타일을 지워요. 넘기기 단추도 absolute 로.")

    for i, (open_tag, shtml) in enumerate(slides):
        n = i + 1
        style = (re.search(r'\bstyle\s*=\s*"([^"]*)"', open_tag, re.I) or [None, ""])[1]
        w = re.search(r"width\s*:\s*([\d.]+)px", style)
        h = re.search(r"height\s*:\s*([\d.]+)px", style)
        if not (w and w.group(1) == "1920" and h and h.group(1) == "1080"):
            add("blocker", "DECK-2", n, f"장 크기를 inline style 로 width:1920px;height:1080px 로 적어요(지금 {w.group(1) if w else '없음'}×{h.group(1) if h else '없음'}).")
        if re.search(r"<section\b", shtml[len(open_tag):], re.I):
            add("blocker", "DECK-1", n, "장 안에 section 이 또 있어요. 장은 한 겹으로.")
        body = re.sub(r'<aside class="slide-notes"[\s\S]*?</aside>', "", shtml)
        bad = [t for t in UNSAFE_TAGS if re.search(rf"<{t}\b", body, re.I)]
        if bad:
            add("warning", "SEC-1", n, f"장 안에 {', '.join('<' + b + '>' for b in bad)} — 페디가 지워요." + (" 시각 자료는 figure[data-sim] 과 시각 자료 활동으로." if "iframe" in bad else ""))
        if re.search(r"\son[a-z]+\s*=", body, re.I):
            add("warning", "SEC-1", n, "on… 이벤트 속성 — 페디가 지워요.")
        for src in re.findall(r"""<img\b[^>]*\bsrc\s*=\s*["']([^"']*)["']""", body, re.I):
            if not src.startswith("data:"):
                add("blocker", "ASSET-1", n, f"그림이 파일 안에 없어요: {src[:60]} — data: 주소로 넣거나 SVG 로 그려요.")
        if any(x.strip() for x in re.findall(r'data-tex="[^"]*"[^>]*>([^<]+)<', body)):
            add("warning", "TEX-2", n, "data-tex 요소 속에 글이 있어요. 속은 비워 둬요(페디가 수식을 그림).")
        if re.search(r'data-tex="[^"]*\\ce\{', body):
            add("blocker", "TEX-4", n, "\\ce{…}(mhchem)는 페디에서 그려지지 않아요 — \\mathrm{H_2O} 와 \\rightarrow 로.")
        for tex in re.findall(r'data-tex="([^"]*)"', body):
            # 제어 문자(\f·\t·\b 등)가 있으면 코드로 HTML 을 만들며 역슬래시가 글자로 바뀐 것(\frac → 폼피드+rac). 페디가 그리지 못한다
            # 역슬래시 없는 낱말: 수식에서 세 글자 넘는 라틴 낱말은 명령(\div)이거나 글(\text{})이어야 한다. 아니면 낱자 기울임으로 그려진다
            t = re.sub(r"\\(?:text\w*|math\w+|operatorname|mbox|textrm)\s*\{[^{}]*\}", "", tex.replace("&amp;", "&"))
            t = re.sub(r"\\[A-Za-z]+", "", re.sub(r"\\(?:begin|end)\s*\{[^{}]*\}", "", t))
            w = re.search(r"(?<![A-Za-z])[A-Za-z]{3,}(?![A-Za-z])", t)
            if w:
                word = w.group(0)
                add("blocker", "TEX-6", n, f"수식 속 「{word}」가 낱자 기울임으로 그려져요 — 명령이면 역슬래시를 붙이고, 말이면 \\text{{}} 로. 「{tex[:30]}」")
                break
            if re.search(r"[\x00-\x1f]", tex):
                shown = re.sub(r"[\x00-\x1f]", "?", tex)[:30]
                add("blocker", "TEX-5", n, f"수식이 깨졌어요 「{shown}」 — 역슬래시가 제어 문자로 바뀌었어요. 코드로 HTML 을 만들면 raw 문자열(r'…')이나 역슬래시 두 개로 써요.")
                break
            if re.search("[가-힣]", tex):
                add("warning", "TEX-3", n, f"수식 안 한글 「{tex[:30]}」 — 수식 글꼴(명조)로 그려져요. 한글은 수식 밖 글로.")
                break
        for svg in re.findall(r"<svg\b[\s\S]*?</svg>", body, re.I):
            bad_tags = sorted({t for t in re.findall(r"<([a-zA-Z][\w:-]*)\b", svg) if t.lower() not in SVG_TAGS and t.lower() not in ("title", "desc")})
            bad_attrs = sorted({a for a in re.findall(r"""\s([a-zA-Z][\w:-]*)\s*=\s*["']""", svg) if a.lower() not in SVG_ATTRS and not a.lower().startswith("aria-")})
            if bad_tags or bad_attrs:
                add("blocker", "FIG-1", n, f"페디가 지우는 SVG 요소: {', '.join(['<' + t + '>' for t in bad_tags] + bad_attrs)[:120]} — 화살촉은 polygon 으로, 글은 <text> 하나에 한 줄로, 그라데이션·defs·use 없이.")
                break
        for svg in re.findall(r"<svg\b[\s\S]*?</svg>", body, re.I):  # 그림이 viewBox 틀 밖으로 나가면 잘린다
            vb = re.search(r'viewBox="\s*([-\d.]+)[\s,]+([-\d.]+)[\s,]+([\d.]+)[\s,]+([\d.]+)\s*"', svg)
            if not vb or "transform=" in svg:
                continue
            x0, y0, w, h = map(float, vb.groups())
            out = []
            def chk(v, lo, hi, what):
                if v < lo - 2 or v > hi + 2:
                    out.append(f"{what} {round(v)}")
            for tag, attrs, inner in re.findall(r"<(line|rect|circle|ellipse|text)\b([^>]*)>([^<]*)", svg):
                def at(k):
                    r = re.search(r'\s' + k + r'="([-\d.]+)"', attrs)
                    return float(r.group(1)) if r else None
                for k in ("x", "x1", "x2", "cx"):
                    if at(k) is not None: chk(at(k), x0, x0 + w, k + "=")
                for k in ("y", "y1", "y2", "cy"):
                    if at(k) is not None: chk(at(k), y0, y0 + h, k + "=")
                if tag == "text" and at("x") is not None and inner.strip():
                    fs = at("font-size") or 16
                    tw = sum(fs if re.match(r"[ᄀ-ᇿ㄰-㆏가-힣぀-ヿ一-鿿]", c) else 0.56 * fs for c in re.sub(r"&(?:#\d+|#x[\da-fA-F]+|\w+);", "_", inner.strip()))
                    anc = (re.search(r'text-anchor="(\w+)"', attrs) or [None, "start"])[1]
                    x = at("x")
                    l, r = (x - tw, x) if anc == "end" else ((x - tw / 2, x + tw / 2) if anc == "middle" else (x, x + tw))
                    # 세로: y 는 바닥선. 브라우저는 글자 상자(위로 약 0.9em, 아래로 0.25em)가 틀 안인지 잰다
                    y = at("y") or 0.0
                    if l < x0 - 4 or r > x0 + w + 4 or y - 0.9 * fs < y0 or y + 0.25 * fs > y0 + h:
                        out.append(f"글 「{inner.strip()[:12]}」")
            for pts in re.findall(r'points="([^"]+)"', svg):
                v = [float(z) for z in re.split(r"[\s,]+", pts.strip()) if z]
                for i in range(0, len(v) - 1, 2):
                    chk(v[i], x0, x0 + w, "점 x"); chk(v[i + 1], y0, y0 + h, "점 y")
            if out:
                uniq = list(dict.fromkeys(out))[:4]
                add("blocker", "FIG-2", n, f"그림이 틀(viewBox {w:g}×{h:g}) 밖으로 나가 잘려요: {', '.join(uniq)} — 좌표를 틀 안으로 줄이거나 viewBox 를 넓혀요.")
                break
        # 브라우저 없이 어림하는 높이. 본문 칸은 약 850px
        no_svg = re.sub(r"<svg\b[\s\S]*?</svg>", "", body, flags=re.I)
        svg_h = 0
        for attrs in re.findall(r"<svg\b([^>]*)>", body, re.I):
            hh = re.search(r'height="(\d+)(?:px)?"', attrs)
            vb = re.search(r'viewBox="[\d.\s-]+?\s([\d.]+)\s([\d.]+)"', attrs)
            svg_h += int(hh.group(1)) if hh else (min(640, 1700 * float(vb.group(2)) / float(vb.group(1))) if vb else 500)
        est = 110 + svg_h + len(re.findall(r"<div\b[^>]*data-tex=", no_svg, re.I)) * 170 + len(re.findall(r"<li\b", no_svg, re.I)) * 62 \
            + len(re.findall(r"<tr\b", no_svg, re.I)) * 66 + len(re.findall(r"<(?:p|h3)\b", no_svg, re.I)) * 60
        # 빌더가 찍은 교안은 장 종류별로 넘침을 정확히 쟀다 — 세로로 쌓는 어림은 2단(그림+설명) 장을 넘친다고 잘못 봄
        if est > 900 and 'name="generator" content="phedy build_deck"' not in html:
            add("warning", "LAY-9", n, f"내용이 많아 넘칠 수 있어요(어림 높이 {round(est)}px, 본문 칸 약 850px). 그림·글을 줄이거나 장을 나눠요.")
        t = text(body)
        fn = FILE_NAME.search(t)
        if fn and re.search(r"[\w가-힣)-]\.(?:txt|pdf|docx?|hwpx?|pptx?|md|json|html?|png|jpe?g)\b", t, re.I):
            add("warning", "TXT-4", n, f"파일 이름이 화면에 보여요 「{fn.group(0)[:40]}」 — 출처는 교재·노트 이름으로.")
        if re.search(r"\$[^$\n]{1,200}\$", t):
            add("blocker", "TEX-1", n, '$…$ 수식이 글자로 남아 있어요. <span data-tex="…"></span> 으로.')
        md = MARKDOWN.search(t)
        if md:
            add("blocker", "TXT-2", n, f"마크다운 기호가 글자로 보여요: 「{md.group(0).strip()[:30]}」")
        left = LEFTOVER.search(t)
        if left:
            add("blocker", "TXT-1", n, f"편집 흔적: 「{left.group(0)}」")
        emo = EMOJI.search(t)
        if emo:
            add("warning", "TXT-3", n, f"이모지 「{emo.group(0)}」 — 글이나 도형으로.")
        for px in re.findall(r"font-size\s*:\s*([\d.]+)px", body):
            if float(px) < 24:
                add("warning", "LAY-2", n, f"글자 {px}px — 24px 이상으로.")
                break
        strong = len(re.findall(r"<(?:strong|b)\b", body))
        if strong > 6:
            add("warning", "AI-1", n, f"굵은 글씨 {strong}곳 — 한 장에 꼭 필요한 몇 곳만.")
    if re.search(r"linear-gradient|radial-gradient", css):
        add("warning", "AI-2", None, "그라데이션이 있어요 — 뜻이 없으면 빼요.")
    # 쪽째 그림: 글 없이 그림 한 장만 든 장 — 원본 쪽·슬라이드를 통째로 찍어 넣은 것. 글이 그림 속에 갇혀 읽기·검색·빈칸이 안 된다
    bare = []
    for i, (_, shtml) in enumerate(slides):
        body = re.sub(r'<aside class="slide-notes"[\s\S]*?</aside>', "", shtml)
        if re.search(r"<img\b", body, re.I) and len(re.sub(r"\s", "", text(body))) <= 3:
            bare.append(i + 1)
    if bare:
        many = len(bare) >= 3 or len(bare) >= 0.25 * max(len(slides), 1)
        add("blocker" if many else "warning", "PAGE-1", None if many else bare[0],
            f"글 없이 그림만 있는 장 {len(bare)}개({', '.join(map(str, bare[:8]))}{'…' if len(bare) > 8 else ''}장) — 원본 쪽을 통째로 넣었으면 글이 그림 속에 갇혀 학생 화면에서 읽기·검색·빈칸이 안 되고 작은 글이 뭉개져요. 글은 장 제목·본문으로 다시 쓰고, 그림만 잘라 넣어요(그대로 옮기기도 같아요).")
    # 설명 없는 장: 제목·머리말·표·그림·SVG·식을 빼면 글이 80자 안 남는 장. 수업 뒤 혼자 넘겨 보면 용어 목록만 남는다
    def prose_len(shtml):
        s = re.sub(r'<aside class="slide-notes"[\s\S]*?</aside>', " ", shtml)
        for pat in (r"<table\b[\s\S]*?</table>", r"<svg\b[\s\S]*?</svg>", r"<h[1-3]\b[\s\S]*?</h[1-3]>",
                    r'<(div|header|footer)\b[^>]*class="(?:top|foot|kicker)"[^>]*>[\s\S]*?</\1>',
                    r"<header\b[\s\S]*?</header>", r"<footer\b[\s\S]*?</footer>", r"<span data-tex[^>]*>[\s\S]*?</span>"):
            s = re.sub(pat, " ", s)
        return len(re.sub(r"\s", "", text(s)))
    # 표지·한 문장·문제·단원·쉬는 시간·정리 장은 원래 짧다(빌더 class k-…) — 설명 장만 센다
    short_kind = re.compile(r'<section\b[^>]*class="[^"]*\bk-(?:cover|statement|question|section|break|summary)\b')
    mid = [i for i in range(2, len(slides)) if not short_kind.match(slides[i - 1][1])]
    thin = [i for i in mid if prose_len(slides[i - 1][1]) < 80]
    # 옮길 문장은 그 장 원고에 이미 있다(원칙 3: 원고 먼저, 화면은 줄여 옮김) — 까닭을 말하는 문장을 먼저 짚는다(경고만으로는 그대로 냄)
    def from_script(shtml):
        m = re.search(r'<aside class="slide-notes"[^>]*>([\s\S]*?)</aside>', shtml)
        sc = _html.unescape(m.group(1)).split("원고:", 1) if m else []
        if len(sc) < 2:
            return ""
        sents = [x.strip() for x in re.split(r"(?<=[.?!다요])\s+", sc[1]) if len(x.strip()) >= 15]
        tell = [x for x in sents if not re.search(r"[?？]$|세요[.!]?$|봅시다[.!]?$|봐요[.!]?$", x)]  # 발문·권유는 노트 몫
        why = [x for x in tell if re.search(r"므로|때문|까닭|그래서|이라서|라서|니까|\bbecause\b|\bso\b", x)]
        pick = (why or sorted(tell, key=len, reverse=True) or [""])[0]
        return pick[:70] + ("…" if len(pick) > 70 else "")
    if mid and len(thin) >= 0.3 * len(mid):
        hint = [(i, from_script(slides[i - 1][1])) for i in thin]
        hint = [f"{i}장 원고의 「{t}」" for i, t in hint if t][:3]
        add("warning", "EXPL-1", None,
            f"설명 글이 80자도 안 되는 장 {len(thin)}/{len(mid)}개({', '.join(map(str, thin[:10]))}{'…' if len(thin) > 10 else ''}장) — 학생은 수업 뒤 노트 없이 장만 넘겨 봐요. 표·그림·용어만 있으면 외울 목록만 남아요. 개념 장마다 무엇인지·왜 그런지·앞 장과 어떻게 이어지는지를 화면에 2~4줄로, 표·그림 장은 거기서 읽어 낼 것을 한두 줄로 써요."
            + (f" 옮길 문장은 그 장 원고에 있어요: {' / '.join(hint)} — 이런 문장을 줄여 결론 줄(lead)·해설(notes)로." if hint else ""))
    shown = text("".join(re.sub(r'<aside class="slide-notes"[\s\S]*?</aside>', "", s) for _, s in slides))
    m = re.search(r"PDF\s*\d+\s*(?:[–~-]\s*\d+\s*)?쪽", shown)
    if m:
        add("warning", "SRC-2", None, f"화면에 「{m.group(0)}」 — 학생이 보는 쪽 번호는 책에 찍힌 쪽으로 적어요. 다르면 PDF 쪽은 노트에만(「교재 37쪽(PDF 43쪽)」).")
    if re.search(r"box-shadow\s*:\s*(?!none)", css):
        add("warning", "AI-2", None, "그림자(box-shadow)가 있어요 — 뜻이 없으면 빼요.")
    return len(slides), f


def main():
    if len(sys.argv) < 2:
        print("Usage: python3 scripts/check_deck.py <slides.html>", file=sys.stderr)
        sys.exit(2)
    with open(sys.argv[1], encoding="utf-8") as fh:
        html = fh.read()
    n, findings = check(html)
    # 크기: 페디는 올릴 때 data: 그림을 그림 저장소로 옮기고, 장에 남는 글·SVG 는 장마다 64KB 까지 받는다
    data_re = r"data:image/[\w+.-]+;base64,[A-Za-z0-9+/=]+"
    imgs = [round(len(m) * 3 / 4) for m in re.findall(r"data:image/[\w+.-]+;base64,([A-Za-z0-9+/=]+)", html)]
    secs = re.findall(r'<section\b[^>]*class="[^"]*\bslide\b[^"]*"[\s\S]*?</section>', html)
    for i, sec in enumerate(secs, 1):
        kb = len(re.sub(r'<aside class="slide-notes">[\s\S]*?</aside>', "", re.sub(data_re, "", sec), count=1).encode("utf-8")) / 1024
        if kb > 64:
            findings.append(("warning", "SIZE-2", i, f"장의 글·SVG 가 {round(kb)}KB — 페디는 장마다 64KB 까지 받아요. 원본 그림을 선으로 따라 그렸으면 원본 그림(data: WebP)으로 바꿔요."))
    for b in imgs:
        if b > 300 * 1024:
            findings.append(("warning", "SIZE-1", None, f"그림 하나가 {round(b / 1024)}KB — 긴 변 1600px 이하 WebP 로 줄여요."))
    # 보여 주는 장(그림·사진·그래프·표)은 세기만 한다. 무엇을 보여 줄지는 모델이 내용을 보고 정한다
    show = [1 if re.search(r"<(?:svg|img|table)\b", re.sub(r'<aside class="slide-notes">[\s\S]*?</aside>', "", sec), re.I)
            or re.match(r'<section\b[^>]*class="[^"]*\bk-(?:map|process|formula|derive|pair|code|timeline|cause)\b', sec) else 0 for sec in secs]
    body = show[1:-1] if len(show) > 2 else show
    # 묻고 답하는 장·절 나눔은 글만 있어도 흐름을 끊는다 — 이어진 글 장으로 세지 않는다(보여 주는 장 수에는 안 넣음)
    pause = [1 if re.match(r'<section\b[^>]*class="[^"]*\bk-(?:question|answer|section)\b', sec) else 0 for sec in secs]
    pause = pause[1:-1] if len(pause) > 2 else pause
    run, best, best_end = 0, 0, 0
    for i, x in enumerate(body):
        run = 0 if x or pause[i] else run + 1
        if run > best:
            best, best_end = run, i + 2
    if body and sum(body) < 0.4 * len(body):
        findings.append(("warning", "SHOW-1", None, f"보여 주는 장(그림·사진·그래프·표)이 본문 {len(body)}장 중 {sum(body)}장 — 절반 안팎이 되게 글 목록 장을 그림이나 표로 바꿔요."))
    if best > 2:
        findings.append(("warning", "SHOW-2", None, f"글만 있는 장이 {best_end - best + 1}~{best_end}장 {best}장 이어져요 — 그 사이에 보여 주는 장을 넣어요."))
    print(f"보여 주는 장 {sum(body)}/{len(body)}(본문), 글만 있는 장 최대 {best}장 연속, 사진·도판(data: 그림) {len(imgs)}개")
    print(f"파일 {len(html.encode('utf-8')) / 1048576:.1f}MB · 담은 그림 {len(imgs)}개(합계 {round(sum(imgs) / 1024)}KB, 가장 큰 것 {round(max(imgs + [0]) / 1024)}KB)")
    # 빌더를 건너뛴 교안: 원고·넘침·빈 곳 검사를 안 거쳤다. 검사가 깐깐해지자 AI 가 「직접 쓰는 길」로 빠진다
    direct = None
    if 'name="generator" content="phedy build_deck"' not in html:
        m = re.search(r'<meta\s+name="deck-path"\s+content="([^"]*)"', html)
        if not m or len(m.group(1).strip()) < 6:
            findings.append(("warning", "PATH-1", None, '빌더(build_deck.py)로 찍지 않은 교안이에요. 코드를 돌릴 수 있으면 deck.json 을 빌더로 통과시켜요 — 빌더 오류는 고쳐서 통과시키고, 통과가 어렵다고 직접 쓰는 길로 옮기지 않아요. 코드 실행이 안 되거나 교수가 직접 그렇게 말했으면 <meta name="deck-path" content="직접: 까닭(교수 말 그대로 또는 「코드 실행 안 됨」)"> 을 넣어요.'))
        else:
            direct = m.group(1).strip()
    blockers = [x for x in findings if x[0] == "blocker"]
    print(f"장 {n}개, 꼭 고칠 것 {len(blockers)}, 살펴볼 것 {len(findings) - len(blockers)}")
    for level, cid, slide, msg in findings:
        print(f"{'[꼭]' if level == 'blocker' else '[경고]'} {cid}{f' {slide}장' if slide else ''}: {msg}")
    say = ("아직 고칠 곳이 있어요(위 [꼭] 항목). 고친 뒤 다시 검사해요." if blockers else
           "형식 검사는 통과했어요. 화면 검사는 이 환경에서 못 했어요 — 페디에 올린 뒤 미리 보기에서 잘린 글이 없는지 봐 주세요(페디가 잘린 글을 찾아 알려 줘요).")
    # 남긴 경고도 교수에게 간다(고치지 않고 넘긴 것을 「통과」 한 줄이 덮지 않게)
    left = [f"{str(sl) + '장 ' if sl else ''}{msg.split(' — ')[0]}" for lv, cid, sl, msg in findings if lv == "warning"]
    if not blockers and left:
        say += f" 다만 살펴볼 곳이 {len(left)}곳 남았어요: {' / '.join(left[:3])}{' 외' if len(left) > 3 else ''}."
    if not blockers and any(cid.startswith("SHOW") for _, cid, _, _ in findings):
        print("[다시] SHOW 경고는 넘기지 말고 고친 뒤 다시 검사해요 — 이어진 글 장 하나를 표·연표·그림으로 바꾸면 돼요.")
    todos = len(re.findall(r'<div class="todo"', html))
    if todos:
        say += f" 사진·도판 {len(imgs)}장, 그림 자리 {todos}곳은 아직 비었어요 — 넣을 그림을 받아야 해요."
    elif not imgs:
        print("[참고] PHOTO-0: 사진·도판이 0장이에요. 실물·사료·책·작품·인물·지도·표본·장비가 나오는 장(분포를 말하는 장이면 지도)이 있으면 먼저 공개 소장처에서 찾아 img 로, 못 받으면 figure.todo 에 src·license 로 두고 다시 찍어요. 찾지도 못했으면 계획표 바로 아래 「넣지 못한 그림:」 줄에 그 장 번호와 정확한 자료 이름·소장처를 적어요(「(n)장 (자료 이름)((소장처))」). 장 번호 없이 자료 이름만 적으면 교수가 어디에 넣을지 몰라요.")
        say += " 사진·도판은 0장이에요(그림은 모두 직접 그린 것과 표)."
    if direct and not blockers:
        say += f" 이 교안은 빌더 검사(원고·넘침·빈 곳)를 거치지 않았어요 — {direct}."
    print(f"\n교수에게 그대로 전할 검사 결과: 「{say}」")
    sys.exit(1 if blockers else 0)


if __name__ == "__main__":
    main()
