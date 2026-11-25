#!/usr/bin/env python3
"""
deck.json → 편집 가능한 네이티브 slides.pptx 빌더 (1920x1080 → 13.333x7.5 in 1:1 앵커 좌표).
Slopless Monochrome Editorial 규칙과 고정 마스터 앵커(로고·헤더·출처·페이지번호·Safe Box)를 엄수한다.

Usage:
  python3 scripts/build_pptx.py deck.json --out outputs/.../slides.pptx
"""

import argparse
import json
import math
import os
import re
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR, MSO_AUTO_SIZE
from pptx.util import Inches, Pt

W_IN = 13.333
H_IN = 7.5
PX_TO_IN_X = W_IN / 1920.0
PX_TO_IN_Y = H_IN / 1080.0
FONT_KR = "Pretendard"


def px_x(px):
    return Inches(px * PX_TO_IN_X)


def px_y(px):
    return Inches(px * PX_TO_IN_Y)


def hex_rgb(h):
    h = h.lstrip("#")
    return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


_SUB_MAP = str.maketrans({
    "0": "₀", "1": "₁", "2": "₂", "3": "₃", "4": "₄",
    "5": "₅", "6": "₆", "7": "₇", "8": "₈", "9": "₉",
    "+": "₊", "-": "₋", "−": "₋", "=": "₌", "(": "₍", ")": "₎",
    "a": "ₐ", "e": "ₑ", "h": "ₕ", "i": "ᵢ", "j": "ⱼ", "k": "ₖ",
    "l": "ₗ", "m": "ₘ", "n": "ₙ", "o": "ₒ", "p": "ₚ", "r": "ᵣ",
    "s": "ₛ", "t": "ₜ", "u": "ᵤ", "v": "ᵥ", "x": "ₓ",
})

_SUP_MAP = str.maketrans({
    "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴",
    "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹",
    "+": "⁺", "-": "⁻", "−": "⁻", "=": "⁼", "(": "⁽", ")": "⁾",
    "n": "ⁿ", "i": "ⁱ", "°": "°", "′": "′", "'": "′",
})

_LATEX_SYMBOLS = {
    # Greek lowercase
    r"\alpha": "α", r"\beta": "β", r"\gamma": "γ", r"\delta": "δ",
    r"\epsilon": "ε", r"\varepsilon": "ε", r"\zeta": "ζ", r"\eta": "η",
    r"\theta": "θ", r"\vartheta": "ϑ", r"\iota": "ι", r"\kappa": "κ",
    r"\lambda": "λ", r"\mu": "μ", r"\nu": "ν", r"\xi": "ξ",
    r"\pi": "π", r"\rho": "ρ", r"\sigma": "σ", r"\tau": "τ",
    r"\upsilon": "υ", r"\phi": "φ", r"\varphi": "φ", r"\chi": "χ",
    r"\psi": "ψ", r"\omega": "ω",
    # Greek uppercase
    r"\Gamma": "Γ", r"\Delta": "Δ", r"\Theta": "Θ", r"\Lambda": "Λ",
    r"\Xi": "Ξ", r"\Pi": "Π", r"\Sigma": "Σ", r"\Phi": "Φ",
    r"\Psi": "Ψ", r"\Omega": "Ω",
    # Operators & relations
    r"\sum": "∑", r"\prod": "∏", r"\int": "∫", r"\partial": "∂",
    r"\nabla": "∇", r"\infty": "∞",
    r"\rightarrow": "→", r"\to": "→", r"\leftarrow": "←",
    r"\leftrightarrow": "↔", r"\Rightarrow": "⇒", r"\Leftarrow": "⇐",
    r"\Leftrightarrow": "⇔", r"\rightleftharpoons": "⇌",
    r"\le": "≤", r"\leq": "≤", r"\ge": "≥", r"\geq": "≥",
    r"\ne": "≠", r"\neq": "≠", r"\approx": "≈", r"\equiv": "≡",
    r"\sim": "∼", r"\propto": "∝",
    r"\times": "×", r"\cdot": "·", r"\div": "÷", r"\pm": "±", r"\mp": "∓",
    r"\circ": "°", r"\degree": "°", r"\prime": "′",
    r"\in": "∈", r"\notin": "∉", r"\subset": "⊂", r"\subseteq": "⊆",
    r"\cup": "∪", r"\cap": "∩", r"\forall": "∀", r"\exists": "∃",
    # Common named functions/operators
    r"\max": "max", r"\min": "min", r"\ln": "ln", r"\log": "log",
    r"\exp": "exp", r"\sin": "sin", r"\cos": "cos", r"\tan": "tan",
    r"\lim": "lim",
}

