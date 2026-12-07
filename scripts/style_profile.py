#!/usr/bin/env python3
"""교수가 「이 교안 스타일대로」 하며 준 본보기(PPTX·PDF)의 모양을 숫자로 잰다.

    python3 scripts/style_profile.py 본보기.pptx --out style_profile.json

잰 것: 장 수, 장당 글자, 그림 장 비율, 표·질문·화살표(→) 장 비율, 색 강조 비율, 자주 쓴 색(검정·흰색·회색 빼고),
글꼴, 제목 꼴(번호 붙임·물음표). 본보기 쪽 그림(extract_media.py --preview)과 함께 보는 사실이다 —
모양은 모델이 쪽 그림을 보고 deck.json 의 style.css 로 옮긴다. 이 숫자로 빌더가 경고하지 않는다.
style_profile.json 을 deck.json 옆에 두면 빌더는 우리 기본 꼴을 미는 알림(지도·비유·why_box 개수)만 끈다.

PPTX 는 zip 안 XML 을 직접 읽고(python-pptx 없어도 됨), PDF 는 PyMuPDF(fitz).
"""
import argparse
import json
import os
import re
import statistics
import sys
import zipfile
from collections import Counter
from xml.etree import ElementTree as ET

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
ARROW = re.compile(r"[→⇒➔➜⟶↦]|->|=>|[↑↓].*[↑↓]")  # 「A↓ B↓」처럼 위아래 화살표 둘도 까닭 줄
NUMBERED = re.compile(r"^\s*(\d+[.)]|[IVX]+\.|[①-⑳]|\(\d+\)|[가-하][.)])\s*")
QUESTION = re.compile(r"\?|？|퀴즈|확인 문제|문제\s*\d|Quiz", re.I)


def neutral(hexs):
    """검정·흰색·회색(채도 낮음)은 색 강조로 세지 않는다."""
    r, g, b = (int(hexs[i:i + 2], 16) for i in (1, 3, 5))
    return max(r, g, b) - min(r, g, b) < 40


def fix_name(name):
    """PDF 글꼴 이름이 UTF-8 을 Latin-1 로 읽은 꼴(「ë§ì ê³ ë」)이면 되돌린다."""
    try:
        return name.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return name


def _pct(vals, q):
    if not vals:
        return 0
    s = sorted(vals)
    return s[min(len(s) - 1, int(q * (len(s) - 1) + 0.5))]


# ---------- PPTX ----------
def _theme(z):
    scheme, fonts = {}, []
    names = sorted(n for n in z.namelist() if re.match(r"ppt/theme/theme\d+\.xml$", n))
    if not names:
        return scheme, fonts
    root = ET.fromstring(z.read(names[0]))
    cs = root.find(f".//{A}clrScheme")
    if cs is not None:
        for el in cs:
            tag = el.tag.replace(A, "")
            c = el.find(f"{A}srgbClr")
            if c is not None:
                scheme[tag] = "#" + c.get("val").upper()
            s = el.find(f"{A}sysClr")
            if s is not None and s.get("lastClr"):
                scheme[tag] = "#" + s.get("lastClr").upper()
    for which in ("majorFont", "minorFont"):
        f = root.find(f".//{A}{which}")
        if f is not None:
            for k in ("ea", "latin"):
                e = f.find(f"{A}{k}")
                if e is not None and e.get("typeface"):
                    fonts.append(e.get("typeface"))
    return scheme, fonts


def _color(el, scheme):
    """solidFill 같은 요소 안의 색을 #RRGGBB 로. 테마 색은 테마에서 찾는다."""
    if el is None:
        return None
    c = el.find(f"{A}srgbClr")
    if c is not None:
        return "#" + c.get("val", "").upper()
    s = el.find(f"{A}schemeClr")
    if s is not None:
        v = s.get("val")
        return scheme.get({"tx1": "dk1", "tx2": "dk2", "bg1": "lt1", "bg2": "lt2"}.get(v, v))
    return None


