#!/usr/bin/env python3
"""
DeskCheatSheet Static Site Generator (Pure Python Standard Library)

Reads Markdown cheat sheets from `content/`, HTML templates from `templates/`,
ad slot HTML from `ad_config.json`, and static assets from `static/`, then
builds the complete production static site into `dist/`.
"""

from __future__ import annotations

import argparse
import datetime
import html
import json
import os
import re
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

BASE_DIR = Path(__file__).resolve().parent
CONTENT_DIR = BASE_DIR / "content"
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"
DIST_DIR = BASE_DIR / "dist"
AD_CONFIG_PATH = BASE_DIR / "ad_config.json"

DEFAULT_SITE_URL = os.environ.get("SITE_URL", "https://deskcheatsheet.pages.dev").rstrip("/")

CATEGORIES: Dict[str, Dict[str, str]] = {
    "excel": {
        "slug": "excel",
        "label": "Excel Formulas",
        "nav_key": "NAV_EXCEL",
        "title": "Excel Formula Cheat Sheets",
        "short_desc": "Copy-ready syntax tables, examples, and fixes for XLOOKUP, INDEX MATCH, SUMIFS, IF/IFS, and text functions.",
        "meta_desc": "Practical Excel formula cheat sheets with reference tables, step-by-step examples, and troubleshooting FAQs.",
    },
    "windows-11": {
        "slug": "windows-11",
        "label": "Windows 11 Fixes",
        "nav_key": "NAV_WIN11",
        "title": "Windows 11 Troubleshooting Cheat Sheets",
        "short_desc": "Safe PowerShell, Command Prompt, and Settings fixes for frozen taskbars, failed updates, high RAM/CPU, Wi-Fi, and sound.",
        "meta_desc": "Step-by-step Windows 11 error fix guides with diagnostic tables, copyable commands, and FAQs.",
    },
    "ai-prompts": {
        "slug": "ai-prompts",
        "label": "Work AI Prompts",
        "nav_key": "NAV_AI",
        "title": "Practical Work AI Prompt Cheat Sheets",
        "short_desc": "Structured prompt templates for emails, meeting summaries, Excel analysis, SOPs, and executive research briefs.",
        "meta_desc": "Copy-paste workplace AI prompt cheat sheets with variable tables, workflows, and quality-control FAQs.",
    },
    "calculators": {
        "slug": "calculators",
        "label": "Calculators",
        "nav_key": "NAV_CALC",
        "title": "Interactive Desk Calculators",
        "short_desc": "Instant client-side calculators for PC electricity cost and multi-mode percentages with matching Excel formulas.",
        "meta_desc": "Free browser-based calculators for PC power consumption cost and everyday percentage math.",
    },
}

CALCULATORS: List[Dict[str, str]] = [
    {
        "title": "PC Power Consumption & Electricity Cost Calculator",
        "slug": "pc-power-calculator",
        "url": "/calculators/pc-power-calculator/",
        "category": "calculators",
        "category_label": "Calculators",
        "description": "Calculate daily, monthly, and yearly electricity costs for any PC, gaming rig, or home server including PSU efficiency and monitor wattage.",
        "reading_time": "Interactive Tool",
        "keywords": "pc power calculator electricity cost watts kwh gaming pc psu energy bill",
        "header_tpl": "calc_pc_header.html",
        "top_tpl": "calc_pc_top.html",
        "bottom_tpl": "calc_pc_bottom.html",
        "script": "/assets/js/calc-pc-power.js",
        "date": "2026-12-24",
    },
    {
        "title": "Percentage Calculator & Excel Formula Helper",
        "slug": "percentage-calculator",
        "url": "/calculators/percentage-calculator/",
        "category": "calculators",
        "category_label": "Calculators",
        "description": "Compute X% of Y, share of total, percentage increase/decrease, discounts, markups, and reverse tax with live Excel formulas.",
        "reading_time": "Interactive Tool",
        "keywords": "percentage calculator percent change increase decrease discount markup reverse vat excel",
        "header_tpl": "calc_pct_header.html",
        "top_tpl": "calc_pct_top.html",
        "bottom_tpl": "calc_pct_bottom.html",
        "script": "/assets/js/calc-percentage.js",
        "date": "2026-12-24",
    },
]


