#!/usr/bin/env python3
"""
교수 PPT·PDF 에 든 그림을 장(쪽)마다 꺼내 교안에 담을 크기로 줄인다.

원본 그림은 다시 그리지 않고 그대로 담는다(형식 7절). 이 스크립트는 그 그림을
긴 변 1600px 이하 WebP(품질 80)로 줄여 media/ 에 두고, 어느 장(쪽)에 있었는지 index.json 에 적는다.

    python3 scripts/extract_media.py 원본.pptx --out media
    python3 scripts/extract_media.py 교재.pdf --out media      (poppler 의 pdfimages 가 있으면)

교안 HTML 에는 <img src="data:image/webp;base64,…"> 로 넣는다(--data 를 주면 index.json 에 data: 주소까지 적음).
어느 그림을 어느 장에 쓸지는 고르지 않는다 — 교안을 만드는 쪽이 원본을 보고 고른다.

필요한 것: Pillow(PIL). PDF 는 pdfimages(poppler-utils).
"""
import argparse
import base64
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

try:
    from PIL import Image
except ImportError:
    sys.exit("Pillow 가 필요해요: pip install pillow")

MAX_SIDE = 1600
QUALITY = 80


def shrink(raw):
    """그림 바이트 → (WebP 바이트, 폭, 높이). 읽을 수 없는 형식(EMF·WMF 등)은 None. 어느 그림을 쓸지는 고르지 않는다(교안을 만드는 쪽이 고름)."""
    try:
        im = Image.open(io.BytesIO(raw))
        im.load()
    except Exception:
        return None
    if im.mode not in ("RGB", "RGBA"):
        im = im.convert("RGBA" if "A" in im.getbands() or im.mode == "P" else "RGB")
    im.thumbnail((MAX_SIDE, MAX_SIDE))
    out = io.BytesIO()
    im.save(out, "WEBP", quality=QUALITY, method=6)
    return out.getvalue(), im.size[0], im.size[1]


def pptx_images(path):
    """장 순서대로 [(장 번호, 그림 바이트, 원래 이름)]."""
    z = zipfile.ZipFile(path)
    rels = z.read("ppt/_rels/presentation.xml.rels").decode("utf8")
    rid_target = dict(re.findall(r'Id="([^"]+)"[^>]*Target="([^"]+)"', rels))
    rid_target.update({a: b for b, a in re.findall(r'Target="([^"]+)"[^>]*Id="([^"]+)"', rels)})
    pres = z.read("ppt/presentation.xml").decode("utf8")
    order = [rid_target[r] for r in re.findall(r'<p:sldId\b[^>]*r:id="([^"]+)"', pres) if r in rid_target]
    found = []
    for n, target in enumerate(order, 1):
        slide = "ppt/" + target.lstrip("/").replace("ppt/", "")
        rel = os.path.join(os.path.dirname(slide), "_rels", os.path.basename(slide) + ".rels")
        if rel not in z.namelist():
            continue
        xml = z.read(slide).decode("utf8")
        srels = dict(re.findall(r'Id="([^"]+)"[^>]*Target="([^"]+)"', z.read(rel).decode("utf8")))
        # 장 안에 실제로 놓인 순서(blip 이 나오는 순서)대로
        for rid in re.findall(r'r:embed="([^"]+)"', xml):
            t = srels.get(rid)
            if not t or "media/" not in t:
                continue
            media = os.path.normpath(os.path.join(os.path.dirname(slide), t)).replace("\\", "/")
            if media in z.namelist():
                found.append((n, z.read(media), os.path.basename(media)))
    return found


def pdf_images(path):
    """쪽 순서대로 [(쪽 번호, 그림 바이트, 원래 이름)] — pdfimages 사용(PyMuPDF 가 없을 때만)."""
    if not shutil.which("pdfimages"):
        sys.exit("PDF 그림 꺼내기에는 PyMuPDF(pip install pymupdf)나 pdfimages(poppler-utils)가 필요해요.")
    tmp = tempfile.mkdtemp()
    subprocess.run(["pdfimages", "-png", "-p", path, os.path.join(tmp, "i")], check=True)
    found = []
    for f in sorted(os.listdir(tmp)):
        m = re.match(r"i-(\d+)-(\d+)\.png$", f)
        if m:
            with open(os.path.join(tmp, f), "rb") as fh:
                found.append((int(m.group(1)), fh.read(), f))
    shutil.rmtree(tmp, ignore_errors=True)
    return found


