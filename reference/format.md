# 교안 형식 (페디 형식 사양 2026-11-30 첫 판 중 교안 부분)

이 파일은 페디 반에 올렸을 때 깨지지 않기 위한 조건만 담는다. 디자인·글투·구성은 여기서 정하지 않는다(그건 craft.md 의 안내). 정본은 페디의 「형식 사양」 한 장이다. 이 파일은 그 사본이며 바꿀 때는 정본과 같이 바꾼다. 페디는 올린 파일을 이 기준으로 확인하고, 걸린 것을 교수에게 알려 준다(막지는 않음).

## 1. 파일

- UTF-8 HTML 한 파일: `<!DOCTYPE html>`, `<html lang="…">`(수업 언어: 한국어 `ko`, 영어 강의 `en`), `<meta charset="UTF-8">`
- 장마다 최상위 `<section class="slide" style="width:1920px;height:1080px">` 하나. 장 안에 장을 넣지 않는다
- 장 크기는 바깥 크기가 정확히 1920×1080: `box-sizing:border-box`, 여백은 안쪽 padding, `overflow:hidden`
- `data-title="장 제목"` 을 단다(학생 기록에 장 이름으로 쓰임)
- 스타일은 `<head>` 의 `<style>` 하나와 inline style. 페디는 이 `<style>` 을 모든 장에 붙여 띄운다
- `<style>` 안에 `position:fixed`, `@import` 를 쓰지 않는다(페디가 그 스타일을 통째로 지운다)

## 2. 스크립트 없이 완성

페디 학생 화면은 장을 스크립트가 꺼진 격리 틀에서 하나씩 띄운다.

- 스크립트를 꺼도 모든 장이 보이고, 글·그림·수식 자리가 다 있어야 한다
- 장을 숨기는 CSS 는 스크립트가 붙이는 표시 아래에서만:
  `html.deck-js .slide { display:none }` / `html.deck-js .slide.is-current { display:block }`
  기본 `.slide { display:none }` 은 금지
- 글이 넘칠 때 스크립트로 글자를 줄여 맞추지 않는다. 글을 줄이거나 장을 나눈다
- 스크립트는 파일을 따로 열었을 때의 장 넘기기, 빈칸 공개, 수식 그리기에만 쓴다

## 3. 장 안에 두지 않는 것

`script`, `iframe`, `object`, `embed`, `link`, `form`, `input`, `button`, `video`, `audio`, `meta`, `base`, `onclick` 같은 `on…=` 속성. 페디가 지운다. 넘기기 단추 같은 것은 장 밖(body 끝)에 둔다.

## 4. 바깥 주소

허용 목록(고정 버전, 앞부분 일치)만 쓴다. 그 밖은 학생 화면에서 막힌다.

| 쓰임 | 주소 |
|---|---|
| 수식 KaTeX | `https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/` |
| 한글 글꼴 Pretendard | `https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/` |
| Google Fonts | `https://fonts.googleapis.com/css2?`, `https://fonts.gstatic.com/` |

- 버전 없는 주소(`katex@latest`)는 목록 밖
- `fetch`, `XMLHttpRequest`, `WebSocket` 같은 바깥 데이터 요청 없음
- 글꼴은 Pretendard 를 기본으로. 다른 글꼴은 Google Fonts 에서 불러온 것만 이름으로 쓴다

## 5. 글

- 화면 글 전부 24px 이상(머리 줄, 출처, 쪽 번호 포함)
- 대비 4.5:1 이상(36px 이상, 또는 29px 이상 굵은 글은 3:1). 연한 회색 글·구분선 글자(`|`)도 해당
- 글이 장 밖이나 상자 밖으로 넘치지 않는다
- 위에서 시작한 내용이 장 높이의 62% 위에서 끝나지 않는다(아래가 텅 빈 장). 표지·장 구분 장은 가운데 배치라 해당 없음
- 마크다운 기호(`**굵게**`, `# 제목`, 코드 울타리, `[글](주소)`)를 글자로 두지 않는다. 강조는 `<strong>`
- 편집 흔적(「(이하 기존 내용)」「(생략)」「…중략…」, TODO, 「[여기에 …]」) 없음
- 이모지 없음

## 6. 수식

