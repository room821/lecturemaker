#!/usr/bin/env python3
"""
교수 PPT·PDF 에 든 그림을 장(쪽)마다 꺼내 시각 자료에 담을 크기로 줄인다(lecturemaker 의 같은 이름 도구에서 가져와 PDF 쪽 떠내기를 더함).

모양이 정답인 그림은 다시 그리지 않고 그대로 바탕으로 쓴다. 이 스크립트는 그 그림을
긴 변 1600px 이하 WebP(품질 80)로 줄여 media/ 에 두고, 어느 장(쪽)에 있었는지 index.json 에 적는다.

    python3 tools/extract_media.py 원본.pptx --out media
    python3 tools/extract_media.py 교재.pdf --out media        (PyMuPDF 나 poppler 의 pdfimages)
    python3 tools/extract_media.py 교재.pdf --out media --pages 12,13
        선으로 그린 그림(벡터)은 「그림」으로 안 꺼내진다. 그 쪽을 통째로 그림으로 떠서(p12-page.webp) 필요한 칸만 crop 해 쓴다

시각 자료 HTML 에는 <img src="data:image/webp;base64,…"> 로 넣는다(--data 를 주면 index.json 에 data: 주소까지 적음).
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


def pdf_images(path, pages=None):
    """쪽 순서대로 [(쪽 번호, 그림 바이트, 원래 이름)] — PyMuPDF 가 있으면 그것, 없으면 pdfimages."""
    try:
        import fitz  # PyMuPDF
    except ImportError:
        fitz = None
    if fitz:
        doc, found = fitz.open(path), []
        for i, page in enumerate(doc, 1):
            if pages and i in pages:  # 쪽 통째로 떠내기(벡터 그림용)
                found.append((i, page.get_pixmap(dpi=150).tobytes("png"), f"p{i}-page"))
                continue
            for img in page.get_images(full=True):
                try:
                    found.append((i, doc.extract_image(img[0])["image"], f"xref{img[0]}"))
                except Exception:
                    pass
        return found
    if pages:
        sys.exit("--pages 는 PyMuPDF 가 필요해요(pip install pymupdf). 없으면 pdftoppm -r 150 -f 쪽 -l 쪽 -png 로 뜨세요.")
    if not shutil.which("pdfimages"):
        sys.exit("PDF 그림 꺼내기에는 pdfimages(poppler-utils)가 필요해요. 없으면 쪽을 그림으로 떠서(pdftoppm) 필요한 부분만 잘라 쓰세요.")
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


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", help="원본 .pptx 또는 .pdf")
    ap.add_argument("--out", default="media", help="그림을 둘 폴더(기본 media)")
    ap.add_argument("--pages", default="", help="쪽 통째로 그림으로 뜰 쪽 번호(쉼표로), PDF 만")
    ap.add_argument("--data", action="store_true", help="index.json 에 data: 주소도 적기(손으로 HTML 쓸 때)")
    a = ap.parse_args()

    ext = os.path.splitext(a.source)[1].lower()
    items = pptx_images(a.source) if ext == ".pptx" else pdf_images(a.source, {int(x) for x in a.pages.split(",") if x.strip()}) if ext == ".pdf" else sys.exit("pptx 나 pdf 만 받아요")
    os.makedirs(a.out, exist_ok=True)

    index, seen, count, total, skipped = {}, {}, {}, 0, 0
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
        fname = f"{unit}{n:02d}-page.webp" if name.endswith("-page") else f"{unit}{n:02d}-{count[n]}.webp"
        with open(os.path.join(a.out, fname), "wb") as fh:
            fh.write(webp)
        entry = {"file": f"{os.path.basename(os.path.normpath(a.out))}/{fname}", "width": w, "height": hgt, "bytes": len(webp), "from": name}
        if a.data:
            entry["data"] = "data:image/webp;base64," + base64.b64encode(webp).decode()
        seen[h] = entry
        index.setdefault(str(n), []).append(entry)
        total += len(webp)

    with open(os.path.join(a.out, "index.json"), "w", encoding="utf8") as fh:
        json.dump({"source": os.path.basename(a.source), "unit": "slide" if unit == "s" else "page", "images": index}, fh, ensure_ascii=False, indent=1)
    kinds = len(seen)
    print(f"그림 {kinds}개를 {a.out}/ 에 담음(합계 {total / 1024:.0f}KB, 가장 큰 것 {max([e['bytes'] for e in seen.values()] or [0]) / 1024:.0f}KB). 읽을 수 없는 형식(EMF 등) {skipped}개는 못 꺼냄. 어느 그림을 쓸지는 index.json 의 크기·장을 보고 고른다.")
    print(f"어느 {'장' if unit == 's' else '쪽'}에 있었는지: {a.out}/index.json")


if __name__ == "__main__":
    main()