def _slide_order(z):
    pres = ET.fromstring(z.read("ppt/presentation.xml"))
    rels = ET.fromstring(z.read("ppt/_rels/presentation.xml.rels"))
    target = {r.get("Id"): r.get("Target") for r in rels}
    order = []
    lst = pres.find(f"{P}sldIdLst")
    for s in (lst if lst is not None else []):
        t = target.get(s.get(f"{R}id"), "")
        order.append("ppt/" + t.lstrip("/").replace("ppt/", "", 1) if not t.startswith("ppt/") else t)
    if not order:
        order = sorted((n for n in z.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)),
                       key=lambda n: int(re.search(r"(\d+)", n.rsplit("/", 1)[1]).group(1)))
    sz = pres.find(f"{P}sldSz")
    area = int(sz.get("cx")) * int(sz.get("cy")) if sz is not None else 12192000 * 6858000
    return order, area


def pptx_slides(path):
    z = zipfile.ZipFile(path)
    scheme, theme_fonts = _theme(z)
    order, area = _slide_order(z)
    out = []
    for name in order:
        if name not in z.namelist():
            continue
        root = ET.fromstring(z.read(name))
        sl = {"title": "", "text": "", "figure": False, "table": False, "runs": 0, "color_runs": 0,
              "colors": Counter(), "fonts": Counter(), "bold_runs": 0, "max_pic": 0.0}
        texts = []
        for shp in root.iter(f"{P}sp"):
            ph = shp.find(f".//{P}nvPr/{P}ph")
            is_title = ph is not None and ph.get("type") in ("title", "ctrTitle")
            body = " ".join("".join(t.text or "" for t in p.iter(f"{A}t")) for p in shp.iter(f"{A}p")).strip()
            if is_title and not sl["title"]:
                sl["title"] = body
            elif body:
                texts.append(body)
            fill = shp.find(f"{P}spPr/{A}solidFill")
            fc = _color(fill, scheme)
            if fc and not neutral(fc):
                sl["colors"][fc] += 20  # 칠한 상자는 글자 20개만큼 친다
        for r in root.iter(f"{A}r"):
            t = (r.findtext(f"{A}t") or "").strip()
            if not t:
                continue
            sl["runs"] += 1
            rpr = r.find(f"{A}rPr")
            if rpr is None:
                continue
            if rpr.get("b") == "1":
                sl["bold_runs"] += 1
            c = _color(rpr.find(f"{A}solidFill"), scheme)
            if c and not neutral(c):
                sl["color_runs"] += 1
                sl["colors"][c] += len(t)
            for k in ("ea", "latin"):
                e = rpr.find(f"{A}{k}")
                if e is not None and e.get("typeface") and not e.get("typeface").startswith("+"):
                    sl["fonts"][e.get("typeface")] += len(t)
                    break
        for pic in root.iter(f"{P}pic"):
            ext = pic.find(f".//{A}xfrm/{A}ext")
            r = int(ext.get("cx", 0)) * int(ext.get("cy", 0)) / area if ext is not None else 0
            sl["max_pic"] = max(sl["max_pic"], r)
            if ext is None or r >= 0.04:
                sl["figure"] = True
        if root.find(f".//{A}tbl") is not None:
            sl["table"] = True
        if root.find(f".//{{http://schemas.openxmlformats.org/drawingml/2006/chart}}chart") is not None:
            sl["figure"] = True
        sl["text"] = " ".join(texts)
        out.append(sl)
    return out, theme_fonts


