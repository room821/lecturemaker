#!/usr/bin/env node
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const ROOT_DIR = path.resolve(__dirname, "..");

function parseArgs(argv) {
  const args = { input: null, out: null, theme: null };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === "--out" || a === "-o") {
      args.out = argv[++i];
    } else if (a === "--theme" || a === "-t") {
      args.theme = argv[++i];
    } else if (a === "--help" || a === "-h") {
      console.log(
        "Usage: node scripts/build_sim.mjs <labs/name.lab.js> [--out outputs/name.html] [--theme scientific-bright]"
      );
      process.exit(0);
    } else if (!args.input) {
      args.input = a;
    }
  }
  return args;
}

function validateLab(lab, inputPath) {
  const errors = [];
  if (!lab || typeof lab !== "object") {
    throw new Error(`Module ${inputPath} must export a default object.`);
  }
  if (!lab.meta || typeof lab.meta !== "object") {
    errors.push("Missing required object: meta");
  } else {
    for (const k of ["id", "title", "subject"]) {
      if (!lab.meta[k] || typeof lab.meta[k] !== "string") {
        errors.push(`Missing or invalid meta.${k}`);
      }
    }
  }
  if (!Array.isArray(lab.controls) || lab.controls.length === 0) {
    errors.push("controls must be a non-empty array");
  } else {
    const allowed = new Set(["range", "toggle", "select"]);
    lab.controls.forEach((c, idx) => {
      if (!c.id || !c.label || !allowed.has(c.type) || c.value === undefined) {
        errors.push(`Invalid control at index ${idx} (requires id, type, label, value)`);
      }
    });
  }
  if (typeof lab.mount !== "function") errors.push("Missing required function: mount(stageEl, api)");
  if (typeof lab.update !== "function") errors.push("Missing required function: update(stageEl, state, tokens, api)");
  if (typeof lab.metrics !== "function") errors.push("Missing required function: metrics(state)");
  if (lab.missions && !Array.isArray(lab.missions)) errors.push("missions must be an array");

  if (errors.length > 0) {
    throw new Error(`Lab validation failed for ${inputPath}:\n  - ${errors.join("\n  - ")}`);
  }
}

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function transformLabSource(rawSource) {
  // Reject external imports to guarantee self-contained standalone HTML
  if (/^\s*import\s+/m.test(rawSource)) {
    throw new Error("Standalone .lab.js modules must not contain external `import` statements.");
  }
  if (!/export\s+default\s+/.test(rawSource)) {
    throw new Error("Lab module must contain `export default { ... }`.");
  }
  const transformed = rawSource.replace(/export\s+default\s+/, "const LAB = ");
  // Syntax check before embedding
  try {
    new Function(`${transformed}\nreturn LAB;`);
  } catch (err) {
    throw new Error(`Syntax error in transformed lab module: ${err.message}`);
  }
  // Prevent accidental closing </script> inside inline script
  return transformed.replace(/<\/script>/gi, "<\\/script>");
}

