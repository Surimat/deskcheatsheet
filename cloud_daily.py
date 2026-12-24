#!/usr/bin/env python3
"""
DeskCheatSheet Cloud Daily Autopilot (GitHub Actions + Gemini API + Pinterest RSS)

Daily workflow:
1. If GEMINI_API_KEY is present in the environment (and not skipped), selects up to
   3 unused narrow topics strictly from `topics_queue.json` (1 Excel, 1 Windows 11,
   1 AI Prompts).
2. For each queued topic, runs a 2-pass Gemini generation pipeline:
   - Pass 1: Writes a tight, zero-fluff cheat sheet targeting the topic's exact
     search query and mandatory formulas/commands.
   - Pass 2: Technical QA & fact-check pass verifying every formula, command,
     Markdown table, fenced code block, and FAQ entry.
3. Runs a strict auto-validator on the rendered Markdown document:
   - Valid YAML frontmatter (syntax + required fields + PyYAML check when installed)
   - Minimum 600 words in the Markdown body
   - Valid Markdown reference table (header + separator + data rows)
   - Balanced, non-empty fenced code block(s)
   - FAQ section with Q&A items
   - Presence of every mandatory formula/command from `topics_queue.json`
   Retries up to 2 times on validation failure before skipping cleanly.
4. Marks accepted topics as `used: true` in `topics_queue.json`.
5. Picks up to 3 unpublished items (1 per RSS feed: `excel`, `windows`, `ai`),
   renders 1000x1500 px PNG cards into `pins/` via `render_pin.py`, updates
   `published_pins.json`, and rebuilds `dist/` + all 3 RSS 2.0 feeds via `build.py`.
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

try:
    import yaml  # type: ignore
except ImportError:  # pragma: no cover - fallback validator still runs
    yaml = None

BASE_DIR = Path(__file__).resolve().parent
CONTENT_DIR = BASE_DIR / "content"
PUBLISHED_PATH = BASE_DIR / "published_pins.json"
TOPICS_QUEUE_PATH = BASE_DIR / "topics_queue.json"

MIN_ARTICLE_WORDS = 600
MAX_VALIDATION_RETRIES = 2  # 1 initial attempt + up to 2 retries = 3 total attempts

DEFAULT_MODELS: Tuple[str, ...] = (
    "gemini-helium",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
)

QUEUE_CATEGORIES: Tuple[str, ...] = ("excel", "windows-11", "ai-prompts")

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
    # Strip any accidental leading frontmatter or H1 heading from model output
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
            # Require at least 2 non-empty data rows after separator
            data_rows = 0
            j = i + 2
            while j < len(lines) and lines[j].strip() and "|" in lines[j]:
                data_rows += 1
                j += 1
            if data_rows >= 2:
                return True
    return False


def _check_fenced_code_blocks(body: str) -> Tuple[int, bool]:
    """Return (non_empty_block_count, fences_balanced)."""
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
    """Strictly validate YAML frontmatter delimiters, syntax, and required fields."""
    errors: List[str] = []
    normalized = full_markdown.replace("\r\n", "\n")
    if not normalized.startswith("---\n"):
        return ["YAML frontmatter missing opening '---' delimiter."]

    parts = normalized.split("\n---\n", 1)
    if len(parts) != 2:
        return ["YAML frontmatter missing closing '---' delimiter."]

    raw_yaml = parts[0][4:]  # strip leading '---\n'
    if not raw_yaml.strip():
        return ["YAML frontmatter is empty."]

    # 1. Full YAML parser check when PyYAML is available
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

    # 2. Strict built-in syntax check + build.py parser compatibility check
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
    """
    Validate a generated article against DeskCheatSheet quality standards.
    Returns: (is_valid, error_messages, slug, full_markdown)
    """
    errors: List[str] = []
    slug, full_markdown = render_article_markdown(category, article)

    if not slug:
        errors.append("Generated slug is empty.")
    elif slug in existing_slugs:
        errors.append(f"Slug '{slug}' already exists in content/.")

    # 1. Valid YAML frontmatter
    errors.extend(_validate_yaml_frontmatter(full_markdown))

    # 2. Parse body and check word count (>= 600 words)
    _, body = build.parse_frontmatter(full_markdown)
    word_count = len(re.findall(r"\b\w+\b", body))
    if word_count < MIN_ARTICLE_WORDS:
        errors.append(
            f"Article body has only {word_count} words (minimum required: {MIN_ARTICLE_WORDS})."
        )

    # 3. Markdown reference table
    if not _has_markdown_table(body):
        errors.append("Article is missing a valid Markdown table (header + separator + >=2 data rows).")

    # 4. Fenced code block(s)
    code_blocks, fences_balanced = _check_fenced_code_blocks(body)
    if not fences_balanced:
        errors.append("Article has unclosed/unbalanced fenced code block (```).")
    if code_blocks < 1:
        errors.append("Article is missing a non-empty fenced code block (```...```).")

    # 5. FAQ section parsed cleanly by build.py
    _, toc, faqs = build.markdown_to_html(body)
    if len(toc) < 2:
        errors.append("Article needs at least 2 level-2 (##) sections.")
    if len(faqs) < 3:
        errors.append(
            f"Article has only {len(faqs)} parsed FAQ Q&A items under '## Frequently Asked Questions' (minimum 3)."
        )

    # 6. Mandatory formulas / commands from topics_queue.json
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


def _call_gemini_json(
    client: Any,
    models_to_try: Tuple[str, ...],
    system_instruction: str,
    prompt: str,
    label: str,
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Call Gemini Interactions API with structured JSON output and model fallback."""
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
            if not isinstance(parsed, dict):
                raise RuntimeError("Gemini JSON output was not an object.")
            return parsed, model_name
        except Exception as exc:
            print(f"[Gemini] Warning during {label} on {model_name}: {type(exc).__name__}: {exc}")
    return None, None