- 줄 안: `<span data-tex="v_0 = \frac{V_{\max}[S]}{K_m+[S]}"></span>`
- 따로 한 줄: `<div data-tex="\int_0^1 f(x)\,dx"></div>`
- 속은 비워 둔다. 페디가 MathML 로 그리고, 파일을 따로 열면 파일의 KaTeX 가 그린다
- 속성값 안의 `"` `&` `<` 는 `&quot;` `&amp;` `&lt;` 로
- 글에 `$...$` 를 그대로 두지 않는다
- 첨자(`_` `^`)가 있는 수식은 30px 이상, 분수 안 첨자·첨자 안 첨자가 있으면 36px 이상 글 속에 둔다(첨자가 24px 아래가 되면 페디가 「작은 글」로 잡음)
- 수식 안에 한글을 넣지 않는다(`\text{…}` 로 감싸도 수식 글꼴 명조로 그려짐). 말로 된 식은 글로

## 7. 그림과 시각 자료

그림은 어디서 왔는지로 담는 법이 갈린다.

- **원본에 있는 그림**(교수 PPT·교재·논문의 사진, 그림, 도표): 원본 그림 그대로 `<img src="data:image/webp;base64,…">` 로 파일 안에 담는다. 긴 변 1600px 이하 WebP(품질 80 안팎)로 줄이면 그림 하나가 대개 100KB 안쪽이다. 다시 그리거나 선으로 따라 그리지 않는다(원본과 달라지고, 따라 그린 선은 원본 그림보다 수십 배 크다). 꺼내고 줄이는 것은 `scripts/extract_media.py`. 페디는 올릴 때 이 그림을 그림 저장소로 옮긴다. `images/a.png` 같은 상대 경로는 한 파일로 올리면 사라진다
- **원본에 없는 그림**(새로 만드는 도식, 그래프, 구조식, 과정도): 장 안에 `<svg>` 로 직접 그린다. 페디가 남기는 것만 쓴다
  - 태그: `svg` `g` `path` `rect` `circle` `ellipse` `line` `polyline` `polygon` `text`
  - 속성: `viewBox` `d` `x` `y` `x1` `y1` `x2` `y2` `cx` `cy` `r` `rx` `ry` `width` `height` `points` `transform` `fill` `fill-opacity` `stroke` `stroke-width` `stroke-dasharray` `stroke-linecap` `stroke-linejoin` `opacity` `text-anchor` `dominant-baseline` `font-size` `font-weight` `font-family`, 그리고 `class` `style`
  - 지워지는 것: `tspan` `defs` `marker`(화살촉) `linearGradient` `use` `clipPath` `mask` `image` `foreignObject` `filter`, `marker-end` 같은 속성. 화살촉은 `polygon` 으로, 여러 줄 글은 `text` 를 줄마다 하나씩
  - SVG 안 글자도 그려진 크기로 24px 이상. viewBox 를 그림이 놓일 실제 크기(예: 1700×640)로 잡으면 `font-size` 숫자가 곧 화면 크기
- 시뮬레이션을 장 안에 `iframe` 으로 넣지 않는다. `<figure data-sim="파일이름.html">` 안에 정지 그림이나 한 줄 설명을 두고, 시뮬레이션 HTML 은 같은 주차 「시각 자료」 활동에 따로 올린다
- 교재 그림이 없으면 빈 「그림 자리」 상자를 만들지 않는다. 잘 만드는 법 3절 「그림을 얻는 차례」대로 공개 그림을 받아 넣거나, 그릴 수 있는 것은 SVG 로 그린다. 실물·작품·사료라 그릴 수도 받을 수도 없으면 그 장을 그림 없이 서게 짜고, 넣을 그림(이름·연도·소장처·찾은 주소)은 교수에게 장 번호로 알린다(빌더면 `wanted`). 넘기는 교안에 자리 상자가 있으면 게이트가 막는다

## 8. 발표자 노트

장 안 `<aside class="slide-notes">말할 내용</aside>`, CSS 로 숨김(`.slide-notes { display:none }`). 교수만 보는 곳: 요청에 수업 시간이 있으면 시간 배분(「12–16분」), 자료를 받았으면 이 장이 온 곳(「자료 12–13쪽」 또는 「자료 밖」), 활동 진행, 짚을 곳, 예상 답. 화면 문장을 그대로 되풀이하지 않고, 화면에 없는 설명·질문·예시를 쓴다. 장 화면(머리 줄·머리말 포함)은 학생이 보는 곳이다.

## 9. 페디가 확인하는 것

| 항목 | 수준 |
|---|---|
| 장 구분·장 크기 | 꼭 |
| 잘린 글 | 꼭 |
| 바깥 요청(허용 목록 밖) | 꼭 |
| 수식 못 읽음, 마크다운 기호, 편집 흔적 | 꼭 |
| 그림이 파일 밖에 있음 | 꼭 |
| 작은 글(24px 미만), 대비, 아래 빈 장, 없는 글꼴, 이모지, 지워진 요소 | 경고 |
