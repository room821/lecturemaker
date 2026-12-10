# LectureSimulator Skill (`room821/lecture-simulator`)

대학·고교 수업용 **인터랙티브 학습 시뮬레이터 & 애니메이션 생성 스킬**입니다.

## 핵심 특징

- **Thin Academic Shell + 100% 자유 무대(`stage`)**: 헤더·슬라이더/토글/드롭다운·실시간 수치표·탐구 미션 자동 판정·재생/일시정지·PNG/SVG 스냅샷·유저 컬러 커스텀(`localStorage` 자동 저장)은 쉘이 고정하고, `stage` 내부는 Canvas 2D 입자 물리·정밀 SVG·애니메이션·3D 제약 없이 구현
- **DO / DON'T 제작 계약** (`SKILL.md`): 장식용 튕김 입자·비반응형 캔버스·AI 슬롭 금지, 실제 메커니즘 상호작용(도킹·촉매·차단) & `ResizeObserver` 모바일 대응 필수
- **단독 HTML & 슬라이드 임베드(`?embed=1`) 번들러**: `node scripts/build_sim.mjs labs/<name>.lab.js --out outputs/<name>.html`

## 1분 설치

```bash
git clone https://github.com/room821/lecture-simulator.git
cd lecture-simulator
./install.sh
```

## 바로 열어보기 (브라우저)

- **6종 멀티-엔진 애니메이션 갤러리**: `index.html` (생화학 입자 · 경제학 DWL · 물리 파동간섭 · 통계 CLT · 신경 활동전위 · 다익스트라 최단경로)
- **단독 빌드 시뮬레이터**:
  - `outputs/biochem-enzyme-kinetics.html` (효소 활성부위 도킹 → ES 펄스 → 생성물 방출 & 경쟁적 저해 차단)
  - `outputs/econ-pigouvian-tax.html` (외부효과·피구세 DWL & 조세수입)
