#!/usr/bin/env python3
"""공개 라이선스 그림을 찾아 받는다(Wikimedia Commons — OpenStax·Servier 그림도 여기 많이 올라 있다).
사용: python3 tools/find_image.py "nephron diagram" [--out materials] [--n 6]
- 검색어는 영어가 잘 걸린다. 「OpenStax 주제」「Servier 주제」처럼 출처 이름을 붙이면 교재 그림이 나온다
- 라이선스가 CC0·CC BY·공공 영역인 것만 받는다(CC BY-SA 는 --allow-sa 를 줄 때만, NC 는 받지 않음)
- 받은 그림은 out 폴더에 두고, 목록(파일·제목·라이선스·작가·주소)을 out/found.md 에 적는다
- 받은 뒤 그림을 이미지 보는 도구로 하나씩 열어 맞는지 보고 고른다"""
import argparse, json, pathlib, re, sys, time, urllib.parse, urllib.request

UA = {'User-Agent': 'lecture-sim-skill/1.0 (educational visual builder)'}

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read()

def clean(html):
    return re.sub(r'<[^>]+>', '', html or '').strip()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('query'); ap.add_argument('--out', default='materials'); ap.add_argument('--n', type=int, default=6)
    ap.add_argument('--allow-sa', action='store_true')
    a = ap.parse_args()
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    params = {
        'action': 'query', 'format': 'json', 'generator': 'search', 'gsrnamespace': '6',
        'gsrsearch': f'{a.query} filetype:bitmap|drawing', 'gsrlimit': '30',
        'prop': 'imageinfo', 'iiprop': 'url|extmetadata|size|mime', 'iiurlwidth': '1400',
    }
    # 0건이면 검색어를 뒤에서부터 줄여 가며 다시 찾는다(「OpenStax nephron filtration secretion」 → 「OpenStax nephron」)
    words = a.query.split(); pages = []
    while words and not pages:
        params['gsrsearch'] = f"{' '.join(words)} filetype:bitmap|drawing"
        data = json.loads(get('https://commons.wikimedia.org/w/api.php?' + urllib.parse.urlencode(params)))
        pages = sorted((data.get('query') or {}).get('pages', {}).values(), key=lambda p: p.get('index', 0))
        if not pages: print(f"「{' '.join(words)}」 0건, 줄여서 다시 찾아요", file=sys.stderr); words = words[:-1]
    if words and words != a.query.split(): print(f"검색어 「{' '.join(words)}」로 찾았어요")
    rows, got = [], 0
    start = len(list(out.glob('found*.*')))
    for p in pages:
        if got >= a.n: break
        ii = (p.get('imageinfo') or [{}])[0]; md = ii.get('extmetadata', {})
        lic = clean(md.get('LicenseShortName', {}).get('value', ''))
        low = lic.lower()
        if 'nc' in low.replace('cc0', '').split() or '-nc' in low or 'noncommercial' in low: continue
        ok = ('cc0' in low or 'public domain' in low or 'pd' == low or re.search(r'cc[ -]by(?![ -]?sa)', low))
        if not ok and not (a.allow_sa and 'sa' in low): continue
        url = ii.get('thumburl') or ii.get('url')
        if not url: continue
        ext = '.png' if 'png' in (ii.get('mime') or '') or url.lower().endswith('.png') else '.jpg'
        name = f'found{start + got + 1:02d}{ext}'
        time.sleep(1.2)
        try: (out / name).write_bytes(get(url))
        except Exception as e: print('받기 실패:', p.get('title'), e, file=sys.stderr); continue
        got += 1
        rows.append(f"| {name} | {p.get('title','').replace('File:','')} ({ii.get('thumbwidth') or ii.get('width')}×{ii.get('thumbheight') or ii.get('height')}px) | {lic} | {clean(md.get('Artist', {}).get('value',''))[:60]} | {ii.get('descriptionurl','')} |")
    md_path = out / 'found.md'
    head = '' if md_path.exists() else '| 파일 | 제목 | 라이선스 | 작가 | 주소 |\n|---|---|---|---|---|\n'
    with md_path.open('a', encoding='utf-8') as f: f.write(head + '\n'.join(rows) + ('\n' if rows else ''))
    print(f'{got}장 받았어요({out}). 목록: {md_path}' if got else '맞는 라이선스의 그림을 못 찾았어요. 검색어를 바꾸거나(영어, 「OpenStax 주제」) 교수 자료를 써요.')
    for r in rows: print(r)

if __name__ == '__main__':
    main()
