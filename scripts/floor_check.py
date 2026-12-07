#!/usr/bin/env python3
"""직접 쓴 교안(본보기 모양을 따르려고 모델이 HTML 을 짠 것)에 바닥 검사를 건다.

모양은 모델이 본보기를 보고 짜고, 이 검사는 빌더 길과 같은 바닥만 본다:
  1. 교재 그림: floor.json pages 범위의 교재 그림을 다 썼나(안 쓸 것은 figures_out 에 까닭)
  2. 그림 속 말: <img> 마다 data-terms="영어=한글; …"(글자 없는 사진이면 data-terms=""), 한글 용어가 그 장 화면에 있나
  3. 교과서 대조: 화면 숫자가 교과서 글자층에 있나 — 교재 오기를 고친 값은 floor.json errata, 교과서 밖에서 확인한 값은 장의 data-refs="https://…"
  4. 형식(check_deck.py)과, 그림을 파일 안에 담아(data: 주소) --out 으로 낸 뒤 다 그려 sheet.jpg·빈 곳

    python3 scripts/floor_check.py draft.html floor.json --out slides.html

floor.json: {"pages": [처음, 끝], "media": "media", "figures_out": [{"file", "why"}], "errata": [{"page", "book", "fixed", "why"}]}
끝 코드: 0 통과, 1 고칠 것(꼴·바닥), 4 그려 보니 빈 장.
"""
import base64
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_deck  # noqa: E402
import check_deck  # noqa: E402

IMG = re.compile(r"<img\b[^>]*>", re.I)
MIME = {"jpg": "jpeg", "jpeg": "jpeg", "png": "png", "webp": "webp", "gif": "gif"}


class Floor:
    """build_deck 의 대조 함수들이 쓰는 만큼만(err·problems·used_imgs·base)."""

    def __init__(self, base):
        self.base, self.problems, self.used_imgs = base, [], {}

    def err(self, code, n, msg):
        if (code, n, msg) not in self.problems:
            self.problems.append((code, n, msg))


def attr(tag, name):
    m = re.search(rf"""\b{name}\s*=\s*(["'])(.*?)\1""", tag, re.I | re.S)
    return None if m is None else build_deck.html.unescape(m.group(2))


def visible(sec):
    t = check_deck.text(re.sub(r"<script[\s\S]*?</script>", " ", sec, flags=re.I))
    return build_deck.html.unescape(t)


def squeeze(s):
    return re.sub(r"\s+", "", s)


def inline(doc, base, fl):
    def one(m):
        tag = m.group(0)
        src = attr(tag, "src") or ""
        if not src or src.startswith(("data:", "http:", "https:", "//")):
            return tag
        path = os.path.normpath(os.path.join(base, src))
        try:
            raw = open(path, "rb").read()
        except OSError:
            fl.err(1, None, f"그림 파일을 못 읽음: {src}")
            return tag
        mime = MIME.get(os.path.splitext(path)[1].lower().lstrip("."), "webp")
        return tag.replace(src, f"data:image/{mime};base64," + base64.b64encode(raw).decode(), 1)
    return IMG.sub(one, doc)


