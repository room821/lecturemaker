---
name: lecture-simulator
description: 대학·고교 수업용 인터랙티브 학습 시뮬레이터 제작 스킬. Thin Academic Shell(표준 컨트롤·수치표·탐구미션·?embed=1 슬라이드 임베드·커스텀 컬러 영속화) 위에 자유로운 stage(Canvas 2D, SVG, 물리, 애니메이션, 3D 등)를 얹어 독립 실행형 HTML 교구를 생성·번들링한다.
---

# LectureSimulator Skill

**"껍데기(UI·컬러·컨트롤·미션·임베드)는 표준화하고, 무대(`stage`) 안의 시뮬레이션 표현은 100% 자유롭게"** 설계된 학습 시뮬레이터 생성 스킬입니다.

AI는 단일 ES 모듈 파일(`labs/<name>.lab.js`)만 작성하고, 번들러(`scripts/build_sim.mjs`)를 실행해 독립 실행형 HTML(`outputs/<name>.html`)로 빌드합니다.

---

## 1. 핵심 설계 원칙

- **표현력 제한 0**: `mount(stageEl, api)` / `update(stageEl, state, tokens, api)` 내부에서는 Canvas 2D 입자 물리, 정밀 SVG 그래프, 게임이론 트리, 지도, WebGL 등 어떤 웹 기술이든 자유롭게 구현한다.
- **UI/컬러 계약 고정**: 헤더, 슬라이더·토글·셀렉트 컨트롤, 실시간 수치 Readout, 탐구 미션 체크, 재생/일시정지, 리셋, PNG/SVG 스냅샷, 커스텀 컬러 피커, `?embed=1` 컴팩트 모드는 **Thin Academic Shell**이 자동 생성한다.
- **Slopless 학술 팔레트 엄수**: `catalogs/sim-tokens.json`의 뉴트럴 베이스 + 고가독성 학술 데이터 시맨틱 컬러(`seriesPrimary`, `seriesSecondary`, `seriesHighlight`, `missionDone`)만 사용한다.

---

## 2. 해야 할 것 (DO)

1. **실제 메커니즘 기반 상호작용 구현**
   - 시각화 요소는 장식이 아니라 학문적 인과관계를 직접 수행해야 한다.
   - 예: 생화학 효소 시뮬레이터에서는 기질 입자가 실제로 효소 활성부위 포켓에 도킹 → ES 복합체 결합 펄스 → 생성물(◆)로 전환 방출되며 실시간 반응 카운터가 증가해야 하고, 경쟁적 저해제는 포켓을 물리적으로 점유해 후속 기질을 튕겨내야 한다.
   - 예: 경제학 시뮬레이터에서는 피구세율(`t`) 변화에 따라 공급곡선(PMC+t), 균형 거래량 `Q`, 사중손실(DWL) 삼각형 면적이 수식과 1:1로 연동되어야 한다.
2. **반응형 컨테이너 크기 대응 (`ResizeObserver` / 모바일 대응)**
   - Canvas 기반 시뮬레이션은 반드시 `api.onResize(({ width, height, dpr }) => ...)`를 사용해 컨테이너 크기와 `devicePixelRatio`에 맞춰 캔버스 해상도와 레이아웃(가로 2분할 ↔ 좁은 화면 세로 스택)을 동적으로 조정한다.
   - SVG 기반 시뮬레이션은 `viewBox`와 `width="100%"`를 사용해 모든 화면 폭에서 비율이 깨지지 않도록 한다.
3. **`?embed=1` 컴팩트 모드 호환 (`lecture-maker` 슬라이드 연동)**
   - 생성된 HTML은 `?embed=1` 쿼리 파라미터로 `lecture-maker` 슬라이드의 `<iframe>`에 삽입될 수 있어야 한다.
   - `stage` 콘텐츠는 좁거나 낮은 컨테이너 높이(예: `360px~420px`)에서도 텍스트·축·라벨이 잘리지 않도록 비율 기반으로 배치한다.
4. **개념 이해를 검증하는 의미 있는 탐구 미션 작성**
   - `missions`는 단순 UI 클릭 테스트가 아니라 핵심 원리(예: `v₀ = Vmax/2` 달성, 고농도 기질로 경쟁적 저해 극복, `t = MEC`로 DWL=0 달성, 촉매 반응 N회 이상 관찰)를 학생이 직접 조작해 확인하도록 설계한다.
