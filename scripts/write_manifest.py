#!/usr/bin/env python3
"""스킬 묶음에 든 파일 목록(skill-files.txt)을 원본 저장소에 쓴다. fetch_latest.py 가 이 목록대로 받는다.

묶음 폴더(빌드가 원본에서 고른 것)와 원본 저장소의 git 추적 파일이 겹치는 것만 적는다 —
푸시되지 않은 파일을 적으면 받는 쪽에서 404 가 난다.

Usage: python3 write_manifest.py <묶음 스킬 폴더> <원본 저장소 폴더>
"""
import subprocess
import sys
from pathlib import Path


def main() -> int:
    staged, repo = Path(sys.argv[1]), Path(sys.argv[2])
    tracked = set(subprocess.run(["git", "ls-files"], cwd=repo, capture_output=True, text=True, check=True).stdout.splitlines())
    files = sorted(p.relative_to(staged).as_posix() for p in staged.rglob("*") if p.is_file())
    keep = [f for f in files if f in tracked]
    missing = [f for f in files if f not in tracked]
    if "SKILL.md" not in keep:
        print(f"SKILL.md 가 추적되지 않음: {repo}")
        return 1
    (repo / "skill-files.txt").write_text("# fetch_latest.py 가 받는 파일. scripts/build_plugin.sh 가 만든다\n" + "\n".join(keep) + "\n", encoding="utf-8")
    print(f"skill-files.txt: {len(keep)}개" + (f" (커밋 안 된 것 빼고: {', '.join(missing[:5])})" if missing else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