def slugify(text: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9\s-]", "", text).strip().lower()
    cleaned = re.sub(r"[\s_-]+", "-", cleaned)
    return cleaned or "section"


def load_template(name: str) -> str:
    return (TEMPLATES_DIR / name).read_text(encoding="utf-8")


def load_ad_config() -> Dict[str, str]:
    if not AD_CONFIG_PATH.exists():
        return {"AD_SLOT_TOP": "", "AD_SLOT_MIDDLE": ""}
    data = json.loads(AD_CONFIG_PATH.read_text(encoding="utf-8"))
    if not data.get("enabled", True):
        return {"AD_SLOT_TOP": "", "AD_SLOT_MIDDLE": ""}
    slots = data.get("slots", {})
    return {
        "AD_SLOT_TOP": str(slots.get("AD_SLOT_TOP", "")),
        "AD_SLOT_MIDDLE": str(slots.get("AD_SLOT_MIDDLE", "")),
    }


def parse_frontmatter(raw_text: str) -> Tuple[Dict[str, Any], str]:
    """Parse simple YAML-style frontmatter delimited by --- lines."""
    lines = raw_text.replace("\r\n", "\n").split("\n")
    if not lines or lines[0].strip() != "---":
        return {}, raw_text

    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break

    if end_idx is None:
        return {}, raw_text

    meta: Dict[str, Any] = {}
    current_list_key: Optional[str] = None

    for line in lines[1:end_idx]:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("- ") and current_list_key:
            item = stripped[2:].strip().strip('"').strip("'")
            meta[current_list_key].append(item)
            continue
        if ":" in line:
            key, val = line.split(":", 1)
            key = key.strip()
            val = val.strip()
            if val == "":
                meta[key] = []
                current_list_key = key
            else:
                current_list_key = None
                if (val.startswith('"') and val.endswith('"')) or (
                    val.startswith("'") and val.endswith("'")
                ):
                    val = val[1:-1]
                meta[key] = val

    body = "\n".join(lines[end_idx + 1 :]).strip()
    return meta, body


def render_inline(text: str) -> str:
    """Safely convert inline Markdown (code, links, bold, italic) to HTML."""
    code_tokens: List[str] = []

    def _stash_code(match: re.Match) -> str:
        idx = len(code_tokens)
        code_tokens.append(f"<code>{html.escape(match.group(1))}</code>")
        return f"\x00CODE{idx}\x00"

    # 1. Extract inline code first so *, _, <, > inside formulas stay intact
    text = re.sub(r"`([^`]+)`", _stash_code, text)

    # 2. Escape remaining raw HTML entities
    text = html.escape(text)

    # 3. Links [label](url)
    def _link_repl(match: re.Match) -> str:
        label = match.group(1)
        url = match.group(2).strip()
        if url.startswith(("http://", "https://", "/", "#", "mailto:")):
            target = ' target="_blank" rel="noopener noreferrer"' if url.startswith("http") else ""
            return f'<a href="{url}"{target}>{label}</a>'
        return label

    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", _link_repl, text)

    # 4. Bold **text**
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)

    # 5. Italic *text* (only non-whitespace boundaries to avoid math operators like 2 * 3)
    text = re.sub(r"(?<!\*)\*(?!\s)([^*]+?)(?<!\s)\*(?!\*)", r"<em>\1</em>", text)

    # 6. Restore stashed inline code spans
    for idx, token in enumerate(code_tokens):
        text = text.replace(f"\x00CODE{idx}\x00", token)

    return text


def _is_table_sep(line: str) -> bool:
    stripped = line.strip()
    if "|" not in stripped:
        return False
    cells = [c.strip() for c in stripped.strip("|").split("|")]
    return len(cells) >= 2 and all(re.match(r"^:?-{3,}:?$", c) for c in cells)


