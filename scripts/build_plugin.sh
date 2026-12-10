#!/usr/bin/env bash
# phedy-lecture 플러그인 zip 만들기.
# 두 저장소(lecturemaker, lecture-simulator)가 나란히 있어야 한다:
#   <폴더>/lecturemaker        ← 이 스크립트
#   <폴더>/lecture-simulator   (다른 곳이면 SIM_DIR=경로)
#
# 나오는 것(dist/):
#   phedy-lecture.zip   플러그인 하나(.claude-plugin/plugin.json + skills/lecture-deck + skills/lecture-sim)
#   lecture-deck.zip    스킬 하나만(스킬 올리기 화면용)
#   lecture-sim.zip     스킬 하나만
#   교안-지시문.md + 교안-코드.zip   ChatGPT·Gemini 용(둘 다 올림)
#
# Usage: bash scripts/build_plugin.sh
set -euo pipefail

DECK_DIR="$(cd "$(dirname "$0")/.." && pwd)"
SIM_DIR="${SIM_DIR:-$DECK_DIR/../lecture-simulator}"
SIM_DIR="$(cd "$SIM_DIR" && pwd)"
DIST="$DECK_DIR/dist"
STAGE="$DIST/stage"

[[ -f "$SIM_DIR/SKILL.md" ]] || { echo "lecture-simulator 를 찾지 못함: $SIM_DIR (SIM_DIR=경로 로 지정)"; exit 1; }
command -v zip >/dev/null || { echo "zip 명령이 필요함"; exit 1; }

# dist/stage 만 새로 만든다(dist 밖은 건드리지 않음)
mkdir -p "$DIST"
if [[ -d "$STAGE" ]]; then find "$STAGE" -mindepth 1 -delete; fi
mkdir -p "$STAGE/phedy-lecture/skills"

copy_skill() { # <원본 폴더> <스킬 이름> <넣을 목록...>
  local src="$1" name="$2"; shift 2
  local dst="$STAGE/phedy-lecture/skills/$name"
  mkdir -p "$dst"
  for item in "$@"; do
    # 앞에 ? 가 붙은 것은 없어도 됨(시각 자료 스킬은 다른 세션이 구조를 바꾸는 중이라 있는 것만 담는다)
    if [[ "$item" == \?* ]]; then item="${item#\?}"; [[ -e "$src/$item" ]] || { echo "건너뜀(없음): $name/$item"; continue; }; fi
    [[ -e "$src/$item" ]] || { echo "없음: $src/$item"; exit 1; }
    mkdir -p "$dst/$(dirname "$item")"
    cp -R "$src/$item" "$dst/$item"
  done
}

# 교안: 개발용 갤러리·설치 스크립트·dist 는 넣지 않는다
copy_skill "$DECK_DIR" lecture-deck \
  SKILL.md LICENSE reference catalogs examples \
  scripts/build_deck.py scripts/check_deck.mjs scripts/check_deck.py scripts/shoot_figs.py scripts/shoot_deck.py scripts/floor_check.py scripts/gate.py scripts/extract_media.py scripts/style_profile.py

# 시각 자료: 개발용 갤러리(index.html)는 넣지 않는다
copy_skill "$SIM_DIR" lecture-sim \
  SKILL.md LICENSE reference '?catalogs' '?schemas' '?labs' examples '?tools' \
  '?scripts/build_sim.mjs' scripts/check_sim.mjs

# 등록한 스킬이 작업마다 최신판을 받도록, 원본 저장소마다 받을 파일 목록을 쓴다(skill-files.txt, 커밋·푸시해야 반영)
python3 "$DECK_DIR/scripts/write_manifest.py" "$STAGE/phedy-lecture/skills/lecture-deck" "$DECK_DIR"
python3 "$DECK_DIR/scripts/write_manifest.py" "$STAGE/phedy-lecture/skills/lecture-sim" "$SIM_DIR"

# 묶음용 plugin.json 은 plugin/plugin.json 에 둔다(.claude-plugin/ 안에 두면 Claude 앱 마켓이 「중첩 plugin.json」으로 lecture-deck 을 건너뜀)
mkdir -p "$STAGE/phedy-lecture/.claude-plugin"
cp "$DECK_DIR/plugin/plugin.json" "$STAGE/phedy-lecture/.claude-plugin/plugin.json"
cp "$DECK_DIR/plugin/README.md" "$STAGE/phedy-lecture/README.md"
cp "$DECK_DIR/LICENSE" "$STAGE/phedy-lecture/LICENSE"
cp "$DECK_DIR/plugin/.mcp.json" "$STAGE/phedy-lecture/.mcp.json"   # 페디 재료 연결(원격 MCP, 로그인 없음)
# 스킬 기능이 없는 AI(ChatGPT·Gemini)용: 규칙 md + 코드 zip 두 파일(스킬의 SKILL.md + scripts 처럼). zip 안과 dist 에 따로
python3 "$DECK_DIR/scripts/build_onefile.py" --out "$STAGE/phedy-lecture/교안-지시문.md"
cp "$STAGE/phedy-lecture/교안-지시문.md" "$DIST/교안-지시문.md"
cp "$STAGE/phedy-lecture/교안-코드.zip" "$DIST/교안-코드.zip"

