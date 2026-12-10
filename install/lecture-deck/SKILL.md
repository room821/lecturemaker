---
name: lecture-deck
description: 대학 수업 교안(슬라이드)을 HTML 한 파일로 만든다. 장마다 1920×1080, 페디(phedy.ai) 반에 그대로 올려 학생이 장을 넘기며 볼 수 있는 형식. 「n주차 교안 만들어 줘」「50분 수업 슬라이드」「강의 자료를 교안으로」「지난 강의처럼」 같은 요청에 쓴다. 교수가 전에 쓴 교안을 주면 그 모양을 재서 따르고, 교재를 주면 그림·숫자를 교재와 대조한다. 넘길 파일은 검사 게이트(gate.py)만 만든다.
---

# lecture-deck

이 스킬은 등록만 해 두면 된다. 지침과 코드의 최신판은 작업할 때마다 GitHub 에서 받는다.

## 시작할 때 한 번

1. 코드를 돌릴 수 있으면 이 스킬 폴더의 `fetch_latest.py` 를 돌린다:
   `python3 <이 스킬 폴더>/fetch_latest.py lecture-deck <작업 폴더>/phedy-skill/lecture-deck`
   성공하면 마지막 줄이 받은 폴더다. 그 폴더의 `SKILL.md` 를 읽고 그것을 이 스킬의 지침으로 그대로 따른다.
   지침의 `<SKILL>` 은 받은 그 폴더다(지침이 가리키는 reference·scripts 도 그 폴더 안에 있다).
2. 코드를 못 돌리지만 phedy 연결(MCP)의 `get_guide` 도구가 있으면 `{"skill": "lecture-deck"}` 로 지침을 받아 따르고,
   지침이 가리키는 글 파일은 `path` 를 붙여 받는다.

## 최신판을 못 받을 때

`fetch_latest.py` 가 실패하고(1 로 끝남) `get_guide` 도 안 되면, 이 폴더의 `GUIDE-offline.md` 를 지침으로 삼는다.
그때 `<SKILL>` 은 이 스킬 폴더다.