def parse_pages(spec, n):
    """「41-64,70」 → {41..64, 70}. 비면 모든 쪽."""
    if not spec:
        return set(range(1, n + 1))
    out = set()
    for part in spec.split(","):
        a, _, b = part.strip().partition("-")
        lo, hi = int(a), int(b or a)
        out.update(range(max(1, lo), min(n, hi) + 1))
    return out


def text_state(text):
    """쪽 글자층 상태: ok / broken(글꼴 대응이 깨져 한자·기호로 나옴) / none(스캔·사진·글자가 그림인 쪽)."""
    chars = [c for c in text if not c.isspace()]
    if len(chars) < 20:
        return "none"
    hangul = sum(1 for c in chars if "\uac00" <= c <= "\ud7a3")
    latin = sum(1 for c in chars if c.isascii() and c.isalnum())
    odd = sum(1 for c in chars if "\u4e00" <= c <= "\u9fff" or "\ue000" <= c <= "\uf8ff" or "\u0100" <= c <= "\u024f" or "\u0600" <= c <= "\u06ff")
    return "broken" if odd > 0.3 * (hangul + latin + odd) else "ok"


def _area(r):
    return 0.0 if r.is_empty else r.width * r.height


def render(page, rect, fitz, scale=2.0):
    pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), clip=rect, alpha=False)
    return pix.tobytes("png")


def cluster_rects(rects, fitz, gap=12):
    """가까운 선·도형 상자를 묶어 그림 영역으로(PyMuPDF 판과 상관없이 같은 결과)."""
    # 가로·세로 줄은 높이(너비)가 0 이라 PyMuPDF 가 빈 사각형으로 보고 묶지 않는다 — 1pt 두께를 준다
    boxes = []
    for r in rects:
        r = fitz.Rect(r)
        if r.width + r.height <= 0:
            continue
        boxes.append(fitz.Rect(r.x0 - 1, r.y0 - 1, r.x1 + 1, r.y1 + 1))
    merged = True
    while merged:
        merged = False
        out = []
        for b in boxes:
            grown = fitz.Rect(b.x0 - gap, b.y0 - gap, b.x1 + gap, b.y1 + gap)
            for o in out:
                if grown.intersects(o):
                    o.include_rect(b)
                    merged = True
                    break
            else:
                out.append(fitz.Rect(b))
        boxes = out
    return boxes


def drawing_kind(paths, rect):
    """선이 모인 영역이 그림인지 가린다: box(글 상자 배경 사각형뿐) / table(가로·세로 줄뿐) / figure."""
    items, big_fill = [], 0.0
    for d in paths:
        c = d["rect"]
        if rect.contains(((c.x0 + c.x1) / 2, (c.y0 + c.y1) / 2)):
            if d.get("fill") is not None and c.width * c.height >= 0.6 * rect.width * rect.height:
                big_fill = c.width * c.height  # 영역 대부분을 덮는 배경 사각형
                continue
            items.extend(d["items"])
    if not items:
        return "box"
    ops = [it[0] for it in items]
    if all(o in ("re", "qu") for o in ops) and len(ops) <= 4:
        return "box"
    def straight(it):
        if it[0] == "l":
            a, b = it[1], it[2]
            return abs(a.x - b.x) < 0.5 or abs(a.y - b.y) < 0.5
        return it[0] == "re"
    if all(straight(it) for it in items):
        # 색 배경 위에 줄만 있으면 글 상자(빈칸 밑줄)다. 배경 없이 줄로 짠 것이 표
        return "box" if big_fill else "table"
    return "figure"