_FRAC_UNICODE = {
    ("1", "2"): "½", ("1", "3"): "⅓", ("2", "3"): "⅔",
    ("1", "4"): "¼", ("3", "4"): "¾",
}


def _extract_braced(s, start_idx):
    """Extract balanced {...} group starting at start_idx; returns (content, next_idx)."""
    if start_idx >= len(s) or s[start_idx] != "{":
        return None, start_idx
    depth = 0
    for i in range(start_idx, len(s)):
        if s[i] == "{":
            depth += 1
        elif s[i] == "}":
            depth -= 1
            if depth == 0:
                return s[start_idx + 1:i], i + 1
    return s[start_idx + 1:], len(s)


def _needs_parens(expr):
    expr = expr.strip()
    if len(expr) <= 1:
        return False
    if expr.startswith("(") and expr.endswith(")"):
        return False
    return any(op in expr for op in ("+", "-", "−", " "))


def _convert_math_expr(expr):
    s = expr.strip()
    # Strip formatting wrappers like \text{...}, \mathrm{...}, \mathbf{...}, \operatorname{...}
    for cmd in (r"\text", r"\mathrm", r"\mathbf", r"\mathit", r"\operatorname", r"\mathsf"):
        while cmd + "{" in s:
            idx = s.find(cmd + "{")
            inner, end_idx = _extract_braced(s, idx + len(cmd))
            s = s[:idx] + inner + s[end_idx:]

    # Remove sizing / spacing commands
    s = re.sub(r"\\(left|right|big|Big|bigg|Bigg)\b", "", s)
    s = re.sub(r"\\[,;!]", " ", s)
    s = re.sub(r"\\q?quad\b", " ", s)

    # Convert \frac{num}{den} iteratively (handles nested fractions)
    while r"\frac{" in s:
        idx = s.find(r"\frac{")
        num_raw, after_num = _extract_braced(s, idx + 5)
        den_raw, after_den = _extract_braced(s, after_num)
        if num_raw is None or den_raw is None:
            break
        num = _convert_math_expr(num_raw)
        den = _convert_math_expr(den_raw)
        if (num, den) in _FRAC_UNICODE:
            rep = _FRAC_UNICODE[(num, den)]
        else:
            num_s = f"({num})" if _needs_parens(num) else num
            den_s = f"({den})" if _needs_parens(den) else den
            rep = f"{num_s} / {den_s}"
        s = s[:idx] + rep + s[after_den:]

    # Convert \sqrt{x}
    while r"\sqrt{" in s:
        idx = s.find(r"\sqrt{")
        inner_raw, after = _extract_braced(s, idx + 5)
        if inner_raw is None:
            break
        inner = _convert_math_expr(inner_raw)
        rep = f"√({inner})" if len(inner) > 1 else f"√{inner}"
        s = s[:idx] + rep + s[after:]

    # Replace LaTeX symbol commands (longest first to avoid prefix collisions)
    for cmd in sorted(_LATEX_SYMBOLS.keys(), key=len, reverse=True):
        s = re.sub(re.escape(cmd) + r"(?![A-Za-z])", _LATEX_SYMBOLS[cmd], s)

    # Convert prime apostrophe in math (e.g. G' -> G′)
    s = s.replace("'", "′")

    # Convert _{...} and _x subscripts
    def _sub_replace(content):
        translated = content.translate(_SUB_MAP)
        return translated

    while "_{" in s:
        idx = s.find("_{")
        inner, end_idx = _extract_braced(s, idx + 1)
        s = s[:idx] + _sub_replace(inner) + s[end_idx:]
    s = re.sub(r"_([A-Za-z0-9+\-=()])", lambda m: m.group(1).translate(_SUB_MAP), s)

    # Convert ^{...} and ^x superscripts
    def _sup_replace(content):
        translated = content.translate(_SUP_MAP)
        return translated

    while "^{" in s:
        idx = s.find("^{")
        inner, end_idx = _extract_braced(s, idx + 1)
        s = s[:idx] + _sup_replace(inner) + s[end_idx:]
    s = re.sub(r"\^([A-Za-z0-9+\-=()°′])", lambda m: m.group(1).translate(_SUP_MAP), s)

    # Clean up remaining braces and collapse whitespace
    s = s.replace("{", "").replace("}", "")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def latex_to_unicode(text):
    """Convert LaTeX math ($...$, $$...$$, or raw LaTeX commands) into clean Unicode."""
    if not text:
        return ""
    s = str(text)

    # Convert $$...$$ display math blocks
    s = re.sub(r"\$\$(.+?)\$\$", lambda m: _convert_math_expr(m.group(1)), s, flags=re.DOTALL)
    # Convert $...$ inline math blocks
    s = re.sub(r"\$([^$\n]+?)\$", lambda m: _convert_math_expr(m.group(1)), s)

    # Also convert standalone raw LaTeX commands if present outside $...$
    if "\\" in s or "_{" in s or "^{" in s:
        if re.search(r"\\(frac|sqrt|Delta|alpha|beta|gamma|sum|rightarrow|le|ge|max|min|circ|times|cdot|pm|approx)|[_^]\{", s):
            s = _convert_math_expr(s)
    return s


