# science-kit 계산 모듈을 채택한 실험 조립
1. 요청한 질문에 필요한 기구를 kit.tools에서 찾고 kit.models의 입력 단위·범위·계산 한계와 비교한다. 외형이 정답인 경우 기구 사진이나 검증된 형상을 별도로 확보한다.
2. scripts/assemble-experiment.mjs의 assemble을 제작 단계에서 불러와 아래처럼 사용한다. 수업 파일에는 필요한 조립 함수만 포함한다. 로컬 파일 경로 또는 미배포 CDN 주소를 게시물에 넣지 않는다.
3. 첫 단계 변수 하나를 바꾼다. 다음 단계는 이전 출력의 물리량 키와 단위가 모두 같은 입력에만 연결한다. 범위를 벗어나면 임의로 보정하지 않고 해당 입력을 거절한다.
4. 가상 측정과 실측을 분리한다. 표와 그래프에는 단위·고정 조건·계산값 여부를 유지한다. 무작위 오차는 기본으로 끈다. 학생이 예측한 값과 결과를 비교한다.
5. 최소·중간·최대값을 sample로 미리 검사한다. 여러 식을 연결하면 개별 식의 범위보다 좁아질 수 있다. 게시 전 실제 조작과 재진입을 확인한다.

아래 api는 get_material이 제공하는 science-kit 모듈이다.
```js
const experiment = assemble(api, {
  vary:'aliquot',
  steps:[
    {id:'dilution',values:{stock:0.01,final:50}},
    {id:'absorbance',from:'concentration',values:{path:1,epsilon:100}},
    {id:'transmission',from:'absorbance'}
  ]
});
const series = experiment.sweep([1,5,10,15,20]);
```
위 예시는 계산만 한다. 기구를 사용할 때는 related에서 science-equipment의 모듈을 가져오고 assemble의 두 번째 인자에 geometry를 넣어 매 단계 사양을 검사한다. 5 mL 고정 피펫으로 위의 여러 분취량을 표시하지 않는다. 고정 피펫을 쓰려면 aliquot을 5, final을 50으로 두고 stock을 바꾼다. 모델별 terms는 후보 탐색용이며 여러 단계가 필요한 경우 질문과 측정량으로 최종 선택한다.

분취량 5 mL에서 계산 농도 0.001 mol/L, 흡광도 0.1, 투과율 약 79.43%다. 같은 첫 두 단계만 사용하면 흡광도를 종속 변수로 삼을 수 있다. 수업 목적에 따라 단계와 종속 변수를 정한다.