def para_blocks(page, rect, fitz):
    """rect 와 겹치는 교재 본문 글 문단(줄 2개 이상, 글자 40자 이상 — 그림 속 이름표·눈금은 짧은 한 줄이라 아님).
    문단을 감싼 색 바탕 상자(교재의 설명 상자)가 있으면 그 상자까지 문단으로 본다. 돌려주는 것: [(상자 Rect, 글 앞부분)]"""
    fills = [d["rect"] for d in page.get_drawings() if d.get("fill") is not None]
    # 줄 단위로 모은다: 교재 PDF 는 문단의 줄마다 블록이 따로인 일이 많다(상자 안 줄 셋이 블록 셋)
    rows = []
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            t = "".join(s["text"] for s in l["spans"]).strip()
            if t:
                rows.append([fitz.Rect(l["bbox"]), [t], 1])
    rows.sort(key=lambda x: x[0].y0)
    groups = []
    for r, t, n in rows:  # 위아래로 붙고(줄 높이 1.2배 안) 가로로 겹치는 줄을 한 문단으로
        for g in groups:
            gap = r.y0 - g[0].y1
            if -2 < gap < 1.2 * max(r.height, 1) and min(r.x1, g[0].x1) > max(r.x0, g[0].x0):
                g[0] = g[0] | r
                g[1] += t
                g[2] += 1
                break
        else:
            groups.append([fitz.Rect(r), list(t), n])
    out = []
    for r, ts, n in groups:
        text = " ".join(ts)
        wide = r.width >= 0.25 * page.rect.width  # 그림 속 이름표·눈금 줄은 짧다
        if n < 2 or len(text.replace(" ", "")) < 40 or not wide:
            continue
        if _area(r & rect) < 0.3 * _area(r):
            continue
        for f in fills:  # 문단을 감싼 바탕 상자(문단보다 너무 크지 않은 것)
            if f.contains(r) and _area(f) <= 4 * _area(r):
                r = r | f
        out.append((r, text[:40]))
    return out


def trim_paras(rect, paras, fitz, margin=6):
    """그림 영역에서 글 문단을 뺀다: 문단마다 그 위·아래·왼쪽·오른쪽 가운데 가장 넓게 남는 쪽만 남김.
    문단이 그림 한가운데 있어 남는 것이 원래의 25% 아래면 None(빼지 못함 — 알리기만)."""
    r = fitz.Rect(rect)
    for b, _ in paras:
        if not (r & b).width or not (r & b).height:
            continue
        cands = [fitz.Rect(r.x0, r.y0, r.x1, b.y0 - margin), fitz.Rect(r.x0, b.y1 + margin, r.x1, r.y1),
                 fitz.Rect(r.x0, r.y0, b.x0 - margin, r.y1), fitz.Rect(b.x1 + margin, r.y0, r.x1, r.y1)]
        cands = [c for c in cands if c.width > 0 and c.height > 0]
        if not cands:
            return None
        r = max(cands, key=_area)
    return r if _area(r) >= 0.25 * _area(rect) else None


def tighten(page, rect, fitz):
    """문단을 뺀 뒤 남은 영역을 그 안의 선·도형·글자에 맞춰 좁힌다(빼낸 상자 폭만큼 빈 곳이 남으면 「읽히는 최소 폭」이 부풀어 오름)."""
    inside = [d["rect"] for d in page.get_drawings() if rect.contains(((d["rect"].x0 + d["rect"].x1) / 2, (d["rect"].y0 + d["rect"].y1) / 2))]
    inside += [fitz.Rect(w[:4]) for w in page.get_text("words", clip=rect) if w[4].strip()]
    inside = [r & rect for r in inside if r.width + r.height > 0]
    if not inside:
        return rect
    out = fitz.Rect(inside[0])
    for r in inside[1:]:
        out |= r
    out = fitz.Rect(out.x0 - 2, out.y0 - 2, out.x1 + 2, out.y1 + 2) & rect
    return out if _area(out) > 0.1 * _area(rect) else rect


def frac_box(rect, page):
    W, H = page.rect.width or 1, page.rect.height or 1
    return [round(rect.x0 / W, 3), round(rect.y0 / H, 3), round(rect.x1 / W, 3), round(rect.y1 / H, 3)]


