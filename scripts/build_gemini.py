#!/usr/bin/env python3
"""
Gemini 앱(웹·Mac)의 스킬 올리기용 zip 을 만든다.

Gemini 스킬 올리기는 PDF·CSV·PY·TXT·MD 파일만 받는다. 그래서 스킬 폴더를 그대로 올리면
.mjs·.html·.json 같은 파일에서 막힌다. 이 스크립트는 스킬 폴더를 받아:
  - .md .txt .csv .pdf 는 그대로 둔다(.py 는 넣으면 Gemini 가 스킬을 거절해서 뺀다)
  - 글자 파일(.html .json .js .css .svg 등)은 이름 끝에 .txt 를 붙인다(예: minimal-deck.html.txt)
  - Node 전용 스크립트(.mjs)와 그림·모형 같은 이진 파일, 너무 큰 파일은 뺀다
  - SKILL.md 맨 위(앞머리 뒤)에 「이 판에서 바뀐 것」 한 단락을 넣는다

    python3 scripts/build_gemini.py <스킬 폴더> <나올 zip>
"""
import os
import sys
import zipfile

KEEP = {".md", ".txt", ".csv", ".pdf"}  # .py 가 있으면 Gemini 가 「실행 코드 포함」으로 스킬을 거절한다
AS_TEXT = {".html", ".htm", ".json", ".js", ".css", ".svg", ".toml", ".yaml", ".yml"}
DROP_NAMES = {"LICENSE"}  # 확장자 없는 파일은 LICENSE.txt 로
MAX_BYTES = 40_000  # 스킬 전체가 대화 맥락에 실리므로 큰 예시 출력물은 뺀다
DROP_DIRS = {"scripts", "tools"}  # Gemini 앱은 스킬 폴더의 스크립트를 돌리지 못한다

NOTE = """
> **Gemini 판:** Gemini 스킬 올리기가 받는 형식(PDF·CSV·PY·TXT·MD) 때문에, 이 폴더의 `.html`·`.json` 같은 글자 파일은 이름 끝에 `.txt` 를 붙여 넣었다(예: `a.html` → `a.html.txt`). 아래에서 그 파일을 가리키면 `.txt` 붙은 파일을 읽는다. 이 판에는 `scripts/`·`tools/` 의 코드(빌더·검사·꺼내기)와 큰 예시·그림이 없다. 그러니 스크립트를 돌리는 길은 건너뛰고, 남은 예시(`.html.txt`)와 `reference/` 규칙을 보고 HTML 한 파일을 직접 짜서 내준다. 검사를 못 돌리니 형식 규칙을 한 번 더 대조한다.
"""


def build(src, out):
    name = os.path.basename(os.path.normpath(src))
    kept, dropped = [], []
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for root, dirs, files in os.walk(src):
            dirs[:] = [d for d in dirs if not d.startswith(".") and not (root == src and d in DROP_DIRS)]
            for f in sorted(files):
                if f.startswith("."):
                    continue
                p = os.path.join(root, f)
                rel = os.path.relpath(p, src)
                ext = os.path.splitext(f)[1].lower()
                size = os.path.getsize(p)
                if f == "SKILL.md":
                    with open(p, encoding="utf-8") as fh:
                        s = fh.read()
                    if s.startswith("---"):
                        end = s.index("---", 3) + 3
                        s = s[:end] + "\n" + NOTE + s[end:]
                    z.writestr(f"{name}/SKILL.md", s)
                    kept.append(rel)
                elif f in DROP_NAMES:
                    z.write(p, f"{name}/{rel}.txt")
                    kept.append(rel + ".txt")
                elif ext in KEEP and size <= MAX_BYTES:
                    z.write(p, f"{name}/{rel}")
                    kept.append(rel)
                elif ext in AS_TEXT and size <= MAX_BYTES:
                    z.write(p, f"{name}/{rel}.txt")
                    kept.append(rel + ".txt")
                else:
                    dropped.append(rel)
    print(f"{out}: 넣음 {len(kept)}, 뺌 {len(dropped)} ({', '.join(dropped[:8])}{'…' if len(dropped) > 8 else ''})")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    build(sys.argv[1], sys.argv[2])
