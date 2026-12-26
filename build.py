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
import email.utils
import hashlib
import html
import json
import os
import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

try:
    import render_og  # type: ignore
except ImportError:  # pragma: no cover
    render_og = None

BASE_DIR = Path(__file__).resolve().parent
CONTENT_DIR = BASE_DIR / "content"
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"
TOOLS_DIR = BASE_DIR / "tools"
PINS_DIR = BASE_DIR / "pins"
DIST_DIR = BASE_DIR / "dist"
AD_CONFIG_PATH = BASE_DIR / "ad_config.json"
PUBLISHED_PINS_PATH = BASE_DIR / "published_pins.json"
TOOLS_REGISTRY_PATH = BASE_DIR / "tools_registry.json"
RSS_MAX_ITEMS = 30

RSS_FEEDS: Dict[str, Dict[str, str]] = {
    "excel": {
        "filename": "excel.xml",
        "title": "DeskCheatSheet — Excel Cheat Sheets & Calculators",
        "link_path": "/excel/",
        "description": "Practical Excel formula cheat sheets, lookup reference tables, and instant spreadsheet calculators from DeskCheatSheet.",
    },
    "windows": {
        "filename": "windows.xml",
        "title": "DeskCheatSheet — Windows 11 Fixes & PC Tools",
        "link_path": "/windows-11/",
        "description": "Step-by-step Windows 11 troubleshooting cheat sheets, command fixes, and PC power tools from DeskCheatSheet.",
    },
    "ai": {
        "filename": "ai.xml",
        "title": "DeskCheatSheet — Work AI Prompts",
        "link_path": "/ai-prompts/",
        "description": "Copy-paste workplace AI prompt cheat sheets for emails, meeting notes, Excel analysis, SOPs, and research briefs.",
    },
    "sheets": {
        "filename": "sheets.xml",
        "title": "DeskCheatSheet — Google Sheets Cheat Sheets & Tools",
        "link_path": "/google-sheets/",
        "description": "Copy-ready Google Sheets QUERY, IMPORTRANGE, ARRAYFORMULA, and error-fix guides plus browser formula builders.",
    },
    "sql": {
        "filename": "sql.xml",
        "title": "DeskCheatSheet — SQL & Regex Cheat Sheets & Tools",
        "link_path": "/sql-regex/",
        "description": "Practical SQL JOIN, window function, CTE, and regular expression cheat sheets plus interactive formatters and testers.",
    },
    "devtools": {
        "filename": "devtools.xml",
        "title": "DeskCheatSheet — VS Code & Terminal Cheat Sheets & Tools",
        "link_path": "/dev-tools/",
        "description": "Fast reference for VS Code shortcuts, Git, Bash, PowerShell, chmod, cron, and developer CLI utilities.",
    },
}

CATEGORY_TO_RSS_FEED: Dict[str, str] = {
    "excel": "excel",
    "windows-11": "windows",
    "ai-prompts": "ai",
    "google-sheets": "sheets",
    "sql-regex": "sql",
    "dev-tools": "devtools",
}

TOOL_CATEGORY_SHORT_LABEL: Dict[str, str] = {
    "excel": "Excel",
    "windows-11": "Windows 11",
    "ai-prompts": "AI Prompts",
    "google-sheets": "Google Sheets",
    "sql-regex": "SQL & Regex",
    "dev-tools": "VS Code & Terminal",
}

CALCULATOR_TO_RSS_FEED: Dict[str, str] = {}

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
    "google-sheets": {
        "slug": "google-sheets",
        "label": "Google Sheets",
        "nav_key": "NAV_SHEETS",
        "title": "Google Sheets Formula & QUERY Cheat Sheets",
        "short_desc": "Practical Google Sheets reference for QUERY, IMPORTRANGE, ARRAYFORMULA, REGEXEXTRACT, Apps Script, and formula error fixes.",
        "meta_desc": "Copy-ready Google Sheets formula cheat sheets covering QUERY, IMPORTRANGE, ARRAYFORMULA, regex functions, and error troubleshooting.",
    },
    "windows-11": {
        "slug": "windows-11",
        "label": "Windows 11 Fixes",
        "nav_key": "NAV_WIN11",
        "title": "Windows 11 Troubleshooting Cheat Sheets",
        "short_desc": "Safe PowerShell, Command Prompt, and Settings fixes for Update error codes, BSODs, frozen taskbars, high RAM/CPU, Wi-Fi, and audio.",
        "meta_desc": "Step-by-step Windows 11 error fix guides with diagnostic tables, copyable commands, and FAQs.",
    },
    "sql-regex": {
        "slug": "sql-regex",
        "label": "SQL & Regex",
        "nav_key": "NAV_SQL",
        "title": "SQL & Regex Pattern Cheat Sheets",
        "short_desc": "Instant reference for SQL JOINs, window functions, CTEs, PostgreSQL/MySQL date math, and copy-paste regular expressions.",
        "meta_desc": "Practical SQL query and regular expression cheat sheets with syntax tables, real examples, and debugging tips.",
    },
    "dev-tools": {
        "slug": "dev-tools",
        "label": "VS Code & Terminal",
        "nav_key": "NAV_DEV",
        "title": "VS Code, Git, Bash & PowerShell Cheat Sheets",
        "short_desc": "Fast keyboard shortcuts for VS Code plus safe one-liners for Git, Linux Bash, PowerShell, SSH, Docker, chmod, and cron.",
        "meta_desc": "Developer desk cheat sheets for VS Code shortcuts, Git workflows, Bash, PowerShell, cron schedules, and CLI commands.",
    },
    "ai-prompts": {
        "slug": "ai-prompts",
        "label": "Work AI Prompts",
        "nav_key": "NAV_AI",
        "title": "Practical Work AI Prompt Cheat Sheets",
        "short_desc": "Structured prompt templates for emails, meeting summaries, Excel analysis, SQL debugging, SOPs, and executive briefs.",
        "meta_desc": "Copy-paste workplace AI prompt cheat sheets with variable tables, workflows, and quality-control FAQs.",
    },
    "calculators": {
        "slug": "calculators",
        "label": "Free Tools",
        "nav_key": "NAV_CALC",
        "title": "Free Interactive Desk Tools & Calculators",
        "short_desc": "Instant client-side browser utilities for Excel, Google Sheets, Windows 11, SQL/Regex, Terminal/Dev Tools, and AI workflows.",
        "meta_desc": "Free zero-bloat browser tools and calculators for spreadsheets, Windows 11 repair scripts, SQL, Regex, CLI commands, and AI token costs.",
    },
}

