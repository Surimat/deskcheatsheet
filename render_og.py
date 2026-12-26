#!/usr/bin/env python3
"""
DeskCheatSheet Open Graph (1200x630 px) Preview Card Generator (Pillow)

Generates crisp, high-contrast social sharing cards into `dist/og/<slug>.png`
(plus `dist/og/default.png`) in DeskCheatSheet's brand palette (#0f4c45 / #10b981)
and category accent tones.

Uses a deterministic signature stored inside each PNG's native `tEXt` metadata
(`dcs_sig`) so unchanged images are skipped automatically on subsequent builds.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from PIL import Image, ImageDraw, ImageFont, PngImagePlugin

OG_WIDTH = 1200
OG_HEIGHT = 630
OG_TEMPLATE_VERSION = "v2"

OG_THEMES: Dict[str, Dict[str, Any]] = {
    "default": {
        "label": "DESK REFERENCE & FREE TOOLS",
        "bg_top": (10, 44, 42),
        "bg_bottom": (15, 76, 69),
        "accent": (16, 185, 129),
        "pill_bg": (209, 250, 229),
        "pill_fg": (6, 95, 70),
    },
    "excel": {
        "label": "EXCEL CHEAT SHEET",
        "bg_top": (6, 62, 50),
        "bg_bottom": (15, 118, 110),
        "accent": (16, 185, 129),
        "pill_bg": (209, 250, 229),
        "pill_fg": (6, 95, 70),
    },
    "windows-11": {
        "label": "WINDOWS 11 FIX",
        "bg_top": (17, 31, 68),
        "bg_bottom": (29, 78, 185),
        "accent": (59, 130, 246),
        "pill_bg": (219, 234, 254),
        "pill_fg": (30, 64, 175),
    },
    "ai-prompts": {
        "label": "WORK AI PROMPTS",
        "bg_top": (48, 12, 86),
        "bg_bottom": (98, 38, 192),
        "accent": (139, 92, 246),
        "pill_bg": (237, 233, 254),
        "pill_fg": (91, 33, 182),
    },
    "google-sheets": {
        "label": "GOOGLE SHEETS GUIDE",
        "bg_top": (8, 66, 38),
        "bg_bottom": (15, 130, 74),
        "accent": (15, 157, 88),
        "pill_bg": (220, 252, 231),
        "pill_fg": (10, 108, 59),
    },
    "sql-regex": {
        "label": "SQL & REGEX GUIDE",
        "bg_top": (78, 38, 8),
        "bg_bottom": (160, 82, 12),
        "accent": (217, 119, 6),
        "pill_bg": (254, 243, 199),
        "pill_fg": (146, 64, 14),
    },
    "dev-tools": {
        "label": "VS CODE & TERMINAL",
        "bg_top": (15, 34, 78),
        "bg_bottom": (37, 99, 235),
        "accent": (37, 99, 235),
        "pill_bg": (219, 234, 254),
        "pill_fg": (30, 64, 175),
    },
    "calculators": {
        "label": "FREE ONLINE TOOL",
        "bg_top": (10, 48, 44),
        "bg_bottom": (15, 76, 69),
        "accent": (245, 158, 11),
        "pill_bg": (254, 243, 199),
        "pill_fg": (146, 64, 14),
    },
}

TOOL_DOMAIN_NAMES: Dict[str, str] = {
    "excel": "EXCEL",
    "windows-11": "WINDOWS 11",
    "ai-prompts": "AI PROMPTS",
    "google-sheets": "GOOGLE SHEETS",
    "sql-regex": "SQL & REGEX",
    "dev-tools": "VS CODE & TERMINAL",
}


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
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


def _wrap_text(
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


def _compute_sig(title: str, subtitle: str, category: str, is_tool: bool) -> str:
    raw = f"{OG_TEMPLATE_VERSION}|{category}|{int(is_tool)}|{title}|{subtitle}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _is_up_to_date(output_path: Path, expected_sig: str) -> bool:
    if not output_path.exists():
        return False
    try:
        with Image.open(output_path) as im:
            return im.size == (OG_WIDTH, OG_HEIGHT) and im.info.get("dcs_sig") == expected_sig
    except Exception:
        return False


def _draw_gradient(img: Image.Image, c1: Tuple[int, int, int], c2: Tuple[int, int, int]) -> None:
    draw = ImageDraw.Draw(img)
    w, h = img.size
    for y in range(h):
        ratio = y / max(1, h - 1)
        col = tuple(int(c1[i] + (c2[i] - c1[i]) * ratio) for i in range(3))
        draw.line([(0, y), (w, y)], fill=col)


def render_og_card(
    *,
    title: str,
    subtitle: str,
    category: str,
    output_path: Path,
    is_tool: bool = False,
    site_domain: str = "deskcheatsheet.pages.dev",
) -> bool:
    """
    Render a 1200x630 PNG OG preview card if missing or outdated.
    Returns True if rendered newly, False if cached file was reused.
    """
    norm_cat = (category or "default").strip().lower()
    if norm_cat not in OG_THEMES:
        norm_cat = "default"
    theme = OG_THEMES[norm_cat]

    clean_title = " ".join(str(title or "DeskCheatSheet").split())
    clean_sub = " ".join(str(subtitle or "").split())
    sig = _compute_sig(clean_title, clean_sub, norm_cat, is_tool)

    if _is_up_to_date(output_path, sig):
        return False

    img = Image.new("RGB", (OG_WIDTH, OG_HEIGHT), theme["bg_top"])
    _draw_gradient(img, theme["bg_top"], theme["bg_bottom"])
    draw = ImageDraw.Draw(img)

    # Subtle background grid
    grid_col = tuple(min(255, c + 14) for c in theme["bg_top"])
    for gx in range(40, OG_WIDTH, 60):
        draw.line([(gx, 0), (gx, OG_HEIGHT)], fill=grid_col, width=1)
    for gy in range(40, OG_HEIGHT, 60):
        draw.line([(0, gy), (OG_WIDTH, gy)], fill=grid_col, width=1)

    # Top and bottom accent stripes
    accent = (16, 185, 129) if norm_cat == "default" else theme["accent"]
    draw.rectangle([(0, 0), (OG_WIDTH, 8)], fill=accent)
    draw.rectangle([(0, OG_HEIGHT - 8), (OG_WIDTH, OG_HEIGHT)], fill=accent)

    font_brand = _load_font(28, bold=True)
    font_pill = _load_font(20, bold=True)
    font_title = _load_font(56, bold=True)
    font_sub = _load_font(27, bold=False)
    font_footer = _load_font(22, bold=True)

    # Top-left brand mark + wordmark
    lx, ly = 64, 52
    draw.rounded_rectangle([(lx, ly), (lx + 50, ly + 50)], radius=12, fill=(16, 185, 129))
    draw.line([(lx + 12, ly + 16), (lx + 38, ly + 16)], fill=(255, 255, 255), width=4)
    draw.line([(lx + 12, ly + 25), (lx + 29, ly + 25)], fill=(255, 255, 255), width=4)
    draw.line([(lx + 12, ly + 34), (lx + 34, ly + 34)], fill=(255, 255, 255), width=4)
    draw.ellipse([(lx + 33, ly + 22), (lx + 40, ly + 29)], fill=(209, 250, 229))
    draw.text((lx + 66, ly + 25), "DeskCheatSheet", fill=(255, 255, 255), font=font_brand, anchor="lm")

    # Top-right category / tool pill(s)
    if is_tool:
        domain_tag = TOOL_DOMAIN_NAMES.get(norm_cat, "")
        pill_text = f"FREE ONLINE TOOL · {domain_tag}" if domain_tag else "FREE ONLINE TOOL"
        pill_bg = (254, 243, 199)
        pill_fg = (146, 64, 14)
    else:
        pill_text = theme["label"]
        pill_bg = theme["pill_bg"]
        pill_fg = theme["pill_fg"]

    pb = draw.textbbox((0, 0), pill_text, font=font_pill)
    pill_w = (pb[2] - pb[0]) + 40
    pill_h = 44
    px2 = OG_WIDTH - 64
    px1 = px2 - pill_w
    py1 = 55
    draw.rounded_rectangle([(px1, py1), (px2, py1 + pill_h)], radius=22, fill=pill_bg)
    draw.text(((px1 + px2) // 2, py1 + pill_h // 2), pill_text, fill=pill_fg, font=font_pill, anchor="mm")

    # Center card surface band for crisp legibility
    draw.rounded_rectangle(
        [(64, 134), (OG_WIDTH - 64, 512)],
        radius=22,
        fill=(15, 23, 42),
        outline=accent,
        width=2,
    )
    # Left vertical highlight bar inside card
    draw.rounded_rectangle([(64, 134), (76, 512)], radius=6, fill=accent)

    # Headline (up to 3 lines)
    title_lines = _wrap_text(draw, clean_title, font_title, max_width=980, max_lines=3)
    ty = 178 if len(title_lines) <= 2 else 160
    for line in title_lines:
        draw.text((104, ty), line, fill=(255, 255, 255), font=font_title)
        ty += 68

    # Subtitle (up to 2 lines)
    if clean_sub:
        sub_lines = _wrap_text(draw, clean_sub, font_sub, max_width=980, max_lines=2)
        sy = max(ty + 18, 370)
        for line in sub_lines:
            draw.text((104, sy), line, fill=(203, 213, 225), font=font_sub)
            sy += 38

    # Footer bar
    draw.text((64, 566), site_domain, fill=(167, 243, 208), font=font_footer, anchor="lm")
    right_note = "100% Free Browser Utility" if is_tool else "Copy-Ready Desk Reference"
    draw.text((OG_WIDTH - 64, 566), right_note, fill=(226, 232, 240), font=font_footer, anchor="rm")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    meta = PngImagePlugin.PngInfo()
    meta.add_text("dcs_sig", sig)
    img.save(output_path, format="PNG", optimize=True, pnginfo=meta)
    return True


def ensure_site_og_images(
    dist_dir: Path,
    articles: List[Dict[str, Any]],
    tools: List[Dict[str, Any]],
    site_domain: str = "deskcheatsheet.pages.dev",
) -> Dict[str, int]:
    """Generate/update dist/og/default.png and per-page 1200x630 PNGs with incremental caching."""
    og_dir = dist_dir / "og"
    og_dir.mkdir(parents=True, exist_ok=True)

    active_names: Set[str] = {"default.png"}
    generated = 0
    cached = 0

    def _track(changed: bool) -> None:
        nonlocal generated, cached
        if changed:
            generated += 1
        else:
            cached += 1

    # 1. Default OG card for Home, Category hubs, and Static pages
    _track(
        render_og_card(
            title="Excel & Google Sheets Guides, Windows 11 Fixes & Free Tools",
            subtitle="Copy-ready Excel, Sheets, Windows 11, SQL & Regex, VS Code & Terminal, and AI prompt guides plus free online tools.",
            category="default",
            output_path=og_dir / "default.png",
            is_tool=False,
            site_domain=site_domain,
        )
    )

    # 2. Article OG cards
    for art in articles:
        fname = f"{art['slug']}.png"
        active_names.add(fname)
        _track(
            render_og_card(
                title=str(art["title"]),
                subtitle=str(art["description"]),
                category=str(art["category"]),
                output_path=og_dir / fname,
                is_tool=False,
                site_domain=site_domain,
            )
        )

    # 3. Interactive Tool OG cards
    for tool in tools:
        fname = f"{tool['slug']}.png"
        active_names.add(fname)
        _track(
            render_og_card(
                title=str(tool["title"]),
                subtitle=str(tool["description"]),
                category=str(tool.get("topic_category") or "calculators"),
                output_path=og_dir / fname,
                is_tool=True,
                site_domain=site_domain,
            )
        )

    # Prune orphaned OG PNGs
    removed = 0
    for existing in list(og_dir.glob("*.png")):
        if existing.name not in active_names:
            existing.unlink(missing_ok=True)
            removed += 1

    return {"generated": generated, "cached": cached, "removed": removed, "total": len(active_names)}