def pdf_figures(path, pages_spec):
    """PyMuPDF 로 쪽마다 그림을 찾는다.
    - 넣은 그림(사진 등): 자리 그대로 잘라 낸다. 여러 쪽에 되풀이되는 작은 그림(로고·머리 띠)은 뺀다.
    - 선으로 그린 그림(교재의 도식·그래프 대부분): 선이 모인 영역을 잘라 낸다. 그림 번호·설명 글은 영역 밖이라 같이 오지 않는다.
    - 줄로 된 표는 「table」로 표시해 꺼낸다(index.json 의 from). 글 상자 배경 사각형은 뺀다.
    - 쪽 전체가 한 장의 그림(스캔·폰 사진·그림으로 저장한 슬라이드)이면 그림을 꺼내지 않고 「scan」으로 적는다 — 쪽을 보고 --crop 으로 자른다.
    돌려주는 것: ([(쪽, png 바이트, 이름)], {쪽: 상태})"""
    import fitz
    doc = fitz.open(path)
    want = parse_pages(pages_spec, doc.page_count)
    xref_pages = {}
    for pno in want:
        for info in doc[pno - 1].get_image_info(xrefs=True):
            xref_pages.setdefault(info.get("xref"), set()).add(pno)
    found, states = [], {}
    for pno in sorted(want):
        page = doc[pno - 1]
        area = page.rect.width * page.rect.height
        st = {"text": text_state(page.get_text()), "scan": False, "figures": 0}
        if st["text"] == "ok":  # 빌더가 화면 숫자를 교과서 글과 대조(build_deck textbook_checks)
            st["body"] = re.sub(r"\s+", " ", page.get_text()).strip()
        rects = []
        for info in page.get_image_info(xrefs=True):
            r = fitz.Rect(info["bbox"]) & page.rect
            if r.is_empty:
                continue
            if r.width * r.height > 0.6 * area:
                st["scan"] = True
                continue
            small = r.width < 60 or r.height < 40 or r.width * r.height < 0.02 * area
            repeated = len(xref_pages.get(info.get("xref"), ())) >= 3 and r.width * r.height < 0.15 * area
            if small or repeated:
                continue
            rects.append((r, "img"))
        if not st["scan"]:
            paths = page.get_drawings()
            clusters = cluster_rects([d["rect"] for d in paths], fitz)
            for r in clusters:
                r = fitz.Rect(r) & page.rect
                if r.width < 80 or r.height < 50 or r.width * r.height < 0.03 * area or r.width * r.height > 0.9 * area:
                    continue
                kind = drawing_kind(paths, r)
                if kind == "box":  # 글 상자 배경은 그림이 아니다
                    continue
                rects.append((r, "fig" if kind == "figure" else "table"))
        merged = []
        for r, kind in sorted(rects, key=lambda x: -x[0].width * x[0].height):
            if any(_area(fitz.Rect(m) & r) > 0.5 * _area(r) for m, _ in merged):
                continue
            merged.append((r, kind))
        merged.sort(key=lambda x: (x[0].y0, x[0].x0))
        for k, (r, kind) in enumerate(merged, 1):
            # 선 그림 옆에 붙은 교재 설명 상자(색 바탕 문단)가 같이 묶이면 그림만 남긴다
            paras = para_blocks(page, r, fitz) if kind == "fig" else []  # 표는 칸 글이 줄로 모여 문단처럼 보이므로 빼지 않음
            if paras:
                t = trim_paras(r, paras, fitz)
                if t is None:
                    st.setdefault("text_mixed", {})[f"p{pno}-{kind}{k}"] = [p[1] for p in paras]
                else:
                    r = tighten(page, t, fitz)
            pad = fitz.Rect(r.x0 - 4, r.y0 - 4, r.x1 + 4, r.y1 + 4) & page.rect
            # table: 교재 표를 그림으로 뜬 것. 보통은 HTML 표로 다시 짜고, 교수가 「표 그대로」라 하면 이것을 쓴다
            name = f"p{pno}-{kind}{k}"
            need = min_show_px(page, pad)
            # 크게 띄워야 읽히는 그림은 그 폭만큼 촘촘히 뜬다(늘려 띄워 흐려지지 않게)
            found.append((pno, render(page, pad, fitz, max(2.0, min(4.0, (need or 0) / pad.width))), name))
            if need:
                st.setdefault("show_min_px", {})[name] = need
            tb = text_boxes(page, pad)
            if tb:
                st.setdefault("text_boxes", {})[name] = tb
            st.setdefault("boxes", {})[name] = frac_box(pad, page)  # 쪽 안 자리(0~1) — 빌더가 더 잘게 자를 --crop 을 계산
        st["figures"] = len(merged)
        states[pno] = st
    return found, states


