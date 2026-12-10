#!/usr/bin/env python3
"""시각 자료 HTML 의 「꼭 고칠 것」을 파이썬만으로 검사한다(Node·브라우저가 없는 채팅 코드 실행 칸용).
scripts/check_sim.mjs 의 정적 검사 중 막는 것만 옮겼다. 화면 찍기·스크립트 문법은 못 본다(문법은 괄호 짝만 대강 본다).

    python3 tools/check_sim.py 결과.html
"""
import re
import sys

ALLOWED = (
    'https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/',
    'https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/',
    'https://fonts.googleapis.com/css2?',
    'https://fonts.gstatic.com/',
    # 3D 재료(12-04): 페디 재료 부품·모형이 쓰는 three.js. 재료 꾸러미는 아래 PINNED 로 숫자 버전을 박았는지 본다
    'https://cdn.jsdelivr.net/npm/three@0.160.0/',
)
PINNED = re.compile(r'^https://cdn\.jsdelivr\.net/npm/phedy-materials@\d+\.\d+\.\d+/')
USES_MATERIAL = re.compile(r'https://cdn\.jsdelivr\.net/npm/phedy-materials@\d+\.\d+\.\d+/')
NET = [(r'\bfetch\s*\(', 'fetch'), (r'\bXMLHttpRequest\b', 'XMLHttpRequest'), (r'\bnew\s+WebSocket\b', 'WebSocket'),
       (r'\bEventSource\b', 'EventSource'), (r'\bsendBeacon\s*\(', 'sendBeacon'), (r'\bimport\s*\(', '동적 import'),
       (r'\bnew\s+Worker\s*\(', 'Worker')]


def check(html):
    out = []
    add = lambda level, id_, msg: out.append((level, id_, msg))
    urls = set()
    for pat in (r'\b(?:src|href|action|poster|data)\s*=\s*["\']?\s*((?:https?:)?//[^"\'\s>]+)',
                r'@import\s+(?:url\()?["\']?((?:https?:)?//[^"\')\s]+)',
                r'url\(\s*["\']?((?:https?:)?//[^"\')\s]+)',
                r'\bimport\s+(?:[^"\';]+\s+from\s+)?["\']((?:https?:)?//[^"\']+)'):
        urls.update(re.findall(pat, html, re.I))
    for u in sorted(urls):
        if not u.startswith(ALLOWED) and not PINNED.match(u):
            add('꼭', 'SIM-EXT', f'허용 목록 밖 바깥 주소: {u[:100]} — 학생 화면에서 막혀요. 파일 안에 넣거나 직접 그려요.')
    for pat, what in NET:
        if re.search(pat, html):
            add('꼭', 'SIM-NET', f'{what} 로 바깥에 나가려 해요 — 값은 코드 안에.')
    if not re.search(r'<!--[\s\S]*?재료\s*:', html[:20000]):
        add('꼭', 'SIM-MATERIAL', 'HTML 맨 위 주석에 「재료:」 줄이 없어요 — 쓴 그림과 출처, 찾아본 것, 못 찾았으면 그 까닭을 적어요.')
    mat = re.search(r'<!--[\s\S]*?재료\s*:([\s\S]*?)-->', html[:20000])
    if mat and re.search(r'바탕|\.(?:webp|png|jpe?g)\b|found\d', mat.group(1), re.I) and not re.search(r'data:image/', html) and not USES_MATERIAL.search(html):
        add('꼭', 'SIM-MATERIAL-UNUSED', '「재료:」 줄은 그림을 바탕으로 썼다는데 파일 안에 그림이 없어요 — 실제로 깔거나, 다시 그렸다면 「구성을 따라 코드로 다시 그림」과 요소를 적어요.')
    if USES_MATERIAL.search(html) and re.search(r'model-viewer/v[4-9]', html) and not re.search(r'\.heartCycle\s*\(|\.pulse\s*\(|\.flow\s*\(', html):
        add('경고', 'SIM-3D-STATIC', '3D 모형을 띄우기만 하고 움직이지 않아요 — 도식과 같은 시간 t 로 pulse·highlight·flow 를 부르는 move3d(t) 를 짜서 3D 도 뛰고 흐르게 해요.')
    if re.search(r'<svg\b|createElementNS', html) and re.search(r'[\'"]text[\'"]|<text\b', html) and 'fitLabels' not in html and not re.search(r'THREE|webgl', html, re.I):
        add('경고', 'SIM-STARTER', '시작 파일의 label()·fitLabels 없이 SVG 글자를 그렸어요 — 폰에서 이름표가 겹치기 쉬워요.')
    local = sorted(set(re.findall(r'["\'`]((?!data:|https?:|//)[\w./-]+\.(?:png|jpe?g|webp|gif))["\'`]', html, re.I)))
    if local:
        add('꼭', 'SIM-LOCAL-ASSET', f'그림이 파일 밖에 있어요({", ".join(local[:3])}) — python3 tools/inline_assets.py 결과.html 로 파일 안에 넣어요.')
    for m in re.finditer(r'<(?:img|image)\b[^>]*\b(?:class|id)="([^"]+)"[^>]*(?:src|href)="data:image', html, re.I):
        for name in m.group(1).split():
            if re.search(r'[.#]' + re.escape(name) + r'\s*\{[^}]*(?:display\s*:\s*none|visibility\s*:\s*hidden|opacity\s*:\s*0(?![.\d]))', html, re.I):
                add('꼭', 'SIM-HIDDEN-ASSET', f'넣어 둔 그림({name})을 숨겨 놓았어요 — 재료는 무대의 바탕으로 보여야 해요.')
    if not re.search(r'(?:html|body)[^{]*\{[^}]*background', html, re.I):
        add('경고', 'SIM-BG', 'body 바탕색이 없어요 — 어두운 화면에서 글이 안 보여요.')
    for m in re.finditer(r'<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)</script>', html, re.I):
        code = re.sub(r'//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|`(?:\\.|[^`\\])*`', '', m.group(1))
        for a, b in ('()', '[]', '{}'):
            if code.count(a) != code.count(b):
                add('꼭', 'SIM-SYNTAX', f'스크립트 괄호 {a}{b} 짝이 안 맞아요({code.count(a)}:{code.count(b)}) — 이대로면 화면이 안 그려질 수 있어요.')
    return out


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    html = open(sys.argv[1], encoding='utf-8').read()
    found = check(html)
    for level, id_, msg in found:
        print(f'[{level}] {id_} {msg}')
    must = sum(1 for f in found if f[0] == '꼭')
    print(f'꼭 고칠 것 {must}, 살펴볼 것 {len(found) - must}')
    sys.exit(1 if must else 0)


if __name__ == '__main__':
    main()
