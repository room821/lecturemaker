#!/usr/bin/env python3
"""넘길 교안을 만드는 유일한 문. 게이트를 못 넘은 교안은 final/ 에 있을 수 없다.

    python3 scripts/gate.py draft.html gate.json --work work     (직접 쓴 교안)
    python3 scripts/gate.py deck.json gate.json --work work      (빌더 길 — 게이트가 빌더를 돌린다)

gate.json: floor.json 과 같은 칸(pages·media·figures_out·errata) + "style": "style_profile.json"(본보기가 있을 때)
차례:
  G0 요청·범위: gate.json asked(요청이 정한 것마다 드러난 장), scope(계획표의 다룰 범위)의 수업·읽기 주제가 장 글에 정말 있는지, 뺀 주제는 요청·받은 자료가 뺀 것인지,
      내용 자료 없이 짰으면 주제가 8개 이상인지
  G1~G4 바닥(floor_check): 교재 그림 다 넣기·그림 속 말·교과서 숫자 대조·교재 오기·형식
  G5 본보기 닮음: 본보기 틀(style_profile 의 frame)과 대 봄 — 쪽 번호·머리줄 자리, 가장 작은 글자, 장당 글자
      읽히는 장: 빈 그림 자리 상자, 글자·바탕 대비, 한 장 표 칸 수, 표 있는 장의 비율(알림)
  G6 렌더 측정: 브라우저로 그려 장 밖으로 넘친 것·잘린 글, 그림(svg) 안 글 겹침·점 덮은 이름표·그림 틀에 걸려 잘린 상자
  G7 눈 검수: work/sheet.jpg 를 보고 쓴 work/review.json 이 지금 draft 와 맞아야
다 넘으면 work/final/slides.html 과 work/gate-report.json. 하나라도 못 넘으면 work/final/ 을 지운다.
끝 코드: 0 통과(final 씀), 1 고칠 것, 3 도구 없음(브라우저), 4 빈 장, 5 눈 검수 기록 필요.

수치 꼬리표: [본보기] 본보기를 잰 값에서, [통념] 본보기가 없을 때 쓰는 기본(근거 약함 — 본보기가 있으면 그것이 이김).
"""
import hashlib
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import floor_check  # noqa: E402
import shoot_deck  # noqa: E402
from shoot_figs import find_browser  # noqa: E402

DIGITS = re.compile(r"^\d{1,3}$")
DEFAULT_MIN = 24 / 1080      # [통념] 본보기 없을 때 가장 작은 글자 하한(높이 1080 장의 24px — 강의실 뒷줄에서 읽히는 크기)
DEFAULT_MAX_CHARS = 320      # [통념] 본보기 없을 때 장당 글자 알림(막지 않음 — 잰 근거 없음)
CONTRAST_MIN, CONTRAST_LARGE = 4.5, 3.0   # [통념] WCAG AA — 보통 글 4.5:1, 큰 글(36px 이상, 굵으면 28px 이상) 3:1
MAX_WORDY_CELLS = 9          # [통념] 한 표에 문장 칸(12자 넘는 칸) 상한 — 숫자 표는 커도 읽히지만 문장 칸이 많으면 못 읽고 관계도 안 보임
TABLE_SHARE = 0.3            # [통념] 표 있는 장이 본문 장의 이만큼을 넘으면 알림
# 빈 그림 자리: 넘기는 교안에 「여기 그림」 상자를 남기면 학생 화면에 빈 칸이 보인다
PLACEHOLDER = re.compile(r"(그림|사진|이미지|도판)\s*(을\s*|를\s*)?(넣을|들어갈|올릴|붙일)\s*자리|(그림|사진|이미지|도판)\s*자리$"
                         r"|figure to add|image placeholder|insert (an? )?(image|figure|picture) here", re.I)
REVIEW_ITEMS = [
    "겹치거나 잘린 글이 없다",
    "그림 속 글자와 표가 읽힌다",
    "그림과 그 옆 설명이 서로 맞다(그린 모식도의 위아래·안팎·붙는 곳·이름표가 원고와 맞다)",
    "장마다 말하려는 것이 하나다",
    "본보기가 있으면 같은 사람이 만든 장처럼 보인다(머리·꼬리·카드·색)",
]