function buildHtml({ lab, labScript, themes, defaultTheme }) {
  const themeButtons = Object.entries(themes)
    .map(
      ([key, val]) =>
        `<button class="tab-btn${key === defaultTheme ? " active" : ""}" data-theme="${escapeHtml(key)}">${escapeHtml(val.label || key)}</button>`
    )
    .join("\n        ");

  const themesJson = JSON.stringify(themes, null, 2).replace(/<\/script>/gi, "<\\/script>");

  return `<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>${escapeHtml(lab.meta.title)} — LectureSimulator</title>
  <link rel="stylesheet" as="style" crossorigin href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css" />
  <style>
    :root {
      --bg-canvas: #FFFFFF;
      --bg-panel: #F8FAFC;
      --bg-subtle: #F1F5F9;
      --text-primary: #0F172A;
      --text-secondary: #334155;
      --text-muted: #64748B;
      --border: #E2E8F0;
      --series-primary: #2563EB;
      --series-secondary: #64748B;
      --series-highlight: #E11D48;
      --series-fill-soft: rgba(37, 99, 235, 0.14);
      --mission-done: #059669;
      --font-sans: 'Pretendard Variable', 'Pretendard', -apple-system, BlinkMacSystemFont, sans-serif;
      --font-mono: ui-monospace, SFMono-Regular, Menlo, monospace;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: var(--font-sans);
      background: var(--bg-canvas);
      color: var(--text-primary);
      min-height: 100vh;
      display: flex;
      flex-direction: column;
      word-break: keep-all;
    }

    .topbar {
      display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px;
      padding: 10px 24px; border-bottom: 1px solid var(--border); background: var(--bg-panel);
    }
    .topbar-left { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
    .brand-tag {
      font-size: 11px; font-weight: 800; letter-spacing: 0.06em; text-transform: uppercase;
      border: 1px solid var(--text-primary); padding: 2px 7px;
    }
    .lab-id-tag { font-family: var(--font-mono); font-size: 11.5px; color: var(--text-muted); }
    .tab-group { display: flex; gap: 5px; flex-wrap: wrap; }
    .tab-btn {
      background: transparent; border: 1px solid var(--border); color: var(--text-secondary);
      padding: 5px 10px; font-size: 12px; font-weight: 600; cursor: pointer; font-family: inherit;
    }
    .tab-btn:hover { border-color: var(--text-primary); }
    .tab-btn.active { background: var(--text-primary); color: var(--bg-canvas); border-color: var(--text-primary); }

    .shell {
      flex: 1; max-width: 1400px; width: 100%; margin: 0 auto; padding: 20px 24px 36px;
      display: grid; grid-template-columns: minmax(0, 1fr) 360px; gap: 22px; align-items: start;
    }
    @media (max-width: 960px) {
      .shell { grid-template-columns: 1fr; padding: 14px 14px 28px; gap: 16px; }
      .topbar { padding: 10px 14px; }
    }

    .lab-head {
      grid-column: 1 / -1; border-bottom: 2px solid var(--text-primary); padding-bottom: 12px;
      display: flex; justify-content: space-between; align-items: flex-end; flex-wrap: wrap; gap: 12px;
    }
    .lab-subject { font-size: 12px; font-weight: 700; color: var(--text-muted); margin-bottom: 4px; }
    .lab-title { font-size: 22px; font-weight: 800; letter-spacing: -0.02em; }
    .lab-summary { font-size: 13.5px; color: var(--text-secondary); margin-top: 4px; line-height: 1.45; }
    .head-actions { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
    .engine-badge { font-family: var(--font-mono); font-size: 11px; color: var(--text-muted); border: 1px solid var(--border); padding: 3px 8px; }

    .stage-col { display: flex; flex-direction: column; gap: 14px; min-width: 0; }
    .metrics-strip { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 10px; }
    .metric-box {
      background: var(--bg-panel); border: 1px solid var(--border); border-top: 2px solid var(--text-primary);
      padding: 10px 12px;
    }
    .metric-box.hi { border-top-color: var(--series-primary); }
    .metric-box .ml { font-size: 11px; color: var(--text-muted); font-weight: 600; }
    .metric-box .mv { font-size: 20px; font-weight: 800; font-variant-numeric: tabular-nums; margin-top: 2px; }
    .metric-box.hi .mv { color: var(--series-primary); }

    .stage-frame {
      background: var(--bg-canvas); border: 1px solid var(--border);
      width: 100%; height: clamp(340px, 56vh, 520px);
      position: relative; overflow: hidden;
      display: flex; align-items: center; justify-content: center;
    }
    .stage-citation {
      font-size: 12px; color: var(--text-muted);
      display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap;
    }

    .panel {
      background: var(--bg-panel); border: 1px solid var(--border); padding: 16px;
      display: flex; flex-direction: column; gap: 16px;
    }
    .panel-sec-title {
      font-size: 11px; font-weight: 800; color: var(--text-muted);
      letter-spacing: 0.06em; text-transform: uppercase; border-bottom: 1px solid var(--border);
      padding-bottom: 6px; margin-bottom: 10px;
    }
    .ctrl-item { margin-bottom: 12px; }
    .ctrl-item:last-child { margin-bottom: 0; }
    .ctrl-row { display: flex; justify-content: space-between; align-items: center; font-size: 13px; font-weight: 700; margin-bottom: 5px; gap: 8px; }
    .ctrl-val { font-family: var(--font-mono); color: var(--series-primary); white-space: nowrap; }
    input[type="range"] { width: 100%; accent-color: var(--series-primary); cursor: pointer; }
    select.ctrl-select {
      width: 100%; padding: 6px 8px; border: 1px solid var(--border); background: var(--bg-canvas);
      color: var(--text-primary); font-family: inherit; font-size: 13px; font-weight: 600;
    }
    .toggle-btn {
      width: 100%; padding: 7px 10px; border: 1px solid var(--border); background: var(--bg-canvas);
      color: var(--text-primary); font-family: inherit; font-size: 12.5px; font-weight: 700; cursor: pointer; text-align: left;
      display: flex; justify-content: space-between; align-items: center;
    }
    .toggle-btn.on { border-color: var(--series-highlight); color: var(--series-highlight); }

    .preset-row { display: flex; flex-wrap: wrap; gap: 6px; }
    .preset-btn {
      background: var(--bg-canvas); border: 1px solid var(--border); color: var(--text-primary);
      padding: 5px 9px; font-size: 12px; font-weight: 600; cursor: pointer; font-family: inherit;
    }
    .preset-btn:hover { border-color: var(--text-primary); }

    .mission-item {
      font-size: 12.5px; line-height: 1.45; padding: 9px 11px;
      border: 1px solid var(--border); background: var(--bg-canvas);
      display: flex; gap: 8px; align-items: flex-start; margin-bottom: 8px;
    }
    .mission-item:last-child { margin-bottom: 0; }
    .mission-item.done { border-color: var(--mission-done); }
    .mission-mark { font-weight: 800; color: var(--text-muted); flex-shrink: 0; }
    .mission-item.done .mission-mark { color: var(--mission-done); }

    .color-custom-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-bottom: 8px; }
    .color-pick-item {
      display: flex; align-items: center; justify-content: space-between; gap: 6px;
      background: var(--bg-canvas); border: 1px solid var(--border); padding: 4px 8px; font-size: 11.5px; font-weight: 600;
    }
    .color-pick-item input[type="color"] { width: 22px; height: 20px; border: none; background: transparent; cursor: pointer; padding: 0; }

    /* ── ?embed=1 Compact Mode for lecture-maker Slide Iframes ── */
    body.embed-mode { min-height: 100vh; height: 100vh; overflow: hidden; }
    body.embed-mode .topbar,
    body.embed-mode .lab-subject,
    body.embed-mode .lab-summary,
    body.embed-mode .engine-badge,
    body.embed-mode .stage-citation,
    body.embed-mode .panel-sec-missions,
    body.embed-mode .panel-sec-colors { display: none !important; }
    body.embed-mode .shell {
      height: 100vh; max-width: none; padding: 10px 14px; gap: 10px;
      grid-template-columns: 1fr; grid-template-rows: auto 1fr auto;
    }
    body.embed-mode .lab-head { border-bottom-width: 1px; padding-bottom: 6px; align-items: center; }
    body.embed-mode .lab-title { font-size: 16px; }
    body.embed-mode .stage-col { min-height: 0; height: 100%; gap: 8px; }
    body.embed-mode .metrics-strip { grid-template-columns: repeat(auto-fit, minmax(110px, 1fr)); gap: 6px; }
    body.embed-mode .metric-box { padding: 5px 9px; }
    body.embed-mode .metric-box .mv { font-size: 15px; }
    body.embed-mode .stage-frame { flex: 1; height: auto; min-height: 200px; }
    body.embed-mode .panel {
      padding: 8px 12px; gap: 8px; flex-direction: row; flex-wrap: wrap; align-items: center; justify-content: space-between;
    }
    body.embed-mode .panel-sec-title { display: none; }
    body.embed-mode .panel-sec-controls { flex: 1; min-width: 260px; }
    body.embed-mode #controlsHost { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; }
    body.embed-mode .ctrl-item { margin-bottom: 0; flex: 1; min-width: 150px; }
    body.embed-mode .ctrl-row { font-size: 11.5px; margin-bottom: 2px; }
    body.embed-mode .panel-sec-presets { flex-shrink: 0; }
  </style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-left">
      <span class="brand-tag">LectureSimulator</span>
      <span class="lab-id-tag">${escapeHtml(lab.meta.id)}</span>
    </div>
    <div class="tab-group" id="themeTabs">
      ${themeButtons}
    </div>
  </header>

  <main class="shell">
    <div class="lab-head">
      <div>
        <div class="lab-subject" id="labSubject"></div>
        <h1 class="lab-title" id="labTitle"></h1>
        <div class="lab-summary" id="labSummary"></div>
      </div>
      <div class="head-actions">
        <span class="engine-badge" id="labEngine"></span>
        <button class="preset-btn" id="btnPlayPause">⏸ 일시정지</button>
        <button class="preset-btn" id="btnSnapshot">스냅샷 저장</button>
        <button class="preset-btn" id="btnReset">↺ 초기화</button>
      </div>
    </div>

    <div class="stage-col">
      <div class="metrics-strip" id="metricsStrip"></div>
      <div class="stage-frame" id="stageFrame"></div>
      <div class="stage-citation">
        <span id="labCitation"></span>
        <span>Thin Academic Shell · Standalone Build</span>
      </div>
    </div>

    <aside class="panel">
      <div class="panel-sec-controls">
        <div class="panel-sec-title">파라미터 조작 (Controls)</div>
        <div id="controlsHost"></div>
      </div>
      <div class="panel-sec-presets" id="presetsSection">
        <div class="panel-sec-title">수업 프리셋 (Presets)</div>
        <div class="preset-row" id="presetsHost"></div>
      </div>
      <div class="panel-sec-missions" id="missionsSection">
        <div class="panel-sec-title">학생 탐구 미션 (Auto-Check)</div>
        <div id="missionsHost"></div>
      </div>
      <div class="panel-sec-colors">
        <div class="panel-sec-title">내 컬러 커스텀 (자동 저장)</div>
        <div class="color-custom-grid">
          <label class="color-pick-item"><span>배경</span><input type="color" id="pickBg" /></label>
          <label class="color-pick-item"><span>주 데이터</span><input type="color" id="pickPri" /></label>
          <label class="color-pick-item"><span>강조/대비</span><input type="color" id="pickHi" /></label>
          <label class="color-pick-item"><span>미션 완료</span><input type="color" id="pickDone" /></label>
        </div>
        <div style="display:flex; gap:6px;">
          <button class="preset-btn" id="btnCopyTheme" style="flex:1;">테마 JSON 복사</button>
          <button class="preset-btn" id="btnResetTheme">기본값</button>
        </div>
      </div>
    </aside>
  </main>

  <script>
    const THEMES = ${themesJson};
    const DEFAULT_THEME = ${JSON.stringify(defaultTheme)};

    // ── Bundled Lab Module ──
    ${labScript}

    // ── Thin Academic Shell Runtime ──
    const params = new URLSearchParams(window.location.search);
    if (params.get("embed") === "1") {
      document.body.classList.add("embed-mode");
    }

    let isPlaying = true;
    let state = {};
    let currentTokens = { ...THEMES[DEFAULT_THEME] };
    let resizeObservers = [];
    const stageFrame = document.getElementById("stageFrame");

    function hexToSoftFill(hex) {
      const h = hex.replace("#", "");
      const r = parseInt(h.slice(0, 2), 16);
      const g = parseInt(h.slice(2, 4), 16);
      const b = parseInt(h.slice(4, 6), 16);
      return \`rgba(\${r}, \${g}, \${b}, 0.16)\`;
    }

    const api = {
      getState() { return state; },
      setState(partial) {
        Object.assign(state, partial);
        renderControls();
        LAB.update(stageFrame, state, currentTokens, api);
        refreshReadouts();
      },
      getTokens() { return currentTokens; },
      isPlaying() { return isPlaying; },
      refreshReadouts() { refreshReadouts(); },
      onResize(cb) {
        const emit = () => {
          const rect = stageFrame.getBoundingClientRect();
          if (rect.width > 0 && rect.height > 0) {
            cb({ width: rect.width, height: rect.height, dpr: Math.min(window.devicePixelRatio || 1, 2) });
          }
        };
        if (typeof ResizeObserver !== "undefined") {
          const ro = new ResizeObserver(emit);
          ro.observe(stageFrame);
          resizeObservers.push(ro);
        } else {
          window.addEventListener("resize", emit);
        }
        requestAnimationFrame(emit);
      }
    };

    function applyTokens(t) {
      currentTokens = { ...t };
      const r = document.documentElement.style;
      const map = {
        "--bg-canvas": t.bgCanvas,
        "--bg-panel": t.bgPanel,
        "--bg-subtle": t.bgSubtle,
        "--text-primary": t.textPrimary,
        "--text-secondary": t.textSecondary,
        "--text-muted": t.textMuted,
        "--border": t.border,
        "--series-primary": t.seriesPrimary,
        "--series-secondary": t.seriesSecondary,
        "--series-highlight": t.seriesHighlight,
        "--series-fill-soft": t.seriesFillSoft,
        "--mission-done": t.missionDone
      };
      Object.entries(map).forEach(([k, v]) => r.setProperty(k, v));
      document.getElementById("pickBg").value = t.bgCanvas;
      document.getElementById("pickPri").value = t.seriesPrimary;
      document.getElementById("pickHi").value = t.seriesHighlight;
      document.getElementById("pickDone").value = t.missionDone;
      if (Object.keys(state).length) {
        LAB.update(stageFrame, state, currentTokens, api);
      }
    }

    function applyTheme(key, persist = true) {
      if (!THEMES[key]) key = DEFAULT_THEME;
      document.querySelectorAll("#themeTabs .tab-btn").forEach((b) =>
        b.classList.toggle("active", b.dataset.theme === key)
      );
      applyTokens({ ...THEMES[key] });
      if (persist) {
        try { localStorage.setItem("lectureSimTheme", JSON.stringify({ key, tokens: currentTokens })); } catch {}
      }
    }

    function onCustomColorChange() {
      const bg = document.getElementById("pickBg").value;
      const pri = document.getElementById("pickPri").value;
      const hi = document.getElementById("pickHi").value;
      const done = document.getElementById("pickDone").value;
      const r = parseInt(bg.slice(1, 3), 16);
      const g = parseInt(bg.slice(3, 5), 16);
      const b = parseInt(bg.slice(5, 7), 16);
      const isDark = 0.299 * r + 0.587 * g + 0.114 * b < 128;
      const custom = {
        ...currentTokens,
        bgCanvas: bg,
        bgPanel: isDark ? "#162033" : "#F8FAFC",
        bgSubtle: isDark ? "#1E293B" : "#F1F5F9",
        textPrimary: isDark ? "#F8FAFC" : "#0F172A",
        textSecondary: isDark ? "#CBD5E1" : "#334155",
        textMuted: isDark ? "#94A3B8" : "#64748B",
        border: isDark ? "#2B3A52" : "#E2E8F0",
        seriesPrimary: pri,
        seriesHighlight: hi,
        seriesFillSoft: hexToSoftFill(pri),
        missionDone: done
      };
      document.querySelectorAll("#themeTabs .tab-btn").forEach((x) => x.classList.remove("active"));
      applyTokens(custom);
      try { localStorage.setItem("lectureSimTheme", JSON.stringify({ key: "custom", tokens: custom })); } catch {}
    }

    function refreshReadouts() {
      const items = LAB.metrics(state) || [];
      document.getElementById("metricsStrip").innerHTML = items
        .map((m) => \`<div class="metric-box \${m.hi || m.highlight ? "hi" : ""}"><div class="ml">\${m.label}</div><div class="mv">\${m.value}</div></div>\`)
        .join("");

      const missions = LAB.missions || [];
      document.getElementById("missionsSection").style.display = missions.length ? "" : "none";
      document.getElementById("missionsHost").innerHTML = missions
        .map((m) => {
          const ok = Boolean(m.check.call(LAB, state));
          return \`<div class="mission-item \${ok ? "done" : ""}"><span class="mission-mark">\${ok ? "✓" : "○"}</span><span>\${m.prompt}</span></div>\`;
        })
        .join("");
    }

    function renderControls() {
      const host = document.getElementById("controlsHost");
      host.innerHTML = LAB.controls
        .map((c) => {
          if (c.type === "select") {
            return \`<div class="ctrl-item"><div class="ctrl-row"><span>\${c.label}</span></div><select class="ctrl-select" data-cid="\${c.id}">\${(c.options || []).map((o) => {
              const [val, lbl] = o.includes(":") ? o.split(":") : [o, o];
              return \`<option value="\${val}" \${state[c.id] === val ? "selected" : ""}>\${lbl}</option>\`;
            }).join("")}</select></div>\`;
          }
          if (c.type === "toggle") {
            return \`<div class="ctrl-item"><button class="toggle-btn \${state[c.id] ? "on" : ""}" data-tid="\${c.id}"><span>\${c.label}</span><span>\${state[c.id] ? "ON" : "OFF"}</span></button></div>\`;
          }
          return \`<div class="ctrl-item"><div class="ctrl-row"><span>\${c.label}</span><span class="ctrl-val" id="val-\${c.id}">\${state[c.id]} \${c.unit || ""}</span></div><input type="range" min="\${c.min}" max="\${c.max}" step="\${c.step}" value="\${state[c.id]}" data-cid="\${c.id}"/></div>\`;
        })
        .join("");

      host.querySelectorAll("input[data-cid]").forEach((inp) =>
        inp.addEventListener("input", () => {
          const cid = inp.dataset.cid;
          state[cid] = Number(inp.value);
          const c = LAB.controls.find((x) => x.id === cid);
          document.getElementById(\`val-\${cid}\`).textContent = \`\${state[cid]} \${c.unit || ""}\`;
          LAB.update(stageFrame, state, currentTokens, api);
          refreshReadouts();
        })
      );
      host.querySelectorAll("select[data-cid]").forEach((sel) =>
        sel.addEventListener("change", () => {
          state[sel.dataset.cid] = sel.value;
          LAB.update(stageFrame, state, currentTokens, api);
          refreshReadouts();
        })
      );
      host.querySelectorAll("button[data-tid]").forEach((btn) =>
        btn.addEventListener("click", () => {
          const tid = btn.dataset.tid;
          state[tid] = !state[tid];
          renderControls();
          LAB.update(stageFrame, state, currentTokens, api);
          refreshReadouts();
        })
      );

      const presets = LAB.presets || [];
      document.getElementById("presetsSection").style.display = presets.length ? "" : "none";
      const pHost = document.getElementById("presetsHost");
      pHost.innerHTML = presets.map((p, i) => \`<button class="preset-btn" data-pidx="\${i}">\${p.label}</button>\`).join("");
      pHost.querySelectorAll("[data-pidx]").forEach((btn) =>
        btn.addEventListener("click", () => {
          Object.assign(state, presets[Number(btn.dataset.pidx)].values);
          renderControls();
          LAB.update(stageFrame, state, currentTokens, api);
          refreshReadouts();
        })
      );
    }

    function cleanupObservers() {
      resizeObservers.forEach((ro) => ro.disconnect());
      resizeObservers = [];
    }

    function bootLab() {
      if (typeof LAB.unmount === "function") LAB.unmount();
      cleanupObservers();
      state = {};
      LAB.controls.forEach((c) => { state[c.id] = c.value; });
      document.getElementById("labSubject").textContent = LAB.meta.subject || "";
      document.getElementById("labTitle").textContent = LAB.meta.title || "";
      document.getElementById("labSummary").textContent = LAB.meta.summary || "";
      document.getElementById("labEngine").textContent = LAB.meta.engine || "Interactive Lab";
      document.getElementById("labCitation").textContent = LAB.meta.citation || "";
      renderControls();
      LAB.mount(stageFrame, api);
      refreshReadouts();
    }

    ["pickBg", "pickPri", "pickHi", "pickDone"].forEach((id) =>
      document.getElementById(id).addEventListener("input", onCustomColorChange)
    );
    document.getElementById("btnCopyTheme").addEventListener("click", async (e) => {
      try { await navigator.clipboard.writeText(JSON.stringify(currentTokens, null, 2)); } catch {}
      const orig = e.target.textContent;
      e.target.textContent = "✓ 복사됨";
      setTimeout(() => { e.target.textContent = orig; }, 1400);
    });
    document.getElementById("btnResetTheme").addEventListener("click", () => applyTheme(DEFAULT_THEME));
    document.querySelectorAll("#themeTabs .tab-btn").forEach((b) =>
      b.addEventListener("click", () => applyTheme(b.dataset.theme))
    );
    document.getElementById("btnReset").addEventListener("click", () => bootLab());
    document.getElementById("btnPlayPause").addEventListener("click", (e) => {
      isPlaying = !isPlaying;
      e.target.textContent = isPlaying ? "⏸ 일시정지" : "▶ 재생";
    });
    document.getElementById("btnSnapshot").addEventListener("click", () => {
      const canvas = stageFrame.querySelector("canvas");
      if (canvas) {
        const a = document.createElement("a");
        a.download = \`\${LAB.meta.id}-snapshot.png\`;
        a.href = canvas.toDataURL("image/png");
        a.click();
      } else {
        const svg = stageFrame.querySelector("svg");
        if (!svg) return;
        const blob = new Blob([svg.outerHTML], { type: "image/svg+xml" });
        const a = document.createElement("a");
        a.download = \`\${LAB.meta.id}-snapshot.svg\`;
        a.href = URL.createObjectURL(blob);
        a.click();
      }
    });

    // Theme initialization: URL ?theme= > localStorage > default
    const urlTheme = params.get("theme");
    if (urlTheme && THEMES[urlTheme]) {
      applyTheme(urlTheme, false);
    } else {
      try {
        const saved = JSON.parse(localStorage.getItem("lectureSimTheme") || "null");
        if (saved?.tokens) {
          if (saved.key && THEMES[saved.key]) {
            document.querySelectorAll("#themeTabs .tab-btn").forEach((b) =>
              b.classList.toggle("active", b.dataset.theme === saved.key)
            );
          } else {
            document.querySelectorAll("#themeTabs .tab-btn").forEach((b) => b.classList.remove("active"));
          }
          applyTokens(saved.tokens);
        } else {
          applyTheme(DEFAULT_THEME, false);
        }
      } catch {
        applyTheme(DEFAULT_THEME, false);
      }
    }

    bootLab();
  </script>
</body>
</html>
`;
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  if (!args.input) {
    console.error("Error: missing input .lab.js path.");
    console.error("Usage: node scripts/build_sim.mjs labs/<name>.lab.js [--out outputs/<name>.html]");
    process.exit(1);
  }

  const inputAbs = path.resolve(process.cwd(), args.input);
  if (!fs.existsSync(inputAbs)) {
    console.error(`Error: input file not found: ${inputAbs}`);
    process.exit(1);
  }

  const tokensPath = path.join(ROOT_DIR, "catalogs", "sim-tokens.json");
  const tokensData = JSON.parse(fs.readFileSync(tokensPath, "utf8"));
  const defaultTheme = args.theme && tokensData.themes[args.theme] ? args.theme : tokensData.defaultTheme;

  const mod = await import(pathToFileURL(inputAbs).href);
  const lab = mod.default;
  validateLab(lab, args.input);

  const rawSource = fs.readFileSync(inputAbs, "utf8");
  const labScript = transformLabSource(rawSource);

  const outRel = args.out || path.join("outputs", `${lab.meta.id}.html`);
  const outAbs = path.resolve(process.cwd(), outRel);
  fs.mkdirSync(path.dirname(outAbs), { recursive: true });

  const html = buildHtml({
    lab,
    labScript,
    themes: tokensData.themes,
    defaultTheme
  });

  fs.writeFileSync(outAbs, html, "utf8");
  const sizeKb = (Buffer.byteLength(html, "utf8") / 1024).toFixed(1);
  console.log(
    `[OK] Built ${lab.meta.id} (${lab.controls.length} controls, ${(lab.missions || []).length} missions) -> ${outRel} (${sizeKb} KB)`
  );
}

main().catch((err) => {
  console.error(`[ERROR] ${err.message}`);
  process.exit(1);
});
