#!/usr/bin/env node
/**
 * 교안 HTML 이 형식 사양(reference/format.md)에 맞는지 본다. 외부 패키지 없음.
 * 페디가 올릴 때 하는 깨짐 확인과 같은 항목을 같은 기준으로 알려 준다(막지 않음).
 *
 * Usage:
 *   node scripts/check_deck.mjs slides.html            # 글만 읽는 검사
 *   node scripts/check_deck.mjs slides.html --render   # + 브라우저로 재기(playwright 가 있을 때만)
 * 끝 코드: 꼭 지킬 것(blocker)이 있으면 1, 아니면 0.
 */
import fs from 'node:fs';
import { pathToFileURL } from 'node:url';

export const ALLOWED = [
  'https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/',
  'https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/',
  'https://fonts.googleapis.com/css2?',
  'https://fonts.gstatic.com/',
];
export const allowed = (url) => ALLOWED.some((p) => url.startsWith(p));

const EMOJI = /\p{Emoji_Presentation}|\p{Extended_Pictographic}️/u;
const MARKDOWN = /\*\*[^*\n]+\*\*|(?:^|\n)\s*#{1,6}\s|`{3}|(?:^|\n)\s*\[[^\]\n]+\]\([^)\n]+\)/;
const LEFTOVER = /\((?:이하|위|아래)?\s*(?:기존|원래|이전)\s*내용[^)]*\)|이하\s*(?:기존\s*내용|생략|동일|중략)|\((?:중략|생략|하략)\)|(?:\.{2,}|…)\s*(?:중략|생략|하략)|(?:중략|생략|하략)\s*(?:\.{2,}|…)|\bTODO\b|\bTBD\b|\bFIXME\b|\[(?:여기에|여기|TODO)[^\]]*\]/;
// 페디가 장 안 SVG 에서 남기는 것(phedy lesson-v2 html.ts SLIDE_TAGS·SVG_DRAWING). 나머지는 조용히 지워져 그림이 깨진다
const SVG_TAGS = ['svg', 'path', 'rect', 'circle', 'ellipse', 'line', 'polyline', 'polygon', 'g', 'text'];
const SVG_ATTRS = ['viewbox', 'preserveaspectratio', 'd', 'cx', 'cy', 'r', 'rx', 'ry', 'x', 'y', 'x1', 'y1', 'x2', 'y2', 'width', 'height', 'points', 'transform',
  'fill', 'fill-opacity', 'fill-rule', 'stroke', 'stroke-width', 'stroke-opacity', 'stroke-linecap', 'stroke-linejoin', 'stroke-dasharray', 'opacity',
  'text-anchor', 'dominant-baseline', 'font-size', 'font-weight', 'font-family', 'id', 'class', 'style', 'aria-label', 'title', 'role', 'xmlns', 'data-tex'];