MEASURE_JS = r"""
<script>(function(){
function hex(c){var m=c.match(/\d+(\.\d+)?/g);if(!m)return c;return '#'+m.slice(0,3).map(function(v){return ('0'+Math.round(+v).toString(16)).slice(-2)}).join('').toUpperCase();}
function shown(el){for(var a=el;a&&a.nodeType===1;a=a.parentElement){var c=getComputedStyle(a);if(c.display==='none'||c.visibility==='hidden'||+c.opacity===0)return false;}return true;}
function cut(a,b){return [Math.min(a.right,b.right)-Math.max(a.left,b.left),Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)];}
// 그림(svg) 안: 글끼리 겹침(돌린 축 이름 포함, 맞닿은 두 줄 이름표는 뺌), 이름표가 작은 점을 덮음, 상자·글이 그림 틀에 걸려 잘림
function figs(s,over){s.querySelectorAll('svg').forEach(function(g){if(g.parentElement.closest('svg')||!shown(g))return;var G=g.getBoundingClientRect();if(!G.width)return;
 var T=[].slice.call(g.querySelectorAll('text')).filter(function(t){return !t.closest('defs,symbol,marker,pattern,clipPath,mask')&&t.textContent.trim()&&shown(t)}).map(function(t){return {t:t.textContent.replace(/\s+/g,' ').trim().slice(0,20),r:t.getBoundingClientRect()}}).filter(function(x){return x.r.width>1&&x.r.height>1});
 for(var i=0;i<T.length;i++)for(var j=i+1;j<T.length;j++){var a=T[i].r,b=T[j].r,c=cut(a,b),mh=Math.min(a.height,b.height),mw=Math.min(a.width,b.width);
  if((c[0]>-2&&c[1]>0.3*mh)||(c[1]>-2&&c[0]>0.3*mw&&c[1]>0.3*mh))over.push({what:'overlap',tag:'svg',text:T[i].t+' / '+T[j].t});}
 g.querySelectorAll('rect,circle,ellipse,text,image').forEach(function(e){if(e.closest('defs,symbol,marker,pattern,clipPath,mask')||!shown(e))return;var r=e.getBoundingClientRect();if(!r.width&&!r.height)return;var ec=getComputedStyle(e);
  if(/^(circle|ellipse)$/i.test(e.tagName)){if(ec.fill!=='none'&&r.width<40&&r.height<40)T.forEach(function(x){var c=cut(r,x.r);if(c[0]>0&&c[1]>0&&c[0]*c[1]>0.25*r.width*r.height)over.push({what:'overlap',tag:'svg',text:x.t+' / 점'});});return;}
  var sw=0;if(ec.stroke&&ec.stroke!=='none'){var m=e.getScreenCTM();sw=(parseFloat(ec.strokeWidth)||0)/2*(m?Math.abs(m.a):1);}
  if(getComputedStyle(g).overflow!=='visible'&&Math.max(G.left-(r.left-sw),r.right+sw-G.right,G.top-(r.top-sw),r.bottom+sw-G.bottom)>=1.5)over.push({what:'figclip',tag:e.tagName,text:(e.textContent||'').trim().slice(0,30)});});});}
var out=[];document.querySelectorAll('section.slide').forEach(function(s){
 var R=s.getBoundingClientRect(),spans=[],over=[];
 var w=document.createTreeWalker(s,NodeFilter.SHOW_TEXT),nd;
 while((nd=w.nextNode())){var t=nd.nodeValue.replace(/\s+/g,' ').trim();if(!t)continue;var el=nd.parentElement;
  if(el.closest('aside.slide-notes,script,style,noscript'))continue;var cs=getComputedStyle(el);
  if(cs.display==='none'||cs.visibility==='hidden'||+cs.opacity===0)continue;
  var rg=document.createRange();rg.selectNodeContents(nd);var rs=[].slice.call(rg.getClientRects()).filter(function(r){return r.width>0&&r.height>0});
  if(!rs.length)continue;var x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;rs.forEach(function(r){x0=Math.min(x0,r.left);y0=Math.min(y0,r.top);x1=Math.max(x1,r.right);y1=Math.max(y1,r.bottom)});
  var bg=null;if(!el.closest('svg')){for(var a=el;a;a=a.parentElement){var ac=getComputedStyle(a);if(ac.backgroundImage&&ac.backgroundImage!=='none')break;var bc=ac.backgroundColor;if(bc&&!/^rgba\(.*,\s*0\)$/.test(bc)&&bc!=='transparent'){bg=bc;break;}}if(!a&&!bg)bg='rgb(255, 255, 255)';}
  spans.push({t:t,box:[(x0-R.left)/R.width,(y0-R.top)/R.height,(x1-R.left)/R.width,(y1-R.top)/R.height],size:parseFloat(cs.fontSize)/R.height,color:hex(cs.color),fg:cs.color,bg:bg,bold:+cs.fontWeight>=700});}
 var tables=[].slice.call(s.querySelectorAll('table')).filter(function(t){return !t.closest('aside.slide-notes')}).map(function(t){var c=[].slice.call(t.querySelectorAll('td,th'));return [c.length,c.filter(function(x){return (x.innerText||'').replace(/\s/g,'').length>12}).length]});
 [s].concat([].slice.call(s.querySelectorAll('*'))).forEach(function(el){if(el.closest('aside.slide-notes'))return;var cs=getComputedStyle(el);
  if(cs.display==='none'||cs.visibility==='hidden')return;var r=el.getBoundingClientRect();if(!r.width||!r.height)return;
  var txt=(el.innerText||'').trim(),vis=txt||el.tagName==='IMG';
  if(el!==s&&vis&&(r.left<R.left-2||r.top<R.top-2||r.right>R.right+2||r.bottom>R.bottom+2)&&!el.children.length)over.push({what:'out',tag:el.tagName,text:txt.slice(0,30)});
  if(vis&&(cs.overflowY!=='visible'||cs.overflow!=='visible')&&el.clientHeight>0&&el.scrollHeight>el.clientHeight+3)over.push({what:'clip',tag:el.tagName,text:txt.slice(0,30)});});
 figs(s,over);
 out.push({w:R.width,h:R.height,spans:spans,over:over,tables:tables});});
var pre=document.createElement('pre');pre.id='__gate';pre.textContent=JSON.stringify(out);document.body.appendChild(pre);})();</script>
"""


