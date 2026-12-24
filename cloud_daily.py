#!/usr/bin/env python3
"""
DeskCheatSheet Cloud Daily Autopilot (GitHub Actions + Gemini API + Pinterest RSS)

Daily workflow:
1. If GEMINI_API_KEY is present in the environment (and not skipped), generates
   up to 3 fresh English cheat-sheet articles in `content/` (1 Excel, 1 Windows 11,
   1 AI Prompts) via `google-genai` Interactions API using current free-tier-friendly
   fast Gemini models, avoiding duplicates of existing topics.
   If GEMINI_API_KEY is missing or an API/quota error occurs, logs a warning and
   continues cleanly without failing.
2. Picks exactly 3 unpublished items (1 per RSS feed: `excel`, `windows`, `ai`),
   prioritizing starter articles & interactive calculators first (and skipping any
   slug already recorded in `published_pins.json`, such as `excel-xlookup-cheat-sheet`).
3. Renders 1000x1500 px PNG cards into `pins/` via `render_pin.py`.
4. Records the 3 released items into `published_pins.json` with `status: "published_rss"`
   and current UTC timestamps.
5. Rebuilds the full static site, `dist/pins/*.png`, and all 3 RSS 2.0 feeds
   (`dist/rss/excel.xml`, `dist/rss/windows.xml`, `dist/rss/ai.xml`) via `build.py`.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import build
import render_pin

BASE_DIR = Path(__file__).resolve().parent
CONTENT_DIR = BASE_DIR / "content"
PUBLISHED_PATH = BASE_DIR / "published_pins.json"

DEFAULT_MODELS: Tuple[str, ...] = (
    "gemini-helium",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
)

FEED_CONFIG: Dict[str, Dict[str, str]] = {
    "excel": {
        "content_category": "excel",
        "board": "Excel Cheat Sheets",
        "hashtags": "#Excel #ExcelFormulas #ExcelTips #SpreadsheetCheatSheet #OfficeProductivity",
    },
    "windows": {
        "content_category": "windows-11",
        "board": "Windows 11 Fixes",
        "hashtags": "#Windows11 #Windows11Tips #TechSupport #PCFix #WindowsTroubleshooting",
    },
    "ai": {
        "content_category": "ai-prompts",
        "board": "AI Prompts",
        "hashtags": "#AIPrompts #WorkProductivity #ChatGPTPrompts #GeminiPrompts #AIWorkflow",
    },
}

CALCULATOR_PIN_DATA: Dict[str, Dict[str, Any]] = {
    "percentage-calculator": {
        "rss_feed": "excel",
        "category": "calculators",
        "subtitle": "Instant percent math + copy-ready Excel formulas",
        "pin_title": "Free Percentage Calculator & Excel Formula Cheat Sheet",
        "pin_bullets": [
            "Compute X% of Y and share of total in real time",
            "Instant % increase, decrease, discounts & reverse VAT",
            "Shows the exact matching Excel formula for every mode",
        ],
    },
    "pc-power-calculator": {
        "rss_feed": "windows",
        "category": "calculators",
        "subtitle": "Calculate monthly & yearly PC electricity costs accurately",
        "pin_title": "PC Power Consumption & Electricity Cost Calculator",
        "pin_bullets": [
            "1-click presets for Laptop, Office, Gaming & 24/7 Server",
            "Accounts for 80 PLUS PSU efficiency & monitor draw",
            "Instant daily, monthly, yearly kWh, bill & CO2 breakdown",
        ],
    },
}

ARTICLE_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "title": {
            "type": "string",
            "description": "Clear, search-friendly English title (50-75 characters).",
        },
        "slug": {
            "type": "string",
            "description": "Lowercase hyphenated URL slug (e.g., excel-filter-sort-cheat-sheet).",
        },
        "description": {
            "type": "string",
            "description": "Concise 135-160 character SEO meta description.",
        },
        "reading_time": {
            "type": "string",
            "description": "Estimated read time, e.g. '6 min read'.",
        },
        "keywords": {
            "type": "array",
            "items": {"type": "string"},
            "description": "4 to 6 relevant English search keywords.",
        },
        "pin_highlights": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Exactly 3 crisp, punchy cheat-sheet theses (40-78 characters each) for a 1000x1500 Pinterest card.",
        },
        "markdown_body": {
            "type": "string",
            "description": (
                "Complete English Markdown article body WITHOUT YAML frontmatter and WITHOUT an H1 heading. "
                "Must contain: a tight 2-sentence intro, at least one Markdown quick-reference table, "
                "numbered step-by-step instructions with copy-ready fenced code blocks, a '> **Pro Tip:**' callout, "
                "and '## Frequently Asked Questions' with 4 '### Question?' items."
            ),
        },
    },
    "required": [
        "title",
        "slug",
        "description",
        "reading_time",
        "keywords",
        "pin_highlights",
        "markdown_body",
    ],
}


def load_published_state() -> Dict[str, Any]:
    if PUBLISHED_PATH.exists():
        data = json.loads(PUBLISHED_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.setdefault("site_url", build.DEFAULT_SITE_URL)
            data.setdefault("published", [])
            return data
    return {"site_url": build.DEFAULT_SITE_URL, "published": []}


def save_published_state(data: Dict[str, Any]) -> None:
    PUBLISHED_PATH.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def get_existing_topics() -> Tuple[Set[str], List[str]]:
    slugs: Set[str] = set()
    titles: List[str] = []
    if CONTENT_DIR.exists():
        for md_path in sorted(CONTENT_DIR.rglob("*.md")):
            meta, _ = build.parse_frontmatter(md_path.read_text(encoding="utf-8"))
            slug = str(meta.get("slug") or build.slugify(md_path.stem))
            title = str(meta.get("title") or md_path.stem)
            slugs.add(slug)
            titles.append(title)
    return slugs, titles


def save_generated_markdown(category: str, article: Dict[str, Any]) -> Path:
    slug = build.slugify(str(article["slug"]))
    today = datetime.date.today().isoformat()
    target_dir = CONTENT_DIR / category
    target_dir.mkdir(parents=True, exist_ok=True)
    md_path = target_dir / f"{slug}.md"

    def yq(val: str) -> str:
        escaped = val.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'

    lines = [
        "---",
        f"title: {yq(str(article['title']))}",
        f"slug: {yq(slug)}",
        f"category: {yq(category)}",
        f"description: {yq(str(article['description']))}",
        f"date: {yq(today)}",
        f"reading_time: {yq(str(article.get('reading_time') or '6 min read'))}",
        'source: "gemini"',
        "keywords:",
    ]
    for kw in article.get("keywords") or []:
        lines.append(f"  - {yq(str(kw))}")
    lines.append("pin_highlights:")
    for hl in (article.get("pin_highlights") or [])[:5]:
        lines.append(f"  - {yq(str(hl))}")
    lines.append("---")

    body = str(article["markdown_body"]).strip()
    body = re.sub(r"^#\s+.+\n+", "", body)
    md_path.write_text("\n".join(lines) + "\n\n" + body + "\n", encoding="utf-8")
    return md_path


def generate_daily_articles() -> List[Path]:
    """Generate up to 3 new articles (1 per category) via Gemini API if GEMINI_API_KEY is set."""
    api_key = (os.environ.get("GEMINI_API_KEY") or "").strip()
    if not api_key:
        print("[Gemini] GEMINI_API_KEY not set — skipping new article generation and using backlog.")
        return []

    try:
        from google import genai
    except ImportError:
        print("[Gemini] google-genai not installed — skipping generation and using backlog.")
        return []

    env_model = (os.environ.get("GEMINI_MODEL") or "").strip()
    models_to_try = (env_model,) + tuple(m for m in DEFAULT_MODELS if m != env_model) if env_model else DEFAULT_MODELS

    client = genai.Client(api_key=api_key)
    existing_slugs, existing_titles = get_existing_topics()
    created_paths: List[Path] = []

    category_briefs = [
        (
            "excel",
            "a high-demand practical Microsoft Excel formula, PivotTable, Power Query, conditional formatting, or spreadsheet automation cheat sheet",
        ),
        (
            "windows-11",
            "a common real-world Windows 11 error fix, performance fix, shortcut guide, or networking/hardware troubleshooting cheat sheet",
        ),
        (
            "ai-prompts",
            "a practical workplace AI prompt cheat sheet with copy-paste templates for office professionals, analysts, managers, or freelancers",
        ),
    ]

    system_instruction = (
        "You are the lead technical editor of DeskCheatSheet, an English-language desk reference site. "
        "Write concise, high-accuracy, copy-ready cheat sheets with Markdown reference tables, numbered steps, "
        "fenced code/formula/prompt blocks, a Pro Tip blockquote, and a 4-question FAQ section."
    )

    for category, brief in category_briefs:
        avoid_list = "\n".join(f"- {t}" for t in existing_titles)
        prompt = (
            f"Create ONE brand-new DeskCheatSheet article in category '{category}' covering {brief}.\n\n"
            f"You MUST choose a completely distinct topic not overlapping with any existing title below:\n{avoid_list}\n\n"
            "Requirements:\n"
            "- High search demand, evergreen office utility.\n"
            "- Include at least 1 Markdown comparison/syntax/error table.\n"
            "- Include numbered step-by-step instructions with fenced code blocks.\n"
            "- End with '## Frequently Asked Questions' containing 4 realistic '### ...?' Q&A items.\n"
            "- Provide exactly 3 short, punchy takeaways in `pin_highlights` (40-78 characters each)."
        )

        article_data: Optional[Dict[str, Any]] = None
        last_err: Optional[str] = None
        for model_name in models_to_try:
            try:
                interaction = client.interactions.create(
                    model=model_name,
                    system_instruction=system_instruction,
                    input=prompt,
                    response_format={
                        "type": "text",
                        "mime_type": "application/json",
                        "schema": ARTICLE_SCHEMA,
                    },
                    store=False,
                )
                raw_text = interaction.output_text
                if not raw_text:
                    raise RuntimeError("Empty output_text from Gemini API.")
                parsed = json.loads(raw_text)
                slug = build.slugify(str(parsed.get("slug") or parsed.get("title") or ""))
                if not slug or slug in existing_slugs:
                    raise RuntimeError(f"Generated duplicate or empty slug: '{slug}'")
                parsed["slug"] = slug
                article_data = parsed
                print(f"[Gemini] Generated ({category}) via {model_name}: {parsed['title']} [{slug}]")
                break
            except Exception as exc:
                last_err = f"{model_name}: {type(exc).__name__}: {exc}"
                print(f"[Gemini] Warning on {category} ({last_err})")

        if article_data:
            md_path = save_generated_markdown(category, article_data)
            created_paths.append(md_path)
            existing_slugs.add(article_data["slug"])
            existing_titles.append(str(article_data["title"]))
        else:
            print(f"[Gemini] Skipped generation for '{category}' after fallback attempts; continuing with backlog.")

    return created_paths


def collect_unpublished_candidates(published_slugs: Set[str], site_url: str) -> Dict[str, List[Dict[str, Any]]]:
    """Collect all unpublished articles & calculators grouped by RSS feed (`excel`, `windows`, `ai`)."""
    buckets: Dict[str, List[Dict[str, Any]]] = {"excel": [], "windows": [], "ai": []}

    # 1. Markdown articles from content/
    if CONTENT_DIR.exists():
        for md_path in sorted(CONTENT_DIR.rglob("*.md")):
            raw = md_path.read_text(encoding="utf-8")
            meta, body = build.parse_frontmatter(raw)
            slug = str(meta.get("slug") or build.slugify(md_path.stem))
            if slug in published_slugs:
                continue
            category = str(meta.get("category") or md_path.parent.name).strip().lower()
            feed_key = build.CATEGORY_TO_RSS_FEED.get(category)
            if feed_key not in buckets:
                continue

            title = str(meta.get("title") or slug.replace("-", " ").title())
            description = str(meta.get("description") or f"Practical cheat sheet: {title}")
            date_str = str(meta.get("date") or "2026-12-24")
            is_generated = 1 if str(meta.get("source") or "").strip().lower() == "gemini" else 0

            highlights = meta.get("pin_highlights")
            if isinstance(highlights, list) and highlights:
                bullets = [str(x) for x in highlights[:3]]
            else:
                bullets = re.findall(r"^##\s+(.+)$", body, flags=re.MULTILINE)[:3]

            buckets[feed_key].append(
                {
                    "slug": slug,
                    "category": category,
                    "rss_feed": feed_key,
                    "article_title": title,
                    "pin_title": title,
                    "subtitle": description,
                    "description": description,
                    "bullets": bullets,
                    "article_url": f"{site_url}/articles/{slug}/",
                    "priority": (is_generated, 0, date_str, slug),
                }
            )

    # 2. Interactive calculators distributed into matching feeds
    for calc in build.CALCULATORS:
        slug = calc["slug"]
        if slug in published_slugs:
            continue
        pin_meta = CALCULATOR_PIN_DATA.get(slug)
        if not pin_meta:
            continue
        feed_key = pin_meta["rss_feed"]
        buckets[feed_key].append(
            {
                "slug": slug,
                "category": "calculators",
                "rss_feed": feed_key,
                "article_title": calc["title"],
                "pin_title": pin_meta["pin_title"],
                "subtitle": pin_meta["subtitle"],
                "description": calc["description"],
                "bullets": pin_meta["pin_bullets"],
                "article_url": f"{site_url}{calc['url']}",
                # Priority: right alongside starter articles (before Gemini-generated articles)
                "priority": (0, 1, calc.get("date", "2026-12-24"), slug),
            }
        )

    for feed_key in buckets:
        buckets[feed_key].sort(key=lambda item: item["priority"])

    return buckets


def run_daily(site_url: str = build.DEFAULT_SITE_URL, skip_generate: bool = False) -> Dict[str, Any]:
    site_url = site_url.rstrip("/")
    domain = re.sub(r"^https?://", "", site_url).rstrip("/")

    # Step 1: Optionally generate 3 fresh articles via Gemini API
    generated: List[Path] = []
    if not skip_generate:
        generated = generate_daily_articles()
    else:
        print("[Autopilot] --skip-generate set; using existing unpublished backlog.")

    # Step 2: Load published_pins.json and collect unpublished candidates
    state = load_published_state()
    published_list: List[Dict[str, Any]] = state.get("published", [])
    published_slugs: Set[str] = {str(e.get("slug") or "") for e in published_list}

    buckets = collect_unpublished_candidates(published_slugs, site_url)
    released: List[Dict[str, Any]] = []
    base_now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)

    # Step 3: Pick exactly 1 item per feed (excel, windows, ai), render PNG pin, record published_rss
    for idx, feed_key in enumerate(("excel", "windows", "ai")):
        candidates = buckets[feed_key]
        if not candidates:
            print(f"[Autopilot] No unpublished items remaining for feed '{feed_key}'.")
            continue

        item = candidates[0]
        slug = item["slug"]
        feed_cfg = FEED_CONFIG[feed_key]

        pin_path = render_pin.render_pin_card(
            title=item["pin_title"],
            category=item["category"],
            bullets=item["bullets"],
            slug=slug,
            subtitle=item["subtitle"],
            site_domain=domain,
        )

        pub_dt = base_now + datetime.timedelta(seconds=idx)
        pub_iso = pub_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        seo_desc = f"{item['description']} Save this cheat sheet for fast desk reference! {feed_cfg['hashtags']}"

        record = {
            "slug": slug,
            "category": item["category"],
            "rss_feed": feed_key,
            "status": "published_rss",
            "article_title": item["article_title"],
            "pin_title": item["pin_title"],
            "pin_description": seo_desc,
            "article_url": item["article_url"],
            "pin_image": f"pins/{pin_path.name}",
            "pin_image_url": f"{site_url}/pins/{pin_path.name}",
            "board": feed_cfg["board"],
            "published_at": pub_iso,
        }
        published_list.append(record)
        released.append(record)
        print(f"[Autopilot] Released to {feed_key}.xml -> {slug} (pin: {pin_path.name})")

    state["site_url"] = site_url
    state["published"] = published_list
    save_published_state(state)

    # Step 4: Rebuild entire static site + dist/pins/ + 3 RSS feeds
    build_summary = build.build_site(site_url=site_url)
    print(
        f"[Autopilot] Build complete -> articles={build_summary['articles']}, "
        f"pins={build_summary['pins_copied']}, rss={build_summary['rss_counts']}"
    )

    return {
        "generated_count": len(generated),
        "released": released,
        "build": build_summary,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run DeskCheatSheet daily cloud autopilot (Gemini generation, pin rendering, RSS & site build)."
    )
    parser.add_argument(
        "--site-url",
        default=build.DEFAULT_SITE_URL,
        help="Canonical site URL (default: https://deskcheatsheet.pages.dev).",
    )
    parser.add_argument(
        "--skip-generate",
        action="store_true",
        help="Skip Gemini API generation and only release 3 unpublished items from the existing backlog.",
    )
    args = parser.parse_args()
    run_daily(site_url=args.site_url, skip_generate=args.skip_generate)


if __name__ == "__main__":
    main()