def text_boxes(page, rect):
    """그림 안 글자 자리(그림 폭·높이에 대한 0~1 비율 [x0, y0, x1, y1]). 빌더가 번호 표지를 글자 위에 얹지 않게 쓴다
    (표지가 그림 속 글자를 가리지 않게). 글자층이 깨진 교재도 글자 상자 자리는 맞고, 글자를 선으로 그린 교재는 작은 채운 도형으로 잰다."""
    W, H = rect.width or 1, rect.height or 1
    boxes = [w[:4] for w in page.get_text("words", clip=rect) if w[4].strip()]
    boxes += [tuple(d["rect"]) for d in page.get_drawings()
              if d.get("fill") is not None and 1 < d["rect"].height < 12 and d["rect"].width < 12 and rect.contains(d["rect"])]
    out = []
    for x0, y0, x1, y1 in boxes:
        b = [round(max(0, (x0 - rect.x0) / W), 3), round(max(0, (y0 - rect.y0) / H), 3),
             round(min(1, (x1 - rect.x0) / W), 3), round(min(1, (y1 - rect.y0) / H), 3)]
        if b[2] > b[0] and b[3] > b[1]:
            out.append(b)
    return out[:400]


def min_show_px(page, rect):
    """그림 속 글자가 1920 화면에서 읽히려면(대문자 높이 17px ≈ 24px 글자) 그림을 몇 px 폭 이상으로 띄워야 하나.
    글자층이 있으면 글자 크기로, 글자를 선으로 그린 교재(대부분)면 작은 채운 도형(글자 모양)의 높이로 잰다.
    글자가 거의 없는 그림은 None."""
    import statistics
    hs = [s["size"] * 0.7 for b in page.get_text("dict", clip=rect)["blocks"] for l in b.get("lines", []) for s in l["spans"] if s["text"].strip()]
    if len(hs) < 5:
        hs = [d["rect"].height for d in page.get_drawings()
              if d.get("fill") is not None and 1 < d["rect"].height < 12 and d["rect"].width < 12 and rect.contains(d["rect"])]
    if len(hs) < 20:
        return None
    return int(17 * rect.width / statistics.median(hs) + 0.5)


REASON = re.compile(r"(므로|때문|따라서|그 결과|그래서|왜냐하면|이유는|까닭|(으)?로 인해|에 의해|일 뿐)")


def textbook_reasons(path, pages_spec, states):
    """교재가 「왜」를 설명한 문장(~므로·~때문에·따라서 …)을 쪽마다 뽑는다. 글자층이 깨진 쪽은 건너뛴다.
    빌더가 덱 화면 글과 대조해 빠진 까닭을 알린다 — 교재 옮기기를 막으면 덱이 짧아지며 교재의 까닭까지 빠진다.
    예제·수치·표는 뽑지 않는다(학생은 교재가 있다)."""
    import fitz
    doc = fitz.open(path)
    out, seen = [], set()
    for pno in sorted(parse_pages(pages_spec, doc.page_count)):
        if states.get(pno, {}).get("text") not in (None, "ok"):
            continue
        t = re.sub(r"\s+", " ", doc[pno - 1].get_text())
        for sen in re.split(r"(?<=[다요음])\.\s+|(?<=[?!])\s+", t):
            sen = sen.strip()
            if not REASON.search(sen) or not 20 <= len(sen) <= 260 or re.search(r"[①-⑤]|예제", sen):
                continue
            key = re.sub(r"\W", "", sen)
            if key in seen:
                continue
            seen.add(key)
            out.append({"id": f"까닭{len(out) + 1}", "page": pno, "text": sen})
    return out


