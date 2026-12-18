# 수업 장면 검사 입력

학생이 실제로 확인해야 할 근거를 교재나 원자료에서 먼저 정한다. 실행 문제는 브라우저가 감지하고, 관찰과 해석의 타당성은 캡처를 보고 판정한다.

## 정지 자료

```json
{
  "judgment": "두 문서가 첫머리에서 누구의 권한을 말하는지 원문으로 비교한다",
  "first": [{"target":"#document-a"},{"target":"#document-b"}],
  "steps": [],
  "motion": false,
  "coverage": [
    {"kind":"representative","at":"first","targets":["#document-a","#document-b"],"observation":"누구의 권한을 명시하는지 대조한다"}
  ]
}
```

## 상태 비교

```json
{
  "judgment": "조건을 바꾼 뒤에도 기준과 단위가 같은 상태에서 두 값을 비교한다",
  "first": [{"target":"#baseline","text":"기준 20 cm"}],
  "steps": [
    {"action":"click","target":"#second-view","expect":[
      {"target":"#baseline","text":"기준 20 cm"},
      {"target":"#reading","number":{"equals":30}}
    ]}
  ],
  "motion": false,
  "coverage": [
    {"kind":"representative","at":"first","targets":["#baseline"],"observation":"기준을 먼저 읽는다"},
    {"kind":"risk","at":1,"targets":["#baseline","#reading"],"observation":"기준과 변경 뒤의 읽기 값이 함께 남는다"}
  ]
}
```

## 연속 과정

```json
{
  "judgment": "충전 후 전압계 값과 그래프의 점이 같은 값을 나타낸다",
  "first": [{"target":"#meter","number":{"equals":0}}],
  "steps": [
    {"action":"click","target":"#connect","expect":[{"target":"#meter"}]},
    {"action":"observe","expect":[
      {"target":"#meter","number":{"equals":3.16,"tolerance":0.01}},
      {"target":"#plot-point","number":{"attribute":"data-voltage","other":"#meter","tolerance":0.01}}
    ]},
    {"action":"click","target":"#pause","holdMs":300,"expect":[
      {"target":"#elapsed","number":{"equals":1}}
    ]}
  ],
  "motion": "#connect",
  "coverage": [
    {"kind":"representative","at":"first","targets":["#meter"],"observation":"충전 전 값을 읽는다"},
    {"kind":"risk","at":2,"targets":["#plot-point","#meter"],"observation":"같은 시점의 그래프와 전압계가 일치하는지 읽는다"}
  ]
}
```

`first`에는 처음 보이는 근거를 적는다. `click`은 PC 클릭과 폰 터치로 실행된다. 키보드는 `"action":"press","key":"ArrowRight"`, 드래그는 `"action":"drag","to":"#destination"`을 쓴다. 자동 진행 중간 상태는 `observe`로 추가 입력 없이 확인한다. `"waitMs":500`을 붙이면 500ms를 기다린 직후의 수치를 추가 수치 재시도 없이 확인한다. 함께 읽어야 하는 요소는 같은 단계의 `expect`에 `"inViewport":true`로 지정한다. 브라우저는 1280×720, 1280×800, 390×844에서 각 요소가 화면 안에 들어오는지 검사한다. 실제 겹침이나 글자 가독성은 캡처에서 확인한다.

`expect`는 `text`, `hidden:true`, `number`를 선택해서 쓴다. 수치는 요소에서 처음 읽히는 수를 검사하므로 값만 담은 요소를 지정한다. SVG의 실제 좌표나 표시와 연결된 속성이 근거라면 `attribute`를 지정한다. 다른 요소와 비교하려면 `other` 및 필요한 경우 `otherAttribute`를 사용한다. 위치를 대조할 때는 같은 좌표계의 속성을 선택한다. `holdMs`는 지정한 시간 동안 기대 결과를 반복해서 확인한다. 처음 조작하지 않아도 움직이는 장면이거나 드래그 좌표와 실제 터치 감각이 중요한 경우는 별도로 직접 확인한다.

실행 명령은 `node scripts/check_sim.mjs 결과.html --render --scene 검증.json --shots 검토폴더 --require-evidence`다. `motion`에는 연속 과정의 시작 조작을 적거나 정지 자료에서 `false`를 지정한다. 저장한 화면을 열고 검토 항목마다 `판정: 합격`, `판정: 수정 필요`, `판정: 확인 불가` 중 하나와 근거를 적는다. 수정 필요나 확인 불가가 남으면 화면 검토는 미완료다. 엄격한 검토 기록에서는 두 설명과 예상·실제 결과를 적고 PC와 폰의 해당 뷰포트 캡처 파일명을 넣는다. 직접 읽었다면 `근거 직접 확인: 확인`, 해결했거나 재설계가 불필요하다고 판단했다면 `재설계 필요: 해결 또는 불필요`를 적는다. 검사기는 이 기록의 완성 여부를 판정한다. 수업 사용 적합은 별도의 직접 관찰로 판단한다.