# 개인 경로·비밀값이 섞이지 않았는지 마지막 확인
if grep -rIlE "/Users/|/home/[a-z]|api[_-]?key\s*[:=]|sk-[A-Za-z0-9]{20}" "$STAGE" >/dev/null; then
  echo "개인 경로나 비밀값처럼 보이는 것이 있음:"; grep -rInE "/Users/|/home/[a-z]|api[_-]?key\s*[:=]|sk-[A-Za-z0-9]{20}" "$STAGE" | cut -c1-160; exit 1
fi
find "$STAGE" -name .DS_Store -delete

for f in phedy-lecture.zip lecture-deck.zip lecture-sim.zip lecture-deck-gemini.zip lecture-sim-gemini.zip; do [[ -f "$DIST/$f" ]] && rm "$DIST/$f"; done
# Gemini 웹 스킬 올리기는 md·py·txt·csv·pdf 만 받는다 → 그 형식으로 바꾼 zip.
# Gemini 는 한국 계정에서 phedy MCP 를 못 붙이니 지침 전체를 담은 판으로 먼저 만든다
python3 "$DECK_DIR/scripts/build_gemini.py" "$STAGE/phedy-lecture/skills/lecture-deck" "$DIST/lecture-deck-gemini.zip"
python3 "$DECK_DIR/scripts/build_gemini.py" "$STAGE/phedy-lecture/skills/lecture-sim" "$DIST/lecture-sim-gemini.zip"
# 나머지 묶음(Claude 플러그인·스킬 zip·ChatGPT)은 phedy MCP 가 붙어 있어 지침을 서버에서 받는 얇은 꼴로 바꾼다.
# 원래 지침은 GUIDE-offline.md 로 남아 서버가 안 될 때 쓴다
python3 "$DECK_DIR/scripts/thin_skill.py" "$STAGE/phedy-lecture/skills/lecture-deck" lecture-deck
python3 "$DECK_DIR/scripts/thin_skill.py" "$STAGE/phedy-lecture/skills/lecture-sim" lecture-sim
cp "$DECK_DIR/scripts/fetch_latest.py" "$STAGE/phedy-lecture/skills/lecture-sim/fetch_latest.py"
cp "$DECK_DIR/scripts/fetch_latest.py" "$STAGE/phedy-lecture/skills/lecture-deck/fetch_latest.py"
# 한 번 설치용(ChatGPT 「이 주소의 스킬 설치」·Claude 스킬 올리기): 얇은 SKILL.md + fetch_latest.py + 대비 지침만.
# 설치한 뒤로는 작업마다 최신판을 받으니 이 폴더는 받는 법이 바뀔 때만 바뀐다(커밋·푸시해야 반영)
for k in lecture-deck lecture-sim; do
  mkdir -p "$DECK_DIR/install/$k"
  for f in SKILL.md fetch_latest.py GUIDE-offline.md; do cp "$STAGE/phedy-lecture/skills/$k/$f" "$DECK_DIR/install/$k/$f"; done
done
(cd "$STAGE" && zip -qr -X "$DIST/phedy-lecture.zip" phedy-lecture)
(cd "$STAGE/phedy-lecture/skills" && zip -qr -X "$DIST/lecture-deck.zip" lecture-deck && zip -qr -X "$DIST/lecture-sim.zip" lecture-sim)

# ChatGPT 플러그인 디렉터리 제출용: 뿌리에 plugin.json(portable 형식) + skills/ + assets/
CG="$STAGE/phedy-lecture-chatgpt"
mkdir -p "$CG/assets"
cp -R "$STAGE/phedy-lecture/skills" "$CG/skills"
cp "$DECK_DIR/plugin/chatgpt-plugin.json" "$CG/plugin.json"
cp "$DECK_DIR/plugin/chatgpt-mcp.json" "$CG/mcp.json"   # 디렉터리는 스킬만 있는 제출을 받지 않고, 올린 뒤엔 MCP 를 더하거나 뺄 수 없다
cp "$DECK_DIR/plugin/assets/logo.png" "$CG/assets/logo.png"
cp "$DECK_DIR/LICENSE" "$CG/LICENSE"
[[ -f "$DIST/phedy-lecture-chatgpt.zip" ]] && rm "$DIST/phedy-lecture-chatgpt.zip"
(cd "$CG" && zip -qr -X "$DIST/phedy-lecture-chatgpt.zip" .)

ls -l "$DIST"/*.zip | awk '{print $5, $9}'
echo "플러그인: $DIST/phedy-lecture.zip"
