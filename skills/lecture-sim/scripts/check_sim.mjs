#!/usr/bin/env node
/**
 * 시각 자료 HTML 이 형식 사양(reference/format.md)에 맞는지 본다. 외부 패키지 없음.
 * 페디가 올릴 때 하는 깨짐 확인과 같은 항목을 같은 기준으로 알려 준다(막지 않음).
 *
 * Usage:
 *   node scripts/check_sim.mjs outputs/name.html            # 글만 읽는 검사
 *   node scripts/check_sim.mjs outputs/name.html --render   # + 브라우저로 1280×800, 390×844 에서 돌려 보기(playwright 있을 때)
 *   node scripts/check_sim.mjs outputs/name.html --render --shots out/shots   # + 두 화면을 처음·조작 뒤로 찍어 저장(눈으로 보고 고칠 때)
 *     재생 단추가 있으면 시계를 30분의 1초씩 넘기며 눌러 돌리고, 움직임을 0.5초마다 motion-NN.png 로 찍는다.
 *     시간 막대(range)가 있으면 그 빠르기를 매 장면 재서 갑자기 서거나 빨라지는 곳을 알린다(SIM-SPEED-JUMP).
 * 끝 코드: 꼭 지킬 것(blocker)이 있으면 1, 아니면 0.
 */
import fs from 'node:fs';
import path from 'node:path';
import { createHash } from 'node:crypto';
import { pathToFileURL } from 'node:url';