def pdf_crop(path, spec):
    """--crop 「쪽:x0,y0,x1,y1」(쪽 너비·높이에 대한 0~1 비율). 스캔 쪽이나 자동으로 못 찾은 그림을 자른다.
    자른 곳에 교재 본문 글 문단(설명 상자 포함)이 걸리면 그 문단을 빼고 그림만 자른다 — 글은 장 글로 다시 쓰는 것이라
    그림에 같이 들어가면 학생 화면에 교재 문단이 사진으로 남는다. 빼지 못하면 알리기만.
    자른 그림도 「읽히는 최소 폭」·글자 자리·쪽 안 자리를 재 둔다(빌더가 그대로 잼).
    돌려주는 것: ([(쪽, png 바이트, 이름)], {쪽: 상태}, [알림])"""
    import fitz
    doc = fitz.open(path)
    out, states, notes = [], {}, []
    for item in spec:
        pno, _, box = item.partition(":")
        pno = int(pno)
        x0, y0, x1, y1 = [float(v) for v in box.split(",")]
        page = doc[pno - 1]
        W, H = page.rect.width, page.rect.height
        rect = fitz.Rect(x0 * W, y0 * H, x1 * W, y1 * H) & page.rect
        paras = para_blocks(page, rect, fitz)
        if paras:
            said = " / ".join(f"「{t}…」" for _, t in paras[:3])
            t = trim_paras(rect, paras, fitz)
            if t is None:
                notes.append(f"[글 문단 섞임] 자른 곳 {item}: 교재 글 문단 {said} 이(가) 그림 한가운데 걸려 빼지 못했어요. "
                             f"--preview 로 쪽을 보고 문단을 피해 그림만 두 번에 나눠 자르거나, 글은 장 글로 다시 써요.")
            else:
                fb = frac_box(t, page)
                spec2 = f"{pno}:{fb[0]},{fb[1]},{fb[2]},{fb[3]}"
                notes.append(f"[글 문단 섞임] 자른 곳 {item}: 교재 글 문단 {said} 이(가) 같이 잘려 그 문단을 빼고 그림만 잘랐어요"
                             f"(--crop {spec2}). 문단 내용이 필요하면 장 글로 다시 써요.")
                rect, item = t, spec2
        name = f"crop {item}"
        need = min_show_px(page, rect)
        out.append((pno, render(page, rect, fitz, max(2.5, min(4.0, (need or 0) / max(rect.width, 1)))), name))
        st = states.setdefault(pno, {})
        if need:
            st.setdefault("show_min_px", {})[name] = need
        tb = text_boxes(page, rect)
        if tb:
            st.setdefault("text_boxes", {})[name] = tb
        st.setdefault("boxes", {})[name] = frac_box(rect, page)
    return out, states, notes