const UNSAFE_TAGS = ['script', 'iframe', 'object', 'embed', 'link', 'form', 'input', 'button', 'video', 'audio', 'meta', 'base'];
const NET = [/\bfetch\s*\(/, /\bXMLHttpRequest\b/, /\bnew\s+WebSocket\b/, /\bEventSource\b/, /\bsendBeacon\s*\(/, /\bimport\s*\(/, /\bnavigator\.serviceWorker\b/, /\bnew\s+Worker\s*\(/];

const text = (html) => html
  .replace(/<aside class="slide-notes"[\s\S]*?<\/aside>/g, ' ')
  .replace(/<style[\s\S]*?<\/style>/g, ' ')
  .replace(/<[^>]+>/g, ' ')
  .replace(/&nbsp;/g, ' ').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&')
  .replace(/[ \t]+/g, ' ');

/** 최상위 section.slide 를 순서대로(안에 든 section 은 같이 셈). */
export function splitSlides(html) {
  const out = [];
  const open = /<section\b[^>]*>/gi;
  let m;
  while ((m = open.exec(html))) {
    if (!/\bclass\s*=\s*["'](?:[^"']*\s)?slide(?:\s[^"']*)?["']/i.test(m[0])) continue;
    let depth = 1;
    const tag = /<\/?section\b[^>]*>/gi;
    tag.lastIndex = open.lastIndex;
    let t;
    while (depth && (t = tag.exec(html))) depth += t[0][1] === '/' ? -1 : 1;
    const end = t ? tag.lastIndex : html.length;
    out.push({ open: m[0], html: html.slice(m.index, end) });
    open.lastIndex = end;
  }
  return out;
}

export function staticDeckFindings(html) {
  const f = [];
  const add = (level, id, slide, message) => f.push({ level, id, slide, message });
  const slides = splitSlides(html);
  if (!slides.length) add('blocker', 'DECK-1', null, 'section class="slide" 가 없어요. 장마다 <section class="slide" style="width:1920px;height:1080px"> 로 감싸요.');

  // 바깥 주소(문서 전체)
  const urls = [
    ...[...html.matchAll(/\b(?:src|href|action|poster|data)\s*=\s*["']\s*((?:https?:)?\/\/[^"'\s>]+)/gi)].map((m) => m[1]),
    ...[...html.matchAll(/@import\s+(?:url\()?["']?((?:https?:)?\/\/[^"')\s]+)/gi)].map((m) => m[1]),
    ...[...html.matchAll(/url\(\s*["']?((?:https?:)?\/\/[^"')\s]+)/gi)].map((m) => m[1]),
  ];
  for (const u of new Set(urls)) if (!allowed(u)) add('blocker', 'EXT-1', null, `허용 목록 밖 바깥 주소: ${u.slice(0, 100)} — 학생 화면에서 막혀요.`);
  for (const re of NET) if (re.test(html)) add('blocker', 'NET-1', null, `바깥 데이터 요청 코드(${re.source}) — 학생 화면에서 막혀요.`);

  // 스크립트 없이 장이 숨는 CSS
  const css = [...html.matchAll(/<style[^>]*>([\s\S]*?)<\/style>/gi)].map((m) => m[1]).join('\n');
  for (const rule of css.matchAll(/([^{}]+)\{([^}]*)\}/g)) {
    const sel = rule[1].trim();
    if (/display\s*:\s*none/.test(rule[2]) && sel.split(',').some((s) => /(^|\s)\.slide\s*$/.test(s.trim()) && !/deck-js|\.is-|\[data-/.test(s))) {
      add('blocker', 'DECK-3', null, `스크립트 없이 장이 숨어요: 「${sel}」 { display:none }. 숨김은 스크립트가 붙이는 표시 아래에서만(html.deck-js .slide).`);
    }
  }
  if (/position\s*:\s*fixed|@import|expression\(/.test(css)) add('warning', 'SEC-1', null, '<style> 에 position:fixed·@import 가 있어요 — 페디가 그 스타일을 지워요. 넘기기 단추도 absolute 로.');

  slides.forEach((s, i) => {
    const n = i + 1;
    const style = /\bstyle\s*=\s*"([^"]*)"/i.exec(s.open)?.[1] ?? '';
    const w = /width\s*:\s*([\d.]+)px/.exec(style)?.[1], h = /height\s*:\s*([\d.]+)px/.exec(style)?.[1];
    if (w !== '1920' || h !== '1080') add('blocker', 'DECK-2', n, `장 크기를 inline style 로 width:1920px;height:1080px 로 적어요(지금 ${w ?? '없음'}×${h ?? '없음'}).`);
    if (/<section\b/i.test(s.html.slice(s.open.length))) add('blocker', 'DECK-1', n, '장 안에 section 이 또 있어요. 장은 한 겹으로.');
    const body = s.html.replace(/<aside class="slide-notes"[\s\S]*?<\/aside>/g, '');
    const bad = UNSAFE_TAGS.filter((t) => new RegExp(`<${t}\\b`, 'i').test(body));
    if (bad.length) add('warning', 'SEC-1', n, `장 안에 ${bad.map((b) => `<${b}>`).join(', ')} — 페디가 지워요.${bad.includes('iframe') ? ' 시각 자료는 figure[data-sim] 과 시각 자료 활동으로.' : ''}`);
    if (/\son[a-z]+\s*=/i.test(body)) add('warning', 'SEC-1', n, 'on… 이벤트 속성 — 페디가 지워요.');
    for (const m of body.matchAll(/<img\b[^>]*\bsrc\s*=\s*["']([^"']*)["']/gi)) {
      if (!/^data:/.test(m[1])) add('blocker', 'ASSET-1', n, `그림이 파일 안에 없어요: ${m[1].slice(0, 60)} — data: 주소로 넣어요.`);
    }
    for (const m of body.matchAll(/data-tex="[^"]*"[^>]*>([^<]+)</g)) if (m[1].trim()) add('warning', 'TEX-2', n, 'data-tex 요소 속에 글이 있어요. 속은 비워 둬요(페디가 수식을 그림).');
    if (/data-tex="[^"]*\\ce\{/.test(body)) add('blocker', 'TEX-4', n, '\\ce{…}(mhchem)는 페디에서 그려지지 않아요 — \\mathrm{H_2O} 와 \\rightarrow 로.');
    for (const m of body.matchAll(/data-tex="([^"]*)"/g)) {
      // 제어 문자(\f·\t·\b 등)가 있으면 코드로 HTML 을 만들며 역슬래시가 글자로 바뀐 것(\frac → 폼피드+rac). 페디가 그리지 못한다
      { // 역슬래시 없는 낱말: 수식에서 세 글자 넘는 라틴 낱말은 명령(\div, \frac)이거나 글(\text{})이어야 한다. 아니면 낱자 기울임으로 그려진다
        const t = m[1].replace(/&amp;/g, '&').replace(/\\(?:text\w*|math\w+|operatorname|mbox|textrm)\s*\{[^{}]*\}/g, '').replace(/\\(?:begin|end)\s*\{[^{}]*\}/g, '').replace(/\\[A-Za-z]+/g, '');
        const w = t.match(/(?<![A-Za-z])[A-Za-z]{3,}(?![A-Za-z])/);
        if (w) { add('blocker', 'TEX-6', n, `수식 속 「${w[0]}」가 낱자 기울임(${w[0].split('').join('·')})으로 그려져요 — 명령이면 역슬래시(\\${w[0]}), 말이면 \\text{${w[0]}} 로. 「${m[1].slice(0, 30)}」`); break; }
      }
      if (/[\x00-\x1F]/.test(m[1])) { add('blocker', 'TEX-5', n, `수식이 깨졌어요 「${m[1].replace(/[\x00-\x1F]/g, '?').slice(0, 30)}」 — 역슬래시가 제어 문자로 바뀌었어요. 코드로 HTML 을 만들면 raw 문자열(r"…")이나 \\\\ 로 써요.`); break; }
      if (/[\uAC00-\uD7A3]/.test(m[1])) { add('warning', 'TEX-3', n, `수식 안 한글 「${m[1].slice(0, 30)}」 — 수식 글꼴(명조)로 그려져요. 한글은 수식 밖 글로.`); break; }
    }
    for (const svg of body.match(/<svg\b[\s\S]*?<\/svg>/gi) || []) {
      const badTags = [...new Set([...svg.matchAll(/<([a-zA-Z][\w:-]*)\b/g)].map((m) => m[1]).filter((t) => !SVG_TAGS.includes(t.toLowerCase()) && !/^(title|desc)$/i.test(t)))];  // title·desc 는 지워져도 안 보이는 것
      const badAttrs = [...new Set([...svg.matchAll(/\s([a-zA-Z][\w:-]*)\s*=\s*["']/g)].map((m) => m[1]).filter((a) => !SVG_ATTRS.includes(a.toLowerCase()) && !/^aria-/i.test(a)))];
      if (badTags.length || badAttrs.length) { add('blocker', 'FIG-1', n, `페디가 지우는 SVG 요소: ${[...badTags.map((t) => `<${t}>`), ...badAttrs].slice(0, 6).join(', ')} — 화살촉은 polygon 으로, 글은 <text> 하나에 한 줄로, 그라데이션·defs·use 없이.`); break; }
    }
    for (const svg of body.match(/<svg\b[\s\S]*?<\/svg>/gi) || []) {  // 그림이 viewBox 틀 밖으로 나가면 잘린다(브라우저 없이 좌표로)
      const vb = /viewBox="\s*([-\d.]+)[\s,]+([-\d.]+)[\s,]+([\d.]+)[\s,]+([\d.]+)\s*"/.exec(svg);
      if (!vb || /transform=/.test(svg)) continue;
      const [x0, y0, w, h] = vb.slice(1).map(Number); const out = [];
      const chk = (v, lo, hi, what) => { if (v < lo - 2 || v > hi + 2) out.push(`${what} ${Math.round(v)}`); };
      for (const m of svg.matchAll(/<(line|rect|circle|ellipse|text)\b([^>]*)>([^<]*)/g)) {
        const at = (k) => { const r = new RegExp(`\\s${k}="([-\\d.]+)"`).exec(m[2]); return r ? Number(r[1]) : null; };
        for (const k of ['x', 'x1', 'x2', 'cx']) { const v = at(k); if (v !== null) chk(v, x0, x0 + w, `${k}=`); }
        for (const k of ['y', 'y1', 'y2', 'cy']) { const v = at(k); if (v !== null) chk(v, y0, y0 + h, `${k}=`); }
        if (m[1] === 'text' && at('x') !== null && m[3].trim()) {
          const fs = at('font-size') || 16; const tw = [...m[3].trim().replace(/&(?:#\d+|#x[\da-f]+|\w+);/gi, '_')].reduce((a, c) => a + (/[ᄀ-ᇿ㄰-㆏가-힣぀-ヿ一-鿿]/.test(c) ? fs : 0.56 * fs), 0);
          const anc = (/text-anchor="(\w+)"/.exec(m[2]) || [])[1] || 'start'; const x = at('x');
          const [l, r] = anc === 'end' ? [x - tw, x] : anc === 'middle' ? [x - tw / 2, x + tw / 2] : [x, x + tw];
          // 세로: y 는 글줄의 바닥선. 브라우저(페디 LAY-1)는 글자 상자(위로 약 0.9em, 아래로 0.25em)가 틀 안인지 잰다
          const y = at('y') ?? 0; const top = y - 0.9 * fs, bottom = y + 0.25 * fs;
          if (l < x0 - 4 || r > x0 + w + 4 || top < y0 || bottom > y0 + h) out.push(`글 「${m[3].trim().slice(0, 12)}」`);
        }
      }
      for (const m of svg.matchAll(/points="([^"]+)"/g)) { const v = m[1].trim().split(/[\s,]+/).map(Number); for (let i = 0; i + 1 < v.length; i += 2) { chk(v[i], x0, x0 + w, '점 x'); chk(v[i + 1], y0, y0 + h, '점 y'); } }
      if (out.length) { add('blocker', 'FIG-2', n, `그림이 틀(viewBox ${w}×${h}) 밖으로 나가 잘려요: ${[...new Set(out)].slice(0, 4).join(', ')} — 좌표를 틀 안으로 줄이거나 viewBox 를 넓혀요.`); break; }
    }
    // 브라우저 없이 어림하는 높이(대부분의 AI 실행 환경엔 브라우저가 없다). 본문 칸은 약 850px
    {
      const noSvg = body.replace(/<svg\b[\s\S]*?<\/svg>/gi, '');
      const svgH = [...body.matchAll(/<svg\b([^>]*)>/gi)].reduce((a, m) => {
        const h = /height="(\d+)(?:px)?"/.exec(m[1]); const vb = /viewBox="[\d.\s-]+?\s([\d.]+)\s([\d.]+)"/.exec(m[1]);
        return a + (h ? Number(h[1]) : vb ? Math.min(640, 1700 * Number(vb[2]) / Number(vb[1])) : 500);
      }, 0);
      const est = 110 /* 제목 */ + svgH
        + (noSvg.match(/<div\b[^>]*data-tex=/gi) || []).length * 170
        + (noSvg.match(/<li\b/gi) || []).length * 62
        + (noSvg.match(/<tr\b/gi) || []).length * 66
        + (noSvg.match(/<(?:p|h3)\b/gi) || []).length * 60;
      // 빌더가 찍은 교안은 장 종류별로 넘침을 정확히 쟀다 — 세로로 쌓는 어림은 2단 장을 넘친다고 잘못 봄(12-04)
      if (est > 900 && !html.includes('name="generator" content="phedy build_deck"')) add('warning', 'LAY-9', n, `내용이 많아 넘칠 수 있어요(어림 높이 ${Math.round(est)}px, 본문 칸 약 850px). 화면 재기를 못 했다면 그림·글을 줄이거나 장을 나눠요.`);
    }
    const t = text(body);
    if (/[\w\uAC00-\uD7A3)-]\.(?:txt|pdf|docx?|hwpx?|pptx?|md|json|html?|png|jpe?g)\b/i.test(t)) add('warning', 'TXT-4', n, `파일 이름이 화면에 보여요 「${(t.match(/[^\s]*\.(?:txt|pdf|docx?|hwpx?|pptx?|md|json|html?|png|jpe?g)\b/i) || [''])[0].slice(0, 40)}」 — 출처는 교재·노트 이름으로.`);
    if (/\$[^$\n]{1,200}\$/.test(t)) add('blocker', 'TEX-1', n, '$…$ 수식이 글자로 남아 있어요. <span data-tex="…"></span> 으로.');
    const md = MARKDOWN.exec(t)?.[0];
    if (md) add('blocker', 'TXT-2', n, `마크다운 기호가 글자로 보여요: 「${md.trim().slice(0, 30)}」`);
    const left = LEFTOVER.exec(t)?.[0];
    if (left) add('blocker', 'TXT-1', n, `편집 흔적: 「${left}」`);
    const emo = EMOJI.exec(t)?.[0];
    if (emo) add('warning', 'TXT-3', n, `이모지 「${emo}」 — 글이나 도형으로.`);
    for (const m of body.matchAll(/font-size\s*:\s*([\d.]+)px/g)) if (Number(m[1]) < 24) { add('warning', 'LAY-2', n, `글자 ${m[1]}px — 24px 이상으로.`); break; }
    const strong = (body.match(/<(?:strong|b)\b/g) || []).length;
    if (strong > 6) add('warning', 'AI-1', n, `굵은 글씨 ${strong}곳 — 한 장에 꼭 필요한 몇 곳만.`);
  });
  if (/linear-gradient|radial-gradient/.test(css)) add('warning', 'AI-2', null, '그라데이션이 있어요 — 뜻이 없으면 빼요.');
  // 쪽째 그림: 글 없이 그림 한 장만 든 장 — 원본 쪽·슬라이드를 통째로 찍어 넣은 것. 글이 그림 속에 갇혀 읽기·검색·빈칸이 안 된다
  const noNotes = (h) => h.replace(/<aside class="slide-notes"[\s\S]*?<\/aside>/g, '');
  const bare = slides.map((s, i) => (/<img\b/i.test(noNotes(s.html)) && text(noNotes(s.html)).replace(/\s/g, '').length <= 3 ? i + 1 : 0)).filter(Boolean);
  if (bare.length) {
    const many = bare.length >= 3 || bare.length >= 0.25 * Math.max(slides.length, 1);
    add(many ? 'blocker' : 'warning', 'PAGE-1', many ? null : bare[0], `글 없이 그림만 있는 장 ${bare.length}개(${bare.slice(0, 8).join(', ')}${bare.length > 8 ? '…' : ''}장) — 원본 쪽을 통째로 넣었으면 글이 그림 속에 갇혀 학생 화면에서 읽기·검색·빈칸이 안 되고 작은 글이 뭉개져요. 글은 장 제목·본문으로 다시 쓰고, 그림만 잘라 넣어요(그대로 옮기기도 같아요).`);
  }
  // 설명 없는 장: 제목·머리말·표·그림·SVG·식을 빼면 글이 80자 안 남는 장. 수업 뒤 혼자 넘겨 보면 용어 목록만 남는다(12-03 교수 교안 맞대기)
  const proseLen = (h) => {
    let s = noNotes(h);
    for (const re of [/<table\b[\s\S]*?<\/table>/g, /<svg\b[\s\S]*?<\/svg>/g, /<h[1-3]\b[\s\S]*?<\/h[1-3]>/g,
      /<(div|header|footer)\b[^>]*class="(?:top|foot|kicker)"[^>]*>[\s\S]*?<\/\1>/g,
      /<header\b[\s\S]*?<\/header>/g, /<footer\b[\s\S]*?<\/footer>/g, /<span data-tex[^>]*>[\s\S]*?<\/span>/g]) s = s.replace(re, ' ');
    return text(s).replace(/\s/g, '').length;
  };
  const mid = slides.map((_, i) => i + 1).slice(1, -1);
  const thin = mid.filter((n) => proseLen(slides[n - 1].html) < 80);
  if (mid.length && thin.length >= 0.3 * mid.length) {
    add(thin.length >= 0.5 * mid.length ? 'blocker' : 'warning', 'EXPL-1', null, `설명 글이 80자도 안 되는 장 ${thin.length}/${mid.length}개(${thin.slice(0, 10).join(', ')}${thin.length > 10 ? '…' : ''}장) — 학생은 수업 뒤 노트 없이 장만 넘겨 봐요. 표·그림·용어만 있으면 외울 목록만 남아요. 개념 장마다 무엇인지·왜 그런지·앞 장과 어떻게 이어지는지를 화면에 2~4줄로, 표·그림 장은 거기서 읽어 낼 것을 한두 줄로 써요.`);
  }
  const pdfPage = /PDF\s*\d+\s*(?:[–~-]\s*\d+\s*)?쪽/.exec(text(slides.map((s) => noNotes(s.html)).join(' ')));
  if (pdfPage) add('warning', 'SRC-2', null, `화면에 「${pdfPage[0]}」 — 학생이 보는 쪽 번호는 책에 찍힌 쪽으로 적어요. 다르면 PDF 쪽은 노트에만(「교재 37쪽(PDF 43쪽)」).`);
  if ((css.match(/box-shadow\s*:\s*(?!none)/g) || []).length) add('warning', 'AI-2', null, '그림자(box-shadow)가 있어요 — 뜻이 없으면 빼요.');
  return { slides: slides.length, findings: f };
}

/** 페디처럼 스크립트를 끈 채 1920 폭으로 그려 장마다 잰다. */
async function renderFindings(file) {
  let chromium;
  try { ({ chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright')); }
  catch { return { skipped: '[주의] 브라우저(playwright)가 없어 화면 재기를 못 했어요. 잘린 글·가려진 제목·넘친 수식은 확인되지 않았어요. 교수에게 「검사 통과」라고 하지 말고 「페디 미리 보기에서 잘림을 확인해 주세요」라고 알려요.' }; }
  let browser;
  try { browser = await chromium.launch({ headless: true }); }
  catch { return { skipped: '[주의] 브라우저를 띄우지 못해(실행 환경이 막음) 화면 재기를 못 했어요. 잘린 글·가려진 제목·넘친 수식은 확인되지 않았어요.' }; }
  try {
    const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, javaScriptEnabled: false });
    await page.goto(pathToFileURL(file).href, { waitUntil: 'load', timeout: 30000 });
    await Promise.race([page.evaluate(() => document.fonts.ready), new Promise((r) => setTimeout(r, 5000))]);
    const res = await page.evaluate(() => {
      const out = [];
      document.querySelectorAll('section.slide').forEach((sec, i) => {
        sec.scrollIntoView();  // 가림 검사(elementFromPoint)는 화면 안에서만 된다
        const R = sec.getBoundingClientRect();
        const f = { slide: i + 1, width: R.width, height: R.height, clipped: [], covered: [], small: [], bottom: 0, top: 1080, hidden: getComputedStyle(sec).display === 'none', body: [], texSmall: [], hasFig: !!sec.querySelector('svg, img') };
        // 스크립트를 끄면 수식 자리는 비어 있다. 첨자는 둘레 글의 약 85%(파일을 따로 연 KaTeX 1.21em×0.7, 페디 MathML 은 1.4em×0.71≈99%)라 자리 글자 크기로 미리 잰다
        sec.querySelectorAll('[data-tex]').forEach((el) => {
          const tex = el.getAttribute('data-tex') || ''; const px = parseFloat(getComputedStyle(el).fontSize);
          // 분수 안 첨자·첨자 안 첨자는 한 단계 더 작다(페디 1.4×0.71×0.71≈0.70, KaTeX 1.21×0.5≈0.6)
          const nested = /[_^]/.test(tex) && (/\\[dt]?frac\{[^}]*[\^_]|\\[dt]?frac\{[^}]*\}\{[^}]*[\^_]/.test(tex) || /[\^_]\{[^}]*[\^_]/.test(tex));
          if (/[_^]/.test(tex) && px * (nested ? 0.7 : 0.85) < 24) f.texSmall.push(`${Math.round(px)}px 「${tex.slice(0, 20)}」`);
        });
        const walker = document.createTreeWalker(sec, NodeFilter.SHOW_TEXT);
        while (walker.nextNode()) {
          const t = walker.currentNode; const s = (t.textContent || '').trim(); const el = t.parentElement;
          if (!s || !el) continue;
          const cs = getComputedStyle(el);
          if (cs.display === 'none' || cs.visibility === 'hidden') continue;
          if (el.closest('.slide-notes')) continue;
          const range = document.createRange(); range.selectNodeContents(t);
          for (const b of range.getClientRects()) {
            if (!b.width || !b.height) continue;
            f.top = Math.min(f.top, b.top - R.top); f.bottom = Math.max(f.bottom, b.bottom - R.top);
            let cut = b.right > R.left + 1922 || b.bottom > R.top + 1082 || b.left < R.left - 2 || b.top < R.top - 2;
            for (let a = el; !cut && a && a !== sec; a = a.parentElement) {
              const ac = getComputedStyle(a);
              if (!/(hidden|clip|scroll|auto)/.test(ac.overflowX + ac.overflowY)) continue;
              const ar = a.getBoundingClientRect();
              cut = b.bottom > ar.bottom + 2 || b.right > ar.right + 2 || b.top < ar.top - 2 || b.left < ar.left - 2;
            }
            if (cut) { f.clipped.push(s.slice(0, 40)); break; }
            // 가림: 글 가운데 점에서 맨 위에 그려진 것이 이 글(또는 그 안·밖 요소)이 아니고, 배경이나 글이 있는 다른 요소면 덮인 것
            const cx = b.left + b.width / 2, cy = b.top + b.height / 2;
            if (cx > 0 && cy > 0 && cx < innerWidth && cy < innerHeight) {
              const hit = document.elementFromPoint(cx, cy);
              if (hit && hit !== el && !el.contains(hit) && !hit.contains(el)) {
                const hs = getComputedStyle(hit);
                const painted = (hs.backgroundColor && !/rgba\(0, 0, 0, 0\)|transparent/.test(hs.backgroundColor)) || (hit.textContent || '').trim();
                if (painted) { f.covered.push(s.slice(0, 30)); break; }
              }
            }
          }
          const fb = range.getBoundingClientRect();
          if (fb.top - R.top > 130 && fb.bottom - R.top < 990 && !el.closest('h1,h2,h3,[class*="title"],svg')) f.body.push([parseFloat(cs.fontSize), s.length]);
          // SVG 글자는 viewBox 비율만큼 줄거나 커진다 → 그려진 크기로
          let px = parseFloat(cs.fontSize);
          const svgEl = el.closest('svg');
          if (svgEl && svgEl.viewBox && svgEl.viewBox.baseVal && svgEl.viewBox.baseVal.width) {
            const sb = svgEl.getBoundingClientRect(); const vb = svgEl.viewBox.baseVal;
            px *= Math.min(sb.width / vb.width, sb.height / vb.height);
          }
          if (px < 24) f.small.push(`${Math.round(px)}px 「${s.slice(0, 20)}」`);
        }
        // 그림 속 글 위로 선이 지나가거나 글끼리 겹치는 곳(FIG-3): 그려진 자리를 그대로 잰다. 선은 따라가며 점을 찍고,
        // 그 점이 글 상자 안쪽(사방 15% 줄인 곳)에 들고, 그 자리에서 선이 다른 칠한 도형에 가려지지 않았으면 겹친 것
        f.figOverlap = [];
        sec.querySelectorAll('svg').forEach((svg) => {
          const texts = [...svg.querySelectorAll('text')].map((t) => ({ t, s: (t.textContent || '').trim(), b: t.getBoundingClientRect() })).filter((x) => x.s && x.b.width > 2);
          const inner = (b) => ({ l: b.left + b.width * 0.15, r: b.right - b.width * 0.15, t: b.top + b.height * 0.15, b: b.bottom - b.height * 0.15 });
          // 오선(같은 길이의 가로줄 다섯 이상이 같은 간격)은 글(음자리표·박자표·음표)이 그 위에 앉는 것이 본래 모양이라 뺀다
          const hz = [...svg.querySelectorAll('line')].map((l) => ({ l, x1: +l.getAttribute('x1'), x2: +l.getAttribute('x2'), y: +l.getAttribute('y1'), y2: +l.getAttribute('y2') })).filter((o) => o.y === o.y2);
          const staff = new Set();
          for (const o of hz) {
            const row = hz.filter((p) => Math.abs(p.x1 - o.x1) < 2 && Math.abs(p.x2 - o.x2) < 2).sort((a, b) => a.y - b.y);
            const gaps = row.slice(1).map((p, k) => p.y - row[k].y);
            for (let k = 0; k + 4 <= gaps.length; k++) if (gaps.slice(k, k + 4).every((g) => g > 0 && Math.abs(g - gaps[k]) < 1)) row.slice(k, k + 5).forEach((p) => staff.add(p.l));
          }
          const shapes = [...svg.querySelectorAll('line, polyline, path, polygon')].filter((g) => typeof g.getTotalLength === 'function' && getComputedStyle(g).stroke !== 'none' && !staff.has(g));
          for (const x of texts) {
            const box = inner(x.b); let hit = '';
            for (const g of shapes) {
              const len = g.getTotalLength(); const m = g.getScreenCTM(); if (!m || !len) continue;
              let n = 0;
              for (let d = 0; d <= len && !hit; d += Math.max(len / 400, 1)) {
                const p = new DOMPoint(g.getPointAtLength(d).x, g.getPointAtLength(d).y).matrixTransform(m);
                if (p.x <= box.l || p.x >= box.r || p.y <= box.t || p.y >= box.b) { n = 0; continue; }
                // 그 점에서 선보다 위에 칠한 도형(글 상자 바탕 등)이 있으면 선은 가려져 보이지 않는다
                const stack = document.elementsFromPoint(p.x, p.y); const gi = stack.indexOf(g);
                const hidden = gi > 0 && stack.slice(0, gi).some((e) => e !== x.t && !x.t.contains(e) && e instanceof SVGGeometryElement && !['none', 'transparent'].includes(getComputedStyle(e).fill) && getComputedStyle(e).fillOpacity !== '0');
                if (!hidden && ++n >= 2) hit = x.s;
              }
              if (hit) break;
            }
            if (hit) f.figOverlap.push(`선이 글 「${hit.slice(0, 16)}」 위로 지나가요`);
          }
          for (let i = 0; i < texts.length; i++) for (let j = i + 1; j < texts.length; j++) {
            // 글 상자는 줄 높이만큼 위아래가 남으므로 사방 15% 줄인 글자 몸통끼리 견준다(박자표 4/4 처럼 맞붙여 쌓은 글은 안 겹침)
            const a = inner(texts[i].b), b = inner(texts[j].b);
            const w = Math.min(a.r, b.r) - Math.max(a.l, b.l), h = Math.min(a.b, b.b) - Math.max(a.t, b.t);
            if (w > 0 && h > 0 && w * h > 0.2 * Math.min((a.r - a.l) * (a.b - a.t), (b.r - b.l) * (b.b - b.t))) f.figOverlap.push(`글 「${texts[i].s.slice(0, 12)}」와 「${texts[j].s.slice(0, 12)}」가 겹쳐요`);
          }
        });
        sec.querySelectorAll('img, svg').forEach((im) => { const b = im.getBoundingClientRect(); if (b.height > 2) f.bottom = Math.max(f.bottom, b.bottom - R.top); });
        out.push(f);
      });
      return out;
    });
    const findings = [];
    for (const r of res) {
      if (r.hidden) findings.push({ level: 'blocker', id: 'DECK-3', slide: r.slide, message: '스크립트 없이 이 장이 안 보여요.' });
      if (Math.round(r.width) > 1921 || Math.round(r.height) > 1081) findings.push({ level: 'blocker', id: 'LAY-5', slide: r.slide, message: `장 바깥 크기 ${Math.round(r.width)}×${Math.round(r.height)} — box-sizing:border-box 로 1920×1080 에 맞춰요.` });
      for (const c of r.covered.slice(0, 2)) findings.push({ level: 'blocker', id: 'LAY-8', slide: r.slide, message: `가려진 글 「${c}」 — 다른 글·상자가 위에 겹쳐요. 글을 줄이거나 장을 나눠요.` });
      for (const c of r.clipped.slice(0, 3)) findings.push({ level: 'blocker', id: 'LAY-1', slide: r.slide, message: `잘린 글 「${c}」 — 글을 줄이거나 장을 나눠요.` });
      if (r.figOverlap.length) findings.push({ level: 'warning', id: 'FIG-3', slide: r.slide, message: `그림 속 ${r.figOverlap.slice(0, 2).join(', ')}${r.figOverlap.length > 2 ? ` 외 ${r.figOverlap.length - 2}곳` : ''} — 이름표를 선이 없는 빈 곳으로 옮기거나 지시선을 짧게.` });
      if (r.small.length) findings.push({ level: 'warning', id: 'LAY-2', slide: r.slide, message: `작은 글 ${r.small[0]} 외 ${r.small.length - 1}곳 — 24px 이상으로.` });
      if (r.texSmall.length) findings.push({ level: 'warning', id: 'LAY-2', slide: r.slide, message: `첨자가 있는 수식이 ${r.texSmall[0]} 글 속에 있어요 — 첨자가 24px 아래로 그려질 수 있어요. 첨자는 30px, 분수 안·겹친 첨자는 36px 이상 글 속에.` });
      const chars = r.body.reduce((a, [, c]) => a + c, 0);
      if (chars >= 30 && !r.hasFig) {  // 그림 장은 본문이 그림이고 글은 캡션뿐이라 빼고 잰다
        const sorted = [...r.body].sort((a, b) => a[0] - b[0]); let acc = 0; let med = 0;
        for (const [px, c] of sorted) { acc += c; if (acc >= chars / 2) { med = px; break; } }
        if (med < 32) findings.push({ level: 'warning', id: 'LAY-7', slide: r.slide, message: `본문 글이 ${Math.round(med)}px 안팎 — 강의실 뒤에서 읽기 어려워요. 본문 36px 안팎으로(글을 줄이거나 장을 나눠서).` });
      }
      if (r.top < 200 && r.bottom < 1080 * 0.62) findings.push({ level: 'warning', id: 'LAY-6', slide: r.slide, message: `내용이 화면 위 ${Math.round((r.bottom / 1080) * 100)}%에서 끝나요 — 설명·예시·도식을 더하거나 앞뒤 장과 합쳐요.` });
    }
    // 수식 넘침: 스크립트를 끄면 수식 자리가 비어 폭을 모른다. 파일의 스크립트는 빼고 KaTeX 만 넣어 MathML 로 그린 뒤
    // 페디 틀처럼(slide-frame.ts math{font-size:1.4em}) 장·상자 밖으로 나가는지 잰다
    try {
      const mp = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
      // 페디 틀처럼 스크립트와 <link>(바깥 스타일시트, 예: KaTeX CSS 가 .katex 를 1.21em 으로 키움)를 지운 뒤 잰다
      const html = fs.readFileSync(file, 'utf8').replace(/<script\b[\s\S]*?<\/script>/gi, '').replace(/<link\b[^>]*>/gi, '');
      await mp.setContent(html, { waitUntil: 'load', timeout: 30000 });
      // 페디처럼 MathML 로 그린다(KaTeX 의 HTML 모양보다 8% 안팎 넓음). 글자 크기도 페디 틀 그대로 math{font-size:1.4em}
      await mp.addScriptTag({ url: 'https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js' });
      await mp.addStyleTag({ content: 'math{font-size:1.4em}' });
      const over = await mp.evaluate(() => {
        const out = [];
        document.querySelectorAll('[data-tex]').forEach((el) => {
          try { window.katex.render(el.getAttribute('data-tex'), el, { displayMode: el.tagName === 'DIV', throwOnError: false, output: 'mathml' }); } catch {}
        });
        document.querySelectorAll('section.slide').forEach((sec, i) => {
          const R = sec.getBoundingClientRect();
          sec.querySelectorAll('[data-tex]').forEach((el) => {
            // 한 줄 수식은 상자 폭이 그대로이고 글자만 밖으로 나간다 → math 안 글자 조각의 오른쪽 끝을 잰다
            let right = 0;
            el.querySelectorAll('math *').forEach((x) => { if (x.children.length) return; const r = x.getBoundingClientRect(); if (r.width) right = Math.max(right, r.right); });
            if (!right) return;
            const b = { right };
            let lim = R.right;
            for (let a = el.parentElement; a && a !== sec; a = a.parentElement) {
              const cs = getComputedStyle(a);
              if (/(hidden|clip)/.test(cs.overflowX)) lim = Math.min(lim, a.getBoundingClientRect().right);
            }
            if (b.right > lim + 2) out.push({ slide: i + 1, tex: el.getAttribute('data-tex').slice(0, 30), by: Math.round(b.right - lim) });
            // 페디 틀은 글꼴이 달라 2% 안팎 넓게 그린다(11-30 실측: 여기 1812px, 페디 1852px) → 끝 40px 안이면 경고
            else if (b.right > lim - 40) out.push({ slide: i + 1, tex: el.getAttribute('data-tex').slice(0, 30), edge: Math.round(lim - b.right) });
          });
          // 수식이 그려지면 내용이 길어져 넘친다 → 제목이 덮였는지, 글이 상자 위·아래로 잘렸는지 다시 본다
          sec.scrollIntoView();
          sec.querySelectorAll('h1, h2, h3, [class*="title"]').forEach((t) => {
            const tb = t.getBoundingClientRect(); if (!tb.width) return;
            const hit = document.elementFromPoint(tb.left + Math.min(40, tb.width / 2), tb.top + tb.height / 2);
            if (hit && hit !== t && !t.contains(hit) && !hit.contains(t)) out.push({ slide: i + 1, covered: (t.textContent || '').trim().slice(0, 30) });
          });
          const walker = document.createTreeWalker(sec, NodeFilter.SHOW_TEXT);
          let clipped = '';
          while (!clipped && walker.nextNode()) {
            const tn = walker.currentNode; const el = tn.parentElement; const txt = (tn.textContent || '').trim();
            if (!txt || !el || el.closest('.slide-notes, math')) continue;
            const r = document.createRange(); r.selectNodeContents(tn); const b = r.getBoundingClientRect(); if (!b.height) continue;
            for (let a = el.parentElement; a && a !== sec; a = a.parentElement) {
              if (!/(hidden|clip)/.test(getComputedStyle(a).overflowY)) continue;
              const ar = a.getBoundingClientRect();
              if (b.top < ar.top - 2 || b.bottom > ar.bottom + 2) { clipped = txt.slice(0, 30); break; }
            }
          }
          if (clipped) out.push({ slide: i + 1, clippedText: clipped });
        });
        return out;
      });
      const seen = new Set();
      for (const o of over) {
        if (o.covered) { findings.push({ level: 'blocker', id: 'LAY-8', slide: o.slide, message: `내용이 넘쳐 제목 「${o.covered}」을 덮어요(수식까지 그린 화면) — 글·그림을 줄이거나 장을 나눠요.` }); continue; }
        if (o.clippedText) { findings.push({ level: 'blocker', id: 'LAY-1', slide: o.slide, message: `내용이 넘쳐 「${o.clippedText}」이(가) 잘려요(수식까지 그린 화면) — 글·그림을 줄이거나 장을 나눠요.` }); continue; }
        if (o.edge !== undefined) { findings.push({ level: 'warning', id: 'LAY-1', slide: o.slide, message: `수식이 상자 끝 ${o.edge}px 안까지 와요 「${o.tex}」 — 페디 화면에서는 조금 더 넓게 그려져 잘릴 수 있어요. 두 줄로 나누거나 줄여요.` }); continue; }
        if (!seen.has(o.slide)) { seen.add(o.slide); findings.push({ level: 'blocker', id: 'LAY-1', slide: o.slide, message: `수식이 ${o.by}px 넘쳐 잘려요 「${o.tex}」 — 수식을 두 줄로 나누거나(전개 / 합 기호) 줄여요.` }); }
      }
    } catch (e) {
      findings.push({ level: 'info', id: 'TEX-0', slide: null, message: `수식 넘침은 재지 못함(KaTeX 를 받지 못함: ${String(e.message || e).slice(0, 60)})` });
    }
    return { findings };
  } finally {
    await browser.close();
  }
}

async function main() {
  const file = process.argv[2];
  if (!file) { console.error('Usage: node scripts/check_deck.mjs <slides.html> [--render]'); process.exit(2); }
  const html = fs.readFileSync(file, 'utf8');
  const { slides, findings } = staticDeckFindings(html);
  let rendered = false;
  if (process.argv.includes('--render')) {
    const r = await renderFindings(file);
    if (r.skipped) console.log(r.skipped); else { findings.push(...r.findings); rendered = true; }
  }
  // 크기: 페디는 올릴 때 data: 그림을 그림 저장소로 옮기고, 장에 남는 글·SVG 는 장마다 64KB 까지 받는다
  const imgs = [...html.matchAll(/data:image\/[\w+.-]+;base64,([A-Za-z0-9+/=]+)/g)].map((m) => Math.round(m[1].length * 3 / 4));
  const secs = html.match(/<section\b[^>]*class="[^"]*\bslide\b[^"]*"[\s\S]*?<\/section>/g) || [];
  secs.forEach((sec, i) => {
    const kb = Buffer.byteLength(sec.replace(/data:image\/[\w+.-]+;base64,[A-Za-z0-9+/=]+/g, '').replace(/<aside class="slide-notes">[\s\S]*?<\/aside>/, ''), 'utf8') / 1024;
    if (kb > 64) findings.push({ level: 'warning', id: 'SIZE-2', slide: i + 1, message: `장의 글·SVG 가 ${Math.round(kb)}KB — 페디는 장마다 64KB 까지 받아요. 원본 그림을 선으로 따라 그렸으면 원본 그림(data: WebP)으로 바꿔요.` });
  });
  imgs.forEach((b) => { if (b > 300 * 1024) findings.push({ level: 'warning', id: 'SIZE-1', slide: null, message: `그림 하나가 ${Math.round(b / 1024)}KB — 긴 변 1600px 이하 WebP 로 줄여요(extract_media.py).` }); });
  // 보여 주는 장(그림·사진·그래프·표)은 세기만 한다. 무엇을 보여 줄지는 모델이 내용을 보고 정한다
  const show = secs.map((sec) => (/<(?:svg|img|table)\b/i.test(sec.replace(/<aside class="slide-notes">[\s\S]*?<\/aside>/, ''))
    || /^<section\b[^>]*class="[^"]*\bk-(?:map|process|formula|derive|pair|code)\b/.test(sec) ? 1 : 0));
  const body = show.length > 2 ? show.slice(1, -1) : show;
  // 묻고 답하는 장·절 나눔은 글만 있어도 흐름을 끊는다 — 이어진 글 장으로 세지 않는다(보여 주는 장 수에는 안 넣음)
  const pauseAll = secs.map((sec) => (/^<section\b[^>]*class="[^"]*\bk-(?:question|answer|section)\b/.test(sec) ? 1 : 0));
  const pause = pauseAll.length > 2 ? pauseAll.slice(1, -1) : pauseAll;
  let run = 0, best = 0, bestEnd = 0;
  body.forEach((x, i) => { run = x || pause[i] ? 0 : run + 1; if (run > best) { best = run; bestEnd = i + 2; } });
  const shown = body.reduce((a, b) => a + b, 0);
  if (body.length && shown < 0.4 * body.length) findings.push({ level: 'warning', id: 'SHOW-1', slide: null, message: `보여 주는 장(그림·사진·그래프·표)이 본문 ${body.length}장 중 ${shown}장 — 절반 안팎이 되게 글 목록 장을 그림이나 표로 바꿔요.` });
  if (best > 2) findings.push({ level: 'warning', id: 'SHOW-2', slide: null, message: `글만 있는 장이 ${bestEnd - best + 1}~${bestEnd}장 ${best}장 이어져요 — 그 사이에 보여 주는 장을 넣어요.` });
  console.log(`보여 주는 장 ${shown}/${body.length}(본문), 글만 있는 장 최대 ${best}장 연속, 사진·도판(data: 그림) ${imgs.length}개`);
  const blockers = findings.filter((x) => x.level === 'blocker');
  const infos = findings.filter((x) => x.level === 'info').length;
  console.log(`파일 ${(Buffer.byteLength(html, 'utf8') / 1048576).toFixed(1)}MB · 담은 그림 ${imgs.length}개(합계 ${Math.round(imgs.reduce((a, b) => a + b, 0) / 1024)}KB, 가장 큰 것 ${Math.round(Math.max(0, ...imgs) / 1024)}KB)`);
  console.log(`장 ${slides}개, 꼭 고칠 것 ${blockers.length}, 살펴볼 것 ${findings.length - blockers.length - infos}`);
  for (const x of findings) console.log(`${x.level === 'blocker' ? '[꼭]' : x.level === 'info' ? '[참고]' : '[경고]'} ${x.id}${x.slide ? ` ${x.slide}장` : ''}: ${x.message}`);
  // 교수에게 할 말은 검사가 정한다(모델이 하지 않은 확인을 했다고 말하지 않게)
  const say = blockers.length
    ? '아직 고칠 곳이 있어요(위 [꼭] 항목). 고친 뒤 다시 검사해요.'
    : rendered
      ? '형식 검사와 화면 검사(잘린 글·가려진 제목·수식 넘침)를 통과했어요.'
      : '형식 검사는 통과했어요. 화면 검사는 이 환경에서 못 했어요 — 페디에 올린 뒤 미리 보기에서 잘린 글이 없는지 봐 주세요(페디가 잘린 글을 찾아 알려 줘요).';
  // 남긴 경고도 교수에게 간다(고치지 않고 넘긴 것을 「통과」 한 줄이 덮지 않게)
  const left = findings.filter((x) => x.level === 'warning').map((x) => `${x.slide ? `${x.slide}장 ` : ''}${x.message.split(' — ')[0]}`);
  const tail = !blockers.length && left.length ? ` 다만 살펴볼 곳이 ${left.length}곳 남았어요: ${left.slice(0, 3).join(' / ')}${left.length > 3 ? ' 외' : ''}.` : '';
  if (!blockers.length && findings.some((x) => x.id.startsWith('SHOW'))) console.log('[다시] SHOW 경고는 넘기지 말고 고친 뒤 다시 검사해요 — 이어진 글 장 하나를 표·연표·그림으로 바꾸면 돼요.');
  if (!imgs.length) console.log('[참고] PHOTO-0: 사진·도판이 0장이에요. 실물·사료·책·작품·인물·지도·표본·장비가 나오는 장이 있으면, 계획표 바로 아래 「넣지 못한 그림:」 줄에 그 장 번호와 정확한 자료 이름·소장처를 적어요(「(n)장 (자료 이름)((소장처))」). 장 번호 없이 자료 이름만 적으면 교수가 어디에 넣을지 몰라요.');
  const photo = imgs.length ? '' : ' 사진·도판은 0장이에요(그림은 모두 직접 그린 것과 표).';
  console.log(`\n교수에게 그대로 전할 검사 결과: 「${say}${tail}${photo}」`);
  process.exit(blockers.length ? 1 : 0);
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) main();
