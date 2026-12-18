# 페디 3D 해부 모형 사용법

이 문서는 창고에서 3D 해부 모형을 채택한 경우에 읽는다. 다듬어 둔 공개 3D 해부 모형(심장·뼈대·소화·호흡·뇌·비뇨·눈)과 그것을 띄우고 움직이는 보기 부품이다. 모양은 재료에서 가져오고, 원리는 코드 도식으로 그린다. 위치·형태를 가르치면 관계가 읽히는 고정 시점·단면이나 정적인 비교를 쓴다. 과정을 가르칠 때는 3D와 도식을 같은 시간에 맞춘다. 검증된 원재료의 형상은 제작본에서 임의로 바꾸지 않는다.

## 찾기

- 연결(phedy MCP)이 있으면 `search_materials`(한국어 낱말로: 「심장」「판막」「신장」)로 찾고 `get_material`로 주소·쓰는 법·묶음 이름을 받는다. 받은 주소를 그대로 쓴다(버전 숫자가 박혀 있다)
- 연결이 없고 인터넷이 되면 목록 `https://raw.githubusercontent.com/room821/phedy-materials/main/index.json`을 읽는다. 주소는 `cdn_base@ref/path`(예: `https://cdn.jsdelivr.net/npm/phedy-materials@1.1.0/models/heart/v1/heart.glb.js`)
- 둘 다 안 되면 이 재료는 없는 것으로 보고 SKILL.md의 다음 순서(공개 그림)로 간다. 주소를 짐작해 쓰지 않는다
- 주소에는 숫자 버전을 박는다. `@latest`나 버전 없는 주소는 검사기가 막는다(SIM-EXT)

## 자료에 붙일 때 확인할 것

- 검색 후보를 찾은 뒤 상세 결과에서 필요한 부위·수치·조건을 확인한다. `not_included_ko`, `unsupported_parts_ko`, `approx_ko`는 화면에서 보이는 모양만으로 추정하지 않는다.
- 모형·데이터의 출처와 보기 부품 코드의 출처는 각각 해당 항목의 `credit`과 `license`를 따른다. 상세 결과의 `useWith`는 조립에 쓰는 부품 정보다.
- 재료가 요청한 부위를 제공하지 않으면 기준 출처를 찾아 별도 도식을 만든다. 이를 원재료의 일부나 실측 자료로 표기하지 않는다.

## 언제 3D를 붙이나

| 주제 | 붙이는 것 |
|---|---|
| 모양·자리가 막힘(판막이 어디 있나, 신장 안 네프론 자리, 뼈 이름) | 3D 시점·단면에서 관계가 읽히면 그 장면을 쓴다. 원본이나 정지 도식에서 더 분명하면 해당 표현을 쓴다. |
| 과정·원리가 막힘(판막이 왜 닫히나, 압력 순서, 전도 순서) | 도식과 3D를 함께 쓰면 같은 시간 상태를 공유한다. 도식은 값·이유를, 3D는 모형이 지원하는 실제 변화를 맡는다. |
| 목록에 없는 대상(세포, 기구, 그래프) | 3D 없음. 지금까지 순서대로 |

3D를 붙여도 막힘은 하나다. 도식과 3D가 같은 질문에 답해야 한다.

## 3D로 무엇을 보여 줄까 (쓰는 법보다 먼저)

구조 관찰에서는 시간표 대신 확인할 공간 관계와 잘 읽히는 시점을 정한다. 아래의 움직임 지침은 과정 수업에 적용한다.

부품 손잡이를 고르기 전에 막힘에서 출발해 아래를 정하고, 배치표 위에 적는다. 정답 화면이 따로 있지 않다. 같은 심장이라도 막힘마다 보여 줄 것이 다르다.