def _split_table_row(line: str) -> List[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def markdown_to_html(md_text: str) -> Tuple[str, List[Tuple[str, str]], List[Tuple[str, str]]]:
    """
    Convert Markdown to clean semantic HTML.
    Returns: (html_body, toc_h2_items, faq_qa_pairs)
    """
    lines = md_text.replace("\r\n", "\n").split("\n")
    out: List[str] = []
    toc: List[Tuple[str, str]] = []
    faqs: List[Tuple[str, str]] = []

    in_faq_section = False
    current_faq_q: Optional[str] = None
    current_faq_a_parts: List[str] = []

    i = 0
    n = len(lines)

    def flush_faq() -> None:
        nonlocal current_faq_q, current_faq_a_parts
        if current_faq_q and current_faq_a_parts:
            faqs.append((current_faq_q, " ".join(current_faq_a_parts).strip()))
        current_faq_q = None
        current_faq_a_parts = []

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # Fenced code block
        if stripped.startswith("```"):
            lang = stripped[3:].strip()
            code_lines: List[str] = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            if i < n:
                i += 1  # consume closing ```
            lang_attr = f' class="language-{html.escape(lang)}"' if lang else ""
            code_html = html.escape("\n".join(code_lines))
            out.append(f"<pre><code{lang_attr}>{code_html}</code></pre>")
            continue

        # Horizontal rule
        if re.match(r"^(-{3,}|\*{3,}|_{3,})$", stripped):
            out.append("<hr>")
            i += 1
            continue

        # Headings
        heading_match = re.match(r"^(#{1,4})\s+(.+)$", stripped)
        if heading_match:
            level = len(heading_match.group(1))
            raw_title = heading_match.group(2).strip()
            heading_id = slugify(raw_title)
            rendered = render_inline(raw_title)

            if level == 2:
                flush_faq()
                toc.append((heading_id, raw_title))
                in_faq_section = "frequently asked" in raw_title.lower() or "faq" in raw_title.lower()
            elif level == 3 and in_faq_section:
                flush_faq()
                current_faq_q = raw_title

            out.append(f'<h{level} id="{heading_id}">{rendered}</h{level}>')
            i += 1
            continue

        # Markdown Table
        if "|" in stripped and i + 1 < n and _is_table_sep(lines[i + 1]):
            headers = _split_table_row(lines[i])
            i += 2  # skip header and separator
            rows: List[List[str]] = []
            while i < n and lines[i].strip() and "|" in lines[i]:
                rows.append(_split_table_row(lines[i]))
                i += 1
            thead = "".join(f"<th>{render_inline(h)}</th>" for h in headers)
            tbody_rows = []
            for row in rows:
                # Pad or truncate row cells to match header count
                padded = row + [""] * max(0, len(headers) - len(row))
                tds = "".join(f"<td>{render_inline(c)}</td>" for c in padded[: len(headers)])
                tbody_rows.append(f"<tr>{tds}</tr>")
            table_html = (
                '<div class="table-wrap"><table>'
                f"<thead><tr>{thead}</tr></thead>"
                f"<tbody>{''.join(tbody_rows)}</tbody>"
                "</table></div>"
            )
            out.append(table_html)
            continue

        # Blockquote
        if stripped.startswith(">"):
            bq_lines: List[str] = []
            while i < n and lines[i].strip().startswith(">"):
                bq_lines.append(lines[i].strip().lstrip(">").strip())
                i += 1
            out.append(f"<blockquote><p>{render_inline(' '.join(bq_lines))}</p></blockquote>")
            continue

        # Unordered list
        if re.match(r"^[-*]\s+", stripped):
            items: List[str] = []
            while i < n and re.match(r"^[-*]\s+", lines[i].strip()):
                item_text = re.sub(r"^[-*]\s+", "", lines[i].strip())
                items.append(f"<li>{render_inline(item_text)}</li>")
                i += 1
            out.append(f"<ul>{''.join(items)}</ul>")
            continue

        # Ordered list
        if re.match(r"^\d+\.\s+", stripped):
            items = []
            while i < n and re.match(r"^\d+\.\s+", lines[i].strip()):
                item_text = re.sub(r"^\d+\.\s+", "", lines[i].strip())
                items.append(f"<li>{render_inline(item_text)}</li>")
                i += 1
            out.append(f"<ol>{''.join(items)}</ol>")
            continue

        # Paragraph
        para_lines: List[str] = []
        while i < n:
            curr = lines[i].strip()
            if (
                not curr
                or curr.startswith("```")
                or curr.startswith("#")
                or curr.startswith(">")
                or re.match(r"^[-*]\s+", curr)
                or re.match(r"^\d+\.\s+", curr)
                or re.match(r"^(-{3,}|\*{3,}|_{3,})$", curr)
                or ("|" in curr and i + 1 < n and _is_table_sep(lines[i + 1]))
            ):
                break
            para_lines.append(curr)
            i += 1
        plain_para = " ".join(para_lines)
        if in_faq_section and current_faq_q:
            current_faq_a_parts.append(re.sub(r"[`*]", "", plain_para))
        out.append(f"<p>{render_inline(plain_para)}</p>")

    flush_faq()
    return "\n".join(out), toc, faqs


def split_article_html_midpoint(html_body: str) -> Tuple[str, str]:
    """Split rendered article HTML cleanly before the middle <h2> heading for AD_SLOT_MIDDLE."""
    h2_positions = [m.start() for m in re.finditer(r"<h2\b", html_body)]
    if len(h2_positions) >= 2:
        mid_idx = len(h2_positions) // 2
        split_at = h2_positions[mid_idx]
        return html_body[:split_at].strip(), html_body[split_at:].strip()
    return html_body, ""


def render_template(template_str: str, context: Dict[str, str]) -> str:
    result = template_str
    for key, value in context.items():
        result = result.replace("{{" + key + "}}", value)
    return result


def build_card_html(item: Dict[str, Any], include_filter_attrs: bool = False) -> str:
    cat = item["category"]
    cat_label = item["category_label"]
    attrs = ""
    if include_filter_attrs:
        safe_title = html.escape(item["title"] + " " + item.get("keywords", ""))
        attrs = f' data-directory-card data-category="{html.escape(cat)}" data-title="{safe_title}"'
    cta = "Open Calculator &rarr;" if cat == "calculators" else "Read Cheat Sheet &rarr;"
    return (
        f'<article class="article-card"{attrs}>'
        '<div class="article-card__top">'
        f'<span class="badge badge--{html.escape(cat)}">{html.escape(cat_label)}</span>'
        f'<span class="article-card__time">{html.escape(item["reading_time"])}</span>'
        "</div>"
        f'<h3><a href="{html.escape(item["url"])}">{html.escape(item["title"])}</a></h3>'
        f'<p>{html.escape(item["description"])}</p>'
        f'<a class="article-card__cta" href="{html.escape(item["url"])}">{cta}</a>'
        "</article>"
    )


def json_ld_tag(payload: Dict[str, Any]) -> str:
    dumped = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    return f'<script type="application/ld+json">{dumped}</script>'


def load_articles() -> List[Dict[str, Any]]:
    articles: List[Dict[str, Any]] = []
    if not CONTENT_DIR.exists():
        return articles

    for md_path in sorted(CONTENT_DIR.rglob("*.md")):
        raw = md_path.read_text(encoding="utf-8")
        meta, body = parse_frontmatter(raw)
        title = str(meta.get("title") or md_path.stem.replace("-", " ").title())
        slug = str(meta.get("slug") or slugify(md_path.stem))
        # Infer category from frontmatter or parent folder name
        category = str(meta.get("category") or md_path.parent.name).strip().lower()
        if category not in CATEGORIES:
            category = "excel"
        cat_info = CATEGORIES[category]
        description = str(meta.get("description") or f"Practical cheat sheet: {title}")
        date_str = str(meta.get("date") or datetime.date.today().isoformat())
        reading_time = str(meta.get("reading_time") or "5 min read")
        keywords_raw = meta.get("keywords", "")
        if isinstance(keywords_raw, list):
            keywords = " ".join(keywords_raw)
        else:
            keywords = str(keywords_raw)

        html_body, toc, faqs = markdown_to_html(body)
        articles.append(
            {
                "title": title,
                "slug": slug,
                "url": f"/articles/{slug}/",
                "category": category,
                "category_label": cat_info["label"],
                "description": description,
                "date": date_str,
                "reading_time": reading_time,
                "keywords": keywords,
                "html_body": html_body,
                "toc": toc,
                "faqs": faqs,
                "source_path": str(md_path),
            }
        )

    # Sort deterministically by category order then title
    cat_order = {"excel": 0, "windows-11": 1, "ai-prompts": 2, "calculators": 3}
    articles.sort(key=lambda a: (cat_order.get(a["category"], 9), a["title"].lower()))
    return articles


def write_output(rel_path: str, content: str) -> None:
    target = DIST_DIR / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def build_site(site_url: str = DEFAULT_SITE_URL) -> Dict[str, Any]:
    site_url = site_url.rstrip("/")
    today = datetime.date.today().isoformat()
    current_year = str(datetime.date.today().year)

    base_tpl = load_template("base.html")
    ads = load_ad_config()
    articles = load_articles()

    # Clean dist/ and copy static assets
    if DIST_DIR.exists():
        shutil.rmtree(DIST_DIR)
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    if STATIC_DIR.exists():
        shutil.copytree(STATIC_DIR, DIST_DIR / "assets")

    # Build unified search index (articles + calculators)
    search_items: List[Dict[str, str]] = []
    for item in articles + CALCULATORS:
        search_items.append(
            {
                "title": item["title"],
                "url": item["url"],
                "category": item["category"],
                "category_label": item["category_label"],
                "reading_time": item["reading_time"],
                "keywords": item.get("keywords", ""),
            }
        )

    search_index_json = json.dumps(search_items, ensure_ascii=False).replace("</", "<\\/")
    write_output("search-index.json", json.dumps(search_items, indent=2, ensure_ascii=False))

    sitemap_entries: List[Tuple[str, str, str, str]] = []

    def render_page(
        *,
        rel_path: str,
        canonical_path: str,
        page_title: str,
        meta_desc: str,
        page_type: str,
        page_header: str,
        content_top: str,
        content_bottom: str,
        active_nav: str = "",
        og_type: str = "website",
        structured_data: str = "",
        extra_scripts: str = "",
        include_mid_ad: bool = True,
        include_top_ad: bool = True,
        priority: str = "0.7",
        changefreq: str = "weekly",
        lastmod: str = today,
        in_sitemap: bool = True,
    ) -> None:
        nav_flags = {
            "NAV_EXCEL": " is-active" if active_nav == "excel" else "",
            "NAV_WIN11": " is-active" if active_nav == "windows-11" else "",
            "NAV_AI": " is-active" if active_nav == "ai-prompts" else "",
            "NAV_CALC": " is-active" if active_nav == "calculators" else "",
        }
        canonical_url = f"{site_url}{canonical_path}"
        ctx = {
            "PAGE_TITLE": html.escape(page_title),
            "META_DESCRIPTION": html.escape(meta_desc),
            "CANONICAL_URL": html.escape(canonical_url),
            "OG_TYPE": og_type,
            "PAGE_TYPE": page_type,
            "STRUCTURED_DATA": structured_data,
            "PAGE_HEADER": page_header,
            "AD_SLOT_TOP": ads["AD_SLOT_TOP"] if include_top_ad else "",
            "CONTENT_TOP": content_top,
            "AD_SLOT_MIDDLE": ads["AD_SLOT_MIDDLE"] if include_mid_ad else "",
            "CONTENT_BOTTOM": content_bottom,
            "CURRENT_YEAR": current_year,
            "SEARCH_INDEX_JSON": search_index_json,
            "EXTRA_SCRIPTS": extra_scripts,
            **nav_flags,
        }
        rendered = render_template(base_tpl, ctx)
        write_output(rel_path, rendered)
        if in_sitemap:
            sitemap_entries.append((canonical_url, lastmod, changefreq, priority))

    # 1. Home page
    cat_cards_html: List[str] = []
    for cat_slug, info in CATEGORIES.items():
        count = (
            len(CALCULATORS)
            if cat_slug == "calculators"
            else sum(1 for a in articles if a["category"] == cat_slug)
        )
        noun = "tools" if cat_slug == "calculators" else "cheat sheets"
        cat_cards_html.append(
            f'<a class="category-card" href="/{cat_slug}/">'
            f'<span class="badge badge--{cat_slug}" style="align-self:flex-start;">{html.escape(info["label"])}</span>'
            f'<h3>{html.escape(info["title"])}</h3>'
            f'<p>{html.escape(info["short_desc"])}</p>'
            f'<span class="category-count">{count} {noun} &rarr;</span>'
            "</a>"
        )

    calc_cards_html = "\n".join(build_card_html(c) for c in CALCULATORS)
    all_cards_html = "\n".join(build_card_html(item, include_filter_attrs=True) for item in articles + CALCULATORS)

    home_header = render_template(
        load_template("home_header.html"),
        {
            "TOTAL_ARTICLES": str(len(articles)),
            "TOTAL_CALCULATORS": str(len(CALCULATORS)),
        },
    )
    home_top = render_template(
        load_template("home_top.html"),
        {
            "CATEGORY_CARDS": "\n".join(cat_cards_html),
            "CALCULATOR_CARDS": calc_cards_html,
        },
    )
    home_bottom = render_template(
        load_template("home_bottom.html"),
        {"ALL_CARDS": all_cards_html},
    )
    website_ld = json_ld_tag(
        {
            "@context": "https://schema.org",
            "@type": "WebSite",
            "name": "DeskCheatSheet",
            "url": f"{site_url}/",
            "description": "Practical cheat sheets for Excel formulas, Windows 11 fixes, AI work prompts, and instant desk calculators.",
        }
    )

    render_page(
        rel_path="index.html",
        canonical_path="/",
        page_title="DeskCheatSheet — Practical Excel, Windows 11, AI Prompt & Calculator Guides",
        meta_desc="Fast, structured English cheat sheets for Excel formulas, Windows 11 error fixes, workplace AI prompts, and interactive desk calculators.",
        page_type="home",
        page_header=home_header,
        content_top=home_top,
        content_bottom=home_bottom,
        structured_data=website_ld,
        priority="1.0",
        changefreq="daily",
    )

    # 2. Category hub pages
    cat_header_tpl = load_template("category_header.html")
    for cat_slug, info in CATEGORIES.items():
        items = CALCULATORS if cat_slug == "calculators" else [a for a in articles if a["category"] == cat_slug]
        header_html = render_template(
            cat_header_tpl,
            {
                "CATEGORY_SLUG": cat_slug,
                "CATEGORY_LABEL": html.escape(info["label"]),
                "CATEGORY_TITLE": html.escape(info["title"]),
                "CATEGORY_DESCRIPTION": html.escape(info["meta_desc"]),
            },
        )
        grid_class = "card-grid card-grid--two" if cat_slug == "calculators" else "card-grid"
        cards_markup = f'<section class="{grid_class}">' + "\n".join(build_card_html(it) for it in items) + "</section>"
        render_page(
            rel_path=f"{cat_slug}/index.html",
            canonical_path=f"/{cat_slug}/",
            page_title=f"{info['title']} | DeskCheatSheet",
            meta_desc=info["meta_desc"],
            page_type="category",
            page_header=header_html,
            content_top=cards_markup,
            content_bottom="",
            active_nav=cat_slug,
            include_mid_ad=False,
            priority="0.8",
        )

    # 3. Article pages
    art_header_tpl = load_template("article_header.html")
    for article in articles:
        header_html = render_template(
            art_header_tpl,
            {
                "CATEGORY_SLUG": article["category"],
                "CATEGORY_LABEL": html.escape(article["category_label"]),
                "TITLE": html.escape(article["title"]),
                "DESCRIPTION": html.escape(article["description"]),
                "DATE": html.escape(article["date"]),
                "READING_TIME": html.escape(article["reading_time"]),
            },
        )

        toc_html = ""
        if article["toc"]:
            toc_items = "".join(
                f'<li><a href="#{html.escape(hid)}">{html.escape(label)}</a></li>'
                for hid, label in article["toc"]
            )
            toc_html = (
                '<nav class="toc-box" aria-label="Table of contents">'
                '<div class="toc-box__title">On This Cheat Sheet</div>'
                f'<ol class="toc-list">{toc_items}</ol>'
                "</nav>"
            )

        top_body, bottom_body = split_article_html_midpoint(article["html_body"])

        if bottom_body:
            content_top = f'<article class="prose-shell prose-shell--split-top prose">{toc_html}\n{top_body}</article>'
            related = [a for a in articles if a["category"] == article["category"] and a["slug"] != article["slug"]][:3]
            related_html = ""
            if related:
                related_cards = "\n".join(build_card_html(r) for r in related)
                related_html = (
                    '<section class="related-section" aria-labelledby="related-heading">'
                    '<h2 id="related-heading">More in '
                    + html.escape(article["category_label"])
                    + "</h2>"
                    f'<div class="card-grid">{related_cards}</div>'
                    "</section>"
                )
            content_bottom = (
                f'<div class="prose-shell prose-shell--split-bottom prose">{bottom_body}</div>\n{related_html}'
            )
        else:
            content_top = f'<article class="prose-shell prose">{toc_html}\n{top_body}</article>'
            content_bottom = ""

        ld_blocks = [
            json_ld_tag(
                {
                    "@context": "https://schema.org",
                    "@type": "TechArticle",
                    "headline": article["title"],
                    "description": article["description"],
                    "datePublished": article["date"],
                    "dateModified": article["date"],
                    "author": {"@type": "Organization", "name": "DeskCheatSheet"},
                    "publisher": {"@type": "Organization", "name": "DeskCheatSheet"},
                    "mainEntityOfPage": f"{site_url}{article['url']}",
                }
            )
        ]
        if article["faqs"]:
            ld_blocks.append(
                json_ld_tag(
                    {
                        "@context": "https://schema.org",
                        "@type": "FAQPage",
                        "mainEntity": [
                            {
                                "@type": "Question",
                                "name": q,
                                "acceptedAnswer": {"@type": "Answer", "text": a},
                            }
                            for q, a in article["faqs"]
                        ],
                    }
                )
            )

        render_page(
            rel_path=f"articles/{article['slug']}/index.html",
            canonical_path=article["url"],
            page_title=f"{article['title']} | DeskCheatSheet",
            meta_desc=article["description"],
            page_type="article",
            page_header=header_html,
            content_top=content_top,
            content_bottom=content_bottom,
            active_nav=article["category"],
            og_type="article",
            structured_data="\n  ".join(ld_blocks),
            include_mid_ad=bool(bottom_body),
            priority="0.9",
            lastmod=article["date"],
        )

    # 4. Interactive Calculator pages
    for calc in CALCULATORS:
        calc_ld = json_ld_tag(
            {
                "@context": "https://schema.org",
                "@type": "WebApplication",
                "name": calc["title"],
                "url": f"{site_url}{calc['url']}",
                "applicationCategory": "UtilitiesApplication",
                "operatingSystem": "All",
                "description": calc["description"],
            }
        )
        render_page(
            rel_path=f"calculators/{calc['slug']}/index.html",
            canonical_path=calc["url"],
            page_title=f"{calc['title']} | DeskCheatSheet",
            meta_desc=calc["description"],
            page_type="calculator",
            page_header=load_template(calc["header_tpl"]),
            content_top=load_template(calc["top_tpl"]),
            content_bottom=load_template(calc["bottom_tpl"]),
            active_nav="calculators",
            structured_data=calc_ld,
            extra_scripts=f'<script src="{calc["script"]}" defer></script>',
            priority="0.9",
            lastmod=calc["date"],
        )

    # 5. Required Static Pages: About, Privacy Policy, Contact, 404
    page_header_tpl = load_template("page_header.html")
    static_pages = [
        (
            "about/index.html",
            "/about/",
            "About",
            "Editorial",
            "About DeskCheatSheet",
            "Learn how DeskCheatSheet builds verified, clutter-free cheat sheets for Excel, Windows 11, AI prompts, and desk calculators.",
            "about_top.html",
            "about_bottom.html",
        ),
        (
            "privacy-policy/index.html",
            "/privacy-policy/",
            "Privacy Policy",
            "Legal",
            "Privacy Policy",
            "How DeskCheatSheet handles hosting logs, browser-only calculators, advertising disclosures, and privacy requests.",
            "privacy_top.html",
            "privacy_bottom.html",
        ),
        (
            "contact/index.html",
            "/contact/",
            "Contact",
            "Support",
            "Contact DeskCheatSheet",
            "Suggest a new Excel, Windows 11, or AI prompt cheat sheet, report a correction, or reach our editorial team.",
            "contact_top.html",
            "contact_bottom.html",
        ),
    ]
    for rel_path, url_path, label, badge, title, desc, top_tpl, bottom_tpl in static_pages:
        header_html = render_template(
            page_header_tpl,
            {
                "PAGE_LABEL": html.escape(label),
                "PAGE_BADGE": html.escape(badge),
                "TITLE": html.escape(title),
                "DESCRIPTION": html.escape(desc),
            },
        )
        render_page(
            rel_path=rel_path,
            canonical_path=url_path,
            page_title=f"{title} | DeskCheatSheet",
            meta_desc=desc,
            page_type="static",
            page_header=header_html,
            content_top=load_template(top_tpl),
            content_bottom=load_template(bottom_tpl),
            priority="0.5",
            changefreq="monthly",
        )

    # 404 page
    not_found_header = render_template(
        page_header_tpl,
        {
            "PAGE_LABEL": "404",
            "PAGE_BADGE": "Not Found",
            "TITLE": "Page Not Found",
            "DESCRIPTION": "That cheat sheet URL doesn't exist or was moved. Use the search bar above or return home.",
        },
    )
    render_page(
        rel_path="404.html",
        canonical_path="/404.html",
        page_title="404 Page Not Found | DeskCheatSheet",
        meta_desc="Page not found on DeskCheatSheet.",
        page_type="static",
        page_header=not_found_header,
        content_top='<div class="prose-shell"><p><a class="btn-primary" href="/">Back to Home</a></p></div>',
        content_bottom="",
        include_top_ad=False,
        include_mid_ad=False,
        in_sitemap=False,
    )

    # 6. sitemap.xml
    url_nodes = []
    for loc, lastmod, changefreq, priority in sitemap_entries:
        url_nodes.append(
            "  <url>\n"
            f"    <loc>{html.escape(loc)}</loc>\n"
            f"    <lastmod>{html.escape(lastmod)}</lastmod>\n"
            f"    <changefreq>{changefreq}</changefreq>\n"
            f"    <priority>{priority}</priority>\n"
            "  </url>"
        )
    sitemap_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(url_nodes)
        + "\n</urlset>\n"
    )
    write_output("sitemap.xml", sitemap_xml)

    # 7. robots.txt
    robots_txt = (
        "User-agent: *\n"
        "Allow: /\n\n"
        f"Sitemap: {site_url}/sitemap.xml\n"
    )
    write_output("robots.txt", robots_txt)

    summary = {
        "articles": len(articles),
        "calculators": len(CALCULATORS),
        "sitemap_urls": len(sitemap_entries),
        "dist_dir": str(DIST_DIR),
        "site_url": site_url,
    }
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Build DeskCheatSheet static site into dist/.")
    parser.add_argument(
        "--site-url",
        default=DEFAULT_SITE_URL,
        help="Canonical site base URL (default: https://deskcheatsheet.pages.dev)",
    )
    args = parser.parse_args()
    result = build_site(site_url=args.site_url)
    print(
        f"Built DeskCheatSheet successfully -> {result['dist_dir']}\n"
        f"  Articles:    {result['articles']}\n"
        f"  Calculators: {result['calculators']}\n"
        f"  Sitemap URLs:{result['sitemap_urls']}\n"
        f"  Site URL:    {result['site_url']}"
    )


if __name__ == "__main__":
    main()