def _build_pass1_prompt(
    category: str,
    topic: Dict[str, Any],
    previous_errors: Optional[List[str]] = None,
) -> str:
    required_lines = "\n".join(f"- {item}" for item in (topic.get("required_items") or []))
    retry_block = ""
    if previous_errors:
        err_list = "\n".join(f"- {err}" for err in previous_errors)
        retry_block = (
            "\n\nIMPORTANT — PREVIOUS DRAFT FAILED AUTOMATED VALIDATION. YOU MUST FIX EVERY ISSUE BELOW:\n"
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
        "- Include numbered step-by-step instructions with copy-ready fenced code blocks (specify language: excel, powershell, cmd, or text).\n"
        "- Include a Troubleshooting / Common Mistakes table.\n"
        "- Include a '> **Pro Tip:**' blockquote with a genuinely useful power-user tip.\n"
        "- End with '## Frequently Asked Questions' containing exactly 4 realistic '### Question?' items with direct answers.\n"
        "- Provide 4-6 relevant English keywords and exactly 3 punchy `pin_highlights` (40-78 characters each).\n"
        "- Do NOT include YAML frontmatter or an H1 (#) heading inside `markdown_body`."
        f"{retry_block}"
    )


def _build_pass2_review_prompt(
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
        "Verification Checklist (fix every issue you find before returning the final JSON):\n"
        "1. FORMULAS & COMMANDS ACCURACY:\n"
        "   - For Excel: verify exact function names, argument order, `$` absolute/relative anchors against the stated range, blank-cell safety, and version notes.\n"
        "   - For Windows 11: verify exact PowerShell cmdlets, CMD syntax (never put `&&` in Windows PowerShell 5.1 snippets), OneDrive-safe paths, valid `ms-settings:` URIs, and Administrator elevation notes.\n"
        "   - For AI Prompts: verify concrete copy-paste templates with consistent constraints, clear `[PLACEHOLDERS]`, and anti-hallucination guardrails.\n"
        "2. STRUCTURE & FORMATTING:\n"
        "   - Confirm all mandatory items listed above appear verbatim in `markdown_body`.\n"
        "   - Confirm at least one valid Markdown table (header, `| --- |` separator, >=2 data rows) with zero broken pipes.\n"
        "   - Confirm all fenced code blocks (```lang ... ```) are properly opened, closed, and non-empty.\n"
        "   - Confirm `## Frequently Asked Questions` contains 4 `### ...?` headings with concise, accurate answers.\n"
        "   - Remove any fluff or repetition while keeping total body length comfortably above 700 words.\n"
        "   - Confirm `slug` equals `" + str(topic["slug"]) + "`, `pin_highlights` has exactly 3 items (40-78 chars), and `markdown_body` has no YAML frontmatter and no `# ` H1 heading.\n\n"
        f"Draft JSON to audit and polish:\n{draft_json}"
    )


