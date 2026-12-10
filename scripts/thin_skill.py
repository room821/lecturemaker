#!/usr/bin/env python3
"""묶음에 넣을 스킬을 「작업마다 최신판을 GitHub 에서 받는」 얇은 꼴로 바꾼다.

원래 SKILL.md 는 GUIDE-offline.md 로 옮겨 최신판을 못 받을 때 쓰고, 그 자리에는 같은 앞머리(name·description)에
「fetch_latest.py 로 지침·코드 최신판을 받아 따르라」는 본문을 둔다. 저장소에 푸시하면 등록한 사람 모두가
다음 작업부터 새 판을 쓴다 — 묶음을 다시 올리지 않는다.

Usage: python3 thin_skill.py <스킬 폴더> <스킬 이름>
"""
import sys
from pathlib import Path

BODY = """
# {name}

이 스킬은 등록만 해 두면 된다. 지침과 코드의 최신판은 작업할 때마다 GitHub 에서 받는다.

## 시작할 때 한 번

1. 코드를 돌릴 수 있으면 이 스킬 폴더의 `fetch_latest.py` 를 돌린다:
   `python3 <이 스킬 폴더>/fetch_latest.py {name} <작업 폴더>/phedy-skill/{name}`
   성공하면 마지막 줄이 받은 폴더다. 그 폴더의 `SKILL.md` 를 읽고 그것을 이 스킬의 지침으로 그대로 따른다.
   지침의 `<SKILL>` 은 받은 그 폴더다(지침이 가리키는 reference·scripts 도 그 폴더 안에 있다).
2. 코드를 못 돌리지만 phedy 연결(MCP)의 `get_guide` 도구가 있으면 `{{"skill": "{name}"}}` 로 지침을 받아 따르고,
   지침이 가리키는 글 파일은 `path` 를 붙여 받는다.

## 최신판을 못 받을 때

`fetch_latest.py` 가 실패하고(1 로 끝남) `get_guide` 도 안 되면, 이 폴더의 `GUIDE-offline.md` 를 지침으로 삼는다.
그때 `<SKILL>` 은 이 스킬 폴더다.
"""


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    folder, name = Path(sys.argv[1]), sys.argv[2]
    skill = folder / "SKILL.md"
    src = skill.read_text(encoding="utf-8")
    if not src.startswith("---\n"):
        print(f"앞머리(---) 없음: {skill}")
        return 1
    end = src.index("\n---", 4)
    front = src[: end + 4]
    (folder / "GUIDE-offline.md").write_text(src, encoding="utf-8")
    skill.write_text(front + "\n" + BODY.format(name=name), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
