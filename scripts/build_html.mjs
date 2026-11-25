#!/usr/bin/env node
/**
 * deck.json → Slopless 발표용 slides.html 빌더 (외부 패키지 의존성 0).
 * 1920x1080 고정 마스터 앵커, 개조식·화살표 체인, 빈칸 Cloze, Step-Reveal, 인쇄(@media print) PDF 지원.
 *
 * Usage:
 *   node scripts/build_html.mjs deck.json --out outputs/.../slides.html
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));

function parseArgs() {
  const args = process.argv.slice(2);
  const deckPath = args[0];
  const outIdx = args.indexOf('--out');
  const outPath = outIdx >= 0 ? args[outIdx + 1] : null;
  if (!deckPath || !outPath) {
    console.error('Usage: node scripts/build_html.mjs <deck.json> --out <slides.html>');
    process.exit(1);
  }
  return { deckPath, outPath };
}

function esc(str = '') {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function renderInlineCloze(str = '') {
  // Convert [[keyword]] into clickable Cloze span
  return esc(str).replace(/\[\[([^\]]+)\]\]/g, '<span class="cloze">$1</span>');
}

function withEmbedParam(url = '') {
  if (!url) return '';
  const raw = String(url).trim();
  const hashIdx = raw.indexOf('#');
  const base = hashIdx >= 0 ? raw.slice(0, hashIdx) : raw;
  const hash = hashIdx >= 0 ? raw.slice(hashIdx) : '';
  if (/(?:^|[?&])embed=1(?:&|$)/.test(base)) return raw;
  const sep = base.includes('?') ? '&' : '?';
  return `${base}${sep}embed=1${hash}`;
}

function loadTokens(schemeId) {
  const catalogPath = path.join(__dirname, '..', 'catalogs', 'color-schemes.json');
  const data = JSON.parse(fs.readFileSync(catalogPath, 'utf8'));
  const found = data.schemes.find((s) => s.id === schemeId) || data.schemes[0];
  return found.tokens;
}

function renderSlideBody(s, meta) {
  const layout = s.layout || 'L03';

  if (layout === 'L01') {
    return `
      <div class="s-body-center" style="padding-left:12px;">
        <div class="s-section-num flow-step" style="font-size:24px; margin-bottom:24px;">${esc(meta.headerMeta)}</div>
        <div class="flow-step" style="font-size:78px; font-weight:800; line-height:1.15; letter-spacing:-0.03em; max-width:1460px; margin-bottom:28px;">${esc(s.title).replace(/\n/g, '<br/>')}</div>
        <div class="s-lead flow-step" style="max-width:1240px; margin-bottom:52px;">${esc(s.subtitle || '')}</div>
        <div class="flow-step" style="border-top:2px solid var(--text-primary); padding-top:22px; font-size:22px; color:var(--text-secondary);">${esc(s.presenter || '')}</div>
      </div>`;
  }

  const head = `
    ${s.section ? `<div class="s-section-num">${esc(s.section)}</div>` : ''}
    ${s.title ? `<div class="s-title">${esc(s.title)}</div>` : ''}`;

  if (layout === 'L03') {
    const chainsHtml = (s.chains || []).map((ch) => `
      <div class="flow-step">
        <div style="font-size:19px; font-weight:700; color:var(--text-muted); margin-bottom:14px;">${esc(ch.label || '')}</div>
        <div class="chain">
          ${(ch.nodes || []).map((n, i) => `
            <span class="chain-node ${i === ch.keyIndex ? 'key' : ''}">${renderInlineCloze(n)}</span>
            ${i < ch.nodes.length - 1 ? '<span class="chain-arrow">→</span>' : ''}
          `).join('')}
        </div>
      </div>`).join('');
    const noteHtml = s.note ? `
      <div class="q-band flow-step">
        <div class="q-text" style="font-size:26px;">${renderInlineCloze(s.note)}</div>
      </div>` : '';
    return `${head}<div class="s-body-center" style="gap:34px;">${chainsHtml}${noteHtml}</div>`;
  }

  if (layout === 'L04') {
    const colsHtml = (s.columns || []).slice(0, 2).map((col, ci) => `
      <div class="${ci === 0 ? 's-rule-accent' : 's-rule-top'} flow-step">
        <div style="font-size:30px; font-weight:800; margin-bottom:22px;">${esc(col.heading || '')}</div>
        <ul class="outline">
          ${(col.items || []).map((it) => `
            <li>${renderInlineCloze(it.head)}${it.sub ? `<div class="sub"><span>· ${renderInlineCloze(it.sub)}</span></div>` : ''}</li>
          `).join('')}
        </ul>
      </div>`).join('');
    return `${head}<div class="s-body-center"><div style="display:grid; grid-template-columns:1fr 1fr; gap:64px;">${colsHtml}</div></div>`;
  }

  if (layout === 'L07') {
    const th = (s.headers || []).map((h) => `<th>${esc(h)}</th>`).join('');
    const trs = (s.rows || []).map((r) => {
      const hi = !Array.isArray(r) && r.highlight;
      const cells = Array.isArray(r) ? r : r.cells;
      return `<tr class="${hi ? 'row-hi' : ''}">${cells.map((c, idx) => `<td class="${idx === 0 ? 'col-key' : ''}">${renderInlineCloze(c)}</td>`).join('')}</tr>`;
    }).join('');
    return `${head}<div class="s-body-center"><table class="acad-table flow-step"><thead><tr>${th}</tr></thead><tbody>${trs}</tbody></table></div>`;
  }

  if (layout === 'L08') {
    const vars = (s.variables || []).map((v) => `
      <div class="s-rule-thin flow-step">
        <div style="font-family:var(--font-serif); font-size:28px; font-weight:700; margin-bottom:8px;">${esc(v.symbol)}</div>
        <div class="s-body-dense">${renderInlineCloze(v.desc)}</div>
      </div>`).join('');
    return `${head}
      <div class="s-body-center" style="gap:40px;">
        <div class="flow-step" style="text-align:center; padding:44px 32px; background:var(--bg-subtle); border-top:2px solid var(--text-primary); border-bottom:1px solid var(--border-hairline);">
          <div style="font-family:var(--font-serif); font-size:56px; font-weight:700;">${esc(s.formula || '')}</div>
          <div style="font-size:23px; color:var(--accent); font-weight:700; margin-top:14px;">${esc(s.formulaSub || '')}</div>
        </div>
        <div style="display:grid; grid-template-columns:repeat(${Math.max((s.variables || []).length, 1)},1fr); gap:40px;">${vars}</div>
      </div>`;
  }

  if (layout === 'L10') {
    const imgSrc = s.imagePath || '';
    const notes = (s.annotations || []).map((a, i) => `
      <div class="s-rule-thin flow-step" style="padding-top:16px;">
        <div style="font-size:18px; font-weight:700; color:var(--text-muted);">0${i + 1} · ${esc(a.tag || '')}</div>
        <div style="font-size:24px; font-weight:800; margin:4px 0 6px;">${renderInlineCloze(a.head || '')}</div>
        <div class="s-body-dense" style="font-size:20px;">${renderInlineCloze(a.desc || '')}</div>
      </div>`).join('');
    return `${head}
      <div class="s-body-center">
        <div style="display:grid; grid-template-columns:1.25fr 0.75fr; gap:48px; align-items:center;">
          <figure class="figure-plate flow-step">
            <div class="figure-img-wrap"><img src="${esc(imgSrc)}" alt="${esc(s.caption || s.title || '')}" /></div>
            <figcaption class="figure-cap">${esc(s.caption || '')}</figcaption>
          </figure>
          <div style="display:flex; flex-direction:column; gap:20px;">${notes}</div>
        </div>
      </div>`;
  }

  if (layout === 'L10-sim') {
    const rawSimUrl = s.simUrl || s.simulatorUrl || s.simPath || s.src || '';
    const simSrc = withEmbedParam(rawSimUrl);
    const notes = (s.annotations || []).slice(0, 3).map((a, i) => `
      <div class="s-rule-thin flow-step" style="padding-top:16px;">
        <div style="font-size:18px; font-weight:700; color:var(--text-muted);">0${i + 1} · ${esc(a.tag || '')}</div>
        <div style="font-size:24px; font-weight:800; margin:4px 0 6px;">${renderInlineCloze(a.head || '')}</div>
        <div class="s-body-dense" style="font-size:20px;">${renderInlineCloze(a.desc || '')}</div>
      </div>`).join('');
    return `${head}
      <div class="s-body-center">
        <div style="display:grid; grid-template-columns:65fr 35fr; gap:40px; align-items:center;">
          <figure class="sim-plate flow-step">
            <div class="sim-frame-wrap">
              <iframe src="${esc(simSrc)}" title="${esc(s.caption || s.title || 'Interactive Lecture Simulator')}" loading="lazy" allow="fullscreen"></iframe>
            </div>
            ${s.caption ? `<figcaption class="figure-cap">${esc(s.caption)}</figcaption>` : ''}
          </figure>
          <div style="display:flex; flex-direction:column; gap:20px;">${notes}</div>
        </div>
      </div>`;
  }

  if (layout === 'L11') {
    return `${head}
      <div class="s-body-center" style="gap:40px;">
        <div class="q-band flow-step" style="padding:40px 44px;">
          <div class="q-tag">${esc(s.questionLabel || '생각해 볼 문제')}</div>
          <div class="q-text" style="font-size:38px; line-height:1.4;">${renderInlineCloze(s.question || '')}</div>
        </div>
        <div class="ans-band flow-step" style="padding:34px 44px;">
          <div style="font-size:18px; font-weight:700; color:var(--text-muted); margin-bottom:12px;">핵심 해설</div>
          <div style="font-size:28px; font-weight:700; line-height:1.48;">${renderInlineCloze(s.answer || '')}</div>
        </div>
      </div>`;
  }

  if (layout === 'L12') {
    const items = (s.items || []).map((t, i) => `
      <div class="flow-step" style="display:flex; align-items:baseline; gap:36px; padding:32px 0; border-top:${i === 0 ? '2px solid var(--text-primary)' : '1px solid var(--border-hairline)'}; ${i === s.items.length - 1 ? 'border-bottom:1px solid var(--border-hairline);' : ''}">
        <span style="font-size:36px; font-weight:800; color:var(--text-muted); font-variant-numeric:tabular-nums;">0${i + 1}</span>
        <span style="font-size:30px; font-weight:700; line-height:1.45;">${renderInlineCloze(t)}</span>
      </div>`).join('');
    return `${head}<div class="s-body-center">${items}</div>`;
  }

  return `${head}<div class="s-body-center"><div class="s-lead">${renderInlineCloze(s.body || '')}</div></div>`;
}

function buildHtml(deckPath, outPath) {
  const deck = JSON.parse(fs.readFileSync(deckPath, 'utf8'));
  const meta = deck.meta || {};
  const t = loadTokens(meta.colorScheme || 'ink-on-white');
  const slides = deck.slides || [];
  const verbosity = meta.verbosity || 'shorthand';
  const flow = meta.flow || 'step-reveal';

  const slidesHtml = slides.map((s, idx) => `
    <section class="slide ${idx === 0 ? 'active' : ''}" data-index="${idx}">
      <div class="m-logo"><span>${esc(meta.org || 'UNIV.')}</span><span class="sep">|</span><span class="dept">${esc(meta.dept || '')}</span></div>
      <div class="m-header-meta">${esc(meta.headerMeta || '')}</div>
      <div class="m-header-rule"></div>
      <div class="m-safe-box">${renderSlideBody(s, meta)}</div>
      <div class="m-footer-rule"></div>
      <div class="m-citation">${esc(meta.citation || '')}</div>
      <div class="m-page">${String(idx + 1).padStart(2, '0')} / ${String(slides.length).padStart(2, '0')}</div>
    </section>`).join('\n');

  const html = `<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>${esc(meta.title || 'Lecture Deck')}</title>
  <link rel="stylesheet" as="style" crossorigin href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css" />
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css" crossorigin="anonymous" />
  <script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js" crossorigin="anonymous"></script>
  <script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js" crossorigin="anonymous"></script>
  <style>
    :root {
      --bg-canvas: ${t.bgCanvas}; --bg-surface: ${t.bgSurface}; --bg-subtle: ${t.bgSubtle};
      --text-primary: ${t.textPrimary}; --text-secondary: ${t.textSecondary}; --text-muted: ${t.textMuted};
      --border-hairline: ${t.borderHairline}; --accent: ${t.accent}; --accent-soft: ${t.accentSoft};
      --question-bg: ${t.questionBg}; --question-border: ${t.questionBorder}; --question-text: ${t.questionText};
      --answer-bg: ${t.answerBg}; --answer-border: ${t.answerBorder};
      --font-sans: 'Pretendard Variable', 'Pretendard', -apple-system, BlinkMacSystemFont, sans-serif;
      --font-serif: 'Noto Serif KR', Georgia, serif;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    html, body { width: 100%; height: 100%; background: #0E1014; overflow: hidden; font-family: var(--font-sans); word-break: keep-all; }
    .deck-viewport { width: 100vw; height: 100vh; display: flex; align-items: center; justify-content: center; }
    .slide {
      display: none; position: relative; width: 1920px; height: 1080px;
      background: var(--bg-canvas); color: var(--text-primary);
      transform-origin: center center; overflow: hidden;
    }
    .slide.active { display: block; }
    .m-logo { position: absolute; left: 72px; top: 44px; width: 620px; height: 40px; display: flex; align-items: center; gap: 14px; font-size: 20px; font-weight: 700; color: var(--text-primary); }
    .m-logo .sep { color: var(--border-hairline); }
    .m-logo .dept { color: var(--text-muted); font-weight: 500; }
    .m-header-meta { position: absolute; right: 72px; top: 44px; width: 720px; height: 40px; display: flex; align-items: center; justify-content: flex-end; font-size: 19px; color: var(--text-muted); }
    .m-header-rule { position: absolute; left: 72px; right: 72px; top: 100px; height: 1px; background: var(--border-hairline); }
    .m-safe-box { position: absolute; left: 72px; top: 128px; width: 1776px; height: 850px; display: flex; flex-direction: column; overflow: hidden; }
    .m-footer-rule { position: absolute; left: 72px; right: 72px; top: 998px; height: 1px; background: var(--border-hairline); }
    .m-citation { position: absolute; left: 72px; top: 1012px; width: 1480px; height: 36px; display: flex; align-items: center; font-size: 17px; color: var(--text-muted); }
    .m-page { position: absolute; right: 72px; top: 1012px; width: 200px; height: 36px; display: flex; align-items: center; justify-content: flex-end; font-size: 18px; font-weight: 600; color: var(--text-muted); font-variant-numeric: tabular-nums; }
    .s-body-center { flex: 1; display: flex; flex-direction: column; justify-content: center; }
    .s-section-num { font-size: 20px; font-weight: 600; color: var(--text-muted); margin-bottom: 10px; }
    .s-title { font-size: 46px; font-weight: 800; line-height: 1.2; letter-spacing: -0.025em; margin-bottom: 20px; }
    .s-lead { font-size: 27px; line-height: 1.5; color: var(--text-secondary); }
    .s-body-dense { font-size: 21px; line-height: 1.48; color: var(--text-secondary); }
    .s-rule-top { border-top: 2px solid var(--text-primary); padding-top: 22px; }
    .s-rule-thin { border-top: 1px solid var(--border-hairline); padding-top: 20px; }
    .s-rule-accent { border-top: 2px solid var(--accent); padding-top: 22px; }
    .chain { display: flex; flex-wrap: wrap; align-items: center; gap: 16px; font-size: 26px; font-weight: 700; }
    .chain-node { border: 1px solid var(--border-hairline); background: var(--bg-subtle); padding: 14px 24px; }
    .chain-node.key { border-color: var(--accent); color: var(--accent); background: var(--accent-soft); }
    .chain-arrow { color: var(--text-muted); font-size: 24px; }
    .outline { list-style: none; display: flex; flex-direction: column; gap: 20px; }
    .outline > li { font-size: 26px; font-weight: 700; }
    .outline .sub { margin-top: 8px; padding-left: 22px; border-left: 1px solid var(--border-hairline); font-size: 21px; font-weight: 500; color: var(--text-secondary); }
    .acad-table { width: 100%; border-collapse: collapse; font-size: 23px; border-top: 2px solid var(--text-primary); border-bottom: 2px solid var(--text-primary); }
    .acad-table th { padding: 20px 18px; text-align: left; font-weight: 800; border-bottom: 1px solid var(--text-primary); }
    .acad-table td { padding: 22px 18px; border-bottom: 1px solid var(--border-hairline); color: var(--text-secondary); }
    .acad-table td.col-key { font-weight: 800; color: var(--text-primary); }
    .acad-table tr.row-hi { background: var(--accent-soft); }
    .acad-table tr.row-hi td.col-key { color: var(--accent); }
    .q-band { background: var(--question-bg); border-top: 2px solid var(--question-border); border-bottom: 1px solid var(--border-hairline); padding: 24px 32px; }
    .q-tag { font-size: 18px; font-weight: 700; color: var(--question-text); margin-bottom: 8px; }
    .q-text { font-size: 28px; font-weight: 700; line-height: 1.4; }
    .figure-plate { background: #FFFFFF; border: 1px solid var(--border-hairline); padding: 20px 20px 14px; display: flex; flex-direction: column; gap: 12px; }
    .figure-img-wrap { width: 100%; height: 500px; display: flex; align-items: center; justify-content: center; overflow: hidden; background: #FFFFFF; }
    .figure-img-wrap img { max-width: 100%; max-height: 100%; object-fit: contain; display: block; }
    .figure-cap { font-size: 16px; color: var(--text-muted); border-top: 1px solid var(--border-hairline); padding-top: 10px; line-height: 1.4; }
    .sim-plate { background: #FFFFFF; border: 1px solid var(--border-hairline); padding: 16px 16px 12px; display: flex; flex-direction: column; gap: 10px; }
    .sim-frame-wrap { width: 100%; height: 540px; background: #FFFFFF; overflow: hidden; border: 1px solid var(--border-hairline); }
    .sim-frame-wrap iframe { width: 100%; height: 100%; border: 0; display: block; }
    .katex-display { margin: 0.2em 0; }
    .ans-band { background: var(--answer-bg); border-top: 1px solid var(--text-primary); border-bottom: 1px solid var(--border-hairline); padding: 28px 32px; }
    .cloze { display: inline-block; border-bottom: 2px solid var(--accent); padding: 0 6px; font-weight: 800; color: var(--accent); }
    body[data-verbosity="cloze"] .cloze { color: transparent; background: var(--bg-subtle); min-width: 100px; text-align: center; cursor: pointer; }
    body[data-verbosity="cloze"] .cloze.revealed { color: var(--accent); background: transparent; }
    .flow-step { transition: opacity 0.35s ease, transform 0.35s ease; }
    .flow-hidden { opacity: 0; transform: translateY(18px); }
    .hud { position: fixed; bottom: 14px; right: 18px; display: flex; gap: 6px; opacity: 0.35; transition: opacity 0.2s; z-index: 50; }
    .hud:hover { opacity: 1; }
    .hud button { background: #18181B; color: #F4F4F5; border: 1px solid #3F3F46; padding: 5px 10px; font-size: 12px; cursor: pointer; }
    @media print {
      @page { size: 1920px 1080px; margin: 0; }
      html, body { background: #fff; overflow: visible; }
      .deck-viewport { display: block; width: auto; height: auto; }
      .slide { display: block !important; transform: none !important; page-break-after: always; break-after: page; }
      .flow-hidden { opacity: 1 !important; transform: none !important; }
      .hud { display: none !important; }
    }
  </style>
</head>
<body data-verbosity="${esc(verbosity)}" data-flow="${esc(flow)}">
  <div class="deck-viewport">${slidesHtml}</div>
  <div class="hud">
    <button onclick="prev()">←</button>
    <button onclick="next()">→</button>
    <button onclick="toggleCloze()">Cloze</button>
    <button onclick="window.print()">PDF</button>
  </div>
  <script>
    const slides = Array.from(document.querySelectorAll('.slide'));
    let cur = 0;
    function fit() {
      const scale = Math.min(window.innerWidth / 1920, window.innerHeight / 1080);
      slides.forEach((s) => { s.style.transform = 'scale(' + scale + ')'; });
    }
    function fitSafeBox(slide) {
      const box = slide && slide.querySelector('.m-safe-box');
      if (!box) return;
      const wasHidden = !slide.classList.contains('active');
      const prevDisplay = slide.style.display;
      const prevVis = slide.style.visibility;
      const prevPos = slide.style.position;
      if (wasHidden) {
        slide.style.visibility = 'hidden';
        slide.style.display = 'block';
        slide.style.position = 'absolute';
      }

      // Reset any previous zoom before re-measuring
      box.style.zoom = '';
      const textEls = Array.from(box.querySelectorAll('div, p, li, span, td, th, figcaption'));
      textEls.forEach((el) => {
        if (!el.dataset.origFontSize) {
          const fs = parseFloat(getComputedStyle(el).fontSize);
          if (fs) el.dataset.origFontSize = String(fs);
        } else {
          el.style.fontSize = el.dataset.origFontSize + 'px';
        }
      });

      const MIN_FONT_PX = 18;
      let scale = 1.0;
      while (box.scrollHeight > box.clientHeight + 1 && scale > 0.65) {
        scale = Math.max(0.65, +(scale - 0.04).toFixed(2));
        textEls.forEach((el) => {
          const orig = parseFloat(el.dataset.origFontSize);
          if (!orig || orig <= MIN_FONT_PX) return;
          const nextSize = Math.max(MIN_FONT_PX, +(orig * scale).toFixed(1));
          el.style.fontSize = nextSize + 'px';
        });
      }

      if (box.scrollHeight > box.clientHeight + 1) {
        const ratio = Math.max(0.65, (box.clientHeight - 2) / box.scrollHeight);
        box.style.zoom = String(+ratio.toFixed(3));
      }

      if (wasHidden) {
        slide.style.display = prevDisplay;
        slide.style.visibility = prevVis;
        slide.style.position = prevPos;
      }
    }
    function fitAllSafeBoxes() {
      slides.forEach((s) => fitSafeBox(s));
    }
    function initMathAndFit() {
      if (typeof renderMathInElement === 'function') {
        renderMathInElement(document.body, {
          delimiters: [
            { left: '$$', right: '$$', display: true },
            { left: '$', right: '$', display: false }
          ],
          throwOnError: false
        });
      }
      fitAllSafeBoxes();
    }
    function show(i) {
      cur = Math.max(0, Math.min(slides.length - 1, i));
      slides.forEach((s, idx) => s.classList.toggle('active', idx === cur));
      fitSafeBox(slides[cur]);
    }
    function next() {
      const hidden = slides[cur].querySelector('.flow-hidden');
      if (hidden) { hidden.classList.remove('flow-hidden'); return; }
      show(cur + 1);
    }
    function prev() { show(cur - 1); }
    function toggleCloze() {
      document.body.dataset.verbosity = document.body.dataset.verbosity === 'cloze' ? 'shorthand' : 'cloze';
    }
    document.addEventListener('click', (e) => {
      if (e.target.classList.contains('cloze')) { e.target.classList.toggle('revealed'); }
    });
    window.addEventListener('keydown', (e) => {
      if (e.key === 'ArrowRight' || e.key === ' ') { e.preventDefault(); next(); }
      if (e.key === 'ArrowLeft') { e.preventDefault(); prev(); }
    });
    window.addEventListener('resize', fit);
    window.addEventListener('DOMContentLoaded', initMathAndFit);
    window.addEventListener('load', initMathAndFit);
    if (document.fonts && document.fonts.ready) {
      document.fonts.ready.then(fitAllSafeBoxes);
    }
    fit();
    fitAllSafeBoxes();
  </script>
</body>
</html>`;

  fs.mkdirSync(path.dirname(path.resolve(outPath)), { recursive: true });
  fs.writeFileSync(outPath, html, 'utf8');
  console.log(`HTML built successfully: ${outPath} (${slides.length} slides)`);
}

const { deckPath, outPath } = parseArgs();
buildHtml(deckPath, outPath);