5. **테마 토큰 및 사용자 커스텀 컬러 영속성 준수**
   - 모든 `stage` 드로잉(Canvas `fillStyle`/`strokeStyle`, SVG `fill`/`stroke`)은 반드시 전달받은 `tokens` 객체(`bgCanvas`, `bgPanel`, `bgSubtle`, `textPrimary`, `textSecondary`, `textMuted`, `border`, `seriesPrimary`, `seriesSecondary`, `seriesHighlight`, `seriesFillSoft`, `missionDone`)를 사용한다.
   - 사용자가 커스텀 컬러 피커로 색을 바꾸면 Shell이 `localStorage`에 자동 저장하고 즉시 `update()`를 호출하므로, `stage`는 변경된 `tokens`를 즉각 반영해야 한다.

---

## 3. 절대 하지 말아야 할 것 (DON'T)

1. **서로 반응하지 않는 장식용 튕기는 점 금지**
   - 배경에서 무작위로 튕기기만 하고 활성부위·경계·다른 입자와 아무 상호작용도 하지 않는 장식용 파티클을 만들지 않는다.
2. **모바일·임베드에서 깨지는 고정 크기 캔버스 하드코딩 금지**
   - `width="900" height="480"`으로 고정하고 `ResizeObserver` 없이 그리는 코드를 작성하지 않는다. 고해상도(Retina)에서 흐려지거나 좁은 화면에서 글자가 뭉개진다.
3. **`stage` 내부에 Shell UI 중복 구현 금지**
   - `stageEl` 안에 제목 헤더, 슬라이더, 토글 버튼, 테마 선택기, 리셋 버튼, 스냅샷 버튼을 중복으로 만들지 않는다. 모든 컨트롤은 `controls` / `presets` 선언으로 Shell에 위임한다.
4. **네온·무지개 AI 슬롭 스타일 금지**
   - 형광 네온 글로우(`shadowBlur` 남용), 무지개 그라데이션, 둥글고 떠 있는 유리모피즘(glassmorphism) 카드, `tokens`를 무시한 하드코딩 원색(`#00ffff`, `#ff00ff` 등)을 절대 사용하지 않는다.
5. **메모리·타이머 누수 금지**
   - `requestAnimationFrame`이나 `setInterval`을 사용했다면 반드시 `unmount()`에서 정리한다.

---

## 4. 모듈 계약 (`schemas/lab-module.schema.json`)

각 시뮬레이터는 `labs/<name>.lab.js`에 ES 모듈 `export default { ... }`로 작성한다.

```js
export default {
  meta: {
    id: "biochem-enzyme-kinetics",
    title: "시뮬레이터 제목",
    subject: "교과목 · 단원",
    engine: "Canvas 2D / SVG 등",
    citation: "핵심 수식 또는 출처",
    summary: "한 줄 학습 목표"
  },
  controls: [
    { id: "S", type: "range", label: "기질 농도 [S]", min: 0, max: 100, step: 2, value: 20, unit: "mM" }
  ],
  presets: [
    { label: "프리셋 이름", values: { S: 20 } }
  ],
  metrics(state) {
    return [{ label: "지표명", value: "값", hi: true }];
  },
  missions: [
    { id: "m1", prompt: "탐구 미션 설명", check(state) { return false; } }
  ],
  mount(stageEl, api) { /* 초기 마운트 및 api.onResize / rAF 등록 */ },
  update(stageEl, state, tokens, api) { /* 파라미터·테마 변경 반영 */ },
  unmount() { /* rAF·타이머 정리 */ }
};
```

### Shell `api` 객체 인터페이스

| 메서드 | 설명 |
| --- | --- |
| `api.getState()` | 현재 컨트롤 상태 객체 반환 |
| `api.setState(partial)` | 상태를 부분 업데이트하고 UI·Readout 동기화 |
| `api.getTokens()` | 현재 활성 테마 토큰 객체 반환 |
| `api.isPlaying()` | Shell 재생/일시정지 상태(`boolean`) 반환 |
| `api.refreshReadouts()` | 상단 수치(`metrics`)와 탐구 미션(`missions`) 즉시 갱신 |
| `api.onResize(cb)` | `stageEl`의 `ResizeObserver` 등록 (`cb({ width, height, dpr })`), `unmount` 시 자동 해제 |

---

## 5. 빌드 및 임베드 워크플로우

1. **모듈 작성**: `labs/<name>.lab.js` 작성 (외부 npm 의존성 없이 순수 브라우저 JS).
2. **독립 HTML 번들링**:
   ```bash
   node scripts/build_sim.mjs labs/<name>.lab.js --out outputs/<name>.html
   ```
   - `--out`을 생략하면 `outputs/<meta.id>.html`로 자동 출력된다.
   - 번들러가 모듈 계약(필수 필드·타입)과 JS 구문을 자동 검증한다.
3. **슬라이드 임베드 (`lecture-maker`)**:
   - 일반 학습용: `outputs/<name>.html`
   - 슬라이드 iframe용 컴팩트 모드: `outputs/<name>.html?embed=1`
   - 특정 테마 지정: `outputs/<name>.html?embed=1&theme=3b1b-dark`
