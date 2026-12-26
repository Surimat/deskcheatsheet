#!/usr/bin/env python3
"""
DeskCheatSheet Cloud Daily Autopilot (GitHub Actions + Gemini API + Playwright QA + Pinterest RSS)

Daily autonomous workflow:
1. Auto-refill queues: if `tools_queue.json` or `topics_queue.json` has fewer than 5
   unused entries (or 0 in any category), automatically requests 15 brand-new unique
   non-overlapping ideas from Gemini API and appends them.
2. Round-robin daily publishing (1 new interactive tool + 2 new cheat-sheet articles):
   - Rotates tool category across (`excel`, `windows-11`, `ai-prompts`) using
     `next_tool_category_index` in `tools_queue.json`.
   - Generates 1 standalone client-side interactive tool for the active tool category
     using 2-pass Gemini generation (Pass 1: HTML/JS/prose draft; Pass 2: strict JS/UI
     code review verifying matching IDs, NaN/empty guards, zero inline handlers, and
     mobile responsiveness).
   - Stages modular files under `tools/<slug>/{top.html, bottom.html, script.js}` +
     `tools_registry.json`, builds `dist/`, and runs real headless Chromium QA via
     `qa_tool.py` at 1280x900 and 390x844.
   - Self-healing loop: on static or Playwright QA failure, feeds exact error output
     back to Gemini API for up to 2 retries. If still failing, rolls back & deletes all
     draft files cleanly so the live site is never broken.
   - Generates 2 cheat-sheet articles (2-pass Gemini + auto-validator with up to 2
     retries) for the remaining 2 categories from `topics_queue.json`.
3. Pinterest & RSS release (1 item per feed: `excel.xml`, `windows.xml`, `ai.xml`):
   - Newly QA-verified tools publish on the very same day with a 1000x1500 px PNG card
     badged `FREE ONLINE TOOL` via `render_pin.py`.
   - Other unpublished interactive tools retain top priority ahead of regular articles.
4. Rebuilds the complete static site, `dist/pins/*.png`, `dist/sitemap.xml`, and all
   3 RSS 2.0 feeds via `build.py`.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import random
import re
import shutil
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import build
import qa_tool
import render_pin

try:
    import yaml  # type: ignore
except ImportError:  # pragma: no cover - fallback validator still runs
    yaml = None

BASE_DIR = Path(__file__).resolve().parent
CONTENT_DIR = BASE_DIR / "content"
TOOLS_DIR = BASE_DIR / "tools"
PUBLISHED_PATH = BASE_DIR / "published_pins.json"
TOPICS_QUEUE_PATH = BASE_DIR / "topics_queue.json"
TOOLS_QUEUE_PATH = BASE_DIR / "tools_queue.json"
TOOLS_REGISTRY_PATH = BASE_DIR / "tools_registry.json"
DAILY_REPORT_PATH = BASE_DIR / "daily_report.json"

MIN_ARTICLE_WORDS = 600
MAX_VALIDATION_RETRIES = 2  # 1 initial attempt + up to 2 retries = 3 total attempts
MAX_TOOL_RETRIES = 2        # 1 initial attempt + up to 2 self-healing retries = 3 total attempts
QUEUE_LOW_WATERMARK = 20
QUEUE_REFILL_BATCH = 24
ARTICLES_PER_RUN = 4
GEMINI_CALL_PAUSE_SEC = 1.8
GEMINI_RATE_LIMIT_RETRIES = 2
GEMINI_REQUEST_TIMEOUT_SEC = 90.0
GEMINI_HARD_WALL_TIMEOUT_SEC = 105.0
GEMINI_THINKING_LEVEL = os.environ.get("GEMINI_THINKING_LEVEL", "low").strip().lower()
MAX_GENERATION_BUDGET_SEC = 35 * 60  # Stop starting new articles cleanly well before 55m job timeout

DEFAULT_MODELS: Tuple[str, ...] = (
    "gemini-3.5-flash-lite",
    "gemini-helium",
    "gemini-3.1-flash-lite",
)

TOOL_MODELS: Tuple[str, ...] = (
    "gemini-helium",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
)

QUEUE_CATEGORIES: Tuple[str, ...] = (
    "excel",
    "google-sheets",
    "windows-11",
    "sql-regex",
    "dev-tools",
    "ai-prompts",
)

FEED_CONFIG: Dict[str, Dict[str, str]] = {
    "excel": {
        "content_category": "excel",
        "board": "Excel Cheat Sheets",
        "hashtags": "#Excel #ExcelFormulas #ExcelTips #SpreadsheetCheatSheet #OfficeProductivity",
    },
    "sheets": {
        "content_category": "google-sheets",
        "board": "Google Sheets Formulas",
        "hashtags": "#GoogleSheets #Spreadsheets #GoogleWorkspace #QueryFormula #Productivity",
    },
    "windows": {
        "content_category": "windows-11",
        "board": "Windows 11 Fixes",
        "hashtags": "#Windows11 #Windows11Tips #TechSupport #PCFix #WindowsTroubleshooting",
    },
    "sql": {
        "content_category": "sql-regex",
        "board": "SQL & Regex Cheat Sheets",
        "hashtags": "#SQL #Regex #DataAnalytics #PostgreSQL #DeveloperCheatSheet",
    },
    "devtools": {
        "content_category": "dev-tools",
        "board": "VS Code & Terminal Tips",
        "hashtags": "#VSCode #Terminal #Git #PowerShell #LinuxCLI #DevTools",
    },
    "ai": {
        "content_category": "ai-prompts",
        "board": "AI Prompts",
        "hashtags": "#AIPrompts #WorkProductivity #ChatGPTPrompts #GeminiPrompts #AIWorkflow",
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
            "description": "Lowercase hyphenated URL slug matching the requested topic slug.",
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
                "Minimum 700 words, zero fluff. Must contain: a tight 2-sentence intro, at least one Markdown "
                "quick-reference table, numbered step-by-step instructions with copy-ready fenced code blocks, "
                "a '> **Pro Tip:**' callout, and '## Frequently Asked Questions' with 4 '### Question?' items."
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

TOOL_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "title": {
            "type": "string",
            "description": "Clear, search-friendly English tool title (42-72 characters).",
        },
        "slug": {
            "type": "string",
            "description": "Lowercase hyphenated URL slug matching the requested tool slug.",
        },
        "description": {
            "type": "string",
            "description": "Concise 130-160 character SEO meta description.",
        },
        "keywords": {
            "type": "array",
            "items": {"type": "string"},
            "description": "5 to 8 relevant English search keywords.",
        },
        "pin_title": {
            "type": "string",
            "description": "Punchy Pinterest headline for the tool (35-65 characters).",
        },
        "pin_subtitle": {
            "type": "string",
            "description": "Short subtitle for the Pinterest card (45-85 characters).",
        },
        "pin_bullets": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Exactly 3 crisp feature bullets (40-76 characters each) for a 1000x1500 Pinterest card.",
        },
        "top_html": {
            "type": "string",
            "description": (
                "Complete interactive tool UI wrapped in <section class=\"calc-card\" id=\"tool-root\" aria-label=\"...\">. "
                "MUST use DeskCheatSheet CSS classes (.preset-row, .preset-btn, .calc-grid, .field, .tool-textarea, "
                ".results-grid, .result-tile, .result-tile--highlight, .tool-output-panel, .tool-output-header, "
                ".tool-code-box, .tool-btn, .tool-alert, .tool-table-wrap, .tool-table). "
                "NO <script> tags, NO inline onclick/onchange/oninput handlers, NO external libraries."
            ),
        },
        "bottom_html": {
            "type": "string",
            "description": (
                "SEO guide wrapped in <article class=\"prose-shell prose\"> containing: "
                "1) <h2>How to Use ...</h2> with numbered <ol> instructions, "
                "2) <h2>... Examples ...</h2> with a <div class=\"table-wrap\"><table>...</table></div> (>=4 rows), "
                "3) <h2>Frequently Asked Questions</h2> with at least 3 <h3>Question?</h3><p>Answer</p> pairs. "
                "NO <script> tags and NO inline event handlers."
            ),
        },
        "script_js": {
            "type": "string",
            "description": (
                "Pure vanilla ES5/ES6 browser JavaScript inside an IIFE (function(){ 'use strict'; ... })(); "
                "binding all event listeners inside DOMContentLoaded. Must populate initial results on load, "
                "handle all presets and input edits reactively, guard all math/parsing against NaN/Infinity/empty "
                "inputs, implement safe clipboard copy with fallback, and have zero external dependencies or fetch calls."
            ),
        },
    },
    "required": [
        "title",
        "slug",
        "description",
        "keywords",
        "pin_title",
        "pin_subtitle",
        "pin_bullets",
        "top_html",
        "bottom_html",
        "script_js",
    ],
}

TOPICS_REFILL_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "topics": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "category": {
                        "type": "string",
                        "enum": [
                            "excel",
                            "google-sheets",
                            "windows-11",
                            "sql-regex",
                            "dev-tools",
                            "ai-prompts",
                        ],
                    },
                    "slug": {"type": "string"},
                    "title": {"type": "string"},
                    "search_query": {"type": "string"},
                    "required_items": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["category", "slug", "title", "search_query", "required_items"],
            },
        }
    },
    "required": ["topics"],
}

TOOLS_REFILL_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "tools": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "category": {
                        "type": "string",
                        "enum": [
                            "excel",
                            "google-sheets",
                            "windows-11",
                            "sql-regex",
                            "dev-tools",
                            "ai-prompts",
                        ],
                    },
                    "slug": {"type": "string"},
                    "title": {"type": "string"},
                    "search_query": {"type": "string"},
                    "spec": {
                        "type": "object",
                        "properties": {
                            "inputs": {"type": "array", "items": {"type": "string"}},
                            "presets": {"type": "array", "items": {"type": "string"}},
                            "calculation_logic": {"type": "string"},
                            "outputs": {"type": "array", "items": {"type": "string"}},
                        },
                        "required": ["inputs", "presets", "calculation_logic", "outputs"],
                    },
                },
                "required": ["category", "slug", "title", "search_query", "spec"],
            },
        }
    },
    "required": ["tools"],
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


def load_topics_queue() -> Dict[str, Any]:
    if not TOPICS_QUEUE_PATH.exists():
        return {"version": 1, "topics": []}
    data = json.loads(TOPICS_QUEUE_PATH.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("topics"), list):
        raise ValueError(f"Invalid topics queue structure in {TOPICS_QUEUE_PATH}")
    return data


def save_topics_queue(data: Dict[str, Any]) -> None:
    TOPICS_QUEUE_PATH.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def load_tools_queue() -> Dict[str, Any]:
    if not TOOLS_QUEUE_PATH.exists():
        return {"version": 1, "next_tool_category_index": 0, "tools": []}
    data = json.loads(TOOLS_QUEUE_PATH.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("tools"), list):
        raise ValueError(f"Invalid tools queue structure in {TOOLS_QUEUE_PATH}")
    data.setdefault("next_tool_category_index", 0)
    return data


def save_tools_queue(data: Dict[str, Any]) -> None:
    TOOLS_QUEUE_PATH.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def load_tools_registry_raw() -> Dict[str, Any]:
    if not TOOLS_REGISTRY_PATH.exists():
        return {"version": 1, "tools": []}
    data = json.loads(TOOLS_REGISTRY_PATH.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("tools"), list):
        raise ValueError(f"Invalid tools registry structure in {TOOLS_REGISTRY_PATH}")
    return data


def save_tools_registry_raw(data: Dict[str, Any]) -> None:
    TOOLS_REGISTRY_PATH.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def save_daily_report(report: Dict[str, Any]) -> None:
    DAILY_REPORT_PATH.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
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


def get_existing_tools() -> Tuple[Set[str], List[str]]:
    tools = build.load_tools_registry()
    slugs = {str(t["slug"]) for t in tools}
    titles = [str(t["title"]) for t in tools]
    return slugs, titles


def select_next_queue_topic(
    queue_data: Dict[str, Any],
    category: str,
    existing_slugs: Set[str],
) -> Optional[Dict[str, Any]]:
    """Return the first unused topic in topics_queue.json for `category` not already in content/."""
    for topic in queue_data.get("topics", []):
        if str(topic.get("category") or "").strip().lower() != category:
            continue
        if topic.get("used"):
            continue
        target_slug = build.slugify(str(topic.get("slug") or topic.get("title") or ""))
        if target_slug in existing_slugs:
            continue
        return topic
    return None


def select_next_queue_tool(
    tools_queue: Dict[str, Any],
    category: str,
    existing_tool_slugs: Set[str],
) -> Optional[Dict[str, Any]]:
    """Return the first unused tool idea in tools_queue.json for `category` not already registered."""
    for item in tools_queue.get("tools", []):
        if str(item.get("category") or "").strip().lower() != category:
            continue
        if item.get("used"):
            continue
        target_slug = build.slugify(str(item.get("slug") or item.get("title") or ""))
        if target_slug in existing_tool_slugs:
            continue
        return item
    return None


_LAST_GEMINI_CALL_AT = 0.0


def _is_rate_limit_error(exc: Exception) -> bool:
    """Retry on the SAME model only for transient 429/503; timeouts fail over immediately to next model."""
    msg = f"{type(exc).__name__}: {exc}".lower()
    if "timeout" in msg or "timed out" in msg:
        return False
    markers = (
        "429",
        "resource_exhausted",
        "rate limit",
        "too many requests",
        "quota",
        "503",
        "unavailable",
        "overloaded",
        "temporarily",
    )
    return any(m in msg for m in markers)


def _invoke_interaction_with_hard_timeout(
    client: Any,
    req_kwargs: Dict[str, Any],
    hard_timeout_sec: float,
) -> Any:
    """Execute client.interactions.create in a daemon thread with an unbypassable wall-clock limit."""
    box: Dict[str, Any] = {}

    def _worker() -> None:
        try:
            box["result"] = client.interactions.create(**req_kwargs)
        except Exception as exc:
            box["error"] = exc

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    t.join(timeout=hard_timeout_sec)
    if t.is_alive():
        raise TimeoutError(
            f"Hard wall-clock timeout ({hard_timeout_sec:.0f}s) exceeded on {req_kwargs.get('model')}."
        )
    if "error" in box:
        raise box["error"]
    return box.get("result")


def _call_gemini_json(
    client: Any,
    models_to_try: Tuple[str, ...],
    system_instruction: str,
    prompt: str,
    schema: Dict[str, Any],
    label: str,
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Call Gemini Interactions API with structured JSON output, hard timeout, 429 backoff, and fast model failover."""
    global _LAST_GEMINI_CALL_AT

    api_key = (os.environ.get("GEMINI_API_KEY") or "").strip()
    active_client = client

    for model_name in models_to_try:
        for retry_idx in range(1 + GEMINI_RATE_LIMIT_RETRIES):
            elapsed = time.monotonic() - _LAST_GEMINI_CALL_AT
            if _LAST_GEMINI_CALL_AT > 0 and elapsed < GEMINI_CALL_PAUSE_SEC:
                time.sleep(GEMINI_CALL_PAUSE_SEC - elapsed)
            _LAST_GEMINI_CALL_AT = time.monotonic()
            t0 = time.monotonic()
            try:
                req_kwargs: Dict[str, Any] = {
                    "model": model_name,
                    "system_instruction": system_instruction,
                    "input": prompt,
                    "response_format": {
                        "type": "text",
                        "mime_type": "application/json",
                        "schema": schema,
                    },
                    "store": False,
                    "timeout": GEMINI_REQUEST_TIMEOUT_SEC,
                }
                if GEMINI_THINKING_LEVEL and "flash-lite" not in model_name:
                    req_kwargs["generation_config"] = {"thinking_level": GEMINI_THINKING_LEVEL}
                interaction = _invoke_interaction_with_hard_timeout(
                    active_client, req_kwargs, GEMINI_HARD_WALL_TIMEOUT_SEC
                )
                raw_text = interaction.output_text if interaction else ""
                if not raw_text:
                    raise RuntimeError("Empty output_text from Gemini API.")
                parsed = json.loads(raw_text)
                if not isinstance(parsed, dict):
                    raise RuntimeError("Gemini JSON output was not an object.")
                print(f"[Gemini] Completed {label} via {model_name} in {time.monotonic() - t0:.1f}s.")
                return parsed, model_name
            except Exception as exc:
                print(
                    f"[Gemini] Warning during {label} on {model_name} "
                    f"(try {retry_idx + 1}/{1 + GEMINI_RATE_LIMIT_RETRIES}, {time.monotonic() - t0:.1f}s): "
                    f"{type(exc).__name__}: {exc}"
                )
                if isinstance(exc, TimeoutError) or "timeout" in f"{type(exc).__name__} {exc}".lower():
                    # Recreate client cleanly so a wedged HTTP/2 connection is never reused, and fail over immediately
                    if api_key:
                        try:
                            from google import genai
                            active_client = genai.Client(api_key=api_key)
                        except Exception:
                            pass
                    print(f"[Gemini] Timeout on {model_name} — failing over immediately to next model.")
                    break
                if _is_rate_limit_error(exc) and retry_idx < GEMINI_RATE_LIMIT_RETRIES:
                    backoff = (8 * (2 ** retry_idx)) + random.uniform(1.0, 3.0)
                    print(f"[Gemini] Rate limit / transient error — backing off {backoff:.1f}s before retry...")
                    time.sleep(backoff)
                    continue
                break
    return None, None


