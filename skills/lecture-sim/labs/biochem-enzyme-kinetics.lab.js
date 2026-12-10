export default {
  meta: {
    id: "biochem-enzyme-kinetics",
    title: "효소–기질 분자 도킹 & 경쟁적 저해 시뮬레이터",
    subject: "생화학 I · Ch. 6 효소 반응 속도론",
    engine: "Canvas 2D 실시간 활성부위 도킹 물리",
    summary: "기질 [S]와 경쟁적 저해제 [I]가 4개 효소 활성부위에 실제로 결합·전환·차단되는 과정과 Michaelis–Menten 곡선 변화를 동시에 관찰합니다.",
    citation: "v₀ = (Vmax · [S]) / (Km(1 + [I]/Ki) + [S]),  Vmax = 100 μM/s,  Ki = 15 mM"
  },

  controls: [
    { id: "S", type: "range", label: "기질 농도 [S]", min: 0, max: 100, step: 2, value: 20, unit: "mM" },
    { id: "I", type: "range", label: "경쟁적 저해제 [I]", min: 0, max: 60, step: 2, value: 0, unit: "mM" },
    { id: "Km", type: "range", label: "고유 Km (친화도 역수)", min: 5, max: 40, step: 1, value: 20, unit: "mM" }
  ],

  presets: [
    { label: "저해 없음 ([S]=Km)", values: { S: 20, I: 0, Km: 20 } },
    { label: "경쟁적 저해 ([I]=30)", values: { S: 20, I: 30, Km: 20 } },
    { label: "고농도 기질로 극복", values: { S: 96, I: 30, Km: 20 } }
  ],

  calc(st) {
    const Vmax = 100;
    const Ki = 15;
    const kmApp = st.Km * (1 + st.I / Ki);
    const v0 = st.S === 0 ? 0 : (Vmax * st.S) / (kmApp + st.S);
    return { Vmax, Ki, kmApp, v0 };
  },

  metrics(st) {
    const { kmApp, v0 } = this.calc(st);
    const products = this._productCount || 0;
    const blocked = this._blockedCount || 0;
    return [
      { label: "초기 반응속도 v₀", value: `${v0.toFixed(1)} μM/s`, hi: true },
      { label: "겉보기 Km", value: `${kmApp.toFixed(1)} mM` },
      { label: "생성물 전환 (◆)", value: `${products}회` },
      { label: "활성부위 차단 반사", value: `${blocked}회` }
    ];
  },

  missions: [
    {
      id: "m1",
      prompt: "[I] = 0 상태에서 기질 [S]를 조절해 v₀를 Vmax의 50% (50.0 μM/s, 즉 [S] = Km)에 맞추세요.",
      check(st) {
        const { v0 } = this.calc(st);
        return st.I === 0 && Math.abs(v0 - 50) < 0.6;
      }
    },
    {
      id: "m2",
      prompt: "경쟁적 저해제 [I] ≥ 30 mM에서 기질 [S]를 늘려 v₀ ≥ 60 μM/s로 회복시키세요.",
      check(st) {
        const { v0 } = this.calc(st);
        return st.I >= 30 && v0 >= 60;
      }
    },
    {
      id: "m3",
      prompt: "효소 활성부위에서 기질이 생성물(◆)로 5회 이상 촉매 전환되는 과정을 관찰하세요.",
      check() {
        return (this._productCount || 0) >= 5;
      }
    }
  ],

  _raf: null,
  _canvas: null,
  _api: null,
  _width: 800,
  _height: 460,
  _dpr: 1,
  _lastTs: 0,
  _lastReadoutTs: 0,
  _productCount: 0,
  _blockedCount: 0,
  _particles: [],
  _products: [],
  _flashes: [],
  _enzymes: [],

  _initEnzymes() {
    // Normalized positions inside the reaction chamber [0..1]
    const coords = [
      { nx: 0.28, ny: 0.30, angle: 0 },
      { nx: 0.72, ny: 0.30, angle: Math.PI },
      { nx: 0.28, ny: 0.72, angle: 0 },
      { nx: 0.72, ny: 0.72, angle: Math.PI }
    ];
    this._enzymes = coords.map((c, idx) => ({
      id: idx,
      nx: c.nx,
      ny: c.ny,
      angle: c.angle, // direction the active-site pocket faces
      state: "free",  // 'free' | 'ES' | 'EI'
      dwell: 0,
      dwellMax: 1,
      boundParticle: null,
      cooldown: 0
    }));
  },

  _spawnParticle(kind, edgeOnly = false) {
    // Normalized chamber coordinates [0.06..0.94]
    let nx, ny;
    if (edgeOnly) {
      const side = Math.floor(Math.random() * 4);
      if (side === 0) { nx = 0.06; ny = 0.08 + Math.random() * 0.84; }
      else if (side === 1) { nx = 0.94; ny = 0.08 + Math.random() * 0.84; }
      else if (side === 2) { nx = 0.08 + Math.random() * 0.84; ny = 0.06; }
      else { nx = 0.08 + Math.random() * 0.84; ny = 0.94; }
    } else {
      nx = 0.08 + Math.random() * 0.84;
      ny = 0.08 + Math.random() * 0.84;
    }
    const speed = kind === "S" ? 0.28 + Math.random() * 0.14 : 0.24 + Math.random() * 0.12;
    const theta = Math.random() * Math.PI * 2;
    return {
      kind,
      nx,
      ny,
      vx: Math.cos(theta) * speed,
      vy: Math.sin(theta) * speed,
      boundTo: null,
      ignoreTimer: 0
    };
  },

  _syncParticles(st) {
    const targetS = Math.round(st.S * 0.42);
    const targetI = Math.round(st.I * 0.45);

    const freeS = () => this._particles.filter((p) => p.kind === "S");
    const freeI = () => this._particles.filter((p) => p.kind === "I");

    while (freeS().length < targetS) this._particles.push(this._spawnParticle("S", false));
    while (freeS().length > targetS) {
      const idx = this._particles.findIndex((p) => p.kind === "S" && p.boundTo === null);
      if (idx >= 0) {
        this._particles.splice(idx, 1);
      } else {
        const anyIdx = this._particles.findIndex((p) => p.kind === "S");
        if (anyIdx < 0) break;
        const p = this._particles[anyIdx];
        if (p.boundTo) {
          p.boundTo.state = "free";
          p.boundTo.boundParticle = null;
        }
        this._particles.splice(anyIdx, 1);
      }
    }

    while (freeI().length < targetI) this._particles.push(this._spawnParticle("I", false));
    while (freeI().length > targetI) {
      const idx = this._particles.findIndex((p) => p.kind === "I" && p.boundTo === null);
      if (idx >= 0) {
        this._particles.splice(idx, 1);
      } else {
        const anyIdx = this._particles.findIndex((p) => p.kind === "I");
        if (anyIdx < 0) break;
        const p = this._particles[anyIdx];
        if (p.boundTo) {
          p.boundTo.state = "free";
          p.boundTo.boundParticle = null;
        }
        this._particles.splice(anyIdx, 1);
      }
    }
  },

  mount(stageEl, api) {
    this._api = api;
    this._productCount = 0;
    this._blockedCount = 0;
    this._particles = [];
    this._products = [];
    this._flashes = [];
    this._initEnzymes();
    this._syncParticles(api.getState());

    stageEl.innerHTML = `<canvas id="simCanvas" style="width:100%;height:100%;display:block;"></canvas>`;
    this._canvas = stageEl.querySelector("#simCanvas");

    api.onResize(({ width, height, dpr }) => {
      const w = Math.max(300, Math.floor(width));
      const h = Math.max(320, Math.floor(height));
      this._width = w;
      this._height = h;
      this._dpr = dpr;
      this._canvas.width = Math.floor(w * dpr);
      this._canvas.height = Math.floor(h * dpr);
      this._draw();
    });

    this._lastTs = performance.now();
    this._lastReadoutTs = this._lastTs;

    const loop = (ts) => {
      const dt = Math.min(0.05, Math.max(0.001, (ts - this._lastTs) / 1000));
      this._lastTs = ts;
      if (api.isPlaying()) {
        this._step(dt, ts);
      }
      this._draw();
      this._raf = requestAnimationFrame(loop);
    };
    this._raf = requestAnimationFrame(loop);
  },

  update(stageEl, state) {
    this._syncParticles(state);
    this._draw();
  },

  unmount() {
    if (this._raf) {
      cancelAnimationFrame(this._raf);
      this._raf = null;
    }
  },

  _step(dt, ts) {
    const st = this._api.getState();
    // Lower Km => higher substrate binding affinity
    const affinityS = Math.max(0.35, Math.min(1.0, 26 / (st.Km + 8)));
    const enzymeRadiusN = 0.088;
    const pocketOffsetN = 0.042;
    let metricsDirty = false;

    // 1. Update enzymes (bound ES / EI dwell timers)
    for (const enz of this._enzymes) {
      if (enz.cooldown > 0) enz.cooldown = Math.max(0, enz.cooldown - dt);

      if (enz.state === "ES" || enz.state === "EI") {
        enz.dwell -= dt;
        const px = enz.nx + Math.cos(enz.angle) * pocketOffsetN;
        const py = enz.ny + Math.sin(enz.angle) * pocketOffsetN;
        if (enz.boundParticle) {
          enz.boundParticle.nx = px;
          enz.boundParticle.ny = py;
        }

        if (enz.dwell <= 0) {
          const p = enz.boundParticle;
          if (enz.state === "ES" && p) {
            // Catalyze S -> Product (emerald diamond)
            const ejectAngle = enz.angle + (Math.random() - 0.5) * 0.7;
            this._products.push({
              nx: px + Math.cos(enz.angle) * 0.03,
              ny: py + Math.sin(enz.angle) * 0.03,
              vx: Math.cos(ejectAngle) * 0.32,
              vy: Math.sin(ejectAngle) * 0.32,
              life: 1.9,
              maxLife: 1.9
            });
            this._flashes.push({ nx: px, ny: py, type: "product", life: 0.42, maxLife: 0.42 });
            this._productCount += 1;
            metricsDirty = true;

            // Replace consumed substrate at chamber edge to hold steady-state [S]
            const idx = this._particles.indexOf(p);
            if (idx >= 0) this._particles.splice(idx, 1);
            this._particles.push(this._spawnParticle("S", true));
          } else if (enz.state === "EI" && p) {
            // Release competitive inhibitor back into chamber
            const ejectAngle = enz.angle + (Math.random() - 0.5) * 0.9;
            p.boundTo = null;
            p.nx = px + Math.cos(enz.angle) * 0.055;
            p.ny = py + Math.sin(enz.angle) * 0.055;
            p.vx = Math.cos(ejectAngle) * 0.28;
            p.vy = Math.sin(ejectAngle) * 0.28;
            p.ignoreTimer = 0.65;
          }
          enz.state = "free";
          enz.boundParticle = null;
          enz.cooldown = 0.14;
        }
      }
    }

    // 2. Move free particles & resolve active-site docking / blocking collisions
    for (const p of this._particles) {
      if (p.boundTo) continue;
      if (p.ignoreTimer > 0) p.ignoreTimer = Math.max(0, p.ignoreTimer - dt);

      p.nx += p.vx * dt;
      p.ny += p.vy * dt;

      // Wall reflections
      if (p.nx < 0.04) { p.nx = 0.04; p.vx = Math.abs(p.vx); }
      if (p.nx > 0.96) { p.nx = 0.96; p.vx = -Math.abs(p.vx); }
      if (p.ny < 0.05) { p.ny = 0.05; p.vy = Math.abs(p.vy); }
      if (p.ny > 0.95) { p.ny = 0.95; p.vy = -Math.abs(p.vy); }

      for (const enz of this._enzymes) {
        const dx = p.nx - enz.nx;
        const dy = p.ny - enz.ny;
        const dist = Math.hypot(dx, dy);
        const collideR = enzymeRadiusN + 0.022;

        if (dist < collideR && dist > 0.0001) {
          // Check if particle is approaching the pocket opening side
          const approachAngle = Math.atan2(dy, dx);
          let diff = approachAngle - enz.angle;
          while (diff > Math.PI) diff -= Math.PI * 2;
          while (diff < -Math.PI) diff += Math.PI * 2;
          const inPocketSector = Math.abs(diff) < 0.85;

          if (inPocketSector && enz.state === "free" && enz.cooldown <= 0 && p.ignoreTimer <= 0) {
            const bindProb = p.kind === "S" ? affinityS : 0.85;
            if (Math.random() < bindProb) {
              // Dock into active site!
              enz.state = p.kind === "S" ? "ES" : "EI";
              enz.dwellMax = p.kind === "S" ? 0.52 : 1.45;
              enz.dwell = enz.dwellMax;
              enz.boundParticle = p;
              p.boundTo = enz;
              break;
            }
          }

          // Physical bounce off enzyme body (or blocked active site!)
          const nxNorm = dx / dist;
          const nyNorm = dy / dist;
          p.nx = enz.nx + nxNorm * (collideR + 0.006);
          p.ny = enz.ny + nyNorm * (collideR + 0.006);
          const dot = p.vx * nxNorm + p.vy * nyNorm;
          if (dot < 0) {
            p.vx -= 2 * dot * nxNorm;
            p.vy -= 2 * dot * nyNorm;
          }

          if (inPocketSector && enz.state === "EI" && p.kind === "S" && p.ignoreTimer <= 0) {
            this._blockedCount += 1;
            p.ignoreTimer = 0.35;
            this._flashes.push({ nx: p.nx, ny: p.ny, type: "blocked", life: 0.35, maxLife: 0.35 });
            metricsDirty = true;
          }
        }
      }
    }

    // 3. Move & fade released Product (emerald diamonds)
    for (let i = this._products.length - 1; i >= 0; i--) {
      const pr = this._products[i];
      pr.nx += pr.vx * dt;
      pr.ny += pr.vy * dt;
      pr.life -= dt;
      if (pr.nx < 0.04 || pr.nx > 0.96) pr.vx *= -1;
      if (pr.ny < 0.05 || pr.ny > 0.95) pr.vy *= -1;
      if (pr.life <= 0) this._products.splice(i, 1);
    }

    // 4. Update flashes
    for (let i = this._flashes.length - 1; i >= 0; i--) {
      this._flashes[i].life -= dt;
      if (this._flashes[i].life <= 0) this._flashes.splice(i, 1);
    }

    if (metricsDirty && ts - this._lastReadoutTs > 180) {
      this._lastReadoutTs = ts;
      this._api.refreshReadouts();
    }
  },

  _draw() {
    if (!this._canvas || !this._api) return;
    const ctx = this._canvas.getContext("2d");
    const t = this._api.getTokens();
    const st = this._api.getState();
    const { Vmax, kmApp, v0 } = this.calc(st);

    const W = this._width;
    const H = this._height;
    ctx.save();
    ctx.scale(this._dpr, this._dpr);

    // Background
    ctx.fillStyle = t.bgCanvas;
    ctx.fillRect(0, 0, W, H);

    const stacked = W < 620;
    const pad = Math.max(14, Math.min(24, W * 0.025));
    const headerH = 26;

    let chamber, plot;
    if (!stacked) {
      const gap = Math.max(20, W * 0.035);
      const chamberSide = Math.min(H - pad * 2 - headerH, (W - pad * 2 - gap) * 0.48);
      chamber = {
        x: pad,
        y: pad + headerH,
        w: chamberSide,
        h: chamberSide
      };
      const plotLeft = chamber.x + chamber.w + gap + 36;
      plot = {
        x: plotLeft,
        y: pad + headerH + 8,
        w: Math.max(160, W - plotLeft - pad - 8),
        h: Math.max(180, chamberSide - 34)
      };
    } else {
      const halfH = Math.floor((H - pad * 2 - headerH * 2 - 18) / 2);
      const chamberW = Math.min(W - pad * 2, halfH * 1.35);
      chamber = {
        x: (W - chamberW) / 2,
        y: pad + headerH,
        w: chamberW,
        h: Math.max(140, halfH)
      };
      plot = {
        x: pad + 38,
        y: chamber.y + chamber.h + headerH + 14,
        w: Math.max(180, W - pad * 2 - 46),
        h: Math.max(120, H - (chamber.y + chamber.h + headerH + 14) - pad - 24)
      };
    }

    const fontSans = "600 12px 'Pretendard Variable', Pretendard, -apple-system, sans-serif";
    const fontMono = "700 11px ui-monospace, Menlo, monospace";

    // ── LEFT/TOP: Reaction Chamber ──
    ctx.fillStyle = t.textMuted;
    ctx.font = fontSans;
    ctx.textAlign = "left";
    ctx.fillText("반응 챔버  ● 기질 [S]   ▲ 저해제 [I]   ◆ 생성물 P", chamber.x, chamber.y - 9);

    ctx.fillStyle = t.bgPanel;
    ctx.fillRect(chamber.x, chamber.y, chamber.w, chamber.h);
    ctx.strokeStyle = t.border;
    ctx.lineWidth = 1.5;
    ctx.strokeRect(chamber.x, chamber.y, chamber.w, chamber.h);

    const toCX = (nx) => chamber.x + nx * chamber.w;
    const toCY = (ny) => chamber.y + ny * chamber.h;
    const scaleR = Math.min(chamber.w, chamber.h);
    const enzR = scaleR * 0.088;

    // Draw 4 Enzymes with active-site pockets
    for (const enz of this._enzymes) {
      const ex = toCX(enz.nx);
      const ey = toCY(enz.ny);

      // Pulse halo when bound
      if (enz.state === "ES" || enz.state === "EI") {
        const prog = 1 - enz.dwell / enz.dwellMax;
        const pulseR = enzR + 4 + Math.sin(prog * Math.PI) * 7;
        ctx.beginPath();
        ctx.arc(ex, ey, pulseR, 0, Math.PI * 2);
        ctx.strokeStyle = enz.state === "ES" ? t.missionDone : t.seriesHighlight;
        ctx.lineWidth = 2;
        ctx.setLineDash(enz.state === "EI" ? [4, 3] : []);
        ctx.stroke();
        ctx.setLineDash([]);
      }

      // Pac-Man enzyme body oriented toward enz.angle
      const mouthHalf = 0.24 * Math.PI;
      ctx.beginPath();
      ctx.arc(ex, ey, enzR, enz.angle + mouthHalf, enz.angle + Math.PI * 2 - mouthHalf);
      ctx.lineTo(ex, ey);
      ctx.closePath();
      ctx.fillStyle = enz.state === "ES" ? t.seriesFillSoft : t.bgSubtle;
      ctx.fill();
      ctx.strokeStyle = enz.state === "EI" ? t.seriesHighlight : enz.state === "ES" ? t.missionDone : t.textPrimary;
      ctx.lineWidth = 2;
      ctx.stroke();

      // State badge under enzyme
      ctx.font = fontMono;
      ctx.textAlign = "center";
      if (enz.state === "ES") {
        ctx.fillStyle = t.missionDone;
        ctx.fillText("ES 촉매", ex, ey + enzR + 13);
      } else if (enz.state === "EI") {
        ctx.fillStyle = t.seriesHighlight;
        ctx.fillText("EI 차단", ex, ey + enzR + 13);
      } else {
        ctx.fillStyle = t.textMuted;
        ctx.fillText("E", ex, ey + enzR + 13);
      }
    }

    // Draw flashes (catalysis burst or blocked bounce)
    for (const fl of this._flashes) {
      const alpha = Math.max(0, fl.life / fl.maxLife);
      const r = (1 - alpha) * 18 + 6;
      ctx.save();
      ctx.globalAlpha = alpha;
      ctx.beginPath();
      ctx.arc(toCX(fl.nx), toCY(fl.ny), r, 0, Math.PI * 2);
      ctx.strokeStyle = fl.type === "product" ? t.missionDone : t.seriesHighlight;
      ctx.lineWidth = 2;
      ctx.stroke();
      ctx.restore();
    }

    // Draw Substrates (blue circles) & Competitive Inhibitors (red triangles)
    const pSize = Math.max(4.5, Math.min(6.5, scaleR * 0.015));
    for (const p of this._particles) {
      const px = toCX(p.nx);
      const py = toCY(p.ny);
      if (p.kind === "S") {
        ctx.beginPath();
        ctx.arc(px, py, pSize, 0, Math.PI * 2);
        ctx.fillStyle = t.seriesPrimary;
        ctx.fill();
        if (p.boundTo) {
          ctx.strokeStyle = t.bgCanvas;
          ctx.lineWidth = 1.5;
          ctx.stroke();
        }
      } else {
        ctx.beginPath();
        ctx.moveTo(px, py - pSize * 1.25);
        ctx.lineTo(px - pSize * 1.1, py + pSize * 1.0);
        ctx.lineTo(px + pSize * 1.1, py + pSize * 1.0);
        ctx.closePath();
        ctx.fillStyle = t.seriesHighlight;
        ctx.fill();
        if (p.boundTo) {
          ctx.strokeStyle = t.bgCanvas;
          ctx.lineWidth = 1.5;
          ctx.stroke();
        }
      }
    }

    // Draw Products (emerald diamonds)
    for (const pr of this._products) {
      const px = toCX(pr.nx);
      const py = toCY(pr.ny);
      const alpha = Math.min(1, pr.life / 0.6);
      const d = pSize * 1.25;
      ctx.save();
      ctx.globalAlpha = alpha;
      ctx.beginPath();
      ctx.moveTo(px, py - d);
      ctx.lineTo(px + d, py);
      ctx.lineTo(px, py + d);
      ctx.lineTo(px - d, py);
      ctx.closePath();
      ctx.fillStyle = t.missionDone;
      ctx.fill();
      ctx.restore();
    }

    // ── RIGHT/BOTTOM: Michaelis–Menten Plot ──
    const ox = plot.x;
    const oy = plot.y + plot.h;
    const pw = plot.w;
    const ph = plot.h;
    const X = (s) => ox + (s / 100) * pw;
    const Y = (v) => oy - (v / 110) * ph;

    ctx.fillStyle = t.textMuted;
    ctx.font = fontSans;
    ctx.textAlign = "left";
    ctx.fillText("Michaelis–Menten 반응속도 곡선", ox, plot.y - 11);

    // Subtle horizontal gridlines (50, 100)
    ctx.strokeStyle = t.border;
    ctx.lineWidth = 1;
    ctx.setLineDash([3, 4]);
    [50, 100].forEach((val) => {
      const gy = Y(val);
      ctx.beginPath();
      ctx.moveTo(ox, gy);
      ctx.lineTo(ox + pw, gy);
      ctx.stroke();
      ctx.fillStyle = t.textMuted;
      ctx.font = fontMono;
      ctx.textAlign = "right";
      ctx.fillText(val === 100 ? "Vmax" : "½Vmax", ox - 6, gy + 4);
    });
    ctx.setLineDash([]);

    // Axes
    ctx.strokeStyle = t.textPrimary;
    ctx.lineWidth = 1.8;
    ctx.beginPath();
    ctx.moveTo(ox, plot.y);
    ctx.lineTo(ox, oy);
    ctx.lineTo(ox + pw, oy);
    ctx.stroke();

    // X-axis label
    ctx.fillStyle = t.textMuted;
    ctx.font = fontMono;
    ctx.textAlign = "right";
    ctx.fillText("[S] (mM)", ox + pw, oy + 18);
    ctx.textAlign = "center";
    [0, 25, 50, 75, 100].forEach((s) => {
      ctx.fillText(String(s), X(s), oy + 14);
    });

    // Reference curve ([I] = 0, dashed)
    ctx.setLineDash([5, 5]);
    ctx.strokeStyle = t.seriesSecondary;
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    for (let s = 0; s <= 100; s += 2) {
      const v = (Vmax * s) / (st.Km + s);
      s === 0 ? ctx.moveTo(X(s), Y(v)) : ctx.lineTo(X(s), Y(v));
    }
    ctx.stroke();
    ctx.setLineDash([]);

    // Active curve (with [I])
    ctx.strokeStyle = t.seriesPrimary;
    ctx.lineWidth = 2.8;
    ctx.beginPath();
    for (let s = 0; s <= 100; s += 2) {
      const v = (Vmax * s) / (kmApp + s);
      s === 0 ? ctx.moveTo(X(s), Y(v)) : ctx.lineTo(X(s), Y(v));
    }
    ctx.stroke();

    // Km_app vertical drop indicator (if within plot range)
    if (kmApp <= 100) {
      ctx.setLineDash([3, 3]);
      ctx.strokeStyle = t.seriesPrimary;
      ctx.lineWidth = 1.2;
      ctx.beginPath();
      ctx.moveTo(X(kmApp), Y(50));
      ctx.lineTo(X(kmApp), oy);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = t.seriesPrimary;
      ctx.font = fontMono;
      ctx.textAlign = "center";
      ctx.fillText(`Km'=${kmApp.toFixed(0)}`, X(kmApp), oy - 6);
    }

    // Current operating point
    const cx = X(st.S);
    const cy = Y(v0);
    ctx.beginPath();
    ctx.arc(cx, cy, 6.5, 0, Math.PI * 2);
    ctx.fillStyle = t.seriesHighlight;
    ctx.fill();
    ctx.strokeStyle = t.bgCanvas;
    ctx.lineWidth = 2;
    ctx.stroke();

    // Operating point readout tag
    ctx.fillStyle = t.textPrimary;
    ctx.font = fontMono;
    ctx.textAlign = st.S > 70 ? "right" : "left";
    const labelX = st.S > 70 ? cx - 10 : cx + 10;
    ctx.fillText(`v₀=${v0.toFixed(1)}`, labelX, Math.max(plot.y + 14, cy - 8));

    ctx.restore();
  }
};