# ---------- PDF ----------
def flat(doc, xref):
    """한 색으로 칠한 판(카드 바탕)이면 True. 못 읽으면 그림으로 친다."""
    if not xref:
        return False
    try:
        import fitz
        pix = fitz.Pixmap(doc, xref)
        if pix.n - pix.alpha > 1:
            pix = fitz.Pixmap(fitz.csGRAY, pix)
        v = pix.samples[::max(1, len(pix.samples) // 4000)]
        return len(v) > 1 and statistics.pstdev(v) < 8
    except Exception:
        return False


def pdf_slides(path):
    import fitz
    doc = fitz.open(path)
    out = []
    for page in doc:
        area = page.rect.width * page.rect.height
        sl = {"title": "", "text": "", "figure": False, "table": False, "runs": 0, "color_runs": 0,
              "colors": Counter(), "fonts": Counter(), "bold_runs": 0, "max_pic": 0.0}
        spans = []
        for b in page.get_text("dict")["blocks"]:
            for ln in b.get("lines", []):
                for s in ln["spans"]:
                    t = s["text"].strip()
                    if t:
                        spans.append(s)
        if spans:
            top = [s for s in spans if s["bbox"][1] < page.rect.height * 0.3]
            big = max(top or spans, key=lambda s: s["size"])
            sl["title"] = " ".join(s["text"].strip() for s in (top or spans)
                                   if abs(s["size"] - big["size"]) < 0.5 and abs(s["bbox"][1] - big["bbox"][1]) < big["size"]).strip()
        for s in spans:
            t = s["text"].strip()
            sl["runs"] += 1
            if s["flags"] & 16:
                sl["bold_runs"] += 1
            c = "#%06X" % s["color"]
            if not neutral(c):
                sl["color_runs"] += 1
                sl["colors"][c] += len(t)
            sl["fonts"][fix_name(re.sub(r"^[A-Z]{6}\+", "", s["font"])).split(",")[0]] += len(t)
        sl["text"] = " ".join(s["text"].strip() for s in spans if s["text"].strip() not in sl["title"])
        for im in page.get_image_info(xrefs=True):
            x0, y0, x1, y1 = im["bbox"]
            # 디자인 도구에서 내보낸 PDF 는 카드 바탕·그림자까지 그림으로 든다 — 큰(12%+) 것 중 한 색 판(표준편차 8 아래)은 빼고 센다
            sl["max_pic"] = max(sl["max_pic"], (x1 - x0) * (y1 - y0) / area)
            if (x1 - x0) * (y1 - y0) >= 0.12 * area and not flat(doc, im.get("xref")):
                sl["figure"] = True
        for d in page.get_drawings():
            f = d.get("fill")
            if f and d["rect"].width * d["rect"].height > 0.005 * area:
                c = "#%02X%02X%02X" % tuple(int(v * 255 + 0.5) for v in f[:3])
                if not neutral(c):
                    sl["colors"][c] += 20
        out.append(sl)
    return out, []


# ---------- 모으기 ----------
def profile(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pptx":
        sls, theme_fonts = pptx_slides(path)
    elif ext == ".pdf":
        sls, theme_fonts = pdf_slides(path)
    else:
        raise ValueError("본보기는 .pptx 나 .pdf")
    n = len(sls) or 1
    chars = [len(re.sub(r"\s", "", s["text"])) for s in sls]
    colors, fonts = Counter(), Counter()
    for s in sls:
        colors.update(s["colors"])
        fonts.update(s["fonts"])
    tot = sum(colors.values()) or 1
    palette = [{"hex": h, "share": round(c / tot, 2)} for h, c in colors.most_common(5)]
    runs = sum(s["runs"] for s in sls) or 1
    titles = [s["title"] for s in sls]
    font_list = [f for f, _ in fonts.most_common(3)] or theme_fonts[:2]
    p = {
        "source": os.path.basename(path),
        "slides": len(sls),
        "chars_per_slide": {"median": int(statistics.median(chars)) if chars else 0,
                            "p25": _pct(chars, 0.25), "p75": _pct(chars, 0.75)},
        "figure_ratio": round(sum(s["figure"] for s in sls) / n, 2),
        "figure_ratio_rough": ext == ".pdf",
        "image_only_ratio": round(sum(1 for s in sls if s["max_pic"] >= 0.8 and not s["title"] and len(s["text"].strip()) < 5) / n, 2),
        "table_ratio": round(sum(s["table"] for s in sls) / n, 2),
        "question_ratio": round(sum(bool(QUESTION.search(s["title"] + " " + s["text"])) for s in sls) / n, 2),
        "arrow_ratio": round(sum(bool(ARROW.search(s["text"])) for s in sls) / n, 2),
        "color_emphasis_ratio": round(sum(s["color_runs"] for s in sls) / runs, 2),
        "bold_ratio": round(sum(s["bold_runs"] for s in sls) / runs, 2),
        "palette": palette,
        "fonts": font_list,
        "title_numbered_ratio": round(sum(bool(NUMBERED.match(t)) for t in titles if t) / max(1, sum(1 for t in titles if t)), 2),
        "title_chars_median": int(statistics.median([len(t) for t in titles if t])) if any(titles) else 0,
        "titles": titles,
    }
    if ext == ".pptx":
        bg = pptx_background(path)
        if bg:
            p["background"] = bg
    p["summary"] = summary(p)
    return p


def pptx_background(path):
    """장 XML 의 <p:bg> 단색(장 → 배치 → 마스터 순)으로 본보기 바탕색. 그림 바탕·테마색이면 None(모아 보기 귀퉁이로 잼)."""
    import zipfile
    from collections import Counter
    z = zipfile.ZipFile(path)
    names = z.namelist()

    def solid(n):
        if n not in names:
            return None
        m = re.search(r"<p:bg>(.*?)</p:bg>", z.read(n).decode("utf-8", "ignore"), re.S)
        if not m:
            return None
        c = re.search(r'<a:solidFill\b[^>]*>\s*<a:srgbClr val="([0-9A-Fa-f]{6})"', m.group(1))
        return "#" + c.group(1).upper() if c else None

    def rel_target(n, kind):
        r = n.replace("/slides/", "/slides/_rels/").replace("/slideLayouts/", "/slideLayouts/_rels/") + ".rels"
        if r not in names:
            return None
        m = re.search(r'Target="\.\./' + kind + r'/([^"]+)"', z.read(r).decode("utf-8", "ignore"))
        return f"ppt/{kind}/{m.group(1)}" if m else None

    votes = Counter()
    for n in names:
        if not re.match(r"ppt/slides/slide\d+\.xml$", n):
            continue
        lay = rel_target(n, "slideLayouts")
        mas = rel_target(lay, "slideMasters") if lay else None
        c = solid(n) or (solid(lay) if lay else None) or (solid(mas) if mas else None)
        if c:
            votes[c] += 1
    total = sum(1 for n in names if re.match(r"ppt/slides/slide\d+\.xml$", n)) or 1
    if votes and votes.most_common(1)[0][1] * 2 > total:
        return votes.most_common(1)[0][0]
    return None


def summary(p):
    c = p["chars_per_slide"]
    io = p.get("image_only_ratio", 0)
    pre = []
    if io >= 0.3:
        pre.append(f"장의 {round(io * 100)}% 가 장 전체를 덮는 그림 한 장(글자층 없음) — 아래 글자 수·제목·색 숫자는 그 장들을 못 잰 값이에요. "
                   "모아 보기 그림(style_sheet.jpg)을 열어 배치·색·제목 꼴을 직접 읽어요")
    out = pre + [f"장 {p['slides']}개, 장당 글자 가운데값 {c['median']}자(25~75%: {c['p25']}~{c['p75']}자)",
           f"그림 있는 장 {round(p['figure_ratio'] * 100)}%" + ("(PDF 라 어림 — 쪽을 보고 확인)" if p.get("figure_ratio_rough") else "") + f", 표 장 {round(p['table_ratio'] * 100)}%, 질문 장 {round(p['question_ratio'] * 100)}%"]
    if p["arrow_ratio"] >= 0.15:
        out.append(f"화살표(→)로 까닭을 잇는 장 {round(p['arrow_ratio'] * 100)}% — 까닭을 문장 대신 「A → B ↑ → C ↑」 줄로 씀")
    if p["palette"]:
        out.append("색: " + ", ".join(f"{x['hex']}({round(x['share'] * 100)}%)" for x in p["palette"][:3])
                   + f" · 글자를 색으로 강조한 비율 {round(p['color_emphasis_ratio'] * 100)}%")
    if p["fonts"]:
        out.append("글꼴: " + ", ".join(p["fonts"]))
    if p.get("background"):
        out.append(f"바탕: {p['background']}({'어두움' if _dark(p['background']) else '밝음'})")
    out.append(f"제목: 가운데값 {p['title_chars_median']}자, 번호 붙임 {round(p['title_numbered_ratio'] * 100)}%")
    return out


# ---------- 모아 보기 ----------
def _pptx_thumbs(path, w):
    """장마다 가장 큰 그림을 장 그림으로(장 전체를 덮는 그림 장). 그림이 작거나 못 읽으면 제목 글자만 쓴 빈 칸."""
    from PIL import Image
    import io
    import posixpath
    z = zipfile.ZipFile(path)
    order, area = _slide_order(z)
    names = set(z.namelist())
    out = []
    for name in order:
        if name not in names:
            continue
        root = ET.fromstring(z.read(name))
        relp = posixpath.join(posixpath.dirname(name), "_rels", posixpath.basename(name) + ".rels")
        rel = {}
        if relp in names:
            rel = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read(relp))}
        best, im = 0.0, None
        for pic in root.iter(f"{P}pic"):
            ext = pic.find(f".//{A}xfrm/{A}ext")
            blip = pic.find(f".//{A}blip")
            if ext is None or blip is None:
                continue
            r = int(ext.get("cx", 0)) * int(ext.get("cy", 0)) / area
            tgt = rel.get(blip.get(f"{R}embed"), "")
            media = posixpath.normpath(posixpath.join(posixpath.dirname(name), tgt))
            if r > best and r >= 0.5 and media in names:
                try:
                    im = Image.open(io.BytesIO(z.read(media))).convert("RGB")
                    best = r
                except Exception:
                    pass
        title = " ".join(t.text or "" for t in root.iter(f"{A}t")).strip()[:40]
        out.append((im, title))
    return out


def _pdf_thumbs(path, w):
    import fitz
    from PIL import Image
    doc = fitz.open(path)
    out = []
    for pg in doc:
        pix = pg.get_pixmap(matrix=fitz.Matrix(w / pg.rect.width, w / pg.rect.width), alpha=False)
        out.append((Image.frombytes("RGB", (pix.width, pix.height), pix.samples), ""))
    return out


def _pptx_via_pdf(path, w):
    import shutil
    import subprocess
    import tempfile
    exe = shutil.which("soffice") or shutil.which("libreoffice")
    if not exe:
        raise RuntimeError("글자로 된 PPTX 장을 그림으로 뜰 도구(soffice)가 없어요 — 빈 칸뿐인 모아 보기는 만들지 않았어요. "
                           "교수에게 PDF 로 내보낸 파일을 받아 다시 돌리거나, 장 XML 의 글자·색·위치를 읽어요")
    tmp = tempfile.mkdtemp()
    try:
        subprocess.run([exe, "--headless", "--convert-to", "pdf", "--outdir", tmp, path],
                       capture_output=True, timeout=180)
        pdfs = [f for f in os.listdir(tmp) if f.lower().endswith(".pdf")]
        if not pdfs:
            raise RuntimeError("soffice 로 PDF 를 못 만들었어요 — 교수에게 PDF 로 내보낸 파일을 받아요")
        return _pdf_thumbs(os.path.join(tmp, pdfs[0]), w)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def contact_sheet(path, out, w=480, cols=5, maxn=40):
    """본보기 장 전체를 그림 한 장으로 모은다(장 번호 붙임). 장 그림을 하나씩 열면 그것만으로 한 턴이 끝난다."""
    from PIL import Image, ImageDraw
    ext = os.path.splitext(path)[1].lower()
    thumbs = (_pptx_thumbs if ext == ".pptx" else _pdf_thumbs)(path, w)[:maxn]
    if ext == ".pptx" and sum(1 for im, _ in thumbs if im is None) * 2 > len(thumbs):
        # 글자로 된 장이 많다 — 장 그림이 없어 빈 칸만 모인다. PDF 로 바꿔 쪽을 뜬다
        thumbs = _pptx_via_pdf(path, w)[:maxn]
    if not thumbs:
        return 0, None
    h = round(w * 9 / 16)
    rows = (len(thumbs) + cols - 1) // cols
    gap = 10
    sheet = Image.new("RGB", (cols * w + (cols + 1) * gap, rows * h + (rows + 1) * gap), (150, 150, 150))
    d = ImageDraw.Draw(sheet)
    for i, (im, title) in enumerate(thumbs):
        x, y = gap + (i % cols) * (w + gap), gap + (i // cols) * (h + gap)
        if im is None:
            d.rectangle([x, y, x + w - 1, y + h - 1], fill=(255, 255, 255))
            d.text((x + 16, y + 40), title or "(글자 장 — 그림으로 못 뜸)", fill=(60, 60, 60))
        else:
            t = im.copy()
            t.thumbnail((w, h))
            sheet.paste(t, (x + (w - t.width) // 2, y + (h - t.height) // 2))
        d.rectangle([x, y, x + 34, y + 22], fill=(0, 0, 0))
        d.text((x + 6, y + 5), f"{i + 1:02d}", fill=(255, 255, 255))
    sheet.save(out, quality=80)
    return len(thumbs), page_background([im for im, _ in thumbs if im is not None])


def page_background(ims):
    """장 그림 네 귀퉁이의 색으로 본보기 바탕색을 어림(가장 많은 장의 값). 글자층이 없는 통그림 장도 잰다."""
    from collections import Counter
    votes = Counter()
    for im in ims:
        t = im.convert("RGB")
        w, h = t.size
        px = [t.getpixel((x, y)) for x, y in ((4, 4), (w - 5, 4), (4, h - 5), (w - 5, h - 5), (w // 2, 4), (w // 2, h - 5))]
        r, g, b = (sorted(c[i] for c in px)[len(px) // 2] for i in range(3))
        votes["#%02X%02X%02X" % (r // 8 * 8, g // 8 * 8, b // 8 * 8)] += 1
    return votes.most_common(1)[0][0] if votes else None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("source", help="본보기 .pptx 또는 .pdf")
    ap.add_argument("--out", default="style_profile.json")
    ap.add_argument("--sheet", default="style_sheet.jpg", help="본보기 장을 모아 본 그림 한 장(빈 값이면 안 만듦)")
    a = ap.parse_args()
    try:
        p = profile(a.source)
    except Exception as e:
        print(f"[본보기] 못 읽음: {e}")
        sys.exit(1)
    sheet_msg = None
    if a.sheet:
        try:
            k, bg = contact_sheet(a.source, a.sheet)
            if k:
                sheet_msg = f"  모아 보기: {a.sheet} — 본보기 {k}장을 그림 한 장에. 이것 하나를 먼저 열어 배치·색·제목 꼴·되풀이되는 장(목차 장 등)을 읽고, 장 그림은 자세히 볼 몇 장만 따로 연다"
                if bg and not p.get("background"):
                    p["background"] = bg
        except Exception as e:
            sheet_msg = f"  모아 보기 못 만듦: {e}"
    p["summary"] = summary(p)
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(p, fh, ensure_ascii=False, indent=1)
    print(f"[본보기] {p['source']} → {a.out}")
    for s in p["summary"]:
        print("  - " + s)
    if sheet_msg:
        print(sheet_msg)
    # 색만 옮기면 빌더 기본 모양 그대로라 어느 본보기든 같은 교안처럼 보인다 — 모양 값까지 채울 틀을 준다
    pal = [x["hex"] for x in p["palette"] if not (p.get("background") and x["hex"].upper() == p["background"])]
    look = {"paper": p.get("background") or "#FFFFFF", "shape": "line 또는 card", "head": "line·none·band 가운데", "title": "ink 또는 accent"}
    print("  deck.json 의 style 을 이렇게 채워요(따옴표 안 「또는」은 모아 보기를 보고 하나로):")
    print("    " + json.dumps({"accent": pal[0] if pal else "#1E3A8A", "accent2": pal[1] if len(pal) > 1 else (pal[0] if pal else "#1E3A8A"), "look": look}, ensure_ascii=False))
    print("    shape: 본보기 칸이 둥근 칠 상자면 card(모서리 radius 0~40), 선으로만 나뉘면 line · head: 머리 줄이 색 띠면 band, 선이 없으면 none · 그 밖의 배치(제목 밑줄, 꼭지 막대 등)는 style.css")


def _dark(h):
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.35


if __name__ == "__main__":
    main()