def _count_unused_by_category(items: List[Dict[str, Any]], existing_slugs: Set[str]) -> Tuple[int, Dict[str, int]]:
    counts = {cat: 0 for cat in QUEUE_CATEGORIES}
    total = 0
    for it in items:
        if it.get("used"):
            continue
        cat = str(it.get("category") or "").strip().lower()
        slug = build.slugify(str(it.get("slug") or it.get("title") or ""))
        if cat in counts and slug not in existing_slugs:
            counts[cat] += 1
            total += 1
    return total, counts


def maybe_refill_topics_queue(
    client: Any,
    models_to_try: Tuple[str, ...],
    topics_queue: Dict[str, Any],
    all_existing_slugs: Set[str],
    all_existing_titles: List[str],
) -> int:
    """Auto-refill topics_queue.json with up to 15 unique topics when unused < 5 or any category hits 0."""
    items = topics_queue.get("topics", [])
    total_unused, per_cat = _count_unused_by_category(items, all_existing_slugs)
    if total_unused >= QUEUE_LOW_WATERMARK and all(per_cat[c] > 0 for c in QUEUE_CATEGORIES):
        return 0

    print(
        f"[QueueRefill] topics_queue.json low (unused={total_unused}, per_cat={per_cat}) — "
        f"generating {QUEUE_REFILL_BATCH} new unique article topics via Gemini..."
    )
    known_slugs = set(all_existing_slugs) | {
        build.slugify(str(t.get("slug") or "")) for t in items
    }
    known_titles = list(all_existing_titles) + [str(t.get("title") or "") for t in items]
    avoid_block = "\n".join(f"- {t}" for t in known_titles[-120:] if t)

    prompt = (
        f"Generate exactly {QUEUE_REFILL_BATCH} brand-new, narrow, high-search-demand English cheat-sheet "
        "article topics for DeskCheatSheet: 4 for 'excel', 4 for 'google-sheets', 4 for 'windows-11', "
        "4 for 'sql-regex', 4 for 'dev-tools', and 4 for 'ai-prompts'.\n\n"
        "You MUST avoid any slug or semantic overlap with existing pages/topics below:\n"
        f"{avoid_block}\n\n"
        "For each topic provide:\n"
        "- category: 'excel' | 'google-sheets' | 'windows-11' | 'sql-regex' | 'dev-tools' | 'ai-prompts'\n"
        "- slug: unique lowercase hyphenated URL slug\n"
        "- title: crisp English title (50-72 chars)\n"
        "- search_query: exact practical Google/Bing search query\n"
        "- required_items: 4 to 6 exact mandatory formulas, error codes, SQL/regex tokens, CLI commands, or prompt placeholders."
    )
    system = (
        "You are the SEO strategist for DeskCheatSheet. Propose ultra-specific, evergreen, non-overlapping "
        "technical desk cheat-sheet topics with high practical utility."
    )
    res, model_used = _call_gemini_json(
        client, models_to_try, system, prompt, TOPICS_REFILL_SCHEMA, "topics_queue refill"
    )
    if not res or not isinstance(res.get("topics"), list):
        print("[QueueRefill] Warning: failed to refill topics_queue.json; continuing with remaining entries.")
        return 0

    added = 0
    existing_norm_titles = {re.sub(r"[^a-z0-9]+", " ", t.lower()).strip() for t in known_titles}
    prefix_map = {
        "excel": "excel",
        "google-sheets": "sheets",
        "windows-11": "win11",
        "sql-regex": "sql",
        "dev-tools": "dev",
        "ai-prompts": "ai",
    }
    cat_seq = {
        cat: sum(1 for t in items if str(t.get("category") or "").lower() == cat)
        for cat in QUEUE_CATEGORIES
    }

    for cand in res["topics"]:
        cat = str(cand.get("category") or "").strip().lower()
        if cat not in QUEUE_CATEGORIES:
            continue
        slug = build.slugify(str(cand.get("slug") or cand.get("title") or ""))
        title = str(cand.get("title") or "").strip()
        norm_title = re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()
        req_items = [str(x).strip() for x in (cand.get("required_items") or []) if str(x).strip()]
        query = str(cand.get("search_query") or "").strip()
        if not slug or not title or not query or len(req_items) < 3:
            continue
        if slug in known_slugs or norm_title in existing_norm_titles:
            continue
        cat_seq[cat] += 1
        items.append(
            {
                "id": f"{prefix_map[cat]}-{cat_seq[cat]:02d}",
                "category": cat,
                "slug": slug,
                "title": title,
                "search_query": query,
                "required_items": req_items[:6],
                "used": False,
                "used_at": None,
                "generated_slug": None,
            }
        )
        known_slugs.add(slug)
        existing_norm_titles.add(norm_title)
        added += 1

    if added > 0:
        topics_queue["topics"] = items
        save_topics_queue(topics_queue)
        print(f"[QueueRefill] Added {added} new topics to topics_queue.json via {model_used}.")
    return added


