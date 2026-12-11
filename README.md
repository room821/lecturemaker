# 교안 스킬 (lecture-deck)

AI에게 「n주차 교안 만들어 줘」라고 하면 대학 수업용 교안을 **HTML 한 파일**로 만들어 주는 스킬이에요. 장마다 1920×1080 슬라이드이고, [페디(phedy.ai)](https://phedy.ai) 반에 그대로 올려 학생이 장을 넘기며 볼 수 있어요. Claude, Codex, Gemini, ChatGPT 어디서나 쓸 수 있어요.

![개념 수업 교안 예시](examples/decks/concept/sheet.jpg)

![사례 토론 수업 교안 예시](examples/decks/case/sheet.jpg)

## 무엇을 해 주나

- **수업 갈래에 맞춘 짜임:** 개념·실습·사례 토론·증명 수업마다 표지, 도입 질문, 본문, 확인 질문, 정리 순서를 맞춰 짜요.
- **교수 자료 그대로:** 강의 PDF·PPT를 주면 그 안의 그림을 꺼내 쓰고, 자료에 없는 수치나 인용은 지어내지 않아요.
- **장마다 말할 원고:** 발표자 노트에 장별 원고가 들어가요. 원고에서 부른 책·작품 이름이 화면에 없으면 알려 줘요.
- **시간에 맞춘 범위:** 50분에 다 못 넣는 주제는 지우지 않고 「수업 뒤 읽기」 장으로 남기고, 넣은 것·읽기로 보낸 것·뺀 것을 알려 줘요.
- **형식 검사:** 글 넘침, 깨진 그림, 페디에서 안 열리는 형식을 만든 뒤 스스로 검사해요.
- **편집용 PPTX:** 요청하면 고칠 수 있는 PPTX도 함께 만들어요.
- **스타일 맞추기:** 예전 교안(PPTX·PDF·HTML)을 주면 색·글꼴·짜임을 재서 비슷하게 맞춰요.

## 설치

**Claude Code**

```
/plugin marketplace add room821/lecturemaker
/plugin install lecture-deck@room821
```

교안 스킬, [시각 자료 스킬](lecture-sim/), 페디 재료 연결(MCP)이 한 번에 들어가요.

**Claude 앱(claude.ai·데스크톱)**: 사용자 지정 → 플러그인 → 추가 → 마켓플레이스 추가에 `room821/lecturemaker`를 넣고 lecture-deck을 설치해요. 설정 → 기능에서 「코드 실행 및 파일 만들기」를 켜 두세요.

**Codex**

```
codex plugin marketplace add room821/lecturemaker
codex plugin add lecture-deck@room821
codex plugin add lecture-sim@room821
```

**그 밖의 도구(Cursor, Gemini CLI 등)**

```
npx skills add room821/lecturemaker -g
npx skills add https://github.com/room821/lecturemaker/tree/main/lecture-sim -g
```

### 업데이트

이 저장소에 고친 내용이 올라오면 이렇게 받아요.

| 쓰는 곳 | 받는 법 |
|---|---|
| Claude 앱 | 저절로 받아요. 바로 받으려면 플러그인 화면에서 「업데이트 확인」 |
| Claude Code | `/plugin` → Marketplaces → room821에서 자동 업데이트를 켜 두면 저절로 받아요. 한 번만 받으려면 `claude plugin marketplace update room821` 뒤 `claude plugin update lecture-deck@room821`(시각 자료는 `lecture-sim@room821`) |
| Codex | `codex plugin marketplace upgrade room821` 뒤 설치 두 줄(`codex plugin add …`)을 다시 |
| npx skills | `npx skills update -g` |
| Gemini(웹·Mac 앱) | 아래 링크로 추가했으면 저절로 받아요 |
| ChatGPT 웹 | 새 릴리스 파일을 다시 올려요 |

## 쓰는 법

새 대화에서 이렇게 요청해요.

```
(과목) n주차 「(주제)」 50분 교안 만들어 줘. 교재는 (교재 이름) (n)장.
개조식으로, 중간에 확인 질문 하나 넣어 줘.
```

```
(강의 노트 PDF를 붙이고)
이 노트로 n주차 교안 만들어 줘. 노트 순서와 용어 그대로, 75분 수업.
```

```
(예전 교안 PPTX를 붙이고)
이 교안 스타일로 n주차 교안 만들어 줘.
```

결과로 `slides.html` 한 파일이 나와요. 페디 반 → n주차 → 교안 → 파일 올리기로 올리면 돼요. 브라우저에서 바로 열어 ← → 키로 넘겨 볼 수도 있어요.

교수용 짧은 안내는 [`plugin/README.md`](plugin/README.md)에 있어요(zip 안에도 들어가요).

<details>
<summary>ChatGPT·Gemini 웹에서 쓰려면</summary>

Gemini는 링크를 열어 「스킬 추가」를 누르면 돼요. 새 판도 저절로 받아요. ChatGPT는 [릴리스](https://github.com/room821/lecturemaker/releases/latest) 파일을 올려요.

| 쓰는 곳 | 올리는 파일과 곳 | 부르는 법 |
|---|---|---|
| Gemini(웹·Mac 앱) | [교안 스킬 링크](https://gemini.google.com/customize/skills/d/1FJPdMYeFoTl8dcTlYO5DosbMWfHuteBT)를 열고 「스킬 추가」(시각 자료는 [시각 자료 스킬 링크](https://gemini.google.com/customize/skills/d/1RUD4byOXPcQIO3PPtZ0LdXnBHEgj3mYx)) | 입력창에 `@lecture-deck`을 붙여 요청 |
| ChatGPT(스킬 메뉴가 있는 계정) | `lecture-deck.zip` → 스킬 → 추가 → 컴퓨터에서 업로드 → 카드 옆 `+`로 설치 | 위쪽을 Work로 바꾸고 요청. Chat에서는 스킬 대신 그림을 그려요 |
| ChatGPT(스킬 메뉴가 없는 계정) | `lecture-deck-chat.md`와 `lecture-deck-chat-code.zip`을 프로젝트 파일로 | 그 프로젝트에서 요청 |

</details>

## 필요한 것

- **코드 실행이 되는 환경**(Claude Code, Codex, Gemini CLI, claude.ai·ChatGPT의 코드 실행)에서 가장 잘 돼요. Python 3이면 되고, 그림 꺼내기에는 PyMuPDF·python-pptx를 써요.
- 코드 실행이 안 되는 곳에서는 뼈대 HTML을 보고 직접 짜요. 이때는 검사가 빠지므로 결과를 한 번 열어 보세요.
- 검사에서 실제 화면까지 돌려 보려면 Node와 playwright가 필요해요. 없어도 형식 검사는 돼요.

## 시각 자료 스킬과 함께

위대로 설치하면 [시각 자료 스킬(lecture-sim/)](lecture-sim/)도 함께 들어가요. 「n주차 교안이랑 시각 자료 같이 만들어 줘」처럼 요청할 수 있어요.

---

## 개발자용

### 구조

| 경로 | 내용 |
|---|---|
| `SKILL.md` | 스킬 본문(모델이 읽음) |
| `reference/format.md` | 교안 형식(페디 형식 사양 사본) |
| `reference/craft.md` | 잘 만드는 법, 장 짜기, AI 티 기준 |
| `reference/deck-json.md`, `reference/script-examples.md` | 장 종류와 칸, 원고 쓰는 법 |
| `examples/minimal-deck.html` | 뼈대(머리 줄·꼬리 줄·글꼴·넘기기 스크립트)와 5장 예시 |
| `examples/glycolysis/slides.html` | 9장 예시(그림·수식·발문·시각 자료 소개 장) |
| `examples/decks/<concept·practicum·case·proof>/` | 수업 갈래별 본보기 deck.json·sheet.jpg |
| `scripts/build_deck.py` | 빌더. deck.json(장 종류+내용) → slides.html, 형식·넘침·범위 검사와 장 사진까지 |
| `scripts/check_deck.mjs`, `scripts/check_deck.py` | 형식 검사(페디 깨짐 확인과 같은 항목). `--render`는 playwright가 있을 때 |
| `scripts/extract_media.py` | 교수 PPT·PDF의 그림을 쪽마다 꺼내 WebP로 줄임 |
| `scripts/shoot_figs.py`, `scripts/style_profile.py` | 그림·원고 나란히 찍기, 본보기 교안의 스타일 재기 |
| `scripts/build_onefile.py` | ChatGPT·Gemini 웹용 지시문 md와 코드 zip 만들기 |
| `scripts/build_gemini.py` | Gemini 스킬 올리기용 zip 만들기(받는 형식으로 바꾸고 큰 예시·스크립트는 뺌) |
| `scripts/build_plugin.sh` | 릴리스 zip 만들기 |
| `catalogs/color-schemes.json` | 학교 색에 가까운 강조색 고를 때 참고 |
| `.claude-plugin/` | Claude Code 플러그인·마켓 정보 |
| `lecture-sim/` | 시각 자료 스킬(옛 lecture-simulator 저장소를 기록째 합침) |
| `mcp/` | 연결 주소 mcp.phedy.ai(Cloudflare Worker): 재료 찾기 도구 |
| `tests/` | 빌더 테스트 |

### 검사와 테스트

```bash
python3 -m unittest discover tests
node scripts/check_deck.mjs examples/glycolysis/slides.html --render
```

### 릴리스 zip 만들기

```bash
bash scripts/build_plugin.sh
# → dist/phedy-lecture.zip(두 스킬 묶음), dist/lecture-deck.zip, dist/lecture-sim.zip, Gemini용 *-gemini.zip, ChatGPT용 지시문과 코드 zip
```

Gemini 공유 링크는 회사 계정(marketing@room821.im) Drive의 스킬 파일을 가리켜요. 그 계정의 Gemini 스킬 화면에서 고치거나 「스킬 바꾸기」로 새 `*-gemini.zip`을 올리면, 링크와 Drive 파일은 그대로고 링크로 추가한 사람에게 저절로 반영돼요. 바꾼 뒤 그 계정 목록에서 스킬이 「설치됨」에서 빠질 수 있으니 「설치」를 다시 눌러 둬요.

### 로컬에서 고치며 쓰기

```bash
./install.sh   # ~/.claude/skills/lecture-deck, ~/.agents/skills/lecture-deck 로 연결
```

## 라이선스

- 코드·문서·예시 교안: [MIT](LICENSE). 수업, 연구, 학교·회사 업무 어디에나 자유롭게 쓰고 고쳐서 다시 내도 돼요. 저작권 표시와 라이선스 문구만 남겨 주세요.
- 예시 교안의 그림은 직접 그린 것이라 위와 같아요.
- 교안이 불러 쓰는 글꼴(Pretendard, OFL 1.1)과 수식 표시(KaTeX, MIT)는 저장소에 넣지 않고 주소로 불러와요. 각자의 라이선스를 따라요.
- 스킬로 만든 교안은 만든 사람의 것이에요.

## 만든 곳

[room821](https://phedy.ai) · 문의는 [페디](https://phedy.ai) 사이트의 문의하기로 보내 주세요.
