# 시각 자료 형식 (페디 형식 사양 중 시각 자료 부분)

정본은 페디의 「형식 사양」 한 장이다. 이 파일은 그 사본이며 바꿀 때는 정본과 같이 바꾼다. 페디는 올린 파일을 이 기준으로 확인하고, 걸린 것을 교수에게 알려 준다(막지는 않음).

## 1. 파일

- UTF-8 HTML 한 파일(`<!DOCTYPE html>`, `<html lang="ko">`, `<meta charset="UTF-8">`, `<meta name="viewport" content="width=device-width, initial-scale=1">`)
- 또는 zip(100MB까지). 처음 열 파일: HTML 이 하나면 그것, 여럿이면 `index.html`
- 스크립트는 파일 안 `<script>` 또는 zip 안 상대 경로 파일
- 그림은 `data:` 주소로 파일 안에, 또는 코드로 그림(SVG·Canvas)
- 조작 요소는 없어도 된다(그림만 있는 시각 자료도 같은 형식)

## 2. 바깥 주소와 요청

허용 목록(고정 버전, 앞부분 일치)만. 그 밖은 학생 화면에서 막힌다.

| 쓰임 | 주소 |
|---|---|
| 수식 KaTeX | `https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/` |
| 한글 글꼴 Pretendard | `<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard-dynamic-subset.min.css">` 이 줄 그대로(글꼴 파일 주소를 짐작해 쓰면 404). 안 써도 된다 |
| Google Fonts | `https://fonts.googleapis.com/css2?`, `https://fonts.gstatic.com/` |
| 페디 재료(3D 모형·보기 부품) | `https://cdn.jsdelivr.net/npm/phedy-materials@<숫자 버전>/` (예: `@1.1.0`. `@latest`·버전 없음은 목록 밖). 쓰는 법은 `reference/materials.md` |
| three.js(페디 재료 보기 부품이 씀) | `https://cdn.jsdelivr.net/npm/three@0.160.0/` |

- Chart.js, D3 같은 라이브러리는 목록 밖. 그래프·도형은 SVG 나 Canvas 로 직접 그린다. three.js 는 위 고정 버전만(3D 는 페디 재료 보기 부품으로 띄우는 것이 기본)
- `fetch`, `XMLHttpRequest`, `WebSocket`, `EventSource`, `sendBeacon`, 동적 `import()`, `Worker`, `serviceWorker` 없음. 데이터는 코드 안에. 페디 재료 모형은 보기 부품이 안에서 받으므로 HTML 에는 정적 `import … from '주소'` 만 쓴다

## 3. 격리 틀에서 도는 조건

페디 학생 화면은 `sandbox="allow-scripts"` 틀(다른 출처로 취급) 안에서 연다.

- `localStorage`, `sessionStorage`, `document.cookie` 는 오류를 낸다 → 쓰면 `try { … } catch {}` 로 감싸고, 없어도 돌게
- 내려받기(`a.download`), 새 창(`window.open`), `alert`/`confirm`/`prompt`, 클립보드는 안 된다 → 그 기능이 없어도 되게, 단추는 숨김
- 열 때와 조작할 때 예외가 없어야 한다(예외 하나로 화면 전체가 멈춤)

## 4. 화면 크기

- 1280×800 에서 가로로 넘치지 않고, 조작 요소가 잘리지 않는다
- 폭 390px(폰)에서도 가로 넘침 없음, 조작 요소 안 잘림, 글 10px 이상. 좁으면 무대 위, 조작 아래로 쌓는다
- 세로 스크롤은 괜찮다
- 캔버스는 `ResizeObserver` 와 `devicePixelRatio` 로 크기를 다시 잡고 그린다. SVG 는 `viewBox` + `width:100%`
- 글끼리, 그림끼리 겹치지 않고, 글 위로 선이 지나가지 않는다. SVG 글자는 `viewBox` 안에
- SVG 속성 이름은 SVG 이름으로: `stroke-width`, `text-anchor`, `font-size`, `orient`, `marker-end` (자바스크립트 식 `strokeWidth` 아님)

## 5. 교안 안에서

- `?embed=1` 로 열면 머리말·설명·해 볼 것을 빼고 무대와 조작만(높이 360~420px 에서도 안 잘림). 선택 사항
- 교안 장에는 이 파일을 `iframe` 으로 넣지 않는다. 같은 주차 시각 자료 활동으로 따로 올린다

## 6. 글

- 이모지 없음
- 화면 글은 한국어. 개발 용어(engine, standalone, shell, stage)를 화면에 쓰지 않는다

## 7. 페디가 확인하는 것

| 항목 | 수준 |
|---|---|
| 허용 목록 밖 바깥 주소, 바깥 데이터 요청 | 꼭 |
| 실행 오류(예외) | 꼭 |
| 콘솔 오류 | 경고 |
| 1280·390 에서 가로 넘침, 잘린 조작, 작은 글 | 경고 |
| 겹침, 없는 SVG 속성 이름 | 경고 |
| 무대가 그려지지 않음 | 경고 |
