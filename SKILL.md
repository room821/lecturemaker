---
name: lecture-maker
description: 대학 수업 및 고등학교 수업을 위한 강의교안(HTML/PPTX/PDF) 제작 스킬. 교수·교사 프리셋, 어투, Verbosity, 발문(Question) 스타일, 장 전환 Flow, 로고·레이아웃 절대 앵커링, PPTX 스타일 추출, 이미지 생성 훅, agent-browser 품질 게이트를 지원한다.
---

# Lecture Maker Skill

대학 강의 및 고등학교 수업 교안을 **일관된 앵커 좌표 + 강사 프리셋 + 편집 가능한 PPTX/HTML/PDF**로 제작하는 스킬입니다.

## 1. 핵심 6대 제어 노브

교안 생성 전 반드시 프리셋(`presets/<id>.json`)을 로드하거나 아래 6가지를 확정합니다.

1. **프리셋 (`preset`)**: 교수/교사별 기본 설정 묶음 (`presets/prof-kim-univ.json`, `presets/teacher-park-high.json` 등)
2. **어투 (`voice`)**: 대학 학술체(`univ-formal`), 고교 친근체(`highschool-friendly`), 또는 커스텀 규칙
3. **표현 밀도 (`verbosity`)**: `shorthand` (개조식·기호·화살표 `→ ↑ ↓ (+/−)` 중심 — **기본값**) | `cloze` (핵심어 빈칸 `[   ]` 마스킹·수업 중 클릭 공개) | `prose` (배포 교재·자습서용 서술형)
4. **발문 (`question`)**: `off` | `hook` (도입 질문) | `active` (도입+중간확인+정답 가리기)
5. **흐름 (`flow`)**: `static` | `step-reveal` (클릭 순차 등장) | `cinematic` (장 전환 강조)
6. **컬러 스킴 (`colorScheme`)**: `catalogs/color-schemes.json`의 6종 중 선택 (또는 PPTX에서 추출한 커스텀 팔레트)

## 2. 불변 규칙 (Hard Rules)

- **로고 & 마스터 앵커 고정**: 모든 슬라이드는 `catalogs/layouts.json`의 `masterAnchor` 좌표(`logo`, `headerMeta`, `safeContentBox`, `citation`, `pageNumber`)를 절대 위반하지 않는다. 본문은 `safeContentBox` 내부에만 배치한다.
- **레이아웃 다양성**: 16종 레이아웃(`L01`~`L16`) 중 교육 역할에 맞는 슬롯을 선택하며, **동일 레이아웃 2장 연속 사용 금지**.
- **가독성 (교실 기준)**: 본문 최소 24px, 출처/각주 최소 16px, CJK 줄바꿈 `word-break: keep-all` 필수, 슬라이드당 포인트 Accent 1색 원칙.
- **Slopless 학술 디자인 계약 (Strict Anti-Patterns)**:
  - **금지**: `border-left` / `border-top` 두꺼운 색선 + 큰 `border-radius` 조합 (모서리가 손톱처럼 말리는 AI 콜아웃 박스 절대 금지).
  - **금지**: 컬러풀한 신호등 배색 (발문=노랑, 정답=초록, 강조=파랑 등 다색 혼용 절대 금지). 실제 대학·고교 교안은 **95% 무채색(잉크 & 페이퍼) + 저채도 Accent 1색 이하**가 기본이다.
  - **금지**: 영문 대문자 장식 키커(`COMPARISON`, `THREE PILLARS`) 남발, 모든 번호/제목에 Accent 색칠, 파란 네모 로고 배지, 본문 상단 쏠림.
  - **원칙 (Non-Prose First, Vertical Balance & Adaptive Density)**:
    - 슬라이드 본문은 **줄글(서술형 문장) 대신 개조식 명사구·인과 화살표(`→`, `⇒`)·증감 기호(`↑`, `↓`)·부호(`+`, `−`)·수식·표·도식**을 기본으로 쓴다. 서술형 문장은 `verbosity: prose` 또는 원문 인용(`L09`)에만 허용한다.
    - `safeContentBox` 내부 콘텐츠는 특별한 이유(표지 등)가 없는 한 **수직 중앙 정렬(Vertical Center)**로 상하 여백 균형을 맞춘다.
- **교과서·논문 도판 스타일 (Textbook / Journal Figure Policy)**:
  - 슬라이드에 시각 자료(`L10` 도판)가 필요할 때 AI 일러스트나 조잡한 SVG 도형 대신 **교과서·학술 논문에서 크롭한 Figure Plate 스타일**로 이미지를 생성한다.
  - 프롬프트 기본 규격: 순백 배경(`#FFFFFF`), 얇은 먹선/학술 인쇄체, 무채색 기반 + 단일 저채도 Accent, 하단 `Fig. X-Y.` 캡션 + 우측 개조식 주석 3줄 조합.
- **저장 경로 준수**: 생성된 모든 산출물(`deck.json`, `slides.html`, `slides.pptx`, `slides.pdf`, `images/`)은 프리셋의 `output.baseDir` + `folderPattern`에 저장한다.

## 3. 워크플로우

1. **(선택) 기존 PPTX 스타일 추출**: 사용자가 참고 PPTX를 제공하면 `scripts/extract_pptx.py`로 컬러·폰트·로고 앵커·레이아웃 패턴을 추출해 새 프리셋으로 저장한다.
2. **설계 (`deck.json` 생성)**: 프리셋과 주제·차시를 바탕으로 슬라이드 IR(`deck.json`) 작성. 이미지가 필요한 슬라이드(`L12`, `L13` 등)는 `imageSpec`을 채워 이미지 생성 훅으로 에셋 확보.
3. **듀얼 빌드**:
   - `scripts/build_html.mjs`: `deck.json` → `slides.html` (개조식·Cloze 빈칸·Step-Reveal·`@media print` PDF 지원)
   - `scripts/build_pptx.py`: `deck.json` → `slides.pptx` (`python-pptx` 기반, 동일 앵커 좌표, 편집 가능 네이티브 PPTX)
4. **경량 검증 (`agent-browser`)**: `scripts/gate_check.sh`로 로고 앵커 오차(`±2px`), `safeContentBox` 이탈 0건, Nail-art 패턴 0건을 검증하고 실패 시 자동 수정한다.

## 4. 컴포넌트 갤러리

시각적 검토 및 프리셋·컬러 스킴 비교는 `gallery/index.html`을 브라우저에서 열어 확인한다.