def measure(html_path, browser):
    """브라우저로 장마다 보이는 글(자리·크기·색)과 넘침·잘림을 잰다."""
    head, secs, tail = shoot_deck._split(open(html_path, encoding="utf-8").read())
    page = head + "\n".join(secs) + MEASURE_JS + tail
    with tempfile.TemporaryDirectory() as tmp:
        p = os.path.join(tmp, "m.html")
        open(p, "w", encoding="utf-8").write(page)
        r = subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
                            f"--user-data-dir={os.path.join(tmp, 'p')}", "--virtual-time-budget=8000",
                            "--window-size=1920,1080", "--dump-dom", "file://" + p],
                           capture_output=True, text=True, timeout=180)
    m = re.search(r'<pre id="__gate">(.*?)</pre>', r.stdout, re.S)
    if not m:
        return None
    import html as h
    return json.loads(h.unescape(m.group(1)))


def _near(box, ref, tol):
    return abs(box[0] - ref[0]) < tol and abs(box[1] - ref[1]) < tol


def _nchars(t):
    return len(re.sub(r"\s", "", t))


def _rgba(c):
    """getComputedStyle 색 문자열 → (r, g, b, a). 못 읽으면 None."""
    c = (c or "").strip()
    m = re.findall(r"[\d.]+", c)
    if len(m) < 3:
        return None
    if c.startswith("color(srgb"):  # color-mix() 는 0~1 값으로 계산됨
        return tuple(float(x) * 255 for x in m[:3]) + (float(m[3]) if len(m) > 3 else 1.0,)
    if not c.startswith("rgb"):  # lab·oklch 같은 다른 색 공간은 재지 않음
        return None
    return tuple(float(x) for x in m[:3]) + (float(m[3]) if len(m) > 3 else 1.0,)


