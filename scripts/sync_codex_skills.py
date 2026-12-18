#!/usr/bin/env python3
"""Codex 용 스킬 길잡이를 만든다.

Codex 는 플러그인의 `.codex-plugin/plugin.json` 이 가리키는 `skills/<이름>/SKILL.md` 만 스킬로 읽고,
설치할 때 심볼릭 링크는 버린다. 본문은 플러그인 맨 위 SKILL.md 하나로 두고,
`.codex-plugin/skills/<이름>/SKILL.md` 에는 같은 이름·설명과 본문 위치만 적는다.
Claude·npx 는 숨은 폴더 `.codex-plugin/` 을 보지 않으므로 스킬이 겹치지 않는다.

사용: python3 scripts/sync_codex_skills.py [--check] [plugin_root ...]
"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ROOTS = [REPO, REPO / "lecture-sim"]

BODY = """
# {name} (Codex 길잡이)

이 스킬의 본문은 이 플러그인 맨 위의 `SKILL.md` 다. 이 파일에서 `../../../SKILL.md` 에 있다.
그 파일을 먼저 끝까지 읽고 그대로 따른다.

그 파일이 말하는 `<SKILL>`(스킬 폴더)은 이 파일의 폴더가 아니라 그 `SKILL.md` 가 있는 플러그인 맨 위 폴더다.
`scripts/`·`reference/` 같은 상대 경로도 모두 그 폴더를 기준으로 푼다.
"""


def frontmatter(skill_md: Path) -> tuple[str, str]:
    text = skill_md.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise SystemExit(f"{skill_md}: 머리말(---)이 없다")
    head = text[4:text.index("\n---", 4)]
    fields = {}
    for line in head.splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip()
    return fields["name"], fields["description"]


def render(root: Path) -> dict[Path, str]:
    name, desc = frontmatter(root / "SKILL.md")
    manifest = {"name": name, "description": desc, "skills": "./.codex-plugin/skills/"}
    claude_manifest = root / ".claude-plugin" / "plugin.json"
    if claude_manifest.exists():
        version = json.loads(claude_manifest.read_text(encoding="utf-8")).get("version")
        if version:
            manifest["version"] = version
    if (root / ".mcp.json").exists():
        manifest["mcpServers"] = "./.mcp.json"
    pointer = f"---\nname: {name}\ndescription: {desc}\n---\n" + BODY.format(name=name)
    return {
        root / ".codex-plugin" / "plugin.json": json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        root / ".codex-plugin" / "skills" / name / "SKILL.md": pointer,
    }


def main(argv: list[str]) -> int:
    check = "--check" in argv
    roots = [Path(a).resolve() for a in argv if not a.startswith("--")] or ROOTS
    stale = []
    for root in roots:
        for path, content in render(root).items():
            current = path.read_text(encoding="utf-8") if path.exists() else None
            if current == content:
                continue
            if check:
                stale.append(path)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")
                print(f"wrote {path.relative_to(root.parent if root != REPO else REPO)}")
    if stale:
        print("Codex 길잡이가 SKILL.md 와 다르다. python3 scripts/sync_codex_skills.py 로 다시 만든다:")
        for p in stale:
            print(f"  {p}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
