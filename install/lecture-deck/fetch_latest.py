#!/usr/bin/env python3
"""스킬의 최신판(지침·코드 전부)을 GitHub 에서 받아 작업 폴더에 푼다.

등록한 스킬 묶음 안에는 이 파일과 얇은 SKILL.md 만 있으면 된다. 저장소에 푸시하면 다음 작업부터
모두가 새 판을 쓴다 — 묶음을 다시 올릴 일이 없다.

받는 곳은 raw.githubusercontent.com 하나뿐이다(ChatGPT·Claude 실행 환경 모두 기본으로 열려 있는 곳).
  1) room821/lecturemaker 의 main 에서 skills.json 을 읽어 스킬별 저장소·파일 목록 위치를 안다.
  2) 그 목록(파일 경로 한 줄에 하나)의 파일을 하나씩 받는다.
저장소 구조가 바뀌어도 skills.json 만 고치면 되도록, 이 파일에는 skills.json 주소 말고는 적지 않는다.

Usage: python3 fetch_latest.py <스킬 이름> [받을 폴더]
성공하면 마지막 줄에 받은 폴더 경로를 찍고 0 으로 끝난다. 실패하면 1 — 그때는 묶음 안의 판을 쓴다.
"""
import json
import os
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import PurePosixPath

INDEX_URL = os.environ.get("PHEDY_SKILL_INDEX") or "https://raw.githubusercontent.com/room821/lecturemaker/main/skills.json"
TIMEOUT = 20


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "phedy-skill-fetch"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as res:
        return res.read()


def safe(rel: str) -> bool:
    p = PurePosixPath(rel)
    return bool(rel) and not p.is_absolute() and ".." not in p.parts


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    name = sys.argv[1]
    dest = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.getcwd(), "phedy-skill", name))
    try:
        index = json.loads(get(INDEX_URL))
        entry = index["skills"][name]
        base = entry["base"].rstrip("/")
        files = [l.strip() for l in get(f"{base}/{entry['manifest']}").decode("utf-8").splitlines()]
        files = [f for f in files if f and not f.startswith("#")]
        if "SKILL.md" not in files or not all(safe(f) for f in files):
            raise ValueError("파일 목록이 이상함")

        def one(rel: str) -> None:
            data = get(f"{base}/{rel}")
            out = os.path.join(dest, *PurePosixPath(rel).parts)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            with open(out, "wb") as fh:
                fh.write(data)

        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(one, files))
    except Exception as e:  # noqa: BLE001 — 어떤 실패든 묶음 안의 판으로 넘어가면 된다
        print(f"최신판을 받지 못함: {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    print(f"받은 파일 {len(files)}개 ({entry.get('version', 'main')})")
    print(dest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