def check(draft, floor_path, out):
    base = os.path.dirname(os.path.abspath(draft))
    doc = open(draft, encoding="utf-8").read()
    try:
        floor = json.load(open(floor_path, encoding="utf-8"))
    except Exception as e:
        print(f"[꼴] floor.json 을 못 읽음: {e}")
        return 1
    fl = Floor(base)
    secs = check_deck.split_slides(doc)
    pseudo = []
    for n, (open_tag, sec) in enumerate(secs, 1):
        body = re.sub(r'<aside class="slide-notes"[\s\S]*?</aside>', " ", sec)
        screen = visible(body)
        for tag in IMG.findall(body):
            src = attr(tag, "src") or ""
            if src and not src.startswith(("data:", "http:", "https:", "//")):
                fl.used_imgs.setdefault(os.path.normpath(os.path.join(base, src)), n)
            terms = attr(tag, "data-terms")
            if terms is None:
                fl.err(1, n, f"그림 {os.path.basename(src)[:40]} 에 data-terms 없음 — 그림을 열어 영어 이름표·축 글자를 data-terms=\"영어=한글; …\" 로, "
                             "한글 용어는 그 장 화면(그림 아래 「그림 속 말」 줄 등)에 보이게. 글자 없는 사진이면 data-terms=\"\"")
                continue
            for pair in [p for p in terms.split(";") if p.strip()]:
                en, _, ko = pair.partition("=")
                ko = ko.strip()
                if not re.search("[가-힣]", ko):
                    fl.err(1, n, f"data-terms 「{pair.strip()}」에 한글 용어가 없음 — 「영어=한글」 꼴")
                elif squeeze(ko) not in squeeze(screen):
                    fl.err(1, n, f"그림 속 말 「{en.strip()}」의 한글 「{ko}」가 그 장 화면에 없음 — 그림 아래나 옆에 「{en.strip()} → {ko}」처럼 보이게")
        refs = [{"url": u, "what": ""} for u in (attr(open_tag, "data-refs") or "").split()]
        pseudo.append({"text": screen, "refs": refs})
    deck = {"pages": floor.get("pages"), "media": floor.get("media"), "figures_out": floor.get("figures_out"),
            "errata": floor.get("errata"), "slides": pseudo}
    media_line = build_deck.media_checks(deck, fl)
    book_line = build_deck.textbook_checks(deck, fl)
    err_line = build_deck.errata_line(deck)

    final = inline(doc, base, fl)
    if not re.search(r'<meta\s+name="deck-path"', final):
        final = final.replace("<head>", '<head>\n<meta name="deck-path" content="직접: 본보기 모양을 따름 — floor_check 로 바닥 검사">', 1)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(final)
    n_slides, findings = check_deck.check(final)
    for level, cid, sl, msg in findings:
        if level == "blocker":
            fl.err(1, sl, f"{cid} {msg}")
        elif cid not in ("PATH-1",):
            fl.err(0, sl, f"{cid} {msg}")

    sheet = None
    if not any(c == 1 for c, _, _ in fl.problems) and os.environ.get("LECTURE_NO_SHOOT") != "1":
        try:
            import shoot_deck
            r = shoot_deck.shoot(out, os.path.dirname(os.path.abspath(out)))
        except Exception:
            r = None
        if r:
            sheet = r[1][0]
            for n, b in r[0]:
                if n > 1 and b is not None and b > shoot_deck.EMPTY_LIMIT:
                    fl.err(4, n, f"그려 보니 본문의 {round(b * 100)}%가 빔 — 그 장에서 보일 그림을 넣거나 앞뒤 장과 합침. 문장을 지어 채우지 않음")

    print(f"장 {n_slides}개")
    if media_line:
        print(f"[교재 그림] {media_line}")
    if book_line:
        print(f"[교과서 대조] {book_line}")
    if err_line:
        print(f"[교재 오기] {err_line} — 이 표를 교수에게 그대로 전해요(학생 책과 화면이 다르니 수업 전에 확인)")
    for code, n, msg in sorted(fl.problems, key=lambda x: (-x[0] if x[0] else 9, x[1] or 0)):
        label = {1: "[고칠 것]", 4: "[빔]"}.get(code, "[살펴볼 것]")
        print(f"{label}{f' {n}장' if n else ''} {msg}")
    codes = {c for c, _, _ in fl.problems}
    if sheet:
        print(f"모든 장을 {os.path.basename(sheet)} 에 모아 찍었어요: 열어서 본보기와 나란히 놓고, 작은 그림·잘린 글·겹침을 봐요")
    elif os.environ.get("LECTURE_NO_SHOOT") != "1" and 1 not in codes:
        print("그려 보지 못했어요(브라우저 없음) — 잘림·빈 곳은 확인하지 못한 것이에요")
    return 1 if 1 in codes else 4 if 4 in codes else 0


def main():
    args = sys.argv[1:]
    if len(args) < 2:
        print("쓰는 법: python3 floor_check.py draft.html floor.json --out slides.html", file=sys.stderr)
        sys.exit(1)
    out = args[args.index("--out") + 1] if "--out" in args else "slides.html"
    sys.exit(check(args[0], args[1], out))


if __name__ == "__main__":
    main()