정지 비교의 첫 장면은 최상위에 `"firstTogether":true`, 조작 중 같은 상태에서 읽을 기대값은 해당 단계에 `"together":true`를 지정한다. 묶음의 모든 값을 한 브라우저 실행에서 읽고 실패하면 묶음 전체를 다시 읽는다. 묶음의 대상은 고유한 CSS 선택자로 지정한다. 첫 화면에 함께 읽을 원문·풀이·조건에는 각각 `inViewport:true`를 붙인다. 동작을 재탐색할 때는 중요한 시점을 지나친 뒤 다시 찾아가는 조작과 복원된 값·그림을 함께 검사한다.

표시 축척이나 정렬이 학습 근거라면 같은 장면 묶음 안에서 `box`로 CSS 픽셀 경계를 대조한다. 예를 들어 `{"target":"#compressed","box":{"metric":"width","other":"#reference","ratio":0.5,"tolerance":0.01}}`는 화면의 너비 비율을 검사한다. `width`·`height`의 기본 비율은 1이고 허용 오차는 비율 0.01이다. `top`·`left`·`bottom`·`right`는 두 위치 차이를 CSS 픽셀로 읽으며 기본 허용 오차는 1px이다. 치수가 보이는 도형 또는 축의 고유 선택자를 쓴다. 그림의 의미나 확대에서 새로 보이는 특징은 화면 검토에 기록한다.

조작 자료에서 결과 문구와 그 결과를 만들어 낸 실제 그림·기호·좌표·시간 상태를 함께 지정한다. 연속 과정에서 중간 시점의 관계가 학습 근거라면 종료값에 더해 그 상태도 확인한다. 정지 자료에서 핵심 영역을 검사한 뒤에는 해당 영역만 읽고 발문에 답할 수 있는지 화면과 원출처로 검증한다.

입력 범위가 있는 탐색 자료는 대표 위치 버튼 외에 학생이 조절하는 입력으로 중간값을 만든다. 화면과 관측값이 그 입력에 맞게 함께 달라지는지 검사한다. 미리 정한 관찰 시점은 복귀 경로로 따로 확인한다.


새 시나리오는 `--require-evidence`로 필수 기대값을 확인하고 `coverage`에 대표 관찰과 조작 자료의 위험 관찰을 적는다. 각 항목 형태는 `{"kind":"representative","at":"first","targets":["#baseline"],"observation":"비교 기준을 읽는다"}`다. `kind`는 `representative` 또는 `risk`이고, `at`은 `first` 또는 1부터 시작하는 단계 번호다. `targets`는 그 상태의 표시 기대값에서 가져온다. 두 관찰의 화면이 같다면 같은 장면을 가리킨다. 결론을 바꾸는 실제 도형·원문을 위험 장면에 연결한다. 검사하기 어려운 근거는 위험 항목에 `manualEvidence`로 무엇을 읽을지 적고 실제 PC·폰 캡처에서 확인한다. 실제 도형·문맥만 뒤집거나 제거한 별도 시험본에서 같은 입력으로 실패하는지 확인한다. 검수에서 새 오해를 발견하면 실제 입력·화면 근거와 함께 연결을 업데이트한다.

`--shots` 아래에는 HTML과 시나리오 버전별 하위 폴더가 생긴다. 각 폴더에 입력(`inputs.json`), 캡처, 화면 검토(`look.md`), 자동 검사 결과(`result.json`)가 모인다. 원래 학생 과제를 직접 수행해 내린 수업 사용 판정과 전후 폴더의 대응은 검토 기록에 적는다.

SVG에서 채운 모양이 기준 원반의 어느 쪽에 더 많이 보이는지가 근거라면 단계 묶음에 `{"target":"#lit","fillSide":{"side":"right","relativeTo":"#disc"}}`를 넣는다. 화면 좌표에서 SVG 채움 영역을 표본 검사하므로 부모 변환도 반영한다. 색·가림·클리핑은 캡처로 확인한다. 방향이 판단을 바꾸면 요소 자체의 표시 여부에 더해 화면 방향을 결정하는 부호 있는 값을 검사한다. 예를 들어 화살표 끝점의 좌표나 회전각에서 반대 방향의 값을 각각 확인한다. 결과의 `htmlHash`와 `sceneHash`로 화면 소스와 시나리오 변경을 구별한다. HTML 변경이 관찰 구성의 개선으로 이어졌는지는 전후 캡처로 판정한다.

재생 시간에 맞춰 움직이는 슬라이더가 있을 때 `motionRange`에 그 요소를 지정하면 시간 진행을 추가로 검사한다. 진동수나 조건을 설정하는 슬라이더는 제외한다. 시간 슬라이더가 없는 자료는 장면 기대값과 재생 캡처에서 실제 변화·멈춤을 확인한다.

## 화면에 보이는 근거를 직접 검사하기

firstTogether 또는 단계 together에서 다음 중 필요한 visual 기대값을 지정한다.

