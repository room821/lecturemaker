export default {
  meta: {
    id: "econ-pigouvian-tax",
    title: "부정적 외부효과와 피구세(Pigouvian Tax) 시뮬레이터",
    subject: "미시경제학 · Ch. 10 외부효과와 시장실패",
    engine: "정밀 SVG 경제 모형",
    summary: "외부 한계비용(MEC)과 피구세율(t)을 조작해 시장 거래량 Q가 사회적 최적 Q*로 수렴하며 사중손실(DWL)이 소멸하는 메커니즘을 확인합니다.",
    citation: "Demand (MSB): P = 100 − Q  |  PMC: P = 20 + Q  |  SMC: P = 20 + MEC + Q"
  },

  controls: [
    { id: "MEC", type: "range", label: "외부 한계비용 (MEC)", min: 0, max: 40, step: 2, value: 24, unit: "만원" },
    { id: "tax", type: "range", label: "부과 피구세율 (t)", min: 0, max: 40, step: 2, value: 0, unit: "만원" },
    { id: "showTaxRev", type: "toggle", label: "조세 수입 영역 (t × Q) 표시", value: false }
  ],

  presets: [
    { label: "시장 실패 (t = 0)", values: { MEC: 24, tax: 0, showTaxRev: false } },
    { label: "최적 피구세 (t = MEC)", values: { MEC: 24, tax: 24, showTaxRev: true } },
    { label: "과세 과잉 (t > MEC)", values: { MEC: 24, tax: 36, showTaxRev: false } }
  ],

  calc(st) {
    const qStar = (80 - st.MEC) / 2;
    const pStar = 100 - qStar;
    const qCur = (80 - st.tax) / 2;
    const pCur = 100 - qCur;
    const pmcAtCur = 20 + qCur;
    const smcAtCur = 20 + st.MEC + qCur;
    const dwl = 0.5 * Math.abs(qCur - qStar) * Math.abs(smcAtCur - pCur);
    const taxRev = st.tax * qCur;
    return { qStar, pStar, qCur, pCur, pmcAtCur, smcAtCur, dwl, taxRev };
  },

  metrics(st) {
    const { qStar, qCur, dwl, taxRev } = this.calc(st);
    return [
      { label: "현재 거래량 Q", value: qCur.toFixed(1), hi: true },
      { label: "사회적 최적 Q*", value: qStar.toFixed(1) },
      { label: "사중손실 DWL", value: dwl.toFixed(1) },
      { label: "정부 조세 수입", value: `${taxRev.toFixed(0)} 만원` }
    ];
  },

  missions: [
    {
      id: "e1",
      prompt: "MEC = 24에서 피구세율(t)을 조절해 사중손실(DWL)을 0.0으로 만드세요 (최적 피구세 t = MEC).",
      check(st) {
        return st.MEC === 24 && this.calc(st).dwl < 0.01;
      }
    },
    {
      id: "e2",
      prompt: "t > MEC로 과세해 '과소 생산(Q < Q*)'으로 인한 사중손실(DWL > 10)을 발생시켜 보세요.",
      check(st) {
        return st.tax > st.MEC && this.calc(st).dwl > 10;
      }
    }
  ],

  mount(stageEl, api) {
    this.update(stageEl, api.getState(), api.getTokens(), api);
  },

  unmount() {},

  update(stageEl, st, t) {
    const { qStar, pStar, qCur, pCur, pmcAtCur, smcAtCur, dwl, taxRev } = this.calc(st);
    const ox = 82;
    const oy = 406;
    const pw = 690;
    const ph = 336;
    const X = (q) => ox + (q / 80) * pw;
    const Y = (p) => oy - (p / 100) * ph;

    const dwlPts = `${X(qStar)},${Y(pStar)} ${X(qCur)},${Y(pCur)} ${X(qCur)},${Y(smcAtCur)}`;
    const smcEndQ = Math.min(75, 80 - st.MEC);
    const taxEndQ = Math.min(75, 80 - st.tax);

    const statusText =
      dwl < 0.01
        ? "✓ 사회적 최적 달성 (Q = Q*, DWL = 0)"
        : qCur > qStar
          ? `과잉 생산 (Q > Q*) · 사중손실 DWL = ${dwl.toFixed(1)}`
          : `과소 생산 (Q < Q*) · 사중손실 DWL = ${dwl.toFixed(1)}`;

    const taxRect =
      st.showTaxRev && st.tax > 0
        ? `<rect x="${X(0)}" y="${Y(pCur)}" width="${Math.max(0, X(qCur) - X(0))}" height="${Math.max(0, Y(pmcAtCur) - Y(pCur))}" fill="${t.seriesFillSoft}" stroke="${t.seriesPrimary}" stroke-width="1" stroke-dasharray="3 3" opacity="0.75"/>
           <text x="${(X(0) + X(qCur)) / 2}" y="${(Y(pCur) + Y(pmcAtCur)) / 2 + 4}" fill="${t.seriesPrimary}" font-size="12" font-weight="700" text-anchor="middle">조세 수입 ${taxRev.toFixed(0)}</text>`
        : "";

    stageEl.innerHTML = `<svg viewBox="0 0 860 468" preserveAspectRatio="xMidYMid meet" style="width:100%;height:100%;display:block;font-family:'Pretendard Variable',Pretendard,sans-serif;">
      <rect x="0" y="0" width="860" height="468" fill="${t.bgCanvas}"/>

      <!-- Grid -->
      ${[20, 40, 60, 80, 100].map((p) => `<line x1="${ox}" y1="${Y(p)}" x2="${ox + pw}" y2="${Y(p)}" stroke="${t.border}" stroke-width="1" stroke-dasharray="3 4"/>
        <text x="${ox - 10}" y="${Y(p) + 4}" fill="${t.textMuted}" font-size="11.5" font-weight="600" text-anchor="end">${p}</text>`).join("")}
      ${[20, 40, 60, 80].map((q) => `<line x1="${X(q)}" y1="${oy - ph}" x2="${X(q)}" y2="${oy}" stroke="${t.border}" stroke-width="1" stroke-dasharray="3 4"/>
        <text x="${X(q)}" y="${oy + 18}" fill="${t.textMuted}" font-size="11.5" font-weight="600" text-anchor="middle">${q}</text>`).join("")}

      <!-- Axes -->
      <line x1="${ox}" y1="${oy}" x2="${ox + pw + 20}" y2="${oy}" stroke="${t.textPrimary}" stroke-width="2"/>
      <line x1="${ox}" y1="${oy}" x2="${ox}" y2="${oy - ph - 18}" stroke="${t.textPrimary}" stroke-width="2"/>
      <text x="${ox + pw + 18}" y="${oy + 36}" fill="${t.textMuted}" font-size="12.5" font-weight="700" text-anchor="end">거래량 Q</text>
      <text x="${ox - 10}" y="${oy - ph - 26}" fill="${t.textMuted}" font-size="12.5" font-weight="700" text-anchor="end">가격 / 비용 P</text>

      <!-- Tax Revenue Area (optional) -->
      ${taxRect}

      <!-- Deadweight Loss Triangle -->
      ${dwl >= 0.01 ? `<polygon points="${dwlPts}" fill="${t.seriesHighlight}" fill-opacity="0.16" stroke="${t.seriesHighlight}" stroke-width="1.5" stroke-dasharray="4 3"/>` : ""}

      <!-- Demand (MSB) -->
      <line x1="${X(0)}" y1="${Y(100)}" x2="${X(80)}" y2="${Y(20)}" stroke="${t.textPrimary}" stroke-width="2.6"/>
      <text x="${X(76)}" y="${Y(24) - 8}" fill="${t.textPrimary}" font-size="12.5" font-weight="800" text-anchor="end">D (MSB)</text>

      <!-- PMC (Private Marginal Cost) -->
      <line x1="${X(0)}" y1="${Y(20)}" x2="${X(75)}" y2="${Y(95)}" stroke="${t.seriesSecondary}" stroke-width="2" stroke-dasharray="6 4"/>
      <text x="${X(74)}" y="${Y(95) + 16}" fill="${t.seriesSecondary}" font-size="12" font-weight="700" text-anchor="end">PMC (사적 공급)</text>

      <!-- SMC (Social Marginal Cost) -->
      <line x1="${X(0)}" y1="${Y(20 + st.MEC)}" x2="${X(smcEndQ)}" y2="${Y(20 + st.MEC + smcEndQ)}" stroke="${t.seriesPrimary}" stroke-width="3"/>
      <text x="${X(smcEndQ) - 4}" y="${Y(20 + st.MEC + smcEndQ) - 8}" fill="${t.seriesPrimary}" font-size="12.5" font-weight="800" text-anchor="end">SMC (사회적 비용)</text>

      <!-- PMC + Pigouvian Tax -->
      ${st.tax > 0 ? `<line x1="${X(0)}" y1="${Y(20 + st.tax)}" x2="${X(taxEndQ)}" y2="${Y(20 + st.tax + taxEndQ)}" stroke="${t.seriesHighlight}" stroke-width="2.4"/>
        <text x="${X(taxEndQ) + 6}" y="${Y(20 + st.tax + taxEndQ) + 4}" fill="${t.seriesHighlight}" font-size="12" font-weight="800" text-anchor="start">PMC + t</text>` : ""}

      <!-- Drop lines -->
      <line x1="${X(qStar)}" y1="${Y(pStar)}" x2="${X(qStar)}" y2="${oy}" stroke="${t.seriesPrimary}" stroke-width="1.3" stroke-dasharray="3 3"/>
      <line x1="${X(qCur)}" y1="${Y(pCur)}" x2="${X(qCur)}" y2="${oy}" stroke="${t.seriesHighlight}" stroke-width="1.3" stroke-dasharray="3 3"/>

      <!-- Equilibrium Points -->
      <circle cx="${X(qStar)}" cy="${Y(pStar)}" r="6" fill="${t.seriesPrimary}" stroke="${t.bgCanvas}" stroke-width="2"/>
      <circle cx="${X(qCur)}" cy="${Y(pCur)}" r="6.5" fill="${t.seriesHighlight}" stroke="${t.bgCanvas}" stroke-width="2"/>

      <!-- Q* and Q Labels -->
      <text x="${X(qStar)}" y="${oy + 34}" fill="${t.seriesPrimary}" font-size="13" font-weight="800" text-anchor="middle">Q*=${qStar.toFixed(0)}</text>
      <text x="${X(qCur)}" y="${oy + 50}" fill="${t.seriesHighlight}" font-size="13" font-weight="800" text-anchor="middle">Q=${qCur.toFixed(0)}</text>

      <!-- Live Status Banner -->
      <text x="${ox + 14}" y="${oy - ph + 4}" fill="${dwl < 0.01 ? t.missionDone : t.seriesHighlight}" font-size="14" font-weight="800">${statusText}</text>
    </svg>`;
  }
};
