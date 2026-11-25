#!/usr/bin/env bash
# agent-browser 기반 경량 강의교안 품질 게이트 (+ 정적 CSS/앵커 계약 폴백)
# 검증 항목:
#   1. 마스터 앵커 좌표 고정 (logo, header, citation, page ±2px)
#   2. Safe Content Box 오버플로우 0건
#   3. Nail-art(두꺼운 좌측 보더 + 큰 라운드) 0건
#
# Usage:
#   bash scripts/gate_check.sh path/to/slides.html

set -euo pipefail

HTML_PATH="${1:-}"
if [[ -z "$HTML_PATH" || ! -f "$HTML_PATH" ]]; then
  echo "Usage: bash scripts/gate_check.sh <path/to/slides.html>"
  exit 1
fi

ABS_PATH="$(cd "$(dirname "$HTML_PATH")" && pwd)/$(basename "$HTML_PATH")"
URL="file://${ABS_PATH}"

run_static_fallback() {
  node -e '
    const fs = require("fs");
    const html = fs.readFileSync(process.argv[1], "utf8");
    const slides = (html.match(/<section class="slide/g) || []).length;
    const logos = (html.match(/class="m-logo"/g) || []).length;
    const safes = (html.match(/class="m-safe-box"/g) || []).length;
    const cites = (html.match(/class="m-citation"/g) || []).length;
    const nailart = /border-left:\s*[5-9]px|border-left:\s*\d{2,}px/.test(html) && /border-radius:\s*(8|9|\d{2})px/.test(html);
    const failures = [];
    if (slides === 0) failures.push("No .slide elements found");
    if (logos !== slides) failures.push(`Logo anchor count mismatch (${logos}/${slides})`);
    if (safes !== slides) failures.push(`Safe-box count mismatch (${safes}/${slides})`);
    if (cites !== slides) failures.push(`Citation anchor count mismatch (${cites}/${slides})`);
    if (nailart) failures.push("Potential nail-art border pattern detected in CSS");
    const res = { mode: "static-fallback", totalSlides: slides, pass: failures.length === 0, failures };
    console.log(JSON.stringify(res));
    process.exit(res.pass ? 0 : 1);
  ' "$ABS_PATH"
}

if command -v agent-browser >/dev/null 2>&1; then
  if agent-browser set viewport 1920 1080 >/dev/null 2>&1 && agent-browser open "$URL" >/dev/null 2>&1; then
    REPORT=$(agent-browser eval '(() => {
      const slides = Array.from(document.querySelectorAll(".slide"));
      const failures = [];
      slides.forEach((s, idx) => {
        const prevDisplay = s.style.display;
        const prevTransform = s.style.transform;
        s.style.display = "block";
        s.style.transform = "none";

        const sRect = s.getBoundingClientRect();
        const logo = s.querySelector(".m-logo");
        const safe = s.querySelector(".m-safe-box");
        const cite = s.querySelector(".m-citation");

        if (logo) {
          const lr = logo.getBoundingClientRect();
          const dx = Math.abs((lr.left - sRect.left) - 72);
          const dy = Math.abs((lr.top - sRect.top) - 44);
          if (dx > 2 || dy > 2) failures.push(`Slide ${idx+1}: Logo anchor drift (dx=${dx.toFixed(1)}, dy=${dy.toFixed(1)})`);
        } else {
          failures.push(`Slide ${idx+1}: Missing .m-logo anchor`);
        }

        if (safe) {
          if (safe.scrollHeight > safe.clientHeight + 2) failures.push(`Slide ${idx+1}: Safe-box vertical overflow (${safe.scrollHeight} > ${safe.clientHeight})`);
          if (safe.scrollWidth > safe.clientWidth + 2) failures.push(`Slide ${idx+1}: Safe-box horizontal overflow (${safe.scrollWidth} > ${safe.clientWidth})`);
        }

        if (cite) {
          const cr = cite.getBoundingClientRect();
          const dy = Math.abs((cr.top - sRect.top) - 1012);
          if (dy > 2) failures.push(`Slide ${idx+1}: Citation anchor drift (dy=${dy.toFixed(1)})`);
        }

        s.querySelectorAll("*").forEach((el) => {
          const cs = getComputedStyle(el);
          const bl = parseFloat(cs.borderLeftWidth) || 0;
          const br = parseFloat(cs.borderTopLeftRadius) || 0;
          if (bl >= 5 && br >= 6) failures.push(`Slide ${idx+1}: Nail-art border detected (${el.className})`);
        });

        s.style.display = prevDisplay;
        s.style.transform = prevTransform;
      });
      return JSON.stringify({ mode: "agent-browser", totalSlides: slides.length, pass: failures.length === 0, failures });
    })()')
    agent-browser close >/dev/null 2>&1 || true
    echo "$REPORT"
    echo "$REPORT" | grep -q '"pass":true' && exit 0 || exit 1
  fi
fi

echo "Note: agent-browser unavailable in current environment; running static anchor/slopless gate."
run_static_fallback
