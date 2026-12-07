# lecturemaker — 교안 스킬 (lecture-deck)

대학 수업 교안을 HTML 한 파일(장마다 1920×1080)로 만드는 스킬. 페디(phedy.ai) 반의 교안 활동에 그대로 올린다. lecture-simulator(시각 자료 스킬)와 함께 플러그인 `phedy-lecture` 하나로 묶어 배포한다.

교수용 안내(설치 3단계, 지시문 예시): `plugin/README.md` — zip 안에도 들어간다.

## 설치

| 쓰는 곳 | 설치 |
|---|---|
| Claude Code | `/plugin marketplace add room821/lecturemaker` 다음 `/plugin install lecture-deck@room821` (시각 자료 스킬은 `lecture-sim@room821`) |
| Claude(claude.ai·데스크톱 앱) | [릴리스](https://github.com/room821/lecturemaker/releases/latest)에서 `lecture-deck.zip` 을 받아 설정 → 기능 → 스킬 올리기(「코드 실행 및 파일 만들기」를 켠 뒤) |
| Codex | `git clone https://github.com/room821/lecturemaker ~/.agents/skills/lecture-deck` 뒤 Codex 다시 시작 |
| Gemini CLI | `gemini skills install https://github.com/room821/lecturemaker` |
| ChatGPT·Gemini 웹 | [릴리스](https://github.com/room821/lecturemaker/releases/latest)의 `lecture-deck-chat.md`(지시문)와 `lecture-deck-chat-code.zip`(코드) 두 파일을 대화에 올리고 「n주차 교안 만들어 줘」 |

만든 `slides.html` 은 페디 반 → n주차 → 교안 → 파일 올리기로 올린다.

## 구조

| 경로 | 내용 |
|---|---|
| `SKILL.md` | 스킬 본문(모델이 읽음) |
| `reference/format.md` | 교안 형식. 페디 「형식 사양」(2026-11-30 첫 판)의 사본 |
| `reference/craft.md` | 잘 만드는 법, 장 짜기, AI 티 기준 |
| `examples/minimal-deck.html` | 뼈대(머리 줄·꼬리 줄·글꼴·넘기기 스크립트)와 5장 예시 |
| `examples/glycolysis/slides.html` | 9장 예시(그림·수식·발문·시각 자료 소개 장) |
| `examples/decks/<concept·practicum·case·proof>/` | 수업 갈래별 본보기 deck.json·sheet.jpg(개념·실습·사례·증명) |
| `reference/deck-json.md`, `reference/script-examples.md` | 장 종류와 칸, 원고 쓰는 법 |
| `scripts/build_deck.py` | 빌더. deck.json(장 종류+내용) → slides.html, 형식·넘침·범위 검사와 장 사진까지 |
| `scripts/shoot_figs.py`, `scripts/style_profile.py` | 그림·원고 나란히 찍기, 본보기 교안(pptx·pdf·html)의 스타일 재기 |
| `catalogs/color-schemes.json` | 학교 색에 가까운 강조색 고를 때 참고 |
| `scripts/check_deck.mjs`, `check_deck.py` | 형식 검사(페디 깨짐 확인과 같은 항목). `--render` 는 playwright 가 있을 때 |
| `scripts/extract_media.py` | 교수 PPT·PDF 의 그림을 장(쪽)마다 꺼내 WebP 로 줄임(고르지는 않음) |
| `scripts/build_onefile.py` | ChatGPT·Gemini 용 지시문(규칙 md)과 코드 zip(교안-코드.zip) 만들기 |
| `scripts/build_plugin.sh` | 플러그인 zip 만들기(옆에 lecture-simulator 필요) |
| `plugin/` | 플러그인 정보(`.claude-plugin/plugin.json`)와 교수용 안내 |
| `gallery/index.html` | 색 비교 화면(개발용, zip 에 안 들어감) |

코드 실행이 되는 환경에서는 모델이 장 종류를 골라 내용만 채운 `deck.json` 을 쓰고 빌더가 `slides.html` 로 찍는다. 50분에 다 못 넣는 주제는 지우지 않고 「수업 뒤 읽기」 장(`after`)으로 남기고, 넣음·읽기·뺌을 범위 줄로 알린다. 코드 실행이 안 되면 `examples/minimal-deck.html` 뼈대로 HTML 을 직접 짠다. 편집용 PPTX 는 요청 시 모델이 python-pptx 로 만든다.

## 플러그인 zip 만들기

```bash
# lecturemaker 와 lecture-simulator 를 같은 폴더에 받아 두고
bash scripts/build_plugin.sh
# → dist/phedy-lecture.zip (플러그인), dist/lecture-deck.zip, dist/lecture-sim.zip (스킬 하나씩)
```

## 검사

```bash
node scripts/check_deck.mjs examples/glycolysis/slides.html --render
```

## 개발자 설치(Claude Code, Codex)

```bash
./install.sh   # ~/.claude/skills/lecture-deck, ~/.agents/skills/lecture-deck 로 연결
```
