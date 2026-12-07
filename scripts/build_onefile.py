#!/usr/bin/env python3
"""
스킬 기능이 없는 AI(ChatGPT, Gemini 등)용 「교안 지시문」 한 파일을 만든다.

교수는 지시문 md 와 코드 zip(교안-코드.zip) 두 파일을 ChatGPT 대화·프로젝트·Gemini Gem 에 올리고 「n주차 교안 만들어 줘」라고 하면 된다.
스킬처럼 나눈다: md 는 스킬 문서(형식·잘 만드는 법·예시)를 이어 붙인 규칙으로 맥락에 들어가고, zip 은 scripts 처럼 돌리기만 한다.

    python3 scripts/build_onefile.py --out dist/교안-지시문.md   # 같은 폴더에 교안-코드.zip 도 생김
"""
import argparse
import os
import re
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

INTRO = """# 교안 만들기 지시문 (페디 반에 올리는 교안)

이 파일은 대학 수업 교안을 「HTML 한 파일」로 만드는 방법이다. 결과 파일은 교수가 페디(phedy.ai) 반의 n주차 「교안」에 그대로 올린다.
코드(빌더·검사·그림 꺼내기)와 본보기 교안 네 개, 원고 본보기는 함께 받은 「교안-코드.zip」에 있다 — 맨 아래 「코드 꺼내기」대로 먼저 푼다.
"""


def skill_body():
    """SKILL.md 를 그대로 지시문 앞머리로 쓴다(두 곳에 따로 적으면 어긋난다). 스킬 폴더 경로만 zip 을 푼 폴더 이름으로."""
    with open(os.path.join(ROOT, "SKILL.md"), encoding="utf-8") as f:
        body = f.read()
    body = re.sub(r"^---.*?---\n", "", body, flags=re.S)
    body = re.sub(r"^# .*\n", "", body.lstrip(), count=1)
    for a, b in [("`reference/format.md`", "아래 「형식」 절"), ("`reference/craft.md`", "아래 「잘 만드는 법」 절"),
                 ("`reference/deck-json.md`", "아래 「장 종류와 deck.json」 절"),
                 ("`reference/script-examples.md`", "zip 안 `script-examples.md`"),
                 ("`examples/decks/`", "zip 안 `decks/`"), ("`examples/minimal-deck.html`", "zip 안 `minimal-deck.html`"),
                 ("python3 scripts/", "python3 "), ("`scripts/", "`")]:
        body = body.replace(a, b)
    return "\n" + body.strip() + "\n"


PACKED = ["scripts/build_deck.py", "scripts/check_deck.py", "scripts/shoot_figs.py", "scripts/extract_media.py", "scripts/style_profile.py", "examples/minimal-deck.html",
          "reference/script-examples.md"]
DECKS = ["concept", "practicum", "case", "proof"]  # examples/decks/<이름>/ 의 deck.json·sheet.jpg·media 를 zip 의 decks/<이름>/ 으로

CODE_ZIP = "교안-코드.zip"

CODE_HEAD = '''
## 코드 꺼내기 (장을 찍기 전에 한 번)

빌더·검사·그림 꺼내기·스타일 재기 코드와 직접 쓰기 뼈대는 이 지시문과 함께 받은 「''' + CODE_ZIP + '''」 안에 있다(스킬의 scripts 폴더와 같다 — 읽을 것이 아니라 돌릴 것). 열어 읽지 말고, 아래를 그대로 돌려 지금 폴더에 푼다.

```python
import glob, zipfile
z = next(p for p in glob.glob("/mnt/**/*.zip", recursive=True) + glob.glob("**/*.zip", recursive=True) if "build_deck.py" in zipfile.ZipFile(p).namelist())
zipfile.ZipFile(z).extractall(".")
print(sorted(glob.glob("*.py") + glob.glob("*.html") + glob.glob("*.md") + glob.glob("decks/*/deck.json")))
```

꺼내면 생기는 파일:

- 빌더 `build_deck.py`: `python3 build_deck.py deck.json slides.html`. 검사 `check_deck.py` 를 같은 폴더에 두면 스스로 부른다.
- 손그림 찍기 `shoot_figs.py`: 같은 폴더에 두면 빌더가 스스로 불러 손그림 장을 figs.png 로 찍는다.
- 검사 `check_deck.py`: HTML 을 직접 썼으면 `python3 check_deck.py slides.html`.
- 그림 꺼내기 `extract_media.py`: 교수 PPT·PDF 의 그림을 쓸 때 `python3 extract_media.py 원본.pptx --out media --data`, PDF 는 `--pages 41-64` 로 발췌 범위만. deck.json 의 img 에 media/ 경로를, 직접 쓸 때는 index.json 의 data 주소를 `<img src>` 에.
- 본보기 스타일 재기 `style_profile.py`: 교수가 「이 교안 스타일대로」 하며 본보기 PPT·PDF 를 줬을 때만 `python3 style_profile.py 본보기.pptx --out style_profile.json`, 나온 파일을 deck.json 옆에 두면 빌더가 본보기 수치로 알린다.
- 직접 쓰기 뼈대 `minimal-deck.html`: 빌더를 못 쓰거나 교수가 다른 방식을 원할 때만.
- 본보기 `decks/<concept|practicum|case|proof>/deck.json` 과 `sheet.jpg`(장 모아 보기), 원고 본보기 `script-examples.md`: 장을 쓰기 전에 이번 요청과 가장 가까운 본보기 하나와 원고 본보기를 연다.

zip 이 없으면(올리지 않음, 작업 폴더에 없음) 계획표까지 쓰고 교수에게 「함께 드린 ''' + CODE_ZIP + ''' 도 이 대화에 올려 주세요」라고 한 줄 묻는다. 코드를 기억으로 다시 쓰지 않는다.
'''


