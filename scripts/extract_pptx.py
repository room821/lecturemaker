#!/usr/bin/env python3
"""
PPTX 스타일·컬러·폰트·로고 앵커·레이아웃 추출기.
기존 교수/교사의 PPTX 파일을 분석해 lecture-maker preset JSON 초안을 생성한다.

Usage:
  python3 scripts/extract_pptx.py input.pptx --out presets/extracted.json --id prof-custom
"""

import argparse
import json
import os
from collections import Counter
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

EMU_PER_INCH = 914400


def emu_to_px(emu, slide_emu, target_px):
    return round((emu / slide_emu) * target_px) if slide_emu else 0


def rgb_to_hex(rgb):
    if rgb is None:
        return None
    return f"#{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}"


def extract_pptx(pptx_path, preset_id="extracted-preset"):
    prs = Presentation(pptx_path)
    sw = prs.slide_width
    sh = prs.slide_height
    aspect = round(sw / sh, 3)

    fonts = Counter()
    text_colors = Counter()
    fill_colors = Counter()
    repeated_positions = Counter()
    logo_candidates = []
    slide_summaries = []

    total_slides = len(prs.slides)

    for idx, slide in enumerate(prs.slides, start=1):
        blocks = []
        for shape in slide.shapes:
            x = emu_to_px(shape.left, sw, 1920)
            y = emu_to_px(shape.top, sh, 1080)
            w = emu_to_px(shape.width, sw, 1920)
            h = emu_to_px(shape.height, sh, 1080)

            pos_key = (round(x / 10) * 10, round(y / 10) * 10, round(w / 10) * 10, round(h / 10) * 10)
            repeated_positions[pos_key] += 1

            if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                if y < 180 or y > 900:
                    logo_candidates.append({"slide": idx, "x": x, "y": y, "w": w, "h": h})
                blocks.append({"type": "image", "bbox": [x, y, w, h]})
            elif shape.has_table:
                blocks.append({
                    "type": "table",
                    "rows": len(shape.table.rows),
                    "cols": len(shape.table.columns),
                    "bbox": [x, y, w, h],
                })
            elif shape.has_text_frame:
                txt = shape.text_frame.text.strip()
                if txt:
                    blocks.append({"type": "text", "chars": len(txt), "bbox": [x, y, w, h]})
                for p in shape.text_frame.paragraphs:
                    for run in p.runs:
                        if run.font.name:
                            fonts[run.font.name] += 1
                        try:
                            if run.font.color and run.font.color.type == 1 and run.font.color.rgb:
                                text_colors[rgb_to_hex(run.font.color.rgb)] += 1
                        except Exception:
                            pass

            try:
                if shape.fill and shape.fill.type == 1 and shape.fill.fore_color.rgb:
                    fill_colors[rgb_to_hex(shape.fill.fore_color.rgb)] += 1
            except Exception:
                pass

        slide_summaries.append({
            "slide": idx,
            "layoutName": slide.slide_layout.name if slide.slide_layout else "unknown",
            "blockCount": len(blocks),
            "blocks": blocks[:8],
        })

    # Detect recurring anchor boxes (appearing on >= 50% of slides)
    recurring = [
        {"x": k[0], "y": k[1], "w": k[2], "h": k[3], "count": c}
        for k, c in repeated_positions.most_common(10)
        if total_slides >= 2 and c >= max(2, total_slides // 2)
    ]

    # Pick likely accent color (non-white, non-pure-black)
    non_neutral = [
        c for c, _ in (text_colors + fill_colors).most_common(20)
        if c not in ("#FFFFFF", "#000000", "#111111", "#222222", "#333333", "#F4F4F5", "#F8FAFC")
    ]
    accent = non_neutral[0] if non_neutral else "#18181B"

    primary_logo = logo_candidates[0] if logo_candidates else {"x": 72, "y": 44, "w": 320, "h": 40}

    preset = {
        "presetId": preset_id,
        "displayName": f"Extracted from {os.path.basename(pptx_path)}",
        "sourcePptx": os.path.abspath(pptx_path),
        "canvas": {
            "widthIn": round(sw / EMU_PER_INCH, 3),
            "heightIn": round(sh / EMU_PER_INCH, 3),
            "aspectRatio": "16:9" if abs(aspect - 1.778) < 0.05 else str(aspect),
        },
        "extractedFonts": [f for f, _ in fonts.most_common(5)],
        "extractedColors": {
            "textTop": [c for c, _ in text_colors.most_common(6)],
            "fillTop": [c for c, _ in fill_colors.most_common(6)],
            "suggestedAccent": accent,
        },
        "colorScheme": "ink-on-white",
        "verbosity": "shorthand",
        "question": {"mode": "active", "label": "생각해 볼 문제", "revealAnswerOnClick": True},
        "flow": {"mode": "step-reveal", "transition": "subtle-fade"},
        "anchor": {
            "logoBoxPx": primary_logo,
            "recurringAnchorsPx": recurring,
            "logoPosition": "top-left" if primary_logo["x"] < 960 else "top-right",
        },
        "output": {
            "baseDir": f"./outputs/{preset_id}",
            "folderPattern": "{course}/{date}-{slug}",
            "formats": ["html", "pptx", "pdf"],
        },
        "slideLayoutAudit": slide_summaries,
    }
    return preset


def main():
    parser = argparse.ArgumentParser(description="Extract style, colors, fonts, and anchors from PPTX")
    parser.add_argument("pptx", help="Path to source .pptx file")
    parser.add_argument("--out", help="Output preset JSON path")
    parser.add_argument("--id", default="extracted-preset", help="Preset ID")
    args = parser.parse_args()

    result = extract_pptx(args.pptx, args.id)
    out_json = json.dumps(result, ensure_ascii=False, indent=2)

    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(out_json + "\n")
        print(f"Extracted preset saved to: {args.out}")
    else:
        print(out_json)


if __name__ == "__main__":
    main()