1. **학생이 머릿속에 잘못 그린 3D 장면은 무엇인가.** 예: 「수축하면 판막이 다 열린다」면 수축 시작 순간 네 판막이 모두 닫혀 있는 장면. 「심장은 하나의 펌프」면 좌우가 같은 순간에 각각 다른 길로 피를 보내는 장면. 「승모판은 근육이 연다」면 유두근이 당기는데도 판막은 압력으로만 움직이는 장면
2. **그 장면에서 무엇이 움직여야 깨지나.** 줄어드는 것(pulse), 흐르는 것(flow), 열리고 닫히는 것(판막 색), 멈추는 것(닫힌 곳에서 흐름이 서는 것). 움직이지 않아도 되는 것은 움직이지 않는다
3. **어디서 봐야 보이나.** 그 장면이 잘 보이는 시점(앞·위·옆, 얼마나 가까이), 무엇을 비치게·감출지(ghost·hide). 그 시점을 처음 화면으로 잡는다(`focus`)
4. **언제를 오래 보여 줘야 하나.** 막힘이 깨지는 순간이 짧으면(등용적 수축 57 ms) 그 구간을 느리게 돌리거나, 시간 막대에 그 구간 표시를 두고 멈춰 보게 한다. 한 주기를 같은 속도로 돌리면 그 순간을 못 본다. 느리게 할 땐 **서서히** 느려졌다 서서히 돌아오게 한다. 빠르기를 툭 바꾸면 브레이크를 밟은 듯 끊겨 보여 학생은 그 순간보다 끊김을 본다
5. **도식과 무엇을 나누나.** 값·이유(압력, 그래프)는 도식이, 그 순간 몸 안의 모습은 3D가. 같은 것을 두 번 보이지 않는다

다 만든 뒤 처음 화면과 막힘이 깨지는 순간의 화면을 각각 떠올려(찍을 수 있으면 찍어) 위 1의 장면이 정말 보이는지 대조한다. 박동만 돌고 그 장면이 안 보이면 다시 짠다. 멈춘 그림만으로는 속도·리듬이 안 보인다. **재생해서 움직임을 본다**(아래 「확인」).

## 묶는 법

도식과 3D를 한 화면에 나란히 둔다(1280에서 가로, 390에서 3D 위·도식 아래 또는 반대, 3D 높이 320px 이상). 그리고 둘을 **시간 하나**로 잇는다.

- 화면 전체가 쓰는 시간 `t`(한 주기 0~1, 또는 단계 번호)를 하나 두고, 시간 막대·재생 단추가 이것만 바꾼다. 도식 그리기와 3D 움직이기가 둘 다 이 `t`를 읽는다
- 재생 시계는 **도식 쪽 보통 `<script>`에** 둔다(`requestAnimationFrame` 하나, 느린 구간은 빠르기를 코사인으로 1 → 0.25 → 1). 부품 주소가 막히면(학교망, 페디 앱 보안 정책) `<script type="module">`은 `import`에서 통째로 멈춰 `try`에도 닿지 않는다. 그래서 부품의 `clock`에 재생을 맡기면 3D가 안 뜰 때 도식도 멈춘다. 시계는 매 장면 `drawDiagram(t)` 뒤에 `window.move3d?.(t)`를 부르고, 3D 모듈은 띄우기에 성공했을 때만 `window.move3d`를 건다
- **움직임은 3D에도 준다.** 수축·확장(심장 박동, 폐 부풀기, 방광 차기)은 `v.pulse(부위, 배율, { about })`, 흐름(피, 공기, 음식, 소변, 빛)은 `v.flow([부위, 부위, …])`로 그 길에 점을 흘린다. 닫힌 곳(판막, 괄약근)에선 `f.setSpeed(0)`·`f.setVisible(false)`로 멈춘다
- **기관마다 무엇이 언제 어떻게 움직이는지는 모형의 쓰는 법에 있다.** `get_material`이 주는 모형 항목의 `notes_ko`(같은 글이 `urls.guide`)에 묶음, 보이게 하는 법, 수업에서 자주 보여 주는 움직임(시간 구간 표·부위 이름·흐름 길·느리게 볼 순간), 이 모형으로 못 보여 주는 것이 적혀 있다. 부품에 기관 전용 함수는 없다. 그 글을 읽고 `move3d(t)` 하나를 직접 짠다: 그 시점의 수축은 `pulse`, 열림·닫힘 같은 상태는 `highlight` 색, 흐름은 `flow`의 `setProgress`(t 에서 계산한 값)·`setVisible`. 시점은 쓰는 법의 표를 출발점으로 삼고 도식과 같게 맞춘다. 쓰는 법의 「못 보여 주는 것」은 3D로 보여 주지 않고 도식으로 넘긴다
- 단계가 있는 과정이면 단계마다 3D 상태(무엇이 줄고, 어디가 열리고, 어디로 흐르고, 어디를 강조할지)를 배치표 옆에 표로 먼저 정한다

- 도식에서 부위를 누르거나 단계를 넘기면 3D가 같은 부위를 보여 준다: `v.reset().ghost('group:room', 0.15).highlight('승모판').focus('승모판').label('승모판')`
- 3D에서 부위를 누르면(`onPick`) 도식의 같은 부위를 강조한다. 도식에 없는 부위면 이름만 띄운다
- 안쪽 부위(판막, 유두근 등)는 겉을 `ghost`로 비치게 해야 보이고 눌린다

