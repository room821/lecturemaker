#!/usr/bin/env python3
"""묶음에 넣을 스킬을 「최신 지침을 서버에서 받는」 얇은 꼴로 바꾼다.

원래 SKILL.md 는 GUIDE-offline.md 로 옮겨 서버가 안 될 때 쓰고, 그 자리에는 같은 앞머리(name·description)에
「phedy MCP 의 get_guide 로 최신 지침을 받아 따르라」는 본문을 둔다. 저장소에 푸시하면 등록한 사람 모두가
다음 작업부터 새 지침을 받는다. 실행 코드(scripts/)는 묶음 안의 것을 그대로 쓴다.

Usage: python3 thin_skill.py <스킬 폴더> <스킬 이름>
"""
import sys
from pathlib import Path

BODY = """
# {name}

이 스킬의 지침은 페디 서버에서 최신판을 받아 쓴다. 저장소가 고쳐지면 다시 설치하지 않아도 바로 바뀐다.

## 시작할 때 한 번

1. phedy 연결(MCP)의 `get_guide` 도구를 `{{"skill": "{name}"}}` 로 부른다. 돌아온 글이 이 스킬의 지침 전체다. 그것을 그대로 따른다.
2. 지침이 `reference/…`, `catalogs/…`, `schemas/…` 파일을 읽으라고 하면 `get_guide` 에 `path` 를 붙여 받는다(예: `{{"skill": "{name}", "path": "reference/craft.md"}}`).
3. 지침의 `<SKILL>` 은 이 스킬 폴더다. `scripts/` 의 코드는 이 폴더 안의 것을 그대로 돌린다(서버는 코드를 내주지 않는다).

## 서버가 안 될 때

`get_guide` 도구가 없거나 오류를 돌려주면, 이 폴더의 `GUIDE-offline.md` 를 지침으로 삼고 `reference/` 등도 이 폴더 안의 것을 읽는다.
최신 지침에 적힌 스크립트 옵션이 이 폴더의 스크립트에 없다는 오류가 나도 `GUIDE-offline.md` 를 따른다.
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