- {"kind":"position","other":"#membrane","side":"below","gap":0}는 최종 화면의 사각 경계가 막보다 아래에 있는지 확인한다. 부모 변환이 반영된다.
- {"kind":"canvasContrast","brighter":[0.5,0.4],"darker":[0.57,0.4],"min":0.12}는 2D 캔버스의 정규화한 두 점의 밝기 차를 확인한다.
- {"kind":"imageDistinct","other":"#photo-a","min":0.04}는 디코딩한 두 사진의 표본 차이를 확인한다.
- {"kind":"imageCrop","other":"#original","crop":[0.1,0.3,0.2,0.2],"max":0.08}는 확대 이미지와 원본의 정규화한 자른 범위가 일치하는지 표본을 대조한다.

대조 상태가 필요하면 위험 항목의 against에 first 또는 다른 실제 단계 번호를 기록한다. 명시한 참조 삭제만 자동 검출할 수 있다. 함께 움직일 그림의 좌표와 전제는 학생이 실제로 읽는 대상으로 지정한다. 샘플링은 가림, 색의 해석, 실제 글자 판독을 보증하지 않는다. 오류본의 바뀐 근거가 실패 원인인지 로그를 확인한다.

manualEvidence를 선언한 장면마다 look.md의 위험 <at> 판독, 위험 <at> PC, 위험 <at> 폰에 실제 판독과 해당 뷰포트 캡처 파일명을 쓴다. 예를 들어 단계 2는 1280x720-step-2-viewport.png와 390-step-2-viewport.png를 사용한다. 학생 과제 수행은 완료, 수업 사용은 적합 또는 조건부 적합으로 판정할 근거가 있을 때만 적는다. 변경 분류는 초안 유지, 검사 보완, 표시·구현 수정, 관찰 구성 재설계 중 실제로 한 변경을 쓴다. 자동 실행의 통과는 화면 판독이나 수업 적합성 승인과 별개로 기록된다.

## 제작 전 관찰 계획과 재발 방지

제작 전에 plan.json을 따로 보존한다. --plan plan.json을 기존 검사 명령에 추가한다. firstState와 각 단계의 state는 계획의 장면 이름에 대응한다. 조작이나 수치를 꼭 비교해야 한다면 checks에 상태별 값이나 조작을 적는다. 고정 조건은 같은 값으로, 달라지는 근거는 서로 다른 값으로 지정한다. 직접만 확인할 수 있는 관계는 위험 판독으로 남긴다. 같은 정지 장면 안에서 대표 관찰과 위험 관찰을 함께 수행할 수 있다. 계획과 시나리오 양쪽에서 없앤 조건의 교육적 중요성은 직접 검토한다.

예를 들어 관찰 계획은 {"observations":[{"relation":"수직 입사와 비스듬한 입사의 진행각을 대조한다","risk":true,"states":["oblique","normal"],"checks":[{"target":"#angle","field":"number","values":[20,0]}]}]}처럼 쓴다. #angle은 각 장면에서 화면에 실제 표시되는 값이어야 한다. field는 number, text, action 중 하나다. action은 해당 target의 실행 단계 종류(예: click, observe가 아닌 실제 조작)를 지정한다.

도형의 화면 경계가 영역 안에 있어야 할 때 visual에 {"kind":"boundsInside","other":"#wet","tolerance":0}을 넣는다. SVG와 HTML의 최종 표시 경계를 사용하며 그림자·필터 번짐·가림은 별도로 직접 확인한다. 최초 실패 상태 그대로 오류본과 수정본을 실행한다. 대기 시간이 핵심이면 시나리오에 deterministicClock: true를 지정하고 동일한 waitMs를 사용한다. 다른 시점을 추가할 수 있어도 실패 시점 검사를 옮기지 않는다.

단면의 직접 선택에는 `evidenceMode: "cut-pick"`을 쓴다. 두 곳 이상에서 `{"action":"click","target":"#model canvas","point":[0.55,0.40],"expect":[{"target":"#picked","text":"콩팥속질"}]}`처럼 요소 왼쪽 위 기준 [가로, 세로] 비율과 예상 표시명을 묶는다. 실제 마우스·터치 경로를 사용한다. 비율의 근거는 실제 캡처에서 정한다.

사료·작품 원본의 최소 획을 비교한다면 `evidenceMode: "source-detail"`을 쓰고 직접 판독하는 coverage에 `"sourceDetails":[{"id":"upper","target":"#strip0"},{"id":"middle","target":"#strip1"}]`처럼 필요한 모든 구역을 연결한다. `--require-evidence`는 PC·폰 캡처와 구역별로 읽은 획의 기록을 요구한다. 브라우저는 사진의 실제 역사적 의미나 획의 가독성을 자동으로 판정하지 않는다.

HTML 머리말에 `<!-- 핵심 근거: cut-pick -->` 또는 `<!-- 핵심 근거: source-detail -->`를 적으면, 해당 시나리오와 화면 증거를 빠뜨린 실행을 검사기가 차단한다.
휴대폰에서 같은 구조의 화면상 위치가 달라지면 실제 휴대폰 캡처를 기준으로 `phonePoint`를 추가한다. 두 크기 모두 서로 다른 점에서 서로 다른 이름이 나와야 한다.
원본 관찰 후 정답을 펼치는 조작은 스크롤 뒤에 둘 수 있다. 이때 처음 화면의 판독 근거는 각각 `inViewport`로 확인하고 펼침 자체는 다음 단계에서 검사한다.