```html
<div id="model3d" style="height:360px"></div>
<script type="module">
import { mount } from 'https://cdn.jsdelivr.net/npm/phedy-materials@1.4.0/parts/model-viewer/v6/viewer.js';
const el = document.getElementById('model3d');
let v = null;
try {
  v = await mount(el, {
    model: 'https://cdn.jsdelivr.net/npm/phedy-materials@1.4.0/models/heart/v1/heart.glb.js',
    meta: 'https://cdn.jsdelivr.net/npm/phedy-materials@1.4.0/models/heart/v1/meta.js',
    onPick: (p) => { if (p) showPart(p.label_ko || p.name_ko); },   // 도식 쪽 강조
  });
  document.getElementById('credit').textContent = '3D 모형: ' + v.credit;
} catch (e) {
  el.textContent = '3D 모형을 불러오지 못했어요';                  // 도식은 그대로 돈다
}
// 시점·부위·흐름 길은 모형의 쓰는 법(get_material 의 notes_ko)에서 가져와 도식과 같게 맞춘다(아래는 심장 쓰는 법의 표)
const PH = { atrialEnd: 0.12, ivcStart: 0.13, ejectStart: 0.2, ejectEnd: 0.45, ivrEnd: 0.52 };
const wave = (a, b, t) => { if (t < a || t >= b) return 0; const k = (t - a) / (b - a); return Math.sin(Math.PI * k * k * (3 - 2 * k)); };
if (v) {
  v.ghost('group:room', 0.18).ghost('group:vessel', 0.25).ghost('group:cartery', 0.2).ghost('group:cvein', 0.2);
  const VC = v.anchor(['좌심실', '우심실'], [0.5, 0.6, 0.5]), AC = v.anchor(['좌심방', '우심방']);
  const out = v.flow([{ part: '좌심실', at: [0.5, 0.25, 0.5] }, '대동맥판', { part: '대동맥', at: [0.5, 0.95, 0.5] }], { color: '#e0303a', count: 14 });
  window.move3d = (t) => {
    v.pulse(['좌심실', '우심실', 'group:papillary', '승모판', '삼첨판', 'group:cartery', 'group:cvein'], 1 - 0.14 * wave(PH.ivcStart, PH.ivrEnd, t), { about: VC });
    v.pulse(['좌심방', '우심방'], 1 - 0.11 * wave(0, PH.atrialEnd, t), { about: AC });
    const avOpen = !(t >= PH.ivcStart && t < PH.ivrEnd), slOpen = t >= PH.ejectStart && t < PH.ejectEnd;
    v.unhighlight('group:valve');
    v.highlight(['승모판', '삼첨판'], { color: avOpen ? '#22c55e' : '#ef4444' });
    v.highlight(['대동맥판', '폐동맥판'], { color: slOpen ? '#22c55e' : '#ef4444' });
    out.setVisible(slOpen).setProgress(5 * Math.max(0, Math.min(t, PH.ejectEnd) - PH.ejectStart));   // 흐름 점 자리도 t 로만
  };
}
window.show3d = (name) => { if (v) v.focus(name).label(name); };               // 도식에서 누른 부위
</script>
<script>
// 재생 시계는 보통 스크립트에: 3D 부품을 못 받아도 도식은 돈다
const SLOW = [[0.13, 0.2], [0.45, 0.52]];   // 판막 넷이 다 닫힌 두 구간(심장 쓰는 법의 표)
const rate = (t) => { let r = 1; for (const [a, b] of SLOW) { const m = 0.03; if (t > a - m && t < b + m) { const k = t < a ? (a - t) / m : t > b ? (t - b) / m : 0; r = Math.min(r, 0.25 + 0.75 * (1 - Math.cos(Math.PI * k)) / 2); } } return r; };
let t = 0, playing = true, last = performance.now();
function frame(now) {
  if (playing) t = (t + rate(t) * Math.max(0, now - last) / 4000) % 1;  // 첫 프레임 now < last 면 음수 시간
  last = now; drawDiagram(t); window.move3d?.(t); slider.value = Math.round(t * 1000);
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
playBtn.onclick = () => { playing = !playing; playBtn.textContent = playing ? '멈춤' : '재생'; };
slider.oninput = () => { t = slider.value / 1000; };
setTimeout(() => { if (!window.move3d) document.getElementById('model3d').textContent = '3D 모형을 불러오지 못했어요'; }, 8000);
</script>
```

