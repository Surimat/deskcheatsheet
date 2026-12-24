#!/usr/bin/env python3
"""
DeskCheatSheet AI Post & Pinterest Pin Generator

1. Calls the Google Gemini Interactions API (google-genai SDK, model: gemini-helium)
   to generate a structured English cheat-sheet article in `content/<category>/<slug>.md`.
2. Rebuilds the static site into `dist/` via `build.py`.
3. Renders a vertical 1000x1500 px Pinterest cheat-sheet card PNG into `pins/<slug>.png`
   using Pillow.

Usage:
  export GEMINI_API_KEY="your-key"        # or $env:GEMINI_API_KEY="your-key" in PowerShell
  python generate_post.py --category excel --topic "Excel FILTER and UNIQUE formulas"
  python generate_post.py --pin-only content/excel/excel-xlookup-cheat-sheet.md
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import build

BASE_DIR = Path(__file__).resolve().parent
CONTENT_DIR = BASE_DIR / "content"
PINS_DIR = BASE_DIR / "pins"

DEFAULT_MODEL = "gemini-helium"
VALID_CATEGORIES = ("excel", "windows-11", "ai-prompts")

CATEGORY_THEMES: Dict[str, Dict[str, Any]] = {
    "excel": {
        "label": "EXCEL CHEAT SHEET",
        "header_bg": (6, 78, 59),        # Deep emerald
        "accent": (16, 185, 129),        # Emerald 500
        "badge_bg": (209, 250, 229),     # Emerald 100
        "badge_fg": (6, 95, 70),         # Emerald 800
    },
    "windows-11": {
        "label": "WINDOWS 11 FIX GUIDE",
        "header_bg": (30, 58, 138),      # Deep royal blue
        "accent": (59, 130, 246),        # Blue 500
        "badge_bg": (219, 234, 254),     # Blue 100
        "badge_fg": (30, 64, 175),       # Blue 800
    },
    "ai-prompts": {
        "label": "WORK AI PROMPT SHEET",
        "header_bg": (76, 29, 149),      # Deep violet
        "accent": (139, 92, 246),        # Violet 500
        "badge_bg": (237, 233, 254),     # Violet 100
        "badge_fg": (91, 33, 182),       # Violet 800
    },
}

ARTICLE_JSON_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "title": {
            "type": "string",
            "description": "Clear, high-utility SEO title (50-75 characters).",
        },
        "slug": {
            "type": "string",
            "description": "Lowercase hyphen-separated URL slug (e.g., excel-filter-cheat-sheet).",
        },
        "description": {
            "type": "string",
            "description": "Concise 140-160 character meta description.",
        },
        "reading_time": {
            "type": "string",
            "description": "Estimated read time, e.g. '5 min read'.",
        },
        "keywords": {
            "type": "array",
            "items": {"type": "string"},
            "description": "4 to 6 relevant search phrases.",
        },
        "pin_title": {
            "type": "string",
            "description": "Short punchy Pinterest poster title (max 52 characters).",
        },
        "pin_subtitle": {
            "type": "string",
            "description": "1-sentence subtitle for the Pinterest card (max 95 characters).",
        },
        "pin_highlights": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Exactly 5 concise, actionable cheat-sheet takeaways (each 35-85 characters).",
        },
        "markdown_body": {
            "type": "string",
            "description": (
                "Full Markdown article body WITHOUT YAML frontmatter and WITHOUT an H1 title. "
                "Must include: brief intro paragraph, at least one Markdown quick-reference table, "
                "numbered step-by-step instructions with fenced code blocks, a blockquote pro tip, "
                "and a '## Frequently Asked Questions' section with 4 '### Question?' subsections."
            ),
        },
    },
    "required": [
        "title",
        "slug",
        "description",
        "reading_time",
        "keywords",
        "pin_title",
        "pin_subtitle",
        "pin_highlights",
        "markdown_body",
    ],
}


def generate_article_with_gemini(
    *,
    topic: str,
    category: str,
    model: str = DEFAULT_MODEL,
) -> Dict[str, Any]:
    """Generate a structured cheat-sheet article via the Google Gemini Interactions API."""
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY environment variable is not set. "
            "Set it before generating an article (e.g., $env:GEMINI_API_KEY='...')."
        )

    try:
        from google import genai
    except ImportError as exc:
        raise RuntimeError(
            "The 'google-genai' SDK is required. Install it with: pip install -U google-genai"
        ) from exc

    client = genai.Client(api_key=api_key)

    system_instruction = (
        "You are the senior technical editor of DeskCheatSheet, an English-language static "
        "reference site for busy office and technical professionals. "
        "Write accurate, zero-fluff, copy-ready practical guides with real syntax, exact UI paths, "
        "Markdown comparison tables, numbered step-by-step instructions, and a 4-question FAQ section."
    )

    user_prompt = (
        f"Write a complete DeskCheatSheet article in English.\n"
        f"Category: {category}\n"
        f"Topic: {topic}\n\n"
        "Requirements:\n"
        "- Start directly with a tight 2-sentence practical intro (no H1 heading).\n"
        "- Include at least one crisp Markdown table (syntax, error codes, or prompt matrix).\n"
        "- Include numbered step-by-step instructions with copy-ready fenced code blocks.\n"
        "- Include a '> **Pro Tip:** ...' callout.\n"
        "- End with '## Frequently Asked Questions' containing 4 realistic '### ...?' Q&A items.\n"
        "- Provide exactly 5 high-value takeaways in `pin_highlights` suitable for a 1000x1500 Pinterest card."
    )

    interaction = client.interactions.create(
        model=model,
        system_instruction=system_instruction,
        input=user_prompt,
        response_format={
            "type": "text",
            "mime_type": "application/json",
            "schema": ARTICLE_JSON_SCHEMA,
        },
        store=False,
    )

    raw_text = interaction.output_text
    if not raw_text:
        raise RuntimeError("Gemini API returned an empty response.")

    data = json.loads(raw_text)
    data["slug"] = build.slugify(str(data.get("slug") or data.get("title") or topic))
    return data


def save_markdown_article(category: str, data: Dict[str, Any]) -> Path:
    """Save generated article with YAML frontmatter under content/<category>/<slug>.md."""
    slug = data["slug"]
    today = datetime.date.today().isoformat()
    target_dir = CONTENT_DIR / category
    target_dir.mkdir(parents=True, exist_ok=True)
    md_path = target_dir / f"{slug}.md"

    def yaml_str(value: str) -> str:
        escaped = value.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'

    keywords = data.get("keywords") or []
    highlights = data.get("pin_highlights") or []

    fm_lines = [
        "---",
        f"title: {yaml_str(str(data['title']))}",
        f"slug: {yaml_str(slug)}",
        f"category: {yaml_str(category)}",
        f"description: {yaml_str(str(data['description']))}",
        f"date: {yaml_str(today)}",
        f"reading_time: {yaml_str(str(data.get('reading_time') or '5 min read'))}",
        "keywords:",
    ]
    for kw in keywords:
        fm_lines.append(f"  - {yaml_str(str(kw))}")
    fm_lines.append("pin_highlights:")
    for hl in highlights:
        fm_lines.append(f"  - {yaml_str(str(hl))}")
    fm_lines.append("---")

    body = str(data["markdown_body"]).strip()
    # Strip leading H1 if the model added one anyway
    body = re.sub(r"^#\s+.+\n+", "", body)

    md_path.write_text("\n".join(fm_lines) + "\n\n" + body + "\n", encoding="utf-8")
    return md_path


def _load_font(size: int, bold: bool = False):
    """Locate a crisp sans-serif TrueType font across Windows, macOS, and Linux."""
    from PIL import ImageFont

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


def _wrap_text(draw, text: str, font, max_width: int, max_lines: int = 4) -> List[str]:
    words = text.split()
    if not words:
        return []
    lines: List[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        bbox = draw.textbbox((0, 0), candidate, font=font)
        if (bbox[2] - bbox[0]) <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
            if len(lines) >= max_lines - 1:
                break
    lines.append(current)
    # Truncate final line cleanly if overflowing
    if len(lines) == max_lines:
        last = lines[-1]
        while last and (draw.textbbox((0, 0), last, font=font)[2] > max_width):
            last = last[:-2].rstrip() + "…"
        lines[-1] = last
    return lines


def create_pinterest_pin(
    *,
    slug: str,
    category: str,
    title: str,
    subtitle: str,
    highlights: List[str],
    site_domain: str = "deskcheatsheet.pages.dev",
) -> Path:
    """Render a vertical 1000x1500 px cheat-sheet card PNG into pins/<slug>.png using Pillow."""
    try:
        from PIL import Image, ImageDraw
    except ImportError as exc:
        raise RuntimeError(
            "Pillow is required to generate Pinterest PNG pins. Install it with: pip install Pillow"
        ) from exc

    width, height = 1000, 1500
    theme = CATEGORY_THEMES.get(category, CATEGORY_THEMES["excel"])

    img = Image.new("RGB", (width, height), (248, 250, 252))
    draw = ImageDraw.Draw(img)

    # 1. Top Header Banner (0..450 px)
    header_h = 450
    draw.rectangle([(0, 0), (width, header_h)], fill=theme["header_bg"])

    # Subtle decorative grid overlay on header
    grid_color = tuple(min(255, c + 16) for c in theme["header_bg"])
    for gx in range(50, width, 60):
        draw.line([(gx, 0), (gx, header_h)], fill=grid_color, width=1)
    for gy in range(50, header_h, 60):
        draw.line([(0, gy), (width, gy)], fill=grid_color, width=1)

    # Bottom accent bar under header
    draw.rectangle([(0, header_h - 10), (width, header_h)], fill=theme["accent"])

    # Fonts
    font_pill = _load_font(24, bold=True)
    font_title = _load_font(56, bold=True)
    font_sub = _load_font(28, bold=False)
    font_num = _load_font(30, bold=True)
    font_bullet = _load_font(31, bold=False)
    font_brand = _load_font(32, bold=True)
    font_footer = _load_font(24, bold=False)

    # Category Pill
    pill_text = theme["label"]
    pill_bbox = draw.textbbox((0, 0), pill_text, font=font_pill)
    pill_w = (pill_bbox[2] - pill_bbox[0]) + 44
    pill_h = 48
    draw.rounded_rectangle([(64, 54), (64 + pill_w, 54 + pill_h)], radius=24, fill=theme["badge_bg"])
    draw.text((86, 65), pill_text, fill=theme["badge_fg"], font=font_pill)

    # Headline
    title_lines = _wrap_text(draw, title, font_title, max_width=872, max_lines=3)
    y = 130
    for line in title_lines:
        draw.text((64, y), line, fill=(255, 255, 255), font=font_title)
        y += 70

    # Subtitle
    sub_lines = _wrap_text(draw, subtitle, font_sub, max_width=872, max_lines=2)
    y = max(y + 12, 345)
    for line in sub_lines:
        draw.text((64, y), line, fill=(226, 232, 240), font=font_sub)
        y += 38

    # 2. Takeaway Cards Area (486..1310 px)
    clean_highlights = [str(h).strip() for h in highlights if str(h).strip()][:5]
    if not clean_highlights:
        clean_highlights = [
            "Copy-ready syntax & reference table included",
            "Step-by-step instructions verified for daily work",
            "Includes common pitfalls & troubleshooting FAQ",
        ]

    card_y = 492
    card_h = 142
    card_gap = 22
    card_left = 56
    card_right = width - 56

    for idx, bullet in enumerate(clean_highlights, start=1):
        # Card shadow + white surface
        draw.rounded_rectangle(
            [(card_left + 3, card_y + 4), (card_right + 3, card_y + card_h + 4)],
            radius=20,
            fill=(226, 232, 240),
        )
        draw.rounded_rectangle(
            [(card_left, card_y), (card_right, card_y + card_h)],
            radius=20,
            fill=(255, 255, 255),
            outline=(203, 213, 225),
            width=2,
        )

        # Number circle badge
        cx, cy = card_left + 52, card_y + card_h // 2
        r = 30
        draw.ellipse([(cx - r, cy - r), (cx + r, cy + r)], fill=theme["accent"])
        num_str = str(idx)
        nb = draw.textbbox((0, 0), num_str, font=font_num)
        nw, nh = nb[2] - nb[0], nb[3] - nb[1]
        draw.text((cx - nw // 2, cy - nh // 2 - 4), num_str, fill=(255, 255, 255), font=font_num)

        # Wrapped bullet text (vertically centered in card)
        b_lines = _wrap_text(draw, bullet, font_bullet, max_width=740, max_lines=3)
        line_h = 40
        total_text_h = len(b_lines) * line_h
        ty = card_y + (card_h - total_text_h) // 2 - 2
        for bl in b_lines:
            draw.text((card_left + 106, ty), bl, fill=(15, 23, 42), font=font_bullet)
            ty += line_h

        card_y += card_h + card_gap

    # 3. Footer Brand Bar (1345..1500 px)
    footer_top = 1348
    draw.rectangle([(0, footer_top), (width, height)], fill=(15, 23, 42))
    draw.rectangle([(0, footer_top), (width, footer_top + 6)], fill=theme["accent"])

    draw.text((64, footer_top + 32), "DESKCHEATSHEET", fill=(255, 255, 255), font=font_brand)
    draw.text(
        (64, footer_top + 80),
        f"Save this pin  •  Full copy-paste guide at {site_domain}",
        fill=(148, 163, 184),
        font=font_footer,
    )

    PINS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = PINS_DIR / f"{slug}.png"
    img.save(out_path, format="PNG", optimize=True)
    return out_path


def extract_pin_data_from_markdown(md_path: Path) -> Tuple[str, str, str, str, List[str]]:
    raw = md_path.read_text(encoding="utf-8")
    meta, body = build.parse_frontmatter(raw)
    slug = str(meta.get("slug") or build.slugify(md_path.stem))
    category = str(meta.get("category") or md_path.parent.name).strip().lower()
    title = str(meta.get("title") or slug.replace("-", " ").title())
    subtitle = str(meta.get("description") or "Fast copy-ready desk reference.")
    highlights = meta.get("pin_highlights")
    if not isinstance(highlights, list) or not highlights:
        # Fallback: extract H2 section headings from body
        highlights = re.findall(r"^##\s+(.+)$", body, flags=re.MULTILINE)[:5]
    return slug, category, title, subtitle, [str(x) for x in highlights]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate a new DeskCheatSheet article via Gemini API, rebuild dist/, and create a 1000x1500 Pinterest PNG pin."
    )
    parser.add_argument(
        "--category",
        choices=VALID_CATEGORIES,
        default="excel",
        help="Target content category (excel, windows-11, ai-prompts).",
    )
    parser.add_argument(
        "--topic",
        help="Article topic to generate with Gemini API (required unless --pin-only is set).",
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help=f"Gemini model ID (default: {DEFAULT_MODEL}).",
    )
    parser.add_argument(
        "--pin-only",
        type=Path,
        help="Generate only the 1000x1500 Pinterest PNG from an existing Markdown file without calling Gemini API.",
    )
    parser.add_argument(
        "--site-url",
        default=build.DEFAULT_SITE_URL,
        help="Canonical site URL passed to build.py.",
    )

    args = parser.parse_args()

    domain = re.sub(r"^https?://", "", args.site_url).rstrip("/")

    if args.pin_only:
        md_path = args.pin_only.resolve()
        if not md_path.exists():
            print(f"Error: Markdown file not found: {md_path}", file=sys.stderr)
            sys.exit(1)
        slug, category, title, subtitle, highlights = extract_pin_data_from_markdown(md_path)
        pin_path = create_pinterest_pin(
            slug=slug,
            category=category,
            title=title,
            subtitle=subtitle,
            highlights=highlights,
            site_domain=domain,
        )
        print(f"Pinterest pin generated (1000x1500 PNG): {pin_path}")
        return

    if not args.topic:
        parser.error("--topic is required unless --pin-only is provided.")

    print(f"[1/3] Generating '{args.topic}' ({args.category}) via Gemini API ({args.model})...")
    article_data = generate_article_with_gemini(
        topic=args.topic,
        category=args.category,
        model=args.model,
    )
    md_path = save_markdown_article(args.category, article_data)
    print(f"      Saved Markdown: {md_path}")

    print("[2/3] Rebuilding static site into dist/...")
    summary = build.build_site(site_url=args.site_url)
    print(f"      Rebuilt {summary['articles']} articles + {summary['calculators']} calculators.")

    print("[3/3] Creating 1000x1500 Pinterest cheat-sheet card PNG...")
    pin_path = create_pinterest_pin(
        slug=article_data["slug"],
        category=args.category,
        title=str(article_data.get("pin_title") or article_data["title"]),
        subtitle=str(article_data.get("pin_subtitle") or article_data["description"]),
        highlights=list(article_data.get("pin_highlights") or []),
        site_domain=domain,
    )
    print(f"      Saved Pinterest pin: {pin_path}")
    print("Done!")


if __name__ == "__main__":
    main()
