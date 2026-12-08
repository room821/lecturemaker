#!/usr/bin/env python3
"""넘길 교안을 만드는 유일한 문. 게이트를 못 넘은 교안은 final/ 에 있을 수 없다.

    python3 scripts/gate.py draft.html gate.json --work work     (직접 쓴 교안)
    python3 scripts/gate.py deck.json gate.json --work work      (빌더 길 — 게이트가 빌더를 돌린다)

gate.json: floor.json 과 같은 칸(pages·media·figures_out·errata) + "style": "style_profile.json"(본보기가 있을 때)
차례:
  G1~G4 바닥(floor_check): 교재 그림 다 넣기·그림 속 말·교과서 숫자 대조·교재 오기·형식
  G5 본보기 닮음: 본보기 틀(style_profile 의 frame)과 대 봄 — 쪽 번호·머리줄 자리, 가장 작은 글자, 장당 글자
  G6 렌더 측정: 브라우저로 그려 장 밖으로 넘친 것·잘린 글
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
DEFAULT_MIN = 22 / 1080      # [통념] 본보기 없을 때 가장 작은 글자 하한(높이 1080 장의 22px)
DEFAULT_MAX_CHARS = 320      # [통념] 본보기 없을 때 장당 글자 알림(막지 않음 — 잰 근거 없음)
REVIEW_ITEMS = [
    "겹치거나 잘린 글이 없다",
    "그림 속 글자와 표가 읽힌다",
    "그림과 그 옆 설명이 서로 맞다(모양이 정답인 그림을 손으로 그려 틀리지 않았다)",
    "장마다 말하려는 것이 하나다",
    "본보기가 있으면 같은 사람이 만든 장처럼 보인다(머리·꼬리·카드·색)",
]

MEASURE_JS = r"""
<script>(function(){
function hex(c){var m=c.match(/\d+(\.\d+)?/g);if(!m)return c;return '#'+m.slice(0,3).map(function(v){return ('0'+Math.round(+v).toString(16)).slice(-2)}).join('').toUpperCase();}
var out=[];document.querySelectorAll('section.slide').forEach(function(s){
 var R=s.getBoundingClientRect(),spans=[],over=[];
 var w=document.createTreeWalker(s,NodeFilter.SHOW_TEXT),nd;
 while((nd=w.nextNode())){var t=nd.nodeValue.replace(/\s+/g,' ').trim();if(!t)continue;var el=nd.parentElement;
  if(el.closest('aside.slide-notes,script,style,noscript'))continue;var cs=getComputedStyle(el);
  if(cs.display==='none'||cs.visibility==='hidden'||+cs.opacity===0)continue;
  var rg=document.createRange();rg.selectNodeContents(nd);var rs=[].slice.call(rg.getClientRects()).filter(function(r){return r.width>0&&r.height>0});
  if(!rs.length)continue;var x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;rs.forEach(function(r){x0=Math.min(x0,r.left);y0=Math.min(y0,r.top);x1=Math.max(x1,r.right);y1=Math.max(y1,r.bottom)});
  spans.push({t:t,box:[(x0-R.left)/R.width,(y0-R.top)/R.height,(x1-R.left)/R.width,(y1-R.top)/R.height],size:parseFloat(cs.fontSize)/R.height,color:hex(cs.color)});}
 [s].concat([].slice.call(s.querySelectorAll('*'))).forEach(function(el){if(el.closest('aside.slide-notes'))return;var cs=getComputedStyle(el);
  if(cs.display==='none'||cs.visibility==='hidden')return;var r=el.getBoundingClientRect();if(!r.width||!r.height)return;
  var txt=(el.innerText||'').trim(),vis=txt||el.tagName==='IMG';
  if(el!==s&&vis&&(r.left<R.left-2||r.top<R.top-2||r.right>R.right+2||r.bottom>R.bottom+2)&&!el.children.length)over.push({what:'out',tag:el.tagName,text:txt.slice(0,30)});
  if(vis&&(cs.overflowY!=='visible'||cs.overflow!=='visible')&&el.clientHeight>0&&el.scrollHeight>el.clientHeight+3)over.push({what:'clip',tag:el.tagName,text:txt.slice(0,30)});});
 out.push({w:R.width,h:R.height,spans:spans,over:over});});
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
    min_tag = f"[본보기] 본보기의 가장 작은 글자 {round(frame['type']['min'] * 1080)}px" if frame else "[통념] 22px"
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
        nch = sum(_nchars(x["t"]) for x in body)
        if nch > max_chars:
            # 글자 수 상한은 본보기를 잰 값일 때만 막는다 — [통념] 값은 잰 근거가 없어 알림만
            probs.append((1 if frame else 0, n, f"G5 장 글이 {nch}자 — {max_tag}(상한 {max_chars}자). 장을 나누거나 노트로"))
        for o in s.get("over", []):
            if o["what"] == "out":
                probs.append((1, n, f"G6 장 밖으로 넘침: {o['tag']} 「{o['text']}」"))
            else:
                probs.append((1, n, f"G6 글이 칸에서 잘림: {o['tag']} 「{o['text']}」"))
    rest = max(1, len(slides) - 1)
    if pn and len(no_pn) / rest > 0.1:
        probs.append((1, None, f"G5 쪽 번호 없는 장 {len(no_pn)}개({','.join(map(str, no_pn[:8]))}) — [본보기] 본보기는 장의 {round(pn['share'] * 100)}% 에 같은 자리(가로 {round(pn['box'][0] * 100)}%, 세로 {round(pn['box'][1] * 100)}%) 쪽 번호"))
    if rh and len(no_rh) / rest > max(0.1, 1 - rh["share"] + 0.1):
        probs.append((1, None, f"G5 머리줄 없는 장 {len(no_rh)}개({','.join(map(str, no_rh[:8]))}) — [본보기] 본보기는 장의 {round(rh['share'] * 100)}% 에 「{rh['texts'][0]}」 같은 머리줄"))
    return probs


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
    probs = judge(m, frame)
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