- 보기 부품의 손잡이(움직임): `pulse(q, 배율, { about })`, `flow(길, { color, speed, count })` → `setSpeed`·`setVisible`·`setProgress(u)`·`remove`(시간으로 움직이는 흐름은 `setProgress(t에서 계산한 값)`으로 — 멈춤·느린 구간과 맞는다), `onFrame((dt, now) => {})`, `anchor(q, [0~1, 0~1, 0~1])`
- 부품이 내보내는 재생 시계 `clock`(`parts/playback/v1/clock.js`도 같음)은 같은 주소에서 받으므로 3D와 함께 실패한다. 도식 재생에는 쓰지 않는다
- 보기 부품의 손잡이(모양): `ghost(q, 투명도)`, `unghost(q)`, `highlight(q, { color, dim })`, `unhighlight(q)`, `focus(q)`, `label(q, 글)`, `clearLabels()`, `isolate(q)`, `hide(q)`, `show(q)`, `reset()`, `setAutoRotate(bool)`, `parts`, `find(q)`, `credit`. `q`는 부위 이름(한국어·다른 한국어 이름·영어), `'group:<묶음>'`, 그 배열, 또는 `(part) => bool`
- 묶음 이름과 부위 이름은 모형의 쓰는 법(`notes_ko`)의 「들어 있는 것」 표에 있다. 이름은 그 표대로 쓴다(지어낸 이름은 아무것도 고르지 않는다)
- `mount`는 받아 오는 동안 기다리므로, 도식은 3D와 상관없이 먼저 그린다. `mount` 실패는 `try`로, 부품 주소 자체가 막힌 경우는 보통 스크립트의 시한(8초 안에 `window.move3d` 없음)으로 「3D 모형을 불러오지 못했어요」를 띄운다(형식 3절)
- 동적 `import()`는 HTML에 쓰지 않는다. 부품이 안에서 한다

## 이름

- 화면 글은 한국어. 모형마다 부위에 `name_ko`(한국 해부학 용어)와 흔히 쓰는 다른 이름(`aliases_ko`)이 있다. 교수 자료에 용어가 있으면 그것을 따른다
- `onPick`이 주는 `label_ko`는 더 잘게 나눈 이름(「우심실 심실 벽(심근)」)이다. 있으면 그것을 띄운다

## 재료 줄과 출처

- 「재료:」 줄에 재료 이름·버전·출처를 적는다: `<!-- 재료: 페디 재료 heart-3d 1.4.0(BodyParts3D, DBCLS, CC BY 4.0, 다듬음) 3D, 움직임은 쓰는 법대로 짬 / 압력 곡선은 코드 도식 -->`
- 화면 아래 출처 줄에 `v.credit`을 그대로 띄운다

## 확인

- 3D가 시간 막대를 따라 움직이는지 코드로 확인한다: 시간 막대가 바꾸는 함수 안에 `pulse`·`highlight`·`flow`(`setProgress`)를 부르는 `move3d(t)`가 있어야 한다. 없으면 3D는 멈춘 그림이다
- `node scripts/check_sim.mjs`는 고정 버전 재료 주소와 `three@0.160.0`을 허용한다. 「꼭」은 0이 될 때까지
- **움직임을 본다.** `--render --shots 폴더`는 재생 단추를 눌러 시계를 고르게 넘기며 0.5초마다 `motion-NN.png`로 찍고, 시간 막대 빠르기가 한 장면 사이에 3배 넘게 바뀌면 SIM-SPEED-JUMP로 알린다. 그림을 순서대로 넘겨 보며 묻는다: 막히는 순간이 충분히 오래 보이나, 갑자기 서거나 빨라지는 곳이 있나, 도식과 3D가 같은 순간을 가리키나, 흐름 점이 멈춤·느린 구간과 맞나. 찍을 수 없는 곳(대화창)이면 코드 실행 칸에서 시계의 `rateAt`을 0~1에 걸쳐 재서 한 걸음 사이 빠르기 변화가 작은지 확인한다
- `--render`로 찍을 때 3D가 그려졌는지 그림으로 확인한다. 3D가 빈 칸으로 찍히거나 찍을 수 없으면(WebGL 없는 곳) 「3D는 화면으로 확인하지 못함」을 돌려줄 말에 적는다. 본 것처럼 적지 않는다