def generate_daily_articles() -> List[Path]:
    """
    Generate up to 3 new articles (1 per category) strictly from topics_queue.json
    using 2-pass Gemini generation + automated quality validation with up to 2 retries.
    """
    api_key = (os.environ.get("GEMINI_API_KEY") or "").strip()
    if not api_key:
        print("[Gemini] GEMINI_API_KEY not set — skipping new article generation and using backlog.")
        return []

    try:
        from google import genai
    except ImportError:
        print("[Gemini] google-genai not installed — skipping generation and using backlog.")
        return []

    queue_data = load_topics_queue()
    env_model = (os.environ.get("GEMINI_MODEL") or "").strip()
    models_to_try = (
        (env_model,) + tuple(m for m in DEFAULT_MODELS if m != env_model)
        if env_model
        else DEFAULT_MODELS
    )

    client = genai.Client(api_key=api_key)
    existing_slugs, _ = get_existing_topics()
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

    for category in QUEUE_CATEGORIES:
        topic = select_next_queue_topic(queue_data, category, existing_slugs)
        if not topic:
            print(f"[Queue] No unused topics remaining in topics_queue.json for '{category}' — skipping generation.")
            continue

        target_slug = build.slugify(str(topic["slug"]))
        print(f"[Queue] Selected ({category}) topic '{topic['id']}': {topic['title']} [{target_slug}]")

        previous_errors: Optional[List[str]] = None
        accepted_slug: Optional[str] = None
        accepted_markdown: Optional[str] = None

        for attempt in range(1, max_attempts + 1):
            print(f"[Gemini] ({category}) Attempt {attempt}/{max_attempts} — Pass 1 (Draft)...")
            pass1_prompt = _build_pass1_prompt(category, topic, previous_errors=previous_errors)
            draft_data, p1_model = _call_gemini_json(
                client=client,
                models_to_try=models_to_try,
                system_instruction=pass1_system,
                prompt=pass1_prompt,
                label=f"{category} pass1 attempt {attempt}",
            )
            if not draft_data:
                print(f"[Gemini] Pass 1 failed for '{topic['id']}' across fallback models.")
                break

            draft_data["slug"] = target_slug
            print(f"[Gemini] ({category}) Pass 1 complete via {p1_model} — running Pass 2 (QA Review)...")

            pass2_prompt = _build_pass2_review_prompt(category, topic, draft_data)
            reviewed_data, p2_model = _call_gemini_json(
                client=client,
                models_to_try=models_to_try,
                system_instruction=pass2_system,
                prompt=pass2_prompt,
                label=f"{category} pass2 attempt {attempt}",
            )
            final_data = reviewed_data if reviewed_data else draft_data
            final_data["slug"] = target_slug
            if reviewed_data:
                print(f"[Gemini] ({category}) Pass 2 QA complete via {p2_model}.")
            else:
                print(f"[Gemini] ({category}) Pass 2 failed; validating Pass 1 draft.")

            is_valid, val_errors, slug, full_md = validate_generated_article(
                category=category,
                article=final_data,
                topic=topic,
                existing_slugs=existing_slugs,
            )
            if is_valid:
                accepted_slug = slug
                accepted_markdown = full_md
                print(f"[Validator] PASS ({category}) -> {slug} (attempt {attempt}/{max_attempts})")
                break

            previous_errors = val_errors
            print(
                f"[Validator] FAIL ({category}) attempt {attempt}/{max_attempts}: "
                + " | ".join(val_errors)
            )

        if accepted_slug and accepted_markdown:
            md_path = save_generated_markdown(category, accepted_slug, accepted_markdown)
            created_paths.append(md_path)
            existing_slugs.add(accepted_slug)

            # Mark topic as used in topics_queue.json immediately
            topic["used"] = True
            topic["used_at"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            topic["generated_slug"] = accepted_slug
            save_topics_queue(queue_data)
            print(f"[Queue] Marked '{topic['id']}' as used -> {md_path.name}")
        else:
            print(
                f"[Gemini] Skipped '{topic['id']}' ({category}) after validation/API retries; "
                "topic remains unused in topics_queue.json."
            )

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

    # Step 1: Optionally generate 3 fresh articles strictly from topics_queue.json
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
