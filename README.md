# Lecture Maker Skill (`room821/lecturemaker`)

대학 강의 및 고등학교 수업용 **Slopless 학술 강의교안(HTML · 편집 가능한 PPTX · PDF)** 제작 AI 에이전트 스킬입니다.

## 주요 특징

- **Slopless 학술 디자인 계약**: AI 슬롭(손톱 콜아웃·신호등 다색 배색·둥근 카드) 금지, 95% 무채색 잉크&페이퍼 + 저채도 1 Accent, 수직 중앙 정렬
- **실전 수업 표기 (Non-Prose First)**: 개조식 계층 불릿, 인과 화살표(`→ ↑ ↓ +/−`), 클릭 공개 빈칸(`Cloze`), KaTeX 수식, 교과서 크롭 도판(`L10`), 라이브 시뮬레이터 임베드(`L10-sim`)
- **로고 & 마스터 앵커 고정**: 모든 슬라이드에서 로고·헤더·출처·페이지번호·Safe Content Box 좌표 절대 고정
- **듀얼 출력**: 발표용 `slides.html` (`←/→/Space`, Cloze 토글, `@media print` PDF) + `python-pptx` 기반 **편집 가능한 네이티브 `slides.pptx`** 동시 생성
- **기존 PPTX 스타일 추출기**: 보유 중인 `.pptx`에서 폰트·컬러·반복 로고 앵커 좌표를 추출해 교수/교사 프리셋 생성 (`scripts/extract_pptx.py`)

---

## 1분 설치 (팀원 테스트용)

```bash
git clone https://github.com/room821/lecturemaker.git
cd lecturemaker
./install.sh
```

> `./install.sh`는 Claude Code (`~/.claude/skills/lecture-maker`) 및 Codex/Antigravity (`~/.agents/skills/lecture-maker`)에 스킬을 연결합니다.  
> 요구 환경: `node` (v18+), `python3`, `python-pptx` (`pip install python-pptx`)

---

## 먼저 열어볼 화면 (브라우저)

- **Slopless 컴포넌트 & 레이아웃 갤러리**: `gallery/index.html`
- **생화학 9장 실전 샘플 발표 덱 (KaTeX 수식 · 교과서 도판 · 7번 슬라이드 라이브 시뮬레이터 포함)**:
  - `outputs/prof-lee-biochem/biochem1/06-glycolysis/slides.html`
  - `outputs/prof-lee-biochem/biochem1/06-glycolysis/slides.pptx`

---

## 팀원 테스트 미션 (AI 채팅창에 그대로 복붙)

1. **신규 강의교안 만들기**
   > `lecture-maker 스킬 써서 대학 전공 '세포 호흡과 산화적 인산화' 50분 교안을 개조식·화살표·KaTeX 수식 중심으로 만들어줘. HTML이랑 PPTX 둘 다 뽑아줘.`
2. **고등학교 수업 톤 & 빈칸(Cloze) 테스트**
   > `lecture-maker의 박선생님(고교) 프리셋으로 고1 통합사회 '시장 실패와 공공재' 교안을 빈칸(Cloze)이랑 발문 포함해서 만들어줘.`
3. **기존 PPTX에서 내 스타일 뽑기**
   > `내 기존 강의파일.pptx에서 extract_pptx.py로 로고 앵커랑 컬러·폰트 추출해서 새 교수 프리셋으로 저장해줘.`
