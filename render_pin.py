#!/usr/bin/env python3
"""
DeskCheatSheet Offline Pinterest Pin Renderer (1000x1500 px PNG via Pillow)

Zero external API calls required (no GEMINI_API_KEY needed).
Generates high-contrast vertical 2:3 cheat-sheet cards into `pins/` and checks
`published_pins.json` to prevent duplicate publishing in daily autonomous runs.

Examples:
  python render_pin.py \
    --title "XLOOKUP in Excel: Complete Formula Cheat Sheet" \
    --category excel \
    --bullets \
      "Defaults to exact match — no FALSE needed" \
      "Look left, right, or spill multiple columns at once" \
      "Built-in fallback replaces IFERROR cleanly"

  python render_pin.py --from-md content/excel/excel-xlookup-cheat-sheet.md
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

import build

BASE_DIR = Path(__file__).resolve().parent
PINS_DIR = BASE_DIR / "pins"
PUBLISHED_LOG_PATH = BASE_DIR / "published_pins.json"

PIN_WIDTH = 1000
PIN_HEIGHT = 1500

CATEGORY_THEMES: Dict[str, Dict[str, Any]] = {
    "excel": {
        "label": "EXCEL FORMULA CHEAT SHEET",
        "subtitle": "Save this card for instant copy-ready spreadsheet syntax",
        "header_top": (6, 78, 59),
        "header_bottom": (15, 118, 110),
        "accent": (16, 185, 129),
        "pill_bg": (209, 250, 229),
        "pill_fg": (6, 95, 70),
        "card_tint": (236, 253, 245),
    },
    "windows-11": {
        "label": "WINDOWS 11 FIX CHEAT SHEET",
        "subtitle": "Step-by-step commands & safe fixes for Windows 11 errors",
        "header_top": (23, 37, 84),
        "header_bottom": (29, 78, 216),
        "accent": (59, 130, 246),
        "pill_bg": (219, 234, 254),
        "pill_fg": (30, 64, 175),
        "card_tint": (239, 246, 255),
    },
    "ai-prompts": {
        "label": "WORK AI PROMPT CHEAT SHEET",
        "subtitle": "Copy-paste workplace prompts with zero AI fluff",
        "header_top": (59, 7, 100),
        "header_bottom": (109, 40, 217),
        "accent": (139, 92, 246),
        "pill_bg": (237, 233, 254),
        "pill_fg": (91, 33, 182),
        "card_tint": (245, 243, 255),
    },
    "google-sheets": {
        "label": "GOOGLE SHEETS CHEAT SHEET",
        "subtitle": "Copy-ready QUERY, IMPORTRANGE & array formulas for Google Sheets",
        "header_top": (8, 72, 41),
        "header_bottom": (15, 157, 88),
        "accent": (15, 157, 88),
        "pill_bg": (220, 252, 231),
        "pill_fg": (10, 108, 59),
        "card_tint": (240, 253, 244),
    },
    "sql-regex": {
        "label": "SQL & REGEX CHEAT SHEET",
        "subtitle": "Copy-paste SQL queries, window functions & regex patterns",
        "header_top": (110, 48, 10),
        "header_bottom": (217, 119, 6),
        "accent": (217, 119, 6),
        "pill_bg": (254, 243, 199),
        "pill_fg": (146, 64, 14),
        "card_tint": (255, 251, 235),
    },
    "dev-tools": {
        "label": "VS CODE & TERMINAL GUIDE",
        "subtitle": "Fast shortcuts & safe CLI one-liners for VS Code, Git & Bash",
        "header_top": (20, 42, 102),
        "header_bottom": (37, 99, 235),
        "accent": (37, 99, 235),
        "pill_bg": (219, 234, 254),
        "pill_fg": (30, 64, 175),
        "card_tint": (239, 246, 255),
    },
    "calculators": {
        "label": "FREE ONLINE TOOL",
        "subtitle": "Instant browser tool with live formulas & reference tables",
        "header_top": (120, 53, 15),
        "header_bottom": (180, 83, 9),
        "accent": (245, 158, 11),
        "pill_bg": (254, 243, 199),
        "pill_fg": (146, 64, 14),
        "card_tint": (255, 251, 235),
    },
}

TOOL_DOMAIN_TAGS: Dict[str, str] = {
    "excel": "EXCEL",
    "windows-11": "WINDOWS 11",
    "ai-prompts": "AI PROMPTS",
    "google-sheets": "GOOGLE SHEETS",
    "sql-regex": "SQL & REGEX",
    "dev-tools": "VS CODE & TERMINAL",
}


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    """Locate a crisp sans-serif TrueType font across Windows, Linux, and macOS."""
    candidates = (
        [
            r"C:\Windows\Fonts\segoeuib.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
            r"C:\Windows\Fonts\calibrib.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        ]
        if bold
        else [
            r"C:\Windows\Fonts\segoeui.ttf",
            r"C:\Windows\Fonts\arial.ttf",
            r"C:\Windows\Fonts\calibri.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "/System/Library/Fonts/Supplemental/Arial.ttf",
        ]
    )
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def load_mono_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    """Locate a crisp monospace TrueType font for Variant C formula/command cards."""
    candidates = (
        [
            r"C:\Windows\Fonts\consolab.ttf",
            r"C:\Windows\Fonts\courbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
        ]
        if bold
        else [
            r"C:\Windows\Fonts\consola.ttf",
            r"C:\Windows\Fonts\cour.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
        ]
    )
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return load_font(size, bold=bold)


def wrap_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.ImageFont,
    max_width: int,
    max_lines: int = 3,
) -> List[str]:
    words = str(text or "").split()
    if not words:
        return []

    def _width(s: str) -> int:
        bb = draw.textbbox((0, 0), s, font=font)
        return bb[2] - bb[0]

    lines: List[str] = []
    idx = 0
    while idx < len(words) and len(lines) < max_lines:
        if len(lines) == max_lines - 1:
            remaining = words[idx:]
            full_last = " ".join(remaining)
            if _width(full_last) <= max_width:
                lines.append(full_last)
            else:
                kept: List[str] = []
                for w in remaining:
                    cand = " ".join(kept + [w]) + "…"
                    if _width(cand) <= max_width:
                        kept.append(w)
                    else:
                        break
                if kept:
                    lines.append(" ".join(kept).rstrip(".,;:—- ") + "…")
                else:
                    last = remaining[0]
                    while len(last) > 2 and _width(last + "…") > max_width:
                        last = last[:-1]
                    lines.append(last.rstrip() + "…")
            break

        current = words[idx]
        idx += 1
        while idx < len(words):
            cand = f"{current} {words[idx]}"
            if _width(cand) <= max_width:
                current = cand
                idx += 1
            else:
                break
        lines.append(current)

    return lines


def draw_vertical_gradient(
    img: Image.Image,
    top_color: Tuple[int, int, int],
    bottom_color: Tuple[int, int, int],
    height: int,
) -> None:
    draw = ImageDraw.Draw(img)
    width = img.width
    for y in range(height):
        ratio = y / max(1, height - 1)
        r = int(top_color[0] + (bottom_color[0] - top_color[0]) * ratio)
        g = int(top_color[1] + (bottom_color[1] - top_color[1]) * ratio)
        b = int(top_color[2] + (bottom_color[2] - top_color[2]) * ratio)
        draw.line([(0, y), (width, y)], fill=(r, g, b))


def is_already_published(slug: str) -> bool:
    if not PUBLISHED_LOG_PATH.exists():
        return False
    try:
        data = json.loads(PUBLISHED_LOG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    return any(entry.get("slug") == slug for entry in data.get("published", []))


def _draw_footer_bar(
    draw: ImageDraw.ImageDraw,
    theme: Dict[str, Any],
    site_domain: str,
    cta_text: str,
) -> None:
    footer_top = 1330
    footer_mid_y = footer_top + (PIN_HEIGHT - footer_top) // 2 + 3
    draw.rectangle([(0, footer_top), (PIN_WIDTH, PIN_HEIGHT)], fill=(15, 23, 42))
    draw.rectangle([(0, footer_top), (PIN_WIDTH, footer_top + 6)], fill=theme["accent"])

    font_brand = load_font(34, bold=True)
    font_footer = load_font(25, bold=False)
    font_cta = load_font(23, bold=True)

    lx, ly = 64, footer_mid_y - 30
    draw.rounded_rectangle([(lx, ly), (lx + 60, ly + 60)], radius=14, fill=theme["accent"])
    draw.line([(lx + 15, ly + 19), (lx + 45, ly + 19)], fill=(255, 255, 255), width=4)
    draw.line([(lx + 15, ly + 30), (lx + 34, ly + 30)], fill=(255, 255, 255), width=4)
    draw.line([(lx + 15, ly + 41), (lx + 40, ly + 41)], fill=(255, 255, 255), width=4)

    draw.text((142, footer_mid_y - 16), "DESKCHEATSHEET", fill=(255, 255, 255), font=font_brand, anchor="lm")
    draw.text((142, footer_mid_y + 20), site_domain, fill=(148, 163, 184), font=font_footer, anchor="lm")

    cb = draw.textbbox((0, 0), cta_text, font=font_cta)
    cta_w = (cb[2] - cb[0]) + 44
    cta_h = 54
    cta_x2 = PIN_WIDTH - 56
    cta_x1 = cta_x2 - cta_w
    cta_y1 = footer_mid_y - cta_h // 2
    draw.rounded_rectangle([(cta_x1, cta_y1), (cta_x2, cta_y1 + cta_h)], radius=27, fill=theme["accent"])
    draw.text(((cta_x1 + cta_x2) // 2, footer_mid_y), cta_text, fill=(255, 255, 255), font=font_cta, anchor="mm")


def _render_variant_b(
    *,
    title: str,
    subtitle: str,
    bullets: List[str],
    norm_cat: str,
    theme: Dict[str, Any],
    site_domain: str,
    tool_mode: bool,
    hook_badge: Optional[str],
) -> Image.Image:
    """Variant B: High-contrast bold poster cover ('Cheat Sheet / Quick Fix') with oversized title & badge."""
    img = Image.new("RGB", (PIN_WIDTH, PIN_HEIGHT), theme["header_top"])
    draw_vertical_gradient(img, theme["header_top"], (15, 23, 42), PIN_HEIGHT)
    draw = ImageDraw.Draw(img)

    # Subtle geometric dot grid
    dot_col = tuple(min(255, c + 24) for c in theme["header_top"])
    for gx in range(44, PIN_WIDTH, 56):
        for gy in range(44, PIN_HEIGHT - 170, 56):
            draw.ellipse([(gx - 2, gy - 2), (gx + 2, gy + 2)], fill=dot_col)

    # Top accent ribbon
    draw.rectangle([(0, 0), (PIN_WIDTH, 14)], fill=theme["accent"])

    font_top_badge = load_font(26, bold=True)
    font_domain = load_font(24, bold=True)
    font_huge = load_font(68, bold=True)
    font_sub = load_font(32, bold=False)
    font_chip = load_font(26, bold=True)
    font_big_cta = load_font(30, bold=True)

    # Top centered eyebrow badge (FREE TOOL / 1-CLICK COPY / SAVE FOR LATER)
    badge_txt = (hook_badge or ("FREE ONLINE TOOL" if tool_mode else "SAVE FOR LATER")).upper()
    bb = draw.textbbox((0, 0), badge_txt, font=font_top_badge)
    bw = (bb[2] - bb[0]) + 64
    bh = 60
    bx1 = (PIN_WIDTH - bw) // 2
    by1 = 76
    badge_bg = (254, 243, 199) if tool_mode else theme["accent"]
    badge_fg = (146, 64, 14) if tool_mode else (255, 255, 255)
    draw.rounded_rectangle([(bx1, by1), (bx1 + bw, by1 + bh)], radius=30, fill=badge_bg)
    draw.text((PIN_WIDTH // 2, by1 + bh // 2), badge_txt, fill=badge_fg, font=font_top_badge, anchor="mm")

    # Category subtitle tag above main poster card
    cat_tag = TOOL_DOMAIN_TAGS.get(norm_cat, theme["label"])
    cat_line = f"{cat_tag} · QUICK REFERENCE" if not tool_mode else f"{cat_tag} · 100% FREE IN BROWSER"
    draw.text((PIN_WIDTH // 2, 178), cat_line, fill=(203, 213, 225), font=font_domain, anchor="mm")

    # Central high-contrast dark poster card
    c_left, c_top, c_right, c_bot = 64, 228, PIN_WIDTH - 64, 1110
    draw.rounded_rectangle(
        [(c_left + 8, c_top + 10), (c_right + 8, c_bot + 10)],
        radius=32,
        fill=(7, 12, 24),
    )
    draw.rounded_rectangle(
        [(c_left, c_top), (c_right, c_bot)],
        radius=32,
        fill=(15, 23, 42),
        outline=theme["accent"],
        width=4,
    )
    # Accent bar at top inside card
    draw.rounded_rectangle([(c_left + 44, c_top + 42), (c_left + 184, c_top + 54)], radius=6, fill=theme["accent"])

    # Oversized punchy headline (up to 4 lines)
    title_lines = wrap_text(draw, title, font_huge, max_width=784, max_lines=4)
    ty = c_top + 88
    for line in title_lines:
        draw.text((c_left + 44, ty), line, fill=(255, 255, 255), font=font_huge)
        ty += 84

    # Crisp subtitle
    sub_lines = wrap_text(draw, subtitle, font_sub, max_width=784, max_lines=3)
    sy = max(ty + 26, c_top + 465)
    for line in sub_lines:
        draw.text((c_left + 44, sy), line, fill=(203, 213, 225), font=font_sub)
        sy += 48

    # Two concise highlight rows inside bottom of card
    hy = max(sy + 34, c_bot - 220)
    for item in bullets[:2]:
        if hy + 72 > c_bot - 28:
            break
        draw.rounded_rectangle(
            [(c_left + 44, hy), (c_right - 44, hy + 68)],
            radius=16,
            fill=(30, 41, 59),
            outline=(51, 65, 85),
            width=2,
        )
        draw.ellipse([(c_left + 66, hy + 24), (c_left + 86, hy + 44)], fill=theme["accent"])
        chip_lines = wrap_text(draw, item, font_chip, max_width=680, max_lines=1)
        if chip_lines:
            draw.text((c_left + 104, hy + 34), chip_lines[0], fill=(241, 245, 249), font=font_chip, anchor="lm")
        hy += 84

    # Wide prominent CTA button below card
    cta_y1, cta_y2 = 1156, 1256
    draw.rounded_rectangle([(120, cta_y1), (PIN_WIDTH - 120, cta_y2)], radius=50, fill=theme["accent"])
    big_cta = "OPEN FREE BROWSER TOOL ->" if tool_mode else "SAVE & COPY CHEAT SHEET ->"
    draw.text((PIN_WIDTH // 2, (cta_y1 + cta_y2) // 2), big_cta, fill=(255, 255, 255), font=font_big_cta, anchor="mm")

    _draw_footer_bar(draw, theme, site_domain, "1-CLICK COPY" if not tool_mode else "NO SIGN-UP")
    return img


def _render_variant_c(
    *,
    title: str,
    subtitle: str,
    bullets: List[str],
    norm_cat: str,
    theme: Dict[str, Any],
    site_domain: str,
    tool_mode: bool,
    before_snippet: Optional[str],
    after_snippet: Optional[str],
    hook_badge: Optional[str],
) -> Image.Image:
    """Variant C: 'Before -> After' formula / command / workflow preview card."""
    img = Image.new("RGB", (PIN_WIDTH, PIN_HEIGHT), (241, 245, 249))
    draw = ImageDraw.Draw(img)

    # Clean top light editorial header (0..420 px) with bold category accent strip
    draw.rectangle([(0, 0), (PIN_WIDTH, 420)], fill=(255, 255, 255))
    draw.rectangle([(0, 0), (PIN_WIDTH, 14)], fill=theme["accent"])
    draw.line([(0, 420), (PIN_WIDTH, 420)], fill=(203, 213, 225), width=2)

    font_pill = load_font(23, bold=True)
    font_title = load_font(52, bold=True)
    font_sub = load_font(26, bold=False)
    font_label = load_font(23, bold=True)
    font_code = load_mono_font(29, bold=True)
    font_arrow = load_font(26, bold=True)
    font_mini_h = load_font(22, bold=True)
    font_mini = load_font(24, bold=False)

    # Top pills
    left_pill = (hook_badge or "BEFORE -> AFTER").upper()
    pb = draw.textbbox((0, 0), left_pill, font=font_pill)
    pw = (pb[2] - pb[0]) + 44
    draw.rounded_rectangle([(56, 44), (56 + pw, 94)], radius=25, fill=theme["accent"])
    draw.text((56 + pw // 2, 69), left_pill, fill=(255, 255, 255), font=font_pill, anchor="mm")

    right_tag = "FREE ONLINE TOOL" if tool_mode else TOOL_DOMAIN_TAGS.get(norm_cat, theme["label"])
    rb = draw.textbbox((0, 0), right_tag, font=font_pill)
    rw = (rb[2] - rb[0]) + 40
    rx1 = 56 + pw + 14
    draw.rounded_rectangle([(rx1, 44), (rx1 + rw, 94)], radius=25, fill=theme["pill_bg"])
    draw.text((rx1 + rw // 2, 69), right_tag, fill=theme["pill_fg"], font=font_pill, anchor="mm")

    # Headline
    title_lines = wrap_text(draw, title, font_title, max_width=888, max_lines=3)
    ty = 118
    for line in title_lines:
        draw.text((56, ty), line, fill=(15, 23, 42), font=font_title)
        ty += 62

    max_sub_lines = 2 if (ty + 18 + 68) <= 406 else 1
    sub_lines = wrap_text(draw, subtitle, font_sub, max_width=888, max_lines=max_sub_lines)
    sy = ty + 18
    for line in sub_lines:
        draw.text((56, sy), line, fill=(71, 85, 105), font=font_sub)
        sy += 34

    # BEFORE panel (446..726 px)
    before_txt = (before_snippet or bullets[0]).strip()
    after_txt = (after_snippet or bullets[1]).strip()

    draw.rounded_rectangle(
        [(56, 446), (PIN_WIDTH - 56, 720)],
        radius=24,
        fill=(30, 41, 59),
        outline=(244, 63, 94),
        width=3,
    )
    draw.rounded_rectangle([(84, 472), (350, 514)], radius=21, fill=(255, 228, 230))
    draw.text((217, 493), "BEFORE · SLOW WAY", fill=(190, 18, 60), font=font_label, anchor="mm")
    b_lines = wrap_text(draw, before_txt, font_code, max_width=820, max_lines=3)
    cy = 542
    for bl in b_lines:
        draw.text((84, cy), bl, fill=(254, 205, 211), font=font_code)
        cy += 46

    # Center upgrade arrow pill (738..804 px)
    draw.rounded_rectangle([(310, 738), (PIN_WIDTH - 310, 804)], radius=33, fill=theme["accent"])
    arrow_label = "INSTANT CONVERSION" if tool_mode else "COPY-READY UPGRADE"
    draw.text((PIN_WIDTH // 2, 771), arrow_label, fill=(255, 255, 255), font=font_arrow, anchor="mm")

    # AFTER panel (822..1110 px)
    draw.rounded_rectangle(
        [(56, 822), (PIN_WIDTH - 56, 1110)],
        radius=24,
        fill=(15, 23, 42),
        outline=theme["accent"],
        width=4,
    )
    draw.rounded_rectangle([(84, 848), (382, 890)], radius=21, fill=theme["pill_bg"])
    draw.text((233, 869), "AFTER · CLEAN RESULT", fill=theme["pill_fg"], font=font_label, anchor="mm")
    a_lines = wrap_text(draw, after_txt, font_code, max_width=820, max_lines=4)
    ay = 918
    for al in a_lines:
        draw.text((84, ay), al, fill=(167, 243, 208), font=font_code)
        ay += 44

    # Compact reference takeaway strip (1136..1294 px)
    draw.rounded_rectangle(
        [(56, 1136), (PIN_WIDTH - 56, 1294)],
        radius=20,
        fill=(255, 255, 255),
        outline=(203, 213, 225),
        width=2,
    )
    draw.rectangle([(56, 1136), (72, 1294)], fill=theme["accent"])
    draw.text((96, 1164), "WHY IT WORKS", fill=theme["pill_fg"], font=font_mini_h, anchor="lm")
    note_txt = bullets[2] if len(bullets) >= 3 else bullets[-1]
    n_lines = wrap_text(draw, note_txt, font_mini, max_width=820, max_lines=2)
    ny = 1194
    for nl in n_lines:
        draw.text((96, ny), nl, fill=(15, 23, 42), font=font_mini)
        ny += 36

    _draw_footer_bar(draw, theme, site_domain, "TRY IT FREE" if tool_mode else "COPY FULL GUIDE")
    return img


def render_pin_card(
    *,
    title: str,
    category: str,
    bullets: List[str],
    slug: Optional[str] = None,
    subtitle: Optional[str] = None,
    site_domain: str = "deskcheatsheet.pages.dev",
    output_path: Optional[Path] = None,
    is_tool: bool = False,
    badge_label: Optional[str] = None,
    variant: str = "A",
    before_snippet: Optional[str] = None,
    after_snippet: Optional[str] = None,
) -> Path:
    """
    Render a vertical 1000x1500 px PNG cheat-sheet or interactive tool card using Pillow.
    Supports 3 visual layout variants:
      - 'A': Classic 3-step numbered takeaway cards (default, used by RSS pipeline)
      - 'B': High-contrast bold poster cover ('Cheat Sheet / Quick Fix' + badge)
      - 'C': 'Before -> After' formula/command/workflow comparison preview
    """
    norm_cat = category.strip().lower()
    if norm_cat not in CATEGORY_THEMES:
        norm_cat = "excel"
    theme = CATEGORY_THEMES[norm_cat]
    tool_mode = bool(is_tool or norm_cat == "calculators")
    norm_variant = (variant or "A").strip().upper()
    if norm_variant not in ("A", "B", "C"):
        norm_variant = "A"

    clean_slug = build.slugify(slug or title)
    clean_bullets = [str(b).strip() for b in bullets if str(b).strip()][:3]
    while len(clean_bullets) < 3:
        clean_bullets.append("Copy-ready formulas, tables & FAQ inside the full guide")
    sub_text = (subtitle or theme["subtitle"]).strip()

    if norm_variant == "B":
        img = _render_variant_b(
            title=title,
            subtitle=sub_text,
            bullets=clean_bullets,
            norm_cat=norm_cat,
            theme=theme,
            site_domain=site_domain,
            tool_mode=tool_mode,
            hook_badge=badge_label,
        )
    elif norm_variant == "C":
        img = _render_variant_c(
            title=title,
            subtitle=sub_text,
            bullets=clean_bullets,
            norm_cat=norm_cat,
            theme=theme,
            site_domain=site_domain,
            tool_mode=tool_mode,
            before_snippet=before_snippet,
            after_snippet=after_snippet,
            hook_badge=badge_label,
        )
    else:
        img = Image.new("RGB", (PIN_WIDTH, PIN_HEIGHT), (248, 250, 252))

        # 1. Top Header Banner (0..490 px)
        header_h = 490
        draw_vertical_gradient(img, theme["header_top"], theme["header_bottom"], header_h)
        draw = ImageDraw.Draw(img)

        # Subtle decorative grid overlay
        grid_col = tuple(min(255, c + 18) for c in theme["header_top"])
        for gx in range(40, PIN_WIDTH, 64):
            draw.line([(gx, 0), (gx, header_h)], fill=grid_col, width=1)
        for gy in range(40, header_h, 64):
            draw.line([(0, gy), (PIN_WIDTH, gy)], fill=grid_col, width=1)

        # Bottom accent stripe under header
        draw.rectangle([(0, header_h - 10), (PIN_WIDTH, header_h)], fill=theme["accent"])

        font_pill = load_font(24, bold=True)
        font_title = load_font(66, bold=True)
        font_sub = load_font(30, bold=False)
        font_num = load_font(34, bold=True)
        font_bullet = load_font(36, bold=True)

        pill_text = badge_label or ("FREE ONLINE TOOL" if tool_mode else theme["label"])
        pill_bg = (254, 243, 199) if tool_mode else theme["pill_bg"]
        pill_fg = (146, 64, 14) if tool_mode else theme["pill_fg"]
        pb = draw.textbbox((0, 0), pill_text, font=font_pill)
        pill_w = (pb[2] - pb[0]) + 48
        pill_h = 52
        draw.rounded_rectangle([(64, 58), (64 + pill_w, 58 + pill_h)], radius=26, fill=pill_bg)
        draw.text((64 + pill_w // 2, 58 + pill_h // 2), pill_text, fill=pill_fg, font=font_pill, anchor="mm")

        if tool_mode and norm_cat in TOOL_DOMAIN_TAGS:
            domain_tag = TOOL_DOMAIN_TAGS[norm_cat]
            db = draw.textbbox((0, 0), domain_tag, font=font_pill)
            dw = (db[2] - db[0]) + 40
            dx1 = 64 + pill_w + 16
            draw.rounded_rectangle([(dx1, 58), (dx1 + dw, 58 + pill_h)], radius=26, fill=theme["pill_bg"])
            draw.text((dx1 + dw // 2, 58 + pill_h // 2), domain_tag, fill=theme["pill_fg"], font=font_pill, anchor="mm")

        title_lines = wrap_text(draw, title, font_title, max_width=872, max_lines=3)
        ty = 148
        for line in title_lines:
            draw.text((64, ty), line, fill=(255, 255, 255), font=font_title)
            ty += 82

        sub_lines = wrap_text(draw, sub_text, font_sub, max_width=872, max_lines=2)
        sy = ty + 24
        for line in sub_lines:
            draw.text((64, sy), line, fill=(226, 232, 240), font=font_sub)
            sy += 42

        # 2. Three Spacious Cheat-Sheet Takeaway Cards (540..1290 px)
        card_left = 56
        card_right = PIN_WIDTH - 56
        card_h = 224
        card_gap = 30
        card_y = 544

        for idx, thesis in enumerate(clean_bullets, start=1):
            draw.rounded_rectangle(
                [(card_left + 4, card_y + 6), (card_right + 4, card_y + card_h + 6)],
                radius=24,
                fill=(226, 232, 240),
            )
            draw.rounded_rectangle(
                [(card_left, card_y), (card_right, card_y + card_h)],
                radius=24,
                fill=(255, 255, 255),
                outline=(203, 213, 225),
                width=2,
            )
            draw.rounded_rectangle(
                [(card_left + 16, card_y + 18), (card_left + 118, card_y + card_h - 18)],
                radius=18,
                fill=theme["card_tint"],
            )

            cx = card_left + 67
            cy = card_y + card_h // 2
            r = 37
            draw.ellipse([(cx - r, cy - r), (cx + r, cy + r)], fill=theme["accent"])
            draw.text((cx, cy), f"0{idx}", fill=(255, 255, 255), font=font_num, anchor="mm")

            b_lines = wrap_text(draw, thesis, font_bullet, max_width=704, max_lines=3)
            line_h = 50
            total_h = len(b_lines) * line_h
            by = card_y + (card_h - total_h) // 2
            for bl in b_lines:
                draw.text((card_left + 148, by), bl, fill=(15, 23, 42), font=font_bullet)
                by += line_h

            card_y += card_h + card_gap

        _draw_footer_bar(draw, theme, site_domain, "TRY FREE TOOL" if tool_mode else "SAVE CHEAT SHEET")

    PINS_DIR.mkdir(parents=True, exist_ok=True)
    suffix = "" if norm_variant == "A" else f"-{norm_variant.lower()}"
    out_file = output_path or (PINS_DIR / f"{clean_slug}{suffix}.png")
    out_file.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_file, format="PNG", optimize=True)
    return out_file


def render_pin_variants(
    *,
    title: str,
    category: str,
    bullets: List[str],
    slug: str,
    subtitle: Optional[str] = None,
    site_domain: str = "deskcheatsheet.pages.dev",
    output_dir: Optional[Path] = None,
    is_tool: bool = False,
    variants: Tuple[str, ...] = ("A", "B", "C"),
    hook_titles: Optional[Dict[str, str]] = None,
    before_snippet: Optional[str] = None,
    after_snippet: Optional[str] = None,
) -> Dict[str, Path]:
    """Generate up to 3 visually distinct 1000x1500 px pin variants (A, B, C) for one page."""
    out_root = output_dir or PINS_DIR
    out_root.mkdir(parents=True, exist_ok=True)
    clean_slug = build.slugify(slug)
    rendered: Dict[str, Path] = {}
    badge_map = {
        "A": "FREE ONLINE TOOL" if is_tool else None,
        "B": "FREE TOOL · 1-CLICK COPY" if is_tool else "SAVE FOR LATER",
        "C": "BEFORE -> AFTER",
    }
    for v in variants:
        nv = v.strip().upper()
        if nv not in ("A", "B", "C"):
            continue
        v_title = (hook_titles or {}).get(nv) or title
        fname = f"{clean_slug}.png" if nv == "A" else f"{clean_slug}-{nv.lower()}.png"
        rendered[nv] = render_pin_card(
            title=v_title,
            category=category,
            bullets=bullets,
            slug=clean_slug,
            subtitle=subtitle,
            site_domain=site_domain,
            output_path=out_root / fname,
            is_tool=is_tool,
            badge_label=badge_map.get(nv),
            variant=nv,
            before_snippet=before_snippet,
            after_snippet=after_snippet,
        )
    return rendered


def extract_from_markdown(md_path: Path) -> Tuple[str, str, str, str, List[str]]:
    raw = md_path.read_text(encoding="utf-8")
    meta, body = build.parse_frontmatter(raw)
    slug = str(meta.get("slug") or build.slugify(md_path.stem))
    category = str(meta.get("category") or md_path.parent.name).strip().lower()
    title = str(meta.get("title") or slug.replace("-", " ").title())
    description = str(meta.get("description") or "")
    highlights = meta.get("pin_highlights")
    if isinstance(highlights, list) and highlights:
        bullets = [str(x) for x in highlights[:3]]
    else:
        bullets = re.findall(r"^##\s+(.+)$", body, flags=re.MULTILINE)[:3]
    return slug, category, title, description, bullets


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Render a 1000x1500 px Pinterest PNG card into pins/ using Pillow (offline, no API key)."
    )
    parser.add_argument("--title", help="Headline shown on the Pinterest card.")
    parser.add_argument(
        "--category",
        choices=tuple(CATEGORY_THEMES.keys()),
        default="excel",
        help="Article category theme (excel, windows-11, ai-prompts, calculators).",
    )
    parser.add_argument(
        "--bullets",
        nargs="+",
        help="3 short thesis points to display on the card.",
    )
    parser.add_argument("--slug", help="Optional filename slug (defaults to slugified title).")
    parser.add_argument("--subtitle", help="Optional subtitle under the card headline.")
    parser.add_argument(
        "--from-md",
        type=Path,
        help="Load title, category, slug, and top 3 theses automatically from a Markdown article.",
    )
    parser.add_argument(
        "--site-domain",
        default="deskcheatsheet.pages.dev",
        help="Domain shown in the card footer.",
    )
    parser.add_argument("--out", type=Path, help="Optional explicit PNG output path.")
    parser.add_argument(
        "--skip-if-published",
        action="store_true",
        help="Exit cleanly without overwriting if slug already exists in published_pins.json.",
    )
    parser.add_argument(
        "--tool",
        action="store_true",
        help="Render card with the 'FREE ONLINE TOOL' badge and 'TRY FREE TOOL' CTA.",
    )
    parser.add_argument(
        "--variant",
        choices=("A", "B", "C", "all"),
        default="A",
        help="Visual template variant: A (classic 3-step), B (bold cover), C (Before -> After), or all.",
    )
    parser.add_argument("--before", help="Optional Before snippet for Variant C.")
    parser.add_argument("--after", help="Optional After snippet for Variant C.")

    args = parser.parse_args()

    if args.from_md:
        md_path = args.from_md.resolve()
        if not md_path.exists():
            print(f"Error: Markdown file not found: {md_path}", file=sys.stderr)
            sys.exit(1)
        slug, category, title, desc, bullets = extract_from_markdown(md_path)
        title = args.title or title
        category = args.category if args.category != "excel" or category not in CATEGORY_THEMES else category
        slug = args.slug or slug
        subtitle = args.subtitle or desc
        bullets = args.bullets or bullets
    else:
        if not args.title or not args.bullets:
            parser.error("Provide either --from-md <file.md> OR both --title and --bullets.")
        title = args.title
        category = args.category
        slug = args.slug or build.slugify(title)
        subtitle = args.subtitle
        bullets = args.bullets

    if args.skip_if_published and is_already_published(slug):
        print(f"Skipped '{slug}': already recorded in {PUBLISHED_LOG_PATH.name}.")
        return

    if args.variant == "all":
        paths = render_pin_variants(
            title=title,
            category=category,
            bullets=bullets,
            slug=slug,
            subtitle=subtitle,
            site_domain=args.site_domain,
            is_tool=args.tool,
            before_snippet=args.before,
            after_snippet=args.after,
        )
        for v, p in paths.items():
            print(f"Rendered variant {v} (1000x1500 PNG) -> {p}")
    else:
        out_path = render_pin_card(
            title=title,
            category=category,
            bullets=bullets,
            slug=slug,
            subtitle=subtitle,
            site_domain=args.site_domain,
            output_path=args.out,
            is_tool=args.tool,
            variant=args.variant,
            before_snippet=args.before,
            after_snippet=args.after,
        )
        print(f"Rendered 1000x1500 PNG pin (variant {args.variant}) -> {out_path}")


if __name__ == "__main__":
    main()
