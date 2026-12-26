#!/usr/bin/env python3
"""
DeskCheatSheet Pinterest Pin Batch Generator

Selects fresh interactive tools and cheat-sheet articles that have not yet been
manually published to Pinterest (or generates alternate visual variants A/B/C),
renders crisp 1000x1500 px vertical PNGs via `render_pin.py`, and writes a
ready-to-publish manifest JSON containing:
  - pin_title (<= 100 chars)
  - pin_description (<= 500 chars, SEO keywords & clean hashtags)
  - alt_text (<= 250 chars)
  - destination_url
  - board
  - variant ('A', 'B', or 'C')
  - png_path & filename

Usage:
  python generate_pin_batch.py --count 10 --out-dir /path/to/uploads --manifest /path/to/batch.json
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import build
import render_pin

BASE_DIR = Path(__file__).resolve().parent
CONTENT_DIR = BASE_DIR / "content"
PUBLISHED_PATH = BASE_DIR / "published_pins.json"

CATEGORY_BOARDS: Dict[str, str] = {
    "excel": "Excel Cheat Sheets",
    "google-sheets": "Google Sheets Formulas",
    "windows-11": "Windows 11 Fixes",
    "sql-regex": "SQL & Regex Cheat Sheets",
    "dev-tools": "VS Code & Terminal Tips",
    "ai-prompts": "AI Prompts",
}

CATEGORY_HASHTAGS: Dict[str, str] = {
    "excel": "#Excel #ExcelFormulas #ExcelTips #SpreadsheetTools",
    "google-sheets": "#GoogleSheets #Spreadsheets #QueryFormula #Productivity",
    "windows-11": "#Windows11 #TechTips #PCFix #PowerShell",
    "sql-regex": "#SQL #Regex #DataAnalytics #PostgreSQL",
    "dev-tools": "#VSCode #CodingTips #Terminal #DevTools",
    "ai-prompts": "#AIPrompts #ChatGPTPrompts #AIWorkflow #Productivity",
}

# Curated Before -> After snippets for Variant C cards (for key tools & articles)
BEFORE_AFTER_OVERRIDES: Dict[str, Tuple[str, str]] = {
    "vlookup-to-xlookup-converter": (
        '=IFERROR(VLOOKUP(A2, $B$2:$G$500, 6, FALSE), "Missing")',
        '=XLOOKUP(A2, $B$2:$B$500, $G$2:$G$500, "Missing")',
    ),
    "excel-column-letter-number-converter": (
        "Counting columns A..AA..XFD by hand for VLOOKUP col_index_num",
        "Instant A-to-XFD (1-16384) + =COLUMN(AA1) & range width",
    ),
    "list-to-csv-cleaner": (
        "Messy multi-line list with blanks, spaces & duplicate IDs",
        "'ID-101', 'ID-102', 'ID-103' (deduped, sorted, SQL/CSV ready)",
    ),
    "windows-11-repair-script-builder": (
        "Searching 6 different forums for DISM, SFC & DNS reset commands",
        "1-click checked .ps1 / .bat repair script ready to run as Admin",
    ),
    "windows-11-subnet-cidr-ip-calculator": (
        "Manual binary subnet math & IPv4 wildcard mistakes",
        "New-NetIPAddress -IPAddress 192.168.1.10 -PrefixLength 24",
    ),
    "windows-11-psu-wattage-calculator": (
        "Guessing GPU transient spikes & overspending on the wrong PSU",
        "Exact load + 50-70% efficiency sweet spot & 80 PLUS recommendation",
    ),
    "monitor-ppi-scaling-calculator": (
        "Blurry text or tiny UI on 27\" 1440p and 32\" 4K monitors",
        "Exact PPI density + sharpest Windows 11 DPI scaling %",
    ),
    "ai-token-cost-calculator": (
        "Surprise LLM API invoices from unmeasured long prompts",
        "Live token count + side-by-side Gemini, GPT-4o & Claude pricing",
    ),
    "sql-joins-complete-cheat-sheet-examples": (
        "SELECT * FROM orders, users (accidental Cartesian row explosion)",
        "SELECT o.id, u.email FROM orders o LEFT JOIN users u ON o.uid = u.id",
    ),
    "vs-code-keyboard-shortcuts-cheat-sheet-windows-mac": (
        "Clicking menus and manually editing 40 lines one by one",
        "Ctrl+Shift+L multi-cursor + Ctrl+P instant file jump",
    ),
    "excel-date-difference-working-days-formulas": (
        "Subtracting dates manually and missing weekends & holidays",
        "=NETWORKDAYS.INTL(A2, B2, 1, Holidays) + =DATEDIF(A2, B2, \"M\")",
    ),
    "excel-filter-sort-unique-dynamic-arrays": (
        "Copy-pasting filtered tables manually every Monday morning",
        "=SORT(UNIQUE(FILTER(A2:D500, C2:C500=\"Paid\")))",
    ),
    "ai-prompts-client-proposals-scope-of-work": (
        "Blank page or generic AI proposal full of corporate buzzwords",
        "Structured SOW prompt: deliverables, exclusions, timeline & pricing",
    ),
}

# Priority slugs highlighted for immediate manual distribution
PRIORITY_SLUGS: Tuple[str, ...] = (
    "excel-column-letter-number-converter",
    "windows-11-repair-script-builder",
    "ai-token-cost-calculator",
    "windows-11-subnet-cidr-ip-calculator",
    "vlookup-to-xlookup-converter",
    "sql-joins-complete-cheat-sheet-examples",
    "vs-code-keyboard-shortcuts-cheat-sheet-windows-mac",
    "windows-11-psu-wattage-calculator",
    "list-to-csv-cleaner",
    "ai-prompts-client-proposals-scope-of-work",
    "monitor-ppi-scaling-calculator",
    "excel-date-difference-working-days-formulas",
)


def _trim_limit(text: str, limit: int) -> str:
    clean = " ".join(str(text or "").split())
    if len(clean) <= limit:
        return clean
    cut = clean[: limit - 1]
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip(".,;:—- ") + "…"


def _extract_first_code_pair(md_body: str, fallback_bullets: List[str]) -> Tuple[str, str]:
    blocks = re.findall(r"```[^\n]*\n(.*?)```", md_body, flags=re.DOTALL)
    for blk in blocks:
        lines = [ln.strip() for ln in blk.splitlines() if ln.strip() and not ln.strip().startswith("#")]
        if len(lines) >= 2:
            return _trim_limit(lines[0], 95), _trim_limit(lines[1], 95)
        if len(lines) == 1:
            return (
                _trim_limit(fallback_bullets[0] if fallback_bullets else "Manual error-prone workflow", 90),
                _trim_limit(lines[0], 95),
            )
    b0 = fallback_bullets[0] if fallback_bullets else "Manual trial-and-error workflow"
    b1 = fallback_bullets[1] if len(fallback_bullets) > 1 else "Copy-ready verified syntax & steps"
    return _trim_limit(b0, 90), _trim_limit(b1, 95)


def _make_variant_hook(base_title: str, variant: str, is_tool: bool) -> str:
    clean = " ".join(str(base_title or "").split())
    if variant == "B":
        if is_tool and not clean.lower().startswith("free "):
            cand = f"Free Tool: {clean}"
            return _trim_limit(cand, 95)
        if not is_tool and "cheat sheet" not in clean.lower():
            return _trim_limit(f"{clean} (Quick Cheat Sheet)", 95)
    elif variant == "C":
        if is_tool:
            return _trim_limit(f"{clean} — Instant Browser Utility", 95)
        return _trim_limit(f"{clean} — Copy-Ready Examples", 95)
    return _trim_limit(clean, 95)


def _build_seo_description(desc: str, category: str, is_tool: bool, keywords: str) -> str:
    cta = (
        "Use this 100% free browser tool with zero sign-up and instant 1-click copy at DeskCheatSheet."
        if is_tool
        else "Save this zero-fluff reference guide with copy-ready tables, syntax examples, and FAQs at DeskCheatSheet."
    )
    tags = CATEGORY_HASHTAGS.get(category, "#DeskCheatSheet #Productivity")
    kw_note = ""
    if "," in str(keywords or ""):
        kw_list = [k.strip() for k in str(keywords).split(",") if k.strip()]
        if kw_list:
            kw_note = f" Covers: {', '.join(kw_list[:4])}."
    full = f"{desc.strip()} {cta}{kw_note} {tags}"
    if len(full) <= 500:
        return full
    short = f"{desc.strip()} {cta} {tags}"
    return _trim_limit(short, 495)


def _load_published_pin_state() -> Tuple[Set[str], Set[Tuple[str, str]], Set[str]]:
    manual_slugs: Set[str] = set()
    manual_pairs: Set[Tuple[str, str]] = set()
    rss_slugs: Set[str] = set()
    if not PUBLISHED_PATH.exists():
        return manual_slugs, manual_pairs, rss_slugs
    try:
        data = json.loads(PUBLISHED_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return manual_slugs, manual_pairs, rss_slugs
    for entry in data.get("published", []):
        status = str(entry.get("status") or "").lower()
        slug = str(entry.get("slug") or "").strip()
        variant = str(entry.get("variant") or "A").strip().upper()
        if not slug:
            continue
        if status == "published_manual":
            manual_slugs.add(slug)
            manual_pairs.add((slug, variant))
        elif status == "published_rss":
            rss_slugs.add(slug)
    return manual_slugs, manual_pairs, rss_slugs


def collect_catalog(site_url: str) -> List[Dict[str, Any]]:
    site_url = site_url.rstrip("/")
    catalog: List[Dict[str, Any]] = []

    # 1. Interactive tools
    for tool in build.load_tools_registry():
        slug = tool["slug"]
        cat = str(tool.get("topic_category") or "excel").strip().lower()
        bullets = list(tool.get("pin_bullets") or [])
        before_s, after_s = BEFORE_AFTER_OVERRIDES.get(
            slug,
            (
                bullets[0] if bullets else "Manual calculations and formatting mistakes",
                bullets[1] if len(bullets) > 1 else "Instant 1-click browser result & formula copy",
            ),
        )
        catalog.append(
            {
                "slug": slug,
                "category": cat,
                "is_tool": True,
                "title": str(tool.get("pin_title") or tool["title"]),
                "article_title": str(tool["title"]),
                "subtitle": str(tool.get("pin_subtitle") or tool["description"]),
                "description": str(tool["description"]),
                "keywords": str(tool.get("keywords") or ""),
                "bullets": bullets,
                "before_snippet": before_s,
                "after_snippet": after_s,
                "destination_url": f"{site_url}{tool['url']}",
                "board": CATEGORY_BOARDS.get(cat, "Excel Cheat Sheets"),
            }
        )

    # 2. Markdown articles
    for md_path in sorted(CONTENT_DIR.rglob("*.md")):
        raw = md_path.read_text(encoding="utf-8")
        meta, body = build.parse_frontmatter(raw)
        slug = str(meta.get("slug") or build.slugify(md_path.stem))
        cat = str(meta.get("category") or md_path.parent.name).strip().lower()
        title = str(meta.get("title") or slug.replace("-", " ").title())
        desc = str(meta.get("description") or f"Practical cheat sheet: {title}")
        kw = meta.get("keywords") or []
        kw_str = ", ".join(kw) if isinstance(kw, list) else str(kw)
        highlights = meta.get("pin_highlights")
        if isinstance(highlights, list) and highlights:
            bullets = [str(x) for x in highlights[:3]]
        else:
            bullets = re.findall(r"^##\s+(.+)$", body, flags=re.MULTILINE)[:3]
        before_s, after_s = BEFORE_AFTER_OVERRIDES.get(slug, _extract_first_code_pair(body, bullets))
        catalog.append(
            {
                "slug": slug,
                "category": cat,
                "is_tool": False,
                "title": title,
                "article_title": title,
                "subtitle": desc,
                "description": desc,
                "keywords": kw_str,
                "bullets": bullets,
                "before_snippet": before_s,
                "after_snippet": after_s,
                "destination_url": f"{site_url}/articles/{slug}/",
                "board": CATEGORY_BOARDS.get(cat, "Excel Cheat Sheets"),
            }
        )

    return catalog


def generate_batch(
    *,
    count: int = 10,
    out_dir: Path,
    manifest_path: Optional[Path] = None,
    site_url: str = build.DEFAULT_SITE_URL,
    variants_cycle: Tuple[str, ...] = ("B", "C", "A"),
    include_rss_items: bool = True,
) -> List[Dict[str, Any]]:
    """
    Generate `count` visually varied 1000x1500 px pins + ready-to-upload Pinterest metadata.
    Skips any (slug, variant) already recorded as `published_manual` in published_pins.json.
    For items already published via RSS (`published_rss`, which uses standard Variant A),
    strictly prioritizes visually distinct variants B and C to avoid duplicate card layouts.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    manual_slugs, manual_pairs, rss_slugs = _load_published_pin_state()
    catalog = collect_catalog(site_url)
    by_slug = {item["slug"]: item for item in catalog}

    # Build priority-ordered candidate list (flagship tools & fresh new-vertical articles first)
    ordered: List[Dict[str, Any]] = []
    seen: Set[str] = set()
    for pslug in PRIORITY_SLUGS:
        if pslug in by_slug and pslug not in manual_slugs:
            ordered.append(by_slug[pslug])
            seen.add(pslug)
    # Append remaining tools, then remaining articles not yet manually published
    for item in catalog:
        if item["slug"] not in seen and item["slug"] not in manual_slugs and item["is_tool"]:
            ordered.append(item)
            seen.add(item["slug"])
    for item in catalog:
        if item["slug"] not in seen and item["slug"] not in manual_slugs and not item["is_tool"]:
            ordered.append(item)
            seen.add(item["slug"])

    rss_distinct_variants: Tuple[str, ...] = ("B", "C")
    rss_idx = 0
    batch: List[Dict[str, Any]] = []
    for idx, item in enumerate(ordered):
        if len(batch) >= count:
            break
        if not include_rss_items and item["slug"] in rss_slugs:
            continue
        if item["slug"] in rss_slugs:
            # Never duplicate standard Variant A for items already released in RSS feeds
            preferred = [
                rss_distinct_variants[(rss_idx + offset) % len(rss_distinct_variants)]
                for offset in range(len(rss_distinct_variants))
            ]
            rss_idx += 1
        else:
            preferred = [
                variants_cycle[(idx + offset) % len(variants_cycle)]
                for offset in range(len(variants_cycle))
            ]
        variant = next((v for v in preferred if (item["slug"], v) not in manual_pairs), None)
        if variant is None:
            continue

        hook_title = _make_variant_hook(item["title"], variant, item["is_tool"])
        seo_desc = _build_seo_description(item["description"], item["category"], item["is_tool"], item["keywords"])
        alt_text = _trim_limit(
            f"{hook_title} — visual vertical cheat sheet card from DeskCheatSheet for {item['board']}.",
            240,
        )
        filename = f"pin-{len(batch) + 1:02d}-{item['slug']}-{variant.lower()}.png"
        png_path = render_pin.render_pin_card(
            title=hook_title,
            category=item["category"],
            bullets=item["bullets"],
            slug=item["slug"],
            subtitle=item["subtitle"],
            site_domain=re.sub(r"^https?://", "", site_url).rstrip("/"),
            output_path=out_dir / filename,
            is_tool=item["is_tool"],
            badge_label=(
                "FREE TOOL · 1-CLICK COPY"
                if (variant == "B" and item["is_tool"])
                else ("SAVE FOR LATER" if variant == "B" else ("BEFORE -> AFTER" if variant == "C" else None))
            ),
            variant=variant,
            before_snippet=item["before_snippet"],
            after_snippet=item["after_snippet"],
        )

        batch.append(
            {
                "index": len(batch) + 1,
                "slug": item["slug"],
                "category": item["category"],
                "is_tool": item["is_tool"],
                "variant": variant,
                "board": item["board"],
                "article_title": item["article_title"],
                "pin_title": _trim_limit(hook_title, 100),
                "pin_description": _trim_limit(seo_desc, 500),
                "alt_text": alt_text,
                "destination_url": item["destination_url"],
                "filename": filename,
                "png_path": str(png_path),
            }
        )

    if manifest_path is not None:
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(json.dumps(batch, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    return batch


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a multi-template Pinterest pin batch (1000x1500 PNG + JSON).")
    parser.add_argument("--count", type=int, default=10, help="Number of pins to generate (default: 10).")
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=BASE_DIR / "pins" / "batch",
        help="Directory to write generated batch PNGs.",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=None,
        help="Optional path to save JSON metadata manifest.",
    )
    parser.add_argument("--site-url", default=build.DEFAULT_SITE_URL, help="Canonical site URL.")
    args = parser.parse_args()

    batch = generate_batch(count=args.count, out_dir=args.out_dir, manifest_path=args.manifest, site_url=args.site_url)
    print(f"Generated {len(batch)} Pinterest pins in {args.out_dir}:")
    for item in batch:
        print(
            f"  [{item['index']:02d}] ({item['variant']}) [{item['board']}] {item['pin_title']} "
            f"-> {item['filename']} ({len(item['pin_title'])}c title, {len(item['pin_description'])}c desc)"
        )


if __name__ == "__main__":
    main()