CALCULATORS: List[Dict[str, Any]] = []


def load_tools_registry() -> List[Dict[str, Any]]:
    """
    Dynamically load interactive tools metadata from `tools_registry.json`.
    Supports both built-in tools (templates/ + static/js/) and modular tools
    in `tools/<slug>/{top.html, bottom.html, script.js}`.
    Updates module-level CALCULATORS and CALCULATOR_TO_RSS_FEED in place.
    """
    loaded: List[Dict[str, Any]] = []
    if TOOLS_REGISTRY_PATH.exists():
        raw = json.loads(TOOLS_REGISTRY_PATH.read_text(encoding="utf-8"))
        entries = raw.get("tools", []) if isinstance(raw, dict) else (raw if isinstance(raw, list) else [])
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            slug = str(entry.get("slug") or "").strip()
            if not slug:
                continue
            item = dict(entry)
            topic_cat = str(item.get("topic_category") or "excel").strip().lower()
            if topic_cat not in CATEGORY_TO_RSS_FEED:
                topic_cat = "excel"
            item["slug"] = slug
            item["url"] = str(item.get("url") or f"/calculators/{slug}/")
            item["category"] = "calculators"
            item["topic_category"] = topic_cat
            item["rss_feed"] = str(item.get("rss_feed") or CATEGORY_TO_RSS_FEED[topic_cat])
            short_domain = TOOL_CATEGORY_SHORT_LABEL.get(topic_cat, "Tools")
            item["category_label"] = str(item.get("category_label") or f"Free Tool · {short_domain}")
            item["reading_time"] = str(item.get("reading_time") or "Interactive Tool")
            item["date"] = str(item.get("date") or datetime.date.today().isoformat())

            keywords_val = item.get("keywords", "")
            if isinstance(keywords_val, list):
                item["keywords"] = " ".join(str(k) for k in keywords_val)
            else:
                item["keywords"] = str(keywords_val)

            # Modular folder layout: tools/<slug>/{top.html, bottom.html, script.js}
            source_dir = str(item.get("source_dir") or "").strip()
            if source_dir:
                norm_dir = source_dir.replace("\\", "/").rstrip("/")
                item.setdefault("top_file", f"{norm_dir}/top.html")
                item.setdefault("bottom_file", f"{norm_dir}/bottom.html")
                item.setdefault("script_file", f"{norm_dir}/script.js")
                item.setdefault("script", f"/assets/js/tools/{slug}.js")
            elif not item.get("top_tpl") and (TOOLS_DIR / slug / "top.html").exists():
                item["top_file"] = f"tools/{slug}/top.html"
                item["bottom_file"] = f"tools/{slug}/bottom.html"
                item["script_file"] = f"tools/{slug}/script.js"
                item.setdefault("script", f"/assets/js/tools/{slug}.js")

            loaded.append(item)

    CALCULATORS[:] = loaded
    CALCULATOR_TO_RSS_FEED.clear()
    for c in loaded:
        CALCULATOR_TO_RSS_FEED[c["slug"]] = c["rss_feed"]
    return loaded


load_tools_registry()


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
        if url.startswith(("http://", "https://", "/", "#")):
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
        ol_match = re.match(r"^(\d+)\.\s+", stripped)
        if ol_match:
            start_num = int(ol_match.group(1))
            items = []
            while i < n and re.match(r"^\d+\.\s+", lines[i].strip()):
                item_text = re.sub(r"^\d+\.\s+", "", lines[i].strip())
                items.append(f"<li>{render_inline(item_text)}</li>")
                i += 1
            start_attr = f' start="{start_num}"' if start_num != 1 else ""
            out.append(f"<ol{start_attr}>{''.join(items)}</ol>")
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


def select_featured_tools(tools: List[Dict[str, Any]], limit: int = 6) -> List[Dict[str, Any]]:
    """Select up to `limit` newest tools, covering distinct verticals first for homepage breadth."""
    indexed = list(enumerate(tools))
    indexed.sort(key=lambda pair: (str(pair[1].get("date") or ""), -pair[0]), reverse=True)
    selected: List[Dict[str, Any]] = []
    seen_slugs: Set[str] = set()
    seen_topics: Set[str] = set()
    for _, tool in indexed:
        topic = str(tool.get("topic_category") or "")
        if topic not in seen_topics and tool["slug"] not in seen_slugs:
            selected.append(tool)
            seen_slugs.add(tool["slug"])
            seen_topics.add(topic)
            if len(selected) >= limit:
                return selected
    for _, tool in indexed:
        if tool["slug"] not in seen_slugs:
            selected.append(tool)
            seen_slugs.add(tool["slug"])
            if len(selected) >= limit:
                break
    return selected


def select_latest_articles(
    articles: List[Dict[str, Any]], per_category: int = 2, limit: int = 12
) -> List[Dict[str, Any]]:
    """Select up to `limit` latest cheat sheets (up to `per_category` per vertical across all 6 verticals)."""
    verticals = ("excel", "google-sheets", "windows-11", "sql-regex", "dev-tools", "ai-prompts")
    selected: List[Dict[str, Any]] = []
    seen_slugs: Set[str] = set()

    for cat in verticals:
        cat_items = [a for a in articles if a["category"] == cat]
        cat_items.sort(key=lambda a: (str(a.get("date") or ""), a["title"].lower()), reverse=True)
        for art in cat_items[:per_category]:
            if art["slug"] not in seen_slugs:
                selected.append(art)
                seen_slugs.add(art["slug"])
                if len(selected) >= limit:
                    return selected

    if len(selected) < limit:
        remaining = [a for a in articles if a["slug"] not in seen_slugs]
        remaining.sort(key=lambda a: (str(a.get("date") or ""), a["title"].lower()), reverse=True)
        for art in remaining:
            selected.append(art)
            seen_slugs.add(art["slug"])
            if len(selected) >= limit:
                break
    return selected