export const ALLOWED = [
  'https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/',
  'https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/',
  'https://fonts.googleapis.com/css2?',
  'https://fonts.gstatic.com/',
  // 3D 재료(12-04): 페디 재료 부품·모형과 그 부품이 쓰는 three.js. 버전을 박은 주소만(아래 PINNED)
  'https://cdn.jsdelivr.net/npm/three@0.160.0/',
];
// 재료 꾸러미는 판이 오르므로 앞부분 대신 「숫자 버전을 박았는지」로 본다(@latest·버전 없음은 목록 밖)
const PINNED = [/^https:\/\/cdn\.jsdelivr\.net\/npm\/phedy-materials@\d+\.\d+\.\d+\//];
const allowed = (u) => ALLOWED.some((p) => u.startsWith(p)) || PINNED.some((re) => re.test(u));
const usesMaterial = (html) => /https:\/\/cdn\.jsdelivr\.net\/npm\/phedy-materials@\d+\.\d+\.\d+\//.test(html);

const NET = [[/\bfetch\s*\(/, 'fetch'], [/\bXMLHttpRequest\b/, 'XMLHttpRequest'], [/\bnew\s+WebSocket\b/, 'WebSocket'], [/\bEventSource\b/, 'EventSource'],
  [/\bsendBeacon\s*\(/, 'sendBeacon'], [/\bimport\s*\(/, '동적 import'], [/\bnavigator\.serviceWorker\b/, 'serviceWorker'], [/\bnew\s+Worker\s*\(/, 'Worker']];
const SVG_NAMES = { orientation: 'orient', strokeWidth: 'stroke-width', textAnchor: 'text-anchor', fontSize: 'font-size', fontWeight: 'font-weight', fillOpacity: 'fill-opacity',
  strokeOpacity: 'stroke-opacity', strokeDasharray: 'stroke-dasharray', strokeLinecap: 'stroke-linecap', markerEnd: 'marker-end', markerStart: 'marker-start', dominantBaseline: 'dominant-baseline' };
const EMOJI = /\p{Emoji_Presentation}|\p{Extended_Pictographic}️/u;

export function staticSimFindings(html) {
  const f = [];
  const add = (level, id, message) => f.push({ level, id, message });
  const urls = [
    ...[...html.matchAll(/\b(?:src|href|action|poster|data)\s*=\s*["']?\s*((?:https?:)?\/\/[^"'\s>]+)/gi)].map((m) => m[1]),
    ...[...html.matchAll(/@import\s+(?:url\()?["']?((?:https?:)?\/\/[^"')\s]+)/gi)].map((m) => m[1]),
    ...[...html.matchAll(/url\(\s*["']?((?:https?:)?\/\/[^"')\s]+)/gi)].map((m) => m[1]),
    ...[...html.matchAll(/\bimport\s+(?:[^"';]+\s+from\s+)?["']((?:https?:)?\/\/[^"']+)/gi)].map((m) => m[1]),
  ];
  for (const u of new Set(urls)) if (!allowed(u)) add('blocker', 'SIM-EXT', `허용 목록 밖 바깥 주소: ${u.slice(0, 100)} — 학생 화면에서 막혀요. 파일 안에 넣거나 직접 그려요.`);
  for (const [re, what] of NET) if (re.test(html)) add('blocker', 'SIM-NET', `${what} 로 바깥에 나가려 해요 — 학생 화면에서 막혀요. 값은 코드 안에.`);
  // 재료 줄: 무엇을 바탕으로 썼는지(또는 왜 못 썼는지)를 맨 위 주석에 남겨야 한다. 찾아보지 않고 지어 그리는 것을 막는다
  if (!/<!--[\s\S]*?재료\s*:/.test(html.slice(0, 20000))) add('blocker', 'SIM-MATERIAL', 'HTML 맨 위 주석에 「재료:」 줄이 없어요 — 쓴 그림과 출처(강의 자료 n쪽, 받은 그림·라이선스), 찾은 검색어, 못 찾았으면 그 까닭을 적어요.');
  // 재료 줄이 「바탕」·그림 파일을 말하는데 파일 안에 그림이 하나도 없으면, 쓰지 않은 재료를 쓴 것처럼 적은 것이다
  const matLine = (html.slice(0, 20000).match(/<!--[\s\S]*?재료\s*:([\s\S]*?)-->/) || [])[1] || '';
  if (/바탕|\.(?:webp|png|jpe?g)\b|found\d/i.test(matLine) && !/<(?:img|image)\b[^>]*(?:src|href)\s*=\s*["']data:image/i.test(html) && !/["'`]data:image\//.test(html) && !usesMaterial(html))
    add('blocker', 'SIM-MATERIAL-UNUSED', '「재료:」 줄은 그림을 바탕으로 썼다는데 파일 안에 그림이 없어요 — 그 그림을 실제로 깔거나(imageBase), 구성을 따라 다시 그렸다면 「구성을 따라 코드로 다시 그림」과 요소를 적어요.');
  // 3D 재료를 띄우기만 하고 움직이지 않으면 재료를 그대로 띄운 것이다(12-04): 같은 시간으로 뛰고·흐르게
  if (usesMaterial(html) && /model-viewer\/v[4-9]/.test(html) && !/\.heartCycle\s*\(|\.pulse\s*\(|\.flow\s*\(/.test(html))
    add('warning', 'SIM-3D-STATIC', '3D 모형을 띄우기만 하고 움직이지 않아요 — 도식과 같은 시간 t 로 pulse·highlight·flow 를 부르는 move3d(t) 를 짜서 3D 도 뛰고 흐르게 해요(reference/materials.md).');
  // 시작 파일 장치: SVG 글자를 쓰는데 fitLabels 가 없으면 폰에서 이름표가 겹치기 쉽다
  if (/createElementNS\([^)]*\)|<svg\b/i.test(html) && /['"]text['"]|<text\b/.test(html) && !/fitLabels/.test(html) && !/THREE|WebGL|getContext\(\s*['"]webgl/i.test(html))
    add('warning', 'SIM-STARTER', 'reference/starter.html 의 label()·fitLabels 없이 SVG 글자를 그렸어요 — 폰에서 이름표끼리 겹치기 쉬워요. 시작 파일에서 출발해요.');
  // 파일 밖 그림: 상대 주소로 남은 그림은 페디에 한 파일로 올리면 깨진다(속성이든 스크립트 문자열이든)
  const localImgs = new Set([...html.matchAll(/["'`]((?!data:|https?:|\/\/)[\w./-]+\.(?:png|jpe?g|webp|gif))["'`]/gi)].map((m) => m[1]));
  if (localImgs.size) add('blocker', 'SIM-LOCAL-ASSET', `그림이 파일 밖에 있어요(${[...localImgs].slice(0, 3).join(', ')}) — python3 tools/inline_assets.py 결과.html 을 돌려 파일 안에 넣어요.`);
  // 넣어 둔 그림을 숨겨 두고 따로 그린 경우: 재료를 「참고」로만 숨기면 재료를 쓴 것이 아니다
  for (const m of html.matchAll(/<(?:img|image)\b[^>]*\b(?:class|id)="([^"]+)"[^>]*(?:src|href)="data:image/gi)) {
    for (const name of m[1].split(/\s+/)) {
      const re = new RegExp(`[.#]${name.replace(/[-]/g, '\\-')}\\s*\\{[^}]*(?:display\\s*:\\s*none|visibility\\s*:\\s*hidden|opacity\\s*:\\s*0(?![.\\d]))`, 'i');
      if (re.test(html)) add('blocker', 'SIM-HIDDEN-ASSET', `넣어 둔 그림(${name})을 숨겨 놓았어요 — 재료는 무대의 바탕으로 보여야 해요. 숨긴 채 따로 그리지 말고 그 그림 위에 겹쳐요.`);
    }
  }
  // 파일 안 스크립트 문법: 하나라도 틀리면 학생 화면이 통째로 빈다. 브라우저 없이도 잡는다
  for (const m of html.matchAll(/<script(?![^>]*\bsrc=)(?![^>]*type=["'](?:module|application\/json|text\/template)["'])[^>]*>([\s\S]*?)<\/script>/gi)) {
    try { new Function(m[1]); }
    catch (e) {
      const before = html.slice(0, m.index).split('\n').length;
      add('blocker', 'SIM-SYNTAX', `스크립트 문법 오류(${before}번째 줄의 <script>): ${e.message} — 이대로면 화면이 그려지지 않아요.`);
    }
  }
  for (const tag of html.match(/<(?:svg|marker|path|line|polyline|polygon|rect|circle|ellipse|text|tspan|g)\b[^>]*>/g) ?? []) {
    for (const m of tag.matchAll(/\s([A-Za-z_]+)\s*=/g)) if (Object.hasOwn(SVG_NAMES, m[1])) add('warning', 'SIM-SVG', `SVG 속성 「${m[1]}」은 없는 이름 — 「${SVG_NAMES[m[1]]}」.`);
  }
  for (const m of html.matchAll(/setAttribute(?:NS)?\(\s*(?:null\s*,\s*)?["'`]([A-Za-z_-]+)["'`]/g)) if (Object.hasOwn(SVG_NAMES, m[1])) add('warning', 'SIM-SVG', `SVG 속성 「${m[1]}」은 없는 이름 — 「${SVG_NAMES[m[1]]}」.`);
  if (/\b(?:alert|confirm|prompt)\s*\(/.test(html)) add('warning', 'SIM-BOX', 'alert/confirm/prompt 는 학생 화면 틀에서 안 떠요 — 화면 안 글로.');
  if (/\bwindow\.open\s*\(/.test(html)) add('warning', 'SIM-BOX', 'window.open 은 학생 화면 틀에서 안 열려요.');
  const visible = html.replace(/<script[\s\S]*?<\/script>/gi, ' ').replace(/<style[\s\S]*?<\/style>/gi, ' ').replace(/<[^>]+>/g, ' ');
  const emo = EMOJI.exec(visible)?.[0];
  if (emo) add('warning', 'TXT-3', `이모지 「${emo}」 — 글이나 도형으로.`);
  if (/linear-gradient|radial-gradient/.test(html)) add('warning', 'AI-2', '그라데이션이 있어요 — 데이터를 나타내는 것이 아니면 빼요.');
  if (/shadowBlur\s*=\s*(?:[2-9]\d|1\d)/.test(html)) add('warning', 'AI-2', '캔버스 빛 번짐(shadowBlur)이 커요 — 네온 효과는 빼요.');
  // 문구: 화면에 보이는 글과 스크립트 안 한글 글자열
  const jsText = [...html.matchAll(/<script[\s\S]*?<\/script>/gi)].flatMap((m) => [...m[0].matchAll(/(['"`])((?:(?!\1)[^\\\n]|\\.)*[가-힣](?:(?!\1)[^\\\n]|\\.)*)\1/g)].map((x) => x[2]));
  for (const w of wordingFindings([visible, ...jsText].join('\n'))) add('warning', w.id, w.message);
  return f;
}

// AI 티 나는 말투. 걸리면 해요체 한 문장이나 명사구로 다시 쓴다.
export function wordingFindings(text) {
  text = text.replace(/[^\n.]*(licensed under|Creative Commons|CC BY|CC0)[^\n]*/gi, ' '); // 라이선스 표기는 원문 그대로 둔다
  const out = [], seen = new Set();
  const hit = (id, re, msg) => { const m = text.match(re); if (m && !seen.has(id + m[0])) { seen.add(id + m[0]); out.push({ id, message: `「${m[0].trim().slice(0, 40)}」 — ${msg}` }); } };
  hit('TXT-DOT', /[^\s·]{1,12}\s+[·・∙]\s+[^\s·]{1,20}/, '「 · 」로 낱말을 늘어놓았어요. 한 문장으로 쓰거나 줄을 나눠요.');
  hit('TXT-ARROW', /\S+\s*→\s*\S+/, '「→」 화살표 안내예요. 「~하면 ~해요」처럼 문장으로.');
  hit('TXT-ONOFF', /(켜짐|꺼짐)/, '켜짐/꺼짐 글자 대신 스위치 모양으로 상태를 보여요.');
  hit('TXT-HYPE', /(완벽|한눈에|모든 것|쉽게 이해|놀라운|핵심 정리|마스터)/, '과장 문구예요. 다루는 것 이름 그대로.');
  hit('TXT-MD', /(\*\*[^*]+\*\*|^#{1,3}\s)/m, '마크다운 기호가 화면에 보여요.');
  hit('TXT-EN', /(?<![A-Za-z])[a-z]{3,}(?:\s[a-z]{2,}){1,4}(?![A-Za-z])/, '영어 이름이 소문자예요. 학술 이름은 대문자로 시작(Left atrium).');
  hit('TXT-FORMAL', /[가-힣]+(니다|니까)[.?\s]/, '「~합니다」체예요. 설명은 해요체 한 문장으로.');
  return out;
}

// 찍은 화면을 실제로 보고 적었는지. 파일이 바뀌면 다시 보고 적어야 넘어간다.
export const LOOK_QUESTIONS = [
  '글을 손으로 가리고 그림만 보면 무엇이 보이나요? 모양, 선의 방향, 색, 크기를 보이는 그대로 적어요(해석 말고 묘사)',
  '그 그림이 1절 「원리」를 보여 주나요? 학생이 글 없이 그림만 보고 원리를 짐작할 수 있나요?',
  '학생이 그림에서 찾아야 할 답을 제목·설명·수치 칸에 미리 적어 둔 곳이 있나요? 있으면 어디인가요?',
  '겹치거나 잘린 글·그림, 떠 있는 것, 빈 곳이 있나요? 넓은 화면과 폰 각각',
  '폰 화면에서 그림이 너무 작아지거나 조작부에 가려지나요?',
  '재생 장면(motion-NN.png)을 순서대로 넘겨 보면 막히는 순간이 충분히 오래 보이나요? 갑자기 서거나 빨라지는 곳, 도식과 3D가 어긋나는 곳, 너무 빨라 못 보는 순간이 있나요? 재생이 없으면 「재생 없음」과 까닭',
];
export function lookGate(shotsDir, html) {
  const hash = createHash('sha256').update(html).digest('hex').slice(0, 12);
  const p = path.join(shotsDir, 'look.md');
  const template = () => [`# 찍은 화면 보고 적기`, `파일: ${hash}`, '',
    `이 폴더의 png(처음·조작 뒤 네 장, 재생 장면 motion-NN)를 이미지 보는 도구로 하나씩 열고(파일 이름만 보고 적지 않음) 아래에 답을 적어요. 「아니요」나 고칠 곳이 나오면 고치고 다시 찍어요.`, '',
    ...LOOK_QUESTIONS.flatMap((q, i) => [`## ${i + 1}. ${q}`, '', '답:', ''])].join('\n');
  if (!fs.existsSync(p)) { fs.writeFileSync(p, template()); return { level: 'blocker', id: 'SIM-LOOK', message: `${p} 를 만들었어요. 찍은 화면을 열어 보고 질문 ${LOOK_QUESTIONS.length}개에 답을 적은 뒤 다시 돌려요.` }; }
  const body = fs.readFileSync(p, 'utf8');
  if (!body.includes(`파일: ${hash}`)) { fs.writeFileSync(p, template()); return { level: 'blocker', id: 'SIM-LOOK', message: `파일이 바뀌어서 ${p} 를 새로 만들었어요. 새로 찍은 화면을 열어 보고 다시 적어요.` }; }
  const answers = body.split(/^## /m).slice(1).map((s) => (s.split(/^답:/m)[1] || '').trim());
  const empty = answers.filter((a) => a.length < 15).length;
  if (answers.length < LOOK_QUESTIONS.length || empty) return { level: 'blocker', id: 'SIM-LOOK', message: `${p} 에 비었거나 너무 짧은 답이 ${empty || LOOK_QUESTIONS.length}개예요. 화면을 열어 보고 보이는 그대로 적어요.` };
  return null;
}

/**
 * 페디 학생 화면처럼 돌려 본다: 허용 목록 밖 요청 막기, 저장소 접근은 오류(다른 출처 틀), 1280×800 과 390×844.
 */
async function renderFindings(file, shotsDir) {
  let chromium;
  try { ({ chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright')); }
  catch { return { skipped: 'playwright 가 없어 돌려 보기는 건너뜀(글 검사만 함)' }; }
  let browser;
  try { browser = await chromium.launch({ headless: true }); }
  catch { return { skipped: '브라우저 실행 파일이 없어 돌려 보기는 건너뜀(글 검사만 함)' }; }
  const findings = [];
  try {
    for (const vp of [{ width: 1280, height: 800, name: '1280×800' }, { width: 390, height: 844, name: '폰 390' }]) {
      const page = await browser.newPage({ viewport: { width: vp.width, height: vp.height } });
      const errors = [], consoleErrors = [], blocked = [];
      page.on('pageerror', (e) => errors.push(e.message));
      page.on('console', (m) => { if (m.type() === 'error') consoleErrors.push(m.text()); });
      await page.route('**/*', (route) => {
        const u = route.request().url();
        if (u.startsWith('file:') || u.startsWith('data:') || u.startsWith('blob:') || allowed(u)) return route.continue();
        blocked.push(u); return route.abort();
      });
      await page.addInitScript(() => {
        const deny = () => { throw new DOMException('sandboxed', 'SecurityError'); };
        Object.defineProperty(window, 'localStorage', { get: deny });
        Object.defineProperty(window, 'sessionStorage', { get: deny });
      });
      await page.goto(pathToFileURL(file).href, { waitUntil: 'load', timeout: 30000 });
      await page.waitForTimeout(800);
      const first = await page.evaluate(() => {
        const vis = (el) => { const r = el.getBoundingClientRect(), cs = getComputedStyle(el); return r.width > 0 && r.height > 0 && cs.display !== 'none' && cs.visibility !== 'hidden'; };
        return { controls: [...document.querySelectorAll('button, input, select, textarea')].filter(vis).length, text: document.body.innerText };
      });
      if (first.controls > 6) findings.push({ level: 'warning', id: 'SIM-MANY', message: `[${vp.name}] 처음 화면에 조작 요소가 ${first.controls}개예요. 개념의 원인 하나만 앞에 두고 나머지는 숨기거나 빼요.` });
      for (const w of wordingFindings(first.text)) findings.push({ level: 'warning', id: w.id, message: `[${vp.name}] ${w.message}` });
      if (shotsDir) { fs.mkdirSync(shotsDir, { recursive: true }); await page.screenshot({ path: `${shotsDir}/${vp.width}-1-first.png`, fullPage: true }); }
      // 조작 하나씩 움직여 본다(range 는 끝값, select 는 다음 값, checkbox 는 뒤집기).
      await page.evaluate(() => {
        document.querySelectorAll('input[type=range]').forEach((el) => { el.value = el.max || '100'; el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); });
        document.querySelectorAll('select').forEach((el) => { if (el.options.length > 1) { el.selectedIndex = (el.selectedIndex + 1) % el.options.length; el.dispatchEvent(new Event('change', { bubbles: true })); } });
        document.querySelectorAll('input[type=checkbox]').forEach((el) => el.click());
      });
      await page.waitForTimeout(500);
      if (shotsDir) await page.screenshot({ path: `${shotsDir}/${vp.width}-2-after.png`, fullPage: true });
      const lay = await page.evaluate(() => {
        const W = window.innerWidth;
        const overflowX = document.documentElement.scrollWidth > W + 1;
        const cut = [];
        document.querySelectorAll('input, select, button, textarea').forEach((el) => {
          const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
          if (!r.width || cs.display === 'none' || cs.visibility === 'hidden') return;
          if (r.right > W + 1 || r.left < -1) cut.push(el.getAttribute('aria-label') || el.textContent?.trim() || el.id || el.tagName.toLowerCase());
        });
        const small = [];
        const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
        while (walker.nextNode()) {
          const el = walker.currentNode.parentElement; const t = walker.currentNode.textContent.trim();
          if (!t || !el) continue;
          const cs = getComputedStyle(el); if (cs.display === 'none' || cs.visibility === 'hidden' || !el.getClientRects().length) continue;
          if (parseFloat(cs.fontSize) < 10) small.push(t.slice(0, 20));
        }
        // SVG 글자는 viewBox 가 줄면 같이 작아진다: 그려진 높이로 잰다(글자 높이 ≈ 글꼴 크기 × 0.7)
        document.querySelectorAll('svg text').forEach((t) => { const h = t.getBoundingClientRect().height; if (h > 0 && h < 10 * 0.95 && t.textContent.trim()) small.push(`SVG ${t.textContent.trim().slice(0, 16)}`); });
        // 그려졌는지: 무대 안 캔버스·SVG 크기
        const drawn = [...document.querySelectorAll('canvas, svg')].some((el) => { const r = el.getBoundingClientRect(); return r.width > 50 && r.height > 50; });
        // 바탕색: html·body 모두 투명이면 어두운 화면(페디 다크, 브라우저 다크)에서 짙은 글이 안 보인다
        const clear = (el) => { const c = getComputedStyle(el).backgroundColor; return c === 'transparent' || /rgba\(.*,\s*0\)$/.test(c); };
        const noBg = clear(document.documentElement) && clear(document.body);
        return { overflowX, cut: [...new Set(cut)].slice(0, 5), small: small.slice(0, 5), drawn, noBg };
      });
      for (const e of errors.slice(0, 3)) findings.push({ level: 'blocker', id: 'SIM-RUN', message: `[${vp.name}] 실행 오류: ${e.slice(0, 160)}` });
      for (const e of consoleErrors.slice(0, 3)) findings.push({ level: 'warning', id: 'SIM-RUN', message: `[${vp.name}] 콘솔 오류: ${e.slice(0, 160)}` });
      for (const u of [...new Set(blocked)].slice(0, 3)) findings.push({ level: 'blocker', id: 'SIM-NET', message: `[${vp.name}] 막힌 요청: ${u.slice(0, 100)}` });
      if (lay.overflowX) findings.push({ level: 'warning', id: 'SIM-LAY', message: `[${vp.name}] 화면이 가로로 넘쳐요(학생이 옆으로 밀어야 보여요).` });
      for (const c of lay.cut) findings.push({ level: 'warning', id: 'SIM-LAY', message: `[${vp.name}] 조작 요소 「${c}」이 화면 밖으로 잘려요.` });
      if (vp.width < 500 && lay.small.length) findings.push({ level: 'warning', id: 'SIM-LAY', message: `[${vp.name}] 10px 보다 작은 글 ${lay.small.length}곳: ${lay.small.map((t) => `「${t}」`).join(' ')}` });
      if (vp.width > 500 && lay.noBg) findings.push({ level: 'warning', id: 'SIM-BG', message: '페이지 바탕색이 없어요(html·body 투명). 어두운 화면에서 글이 안 보여요. body 에 바탕색을 줘요.' });
      if (!lay.drawn) findings.push({ level: 'warning', id: 'SIM-BLANK', message: `[${vp.name}] 50px 넘는 캔버스·SVG 가 없어요 — 무대가 그려지는지 봐요.` });
      await page.close();
    }
    return { findings };
  } finally {
    await browser.close();
  }
}

// 재생을 눌러 움직임을 본다: 시계(performance.now·requestAnimationFrame)를 직접 넘겨 느린 컴퓨터에서도 고르게 찍는다
async function motionFindings(file, shotsDir, { seconds = 8, fps = 30, every = 0.5 } = {}) {
  let chromium;
  try { ({ chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright')); } catch { return { skipped: true }; }
  const browser = await chromium.launch({ headless: true, args: ['--enable-unsafe-swiftshader', '--use-gl=angle', '--use-angle=swiftshader', '--ignore-gpu-blocklist'] });
  const findings = [];
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
    await page.route('**/*', (route) => { const u = route.request().url(); return (u.startsWith('file:') || u.startsWith('data:') || u.startsWith('blob:') || allowed(u)) ? route.continue() : route.abort(); });
    await page.addInitScript(() => {
      const realNow = performance.now.bind(performance), realRaf = window.requestAnimationFrame.bind(window);
      let manual = false, t = 0, q = [];
      performance.now = () => (manual ? t : realNow());
      window.requestAnimationFrame = (cb) => { if (manual) { q.push(cb); return q.length; } return realRaf(cb); };
      window.__motionStart = () => { manual = true; t = realNow(); };
      window.__motionTick = (ms) => { t += ms; const cbs = q; q = []; cbs.forEach((cb) => { try { cb(t); } catch (e) { console.error(e); } }); };
    });
    await page.goto(pathToFileURL(file).href, { waitUntil: 'load', timeout: 30000 });
    await page.waitForTimeout(6000);   // 3D 모형처럼 늦게 오는 것을 기다림
    const found = await page.evaluate(() => {
      const b = [...document.querySelectorAll('button')].find((x) => /재생|play|▶|시작/i.test(x.textContent || x.getAttribute('aria-label') || ''));
      if (!b) return false;
      window.__motionStart(); window.__motionTick(16); b.click(); return true;
    });
    if (!found) return { findings, note: '재생 단추가 없어 움직임은 찍지 않음' };
    const readT = () => page.evaluate(() => { const r = document.querySelector('input[type=range]'); return r ? (Number(r.value) - Number(r.min || 0)) / ((Number(r.max || 100) - Number(r.min || 0)) || 1) : null; });
    const speeds = [];
    let prev = await readT();
    const n = Math.round(seconds * fps), shotEvery = Math.max(1, Math.round(every * fps));
    for (let i = 1; i <= n; i++) {
      await page.evaluate((ms) => window.__motionTick(ms), 1000 / fps);
      const cur = await readT();
      if (cur != null && prev != null) { let d = cur - prev; if (d < -0.5) d += 1; speeds.push(d); }
      prev = cur;
      if (shotsDir && i % shotEvery === 0) await page.screenshot({ path: `${shotsDir}/motion-${String(i / shotEvery).padStart(2, '0')}.png` });
    }
    // 한 장면 사이에 빠르기가 3배 넘게 바뀌면 툭 끊겨 보인다(서서히 바꾸면 장면마다 조금씩)
    let jumps = 0;
    for (let i = 1; i < speeds.length; i++) {
      const a = speeds[i - 1], b = speeds[i];
      if (a > 1e-4 && b > 1e-4 && Math.max(a, b) / Math.min(a, b) > 3) jumps++;
    }
    if (jumps) findings.push({ level: 'warning', id: 'SIM-SPEED-JUMP', message: `재생 중 빠르기가 한 장면 사이에 3배 넘게 바뀌는 곳이 ${jumps}번 있어요. 느린 구간은 앞뒤로 서서히 바꿔요(빠르기를 코사인으로 1 → 0.25 → 1).` });
    const still = speeds.length > 10 && speeds.every((d) => Math.abs(d) < 1e-6);
    if (still) findings.push({ level: 'warning', id: 'SIM-SPEED-JUMP', message: '재생을 눌렀는데 시간 막대가 움직이지 않아요.' });
    return { findings, frames: Math.floor(n / shotEvery) };
  } finally { await browser.close(); }
}

async function main() {
  const file = process.argv[2];
  if (!file) { console.error('Usage: node scripts/check_sim.mjs <sim.html> [--render] [--shots <폴더>]'); process.exit(2); }
  const si = process.argv.indexOf('--shots'), shotsDir = si > 0 ? process.argv[si + 1] : null;
  const html = fs.readFileSync(file, 'utf8');
  const findings = staticSimFindings(html);
  if (process.argv.includes('--render')) {
    const r = await renderFindings(file, shotsDir);
    if (shotsDir && !r.skipped) console.log(`화면을 찍어 ${shotsDir} 에 두었어요(1280·390, 처음·조작 뒤). 열어 보고 학생 눈으로 고쳐요.`);
    if (r.skipped) console.log(r.skipped); else findings.push(...r.findings);
    if (!r.skipped) {
      const m = await motionFindings(file, shotsDir);
      if (m.note) console.log(m.note); else if (m.frames && shotsDir) console.log(`재생해서 0.5초마다 ${m.frames}장을 ${shotsDir}/motion-NN.png 로 찍었어요. 순서대로 열어 움직임을 봐요.`);
      if (m.findings) findings.push(...m.findings);
    }
    if (shotsDir && !r.skipped) { const g = lookGate(shotsDir, html); if (g) findings.push(g); }
  }
  // 같은 문구 지적은 한 번만(글 검사와 두 화면에서 겹침)
  const uniq = new Set();
  for (let i = findings.length - 1; i >= 0; i--) {
    const x = findings[i]; if (!x.id.startsWith('TXT-')) continue;
    const key = x.id + x.message.replace(/^\[[^\]]+\]\s*/, '');
    if (uniq.has(key)) findings.splice(i, 1); else uniq.add(key);
  }
  const blockers = findings.filter((x) => x.level === 'blocker');
  console.log(`꼭 고칠 것 ${blockers.length}, 살펴볼 것 ${findings.length - blockers.length}`);
  for (const x of findings) console.log(`${x.level === 'blocker' ? '[꼭]' : '[경고]'} ${x.id}: ${x.message}`);
  process.exit(blockers.length ? 1 : 0);
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) main();