def fit_font_size(text, box_w_px, box_h_px, size_pt, min_pt=10.0):
    """Estimate wrapped text height and shrink font size down to min_pt if it exceeds box capacity."""
    if not text or box_w_px <= 0 or box_h_px <= 0:
        return size_pt
    box_w_pt = max(box_w_px * PX_TO_IN_X * 72.0 - 6.0, 12.0)
    box_h_pt = max(box_h_px * PX_TO_IN_Y * 72.0 - 3.0, 10.0)
    paragraphs = str(text).split("\n")

    def _needed_height(pt):
        chars_per_line = max(box_w_pt / pt, 1.0)
        total_lines = 0
        for para in paragraphs:
            if not para:
                total_lines += 1
                continue
            em_width = sum(1.02 if ord(ch) > 0x2E80 else 0.58 for ch in para)
            total_lines += max(1, math.ceil(em_width / chars_per_line))
        return total_lines * pt * 1.32

    pt = float(size_pt)
    while pt > min_pt and _needed_height(pt) > box_h_pt:
        pt = max(min_pt, round(pt - 0.5, 1))
    return pt


def load_scheme(scheme_id, script_dir):
    path = os.path.join(script_dir, "..", "catalogs", "color-schemes.json")
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    for s in data["schemes"]:
        if s["id"] == scheme_id:
            return s["tokens"]
    return data["schemes"][0]["tokens"]


def add_line(slide, x, y, w, h, color_hex):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, px_x(x), px_y(y), px_x(w), px_y(max(h, 1.5)))
    shape.fill.solid()
    shape.fill.fore_color.rgb = hex_rgb(color_hex)
    shape.line.fill.background()
    return shape


def add_box(slide, x, y, w, h, fill_hex=None, line_hex=None):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, px_x(x), px_y(y), px_x(w), px_y(h))
    if fill_hex:
        shape.fill.solid()
        shape.fill.fore_color.rgb = hex_rgb(fill_hex)
    else:
        shape.fill.background()
    if line_hex:
        shape.line.color.rgb = hex_rgb(line_hex)
        shape.line.width = Pt(1)
    else:
        shape.line.fill.background()
    return shape