def pdf_preview(path, pages_spec, outdir):
    """쪽을 통째로 그림으로 떠서 outdir/pages/ 에 둔다 — 스캔 쪽을 읽거나 자를 곳을 정할 때 본다."""
    import fitz
    doc = fitz.open(path)
    d = os.path.join(outdir, "pages")
    os.makedirs(d, exist_ok=True)
    for pno in sorted(parse_pages(pages_spec, doc.page_count)):
        page = doc[pno - 1]
        z = 1100 / max(page.rect.width, 1)
        page.get_pixmap(matrix=fitz.Matrix(z, z), alpha=False).save(os.path.join(d, f"p{pno:03d}.png"))
    return d


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", help="원본 .pptx 또는 .pdf")
    ap.add_argument("--out", default="media", help="그림을 둘 폴더(기본 media)")
    ap.add_argument("--data", action="store_true", help="index.json 에 data: 주소도 적기(손으로 HTML 쓸 때)")
    ap.add_argument("--pages", help="PDF 에서 볼 쪽(PDF 쪽 번호, 예 41-64). 발췌 범위만 보면 빠르다")
    ap.add_argument("--crop", action="append", default=[], help="PDF 쪽 일부를 잘라 그림으로: 쪽:x0,y0,x1,y1(0~1 비율). 여러 번 줄 수 있다")
    ap.add_argument("--preview", action="store_true", help="PDF 쪽을 통째로 떠서 <out>/pages/ 에(스캔 쪽 읽기·자를 곳 정하기)")
    a = ap.parse_args()

    ext = os.path.splitext(a.source)[1].lower()
    states, crop_notes = {}, []
    if ext == ".pptx":
        items = pptx_images(a.source)
    elif ext == ".pdf":
        try:
            import fitz  # noqa: F401
            has_fitz = True
        except ImportError:
            has_fitz = False
        if a.crop:
            if not has_fitz:
                sys.exit("--crop 은 PyMuPDF 가 필요해요: pip install pymupdf")
            items, states, crop_notes = pdf_crop(a.source, a.crop)
        elif has_fitz:
            items, states = pdf_figures(a.source, a.pages)
        else:
            items = pdf_images(a.source)
        if a.preview and has_fitz:
            print(f"쪽 그림: {pdf_preview(a.source, a.pages, a.out)}/")
    else:
        sys.exit("pptx 나 pdf 만 받아요")
    os.makedirs(a.out, exist_ok=True)

    index, seen, count, total, skipped = {}, {}, {}, 0, 0
    old = {}
    idx_path = os.path.join(a.out, "index.json")
    if a.crop and os.path.exists(idx_path):  # 자르기는 앞서 꺼낸 그림 목록에 더한다(덮으면 빌더가 앞 그림의 「읽히는 최소 폭」을 잃음)
        try:
            old = json.load(open(idx_path, encoding="utf8"))
        except Exception:
            old = {}
    unit = "s" if ext == ".pptx" else "p"
    for n, raw, name in items:
        h = hashlib.sha1(raw).hexdigest()
        if h in seen:  # 같은 그림(로고 등)이 여러 장에 있으면 한 번만 저장
            index.setdefault(str(n), []).append(seen[h])
            continue
        r = shrink(raw)
        if not r:
            skipped += 1
            continue
        webp, w, hgt = r
        count[n] = count.get(n, 0) + 1
        # 자른 그림은 자른 곳마다 다른 이름(같은 쪽을 두 번 잘라도 앞 파일을 덮지 않게)
        fname = f"{unit}{n:02d}-crop-{h[:6]}.webp" if a.crop else f"{unit}{n:02d}-{count[n]}.webp"
        with open(os.path.join(a.out, fname), "wb") as fh:
            fh.write(webp)
        entry = {"file": f"{os.path.basename(os.path.normpath(a.out))}/{fname}", "width": w, "height": hgt, "bytes": len(webp), "from": name, "page": n}
        box = states.get(n, {}).get("boxes", {}).get(name) if ext == ".pdf" else None
        if box:
            entry["box"] = box  # 쪽 안 자리(0~1) — 빌더가 더 잘게 자를 --crop 을 계산
        need = states.get(n, {}).get("show_min_px", {}).get(name) if ext == ".pdf" else None
        if need:
            entry["show_min_px"] = need  # 이 폭보다 작게 띄우면 그림 속 글자가 안 읽힌다
        tb = states.get(n, {}).get("text_boxes", {}).get(name) if ext == ".pdf" else None
        if tb:
            entry["text_boxes"] = tb  # 그림 속 글자 자리(0~1) — 빌더가 번호 표지를 비켜 놓음
        if a.data:
            entry["data"] = "data:image/webp;base64," + base64.b64encode(webp).decode()
        seen[h] = entry
        index.setdefault(str(n), []).append(entry)
        total += len(webp)

    pages = {str(k): {kk: vv for kk, vv in v.items() if kk not in ("text_boxes", "boxes")} for k, v in states.items()}
    if old:
        merged = old.get("images", {})
        for k, es in index.items():
            have = {e.get("file") for e in merged.get(k, [])}
            merged.setdefault(k, []).extend(e for e in es if e["file"] not in have)
        index, pages = merged, old.get("pages", {})
    with open(idx_path, "w", encoding="utf8") as fh:
        json.dump({"source": os.path.basename(a.source), "unit": "slide" if unit == "s" else "page", "images": index, "pages": pages}, fh, ensure_ascii=False, indent=1)
    kinds = len(seen)
    print(f"그림 {kinds}개를 {a.out}/ 에 담음(합계 {total / 1024:.0f}KB, 가장 큰 것 {max([e['bytes'] for e in seen.values()] or [0]) / 1024:.0f}KB). 읽을 수 없는 형식(EMF 등) {skipped}개는 못 꺼냄. 어느 그림을 쓸지는 index.json 의 크기·장을 보고 고른다.")
    print(f"어느 {'장' if unit == 's' else '쪽'}에 있었는지: {a.out}/index.json")
    for note in crop_notes:
        print(note)
    if states and not a.crop:
        def runs(nums):
            nums, out = sorted(nums), []
            for x in nums:
                if out and x == out[-1][1] + 1:
                    out[-1][1] = x
                else:
                    out.append([x, x])
            return ", ".join(f"{p}" if p == q else f"{p}-{q}" for p, q in out)
        broken = [k for k, v in states.items() if v["text"] == "broken"]
        scans = [k for k, v in states.items() if v["scan"] or v["text"] == "none"]
        if broken:
            print(f"[글자층 깨짐] PDF {runs(broken)}쪽: 뽑은 글자가 한자·기호로 나와요. 그 글자를 옮기지 말고 쪽 그림(--preview)을 보고 읽어요.")
        if scans:
            print(f"[스캔·그림 쪽] PDF {runs(scans)}쪽: 쪽 전체가 그림이라 그림을 자동으로 못 꺼내요. --preview 로 쪽을 보고 쓸 그림만 --crop 쪽:x0,y0,x1,y1 로 잘라요(그림 번호·설명 글은 빼고).")
        small = [(n, e) for n, es in index.items() for e in es if e.get("show_min_px", 0) > 1000]
        if small:
            def need(e):
                h = round(e["show_min_px"] * e["height"] / e["width"])
                return f"{e['from']}(폭 {e['show_min_px']}px 이상" + (f", 그러면 높이 {h}px 라 본문 칸 850px 에 안 들어감 — 부분 자르기나 다시 그리기)" if h > 850 else ")")
            print("[그림 속 글자 작음] " + ", ".join(need(e) for _, e in small)
                  + ": 이보다 작게 띄우면 그림 속 글자가 화면에서 안 읽혀요. 그 그림만 한 장에 그 폭으로 크게 넣거나, 말하려는 부분만 --crop 으로 잘라 크게, 둘 다 안 되면 축·이름표를 화면 글자로 다시 그려요. 이름표가 읽히지 않는 그림을 2단 한쪽에 작게 두지 않아요.")
        try:
            rs = textbook_reasons(a.source, a.pages, states)
        except Exception as e:  # 까닭 뽑기가 실패해도 그림 꺼내기는 살린다
            rs = []
            print(f"[교재 까닭] 못 뽑음({e})")
        if rs:
            with open(os.path.join(a.out, "textbook_reasons.json"), "w", encoding="utf8") as fh:
                json.dump({"source": os.path.basename(a.source), "pages": a.pages, "items": rs}, fh, ensure_ascii=False, indent=1)
            print(f"[교재 까닭] 교재가 「왜」를 설명한 문장 {len(rs)}개 → {a.out}/textbook_reasons.json. 교재를 옮겨 적을 필요는 없지만, 이 까닭은 학생이 화면에서 찾을 수 있게 그 장의 해설·why_box 에 풀어 써요. 빌더가 빠진 것을 알려 줘요.")
        mixed = [(name, ts) for v in states.values() for name, ts in v.get("text_mixed", {}).items()]
        if mixed:
            print("[글 문단 섞임] " + ", ".join(f"{name}(「{ts[0]}…」)" for name, ts in mixed)
                  + ": 그림 한가운데 교재 글 문단이 있어 빼지 못했어요. --preview 로 쪽을 보고 문단을 피해 그림만 --crop 으로 잘라요. 글은 장 글로 다시 써요.")
        bad = sorted(k for k, v in states.items() if v.get("text") != "ok")
        if bad:
            print(f"[교재 까닭] PDF {runs(bad)}쪽은 글자층이 깨져 까닭 문장을 못 뽑았어요 — 그 쪽은 쪽 그림을 읽을 때 교재가 「왜」를 설명한 곳을 직접 보고 화면에 풀어 써요(빌더가 대조하지 못함).")
        print("쪽 번호: 위는 PDF 쪽 번호예요. 노트에는 책에 찍힌 쪽을 적고, 다르면 「교재 186쪽(PDF 6쪽)」처럼 둘 다 적어요.")


if __name__ == "__main__":
    main()
