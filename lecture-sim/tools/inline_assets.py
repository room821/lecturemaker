#!/usr/bin/env python3
"""HTML 안 그림 주소(href·src, 상대 경로)를 data: 로 바꿔 한 파일로 만든다.
사용: python3 tools/inline_assets.py 결과.html
- 주소는 결과 HTML 기준 상대 경로, 또는 스킬 폴더 기준(assets/...)으로 찾는다
- 받은 그림이 크면 먼저 줄인다(긴 변 1600px, 장당 500KB 안팎). sips(맥)나 PIL이 있으면 이 도구가 줄인다"""
import base64, mimetypes, pathlib, re, sys, subprocess, shutil, tempfile
html_path = pathlib.Path(sys.argv[1]).resolve(); skill = pathlib.Path(__file__).resolve().parent.parent
s = html_path.read_text(encoding='utf-8'); n = 0; miss = []
def shrink(p):
    if p.stat().st_size < 600_000 or p.suffix.lower() not in ('.png', '.jpg', '.jpeg', '.webp'): return p.read_bytes(), mimetypes.guess_type(p.name)[0]
    tmp = pathlib.Path(tempfile.mkdtemp()) / (p.stem + '.jpg')
    try:
        from PIL import Image
        im = Image.open(p).convert('RGB'); im.thumbnail((1600, 1600)); im.save(tmp, 'JPEG', quality=82)
    except Exception:
        if shutil.which('sips'): subprocess.run(['sips', '-Z', '1600', '-s', 'format', 'jpeg', str(p), '--out', str(tmp)], capture_output=True)
        else: return p.read_bytes(), mimetypes.guess_type(p.name)[0]
    return tmp.read_bytes(), 'image/jpeg'
def rep(m):
    global n
    ref = m.group(2)
    for base in (html_path.parent, skill, pathlib.Path.cwd()):
        p = (base / ref).resolve()
        if p.exists():
            data, mime = shrink(p); n += 1
            return f'{m.group(1)}="data:{mime or "image/png"};base64,{base64.b64encode(data).decode()}"'
    miss.append(ref); return m.group(0)
s = re.sub(r'\b(href|src|xlink:href)="(?!data:|https?:|#)([^"]+\.(?:png|jpe?g|webp|gif|svg))"', rep, s, flags=re.I)
# 스크립트 안 문자열 주소도('materials/found01.jpg', "assets/x.png") 바꾼다
def rep_js(m):
    q, ref = m.group(1), m.group(2)
    r = rep(type('M', (), {'group': lambda self, i: {0: m.group(0), 1: '_', 2: ref}[i]})())
    if r.startswith('_="'): return q + r[3:-1] + q
    return m.group(0)
s = re.sub(r'([\'"`])((?!data:|https?:)[\w./-]+\.(?:png|jpe?g|webp|gif))\1', rep_js, s, flags=re.I)
html_path.write_text(s, encoding='utf-8')
print(f'그림 {n}개를 파일 안에 넣었어요: {html_path}' + (f' / 못 찾은 주소: {miss}' if miss else ''))