def add_text(slide, x, y, w, h, text, size_pt=18, bold=False, color="#111111",
             align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP, font_name=FONT_KR,
             auto_fit=True, min_size_pt=10):
    clean_text = latex_to_unicode(text)
    fitted_pt = fit_font_size(clean_text, w, h, size_pt, min_pt=min_size_pt) if auto_fit else size_pt
    tb = slide.shapes.add_textbox(px_x(x), px_y(y), px_x(w), px_y(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    if auto_fit and fitted_pt < size_pt:
        tf.auto_size = MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = clean_text
    run.font.name = font_name
    run.font.size = Pt(fitted_pt)
    run.font.bold = bold
    run.font.color.rgb = hex_rgb(color)
    return tb


def render_master(slide, meta, tokens, page_num, total_pages):
    # Background
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = hex_rgb(tokens["bgCanvas"])

    # Fixed Master Anchor: Logo (72, 44)
    logo_text = f"{meta.get('org', 'UNIV.')}  |  {meta.get('dept', '')}"
    add_text(slide, 72, 40, 760, 44, logo_text, size_pt=13, bold=True, color=tokens["textPrimary"], valign=MSO_ANCHOR.MIDDLE)

    # Fixed Master Anchor: Header Meta (right)
    add_text(slide, 1040, 40, 808, 44, meta.get("headerMeta", ""), size_pt=12, color=tokens["textMuted"], align=PP_ALIGN.RIGHT, valign=MSO_ANCHOR.MIDDLE)
    add_line(slide, 72, 100, 1776, 1.5, tokens["borderHairline"])

    # Fixed Master Anchor: Footer & Citation (y=1012)
    add_line(slide, 72, 998, 1776, 1.5, tokens["borderHairline"])
    add_text(slide, 72, 1010, 1480, 40, meta.get("citation", ""), size_pt=11, color=tokens["textMuted"], valign=MSO_ANCHOR.MIDDLE)
    add_text(slide, 1648, 1010, 200, 40, f"{page_num:02d} / {total_pages:02d}", size_pt=12, bold=True, color=tokens["textMuted"], align=PP_ALIGN.RIGHT, valign=MSO_ANCHOR.MIDDLE)


def render_slide_body(slide, sdata, meta, tokens):
    layout = sdata.get("layout", "L03")

    if layout == "L01":
        # Cover (vertically centered)
        add_text(slide, 84, 290, 1400, 46, meta.get("headerMeta", ""), size_pt=16, bold=True, color=tokens["textMuted"])
        add_text(slide, 84, 348, 1520, 210, sdata.get("title", ""), size_pt=48, bold=True, color=tokens["textPrimary"])
        add_text(slide, 84, 570, 1340, 90, sdata.get("subtitle", ""), size_pt=20, color=tokens["textSecondary"])
        add_line(slide, 84, 700, 1600, 2, tokens["textPrimary"])
        add_text(slide, 84, 724, 1400, 46, sdata.get("presenter", ""), size_pt=16, color=tokens["textSecondary"])
        return

    # Section label + Title
    y_cursor = 144
    if sdata.get("section"):
        add_text(slide, 72, y_cursor, 1400, 36, sdata["section"], size_pt=13, bold=True, color=tokens["textMuted"])
        y_cursor += 38
    if sdata.get("title"):
        add_text(slide, 72, y_cursor, 1776, 74, sdata["title"], size_pt=32, bold=True, color=tokens["textPrimary"])
        y_cursor += 96

    if layout == "L03":
        # Notation Chain (vertical center)
        chains = sdata.get("chains", [])
        cy = 340
        for ch in chains:
            add_text(slide, 72, cy, 1776, 36, ch.get("label", ""), size_pt=14, bold=True, color=tokens["textMuted"])
            cy += 42
            nodes = ch.get("nodes", [])
            n_count = max(len(nodes), 1)
            gap = 44
            box_w = int((1776 - gap * (n_count - 1)) / n_count)
            for idx, node in enumerate(nodes):
                nx = 72 + idx * (box_w + gap)
                is_key = (idx == ch.get("keyIndex", -1))
                add_box(slide, nx, cy, box_w, 96,
                        fill_hex=tokens["accentSoft"] if is_key else tokens["bgSubtle"],
                        line_hex=tokens["accent"] if is_key else tokens["borderHairline"])
                add_text(slide, nx + 10, cy + 8, box_w - 20, 80, node, size_pt=18, bold=True,
                         color=tokens["accent"] if is_key else tokens["textPrimary"],
                         align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
                if idx < n_count - 1:
                    add_text(slide, nx + box_w, cy + 20, gap, 56, "→", size_pt=20, color=tokens["textMuted"],
                             align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
            cy += 140
        if sdata.get("note"):
            add_box(slide, 72, cy + 10, 1776, 110, fill_hex=tokens["questionBg"])
            add_line(slide, 72, cy + 10, 1776, 3, tokens["questionBorder"])
            add_text(slide, 100, cy + 28, 1720, 76, sdata["note"], size_pt=18, bold=True, color=tokens["textPrimary"], valign=MSO_ANCHOR.MIDDLE)

    elif layout == "L04":
        # 2-Column Outline Compare (vertically centered)
        cols = sdata.get("columns", [])
        col_w = 848
        for ci, col in enumerate(cols[:2]):
            cx = 72 + ci * (col_w + 80)
            top_y = 310
            add_line(slide, cx, top_y, col_w, 3, tokens["accent"] if ci == 0 else tokens["textPrimary"])
            add_text(slide, cx, top_y + 20, col_w, 52, col.get("heading", ""), size_pt=22, bold=True, color=tokens["textPrimary"])
            iy = top_y + 92
            for item in col.get("items", []):
                add_text(slide, cx, iy, col_w, 42, f"–  {item['head']}", size_pt=18, bold=True, color=tokens["textPrimary"])
                iy += 42
                if item.get("sub"):
                    add_text(slide, cx + 28, iy, col_w - 28, 44, f"· {item['sub']}", size_pt=15, color=tokens["textSecondary"])
                    iy += 54
                else:
                    iy += 16

    elif layout == "L07":
        # Academic Table (vertically centered)
        headers = sdata.get("headers", [])
        rows = sdata.get("rows", [])
        if headers and rows:
            n_rows = len(rows) + 1
            n_cols = len(headers)
            tbl_h = min(560, n_rows * 110)
            top_y = int(128 + (850 - tbl_h) / 2) + 40
            table_shape = slide.shapes.add_table(n_rows, n_cols, px_x(72), px_y(top_y), px_x(1776), px_y(tbl_h))
            table = table_shape.table
            for c, htext in enumerate(headers):
                cell = table.cell(0, c)
                cell.fill.solid()
                cell.fill.fore_color.rgb = hex_rgb(tokens["bgSubtle"])
                p = cell.text_frame.paragraphs[0]
                run = p.add_run()
                run.text = latex_to_unicode(htext)
                run.font.name = FONT_KR
                run.font.size = Pt(15)
                run.font.bold = True
                run.font.color.rgb = hex_rgb(tokens["textPrimary"])
            for r, row in enumerate(rows, start=1):
                highlight = isinstance(row, dict) and row.get("highlight", False)
                cells = row["cells"] if isinstance(row, dict) else row
                for c, val in enumerate(cells):
                    cell = table.cell(r, c)
                    cell.fill.solid()
                    cell.fill.fore_color.rgb = hex_rgb(tokens["accentSoft"] if highlight else tokens["bgSurface"])
                    p = cell.text_frame.paragraphs[0]
                    run = p.add_run()
                    run.text = latex_to_unicode(str(val))
                    run.font.name = FONT_KR
                    run.font.size = Pt(14)
                    run.font.bold = (c == 0)
                    run.font.color.rgb = hex_rgb(tokens["accent"] if (highlight and c == 0) else tokens["textPrimary"])

    elif layout == "L08":
        # Formula & Variables
        add_box(slide, 72, 300, 1776, 220, fill_hex=tokens["bgSubtle"])
        add_line(slide, 72, 300, 1776, 3, tokens["textPrimary"])
        add_text(slide, 96, 336, 1728, 92, sdata.get("formula", ""), size_pt=38, bold=True,
                 color=tokens["textPrimary"], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, font_name="Georgia")
        add_text(slide, 96, 438, 1728, 52, sdata.get("formulaSub", ""), size_pt=17, bold=True,
                 color=tokens["accent"], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        vars_list = sdata.get("variables", [])
        if vars_list:
            vw = int((1776 - 48 * (len(vars_list) - 1)) / len(vars_list))
            for idx, v in enumerate(vars_list):
                vx = 72 + idx * (vw + 48)
                add_line(slide, vx, 576, vw, 1.5, tokens["borderHairline"])
                add_text(slide, vx, 594, vw, 44, v["symbol"], size_pt=19, bold=True, color=tokens["textPrimary"], font_name="Georgia")
                add_text(slide, vx, 646, vw, 130, v["desc"], size_pt=15, color=tokens["textSecondary"])

    elif layout == "L10":
        # Textbook / Journal Cropped Figure Plate (left 60%) + 3 annotations (right 40%)
        add_box(slide, 72, 260, 1080, 640, fill_hex="#FFFFFF", line_hex=tokens["borderHairline"])
        img_rel = sdata.get("imagePath")
        if img_rel:
            img_abs = img_rel if os.path.isabs(img_rel) else os.path.join(os.path.dirname(os.path.abspath(meta.get("_outPath", "."))), img_rel)
            if os.path.exists(img_abs):
                slide.shapes.add_picture(img_abs, px_x(92), px_y(280), width=px_x(1040))
        add_line(slide, 92, 838, 1040, 1, tokens["borderHairline"])
        add_text(slide, 92, 846, 1040, 44, sdata.get("caption", ""), size_pt=11, color=tokens["textMuted"], valign=MSO_ANCHOR.MIDDLE)

        ay = 290
        for idx, ann in enumerate(sdata.get("annotations", [])[:3]):
            add_line(slide, 1200, ay, 648, 1, tokens["borderHairline"])
            add_text(slide, 1200, ay + 14, 648, 30, f"0{idx+1} · {ann.get('tag', '')}", size_pt=12, bold=True, color=tokens["textMuted"])
            add_text(slide, 1200, ay + 46, 648, 42, ann.get("head", ""), size_pt=17, bold=True, color=tokens["textPrimary"])
            add_text(slide, 1200, ay + 90, 648, 84, ann.get("desc", ""), size_pt=14, color=tokens["textSecondary"])
            ay += 200

    elif layout == "L10-sim":
        # Interactive LectureSimulator fallback (left 65%) + 3 concise annotations (right 35%)
        sim_url = sdata.get("simUrl") or sdata.get("simulatorUrl") or sdata.get("simPath") or sdata.get("src") or ""
        snap_rel = sdata.get("snapshotPath") or sdata.get("imagePath")
        add_box(slide, 72, 260, 1140, 640, fill_hex="#FFFFFF", line_hex=tokens["borderHairline"])

        snap_abs = None
        if snap_rel:
            candidates = [snap_rel] if os.path.isabs(snap_rel) else [
                os.path.join(os.path.dirname(os.path.abspath(meta.get("_outPath", "."))), snap_rel),
                os.path.join(meta.get("_deckDir", "."), snap_rel),
            ]
            snap_abs = next((p for p in candidates if os.path.exists(p)), None)

        if snap_abs:
            slide.shapes.add_picture(snap_abs, px_x(92), px_y(280), width=px_x(1100))
        else:
            # Clean academic simulator placeholder box
            add_box(slide, 92, 280, 1100, 540, fill_hex=tokens["bgSubtle"], line_hex=tokens["borderHairline"])
            add_line(slide, 92, 280, 1100, 3, tokens["accent"])
            add_text(slide, 132, 410, 1020, 40, "INTERACTIVE SIMULATOR (HTML)", size_pt=14, bold=True,
                     color=tokens["accent"], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
            add_text(slide, 132, 462, 1020, 74, sdata.get("simTitle") or sdata.get("title") or "Interactive Lecture Simulator",
                     size_pt=24, bold=True, color=tokens["textPrimary"], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
            url_label = f"Simulator: {sim_url}" if sim_url else "Open slides.html for live interactive simulation"
            add_text(slide, 132, 552, 1020, 72, url_label, size_pt=14, color=tokens["textSecondary"],
                     align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

        add_line(slide, 92, 838, 1100, 1, tokens["borderHairline"])
        cap_text = sdata.get("caption", "")
        if sim_url and sim_url not in cap_text:
            cap_text = f"{cap_text}  |  {sim_url}" if cap_text else f"Simulator: {sim_url}"
        add_text(slide, 92, 846, 1100, 44, cap_text, size_pt=11, color=tokens["textMuted"], valign=MSO_ANCHOR.MIDDLE)

        ay = 290
        for idx, ann in enumerate(sdata.get("annotations", [])[:3]):
            add_line(slide, 1248, ay, 600, 1, tokens["borderHairline"])
            add_text(slide, 1248, ay + 14, 600, 30, f"0{idx+1} · {ann.get('tag', '')}", size_pt=12, bold=True, color=tokens["textMuted"])
            add_text(slide, 1248, ay + 46, 600, 42, ann.get("head", ""), size_pt=17, bold=True, color=tokens["textPrimary"])
            add_text(slide, 1248, ay + 90, 600, 84, ann.get("desc", ""), size_pt=14, color=tokens["textSecondary"])
            ay += 200

    elif layout == "L11":
        # Inquiry Question -> Reveal Answer (vertically centered)
        add_box(slide, 72, 290, 1776, 240, fill_hex=tokens["questionBg"])
        add_line(slide, 72, 290, 1776, 3, tokens["questionBorder"])
        add_text(slide, 112, 314, 1696, 38, sdata.get("questionLabel", "생각해 볼 문제"), size_pt=14, bold=True, color=tokens["questionText"])
        add_text(slide, 112, 362, 1696, 146, sdata.get("question", ""), size_pt=26, bold=True, color=tokens["textPrimary"], valign=MSO_ANCHOR.MIDDLE)

        add_box(slide, 72, 574, 1776, 220, fill_hex=tokens["answerBg"], line_hex=tokens["borderHairline"])
        add_line(slide, 72, 574, 1776, 2, tokens["textPrimary"])
        add_text(slide, 112, 596, 1696, 34, "핵심 해설", size_pt=13, bold=True, color=tokens["textMuted"])
        add_text(slide, 112, 638, 1696, 136, sdata.get("answer", ""), size_pt=19, bold=True, color=tokens["textPrimary"], valign=MSO_ANCHOR.MIDDLE)

    elif layout == "L12":
        # Key Takeaways (3 lines, vertically centered)
        items = sdata.get("items", [])
        top_y = 320
        for idx, text in enumerate(items):
            add_line(slide, 72, top_y, 1776, 2 if idx == 0 else 1, tokens["textPrimary"] if idx == 0 else tokens["borderHairline"])
            add_text(slide, 72, top_y + 24, 110, 76, f"0{idx+1}", size_pt=26, bold=True, color=tokens["textMuted"], valign=MSO_ANCHOR.MIDDLE)
            add_text(slide, 192, top_y + 24, 1656, 86, text, size_pt=21, bold=True, color=tokens["textPrimary"], valign=MSO_ANCHOR.MIDDLE)
            top_y += 140
        add_line(slide, 72, top_y, 1776, 1, tokens["borderHairline"])

    # Optional generated image embedding
    img_spec = sdata.get("imageSpec")
    if img_spec and img_spec.get("resolvedPath") and os.path.exists(img_spec["resolvedPath"]):
        slide.shapes.add_picture(img_spec["resolvedPath"], px_x(1160), px_y(280), width=px_x(680))


def build_pptx(deck_path, out_path):
    script_dir = os.path.dirname(os.path.abspath(__file__))
    with open(deck_path, "r", encoding="utf-8") as f:
        deck = json.load(f)

    meta = deck.get("meta", {})
    meta["_outPath"] = out_path
    meta["_deckDir"] = os.path.dirname(os.path.abspath(deck_path))
    tokens = load_scheme(meta.get("colorScheme", "ink-on-white"), script_dir)

    prs = Presentation()
    prs.slide_width = Inches(W_IN)
    prs.slide_height = Inches(H_IN)
    blank_layout = prs.slide_layouts[6]

    slides = deck.get("slides", [])
    for idx, sdata in enumerate(slides, start=1):
        slide = prs.slides.add_slide(blank_layout)
        render_master(slide, meta, tokens, idx, len(slides))
        render_slide_body(slide, sdata, meta, tokens)

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    prs.save(out_path)
    print(f"PPTX built successfully: {out_path} ({len(slides)} slides)")


def main():
    parser = argparse.ArgumentParser(description="Build editable native PPTX from deck.json")
    parser.add_argument("deck", help="Path to deck.json")
    parser.add_argument("--out", required=True, help="Output .pptx file path")
    args = parser.parse_args()
    build_pptx(args.deck, args.out)


if __name__ == "__main__":
    main()