def build_card_html(item: Dict[str, Any], include_filter_attrs: bool = False) -> str:
    cat = item["category"]
    cat_label = item["category_label"]
    attrs = ""
    if include_filter_attrs:
        safe_title = html.escape(item["title"] + " " + item.get("keywords", ""))
        topic_cat = str(item.get("topic_category") or "")
        topic_attr = f' data-topic-category="{html.escape(topic_cat)}"' if topic_cat else ""
        attrs = f' data-directory-card data-category="{html.escape(cat)}"{topic_attr} data-title="{safe_title}"'
    cta = "Open Tool &rarr;" if cat == "calculators" else "Read Cheat Sheet &rarr;"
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


def extract_html_faqs(html_text: str) -> List[Tuple[str, str]]:
    """Extract (question, answer) pairs after a Frequently Asked Questions <h2> in tool templates."""
    match = re.search(r"<h2[^>]*>[^<]*Frequently Asked Questions[^<]*</h2>(.*)", html_text, flags=re.IGNORECASE | re.DOTALL)
    if not match:
        return []
    faq_chunk = match.group(1)
    pairs: List[Tuple[str, str]] = []
    for q_match in re.finditer(r"<h3[^>]*>(.*?)</h3>\s*<p[^>]*>(.*?)</p>", faq_chunk, flags=re.IGNORECASE | re.DOTALL):
        q_clean = html.unescape(re.sub(r"<[^>]+>", "", q_match.group(1))).strip()
        a_clean = html.unescape(re.sub(r"<[^>]+>", "", q_match.group(2))).strip()
        a_clean = re.sub(r"\s+", " ", a_clean)
        if q_clean and a_clean:
            pairs.append((q_clean, a_clean))
    return pairs


def get_related_tools(current_calc: Dict[str, Any], limit: int = 3) -> List[Dict[str, Any]]:
    """Select up to `limit` related interactive tools, prioritizing same topic_category then deterministic peers."""
    cur_slug = current_calc["slug"]
    cur_topic = current_calc.get("topic_category", "")
    cur_idx = next((idx for idx, c in enumerate(CALCULATORS) if c["slug"] == cur_slug), 0)
    rotated = CALCULATORS[cur_idx + 1 :] + CALCULATORS[:cur_idx]
    same_topic = [c for c in rotated if c.get("topic_category") == cur_topic]
    other_topic = [c for c in rotated if c.get("topic_category") != cur_topic]
    return (same_topic + other_topic)[:limit]


CTA_STOPWORDS: Set[str] = {
    "a", "an", "and", "are", "as", "at", "be", "by", "cheat", "complete", "desk", "do",
    "excel", "fast", "fix", "fixes", "for", "free", "from", "guide", "how", "in", "into",
    "is", "it", "of", "on", "online", "or", "practical", "prompt", "prompts", "reference",
    "sheet", "sheets", "step", "the", "to", "tool", "tools", "using", "windows", "11",
    "with", "work", "workplace", "your", "ai", "calculator", "formula", "formulas",
}


def _tokenize_for_match(text: str) -> Set[str]:
    words = re.findall(r"[a-z0-9]+", str(text or "").lower())
    return {w for w in words if len(w) >= 3 and w not in CTA_STOPWORDS}