def maybe_refill_tools_queue(
    client: Any,
    models_to_try: Tuple[str, ...],
    tools_queue: Dict[str, Any],
    all_existing_slugs: Set[str],
    all_existing_titles: List[str],
) -> int:
    """Auto-refill tools_queue.json with up to 15 unique client-side JS tool ideas when unused < 5 or any category hits 0."""
    items = tools_queue.get("tools", [])
    total_unused, per_cat = _count_unused_by_category(items, all_existing_slugs)
    if total_unused >= QUEUE_LOW_WATERMARK and all(per_cat[c] > 0 for c in QUEUE_CATEGORIES):
        return 0

    print(
        f"[QueueRefill] tools_queue.json low (unused={total_unused}, per_cat={per_cat}) — "
        f"generating {QUEUE_REFILL_BATCH} new unique client-side tool specs via Gemini..."
    )
    known_slugs = set(all_existing_slugs) | {
        build.slugify(str(t.get("slug") or "")) for t in items
    }
    known_titles = list(all_existing_titles) + [str(t.get("title") or "") for t in items]
    avoid_block = "\n".join(f"- {t}" for t in known_titles[-120:] if t)

    prompt = (
        f"Generate exactly {QUEUE_REFILL_BATCH} brand-new, narrow, practical 100% client-side vanilla JS "
        "interactive desk tool / calculator ideas for DeskCheatSheet (ZERO backend APIs, ZERO external libraries): "
        "4 for 'excel', 4 for 'google-sheets', 4 for 'windows-11', 4 for 'sql-regex', 4 for 'dev-tools', "
        "and 4 for 'ai-prompts'.\n\n"
        "You MUST avoid any slug or semantic overlap with existing tools/articles below:\n"
        f"{avoid_block}\n\n"
        "Good examples: Excel/Google Sheets formula converters/builders, SQL formatters & JOIN builders, "
        "Regex testers, Cron/chmod/Git/PowerShell command builders, Windows hardware/network calculators, "
        "CSV/JSON utilities, and AI prompt/token calculators.\n"
        "Each entry must include category, unique slug, crisp title, exact search_query, and a detailed spec "
        "(inputs, presets, calculation_logic, outputs)."
    )
    system = (
        "You are the lead product architect for DeskCheatSheet. Design narrow, genuinely useful, pure client-side "
        "browser tools that run instantly in vanilla JS with zero backend."
    )
    res, model_used = _call_gemini_json(
        client, models_to_try, system, prompt, TOOLS_REFILL_SCHEMA, "tools_queue refill"
    )
    if not res or not isinstance(res.get("tools"), list):
        print("[QueueRefill] Warning: failed to refill tools_queue.json; continuing with remaining entries.")
        return 0

    added = 0
    existing_norm_titles = {re.sub(r"[^a-z0-9]+", " ", t.lower()).strip() for t in known_titles}
    prefix_map = {
        "excel": "tool-excel",
        "google-sheets": "tool-sheets",
        "windows-11": "tool-win11",
        "sql-regex": "tool-sql",
        "dev-tools": "tool-dev",
        "ai-prompts": "tool-ai",
    }
    cat_seq = {
        cat: sum(1 for t in items if str(t.get("category") or "").lower() == cat)
        for cat in QUEUE_CATEGORIES
    }

    for cand in res["tools"]:
        cat = str(cand.get("category") or "").strip().lower()
        if cat not in QUEUE_CATEGORIES:
            continue
        slug = build.slugify(str(cand.get("slug") or cand.get("title") or ""))
        title = str(cand.get("title") or "").strip()
        norm_title = re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()
        query = str(cand.get("search_query") or "").strip()
        spec = cand.get("spec")
        if not slug or not title or not query or not isinstance(spec, dict):
            continue
        if not spec.get("inputs") or not spec.get("presets") or not str(spec.get("calculation_logic") or "").strip():
            continue
        if slug in known_slugs or norm_title in existing_norm_titles:
            continue
        cat_seq[cat] += 1
        items.append(
            {
                "id": f"{prefix_map[cat]}-{cat_seq[cat]:02d}",
                "slug": slug,
                "title": title,
                "category": cat,
                "search_query": query,
                "spec": {
                    "inputs": [str(x) for x in spec.get("inputs", [])[:6]],
                    "presets": [str(x) for x in spec.get("presets", [])[:5]],
                    "calculation_logic": str(spec.get("calculation_logic") or "").strip(),
                    "outputs": [str(x) for x in spec.get("outputs", [])[:5]],
                },
                "used": False,
                "used_at": None,
                "generated_slug": None,
            }
        )
        known_slugs.add(slug)
        existing_norm_titles.add(norm_title)
        added += 1

    if added > 0:
        tools_queue["tools"] = items
        save_tools_queue(tools_queue)
        print(f"[QueueRefill] Added {added} new tool specs to tools_queue.json via {model_used}.")
    return added


# =============================================================================
# Article Generation & Validation (2-Pass Gemini + Auto-Validator)
# =============================================================================


def _yaml_quote(val: str) -> str:
    cleaned = str(val).replace("\r\n", " ").replace("\n", " ").strip()
    escaped = cleaned.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def render_article_markdown(category: str, article: Dict[str, Any]) -> Tuple[str, str]:
    """Render full Markdown file (YAML frontmatter + body) and return (slug, full_markdown)."""
    slug = build.slugify(str(article["slug"]))
    today = datetime.date.today().isoformat()

    lines = [
        "---",
        f"title: {_yaml_quote(str(article['title']))}",
        f"slug: {_yaml_quote(slug)}",
        f"category: {_yaml_quote(category)}",
        f"description: {_yaml_quote(str(article['description']))}",
        f"date: {_yaml_quote(today)}",
        f"reading_time: {_yaml_quote(str(article.get('reading_time') or '6 min read'))}",
        'source: "gemini"',
        "keywords:",
    ]
    for kw in article.get("keywords") or []:
        lines.append(f"  - {_yaml_quote(str(kw))}")
    lines.append("pin_highlights:")
    for hl in (article.get("pin_highlights") or [])[:5]:
        lines.append(f"  - {_yaml_quote(str(hl))}")
    lines.append("---")

    body = str(article["markdown_body"]).strip()
    body = re.sub(r"^---\s*\n.*?\n---\s*\n+", "", body, flags=re.DOTALL)
    body = re.sub(r"^#\s+.+\n+", "", body)
    full_markdown = "\n".join(lines) + "\n\n" + body.strip() + "\n"
    return slug, full_markdown


def save_generated_markdown(category: str, slug: str, full_markdown: str) -> Path:
    target_dir = CONTENT_DIR / category
    target_dir.mkdir(parents=True, exist_ok=True)
    md_path = target_dir / f"{slug}.md"
    md_path.write_text(full_markdown, encoding="utf-8")
    return md_path


def _has_markdown_table(body: str) -> bool:
    lines = body.replace("\r\n", "\n").split("\n")
    in_fence = False
    for i in range(len(lines) - 2):
        stripped = lines[i].strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if "|" in stripped and build._is_table_sep(lines[i + 1]):
            data_rows = 0
            j = i + 2
            while j < len(lines) and lines[j].strip() and "|" in lines[j]:
                data_rows += 1
                j += 1
            if data_rows >= 2:
                return True
    return False


def _check_fenced_code_blocks(body: str) -> Tuple[int, bool]:
    lines = body.replace("\r\n", "\n").split("\n")
    in_fence = False
    current_lines: List[str] = []
    non_empty_blocks = 0
    for line in lines:
        if line.strip().startswith("```"):
            if not in_fence:
                in_fence = True
                current_lines = []
            else:
                in_fence = False
                if any(cl.strip() for cl in current_lines):
                    non_empty_blocks += 1
        elif in_fence:
            current_lines.append(line)
    return non_empty_blocks, (not in_fence)