def section(title, path, strip_title=True):
    with open(path, encoding="utf-8") as f:
        body = f.read()
    if strip_title:
        body = re.sub(r"^# .*\n", "", body, count=1)
    # 스킬 안 파일 이름 참조는 이 한 파일 안의 절 이름으로
    body = body.replace("`reference/format.md`", "「형식」 절").replace("format.md", "「형식」 절")
    body = body.replace("`reference/craft.md`", "「잘 만드는 법」 절").replace("craft.md", "「잘 만드는 법」 절")
    body = body.replace("`reference/script-examples.md`", "zip 안 `script-examples.md`").replace("`examples/decks/*/deck.json`", "zip 안 `decks/*/deck.json`")
    body = body.replace("python3 scripts/style_profile.py", "python3 style_profile.py").replace("python3 scripts/extract_media.py", "python3 extract_media.py").replace("python3 scripts/build_deck.py", "python3 build_deck.py").replace("`scripts/build_deck.py`", "빌더 `build_deck.py`").replace("`examples/deck-json/deck.json`", "아래 본보기 deck.json")
    body = body.replace("수업 계획표(SKILL 1-1)", "수업 계획표(0-1 순서 1-1)").replace("HTML 을 직접 쓰는 길(SKILL 2-2)", "HTML 을 직접 쓰는 길(7절 뼈대)")
    # 한 단계 낮춘 머리말(## → ###)
    body = re.sub(r"^(#{2,5}) ", lambda m: "#" + m.group(1) + " ", body, flags=re.M)
    return f"\n## {title}\n{body.strip()}\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    ref = os.path.join(ROOT, "reference")
    parts = [INTRO, skill_body()]
    parts.append(section("형식 (페디에 올렸을 때 깨지지 않는 조건)", os.path.join(ref, "format.md")))
    parts.append(section("잘 만드는 법", os.path.join(ref, "craft.md")))
    parts.append(section("장 종류와 deck.json", os.path.join(ref, "deck-json.md")))
    parts.append(CODE_HEAD)
    text = "".join(parts)
    zpath = os.path.join(os.path.dirname(os.path.abspath(a.out)), CODE_ZIP)
    os.makedirs(os.path.dirname(zpath), exist_ok=True)
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for p in PACKED:
            info = zipfile.ZipInfo(os.path.basename(p), date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            with open(os.path.join(ROOT, p), "rb") as f:
                z.writestr(info, f.read())
        for name in DECKS:
            base = os.path.join(ROOT, "examples", "decks", name)
            for dp, _, fs in os.walk(base):
                for fn in sorted(fs):
                    if fn == "slides.html":
                        continue
                    rel = os.path.relpath(os.path.join(dp, fn), base)
                    info = zipfile.ZipInfo(f"decks/{name}/{rel}", date_time=(2026, 1, 1, 0, 0, 0))
                    info.compress_type = zipfile.ZIP_DEFLATED
                    info.external_attr = 0o644 << 16
                    with open(os.path.join(dp, fn), "rb") as f:
                        z.writestr(info, f.read())
    print(f"코드: {zpath} ({os.path.getsize(zpath) // 1024}KB)")
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"지시문: {a.out} ({len(text.encode('utf-8')) // 1024}KB)")


if __name__ == "__main__":
    main()
