---
name: lecture-sim
description: 대학 수업용 시각 자료를 HTML 한 파일로 만든다. 멈춘 그림, 나란히 놓은 비교, 넘겨 보는 몇 컷(웹툰 포함), 움직이는 과정, 값을 바꾸는 시뮬, 돌려 보는 3D 모두 된다. 페디(phedy.ai) 반의 시각 자료 활동에 그대로 올리는 형식. 「심장 전도계 시각 자료」「역제곱 법칙」「동굴의 비유 웹툰」「n주차 시각 자료」 같은 요청에 쓴다.
---

# lecture-sim

이 스킬은 등록만 해 두면 된다. 지침과 코드의 최신판은 작업할 때마다 GitHub 에서 받는다.

## 시작할 때 한 번

1. 코드를 돌릴 수 있으면 이 스킬 폴더의 `fetch_latest.py` 를 돌린다:
   `python3 <이 스킬 폴더>/fetch_latest.py lecture-sim <작업 폴더>/phedy-skill/lecture-sim`
   성공하면 마지막 줄이 받은 폴더다. 그 폴더의 `SKILL.md` 를 읽고 그것을 이 스킬의 지침으로 그대로 따른다.
   지침의 `<SKILL>` 은 받은 그 폴더다(지침이 가리키는 reference·scripts 도 그 폴더 안에 있다).
2. 코드를 못 돌리지만 phedy 연결(MCP)의 `get_guide` 도구가 있으면 `{"skill": "lecture-sim"}` 로 지침을 받아 따르고,
   지침이 가리키는 글 파일은 `path` 를 붙여 받는다.

## 최신판을 못 받을 때

`fetch_latest.py` 가 실패하고(1 로 끝남) `get_guide` 도 안 되면, 이 폴더의 `GUIDE-offline.md` 를 지침으로 삼는다.
그때 `<SKILL>` 은 이 스킬 폴더다.