def _validate_yaml_frontmatter(full_markdown: str) -> List[str]:
    errors: List[str] = []
    normalized = full_markdown.replace("\r\n", "\n")
    if not normalized.startswith("---\n"):
        return ["YAML frontmatter missing opening '---' delimiter."]

    parts = normalized.split("\n---\n", 1)
    if len(parts) != 2:
        return ["YAML frontmatter missing closing '---' delimiter."]

    raw_yaml = parts[0][4:]
    if not raw_yaml.strip():
        return ["YAML frontmatter is empty."]

    parsed_yaml: Optional[Dict[str, Any]] = None
    if yaml is not None:
        try:
            loaded = yaml.safe_load(raw_yaml)
            if not isinstance(loaded, dict):
                errors.append("YAML frontmatter did not parse to a mapping/dict.")
            else:
                parsed_yaml = loaded
        except Exception as exc:
            errors.append(f"Invalid YAML syntax: {exc}")

    for lineno, line in enumerate(raw_yaml.split("\n"), start=1):
        if "\t" in line:
            errors.append(f"YAML line {lineno} contains tab indentation.")
        if not line.strip() or line.strip().startswith("#"):
            continue
        if re.match(r"^\s*-\s+", line):
            continue
        if ":" not in line:
            errors.append(f"YAML line {lineno} is missing ':' key-value separator.")

    meta, _ = build.parse_frontmatter(normalized)
    effective_meta = parsed_yaml if parsed_yaml is not None else meta
    if not meta:
        errors.append("build.parse_frontmatter failed to parse YAML frontmatter.")

    for req_key in ("title", "slug", "category", "description", "date", "reading_time"):
        val = effective_meta.get(req_key)
        if not isinstance(val, str) or not val.strip():
            errors.append(f"YAML frontmatter missing non-empty '{req_key}'.")

    keywords = effective_meta.get("keywords")
    if not isinstance(keywords, list) or len(keywords) < 3:
        errors.append("YAML frontmatter must include at least 3 'keywords'.")

    highlights = effective_meta.get("pin_highlights")
    if not isinstance(highlights, list) or len(highlights) < 3:
        errors.append("YAML frontmatter must include at least 3 'pin_highlights'.")

    return errors


def validate_generated_article(
    category: str,
    article: Dict[str, Any],
    topic: Dict[str, Any],
    existing_slugs: Set[str],
) -> Tuple[bool, List[str], str, str]:
    errors: List[str] = []
    slug, full_markdown = render_article_markdown(category, article)

    if not slug:
        errors.append("Generated slug is empty.")
    elif slug in existing_slugs:
        errors.append(f"Slug '{slug}' already exists in content/.")

    errors.extend(_validate_yaml_frontmatter(full_markdown))

    _, body = build.parse_frontmatter(full_markdown)
    word_count = len(re.findall(r"\b\w+\b", body))
    if word_count < MIN_ARTICLE_WORDS:
        errors.append(
            f"Article body has only {word_count} words (minimum required: {MIN_ARTICLE_WORDS})."
        )

    if not _has_markdown_table(body):
        errors.append("Article is missing a valid Markdown table (header + separator + >=2 data rows).")

    code_blocks, fences_balanced = _check_fenced_code_blocks(body)
    if not fences_balanced:
        errors.append("Article has unclosed/unbalanced fenced code block (```).")
    if code_blocks < 1:
        errors.append("Article is missing a non-empty fenced code block (```...```).")

    _, toc, faqs = build.markdown_to_html(body)
    if len(toc) < 2:
        errors.append("Article needs at least 2 level-2 (##) sections.")
    if len(faqs) < 3:
        errors.append(
            f"Article has only {len(faqs)} parsed FAQ Q&A items under '## Frequently Asked Questions' (minimum 3)."
        )

    required_items = topic.get("required_items") or []
    body_lower = body.lower()
    missing_items = [
        str(item) for item in required_items if str(item).strip().lower() not in body_lower
    ]
    if missing_items:
        errors.append(
            "Missing mandatory formulas/commands from topics_queue.json: "
            + ", ".join(missing_items)
        )

    return (len(errors) == 0), errors, slug, full_markdown


def _build_article_pass1_prompt(
    category: str,
    topic: Dict[str, Any],
    previous_errors: Optional[List[str]] = None,
) -> str:
    required_lines = "\n".join(f"- {item}" for item in (topic.get("required_items") or []))
    retry_block = ""
    if previous_errors:
        err_list = "\n".join(f"- {err}" for err in previous_errors)
        retry_block = (
            "\n\nIMPORTANT — PREVIOUS DRAFT FAILED AUTOMATED VALIDATION. FIX EVERY ISSUE BELOW:\n"
            f"{err_list}\n"
        )

    return (
        f"Write ONE focused, publication-ready DeskCheatSheet article in category '{category}'.\n\n"
        f"Target Topic Title: {topic['title']}\n"
        f"Required URL Slug (use exact slug): {topic['slug']}\n"
        f"Exact Target Search Query: {topic['search_query']}\n\n"
        f"Mandatory formulas, commands, or prompt elements that MUST appear verbatim in the Markdown body:\n"
        f"{required_lines}\n\n"
        "Strict Writing Rules (NO FLUFF):\n"
        "- Start with a tight 2-sentence direct intro (no generic filler like 'In today's fast-paced world').\n"
        "- Target 850 to 1,250 words of dense, copy-ready practical reference (strict minimum: 650 words).\n"
        "- Include at least ONE detailed Markdown quick-reference table with aligned columns and real examples.\n"
        "- Include numbered step-by-step instructions with copy-ready fenced code blocks (specify language: excel, sql, regex, bash, powershell, cmd, json, or text).\n"
        "- Include a Troubleshooting / Common Mistakes table.\n"
        "- Include a '> **Pro Tip:**' blockquote with a genuinely useful power-user tip.\n"
        "- End with '## Frequently Asked Questions' containing exactly 4 realistic '### Question?' items with direct answers.\n"
        "- Provide 4-6 relevant English keywords and exactly 3 punchy `pin_highlights` (40-78 characters each).\n"
        "- Do NOT include YAML frontmatter or an H1 (#) heading inside `markdown_body`."
        f"{retry_block}"
    )


def _build_article_pass2_prompt(
    category: str,
    topic: Dict[str, Any],
    draft: Dict[str, Any],
) -> str:
    required_lines = "\n".join(f"- {item}" for item in (topic.get("required_items") or []))
    draft_json = json.dumps(draft, indent=2, ensure_ascii=False)
    return (
        f"Perform a strict technical QA audit and rewrite/fix any flaws in this '{category}' DeskCheatSheet draft.\n\n"
        f"Target Topic: {topic['title']}\n"
        f"Required Slug (must remain exact): {topic['slug']}\n"
        f"Target Search Query: {topic['search_query']}\n"
        f"Mandatory Items That MUST Appear Verbatim:\n{required_lines}\n\n"
        "Verification Checklist:\n"
        "1. FORMULAS & COMMANDS ACCURACY (Excel anchors/blank-safety, Windows 11 PowerShell vs CMD, AI prompt constraints).\n"
        "2. STRUCTURE: all mandatory items present verbatim, valid Markdown table, balanced non-empty fenced code blocks, "
        "4 realistic FAQ items under '## Frequently Asked Questions', >= 700 words, zero fluff, exact slug, 3 pin_highlights.\n\n"
        f"Draft JSON to audit and polish:\n{draft_json}"
    )