def _lum(rgb):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(rgb[0]) + 0.7152 * ch(rgb[1]) + 0.0722 * ch(rgb[2])


def contrast(fg, bg):
    """글자색·바탕색(계산된 CSS 색) 대비. 글자색이 반투명이면 바탕에 섞어 잰다. 못 재면 None."""
    f, b = _rgba(fg), _rgba(bg)
    if not f or not b:
        return None
    a = f[3]
    f = tuple(f[i] * a + b[i] * (1 - a) for i in range(3))
    l1, l2 = sorted((_lum(f), _lum(b)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def judge(slides, frame):
    """잰 값(measure)을 본보기 틀(frame, 없으면 None)과 대 본다 → [(코드, 장, 말)]."""
    probs = []
    pn = rh = None
    if frame:
        pn = frame["chrome"].get("page_number")
        rh = frame["chrome"].get("running_head")
        pn = pn if pn and pn["share"] >= 0.8 else None
        rh = rh if rh and rh["share"] >= 0.6 else None
    min_ok = frame["type"]["min"] * 0.9 if frame else DEFAULT_MIN
    min_tag = f"[본보기] 본보기의 가장 작은 글자 {round(frame['type']['min'] * 1080)}px" if frame else "[통념] 24px"
    max_chars = round(frame["density"]["chars"]["p90"] * 1.5) if frame else DEFAULT_MAX_CHARS
    max_tag = f"[본보기] 본보기 글 있는 장의 90% 가 {frame['density']['chars']['p90']}자 아래" if frame else "[통념]"
    no_pn, no_rh = [], []
    for n, s in enumerate(slides, 1):
        sp = s["spans"]
        chrome = set()
        if pn:
            hit = [i for i, x in enumerate(sp) if DIGITS.match(x["t"]) and _near(x["box"], pn["box"], 0.06)]
            chrome |= set(hit)
            if not hit and n > 1:
                no_pn.append(n)
        if rh:
            hit = [i for i, x in enumerate(sp) if _near(x["box"], rh["box"], 0.05) and abs(x["size"] - rh["size"]) < rh["size"] * 0.35]
            chrome |= set(hit)
            if not hit and n > 1:
                no_rh.append(n)
        body = [x for i, x in enumerate(sp) if i not in chrome]
        weights = sorted((x["size"], _nchars(x["t"])) for x in body)
        tot = sum(w for _, w in weights)
        if tot:
            acc, p5 = 0, weights[-1][0]
            for v, w in weights:
                acc += w
                if acc >= 0.05 * tot:
                    p5 = v
                    break
            if p5 < min_ok:
                small = [x["t"][:20] for x in body if x["size"] < min_ok][:2]
                probs.append((1, n, f"G5 글자가 너무 작음: {round(p5 * 1080)}px(높이 1080 기준) — {min_tag}. 「{' / '.join(small)}」 — 줄이거나 장을 나눔, 글자를 줄여 맞추지 않음"))
        ph = [x["t"] for x in sp if PLACEHOLDER.search(x["t"])]
        if ph:
            probs.append((1, n, f"빈 그림 자리 「{ph[0][:30]}」 — 넘기는 교안에 그림 없는 자리 상자를 남기지 않아요. 그림을 받아 넣거나, "
                                "못 받으면 이 장을 그림 없이 서게 다시 짜고(관계를 보이는 도식·다른 장 꼴) 넣으면 좋을 그림은 답장으로 교수에게"))
        low = []
        for x in sp:
            if x.get("bg") is None or "fg" not in x:
                continue
            r = contrast(x["fg"], x["bg"])
            px = x["size"] * 1080
            need = CONTRAST_LARGE if px >= 36 or (x.get("bold") and px >= 28) else CONTRAST_MIN
            if r is not None and r < need:
                low.append((r, x["t"][:20], need))
        if low:
            r, t, need = min(low)
            probs.append((1, n, f"글자와 바탕 대비가 낮음 {r:.1f}:1(필요 {need}:1) 「{t}」 외 {len(low) - 1}곳 — [통념] 화면에 비추면 더 흐려짐. 글자를 진하게(먹색) 하거나 바탕을 옅게"))
        wordy = max([t[1] if isinstance(t, (list, tuple)) else 0 for t in s.get("tables") or []] or [0])
        if wordy > MAX_WORDY_CELLS:
            probs.append((1, n, f"표에 문장 칸 {wordy}개 — [통념] 한 표 {MAX_WORDY_CELLS}개 안(숫자 칸은 안 셈). 구조·작동·과정·원인이면 단면·흐름 그림으로, 아니면 장을 나누거나 칸을 낱말로"))
        nch = sum(_nchars(x["t"]) for x in body)
        if nch > max_chars:
            # 글자 수 상한은 본보기를 잰 값일 때만 막는다 — [통념] 값은 잰 근거가 없어 알림만
            probs.append((1 if frame else 0, n, f"G5 장 글이 {nch}자 — {max_tag}(상한 {max_chars}자). 장을 나누거나 노트로"))
        for o in s.get("over", []):
            if o["what"] == "out":
                probs.append((1, n, f"G6 장 밖으로 넘침: {o['tag']} 「{o['text']}」"))
            elif o["what"] == "overlap":
                probs.append((1, n, f"G6 그림 안 글이 겹침: 「{o['text']}」 — 이름표·축 이름을 비켜 놓거나 그림을 넓힘"))
            elif o["what"] == "figclip":
                probs.append((1, n, f"G6 그림 틀에 걸려 잘림: {o['tag']} 「{o['text']}」 — 안쪽으로 들이거나 viewBox 를 넓힘"))
            else:
                probs.append((1, n, f"G6 글이 칸에서 잘림: {o['tag']} 「{o['text']}」"))
    tab = [n for n, s in enumerate(slides, 1) if s.get("tables")]
    if len(tab) >= 3 and len(tab) / max(1, len(slides) - 2) > TABLE_SHARE:
        probs.append((0, None, f"표 있는 장 {len(tab)}개({','.join(map(str, tab[:8]))}) — [통념] 본문 장의 {round(TABLE_SHARE * 100)}% 넘음. "
                               "구조·작동·과정·원인을 말하는 장은 표 대신 그림(단면·흐름·관계도)으로, 표는 값을 견줄 때만"))
    rest = max(1, len(slides) - 1)
    if pn and len(no_pn) / rest > 0.1:
        probs.append((1, None, f"G5 쪽 번호 없는 장 {len(no_pn)}개({','.join(map(str, no_pn[:8]))}) — [본보기] 본보기는 장의 {round(pn['share'] * 100)}% 에 같은 자리(가로 {round(pn['box'][0] * 100)}%, 세로 {round(pn['box'][1] * 100)}%) 쪽 번호"))
    if rh and len(no_rh) / rest > max(0.1, 1 - rh["share"] + 0.1):
        probs.append((1, None, f"G5 머리줄 없는 장 {len(no_rh)}개({','.join(map(str, no_rh[:8]))}) — [본보기] 본보기는 장의 {round(rh['share'] * 100)}% 에 「{rh['texts'][0]}」 같은 머리줄"))
    return probs


MIN_TOPICS = 8               # [통념] 내용 자료 없이 짤 때 표준 교과서 그 절의 하위 주제 수 하한
SCOPE_WHERE = ("수업", "읽기", "뺌")


def _flat(t):
    return re.sub(r"\s+", "", t)


def scope_check(cfg, slides):
    """G0 범위: gate.json scope 의 주제를 장 글과 대 본다 → [(코드, 장, 말)].
    scope = {"from": "자료"|"통념", "topics": [{"topic", "keys"?, "where": 수업|읽기|뺌, "why"?, "by"?: 요청|자료}]}"""
    sc = cfg.get("scope")
    if not isinstance(sc, dict) or not isinstance(sc.get("topics"), list):
        return [(1, None, "G0 범위 없음: 계획표의 다룰 범위를 gate.json 의 scope 에 — "
                          '{"from": "자료|통념", "topics": [{"topic": …, "keys": [화면에 나올 말], "where": "수업|읽기|뺌", "why": …, "by": "요청|자료"}]}')]
    tops = sc["topics"]
    probs = []
    if sc.get("from") != "자료" and len(tops) < MIN_TOPICS:
        probs.append((1, None, f"G0 범위 주제 {len(tops)}개 — [통념] 내용 자료 없이 짜면 표준 교과서 그 절이 다루는 하위 주제를 {MIN_TOPICS}개 이상 "
                               "늘어놓고 수업·읽기·뺌으로 가름(다루기 쉬운 것만 적지 않음)"))
    text = [_flat(" ".join(x["t"] for x in s["spans"])) for s in slides]
    missing = []
    for t in tops:
        name, where = t.get("topic", "?"), t.get("where")
        if where not in SCOPE_WHERE:
            probs.append((1, None, f"G0 「{name}」 where 가 「{where}」 — 수업·읽기·뺌 중 하나"))
            continue
        if where == "뺌":
            if t.get("by") not in ("요청", "자료") or not (t.get("why") or "").strip():
                probs.append((1, None, f"G0 「{name}」 를 뺀 근거가 요청·받은 자료에 없음 — by(요청|자료)와 why(그 말·쪽). "
                                       "강의계획서를 못 봤으면 「다음 주차」를 짐작하지 않고 장으로 넣음(시간 밖이면 읽기 장), 뺄지는 교수에게 물음"))
            continue
        if not t.get("keys") and t.get("slides"):
            continue  # 빌더 길: deck.json scope 의 장 번호는 빌더가 이미 대 봄
        keys = [_flat(k) for k in (t.get("keys") or [name]) if _flat(k)]
        hit = [n for n, tx in enumerate(text, 1) if any(k in tx for k in keys)]
        if not hit:
            missing.append(f"{name}({where})")
        t["found"] = hit
    if missing:
        probs.append((1, None, f"G0 넣는다고 한 주제가 장에 없음: {', '.join(missing[:8])} — 장을 더하거나(읽기 장 포함) keys 를 화면에 실제로 쓴 말로"))
    return probs


def asked_check(cfg, slides):
    """G0 요청: 요청이 정한 것(수업 꼴·대상·시간·언어·장 수 …)마다 그것이 드러난 장을 대 본다 → [(코드, 장, 말)], 알림 줄.
    asked = {"text": "요청 원문", "sets": [{"what": "요청이 정한 것", "slides": [장 번호], "keys"?: [화면에 쓴 말]}]}
    스킬의 기본 장 차례는 요청이 정하지 않은 곳에만 — 요청이 정한 것을 장 몇 개에 끼워 넣고 끝내지 않게 장 수를 보여 준다."""
    a = cfg.get("asked")
    if not isinstance(a, dict) or not str(a.get("text", "")).strip() or not isinstance(a.get("sets"), list) or not a["sets"]:
        return [(1, None, "G0 요청 없음: 요청이 정한 것을 asked 에 — "
                          '{"text": "요청 원문", "sets": [{"what": "요청이 정한 것(주제·시간·대상·수업 꼴…)", "slides": [그것이 드러난 장], "keys": [화면에 쓴 말]}]} '
                          "(요청 한 줄에서 정한 것을 다 적고, 기본 장 차례는 요청이 정하지 않은 곳에만)")], None
    n = len(slides)
    text = [_flat(" ".join(x["t"] for x in s["spans"])) for s in slides]
    probs, parts = [], []
    for it in a["sets"]:
        what = str(it.get("what", "?")).strip() or "?"
        nums = [x for x in it.get("slides") or [] if isinstance(x, int) and 1 <= x <= n]
        if not nums:
            probs.append((1, None, f"G0 요청이 정한 「{what}」 가 드러난 장이 없음 — 그 장 번호를 slides 에(없으면 장을 그 꼴로 다시 짬)"))
            continue
        keys = [_flat(k) for k in it.get("keys") or [] if _flat(k)]
        if keys and not any(k in text[x - 1] for x in nums for k in keys):
            probs.append((1, nums[0], f"G0 요청이 정한 「{what}」 — 적은 장({', '.join(map(str, nums))})에 keys 가 없음"))
        parts.append(f"{what} {len(nums)}/{n}장")
    return probs, ("[요청] " + " · ".join(parts) + " — 요청이 덱 전체의 꼴을 정했으면 장 대부분이 그 꼴이어야 해요") if parts else None


def deck_scope(deck_path):
    """빌더 길: deck.json 의 scope 를 게이트 꼴로 — slides 가 다 읽기용(after)이면 읽기, 아니면 수업, out 이면 뺌."""
    try:
        deck = json.load(open(deck_path, encoding="utf-8"))
    except Exception:
        return None
    sc, sl = deck.get("scope"), deck.get("slides", [])
    if not isinstance(sc, list):
        return None
    tops = []
    for it in sc:
        if not isinstance(it, dict):
            continue
        nums = [x for x in it.get("slides") or [] if isinstance(x, int) and 1 <= x <= len(sl)]
        if nums:
            after = all(isinstance(sl[x - 1], dict) and sl[x - 1].get("after") for x in nums)
            tops.append({"topic": it.get("topic"), "where": "읽기" if after else "수업", "slides": nums})
        else:
            tops.append({"topic": it.get("topic"), "where": "뺌", "why": it.get("out"), "by": it.get("by")})
    out = {"from": deck.get("scope_from") or ("자료" if deck.get("pages") else "통념"), "topics": tops}
    if isinstance(deck.get("asked"), dict):
        out["asked"] = deck["asked"]
    return out


def draft_sha(draft):
    return hashlib.sha256(open(draft, "rb").read()).hexdigest()


def review_problem(work, draft):
    """눈 검수 기록이 없거나 낡았거나 「아니오」가 있으면 그 까닭, 괜찮으면 None."""
    p = os.path.join(work, "review.json")
    if not os.path.exists(p):
        return "review.json 없음"
    try:
        rv = json.load(open(p, encoding="utf-8"))
    except Exception as e:
        return f"review.json 을 못 읽음: {e}"
    if rv.get("draft_sha256") != draft_sha(draft):
        return "검수한 뒤 draft 가 바뀜 — 다시 보고 review.json 을 새로"
    no = [k for k in REVIEW_ITEMS if rv.get("checks", {}).get(k) is not True]
    if no:
        return "검수에서 「예」가 아닌 것: " + " / ".join(no)
    return None


def main():
    args = sys.argv[1:]
    if len(args) < 2:
        print("쓰는 법: python3 gate.py draft.html gate.json --work work", file=sys.stderr)
        sys.exit(1)
    draft, cfg_path = args[0], args[1]
    work = args[args.index("--work") + 1] if "--work" in args else os.path.join(os.path.dirname(os.path.abspath(draft)), "work")
    os.makedirs(work, exist_ok=True)
    final_dir = os.path.join(work, "final")
    report = {"draft": os.path.abspath(draft), "draft_sha256": draft_sha(draft), "gates": {}, "pass": False}

    def finish(code):
        if code != 0 and os.path.isdir(final_dir):
            shutil.rmtree(final_dir)  # 못 넘은 회차에 지난 final 이 남아 「완료」로 오인되지 않게
        report["exit"] = code
        json.dump(report, open(os.path.join(work, "gate-report.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        sys.exit(code)

    browser = find_browser()
    if not browser:
        print("[도구 없음] 브라우저(chromium·chrome)가 없어 그려 잴 수 없어요 — 설치(예: `npx playwright install chromium` 또는 chromium 패키지)한 뒤 다시. 그리지 않은 교안은 넘기지 않아요")
        finish(3)

    try:
        cfg = json.load(open(cfg_path, encoding="utf-8"))
    except Exception as e:
        print(f"[고칠 것] gate.json 을 못 읽음: {e}")
        finish(1)
    frame = None
    if cfg.get("style"):
        sp = os.path.join(os.path.dirname(os.path.abspath(cfg_path)), cfg["style"])
        try:
            frame = json.load(open(sp, encoding="utf-8")).get("frame")
        except Exception as e:
            print(f"[고칠 것] style 파일을 못 읽음({cfg['style']}): {e}")
            finish(1)
        if not frame:
            print("[살펴볼 것] style 파일에 frame(틀)이 없음 — 본보기를 PDF 로 다시 재면 머리·꼬리·글자 크기를 대 봄. 이번엔 [통념] 기본으로")

    build = os.path.join(work, "build")
    os.makedirs(build, exist_ok=True)
    built = os.path.join(build, "slides.html")
    if draft.endswith(".json"):
        # 빌더 길: 빌더가 같은 바닥(그림·그림 속 말·교과서 대조·오기·형식·넘침)을 검사하며 찍는다 — 게이트가 직접 돌려 결과를 믿는다
        print("== G1~G4 바닥(빌더)")
        r = subprocess.run([sys.executable, os.path.join(HERE, "build_deck.py"), draft, built], capture_output=True, text=True, timeout=600)
        print(r.stdout.rstrip())
        if r.stderr.strip():
            print(r.stderr.rstrip())
        rc = r.returncode
        report["gates"]["floor"] = {"exit": rc, "path": "builder"}
        if rc in (1, 2):
            finish(1)
    else:
        print("== G1~G4 바닥")
        rc = floor_check.check(draft, cfg_path, built)
        report["gates"]["floor"] = {"exit": rc, "path": "direct"}
        if rc == 1:
            finish(1)

    print("== G5 본보기 닮음 · G6 렌더 측정" + ("" if frame else " (본보기 없음 — [통념] 기본)"))
    m = measure(built, browser)
    if m is None:
        print("[도구 없음] 브라우저가 장을 그리지 못했어요 — 브라우저를 확인하고 다시")
        finish(3)
    if "scope" not in cfg and draft.endswith(".json"):
        cfg["scope"] = deck_scope(draft)
        if isinstance(cfg["scope"], dict) and "asked" in cfg["scope"] and "asked" not in cfg:
            cfg["asked"] = cfg["scope"].pop("asked")
    ask_probs, ask_line = asked_check(cfg, m)
    if ask_line:
        print(ask_line)
    probs = ask_probs + scope_check(cfg, m) + judge(m, frame)
    report["gates"]["asked"] = cfg.get("asked")
    report["gates"]["scope"] = cfg.get("scope")
    report["gates"]["G5G6"] = [{"code": c, "slide": n, "msg": msg} for c, n, msg in probs]
    for c, n, msg in probs:
        print(f"{'[고칠 것]' if c == 1 else '[살펴볼 것]'}{f' {n}장' if n else ''} {msg}")
    if any(c == 1 for c, _, _ in probs):
        finish(1)
    if rc == 4:
        finish(4)
    if not probs:
        print(f"G5·G6 통과(장 {len(m)}개)")

    print("== G7 눈 검수")
    sheet = os.path.join(build, "sheet.jpg")
    if not os.path.exists(sheet) and os.environ.get("LECTURE_NO_SHOOT") != "1":
        r = shoot_deck.shoot(built, build)
        sheet = r[1][0] if r else None
    if sheet and not os.path.exists(sheet):
        sheet = None
    why = review_problem(work, draft)
    report["gates"]["G7"] = {"problem": why}
    if why:
        print(f"[눈 검수 필요] {why}")
        print(f"  {sheet or 'sheet.jpg(못 찍음)'} 을 열어 모든 장을 보고(가능하면 이 교안을 안 본 에이전트에게 보이고), 아래를 하나씩 「예/아니오」로:")
        for k in REVIEW_ITEMS:
            print(f"   - {k}")
        print(f"  「아니오」면 draft 를 고쳐 다시. 다 「예」면 {os.path.join(work, 'review.json')} 에")
        print(f'  {{"draft_sha256": "{draft_sha(draft)}", "checks": {{항목: true, …}}, "notes": "본 것 한 줄"}} 을 쓰고 다시 돌려요')
        finish(5)

    os.makedirs(final_dir, exist_ok=True)
    shutil.copy(built, os.path.join(final_dir, "slides.html"))
    report["pass"] = True
    print(f"[통과] {os.path.join(final_dir, 'slides.html')} — 이 파일만 넘겨요")
    finish(0)


if __name__ == "__main__":
    main()