def match_contextual_tool(article: Dict[str, Any], tools: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Pick the most relevant interactive tool for an article based on category + keyword/slug overlap."""
    if not tools:
        return None
    cat = str(article.get("category") or "").strip().lower()
    same_cat = [t for t in tools if str(t.get("topic_category") or "").strip().lower() == cat]
    candidates = same_cat if same_cat else list(tools)
    if len(candidates) == 1:
        return candidates[0]

    art_slug_tokens = _tokenize_for_match(article.get("slug", ""))
    art_tokens = (
        art_slug_tokens
        | _tokenize_for_match(article.get("title", ""))
        | _tokenize_for_match(article.get("keywords", ""))
        | _tokenize_for_match(article.get("description", ""))
    )

    best_tool = candidates[0]
    best_score = -1
    slug_digest = int(hashlib.md5(str(article.get("slug") or "").encode("utf-8")).hexdigest()[:8], 16)

    scored: List[Tuple[int, int, Dict[str, Any]]] = []
    for idx, tool in enumerate(candidates):
        t_slug_tokens = _tokenize_for_match(tool.get("slug", ""))
        t_all_tokens = (
            t_slug_tokens
            | _tokenize_for_match(tool.get("title", ""))
            | _tokenize_for_match(tool.get("keywords", ""))
            | _tokenize_for_match(tool.get("description", ""))
        )
        direct_slug_hits = len(art_slug_tokens & t_slug_tokens)
        broad_hits = len(art_tokens & t_all_tokens)
        score = direct_slug_hits * 4 + broad_hits
        scored.append((score, idx, tool))
        if score > best_score:
            best_score = score
            best_tool = tool

    if best_score == 0:
        return candidates[slug_digest % len(candidates)]
    return best_tool


def render_tool_cta_box(tool: Dict[str, Any]) -> str:
    """Render a compact, non-intrusive inline CTA banner linking an article to a matching free tool."""
    title = html.escape(str(tool.get("title") or "Interactive Tool"))
    desc = html.escape(str(tool.get("description") or ""))
    url = html.escape(str(tool.get("url") or "/calculators/"))
    return (
        '<aside class="tool-cta-banner" aria-label="Try Free Online Tool">'
        '<div class="tool-cta-banner__body">'
        '<span class="tool-cta-banner__eyebrow">Try Free Online Tool</span>'
        f'<div class="tool-cta-banner__title"><a href="{url}">{title}</a></div>'
        f'<p class="tool-cta-banner__desc">{desc}</p>'
        "</div>"
        f'<a class="btn-primary tool-cta-banner__btn" href="{url}">Open Free Tool &rarr;</a>'
        "</aside>"
    )


def inject_tool_cta_after_second_h2(html_body: str, cta_html: str) -> str:
    """
    Insert `cta_html` cleanly inside the 2nd <h2> section without sitting directly
    adjacent to AD_SLOT_MIDDLE (the midpoint <h2> split).
    """
    if not cta_html:
        return html_body

    h2_matches = list(re.finditer(r"<h2\b[^>]*>.*?</h2>", html_body, flags=re.DOTALL))
    if len(h2_matches) < 2:
        return f"{html_body}\n{cta_html}"

    mid_idx = len(h2_matches) // 2
    split_at = h2_matches[mid_idx].start()

    second_h2_end = h2_matches[1].end()
    section_limit = h2_matches[2].start() if len(h2_matches) >= 3 else len(html_body)
    section_slice = html_body[second_h2_end:section_limit]

    # Prefer placing right after the opening block (<p>, list, table-wrap, pre, blockquote) of the 2nd <h2>
    block_end = re.search(r"</(?:p|ul|ol|pre|blockquote)>|</table>\s*</div>", section_slice, flags=re.IGNORECASE)
    if block_end:
        candidate_pos = second_h2_end + block_end.end()
        # Avoid sticking directly above AD_SLOT_MIDDLE when section 2 has only 1 block before midpoint
        if split_at >= candidate_pos and not html_body[candidate_pos:split_at].strip():
            insert_pos = second_h2_end
        else:
            insert_pos = candidate_pos
    else:
        insert_pos = second_h2_end

    return f"{html_body[:insert_pos]}\n{cta_html}\n{html_body[insert_pos:]}"


def build_llms_txt(site_url: str, articles: List[Dict[str, Any]], tools: List[Dict[str, Any]]) -> str:
    """Generate a clean Markdown /llms.txt directory for LLM crawlers and AI assistants."""
    lines: List[str] = [
        "# DeskCheatSheet",
        "",
        "> Fast, zero-fluff English desk reference for Excel & Google Sheets formulas, Windows 11 troubleshooting scripts, SQL & Regex patterns, VS Code & Terminal shortcuts, workplace AI prompts, and free browser-based interactive tools.",
        "",
        f"Canonical URL: {site_url}/",
        "All interactive tools run 100% client-side in the browser with no sign-up or external tracking cookies.",
        "",
        "## Free Interactive Online Tools",
        "",
    ]
    for tool in tools:
        t_url = f"{site_url}{tool['url']}"
        lines.append(f"- [{tool['title']}]({t_url}): {tool['description']}")

    section_titles = [
        ("excel", "Excel Formula Cheat Sheets"),
        ("google-sheets", "Google Sheets Formula & QUERY Cheat Sheets"),
        ("windows-11", "Windows 11 Fixes & Troubleshooting Guides"),
        ("sql-regex", "SQL & Regex Pattern Cheat Sheets"),
        ("dev-tools", "VS Code & Terminal Cheat Sheets"),
        ("ai-prompts", "Workplace AI Prompt Cheat Sheets"),
    ]
    for cat_slug, heading in section_titles:
        cat_articles = [a for a in articles if a["category"] == cat_slug]
        if not cat_articles:
            continue
        lines.append("")
        lines.append(f"## {heading}")
        lines.append("")
        for art in cat_articles:
            a_url = f"{site_url}{art['url']}"
            lines.append(f"- [{art['title']}]({a_url}): {art['description']}")

    lines.extend(
        [
            "",
            "## Feeds & Site Pages",
            "",
            f"- [All Free Tools Directory]({site_url}/calculators/): Complete directory of interactive calculators and generators.",
            f"- [XML Sitemap]({site_url}/sitemap.xml): Machine-readable index of all canonical URLs.",
            f"- [Excel RSS Feed]({site_url}/rss/excel.xml): Latest Excel cheat sheets and tools.",
            f"- [Google Sheets RSS Feed]({site_url}/rss/sheets.xml): Latest Google Sheets guides and formula tools.",
            f"- [Windows 11 RSS Feed]({site_url}/rss/windows.xml): Latest Windows 11 fixes and PC tools.",
            f"- [SQL & Regex RSS Feed]({site_url}/rss/sql.xml): Latest SQL query and regex guides and tools.",
            f"- [VS Code & Terminal RSS Feed]({site_url}/rss/devtools.xml): Latest developer shortcuts, Bash/PowerShell guides, and CLI tools.",
            f"- [AI Prompts RSS Feed]({site_url}/rss/ai.xml): Latest workplace AI prompt guides and tools.",
            f"- [About DeskCheatSheet]({site_url}/about/): Editorial standards and mission.",
            f"- [Contact]({site_url}/contact/): Submit guide corrections, tool ideas, or legal/privacy inquiries.",
            f"- [Privacy Policy]({site_url}/privacy-policy/): Cookieless analytics and privacy disclosures.",
            "",
        ]
    )
    return "\n".join(lines)


def json_ld_tag(payload: Dict[str, Any]) -> str:
    dumped = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    return f'<script type="application/ld+json">{dumped}</script>'


def build_breadcrumb_ld(site_url: str, items: List[Tuple[str, str]]) -> str:
    """Build a Schema.org BreadcrumbList JSON-LD script block with sequential positions."""
    return json_ld_tag(
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {
                    "@type": "ListItem",
                    "position": idx,
                    "name": name,
                    "item": f"{site_url}{path}",
                }
                for idx, (name, path) in enumerate(items, start=1)
            ],
        }
    )


def normalize_meta_desc(text: str, max_len: int = 165) -> str:
    """Collapse whitespace and cleanly clamp only overlong descriptions at a word boundary."""
    cleaned = " ".join(str(text or "").split())
    if len(cleaned) <= max_len:
        return cleaned
    cut = cleaned[: max_len - 1].rsplit(" ", 1)[0].rstrip(" ,;:-—")
    if not cut:
        cut = cleaned[: max_len - 1].rstrip()
    return cut + ("." if not cut.endswith((".", "!", "?")) else "")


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
    cat_order = {
        "excel": 0,
        "google-sheets": 1,
        "windows-11": 2,
        "sql-regex": 3,
        "dev-tools": 4,
        "ai-prompts": 5,
        "calculators": 6,
    }
    articles.sort(key=lambda a: (cat_order.get(a["category"], 9), a["title"].lower()))
    return articles


def write_output(rel_path: str, content: str) -> None:
    target = DIST_DIR / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(content)


def xml_escape(text: str) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )


def parse_utc_datetime(raw: Optional[str]) -> datetime.datetime:
    if raw:
        cleaned = str(raw).strip()
        if cleaned.endswith("Z"):
            cleaned = cleaned[:-1] + "+00:00"
        try:
            dt = datetime.datetime.fromisoformat(cleaned)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=datetime.timezone.utc)
            return dt.astimezone(datetime.timezone.utc)
        except ValueError:
            pass
    return datetime.datetime.now(datetime.timezone.utc)


def format_rfc822(dt: datetime.datetime) -> str:
    return email.utils.format_datetime(dt.astimezone(datetime.timezone.utc), usegmt=True)


def resolve_rss_feed_key(entry: Dict[str, Any]) -> str:
    explicit = str(entry.get("rss_feed") or "").strip().lower()
    if explicit in RSS_FEEDS:
        return explicit
    slug = str(entry.get("slug") or "").strip().lower()
    if slug in CALCULATOR_TO_RSS_FEED:
        return CALCULATOR_TO_RSS_FEED[slug]
    cat = str(entry.get("category") or "").strip().lower()
    return CATEGORY_TO_RSS_FEED.get(cat, "excel")


def copy_pins_to_dist() -> int:
    """Copy all generated PNG pin cards from pins/ into dist/pins/."""
    out_pins_dir = DIST_DIR / "pins"
    out_pins_dir.mkdir(parents=True, exist_ok=True)
    copied = 0
    if PINS_DIR.exists():
        for png_path in sorted(PINS_DIR.glob("*.png")):
            if png_path.is_file():
                shutil.copy2(png_path, out_pins_dir / png_path.name)
                copied += 1
    return copied


def build_rss_feeds(site_url: str) -> Dict[str, int]:
    """Generate dist/rss/excel.xml, dist/rss/windows.xml, and dist/rss/ai.xml from published_pins.json."""
    entries: List[Dict[str, Any]] = []
    if PUBLISHED_PINS_PATH.exists():
        try:
            payload = json.loads(PUBLISHED_PINS_PATH.read_text(encoding="utf-8"))
            entries = [
                e
                for e in payload.get("published", [])
                if str(e.get("status") or "").strip().lower() == "published_rss"
            ]
        except (OSError, json.JSONDecodeError):
            entries = []

    buckets: Dict[str, List[Dict[str, Any]]] = {k: [] for k in RSS_FEEDS}
    for entry in entries:
        feed_key = resolve_rss_feed_key(entry)
        buckets[feed_key].append(entry)

    now_rfc822 = format_rfc822(datetime.datetime.now(datetime.timezone.utc))
    counts: Dict[str, int] = {}

    for feed_key, meta in RSS_FEEDS.items():
        items = buckets[feed_key]
        items.sort(key=lambda e: parse_utc_datetime(e.get("published_at")), reverse=True)
        items = items[:RSS_MAX_ITEMS]
        counts[feed_key] = len(items)

        feed_url = f"{site_url}/rss/{meta['filename']}"
        channel_link = f"{site_url}{meta['link_path']}"
        last_build = (
            format_rfc822(parse_utc_datetime(items[0].get("published_at")))
            if items
            else now_rfc822
        )

        item_blocks: List[str] = []
        for entry in items:
            slug = str(entry.get("slug") or "")
            title = str(entry.get("pin_title") or entry.get("article_title") or slug)
            link = str(entry.get("article_url") or f"{site_url}/articles/{slug}/")
            description = str(
                entry.get("pin_description")
                or entry.get("description")
                or f"Practical cheat sheet: {title}"
            )
            pub_date = format_rfc822(parse_utc_datetime(entry.get("published_at")))

            pin_rel = str(entry.get("pin_image") or f"pins/{slug}.png").replace("\\", "/").lstrip("/")
            pin_filename = Path(pin_rel).name
            pin_url = f"{site_url}/pins/{pin_filename}"
            pin_disk_path = DIST_DIR / "pins" / pin_filename
            if not pin_disk_path.exists():
                pin_disk_path = PINS_DIR / pin_filename
            pin_length = pin_disk_path.stat().st_size if pin_disk_path.exists() else 0

            item_blocks.append(
                "    <item>\n"
                f"      <title>{xml_escape(title)}</title>\n"
                f"      <link>{xml_escape(link)}</link>\n"
                f"      <description>{xml_escape(description)}</description>\n"
                f'      <guid isPermaLink="true">{xml_escape(link)}</guid>\n'
                f"      <pubDate>{xml_escape(pub_date)}</pubDate>\n"
                f'      <enclosure url="{xml_escape(pin_url)}" length="{pin_length}" type="image/png" />\n'
                f'      <media:content url="{xml_escape(pin_url)}" medium="image" type="image/png" width="1000" height="1500" />\n'
                "    </item>"
            )

        items_xml = ("\n" + "\n".join(item_blocks) + "\n") if item_blocks else "\n"
        rss_xml = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/" xmlns:atom="http://www.w3.org/2005/Atom">\n'
            "  <channel>\n"
            f"    <title>{xml_escape(meta['title'])}</title>\n"
            f"    <link>{xml_escape(channel_link)}</link>\n"
            f"    <description>{xml_escape(meta['description'])}</description>\n"
            "    <language>en-us</language>\n"
            f"    <lastBuildDate>{xml_escape(last_build)}</lastBuildDate>\n"
            f'    <atom:link href="{xml_escape(feed_url)}" rel="self" type="application/rss+xml" />'
            f"{items_xml}"
            "  </channel>\n"
            "</rss>\n"
        )
        # Validate XML well-formedness during build
        ET.fromstring(rss_xml.encode("utf-8"))
        write_output(f"rss/{meta['filename']}", rss_xml)

    return counts


INDEXNOW_KEY_PATTERN = re.compile(r"^[0-9a-fA-F]{32}\.txt$")


ROOT_PASSTHROUGH_FILES = {"_headers", "_redirects"}


def copy_indexnow_key_files() -> List[str]:
    """Copy 32-char hex IndexNow key files and Cloudflare Pages _headers/_redirects from static/ into root dist/."""
    copied: List[str] = []
    if STATIC_DIR.exists():
        for path in sorted(STATIC_DIR.iterdir()):
            if not path.is_file():
                continue
            if INDEXNOW_KEY_PATTERN.fullmatch(path.name) or path.name in ROOT_PASSTHROUGH_FILES:
                shutil.copy2(path, DIST_DIR / path.name)
                if INDEXNOW_KEY_PATTERN.fullmatch(path.name):
                    copied.append(path.name)
    return copied


def build_site(site_url: str = DEFAULT_SITE_URL) -> Dict[str, Any]:
    site_url = site_url.rstrip("/")
    today = datetime.date.today().isoformat()
    current_year = str(datetime.date.today().year)

    base_tpl = load_template("base.html")
    ads = load_ad_config()
    articles = load_articles()
    load_tools_registry()

    # Clean dist/ while preserving dist/og/ cache so unchanged 1200x630 OG images aren't re-rendered
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    for child in list(DIST_DIR.iterdir()):
        if child.name == "og" and child.is_dir():
            continue
        if child.is_dir():
            shutil.rmtree(child)
        else:
            child.unlink()
    if STATIC_DIR.exists():
        def _ignore_root_special_files(src_dir: str, names: List[str]) -> List[str]:
            if Path(src_dir).resolve() == STATIC_DIR.resolve():
                return [
                    n
                    for n in names
                    if INDEXNOW_KEY_PATTERN.fullmatch(n) or n in ROOT_PASSTHROUGH_FILES
                ]
            return []

        shutil.copytree(STATIC_DIR, DIST_DIR / "assets", ignore=_ignore_root_special_files)
    indexnow_keys = copy_indexnow_key_files()

    # Generate / reuse cached 1200x630 Open Graph PNG cards in dist/og/
    og_stats: Dict[str, int] = {"generated": 0, "cached": 0, "removed": 0, "total": 0}
    if render_og is not None:
        site_domain = re.sub(r"^https?://", "", site_url).rstrip("/")
        og_stats = render_og.ensure_site_og_images(
            dist_dir=DIST_DIR,
            articles=articles,
            tools=CALCULATORS,
            site_domain=site_domain,
        )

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
        og_image_path: str = "/og/default.png",
        robots_meta: str = "",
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
            "NAV_SHEETS": " is-active" if active_nav == "google-sheets" else "",
            "NAV_WIN11": " is-active" if active_nav == "windows-11" else "",
            "NAV_SQL": " is-active" if active_nav == "sql-regex" else "",
            "NAV_DEV": " is-active" if active_nav == "dev-tools" else "",
            "NAV_AI": " is-active" if active_nav == "ai-prompts" else "",
            "NAV_CALC": " is-active" if active_nav == "calculators" else "",
            "NAV_MORE": " is-active" if active_nav in ("google-sheets", "sql-regex", "dev-tools") else "",
        }
        canonical_url = f"{site_url}{canonical_path}"
        og_image_url = f"{site_url}{og_image_path}"
        safe_meta_desc = normalize_meta_desc(meta_desc)
        robots_line = f"{robots_meta}\n  " if robots_meta else ""
        ctx = {
            "PAGE_TITLE": html.escape(page_title),
            "META_DESCRIPTION": html.escape(safe_meta_desc),
            "ROBOTS_META": robots_line,
            "CANONICAL_URL": html.escape(canonical_url),
            "OG_TYPE": og_type,
            "OG_IMAGE_URL": html.escape(og_image_url),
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

    featured_tools = select_featured_tools(CALCULATORS, limit=6)
    latest_articles = select_latest_articles(articles, per_category=2, limit=12)

    calc_cards_html = "\n".join(build_card_html(c) for c in featured_tools)
    latest_article_cards_html = "\n".join(
        build_card_html(item, include_filter_attrs=True) for item in latest_articles
    )

    hub_links_html: List[str] = []
    for cat_slug in ("excel", "google-sheets", "windows-11", "sql-regex", "dev-tools", "ai-prompts"):
        info = CATEGORIES[cat_slug]
        count = sum(1 for a in articles if a["category"] == cat_slug)
        hub_links_html.append(
            f'<a class="hub-pill-link" href="/{cat_slug}/">'
            f'{html.escape(info["label"])} ({count}) &rarr;'
            "</a>"
        )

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
            "TOTAL_CALCULATORS": str(len(CALCULATORS)),
        },
    )
    home_bottom = render_template(
        load_template("home_bottom.html"),
        {
            "LATEST_ARTICLE_CARDS": latest_article_cards_html,
            "TOTAL_ARTICLES": str(len(articles)),
            "CATEGORY_HUB_LINKS": "\n".join(hub_links_html),
        },
    )
    org_same_as = [
        "https://github.com/Surimat/awesome-desk-cheatsheets",
        "https://gist.github.com/Surimat",
        "https://dev.to/deskcheatsheet",
        "https://bsky.app/profile/deskcheatsheet.bsky.social",
        "https://mastodon.social/@deskcheatsheet",
        "https://www.pinterest.com/deskcheatsheet/",
    ]
    home_ld_blocks = [
        json_ld_tag(
            {
                "@context": "https://schema.org",
                "@type": "WebSite",
                "name": "DeskCheatSheet",
                "url": f"{site_url}/",
                "description": "Free cheat sheets, Excel & Google Sheets formulas, Windows 11 fixes, SQL & Regex, VS Code & Terminal, and AI prompt guides, plus interactive online tools.",
                "inLanguage": "en",
                "publisher": {"@type": "Organization", "name": "DeskCheatSheet", "url": f"{site_url}/"},
            }
        ),
        json_ld_tag(
            {
                "@context": "https://schema.org",
                "@type": "Organization",
                "name": "DeskCheatSheet",
                "url": f"{site_url}/",
                "logo": f"{site_url}/assets/img/favicon.svg",
                "description": "Copy-ready cheat sheets and free browser tools for Excel, Google Sheets, Windows 11, SQL & Regex, VS Code & Terminal, and AI prompts.",
                "sameAs": org_same_as,
            }
        ),
    ]

    render_page(
        rel_path="index.html",
        canonical_path="/",
        page_title="Excel & Google Sheets Guides, Windows 11 Fixes & Free Tools",
        meta_desc="Free cheat sheets, Excel & Google Sheets formulas, Windows 11 fixes, SQL, VS Code & AI guides, plus interactive online tools. Copy-ready, no fluff.",
        page_type="home",
        page_header=home_header,
        content_top=home_top,
        content_bottom=home_bottom,
        structured_data="\n  ".join(home_ld_blocks),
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
        grid_class = "card-grid"
        if items:
            cards_markup = f'<section class="{grid_class}">' + "\n".join(build_card_html(it) for it in items) + "</section>"
        else:
            cards_markup = (
                '<section class="prose-shell">'
                f'<h2>New {html.escape(info["label"])} Guides Publishing Daily</h2>'
                f'<p>{html.escape(info["short_desc"])} Fresh copy-ready cheat sheets and interactive browser utilities for this hub are published automatically throughout the day.</p>'
                '<p><a class="btn-primary" href="/calculators/">Browse All Free Tools &rarr;</a></p>'
                "</section>"
            )
        cat_tools_markup = ""
        if cat_slug != "calculators":
            matching_tools = [c for c in CALCULATORS if c.get("topic_category") == cat_slug]
            if matching_tools:
                tool_cards = "\n".join(build_card_html(c) for c in matching_tools)
                cat_tools_markup = (
                    '<section style="margin-top:32px;" aria-labelledby="cat-tools-heading">'
                    '<div class="section-heading">'
                    f'<h2 id="cat-tools-heading">Free {html.escape(info["label"])} Tools</h2>'
                    '<a href="/calculators/">All free tools &rarr;</a>'
                    "</div>"
                    f'<div class="card-grid">{tool_cards}</div>'
                    "</section>"
                )
        cat_breadcrumb_ld = build_breadcrumb_ld(
            site_url,
            [("Home", "/"), (info["label"], f"/{cat_slug}/")],
        )
        render_page(
            rel_path=f"{cat_slug}/index.html",
            canonical_path=f"/{cat_slug}/",
            page_title=f"{info['title']} | DeskCheatSheet",
            meta_desc=info["meta_desc"],
            page_type="category",
            page_header=header_html,
            content_top=cards_markup,
            content_bottom=cat_tools_markup,
            active_nav=cat_slug,
            structured_data=cat_breadcrumb_ld,
            include_mid_ad=bool(cat_tools_markup),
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

        matched_tool = match_contextual_tool(article, CALCULATORS)
        cta_html = render_tool_cta_box(matched_tool) if matched_tool else ""
        enriched_html_body = inject_tool_cta_after_second_h2(article["html_body"], cta_html)
        top_body, bottom_body = split_article_html_midpoint(enriched_html_body)

        # Deterministic rotating 3-link mesh within the same category
        same_cat = [a for a in articles if a["category"] == article["category"]]
        cur_idx = next((idx for idx, a in enumerate(same_cat) if a["slug"] == article["slug"]), 0)
        ordered_peers = same_cat[cur_idx + 1 :] + same_cat[:cur_idx]
        related = ordered_peers[:3]
        related_html = ""
        if related:
            related_cards = "\n".join(build_card_html(r) for r in related)
            related_html = (
                '<section class="related-section" aria-labelledby="related-heading">'
                '<h2 id="related-heading">Related Cheat Sheets</h2>'
                f'<div class="card-grid">{related_cards}</div>'
                "</section>"
            )

        if bottom_body:
            content_top = f'<article class="prose-shell prose-shell--split-top prose">{toc_html}\n{top_body}</article>'
            content_bottom = (
                f'<div class="prose-shell prose-shell--split-bottom prose">{bottom_body}</div>\n{related_html}'
            )
        else:
            content_top = f'<article class="prose-shell prose">{toc_html}\n{top_body}</article>'
            content_bottom = related_html

        ld_blocks = [
            json_ld_tag(
                {
                    "@context": "https://schema.org",
                    "@type": "TechArticle",
                    "headline": article["title"],
                    "description": article["description"],
                    "image": f"{site_url}/og/{article['slug']}.png",
                    "datePublished": article["date"],
                    "dateModified": article["date"],
                    "author": {"@type": "Organization", "name": "DeskCheatSheet", "url": f"{site_url}/"},
                    "publisher": {
                        "@type": "Organization",
                        "name": "DeskCheatSheet",
                        "url": f"{site_url}/",
                        "logo": {"@type": "ImageObject", "url": f"{site_url}/assets/img/favicon.svg"},
                    },
                    "mainEntityOfPage": f"{site_url}{article['url']}",
                }
            ),
            build_breadcrumb_ld(
                site_url,
                [
                    ("Home", "/"),
                    (article["category_label"], f"/{article['category']}/"),
                    (article["title"], article["url"]),
                ],
            ),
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
            og_image_path=f"/og/{article['slug']}.png",
            structured_data="\n  ".join(ld_blocks),
            include_mid_ad=bool(bottom_body),
            priority="0.9",
            lastmod=article["date"],
        )

    # 4. Interactive Tool & Calculator pages (universal SEO template)
    tool_header_tpl = load_template("tool_header.html")
    for calc in CALCULATORS:
        topic_slug = str(calc.get("topic_category") or "excel")
        topic_label = CATEGORIES.get(topic_slug, CATEGORIES["excel"])["label"]
        header_html = render_template(
            tool_header_tpl,
            {
                "TOPIC_CATEGORY_SLUG": topic_slug,
                "TOPIC_CATEGORY_LABEL": html.escape(topic_label),
                "TITLE": html.escape(calc["title"]),
                "DESCRIPTION": html.escape(calc["description"]),
            },
        )
        if calc.get("top_file"):
            top_html = (BASE_DIR / str(calc["top_file"])).read_text(encoding="utf-8")
        else:
            top_html = load_template(calc["top_tpl"])

        if calc.get("bottom_file"):
            bottom_prose_html = (BASE_DIR / str(calc["bottom_file"])).read_text(encoding="utf-8")
        else:
            bottom_prose_html = load_template(calc["bottom_tpl"])

        if calc.get("script_file"):
            src_script = BASE_DIR / str(calc["script_file"])
            if src_script.exists():
                dst_script = DIST_DIR / "assets" / "js" / "tools" / f"{calc['slug']}.js"
                dst_script.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src_script, dst_script)

        related_tools = get_related_tools(calc, limit=3)
        related_tools_html = ""
        if related_tools:
            related_cards = "\n".join(build_card_html(rt) for rt in related_tools)
            related_tools_html = (
                '<section class="related-section" aria-labelledby="related-tools-heading">'
                '<h2 id="related-tools-heading">Related Tools</h2>'
                f'<div class="card-grid">{related_cards}</div>'
                "</section>"
            )
        content_bottom = f"{bottom_prose_html}\n{related_tools_html}"

        calc_ld_blocks = [
            json_ld_tag(
                {
                    "@context": "https://schema.org",
                    "@type": "WebApplication",
                    "name": calc["title"],
                    "url": f"{site_url}{calc['url']}",
                    "applicationCategory": "UtilitiesApplication",
                    "operatingSystem": "All",
                    "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
                    "description": calc["description"],
                }
            ),
            build_breadcrumb_ld(
                site_url,
                [
                    ("Home", "/"),
                    (CATEGORIES["calculators"]["label"], "/calculators/"),
                    (calc["title"], calc["url"]),
                ],
            ),
        ]
        tool_faqs = extract_html_faqs(bottom_prose_html)
        if tool_faqs:
            calc_ld_blocks.append(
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
                            for q, a in tool_faqs
                        ],
                    }
                )
            )

        render_page(
            rel_path=f"calculators/{calc['slug']}/index.html",
            canonical_path=calc["url"],
            page_title=f"{calc['title']} | DeskCheatSheet",
            meta_desc=calc["description"],
            page_type="calculator",
            page_header=header_html,
            content_top=top_html,
            content_bottom=content_bottom,
            active_nav="calculators",
            og_image_path=f"/og/{calc['slug']}.png",
            structured_data="\n  ".join(calc_ld_blocks),
            extra_scripts=f'<script src="{calc["script"]}" defer></script>',
            include_top_ad=True,
            include_mid_ad=True,
            priority="0.9",
            lastmod=calc["date"],
        )

    # 5. Required Static Pages: About, Privacy Policy, Contact, 404
    page_header_tpl = load_template("page_header.html")
    about_desc = "Learn how DeskCheatSheet builds verified cheat sheets and free browser tools for Excel, Google Sheets, Windows 11, SQL, Regex, VS Code, and AI prompts."
    about_ld = json_ld_tag(
        {
            "@context": "https://schema.org",
            "@type": "AboutPage",
            "name": "About DeskCheatSheet",
            "url": f"{site_url}/about/",
            "description": about_desc,
            "mainEntity": {
                "@type": "Organization",
                "name": "DeskCheatSheet",
                "url": f"{site_url}/",
                "logo": f"{site_url}/assets/img/favicon.svg",
                "sameAs": org_same_as,
            },
        }
    )
    static_pages = [
        (
            "about/index.html",
            "/about/",
            "About",
            "Editorial",
            "About DeskCheatSheet",
            about_desc,
            "about_top.html",
            "about_bottom.html",
            about_ld,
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
            "",
        ),
        (
            "contact/index.html",
            "/contact/",
            "Contact",
            "Support",
            "Contact DeskCheatSheet",
            "Suggest a new Excel, Google Sheets, Windows 11, SQL, Dev Tools, or AI prompt cheat sheet, report a correction, or reach our editorial team.",
            "contact_top.html",
            "contact_bottom.html",
            "",
        ),
    ]
    for rel_path, url_path, label, badge, title, desc, top_tpl, bottom_tpl, extra_ld in static_pages:
        header_html = render_template(
            page_header_tpl,
            {
                "PAGE_LABEL": html.escape(label),
                "PAGE_BADGE": html.escape(badge),
                "TITLE": html.escape(title),
                "DESCRIPTION": html.escape(desc),
            },
        )
        page_ld_parts = [p for p in (extra_ld, build_breadcrumb_ld(site_url, [("Home", "/"), (label, url_path)])) if p]
        render_page(
            rel_path=rel_path,
            canonical_path=url_path,
            page_title=f"{title} | DeskCheatSheet",
            meta_desc=desc,
            page_type="static",
            page_header=header_html,
            content_top=load_template(top_tpl),
            content_bottom=load_template(bottom_tpl),
            structured_data="\n  ".join(page_ld_parts),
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
        meta_desc="The requested DeskCheatSheet guide or free online tool could not be found. Search our cheat sheets or return to the homepage.",
        page_type="static",
        page_header=not_found_header,
        content_top='<div class="prose-shell"><p><a class="btn-primary" href="/">Back to Home</a></p></div>',
        content_bottom="",
        robots_meta='<meta name="robots" content="noindex, follow">',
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

    # 7. robots.txt & llms.txt
    robots_txt = (
        "User-agent: *\n"
        "Allow: /\n\n"
        f"Sitemap: {site_url}/sitemap.xml\n"
    )
    write_output("robots.txt", robots_txt)
    write_output("llms.txt", build_llms_txt(site_url, articles, CALCULATORS))

    # 8. Copy pins/*.png -> dist/pins/ and build RSS 2.0 feeds
    copied_pins = copy_pins_to_dist()
    rss_counts = build_rss_feeds(site_url)

    summary = {
        "articles": len(articles),
        "calculators": len(CALCULATORS),
        "sitemap_urls": len(sitemap_entries),
        "pins_copied": copied_pins,
        "rss_counts": rss_counts,
        "indexnow_keys": indexnow_keys,
        "og_images": og_stats,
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
    rss_str = ", ".join(f"{k}.xml={v}" for k, v in result["rss_counts"].items())
    print(
        f"Built DeskCheatSheet successfully -> {result['dist_dir']}\n"
        f"  Articles:    {result['articles']}\n"
        f"  Calculators: {result['calculators']}\n"
        f"  Sitemap URLs:{result['sitemap_urls']}\n"
        f"  Pins copied: {result['pins_copied']}\n"
        f"  RSS feeds:   {rss_str}\n"
        f"  Site URL:    {result['site_url']}"
    )


if __name__ == "__main__":
    main()