def _generate_articles_for_categories(
    client: Any,
    models_to_try: Tuple[str, ...],
    topics_queue: Dict[str, Any],
    categories: List[str],
    existing_slugs: Set[str],
    site_url: str,
    report: Dict[str, Any],
    deadline_mono: Optional[float] = None,
) -> List[Path]:
    created_paths: List[Path] = []
    pass1_system = (
        "You are the lead technical editor of DeskCheatSheet, an English-language desk reference site. "
        "Write concise, high-accuracy, zero-fluff, copy-ready cheat sheets with Markdown reference tables, "
        "numbered steps, fenced code/formula/prompt blocks, a Pro Tip callout, and a 4-question FAQ section."
    )
    pass2_system = (
        "You are a ruthless senior technical QA reviewer and fact-checker for DeskCheatSheet. "
        "Audit every Excel formula, Windows 11 PowerShell/CMD command, AI prompt constraint, Markdown table, "
        "fenced code block, and FAQ answer. Fix any inaccuracy, syntax error, missing mandatory item, or fluff, "
        "and return the verified publication-ready JSON."
    )
    max_attempts = 1 + MAX_VALIDATION_RETRIES

    for category in categories:
        if deadline_mono is not None and time.monotonic() >= deadline_mono:
            msg = f"Достигнут лимит времени генерации — статья ({category}) перенесена на следующий запуск."
            print(f"[Autopilot] Soft generation time budget reached — deferring '{category}' to next run.")
            report["warnings"].append(msg)
            report["articles"].append({"status": "skipped", "category": category, "reason": "лимит времени прогона"})
            continue
        topic = select_next_queue_topic(topics_queue, category, existing_slugs)
        if not topic:
            msg = f"В topics_queue.json закончились неиспользованные темы для категории '{category}'."
            print(f"[Queue] No unused topics remaining in topics_queue.json for '{category}' — skipping article.")
            report["warnings"].append(msg)
            report["articles"].append({"status": "skipped", "category": category, "reason": "очередь пуста"})
            continue

        target_slug = build.slugify(str(topic["slug"]))
        print(f"[Queue] Selected article ({category}) '{topic['id']}': {topic['title']} [{target_slug}]")

        previous_errors: Optional[List[str]] = None
        accepted_slug: Optional[str] = None
        accepted_markdown: Optional[str] = None
        accepted_title: str = str(topic["title"])
        used_attempts = 0

        for attempt in range(1, max_attempts + 1):
            used_attempts = attempt
            print(f"[Gemini] Article ({category}) Attempt {attempt}/{max_attempts} — Pass 1 (Draft)...")
            draft_data, p1_model = _call_gemini_json(
                client=client,
                models_to_try=models_to_try,
                system_instruction=pass1_system,
                prompt=_build_article_pass1_prompt(category, topic, previous_errors=previous_errors),
                schema=ARTICLE_SCHEMA,
                label=f"article {category} pass1 attempt {attempt}",
            )
            if not draft_data:
                print(f"[Gemini] Article Pass 1 failed for '{topic['id']}' across fallback models.")
                previous_errors = ["Gemini API не вернул ответ на Pass 1"]
                break

            draft_data["slug"] = target_slug
            print(f"[Gemini] Article ({category}) Pass 1 complete via {p1_model} — running Pass 2 (QA Review)...")

            reviewed_data, p2_model = _call_gemini_json(
                client=client,
                models_to_try=models_to_try,
                system_instruction=pass2_system,
                prompt=_build_article_pass2_prompt(category, topic, draft_data),
                schema=ARTICLE_SCHEMA,
                label=f"article {category} pass2 attempt {attempt}",
            )
            final_data = reviewed_data if reviewed_data else draft_data
            final_data["slug"] = target_slug
            if reviewed_data:
                print(f"[Gemini] Article ({category}) Pass 2 QA complete via {p2_model}.")

            is_valid, val_errors, slug, full_md = validate_generated_article(
                category=category,
                article=final_data,
                topic=topic,
                existing_slugs=existing_slugs,
            )
            if is_valid:
                accepted_slug = slug
                accepted_markdown = full_md
                accepted_title = str(final_data.get("title") or topic["title"])
                print(f"[Validator] PASS article ({category}) -> {slug} (attempt {attempt}/{max_attempts})")
                break

            previous_errors = val_errors
            print(
                f"[Validator] FAIL article ({category}) attempt {attempt}/{max_attempts}: "
                + " | ".join(val_errors)
            )

        if accepted_slug and accepted_markdown:
            md_path = save_generated_markdown(category, accepted_slug, accepted_markdown)
            created_paths.append(md_path)
            existing_slugs.add(accepted_slug)

            topic["used"] = True
            topic["used_at"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            topic["generated_slug"] = accepted_slug
            save_topics_queue(topics_queue)
            print(f"[Queue] Marked article topic '{topic['id']}' as used -> {md_path.name}")
            report["articles"].append(
                {
                    "status": "published",
                    "category": category,
                    "id": topic.get("id", ""),
                    "title": accepted_title,
                    "slug": accepted_slug,
                    "url": f"{site_url}/articles/{accepted_slug}/",
                    "attempts": used_attempts,
                }
            )
        else:
            fail_reason = "; ".join((previous_errors or ["не прошла автовалидацию"])[:2])
            print(
                f"[Gemini] Skipped article '{topic['id']}' ({category}) after validation retries; "
                "topic remains unused in topics_queue.json."
            )
            report["warnings"].append(f"Статья '{topic['title']}' ({category}) пропущена: {fail_reason}")
            report["articles"].append(
                {
                    "status": "failed",
                    "category": category,
                    "id": topic.get("id", ""),
                    "title": str(topic["title"]),
                    "slug": target_slug,
                    "attempts": used_attempts,
                    "reason": fail_reason,
                }
            )

    return created_paths


# =============================================================================
# Interactive Tool Generation (2-Pass Gemini + Static Pre-Check + Playwright QA)
# =============================================================================


def _strip_code_fences(raw: str) -> str:
    txt = str(raw or "").strip()
    m = re.match(r"^```[a-zA-Z0-9_-]*\s*\n(.*)\n```\s*$", txt, flags=re.DOTALL)
    return m.group(1).strip() if m else txt


def validate_generated_tool_static(tool_data: Dict[str, Any], target_slug: str) -> Tuple[bool, List[str]]:
    """Fast static pre-QA check before staging files and launching headless Chromium."""
    errors: List[str] = []
    top_html = _strip_code_fences(tool_data.get("top_html", ""))
    bottom_html = _strip_code_fences(tool_data.get("bottom_html", ""))
    script_js = _strip_code_fences(tool_data.get("script_js", ""))

    if not str(tool_data.get("title") or "").strip():
        errors.append("Missing tool title.")
    if not str(tool_data.get("description") or "").strip():
        errors.append("Missing tool description.")
    if len(tool_data.get("pin_bullets") or []) < 3:
        errors.append("Need exactly 3 pin_bullets.")

    if "calc-card" not in top_html:
        errors.append("top_html must wrap the tool UI inside <section class=\"calc-card\" ...>.")
    if "<script" in top_html.lower() or "<script" in bottom_html.lower():
        errors.append("HTML must NOT embed inline <script> tags; place all JS in script_js.")

    inline_rx = re.compile(r"\bon(?:click|change|input|submit|keyup|keydown|load)\s*=", flags=re.I)
    if inline_rx.search(top_html) or inline_rx.search(bottom_html):
        errors.append("Disallowed inline event handler (onclick/onchange/oninput/etc.) found in HTML.")

    if "preset-btn" not in top_html:
        errors.append("top_html must include at least 2 preset buttons using class=\"preset-btn\".")

    if "prose-shell" not in bottom_html:
        errors.append("bottom_html must be wrapped in <article class=\"prose-shell prose\">.")
    if "<table" not in bottom_html.lower():
        errors.append("bottom_html must contain an examples/reference <table> inside <div class=\"table-wrap\">.")

    faqs = build.extract_html_faqs(bottom_html)
    if len(faqs) < 3:
        errors.append(
            f"bottom_html has only {len(faqs)} FAQ items under <h2>Frequently Asked Questions</h2> (minimum 3)."
        )

    if len(script_js) < 200:
        errors.append("script_js is unexpectedly short (<200 chars).")
    if "DOMContentLoaded" not in script_js:
        errors.append("script_js must register initialization inside DOMContentLoaded.")
    if re.search(r"\bfetch\s*\(|XMLHttpRequest", script_js):
        errors.append("script_js must be 100% client-side with zero fetch()/XMLHttpRequest network calls.")

    # Verify every getElementById('...') referenced in script_js actually exists in top_html
    html_ids = set(re.findall(r'\bid\s*=\s*["\']([^"\']+)["\']', top_html))
    js_ids = set(re.findall(r'getElementById\(\s*["\']([^"\']+)["\']\s*\)', script_js))
    missing_ids = sorted(i for i in js_ids if i not in html_ids)
    if missing_ids:
        errors.append(
            "script_js references DOM IDs missing from top_html: " + ", ".join(missing_ids[:10])
        )

    return (len(errors) == 0), errors


def _build_tool_pass1_prompt(
    tool_spec: Dict[str, Any],
    previous_errors: Optional[List[str]] = None,
    previous_draft: Optional[Dict[str, Any]] = None,
) -> str:
    spec_json = json.dumps(tool_spec.get("spec") or {}, indent=2, ensure_ascii=False)
    retry_block = ""
    if previous_errors:
        err_lines = "\n".join(f"- {e}" for e in previous_errors)
        prev_snippet = ""
        if previous_draft:
            prev_snippet = (
                "\nPrevious failing top_html / script_js summary (fix the root cause completely):\n"
                + json.dumps(
                    {
                        "top_html": _strip_code_fences(previous_draft.get("top_html", ""))[:3500],
                        "script_js": _strip_code_fences(previous_draft.get("script_js", ""))[:4500],
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
        retry_block = (
            "\n\nCRITICAL — PREVIOUS ATTEMPT FAILED AUTOMATED PLAYWRIGHT BROWSER QA / VALIDATION. "
            "YOU MUST FIX EVERY ERROR BELOW:\n"
            f"{err_lines}\n{prev_snippet}"
        )

    return (
        f"Build ONE complete, 100% client-side interactive browser tool for DeskCheatSheet.\n\n"
        f"Category: {tool_spec['category']}\n"
        f"Exact Required Slug: {tool_spec['slug']}\n"
        f"Title: {tool_spec['title']}\n"
        f"Target Search Query: {tool_spec['search_query']}\n"
        f"Tool Specification:\n{spec_json}\n\n"
        "STRICT ARCHITECTURE & CSS RULES (DeskCheatSheet Design System):\n"
        "1. `top_html`: Wrap inside `<section class=\"calc-card\" id=\"tool-root\" aria-label=\"...\">`.\n"
        "   - Start with `<div class=\"preset-row\" role=\"group\" aria-label=\"Presets\">` containing 3 to 4 `<button type=\"button\" class=\"preset-btn\" data-preset=\"...\">` buttons (first one `class=\"preset-btn is-active\"`).\n"
        "   - Put inputs in `<div class=\"calc-grid\">` with `<div class=\"field\"><label for=\"...\">...</label><input/select/textarea id=\"...\"><small>...</small></div>` (use `class=\"tool-textarea\"` for textareas; use `.tool-check-grid` + `.tool-check-card` for checkbox groups).\n"
        "   - Display numeric KPI outputs in `<div class=\"results-grid\" data-tool-result aria-live=\"polite\">` with 4 `.result-tile` cards (use `.result-tile--highlight` for primary metrics).\n"
        "   - For copyable formulas/commands/prompts/text, use `<div class=\"tool-output-panel\"><div class=\"tool-output-header\"><span class=\"tool-output-label\">...</span><div class=\"tool-output-actions\"><button type=\"button\" class=\"tool-btn tool-btn--dark\" id=\"copy-btn\">Copy</button></div></div><pre class=\"tool-code-box\" id=\"output-box\" data-tool-result aria-live=\"polite\"></pre></div>`.\n"
        "   - Wrap ANY HTML table inside `<div class=\"tool-table-wrap\"><table class=\"tool-table\">...</table></div>`.\n"
        "   - ZERO inline event handlers (`onclick`, `oninput`, `onchange`, `onsubmit`). ZERO `<script>` tags. ZERO fixed pixel widths > 260px.\n"
        "2. `script_js`: Pure vanilla JavaScript inside `(function () { \"use strict\"; ... })();`.\n"
        "   - Bind ALL listeners inside `document.addEventListener(\"DOMContentLoaded\", init);` and call `update()` immediately on load so initial results are populated.\n"
        "   - Every `document.getElementById(...)` ID MUST match an exact `id=\"...\"` in `top_html`.\n"
        "   - Clicking EVERY `.preset-btn` MUST update input values AND recalculate so results visibly change!\n"
        "   - Guard ALL math & parsing against empty string `\"\"`, zero division, `NaN`, `Infinity`, and `undefined` — NEVER render `NaN`, `undefined`, or `Infinity` anywhere in the DOM even when inputs are cleared!\n"
        "   - Copy buttons must use `navigator.clipboard.writeText(...)` with `.catch(...)` fallback to hidden textarea + `document.execCommand('copy')` so headless Chromium never throws an uncaught rejection.\n"
        "   - Zero external libraries, zero `fetch()` calls.\n"
        "3. `bottom_html`: Wrap inside `<article class=\"prose-shell prose\">` with:\n"
        "   - `<h2>How to Use ...</h2>` with `<ol>` step-by-step instructions\n"
        "   - `<h2>... Reference &amp; Examples</h2>` with `<div class=\"table-wrap\"><table>...</table></div>` (>= 4 real rows)\n"
        "   - `<h2>Frequently Asked Questions</h2>` with 3 to 4 `<h3>Question?</h3><p>Direct answer.</p>` pairs.\n"
        "4. Provide 5-8 keywords, punchy `pin_title`, `pin_subtitle`, and exactly 3 `pin_bullets` (40-76 chars each)."
        f"{retry_block}"
    )


def _build_tool_pass2_review_prompt(tool_spec: Dict[str, Any], draft: Dict[str, Any]) -> str:
    draft_json = json.dumps(draft, indent=2, ensure_ascii=False)
    return (
        f"Act as a strict senior JS/UI code reviewer and QA engineer auditing this DeskCheatSheet interactive tool draft.\n\n"
        f"Target Slug (must stay exact): {tool_spec['slug']}\n"
        f"Target Spec: {json.dumps(tool_spec.get('spec') or {}, ensure_ascii=False)}\n\n"
        "AUDIT & FIX EVERY ITEM BELOW BEFORE RETURNING FINAL JSON:\n"
        "1. ID & SELECTOR INTEGRITY: Cross-check EVERY `getElementById(...)` and `querySelector(...)` in `script_js` against `top_html`. Fix any mismatch, typo, or missing element.\n"
        "2. ZERO INLINE HANDLERS / ZERO SCRIPT TAGS: Confirm ZERO `onclick=`, `onchange=`, `oninput=`, `onsubmit=`, and ZERO `<script>` tags in `top_html` or `bottom_html`.\n"
        "3. NaN / EMPTY / DIVISION-BY-ZERO PROTECTION: Trace what happens when any number input, text input, or textarea is emptied to `\"\"` or set to `0`. Ensure NO `NaN`, `undefined`, `Infinity`, or uncaught TypeError can ever appear.\n"
        "4. INTERACTIVITY CHECK: Confirm initial `update()` runs on `DOMContentLoaded`, clicking EVERY `.preset-btn` updates both inputs and visible output (`[data-tool-result]` / `.results-grid` / `.tool-code-box`), and clipboard copy has a `.catch()` fallback.\n"
        "5. MOBILE 390x844 RESPONSIVENESS: Ensure NO fixed widths wider than 260px, every `<table>` is inside `.table-wrap` or `.tool-table-wrap`, and `<pre>` outputs use `.tool-code-box` so `scrollWidth <= clientWidth` at 390px.\n"
        "6. SEO BOTTOM PROSE: Confirm `bottom_html` is wrapped in `<article class=\"prose-shell prose\">`, has numbered instructions, a `<div class=\"table-wrap\"><table>` with >=4 rows, and `<h2>Frequently Asked Questions</h2>` with >=3 `<h3>...</h3><p>...</p>` Q&A pairs.\n\n"
        f"Draft JSON to audit and polish:\n{draft_json}"
    )


def _stage_tool_files(category: str, slug: str, tool_data: Dict[str, Any], orig_registry: Dict[str, Any]) -> Path:
    """Write modular files under tools/<slug>/ and prepend entry to tools_registry.json."""
    tool_dir = TOOLS_DIR / slug
    tool_dir.mkdir(parents=True, exist_ok=True)
    (tool_dir / "top.html").write_text(_strip_code_fences(tool_data["top_html"]) + "\n", encoding="utf-8")
    (tool_dir / "bottom.html").write_text(_strip_code_fences(tool_data["bottom_html"]) + "\n", encoding="utf-8")
    (tool_dir / "script.js").write_text(_strip_code_fences(tool_data["script_js"]) + "\n", encoding="utf-8")

    short_domain = build.TOOL_CATEGORY_SHORT_LABEL.get(category, "Tools")
    rss_feed = build.CATEGORY_TO_RSS_FEED.get(category, "excel")
    today = datetime.date.today().isoformat()
    keywords_raw = tool_data.get("keywords") or []
    keywords_str = " ".join(str(k).strip() for k in keywords_raw if str(k).strip())

    entry = {
        "title": str(tool_data["title"]).strip(),
        "slug": slug,
        "url": f"/calculators/{slug}/",
        "category": "calculators",
        "category_label": f"Free Tool · {short_domain}",
        "topic_category": category,
        "rss_feed": rss_feed,
        "description": str(tool_data["description"]).strip(),
        "reading_time": "Interactive Tool",
        "keywords": keywords_str,
        "source_dir": f"tools/{slug}",
        "script": f"/assets/js/tools/{slug}.js",
        "date": today,
        "source": "gemini",
        "pin_title": str(tool_data.get("pin_title") or tool_data["title"]).strip(),
        "pin_subtitle": str(tool_data.get("pin_subtitle") or tool_data["description"]).strip(),
        "pin_bullets": [str(b).strip() for b in (tool_data.get("pin_bullets") or [])[:3]],
    }

    updated_registry = {
        "version": orig_registry.get("version", 1),
        "description": orig_registry.get("description", ""),
        "tools": [entry] + [t for t in orig_registry.get("tools", []) if t.get("slug") != slug],
    }
    save_tools_registry_raw(updated_registry)
    return tool_dir


def _rollback_tool_draft(slug: str, orig_registry_text: str, site_url: str) -> None:
    """Remove failed tool draft directory, restore tools_registry.json, and rebuild dist cleanly."""
    tool_dir = TOOLS_DIR / slug
    if tool_dir.exists():
        shutil.rmtree(tool_dir)
    TOOLS_REGISTRY_PATH.write_text(orig_registry_text, encoding="utf-8")
    build.load_tools_registry()
    build.build_site(site_url=site_url)
    print(f"[Rollback] Removed failed tool draft 'tools/{slug}/' and restored clean tools_registry.json + dist/.")


def generate_daily_tool(
    client: Any,
    models_to_try: Tuple[str, ...],
    tools_queue: Dict[str, Any],
    category: str,
    existing_tool_slugs: Set[str],
    site_url: str,
    report: Dict[str, Any],
) -> Optional[str]:
    """
    Generate 1 interactive tool for `category` from `tools_queue.json`, validate via
    static checks + real Playwright Chromium QA (1280x900 & 390x844) with up to 2
    self-healing retries, and roll back cleanly if all attempts fail.
    Returns accepted tool slug or None.
    """
    tool_spec = select_next_queue_tool(tools_queue, category, existing_tool_slugs)
    if not tool_spec:
        print(f"[Queue] No unused tools remaining in tools_queue.json for '{category}' — skipping tool generation.")
        report["warnings"].append(f"В tools_queue.json закончились идеи инструментов для категории '{category}'.")
        report["tool"] = {
            "status": "skipped",
            "category": category,
            "rollback_reason": "очередь инструментов пуста",
        }
        return None

    target_slug = build.slugify(str(tool_spec["slug"]))
    print(f"[Queue] Selected tool ({category}) '{tool_spec['id']}': {tool_spec['title']} [{target_slug}]")

    orig_registry = load_tools_registry_raw()
    orig_registry_text = TOOLS_REGISTRY_PATH.read_text(encoding="utf-8") if TOOLS_REGISTRY_PATH.exists() else json.dumps(orig_registry, indent=2) + "\n"

    pass1_system = (
        "You are a senior frontend engineer and technical tool designer for DeskCheatSheet. "
        "Build crisp, accurate, zero-dependency vanilla JS interactive desk utilities with clean HTML, "
        "accessible controls, preset buttons, NaN-safe math, copy-ready outputs, examples tables, and FAQs."
    )
    pass2_system = (
        "You are a ruthless JavaScript and UI/UX QA code reviewer for DeskCheatSheet. "
        "Verify every DOM ID match between HTML and JS, eliminate all inline event handlers, harden every "
        "calculation against NaN/Infinity/empty inputs, guarantee mobile 390x844 zero horizontal overflow, "
        "and return the polished, production-ready JSON."
    )

    max_attempts = 1 + MAX_TOOL_RETRIES
    previous_errors: Optional[List[str]] = None
    previous_draft: Optional[Dict[str, Any]] = None
    used_attempts = 0

    for attempt in range(1, max_attempts + 1):
        used_attempts = attempt
        print(f"[Gemini] Tool ({category}) Attempt {attempt}/{max_attempts} — Pass 1 (Build)...")
        draft_data, p1_model = _call_gemini_json(
            client=client,
            models_to_try=models_to_try,
            system_instruction=pass1_system,
            prompt=_build_tool_pass1_prompt(tool_spec, previous_errors=previous_errors, previous_draft=previous_draft),
            schema=TOOL_SCHEMA,
            label=f"tool {category} pass1 attempt {attempt}",
        )
        if not draft_data:
            print(f"[Gemini] Tool Pass 1 failed for '{tool_spec['id']}' across fallback models.")
            previous_errors = ["Gemini API не вернул ответ на Pass 1"]
            break

        draft_data["slug"] = target_slug
        print(f"[Gemini] Tool ({category}) Pass 1 complete via {p1_model} — running Pass 2 (JS/UI Review)...")

        reviewed_data, p2_model = _call_gemini_json(
            client=client,
            models_to_try=models_to_try,
            system_instruction=pass2_system,
            prompt=_build_tool_pass2_review_prompt(tool_spec, draft_data),
            schema=TOOL_SCHEMA,
            label=f"tool {category} pass2 attempt {attempt}",
        )
        final_data = reviewed_data if reviewed_data else draft_data
        final_data["slug"] = target_slug
        if reviewed_data:
            print(f"[Gemini] Tool ({category}) Pass 2 JS/UI review complete via {p2_model}.")

        # Step A: Fast static pre-validation
        static_ok, static_errors = validate_generated_tool_static(final_data, target_slug)
        if not static_ok:
            print(
                f"[ToolStatic] FAIL ({target_slug}) attempt {attempt}/{max_attempts}: "
                + " | ".join(static_errors)
            )
            previous_errors = static_errors
            previous_draft = final_data
            continue

        # Step B: Stage modular files, rebuild dist/, and run real headless Chromium Playwright QA
        _stage_tool_files(category, target_slug, final_data, orig_registry)
        build.build_site(site_url=site_url)
        print(f"[PlaywrightQA] Running headless Chromium QA (1280x900 & 390x844) on /calculators/{target_slug}/...")
        qa_passed, qa_errors, qa_report = qa_tool.run_tool_qa(target_slug)

        d_vp = qa_report.get("viewports", {}).get("desktop", {})
        m_vp = qa_report.get("viewports", {}).get("mobile", {})
        inter = qa_report.get("interactive", {})
        print(
            f"[PlaywrightQA] {'PASS' if qa_passed else 'FAIL'} ({target_slug}) | "
            f"desktop={d_vp.get('http_status', '?')} ({d_vp.get('scrollWidth', '?')}/{d_vp.get('clientWidth', '?')}px, "
            f"console={d_vp.get('console_errors', '?')}, pageerr={d_vp.get('page_errors', '?')}) | "
            f"mobile={m_vp.get('http_status', '?')} ({m_vp.get('scrollWidth', '?')}/{m_vp.get('clientWidth', '?')}px, "
            f"console={m_vp.get('console_errors', '?')}, pageerr={m_vp.get('page_errors', '?')}) | "
            f"reactive={inter.get('observed_change', False)} actions={inter.get('actions_taken', [])}"
        )

        if qa_passed:
            tool_spec["used"] = True
            tool_spec["used_at"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            tool_spec["generated_slug"] = target_slug
            save_tools_queue(tools_queue)
            print(f"[Queue] Marked tool '{tool_spec['id']}' as used -> tools/{target_slug}/")
            report["tool"] = {
                "status": "published",
                "category": category,
                "id": tool_spec.get("id", ""),
                "title": str(final_data.get("title") or tool_spec["title"]).strip(),
                "slug": target_slug,
                "url": f"{site_url}/calculators/{target_slug}/",
                "attempts": used_attempts,
                "qa_passed": True,
                "qa_summary": (
                    f"Desktop {d_vp.get('scrollWidth', '?')}/{d_vp.get('clientWidth', '?')}px & "
                    f"Mobile {m_vp.get('scrollWidth', '?')}/{m_vp.get('clientWidth', '?')}px, 0 ошибок"
                ),
                "rollback_reason": None,
            }
            return target_slug

        for err in qa_errors:
            print(f"[PlaywrightQA]   ERROR: {err}")
        previous_errors = qa_errors
        previous_draft = final_data

    # All attempts failed -> full clean rollback
    _rollback_tool_draft(target_slug, orig_registry_text, site_url=site_url)
    rollback_reason = "; ".join((previous_errors or ["не прошёл Playwright QA"])[:2])
    report["warnings"].append(f"Инструмент '{tool_spec['title']}' откатан после {used_attempts} попыток: {rollback_reason}")
    report["tool"] = {
        "status": "rolled_back",
        "category": category,
        "id": tool_spec.get("id", ""),
        "title": str(tool_spec["title"]),
        "slug": target_slug,
        "url": "",
        "attempts": used_attempts,
        "qa_passed": False,
        "qa_summary": "FAIL",
        "rollback_reason": rollback_reason,
    }
    print(
        f"[Gemini] Tool '{tool_spec['id']}' ({category}) failed QA after {max_attempts} attempts; "
        "draft rolled back and item kept unused in tools_queue.json."
    )
    return None


def _count_live_pages_by_category() -> Tuple[Dict[str, int], Dict[str, int], Dict[str, int]]:
    """Count currently live articles, tools, and total pages per vertical category."""
    article_counts: Dict[str, int] = {c: 0 for c in QUEUE_CATEGORIES}
    tool_counts: Dict[str, int] = {c: 0 for c in QUEUE_CATEGORIES}

    if CONTENT_DIR.exists():
        for md_path in sorted(CONTENT_DIR.rglob("*.md")):
            try:
                meta, _ = build.parse_frontmatter(md_path.read_text(encoding="utf-8"))
            except OSError:
                continue
            cat = str(meta.get("category") or md_path.parent.name).strip().lower()
            if cat in article_counts:
                article_counts[cat] += 1

    for t in build.load_tools_registry():
        cat = str(t.get("topic_category") or "").strip().lower()
        if cat in tool_counts:
            tool_counts[cat] += 1

    total_counts = {c: article_counts[c] + tool_counts[c] for c in QUEUE_CATEGORIES}
    return article_counts, tool_counts, total_counts


def select_balanced_categories(
    tools_queue: Dict[str, Any],
    topics_queue: Dict[str, Any],
    existing_tool_slugs: Set[str],
    existing_article_slugs: Set[str],
) -> Tuple[str, List[str], int, int]:
    """
    Choose 1 tool vertical and ARTICLES_PER_RUN article verticals prioritizing
    under-populated verticals (lowest published count first), using the saved
    round-robin cursors as deterministic tie-breakers once verticals are balanced.
    """
    n_cats = len(QUEUE_CATEGORIES)
    rot_idx = int(tools_queue.get("next_tool_category_index") or 0) % n_cats
    art_start = int(topics_queue.get("next_article_category_index") or ((rot_idx + 1) % n_cats)) % n_cats
    article_counts, tool_counts, total_counts = _count_live_pages_by_category()

    avail_tool_cats = [
        c for c in QUEUE_CATEGORIES if select_next_queue_tool(tools_queue, c, existing_tool_slugs) is not None
    ]
    if avail_tool_cats:
        tool_category = min(
            avail_tool_cats,
            key=lambda c: (
                tool_counts[c],
                total_counts[c],
                (QUEUE_CATEGORIES.index(c) - rot_idx) % n_cats,
            ),
        )
    else:
        tool_category = QUEUE_CATEGORIES[rot_idx]

    avail_art_cats = [
        c for c in QUEUE_CATEGORIES if select_next_queue_topic(topics_queue, c, existing_article_slugs) is not None
    ]
    ranked_art_cats = sorted(
        avail_art_cats,
        key=lambda c: (
            article_counts[c],
            total_counts[c],
            1 if c == tool_category else 0,
            (QUEUE_CATEGORIES.index(c) - art_start) % n_cats,
        ),
    )
    article_categories = ranked_art_cats[:ARTICLES_PER_RUN]
    if len(article_categories) < ARTICLES_PER_RUN:
        ordered_cats = list(QUEUE_CATEGORIES[art_start:]) + list(QUEUE_CATEGORIES[:art_start])
        for cat in ordered_cats:
            if len(article_categories) >= ARTICLES_PER_RUN:
                break
            if cat not in article_categories:
                article_categories.append(cat)

    return tool_category, article_categories, rot_idx, art_start


def generate_daily_content(
    site_url: str,
    report: Dict[str, Any],
    deadline_mono: Optional[float] = None,
) -> Tuple[Optional[str], List[Path]]:
    """
    Run the daily generation suite:
    - Auto-refills tools_queue.json & topics_queue.json if unused < QUEUE_LOW_WATERMARK.
    - Selects 1 tool vertical and ARTICLES_PER_RUN article verticals prioritizing
      verticals with the fewest published pages (with round-robin tie-breaking).
    - Generates 1 tool with Playwright Chromium QA + self-healing retries.
    - Generates ARTICLES_PER_RUN cheat-sheet articles.
    Returns: (new_tool_slug_or_None, created_article_paths)
    """
    api_key = (os.environ.get("GEMINI_API_KEY") or "").strip()
    if not api_key:
        print("[Gemini] GEMINI_API_KEY not set — skipping new content generation and using backlog.")
        report["warnings"].append("GEMINI_API_KEY не задан — генерация пропущена, использован бэклог.")
        return None, []

    try:
        from google import genai
    except ImportError:
        print("[Gemini] google-genai not installed — skipping generation and using backlog.")
        report["warnings"].append("Пакет google-genai не установлен — генерация пропущена.")
        return None, []

    env_model = (os.environ.get("GEMINI_MODEL") or "").strip()
    models_to_try = (
        (env_model,) + tuple(m for m in DEFAULT_MODELS if m != env_model)
        if env_model
        else DEFAULT_MODELS
    )
    tool_models_to_try = (
        (env_model,) + tuple(m for m in TOOL_MODELS if m != env_model)
        if env_model
        else TOOL_MODELS
    )
    client = genai.Client(api_key=api_key)

    topics_queue = load_topics_queue()
    tools_queue = load_tools_queue()

    existing_article_slugs, existing_article_titles = get_existing_topics()
    existing_tool_slugs, existing_tool_titles = get_existing_tools()
    all_slugs = existing_article_slugs | existing_tool_slugs
    all_titles = existing_article_titles + existing_tool_titles

    # Step 1: Auto-refill either queue if below low watermark
    tools_refilled = maybe_refill_tools_queue(client, models_to_try, tools_queue, all_slugs, all_titles)
    topics_refilled = maybe_refill_topics_queue(client, models_to_try, topics_queue, all_slugs, all_titles)
    report["queues_remaining"]["tools_refilled"] = tools_refilled
    report["queues_remaining"]["topics_refilled"] = topics_refilled

    # Step 2: Balanced vertical selection (lowest published page count first, round-robin tie-breaker)
    tool_category, article_categories, rot_idx, art_start = select_balanced_categories(
        tools_queue=tools_queue,
        topics_queue=topics_queue,
        existing_tool_slugs=existing_tool_slugs,
        existing_article_slugs=existing_article_slugs,
    )

    report["rotation"] = {
        "tool_category": tool_category,
        "article_categories": article_categories,
    }
    print(
        f"[Rotation] Run plan (tool_idx={rot_idx}, art_idx={art_start}, balanced-first): "
        f"1 tool in '{tool_category}' + {len(article_categories)} articles in {article_categories}"
    )

    # Advance both rotation cursors for the next scheduled run
    tools_queue["next_tool_category_index"] = (QUEUE_CATEGORIES.index(tool_category) + 1) % len(QUEUE_CATEGORIES)
    save_tools_queue(tools_queue)
    topics_queue["next_article_category_index"] = (art_start + ARTICLES_PER_RUN) % len(QUEUE_CATEGORIES)
    save_topics_queue(topics_queue)

    # Step 3: Generate 1 interactive tool with real Playwright QA + rollback safety
    new_tool_slug = generate_daily_tool(
        client=client,
        models_to_try=tool_models_to_try,
        tools_queue=tools_queue,
        category=tool_category,
        existing_tool_slugs=existing_tool_slugs,
        site_url=site_url,
        report=report,
    )

    # Step 4: Generate 4 cheat-sheet / pSEO articles across distinct verticals
    created_articles = _generate_articles_for_categories(
        client=client,
        models_to_try=models_to_try,
        topics_queue=topics_queue,
        categories=article_categories,
        existing_slugs=existing_article_slugs,
        site_url=site_url,
        report=report,
        deadline_mono=deadline_mono,
    )

    return new_tool_slug, created_articles


def collect_unpublished_candidates(
    published_slugs: Set[str],
    site_url: str,
    newly_generated_tool_slugs: Optional[Set[str]] = None,
) -> Dict[str, List[Dict[str, Any]]]:
    """Collect all unpublished articles & tools grouped by RSS feed across all 6 feeds."""
    buckets: Dict[str, List[Dict[str, Any]]] = {fk: [] for fk in FEED_CONFIG}
    fresh_tools = newly_generated_tool_slugs or set()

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
                    "pin_theme": category,
                    "is_tool": False,
                    "rss_feed": feed_key,
                    "article_title": title,
                    "pin_title": title,
                    "subtitle": description,
                    "description": description,
                    "bullets": bullets,
                    "article_url": f"{site_url}/articles/{slug}/",
                    # Priority tier 1 for starter articles, tier 2 for Gemini articles
                    "priority": (1 + is_generated, 0, date_str, slug),
                }
            )

    # 2. Interactive tools & calculators (freshly generated today -> tier -1; existing unpublished tools -> tier 0)
    tools = build.load_tools_registry()
    for tool_idx, calc in enumerate(tools):
        slug = calc["slug"]
        if slug in published_slugs:
            continue
        feed_key = str(calc.get("rss_feed") or build.CALCULATOR_TO_RSS_FEED.get(slug) or "")
        if feed_key not in buckets:
            continue
        topic_cat = str(calc.get("topic_category") or "calculators")
        tier = -1 if slug in fresh_tools else 0
        buckets[feed_key].append(
            {
                "slug": slug,
                "category": "calculators",
                "pin_theme": topic_cat,
                "is_tool": True,
                "rss_feed": feed_key,
                "article_title": calc["title"],
                "pin_title": str(calc.get("pin_title") or calc["title"]),
                "subtitle": str(calc.get("pin_subtitle") or calc["description"]),
                "description": calc["description"],
                "bullets": list(calc.get("pin_bullets") or []),
                "article_url": f"{site_url}{calc['url']}",
                "priority": (tier, tool_idx, str(calc.get("date") or "2026-12-25"), slug),
            }
        )

    for feed_key in buckets:
        buckets[feed_key].sort(key=lambda item: item["priority"])

    return buckets


def _count_dist_artifacts() -> Tuple[int, int]:
    """Count Markdown links in dist/llms.txt and PNG files in dist/og/."""
    llms_links = 0
    llms_path = build.DIST_DIR / "llms.txt"
    if llms_path.exists():
        try:
            text = llms_path.read_text(encoding="utf-8", errors="replace")
            llms_links = len(re.findall(r"^- \[.+?\]\(https?://", text, flags=re.MULTILINE))
        except OSError:
            llms_links = 0
    og_dir = build.DIST_DIR / "og"
    og_images = sum(1 for p in og_dir.glob("*.png") if p.is_file()) if og_dir.exists() else 0
    return llms_links, og_images


def run_daily(site_url: str = build.DEFAULT_SITE_URL, skip_generate: bool = False) -> Dict[str, Any]:
    started_mono = time.monotonic()
    deadline_mono = started_mono + MAX_GENERATION_BUDGET_SEC
    try:
        import sys
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(line_buffering=True)
    except Exception:
        pass
    site_url = site_url.rstrip("/")
    domain = re.sub(r"^https?://", "", site_url).rstrip("/")

    report: Dict[str, Any] = {
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "site_url": site_url,
        "mode": "skip-generate" if skip_generate else "autopilot",
        "duration_seconds": 0.0,
        "rotation": {},
        "tool": {"status": "skipped"},
        "articles": [],
        "rss_released": [],
        "site_totals": {},
        "queues_remaining": {
            "tools_total": 0,
            "tools_by_category": {},
            "topics_total": 0,
            "topics_by_category": {},
            "tools_refilled": 0,
            "topics_refilled": 0,
        },
        "warnings": [],
        "errors": [],
    }

    try:
        # Step 1: Generate 1 new interactive tool (with Playwright QA) + 2 new articles
        new_tool_slug: Optional[str] = None
        generated_articles: List[Path] = []
        if not skip_generate:
            new_tool_slug, generated_articles = generate_daily_content(
                site_url=site_url, report=report, deadline_mono=deadline_mono
            )
        else:
            print("[Autopilot] --skip-generate set; using existing unpublished backlog.")

        # Step 2: Load published_pins.json and collect unpublished candidates
        state = load_published_state()
        published_list: List[Dict[str, Any]] = state.get("published", [])
        published_slugs: Set[str] = {str(e.get("slug") or "") for e in published_list}

        fresh_tool_set = {new_tool_slug} if new_tool_slug else set()
        buckets = collect_unpublished_candidates(
            published_slugs, site_url, newly_generated_tool_slugs=fresh_tool_set
        )
        released: List[Dict[str, Any]] = []
        base_now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)

        # Step 3: Pick up to 1 fresh item per feed across all 6 RSS feeds, render PNG pin, record published_rss
        for idx, feed_key in enumerate(FEED_CONFIG.keys()):
            candidates = buckets[feed_key]
            if not candidates:
                print(f"[Autopilot] No unpublished items currently queued for feed '{feed_key}.xml'.")
                continue

            item = candidates[0]
            slug = item["slug"]
            feed_cfg = FEED_CONFIG[feed_key]

            pin_path = render_pin.render_pin_card(
                title=item["pin_title"],
                category=item.get("pin_theme") or item["category"],
                bullets=item["bullets"],
                slug=slug,
                subtitle=item["subtitle"],
                site_domain=domain,
                is_tool=bool(item.get("is_tool")),
            )

            pub_dt = base_now + datetime.timedelta(seconds=idx)
            pub_iso = pub_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
            cta_tail = (
                "Try this free browser tool now — no sign-up required!"
                if item.get("is_tool")
                else "Save this cheat sheet for fast desk reference!"
            )
            seo_desc = f"{item['description']} {cta_tail} {feed_cfg['hashtags']}"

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
            report["rss_released"].append(
                {
                    "feed": f"{feed_key}.xml",
                    "slug": slug,
                    "title": item["article_title"],
                    "url": item["article_url"],
                    "is_tool": bool(item.get("is_tool")),
                    "pin_image": f"pins/{pin_path.name}",
                }
            )
            print(f"[Autopilot] Released to {feed_key}.xml -> {slug} (tool={item['is_tool']}, pin={pin_path.name})")

        state["site_url"] = site_url
        state["published"] = published_list
        save_published_state(state)

        # Step 4: Rebuild entire static site + dist/pins/ + 3 RSS feeds + dist/og/ + dist/llms.txt
        build_summary = build.build_site(site_url=site_url)
        llms_links, og_images = _count_dist_artifacts()
        report["site_totals"] = {
            "tools": build_summary["calculators"],
            "articles": build_summary["articles"],
            "sitemap_urls": build_summary["sitemap_urls"],
            "llms_links": llms_links,
            "og_images": og_images,
            "pins": build_summary["pins_copied"],
            "rss_counts": build_summary["rss_counts"],
        }

        print(
            f"[Autopilot] Build complete -> articles={build_summary['articles']}, "
            f"tools={build_summary['calculators']}, pins={build_summary['pins_copied']}, "
            f"llms_links={llms_links}, og_images={og_images}, rss={build_summary['rss_counts']}"
        )

        return {
            "new_tool_slug": new_tool_slug,
            "generated_articles_count": len(generated_articles),
            "released": released,
            "build": build_summary,
        }
    except Exception as exc:
        report["errors"].append(f"{type(exc).__name__}: {exc}")
        raise
    finally:
        report["duration_seconds"] = round(time.monotonic() - started_mono, 1)
        if "llms_links" not in report["site_totals"] or "og_images" not in report["site_totals"]:
            llms_links, og_images = _count_dist_artifacts()
            report["site_totals"].setdefault("llms_links", llms_links)
            report["site_totals"].setdefault("og_images", og_images)
        # Always compute current queue counts and persist daily_report.json for artifact upload
        try:
            existing_art_slugs, _ = get_existing_topics()
            existing_tool_slugs, _ = get_existing_tools()
            tq = load_tools_queue()
            aq = load_topics_queue()
            t_rem, t_by_cat = _count_unused_by_category(tq.get("tools", []), existing_tool_slugs)
            a_rem, a_by_cat = _count_unused_by_category(aq.get("topics", []), existing_art_slugs)
            report["queues_remaining"]["tools_total"] = t_rem
            report["queues_remaining"]["tools_by_category"] = t_by_cat
            report["queues_remaining"]["topics_total"] = a_rem
            report["queues_remaining"]["topics_by_category"] = a_by_cat
        except Exception as q_exc:
            report["warnings"].append(f"Не удалось подсчитать остаток очередей: {q_exc}")
        save_daily_report(report)
        print(f"[Autopilot] Saved daily report -> {DAILY_REPORT_PATH.name}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run DeskCheatSheet daily cloud autopilot (Gemini tool & article generation, Playwright QA, pins, RSS & site build)."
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
