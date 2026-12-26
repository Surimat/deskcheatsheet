#!/usr/bin/env python3
"""
External distribution & auto-syndication for DeskCheatSheet:
  1. Dev.to REST API (up to 2 new articles/UTC day with canonical_url & OG cover)
  2. GitHub Gists REST API (up to 2 public practical snippets/UTC day via CATALOG_GH_TOKEN)
  3. Bluesky AT Protocol API (up to 3 posts/UTC day with OG image card & hashtag facets)
  4. Mastodon REST API (up to 3 public posts/UTC day with OG image & alt-text)

Uses Python standard library only (urllib, json, uuid, time, hashlib, re, subprocess).
Tracks published state and daily UTC quotas in `syndicated_articles.json`.

Secrets are read strictly from environment variables:
  - DEVTO_API_KEY
  - CATALOG_GH_TOKEN (fallback: GH_TOKEN or local authenticated `gh` CLI)
  - BLUESKY_HANDLE
  - BLUESKY_APP_PASSWORD
  - MASTODON_INSTANCE
  - MASTODON_ACCESS_TOKEN

Never prints or logs API keys, tokens, or passwords.
Exits 0 on transient network/API/missing-secret conditions unless --strict is passed.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

BASE_DIR = Path(__file__).resolve().parent
CONTENT_DIR = BASE_DIR / "content"
DIST_DIR = BASE_DIR / "dist"
TOOLS_REGISTRY_PATH = BASE_DIR / "tools_registry.json"
STATE_PATH = BASE_DIR / "syndicated_articles.json"
REPORT_PATH = BASE_DIR / "syndication_report.json"

DEFAULT_SITE_URL = "https://deskcheatsheet.pages.dev"
DEVTO_API_URL = "https://dev.to/api/articles"
DEVTO_ME_URL = "https://dev.to/api/articles/me/published?per_page=100"
GITHUB_GISTS_API_URL = "https://api.github.com/gists"
BLUESKY_XRPC_BASE = "https://bsky.social/xrpc"

DEFAULT_DEVTO_DAILY_LIMIT = 2
DEFAULT_GIST_DAILY_LIMIT = 2
DEFAULT_BLUESKY_DAILY_LIMIT = 3
DEFAULT_MASTODON_DAILY_LIMIT = 3
BLUESKY_MAX_TEXT_CHARS = 260
BLUESKY_MAX_BLOB_BYTES = 900 * 1024  # 900 KB safety ceiling (< 1 MB ATProto limit)
MASTODON_MAX_TEXT_CHARS = 460
MASTODON_MAX_MEDIA_BYTES = 10 * 1024 * 1024  # 10 MB safety ceiling
MASTODON_MEDIA_POLL_TIMEOUT_SECONDS = 15.0
MASTODON_MEDIA_POLL_INTERVAL_SECONDS = 1.5

# Dev.to allows max 4 tags, lowercase alphanumeric only (no hyphens/spaces)
DEVTO_CATEGORY_TAGS: Dict[str, List[str]] = {
    "excel": ["excel", "spreadsheets", "productivity", "cheatsheet"],
    "google-sheets": ["googlesheets", "spreadsheets", "productivity", "cheatsheet"],
    "windows-11": ["windows", "powershell", "productivity", "tutorial"],
    "sql-regex": ["sql", "database", "cheatsheet", "tutorial"],
    "dev-tools": ["vscode", "devtools", "productivity", "cheatsheet"],
    "ai-prompts": ["ai", "promptengineering", "productivity", "cheatsheet"],
}

BLUESKY_CATEGORY_TAGS: Dict[str, List[str]] = {
    "excel": ["#Excel", "#Spreadsheets", "#Productivity"],
    "google-sheets": ["#GoogleSheets", "#Spreadsheets", "#Productivity"],
    "windows-11": ["#Windows11", "#PowerShell", "#TechTips"],
    "sql-regex": ["#SQL", "#Regex", "#DevTools"],
    "dev-tools": ["#VSCode", "#DevTools", "#Terminal"],
    "ai-prompts": ["#AI", "#PromptEngineering", "#Productivity"],
}

MASTODON_CATEGORY_TAGS: Dict[str, List[str]] = {
    "excel": ["#Excel", "#Spreadsheets", "#Productivity", "#CheatSheet"],
    "google-sheets": ["#GoogleSheets", "#Spreadsheets", "#Productivity", "#CheatSheet"],
    "windows-11": ["#Windows11", "#PowerShell", "#TechTips", "#SysAdmin"],
    "sql-regex": ["#SQL", "#Regex", "#Database", "#DevTools"],
    "dev-tools": ["#VSCode", "#Terminal", "#DevTools", "#Productivity"],
    "ai-prompts": ["#AIPrompts", "#PromptEngineering", "#Productivity", "#AI"],
}

CATEGORY_PRIORITY_BOOST: Dict[str, int] = {
    "sql-regex": 25,
    "dev-tools": 25,
    "windows-11": 18,
    "excel": 16,
    "google-sheets": 15,
    "ai-prompts": 14,
}

FALLBACK_TOOL_SLUG: Dict[str, str] = {
    "google-sheets": "vlookup-to-xlookup-converter",
    "sql-regex": "list-to-csv-cleaner",
    "dev-tools": "windows-11-repair-script-builder",
}

CTA_STOPWORDS: Set[str] = {
    "a", "an", "and", "are", "as", "at", "be", "by", "cheat", "complete", "desk", "do",
    "excel", "fast", "fix", "fixes", "for", "free", "from", "guide", "how", "in", "into",
    "is", "it", "of", "on", "online", "or", "practical", "prompt", "prompts", "reference",
    "sheet", "sheets", "step", "the", "to", "tool", "tools", "using", "windows", "11",
    "with", "work", "workplace", "your", "ai", "calculator", "formula", "formulas",
}

# Curated practical starter snippets for flagship interactive browser tools (GitHub Gists)
TOOL_GIST_SNIPPETS: Dict[str, Tuple[str, str]] = {
    "windows-11-repair-script-builder": (
        "windows-11-repair-checklist.ps1",
        """# Windows 11 Quick Repair Script (Run PowerShell as Administrator)
# Interactive builder (.ps1 / .bat custom checkboxes): {url}

Write-Host "1/4 Checking & repairing Windows component store (DISM)..." -ForegroundColor Cyan
DISM /Online /Cleanup-Image /RestoreHealth

Write-Host "2/4 Scanning & restoring protected system files (SFC)..." -ForegroundColor Cyan
sfc /scannow

Write-Host "3/4 Flushing DNS cache & resetting Winsock..." -ForegroundColor Cyan
ipconfig /flushdns
netsh winsock reset

Write-Host "4/4 Restarting Windows Explorer shell..." -ForegroundColor Cyan
Stop-Process -Name explorer -Force
Start-Process explorer.exe

Write-Host "Done. Reboot recommended after Winsock reset." -ForegroundColor Green
""",
    ),
    "windows-11-subnet-cidr-ip-calculator": (
        "windows-11-static-ipv4-subnet.ps1",
        """# Windows 11 Static IPv4 & Subnet Configuration (PowerShell Admin)
# Free CIDR / Subnet / Wildcard Calculator + Command Generator: {url}

# 1. List active network adapters and find your InterfaceAlias
Get-NetAdapter | Where-Object {{ $_.Status -eq 'Up' }} | Format-Table Name, InterfaceDescription, LinkSpeed

# 2. Assign a static IPv4 address (example: 192.168.1.50/24, gateway 192.168.1.1)
$alias = "Ethernet"
New-NetIPAddress -InterfaceAlias $alias -IPAddress "192.168.1.50" -PrefixLength 24 -DefaultGateway "192.168.1.1"

# 3. Set Cloudflare + Google DNS servers
Set-DnsClientServerAddress -InterfaceAlias $alias -ServerAddresses ("1.1.1.1", "8.8.8.8")

# 4. Verify active IPv4 route & DNS
Get-NetIPConfiguration -InterfaceAlias $alias
""",
    ),
    "vlookup-to-xlookup-converter": (
        "vlookup-to-xlookup-formulas.txt",
        """Excel VLOOKUP to XLOOKUP Formula Conversion Reference
Free interactive VLOOKUP -> XLOOKUP converter: {url}

1) Classic Exact Match
BEFORE (VLOOKUP): =VLOOKUP(A2, $B$2:$G$500, 6, FALSE)
AFTER  (XLOOKUP): =XLOOKUP(A2, $B$2:$B$500, $G$2:$G$500)

2) Unwrapping IFERROR / IFNA into XLOOKUP's Built-in Fallback
BEFORE (VLOOKUP): =IFERROR(VLOOKUP(A2, $B$2:$G$500, 6, FALSE), "Not Found")
AFTER  (XLOOKUP): =XLOOKUP(A2, $B$2:$B$500, $G$2:$G$500, "Not Found")

3) Approximate Match (Next Smaller Item — Tax Brackets / Tiers)
BEFORE (VLOOKUP): =VLOOKUP(A2, $B$2:$C$20, 2, TRUE)
AFTER  (XLOOKUP): =XLOOKUP(A2, $B$2:$B$20, $C$2:$C$20, "", -1)

4) Left Lookup (Impossible in VLOOKUP without helper columns)
AFTER  (XLOOKUP): =XLOOKUP(A2, $D$2:$D$500, $A$2:$A$500, "Missing")
""",
    ),
    "excel-column-letter-number-converter": (
        "excel-column-letter-number-formulas.txt",
        """Excel Column Letter <-> Number & Range Width Formulas
Free interactive A-XFD (1-16384) converter: {url}

1) Get column number from a cell reference
=COLUMN(AA1)          -> 27
=COLUMN(XFD1)         -> 16384

2) Convert a column number (cell A1) back to column letter(s)
=SUBSTITUTE(ADDRESS(1, A1, 4), "1", "")

3) Compute VLOOKUP col_index_num dynamically between two headers
=COLUMN(G1) - COLUMN(B1) + 1    -> 6

4) Dynamic column reference by header name (safe against inserted columns)
=INDEX($A$2:$Z$500, 0, XMATCH("Total", $A$1:$Z$1))
""",
    ),
    "list-to-csv-cleaner": (
        "sql-in-clause-and-csv-formatting.sql",
        """-- Turn messy spreadsheet columns into clean SQL IN (...) lists
-- Free browser List-to-CSV Cleaner & Deduplicator: {url}

-- Example: Cleaned, deduplicated, single-quoted IDs ready for SQL
SELECT
  order_id,
  customer_id,
  status,
  amount
FROM orders
WHERE customer_id IN (
  'CUST-1001',
  'CUST-1004',
  'CUST-1019',
  'CUST-1042'
)
ORDER BY order_id DESC;
""",
    ),
    "windows-11-psu-wattage-calculator": (
        "pc-psu-headroom-quick-reference.md",
        """# PC PSU Wattage & Transient Spike Sizing Reference

Free interactive calculator (CPU + GPU + RAM + drives + 80 PLUS efficiency zone):
{url}

## Sizing Formula

```text
Estimated Load (W)   = CPU TDP + GPU TDP + Motherboard/RAM/Fans (~75-110W) + Drives (~10W each)
Recommended PSU (W)  = ceil(Estimated Load * 1.35 to 1.50)   # Leaves 50-70% peak efficiency sweet spot
```

## Quick PSU Tier Check

| Build Class | Typical Load | Recommended PSU | Suggested Spec |
| :--- | :--- | :--- | :--- |
| Office / iGPU | 120-180 W | 450-550 W | 80 PLUS Bronze / Gold |
| Mid-Range Gaming | 320-420 W | 650-750 W | ATX 3.0/3.1, 80 PLUS Gold |
| High-End GPU (RTX 4080/5080+) | 500-650 W | 850-1000 W | ATX 3.1 (12V-2x6), Gold/Platinum |
| Dual-GPU / Workstation | 750-950 W | 1200-1600 W | ATX 3.1, Platinum/Titanium |
""",
    ),
    "monitor-ppi-scaling-calculator": (
        "windows-11-monitor-ppi-scaling.md",
        """# Monitor PPI & Windows 11 DPI Scaling Quick Reference

Free interactive PPI & scaling calculator (with 24" 1080p, 27" 1440p, 32" 4K presets):
{url}

## Formula

```text
PPI = sqrt(width_px^2 + height_px^2) / diagonal_inches
Effective Workspace = native_resolution / (scaling_percent / 100)
```

## Sharpest Windows 11 Scaling Presets

| Monitor | Resolution | Exact PPI | Recommended Windows 11 Scale | Effective Desktop |
| :--- | :--- | :--- | :--- | :--- |
| 24" FHD | 1920x1080 | 91.8 PPI | 100% | 1920x1080 |
| 27" QHD | 2560x1440 | 108.8 PPI | 100% or 125% | 2560x1440 / 2048x1152 |
| 27" 4K | 3840x2160 | 163.2 PPI | 150% | 2560x1440 |
| 32" 4K | 3840x2160 | 137.7 PPI | 125% or 150% | 3072x1728 / 2560x1440 |
""",
    ),
    "ai-token-cost-calculator": (
        "llm-token-budget-estimator.md",
        """# LLM Token & API Cost Estimation Formula

Free interactive Token Counter & LLM API Cost Calculator (Gemini, GPT-4o, Claude, DeepSeek):
{url}

## Fast Estimation Rules

```text
English Prose Tokens  ~= words * 1.33  (or characters / 4.0)
Source Code / JSON    ~= characters / 3.2
Request Cost ($)      = (input_tokens / 1_000_000) * input_price
                      + (output_tokens / 1_000_000) * output_price
Monthly API Budget    = Request Cost * requests_per_day * 30
```
""",
    ),
}


def _utc_now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _today_utc() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")


def _trim_text(text: str, max_len: int) -> str:
    clean = " ".join(str(text or "").split())
    if len(clean) <= max_len:
        return clean
    cut = clean[: max_len - 1]
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip(".,;:!?- ") + "…"


def _parse_frontmatter(raw_text: str) -> Tuple[Dict[str, Any], str]:
    lines = raw_text.replace("\r\n", "\n").split("\n")
    if not lines or lines[0].strip() != "---":
        return {}, raw_text.strip()
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return {}, raw_text.strip()

    meta: Dict[str, Any] = {}
    current_list_key: Optional[str] = None
    for line in lines[1:end_idx]:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("- ") and current_list_key:
            meta[current_list_key].append(stripped[2:].strip().strip('"').strip("'"))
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


def _tokenize(text: str) -> Set[str]:
    words = re.findall(r"[a-z0-9]+", str(text or "").lower())
    return {w for w in words if len(w) >= 3 and w not in CTA_STOPWORDS}


def load_tools(site_url: str) -> List[Dict[str, Any]]:
    base = site_url.rstrip("/")
    if not TOOLS_REGISTRY_PATH.exists():
        return []
    try:
        raw = json.loads(TOOLS_REGISTRY_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    entries = raw.get("tools", []) if isinstance(raw, dict) else (raw if isinstance(raw, list) else [])
    tools: List[Dict[str, Any]] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        slug = str(entry.get("slug") or "").strip()
        if not slug:
            continue
        url_path = str(entry.get("url") or f"/calculators/{slug}/").strip()
        if not url_path.startswith("/"):
            url_path = "/" + url_path
        if DIST_DIR.exists() and not (DIST_DIR / url_path.strip("/") / "index.html").is_file():
            continue
        cat = str(entry.get("topic_category") or "excel").strip().lower()
        og_file = DIST_DIR / "og" / f"{slug}.png"
        cover_image = f"{base}/og/{slug}.png" if og_file.is_file() else f"{base}/og/default.png"
        og_path = og_file if og_file.is_file() else (DIST_DIR / "og" / "default.png")
        kw = entry.get("keywords", "")
        keywords = " ".join(str(k) for k in kw) if isinstance(kw, list) else str(kw)
        tools.append(
            {
                "kind": "tool",
                "slug": slug,
                "title": str(entry.get("title") or slug.replace("-", " ").title()).strip(),
                "category": cat,
                "topic_category": cat,
                "url": url_path,
                "canonical_url": f"{base}{url_path}",
                "description": str(entry.get("description") or "").strip(),
                "date": str(entry.get("date") or "2026-01-01").strip(),
                "keywords": keywords,
                "cover_image": cover_image,
                "og_path": og_path,
                "pin_bullets": list(entry.get("pin_bullets") or []),
            }
        )
    return tools


def match_related_tool(article: Dict[str, Any], tools: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not tools:
        return None
    cat = str(article.get("category") or "").strip().lower()
    same_cat = [t for t in tools if str(t.get("topic_category") or "").strip().lower() == cat]
    if same_cat:
        candidates = same_cat
    else:
        preferred_slug = FALLBACK_TOOL_SLUG.get(cat, "")
        preferred = next((t for t in tools if t.get("slug") == preferred_slug), None)
        if preferred:
            return preferred
        candidates = list(tools)
    if len(candidates) == 1:
        return candidates[0]

    art_slug_tokens = _tokenize(article.get("slug", ""))
    art_tokens = (
        art_slug_tokens
        | _tokenize(article.get("title", ""))
        | _tokenize(article.get("keywords", ""))
        | _tokenize(article.get("description", ""))
    )

    best_tool = candidates[0]
    best_score = -1
    digest = int(hashlib.md5(str(article.get("slug") or "").encode("utf-8")).hexdigest()[:8], 16)

    for tool in candidates:
        t_slug_tokens = _tokenize(tool.get("slug", ""))
        t_all = (
            t_slug_tokens
            | _tokenize(tool.get("title", ""))
            | _tokenize(tool.get("keywords", ""))
            | _tokenize(tool.get("description", ""))
        )
        score = len(art_slug_tokens & t_slug_tokens) * 4 + len(art_tokens & t_all)
        if score > best_score:
            best_score = score
            best_tool = tool

    if best_score == 0:
        return candidates[digest % len(candidates)]
    return best_tool


def load_live_articles(site_url: str) -> List[Dict[str, Any]]:
    base = site_url.rstrip("/")
    articles: List[Dict[str, Any]] = []
    if not CONTENT_DIR.exists():
        return articles

    for md_path in sorted(CONTENT_DIR.rglob("*.md")):
        try:
            raw = md_path.read_text(encoding="utf-8")
        except OSError:
            continue
        meta, body = _parse_frontmatter(raw)
        slug = str(meta.get("slug") or md_path.stem).strip()
        if not slug or not body:
            continue

        if DIST_DIR.exists() and not (DIST_DIR / "articles" / slug / "index.html").is_file():
            continue

        title = str(meta.get("title") or slug.replace("-", " ").title()).strip()
        category = str(meta.get("category") or md_path.parent.name).strip().lower()
        description = str(meta.get("description") or f"Practical cheat sheet: {title}").strip()
        date_str = str(meta.get("date") or "2026-01-01").strip()
        kw_raw = meta.get("keywords", "")
        keywords = " ".join(kw_raw) if isinstance(kw_raw, list) else str(kw_raw)
        highlights = meta.get("pin_highlights")
        pin_highlights = [str(x) for x in highlights[:3]] if isinstance(highlights, list) else []

        og_file = DIST_DIR / "og" / f"{slug}.png"
        cover_image = f"{base}/og/{slug}.png" if og_file.is_file() else f"{base}/og/default.png"
        og_path = og_file if og_file.is_file() else (DIST_DIR / "og" / "default.png")
        canonical_url = f"{base}/articles/{slug}/"

        word_count = len(re.findall(r"\b\w+\b", body))
        has_code = "```" in body
        has_table = "| ---" in body or "|:---" in body or "| :---" in body or "|---" in body

        articles.append(
            {
                "kind": "article",
                "slug": slug,
                "title": title,
                "category": category,
                "description": description,
                "date": date_str,
                "keywords": keywords,
                "body": body,
                "pin_highlights": pin_highlights,
                "canonical_url": canonical_url,
                "cover_image": cover_image,
                "og_path": og_path,
                "word_count": word_count,
                "has_code": has_code,
                "has_table": has_table,
            }
        )

    return articles


def _rewrite_relative_links(markdown_body: str, site_url: str) -> str:
    base = site_url.rstrip("/")

    def _repl(m: re.Match) -> str:
        prefix = m.group(1)
        path = m.group(2)
        if path.startswith("//"):
            return m.group(0)
        return f"{prefix}{base}{path})"

    return re.sub(r"(\[[^\]]+\]\()(/[^)\s]+)\)", _repl, markdown_body)


def build_syndicated_markdown(
    article: Dict[str, Any],
    site_url: str,
    related_tool: Optional[Dict[str, Any]],
) -> str:
    base = site_url.rstrip("/")
    body = _rewrite_relative_links(article["body"].strip(), base)
    canonical_url = article["canonical_url"]

    footer_lines: List[str] = ["", "---", ""]
    if related_tool:
        tool_url = f"{base}{related_tool.get('url', '/calculators/')}"
        tool_title = str(related_tool.get("title") or "Free Online Tool").strip()
        tool_desc = str(related_tool.get("description") or "").strip()
        footer_lines.append("### Try the Free Interactive Tool")
        footer_lines.append("")
        if tool_desc:
            footer_lines.append(
                f"Apply this workflow directly in your browser with our free client-side [**{tool_title}**]({tool_url}) — {tool_desc}"
            )
        else:
            footer_lines.append(
                f"Apply this workflow directly in your browser with our free client-side [**{tool_title}**]({tool_url})."
            )
        footer_lines.append("")

    footer_lines.append(
        f"*Originally published on [DeskCheatSheet]({canonical_url}). Explore all [free browser tools and desk cheat sheets]({base}/calculators/).*"
    )
    return body + "\n" + "\n".join(footer_lines) + "\n"


def _devto_tags(article: Dict[str, Any]) -> List[str]:
    cat = article["category"]
    raw_tags = list(DEVTO_CATEGORY_TAGS.get(cat, ["productivity", "cheatsheet", "tutorial"]))
    cleaned: List[str] = []
    for t in raw_tags:
        s = re.sub(r"[^a-z0-9]", "", str(t).lower())[:30]
        if s and s not in cleaned:
            cleaned.append(s)
    return cleaned[:4]


def _article_rank_key(article: Dict[str, Any]) -> Tuple[int, str, int, str]:
    quality_score = CATEGORY_PRIORITY_BOOST.get(article["category"], 10)
    if article["word_count"] >= 700:
        quality_score += 10
    if article["has_code"]:
        quality_score += 8
    if article["has_table"]:
        quality_score += 6
    return (quality_score, article["date"], article["word_count"], article["slug"])


def _item_rank_key(item: Dict[str, Any]) -> Tuple[int, str, int, str]:
    if item.get("kind") == "tool":
        # Flagship browser tools rank high for Gists and Bluesky visual cards
        boost = CATEGORY_PRIORITY_BOOST.get(item["category"], 12) + 22
        if item["slug"] in TOOL_GIST_SNIPPETS:
            boost += 8
        return (boost, item["date"], 1000, item["slug"])
    return _article_rank_key(item)


def _is_published(state: Dict[str, Any], item: Dict[str, Any], channel: str) -> bool:
    bucket = "tools" if item.get("kind") == "tool" else "articles"
    tracked = (state.get(bucket) or {}).get(item["slug"])
    return isinstance(tracked, dict) and bool(tracked.get(channel))


def select_candidates(
    items: List[Dict[str, Any]],
    state: Dict[str, Any],
    channel: str,
    limit: int,
    specific_slugs: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    if limit <= 0:
        return []
    unsyndicated = [it for it in items if not _is_published(state, it, channel)]
    if specific_slugs:
        wanted = [s.strip() for s in specific_slugs if s.strip()]
        by_slug = {it["slug"]: it for it in unsyndicated}
        return [by_slug[s] for s in wanted if s in by_slug][:limit]

    ranked = sorted(unsyndicated, key=_item_rank_key, reverse=True)
    if len(ranked) <= 1 or limit == 1:
        return ranked[:limit]

    chosen: List[Dict[str, Any]] = []
    used_cats: Set[str] = set()
    used_kinds: Set[str] = set()
    # Mix tools + articles across distinct categories when possible
    for it in ranked:
        if len(chosen) >= limit:
            break
        if it["category"] not in used_cats and (it.get("kind") not in used_kinds or len(chosen) >= 2):
            chosen.append(it)
            used_cats.add(it["category"])
            used_kinds.add(str(it.get("kind") or "article"))
    for it in ranked:
        if len(chosen) >= limit:
            break
        if it not in chosen and it["category"] not in used_cats:
            chosen.append(it)
            used_cats.add(it["category"])
    for it in ranked:
        if len(chosen) >= limit:
            break
        if it not in chosen:
            chosen.append(it)
    return chosen


def load_state(state_path: Path) -> Dict[str, Any]:
    if state_path.exists():
        try:
            data = json.loads(state_path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("version", 2)
                data.setdefault("daily_counts", {})
                data.setdefault("articles", {})
                data.setdefault("tools", {})
                return data
        except (OSError, json.JSONDecodeError):
            pass
    return {
        "version": 2,
        "updated_at": "",
        "daily_counts": {},
        "articles": {},
        "tools": {},
    }


def save_state(state_path: Path, state: Dict[str, Any]) -> None:
    state["version"] = 2
    state["updated_at"] = _utc_now_iso()
    dc = state.get("daily_counts") or {}
    if isinstance(dc, dict) and len(dc) > 30:
        for old_key in sorted(dc.keys())[:-30]:
            dc.pop(old_key, None)
    state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Channel 1: Dev.to REST API
# ---------------------------------------------------------------------------

def _find_existing_devto_by_canonical(api_key: str, canonical_url: str, timeout: int = 20) -> Optional[Dict[str, Any]]:
    req = urllib.request.Request(
        DEVTO_ME_URL,
        method="GET",
        headers={
            "api-key": api_key,
            "Accept": "application/vnd.forem.api-v1+json",
            "User-Agent": "DeskCheatSheet-Syndicator/2.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            items = json.loads(resp.read().decode("utf-8", errors="replace"))
        if isinstance(items, list):
            target = canonical_url.rstrip("/")
            for item in items:
                if str(item.get("canonical_url") or "").rstrip("/") == target:
                    return {"id": item.get("id"), "url": item.get("url")}
    except Exception:
        pass
    return None


def publish_to_devto(
    api_key: str,
    article: Dict[str, Any],
    markdown_body: str,
    timeout: int = 30,
) -> Tuple[bool, Optional[Dict[str, Any]], str]:
    payload = {
        "article": {
            "title": article["title"][:128],
            "body_markdown": markdown_body,
            "published": True,
            "canonical_url": article["canonical_url"],
            "tags": _devto_tags(article),
            "main_image": article["cover_image"],
            "description": article["description"][:250],
        }
    }
    data_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        DEVTO_API_URL,
        data=data_bytes,
        method="POST",
        headers={
            "api-key": api_key,
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "application/vnd.forem.api-v1+json",
            "User-Agent": "DeskCheatSheet-Syndicator/2.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = int(getattr(resp, "status", resp.getcode()))
            body = json.loads(resp.read().decode("utf-8", errors="replace"))
            if status in (200, 201) and body.get("url"):
                return True, {
                    "id": body.get("id"),
                    "url": str(body.get("url")),
                    "published_at": _utc_now_iso(),
                }, ""
            return False, None, f"Unexpected Dev.to HTTP {status}"
    except urllib.error.HTTPError as exc:
        err_text = ""
        try:
            err_text = exc.read().decode("utf-8", errors="replace")[:260]
        except Exception:
            pass
        if exc.code == 422 and "canonical" in err_text.lower():
            existing = _find_existing_devto_by_canonical(api_key, article["canonical_url"])
            if existing and existing.get("url"):
                return True, {
                    "id": existing.get("id"),
                    "url": str(existing["url"]),
                    "published_at": _utc_now_iso(),
                    "deduped": True,
                }, "already_published"
        return False, None, f"Dev.to HTTP {exc.code}: {err_text or exc.reason}"
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return False, None, f"Dev.to network error ({type(exc).__name__})"
    except Exception as exc:
        return False, None, f"Dev.to unexpected error ({type(exc).__name__})"


# ---------------------------------------------------------------------------
# Channel 2: GitHub Gists (Practical Snippet Extraction)
# ---------------------------------------------------------------------------

def _resolve_github_token() -> str:
    for var in ("CATALOG_GH_TOKEN", "GH_TOKEN"):
        val = (os.environ.get(var) or "").strip()
        if val:
            return val
    return ""


def _extract_code_blocks(md_body: str) -> List[Tuple[str, str]]:
    """Return list of (lang, code) fenced blocks from Markdown body."""
    blocks: List[Tuple[str, str]] = []
    for m in re.finditer(r"```([a-zA-Z0-9_+-]*)\n(.*?)```", md_body, flags=re.DOTALL):
        lang = (m.group(1) or "").strip().lower()
        code = m.group(2).strip()
        if code:
            blocks.append((lang, code))
    return blocks


def _extract_first_markdown_table(md_body: str, max_rows: int = 10) -> str:
    lines = md_body.replace("\r\n", "\n").split("\n")
    for idx in range(len(lines) - 1):
        if "|" in lines[idx] and re.match(r"^\s*\|?[\s:|-]+\|[\s:|-]+\s*$", lines[idx + 1]):
            tbl = [lines[idx], lines[idx + 1]]
            j = idx + 2
            while j < len(lines) and "|" in lines[j] and len(tbl) < max_rows + 2:
                tbl.append(lines[j])
                j += 1
            if len(tbl) >= 3:
                return "\n".join(tbl)
    return ""


def _gist_ext_and_comment(category: str, lang: str) -> Tuple[str, str]:
    """Choose an idiomatic filename extension and single-line comment prefix."""
    if lang in ("sql", "postgresql", "mysql", "tsql", "sqlite"):
        return ".sql", "--"
    if lang in ("powershell", "ps1", "pwsh"):
        return ".ps1", "#"
    if lang in ("bash", "sh", "shell", "zsh"):
        return ".sh", "#"
    if category == "sql-regex" and lang not in ("regex", "text", ""):
        return ".sql", "--"
    if category == "windows-11" and lang in ("", "powershell", "ps1", "cmd", "bat"):
        return ".ps1", "#"
    if category in ("excel", "google-sheets"):
        return ".txt", "#"
    if category == "ai-prompts":
        return ".md", ""
    return ".md", ""


def build_gist_payload(
    item: Dict[str, Any],
    related_tool: Optional[Dict[str, Any]] = None,
) -> Tuple[str, str, str]:
    """
    Build (description, filename, content) for a concise, high-utility public GitHub Gist.
    Extracts practical formulas, scripts, SQL queries, regexes, or prompt templates
    rather than duplicating full articles.
    """
    slug = item["slug"]
    title = item["title"]
    url = item["canonical_url"]
    cat = item["category"]
    desc = _trim_text(f"{title} — {item['description']} | Full guide: {url}", 250)

    # 1. Interactive tools
    if item.get("kind") == "tool":
        if slug in TOOL_GIST_SNIPPETS:
            fname, tpl = TOOL_GIST_SNIPPETS[slug]
            return desc, fname, tpl.format(url=url).strip() + "\n"
        bullets = item.get("pin_bullets") or []
        bullet_lines = "\n".join(f"- {b}" for b in bullets[:4])
        content = (
            f"# {title}\n\n"
            f"{item['description']}\n\n"
            f"Run the free browser-based tool (100% client-side, no login):\n{url}\n"
        )
        if bullet_lines:
            content += f"\n## Key Capabilities\n\n{bullet_lines}\n"
        return desc, f"{slug}.md", content

    # 2. Articles — extract top 1–2 practical code snippets or quick-reference table
    body = item.get("body", "")
    blocks = _extract_code_blocks(body)
    chosen_blocks: List[Tuple[str, str]] = []
    total_lines = 0
    for lang, code in blocks:
        lines_cnt = len(code.splitlines())
        if not chosen_blocks:
            chosen_blocks.append((lang, code))
            total_lines += lines_cnt
        elif len(chosen_blocks) < 2 and total_lines + lines_cnt <= 48:
            chosen_blocks.append((lang, code))
            total_lines += lines_cnt

    primary_lang = chosen_blocks[0][0] if chosen_blocks else ""
    ext, comment_prefix = _gist_ext_and_comment(cat, primary_lang)
    filename = f"{slug}{ext}"

    tool_note = ""
    if related_tool:
        tool_note = f"Free interactive tool: {related_tool['title']} -> {related_tool['canonical_url']}"

    if ext in (".sql", ".ps1", ".sh", ".txt") and chosen_blocks:
        cp = comment_prefix or "#"
        header_lines = [
            f"{cp} {title}",
            f"{cp} Full cheat sheet & edge cases: {url}",
        ]
        if tool_note:
            header_lines.append(f"{cp} {tool_note}")
        header_lines.append("")
        parts = ["\n".join(header_lines)]
        for idx, (_, code) in enumerate(chosen_blocks, start=1):
            if len(chosen_blocks) > 1:
                parts.append(f"{cp} --- Snippet {idx} ---")
            parts.append(code.strip())
            parts.append("")
        content = "\n".join(parts).strip() + "\n"
        return desc, filename, content

    # Markdown quick-extract (for AI prompt templates, VS Code shortcut tables, regex patterns)
    md_parts: List[str] = [
        f"# {title}",
        "",
        f"> {item['description']}",
        "",
        f"**Full Cheat Sheet:** {url}",
    ]
    if related_tool:
        md_parts.append(f"**Free Online Tool:** [{related_tool['title']}]({related_tool['canonical_url']})")
    md_parts.append("")

    if chosen_blocks:
        md_parts.append("## Ready-to-Copy Snippet")
        md_parts.append("")
        for lang, code in chosen_blocks:
            fence_lang = lang if lang else "text"
            md_parts.append(f"```{fence_lang}")
            md_parts.append(code.strip())
            md_parts.append("```")
            md_parts.append("")
    else:
        tbl = _extract_first_markdown_table(body, max_rows=10)
        if tbl:
            md_parts.append("## Quick Reference")
            md_parts.append("")
            md_parts.append(tbl)
            md_parts.append("")
        elif item.get("pin_highlights"):
            md_parts.append("## Key Takeaways")
            md_parts.append("")
            for h in item["pin_highlights"]:
                md_parts.append(f"- {h}")
            md_parts.append("")

    content = "\n".join(md_parts).strip() + "\n"
    return desc, filename, content


def publish_to_github_gist(
    token: str,
    item: Dict[str, Any],
    related_tool: Optional[Dict[str, Any]] = None,
    timeout: int = 25,
) -> Tuple[bool, Optional[Dict[str, Any]], str]:
    """Create a public GitHub Gist via REST API (or local `gh api` fallback). Never logs token."""
    description, filename, content = build_gist_payload(item, related_tool=related_tool)
    payload = {
        "description": description,
        "public": True,
        "files": {
            filename: {"content": content},
        },
    }

    if token:
        req = urllib.request.Request(
            GITHUB_GISTS_API_URL,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            method="POST",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "Content-Type": "application/json; charset=utf-8",
                "User-Agent": "DeskCheatSheet-Syndicator/2.0",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                status = int(getattr(resp, "status", resp.getcode()))
                body = json.loads(resp.read().decode("utf-8", errors="replace"))
                if status in (200, 201) and body.get("html_url"):
                    return True, {
                        "id": str(body.get("id") or ""),
                        "url": str(body["html_url"]),
                        "filename": filename,
                        "published_at": _utc_now_iso(),
                    }, ""
                return False, None, f"Unexpected Gist HTTP {status}"
        except urllib.error.HTTPError as exc:
            err_body = ""
            try:
                err_body = exc.read().decode("utf-8", errors="replace")[:220]
            except Exception:
                pass
            return False, None, f"Gist HTTP {exc.code}: {err_body or exc.reason}"
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            return False, None, f"Gist network error ({type(exc).__name__})"
        except Exception as exc:
            return False, None, f"Gist unexpected error ({type(exc).__name__})"

    # Local fallback via authenticated `gh api` CLI
    gh_bin = shutil.which("gh") or shutil.which("gh.cmd") or shutil.which("gh.exe")
    if not gh_bin:
        return False, None, "CATALOG_GH_TOKEN not set and gh CLI unavailable"
    cmd = [gh_bin, "api", "gists", "-X", "POST", "-H", "Accept: application/vnd.github+json", "--input", "-"]
    try:
        proc = subprocess.run(
            cmd,
            input=json.dumps(payload, ensure_ascii=False),
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=timeout,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            body = json.loads(proc.stdout)
            if body.get("html_url"):
                return True, {
                    "id": str(body.get("id") or ""),
                    "url": str(body["html_url"]),
                    "filename": filename,
                    "published_at": _utc_now_iso(),
                }, ""
        return False, None, f"gh api gists failed: {(proc.stderr or proc.stdout or '')[:200]}"
    except Exception as exc:
        return False, None, f"gh api gists error ({type(exc).__name__})"


# ---------------------------------------------------------------------------
# Channel 3: Bluesky (AT Protocol API)
# ---------------------------------------------------------------------------

def _build_bluesky_post_text_and_facets(item: Dict[str, Any]) -> Tuple[str, List[Dict[str, Any]]]:
    """
    Build concise English Bluesky post text (<= 260 chars) with 2-3 relevant hashtags
    and exact UTF-8 byteStart/byteEnd hashtag facets.
    """
    tags = list(BLUESKY_CATEGORY_TAGS.get(item["category"], ["#Productivity", "#DevTools"]))[:3]
    tags_line = " ".join(tags)
    prefix = "Free browser tool: " if item.get("kind") == "tool" else "Quick cheat sheet: "

    # Budget available for title + short summary before "\n\n" + tags_line
    budget = BLUESKY_MAX_TEXT_CHARS - len(tags_line) - 2
    title_clean = " ".join(str(item["title"]).split())
    desc_clean = " ".join(str(item["description"]).split())

    candidate = f"{prefix}{title_clean}\n{desc_clean}"
    if len(candidate) > budget:
        rem = budget - len(prefix) - len(title_clean) - 1
        if rem >= 45:
            candidate = f"{prefix}{title_clean}\n{_trim_text(desc_clean, rem)}"
        else:
            candidate = _trim_text(f"{prefix}{title_clean}", budget)

    full_text = f"{candidate}\n\n{tags_line}"
    if len(full_text) > BLUESKY_MAX_TEXT_CHARS:
        allowed_head = BLUESKY_MAX_TEXT_CHARS - len(tags_line) - 2
        full_text = f"{_trim_text(candidate, allowed_head)}\n\n{tags_line}"

    facets: List[Dict[str, Any]] = []
    for m in re.finditer(r"(?<!\w)#([A-Za-z][A-Za-z0-9_]{0,63})", full_text):
        byte_start = len(full_text[: m.start()].encode("utf-8"))
        byte_end = len(full_text[: m.end()].encode("utf-8"))
        facets.append(
            {
                "index": {"byteStart": byte_start, "byteEnd": byte_end},
                "features": [
                    {
                        "$type": "app.bsky.richtext.facet#tag",
                        "tag": m.group(1),
                    }
                ],
            }
        )
    return full_text, facets


def bluesky_create_session(handle: str, app_password: str, timeout: int = 20) -> Tuple[bool, Optional[Dict[str, str]], str]:
    """Authenticate with Bluesky ATProto createSession. Never logs app_password."""
    url = f"{BLUESKY_XRPC_BASE}/com.atproto.server.createSession"
    payload = json.dumps({"identifier": handle, "password": app_password}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        method="POST",
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "application/json",
            "User-Agent": "DeskCheatSheet-Syndicator/2.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
            if data.get("accessJwt") and data.get("did"):
                return True, {
                    "accessJwt": str(data["accessJwt"]),
                    "did": str(data["did"]),
                    "handle": str(data.get("handle") or handle),
                }, ""
            return False, None, "Bluesky session response missing accessJwt/did"
    except urllib.error.HTTPError as exc:
        err_msg = ""
        try:
            err_json = json.loads(exc.read().decode("utf-8", errors="replace"))
            err_msg = str(err_json.get("message") or err_json.get("error") or "")[:180]
        except Exception:
            pass
        return False, None, f"Bluesky auth HTTP {exc.code}: {err_msg or exc.reason}"
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return False, None, f"Bluesky auth network error ({type(exc).__name__})"
    except Exception as exc:
        return False, None, f"Bluesky auth error ({type(exc).__name__})"


def bluesky_upload_blob(access_jwt: str, image_path: Path, timeout: int = 25) -> Optional[Dict[str, Any]]:
    """Upload PNG preview image (strictly <= 900 KB) to Bluesky uploadBlob."""
    candidates: List[Path] = [image_path]
    default_og = DIST_DIR / "og" / "default.png"
    if default_og.is_file() and default_og != image_path:
        candidates.append(default_og)

    raw_bytes: Optional[bytes] = None
    for cand in candidates:
        if not cand.is_file():
            continue
        size = cand.stat().st_size
        if 0 < size <= BLUESKY_MAX_BLOB_BYTES:
            raw_bytes = cand.read_bytes()
            break
    if not raw_bytes:
        return None

    url = f"{BLUESKY_XRPC_BASE}/com.atproto.repo.uploadBlob"
    req = urllib.request.Request(
        url,
        data=raw_bytes,
        method="POST",
        headers={
            "Authorization": f"Bearer {access_jwt}",
            "Content-Type": "image/png",
            "Accept": "application/json",
            "User-Agent": "DeskCheatSheet-Syndicator/2.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
            blob = data.get("blob")
            return blob if isinstance(blob, dict) else None
    except Exception as exc:
        print(f"[Syndicate][Bluesky] Warning: uploadBlob failed ({type(exc).__name__}); posting without thumb.")
        return None


def publish_to_bluesky(
    session: Dict[str, str],
    item: Dict[str, Any],
    timeout: int = 25,
) -> Tuple[bool, Optional[Dict[str, Any]], str]:
    """Publish a Bluesky post with hashtag facets and embedded OG external link card."""
    text, facets = _build_bluesky_post_text_and_facets(item)
    og_path = item.get("og_path")
    thumb_blob = bluesky_upload_blob(session["accessJwt"], og_path) if isinstance(og_path, Path) else None

    external_embed: Dict[str, Any] = {
        "uri": item["canonical_url"],
        "title": _trim_text(item["title"], 140),
        "description": _trim_text(item["description"], 240),
    }
    if thumb_blob:
        external_embed["thumb"] = thumb_blob

    now_iso = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    record: Dict[str, Any] = {
        "$type": "app.bsky.feed.post",
        "text": text,
        "langs": ["en"],
        "facets": facets,
        "embed": {
            "$type": "app.bsky.embed.external",
            "external": external_embed,
        },
        "createdAt": now_iso,
    }
    payload = {
        "repo": session["did"],
        "collection": "app.bsky.feed.post",
        "record": record,
    }
    url = f"{BLUESKY_XRPC_BASE}/com.atproto.repo.createRecord"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {session['accessJwt']}",
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "application/json",
            "User-Agent": "DeskCheatSheet-Syndicator/2.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = int(getattr(resp, "status", resp.getcode()))
            body = json.loads(resp.read().decode("utf-8", errors="replace"))
            uri = str(body.get("uri") or "")
            if status in (200, 201) and uri:
                rkey = uri.rsplit("/", 1)[-1]
                web_url = f"https://bsky.app/profile/{session['handle']}/post/{rkey}"
                return True, {
                    "uri": uri,
                    "cid": str(body.get("cid") or ""),
                    "url": web_url,
                    "has_thumb": bool(thumb_blob),
                    "published_at": _utc_now_iso(),
                }, ""
            return False, None, f"Unexpected Bluesky createRecord HTTP {status}"
    except urllib.error.HTTPError as exc:
        err_text = ""
        try:
            err_text = exc.read().decode("utf-8", errors="replace")[:220]
        except Exception:
            pass
        return False, None, f"Bluesky HTTP {exc.code}: {err_text or exc.reason}"
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return False, None, f"Bluesky network error ({type(exc).__name__})"
    except Exception as exc:
        return False, None, f"Bluesky unexpected error ({type(exc).__name__})"


# ---------------------------------------------------------------------------
# Channel 4: Mastodon (Official REST API, pure stdlib)
# ---------------------------------------------------------------------------

def _normalize_mastodon_instance(raw_instance: str) -> str:
    inst = (raw_instance or "").strip().rstrip("/")
    if not inst:
        return ""
    if not inst.startswith(("http://", "https://")):
        inst = "https://" + inst
    return inst.rstrip("/")


def _build_mastodon_alt_text(item: Dict[str, Any]) -> str:
    """Build accessible English alt-text for the Mastodon OG preview image."""
    kind_label = "free browser tool" if item.get("kind") == "tool" else "cheat sheet"
    title = " ".join(str(item.get("title") or "").split())
    desc = " ".join(str(item.get("description") or "").split())
    alt = f"DeskCheatSheet {kind_label} preview card: {title}."
    if desc:
        alt = f"{alt} {desc}"
    return _trim_text(alt, 450)


def _build_mastodon_status_text(item: Dict[str, Any]) -> str:
    """
    Build concise English Mastodon post text (<= 460 chars) with direct canonical link
    and 3-4 CamelCase hashtags.
    """
    tags = list(
        MASTODON_CATEGORY_TAGS.get(
            item["category"], ["#Productivity", "#DevTools", "#CheatSheet"]
        )
    )[:4]
    tags_line = " ".join(tags)
    url = str(item["canonical_url"]).strip()
    prefix = "Free browser tool: " if item.get("kind") == "tool" else "Desk cheat sheet: "
    cta = (
        "Try it free in your browser (100% client-side):"
        if item.get("kind") == "tool"
        else "Read the copy-ready guide:"
    )

    title_clean = " ".join(str(item["title"]).split())
    desc_clean = " ".join(str(item["description"]).split())

    tail = f"\n\n{cta}\n{url}\n\n{tags_line}"
    budget = MASTODON_MAX_TEXT_CHARS - len(tail)
    if budget < 40:
        tail = f"\n\n{url}\n\n{tags_line}"
        budget = MASTODON_MAX_TEXT_CHARS - len(tail)

    head = f"{prefix}{title_clean}"
    if desc_clean:
        candidate = f"{head}\n\n{desc_clean}"
        if len(candidate) <= budget:
            head = candidate
        else:
            rem = budget - len(head) - 2
            if rem >= 45:
                head = f"{head}\n\n{_trim_text(desc_clean, rem)}"
            else:
                head = _trim_text(head, budget)
    elif len(head) > budget:
        head = _trim_text(head, budget)

    full_text = f"{head}{tail}"
    if len(full_text) > MASTODON_MAX_TEXT_CHARS:
        short_tail = f"\n\n{url}\n\n{tags_line}"
        allowed = max(20, MASTODON_MAX_TEXT_CHARS - len(short_tail))
        full_text = f"{_trim_text(f'{prefix}{title_clean}', allowed)}{short_tail}"
    return full_text


def _encode_multipart_form_data(
    fields: Dict[str, str],
    file_field: str,
    filename: str,
    file_bytes: bytes,
    content_type: str = "image/png",
) -> Tuple[bytes, str]:
    """Encode multipart/form-data request body using Python standard library only."""
    boundary = f"----DeskCheatSheetBoundary{uuid.uuid4().hex}"
    chunks: List[bytes] = []
    for name, value in fields.items():
        chunks.append(f"--{boundary}\r\n".encode("utf-8"))
        chunks.append(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("utf-8"))
        chunks.append(str(value).encode("utf-8"))
        chunks.append(b"\r\n")

    safe_filename = re.sub(r'["\\\r\n]', "_", filename) or "preview.png"
    chunks.append(f"--{boundary}\r\n".encode("utf-8"))
    chunks.append(
        f'Content-Disposition: form-data; name="{file_field}"; filename="{safe_filename}"\r\n'.encode(
            "utf-8"
        )
    )
    chunks.append(f"Content-Type: {content_type}\r\n\r\n".encode("utf-8"))
    chunks.append(file_bytes)
    chunks.append(b"\r\n")
    chunks.append(f"--{boundary}--\r\n".encode("utf-8"))
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


def mastodon_upload_media(
    instance_url: str,
    access_token: str,
    image_path: Path,
    alt_text: str,
    timeout: int = 30,
) -> Tuple[Optional[str], str]:
    """
    Upload horizontal OG PNG preview via POST /api/v2/media (multipart/form-data)
    with mandatory English alt-text. On HTTP 202, polls GET /api/v1/media/<id>
    every ~1.5s up to 15s until processing completes. Never logs access_token.
    """
    candidates: List[Path] = [image_path]
    default_og = DIST_DIR / "og" / "default.png"
    if default_og.is_file() and default_og != image_path:
        candidates.append(default_og)

    chosen: Optional[Path] = None
    raw_bytes: Optional[bytes] = None
    for cand in candidates:
        if not cand.is_file():
            continue
        size = cand.stat().st_size
        if 0 < size <= MASTODON_MAX_MEDIA_BYTES:
            chosen = cand
            raw_bytes = cand.read_bytes()
            break
    if not chosen or not raw_bytes:
        return None, "OG image file missing or exceeds size limit"

    body_bytes, content_type = _encode_multipart_form_data(
        fields={"description": alt_text},
        file_field="file",
        filename=chosen.name,
        file_bytes=raw_bytes,
        content_type="image/png",
    )
    upload_url = f"{instance_url}/api/v2/media"
    req = urllib.request.Request(
        upload_url,
        data=body_bytes,
        method="POST",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": content_type,
            "Accept": "application/json",
            "User-Agent": "DeskCheatSheet-Syndicator/2.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = int(getattr(resp, "status", resp.getcode()))
            payload = json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as exc:
        err_text = ""
        try:
            err_text = exc.read().decode("utf-8", errors="replace")[:220]
        except Exception:
            pass
        return None, f"Mastodon media HTTP {exc.code}: {err_text or exc.reason}"
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return None, f"Mastodon media network error ({type(exc).__name__})"
    except Exception as exc:
        return None, f"Mastodon media error ({type(exc).__name__})"

    media_id = str(payload.get("id") or "").strip()
    if not media_id:
        return None, f"Mastodon media HTTP {status} response missing id"

    if status == 200 and payload.get("url"):
        return media_id, ""

    # HTTP 202 (async processing) — poll GET /api/v1/media/<id> until HTTP 200 (max 15s)
    poll_url = f"{instance_url}/api/v1/media/{media_id}"
    deadline = time.monotonic() + MASTODON_MEDIA_POLL_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        time.sleep(MASTODON_MEDIA_POLL_INTERVAL_SECONDS)
        poll_req = urllib.request.Request(
            poll_url,
            method="GET",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Accept": "application/json",
                "User-Agent": "DeskCheatSheet-Syndicator/2.0",
            },
        )
        try:
            with urllib.request.urlopen(poll_req, timeout=timeout) as poll_resp:
                p_status = int(getattr(poll_resp, "status", poll_resp.getcode()))
                p_body = json.loads(poll_resp.read().decode("utf-8", errors="replace"))
                if p_status == 200 and p_body.get("url"):
                    return media_id, ""
                # HTTP 206 Partial Content indicates Mastodon is still processing
        except urllib.error.HTTPError as exc:
            return None, f"Mastodon media poll HTTP {exc.code}"
        except (urllib.error.URLError, TimeoutError, OSError):
            continue
        except Exception:
            continue

    return None, "Mastodon media processing timed out after 15s"


def publish_to_mastodon(
    instance_url: str,
    access_token: str,
    item: Dict[str, Any],
    timeout: int = 30,
) -> Tuple[bool, Optional[Dict[str, Any]], str]:
    """
    Publish a public English status to Mastodon with attached OG preview image
    and Idempotency-Key header. Never logs access_token.
    """
    status_text = _build_mastodon_status_text(item)
    alt_text = _build_mastodon_alt_text(item)

    media_id: Optional[str] = None
    og_path = item.get("og_path")
    if isinstance(og_path, Path):
        media_id, media_err = mastodon_upload_media(instance_url, access_token, og_path, alt_text)
        if not media_id and media_err:
            print(f"[Syndicate][Mastodon] Warning: media upload skipped for {item['slug']} ({media_err}).")

    payload: Dict[str, Any] = {
        "status": status_text,
        "visibility": "public",
        "language": "en",
    }
    if media_id:
        payload["media_ids"] = [media_id]

    idem_key = str(uuid.uuid5(uuid.NAMESPACE_URL, f"dcs-mastodon:{_today_utc()}:{item['slug']}"))
    url = f"{instance_url}/api/v1/statuses"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "application/json",
            "Idempotency-Key": idem_key,
            "User-Agent": "DeskCheatSheet-Syndicator/2.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = int(getattr(resp, "status", resp.getcode()))
            body = json.loads(resp.read().decode("utf-8", errors="replace"))
            post_url = str(body.get("url") or "").strip()
            if status in (200, 201) and post_url:
                return True, {
                    "id": str(body.get("id") or ""),
                    "url": post_url,
                    "instance": instance_url,
                    "media_id": media_id or "",
                    "has_media": bool(media_id),
                    "published_at": _utc_now_iso(),
                }, ""
            return False, None, f"Unexpected Mastodon status HTTP {status}"
    except urllib.error.HTTPError as exc:
        err_text = ""
        try:
            err_text = exc.read().decode("utf-8", errors="replace")[:220]
        except Exception:
            pass
        return False, None, f"Mastodon HTTP {exc.code}: {err_text or exc.reason}"
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return False, None, f"Mastodon network error ({type(exc).__name__})"
    except Exception as exc:
        return False, None, f"Mastodon unexpected error ({type(exc).__name__})"


# ---------------------------------------------------------------------------
# Summary & CLI Entrypoint
# ---------------------------------------------------------------------------

def _write_github_output(values: Dict[str, Any]) -> None:
    out_path = (os.environ.get("GITHUB_OUTPUT") or "").strip()
    if not out_path:
        return
    try:
        with open(out_path, "a", encoding="utf-8") as fh:
            for k, v in values.items():
                clean_v = str(v).replace("\n", " ").replace("\r", " ")
                fh.write(f"{k}={clean_v}\n")
    except OSError:
        pass


def build_compact_summary(report: Dict[str, Any]) -> str:
    """Build a short Russian 1-line summary for notify_telegram.py technical details."""
    def _fmt(name: str, key: str) -> str:
        ch = report.get(key) or {}
        st = str(ch.get("status") or "unconfigured")
        n = len(ch.get("published") or [])
        if st == "unconfigured":
            return f"{name} (не настроен)"
        if st == "error" and n == 0:
            return f"{name} (ошибка)"
        if st == "quota_reached":
            return f"{name} (лимит/д)"
        if st == "up_to_date":
            return f"{name} (все вышли)"
        if n > 0:
            return f"{name} +{n}"
        return f"{name} 0"

    return " · ".join([
        _fmt("Dev.to", "devto"),
        _fmt("Gists", "gists"),
        _fmt("Bluesky", "bluesky"),
        _fmt("Mastodon", "mastodon"),
    ])


def _record_item(state: Dict[str, Any], item: Dict[str, Any], channel: str, meta: Dict[str, Any]) -> None:
    bucket = "tools" if item.get("kind") == "tool" else "articles"
    entry = state.setdefault(bucket, {}).setdefault(
        item["slug"],
        {
            "title": item["title"],
            "category": item["category"],
            "canonical_url": item["canonical_url"],
        },
    )
    entry[channel] = meta


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Syndicate DeskCheatSheet content to Dev.to, GitHub Gists, Bluesky, and Mastodon."
    )
    parser.add_argument("--site-url", default=os.environ.get("SITE_URL", DEFAULT_SITE_URL))
    parser.add_argument("--state-path", type=Path, default=STATE_PATH)
    parser.add_argument("--report-path", type=Path, default=REPORT_PATH)
    parser.add_argument("--max-devto", type=int, default=DEFAULT_DEVTO_DAILY_LIMIT)
    parser.add_argument("--max-gists", type=int, default=DEFAULT_GIST_DAILY_LIMIT)
    parser.add_argument("--max-bluesky", type=int, default=DEFAULT_BLUESKY_DAILY_LIMIT)
    parser.add_argument("--max-mastodon", type=int, default=DEFAULT_MASTODON_DAILY_LIMIT)
    parser.add_argument("--slugs", nargs="*", help="Optional explicit slugs to target.")
    parser.add_argument("--only", choices=["all", "devto", "gists", "bluesky", "mastodon"], default="all")
    parser.add_argument("--dry-run", action="store_true", help="Preview selected items and payloads without API calls.")
    parser.add_argument("--strict", action="store_true", help="Exit non-zero if any configured channel fails.")
    args = parser.parse_args()

    site_url = (args.site_url or DEFAULT_SITE_URL).rstrip("/")
    tools = load_tools(site_url)
    articles = load_live_articles(site_url)
    all_items: List[Dict[str, Any]] = tools + articles
    state = load_state(args.state_path)

    today = _today_utc()
    today_counts = state.setdefault("daily_counts", {}).setdefault(
        today, {"devto": 0, "gists": 0, "bluesky": 0, "mastodon": 0}
    )
    today_counts.setdefault("mastodon", 0)
    devto_quota = max(0, args.max_devto - int(today_counts.get("devto") or 0))
    gists_quota = max(0, args.max_gists - int(today_counts.get("gists") or 0))
    bsky_quota = max(0, args.max_bluesky - int(today_counts.get("bluesky") or 0))
    masto_quota = max(0, args.max_mastodon - int(today_counts.get("mastodon") or 0))

    devto_key = (os.environ.get("DEVTO_API_KEY") or "").strip()
    gh_token = _resolve_github_token()
    gh_available = bool(gh_token or shutil.which("gh") or shutil.which("gh.cmd") or shutil.which("gh.exe"))
    bsky_handle = (os.environ.get("BLUESKY_HANDLE") or "").strip().lstrip("@")
    bsky_password = (os.environ.get("BLUESKY_APP_PASSWORD") or "").strip()
    masto_instance = _normalize_mastodon_instance(os.environ.get("MASTODON_INSTANCE") or "")
    masto_token = (os.environ.get("MASTODON_ACCESS_TOKEN") or "").strip()

    report: Dict[str, Any] = {
        "generated_at": _utc_now_iso(),
        "date_utc": today,
        "site_url": site_url,
        "devto": {"status": "unconfigured", "published": [], "errors": []},
        "gists": {"status": "unconfigured", "published": [], "errors": []},
        "bluesky": {"status": "unconfigured", "published": [], "errors": []},
        "mastodon": {"status": "unconfigured", "published": [], "errors": []},
    }

    if args.dry_run:
        print(f"[Syndicate] Dry run — live tools: {len(tools)}, articles: {len(articles)}")
        for label, pool, chan, quota in (
            ("Dev.to", articles, "devto", devto_quota),
            ("Gists", all_items, "gists", gists_quota),
            ("Bluesky", all_items, "bluesky", bsky_quota),
            ("Mastodon", all_items, "mastodon", masto_quota),
        ):
            cands = select_candidates(pool, state, chan, quota, args.slugs)
            print(f"[Syndicate] {label} candidates ({len(cands)}/{quota} left today):")
            for it in cands:
                if chan == "gists":
                    rel = match_related_tool(it, tools) if it["kind"] == "article" else None
                    g_desc, g_fn, g_body = build_gist_payload(it, related_tool=rel)
                    print(f"  - [{it['kind']}] {it['slug']} -> {g_fn} ({len(g_body)}c) | {g_desc[:80]}")
                elif chan == "bluesky":
                    txt, fac = _build_bluesky_post_text_and_facets(it)
                    og_sz = it["og_path"].stat().st_size if it["og_path"].is_file() else 0
                    print(f"  - [{it['kind']}] {it['slug']} -> {len(txt)}c, {len(fac)} tags, og={og_sz}B")
                elif chan == "mastodon":
                    txt = _build_mastodon_status_text(it)
                    alt = _build_mastodon_alt_text(it)
                    og_sz = it["og_path"].stat().st_size if it["og_path"].is_file() else 0
                    print(f"  - [{it['kind']}] {it['slug']} -> {len(txt)}c, alt={len(alt)}c, og={og_sz}B")
                else:
                    print(f"  - [{it['kind']}] {it['slug']} -> canonical={it['canonical_url']} tags={_devto_tags(it)}")
        sys.exit(0)

    state_dirty = False
    had_error = False

    # 1. Dev.to
    if args.only in ("all", "devto"):
        if devto_key:
            if devto_quota == 0:
                report["devto"]["status"] = "quota_reached"
                print(f"[Syndicate][Dev.to] Daily limit reached ({today_counts.get('devto', 0)}/{args.max_devto}).")
            else:
                dev_cands = select_candidates(articles, state, "devto", devto_quota, args.slugs)
                if not dev_cands:
                    report["devto"]["status"] = "up_to_date"
                    print("[Syndicate][Dev.to] All live articles are already syndicated.")
                else:
                    report["devto"]["status"] = "ok"
                    for idx, art in enumerate(dev_cands):
                        if idx > 0:
                            time.sleep(3)
                        tool = match_related_tool(art, tools)
                        md_body = build_syndicated_markdown(art, site_url, tool)
                        ok, meta, err = publish_to_devto(devto_key, art, md_body)
                        if ok and meta:
                            _record_item(state, art, "devto", meta)
                            if not meta.get("deduped"):
                                today_counts["devto"] = int(today_counts.get("devto") or 0) + 1
                            state_dirty = True
                            report["devto"]["published"].append(
                                {"slug": art["slug"], "title": art["title"], "url": meta["url"]}
                            )
                            print(f"[Syndicate][Dev.to] Published: {art['slug']} -> {meta['url']}")
                        else:
                            had_error = True
                            report["devto"]["errors"].append(f"{art['slug']}: {err}")
                            print(f"[Syndicate][Dev.to] Error for {art['slug']}: {err}")
                    if report["devto"]["errors"] and not report["devto"]["published"]:
                        report["devto"]["status"] = "error"
        else:
            print("[Syndicate][Dev.to] DEVTO_API_KEY not set — skipping Dev.to.")

    # 2. GitHub Gists
    if args.only in ("all", "gists"):
        if gh_available:
            if gists_quota == 0:
                report["gists"]["status"] = "quota_reached"
                print(f"[Syndicate][Gists] Daily limit reached ({today_counts.get('gists', 0)}/{args.max_gists}).")
            else:
                gist_cands = select_candidates(all_items, state, "gists", gists_quota, args.slugs)
                if not gist_cands:
                    report["gists"]["status"] = "up_to_date"
                    print("[Syndicate][Gists] All live tools and articles already have Gists.")
                else:
                    report["gists"]["status"] = "ok"
                    for idx, item in enumerate(gist_cands):
                        if idx > 0:
                            time.sleep(1.5)
                        rel_tool = match_related_tool(item, tools) if item["kind"] == "article" else None
                        ok, meta, err = publish_to_github_gist(gh_token, item, related_tool=rel_tool)
                        if ok and meta:
                            _record_item(state, item, "gists", meta)
                            today_counts["gists"] = int(today_counts.get("gists") or 0) + 1
                            state_dirty = True
                            report["gists"]["published"].append(
                                {"slug": item["slug"], "title": item["title"], "url": meta["url"], "filename": meta["filename"]}
                            )
                            print(f"[Syndicate][Gists] Published: {item['slug']} ({meta['filename']}) -> {meta['url']}")
                        else:
                            had_error = True
                            report["gists"]["errors"].append(f"{item['slug']}: {err}")
                            print(f"[Syndicate][Gists] Error for {item['slug']}: {err}")
                    if report["gists"]["errors"] and not report["gists"]["published"]:
                        report["gists"]["status"] = "error"
        else:
            print("[Syndicate][Gists] CATALOG_GH_TOKEN not set — skipping GitHub Gists.")

    # 3. Bluesky (AT Protocol API)
    if args.only in ("all", "bluesky"):
        if bsky_handle and bsky_password:
            if bsky_quota == 0:
                report["bluesky"]["status"] = "quota_reached"
                print(f"[Syndicate][Bluesky] Daily limit reached ({today_counts.get('bluesky', 0)}/{args.max_bluesky}).")
            else:
                bsky_cands = select_candidates(all_items, state, "bluesky", bsky_quota, args.slugs)
                if not bsky_cands:
                    report["bluesky"]["status"] = "up_to_date"
                    print("[Syndicate][Bluesky] All live tools and articles are already posted.")
                else:
                    auth_ok, session, auth_err = bluesky_create_session(bsky_handle, bsky_password)
                    if not auth_ok or not session:
                        had_error = True
                        report["bluesky"]["status"] = "error"
                        report["bluesky"]["errors"].append(auth_err)
                        print(f"[Syndicate][Bluesky] Session error: {auth_err}")
                    else:
                        report["bluesky"]["status"] = "ok"
                        for idx, item in enumerate(bsky_cands):
                            if idx > 0:
                                time.sleep(2)
                            ok, meta, err = publish_to_bluesky(session, item)
                            if ok and meta:
                                _record_item(state, item, "bluesky", meta)
                                today_counts["bluesky"] = int(today_counts.get("bluesky") or 0) + 1
                                state_dirty = True
                                report["bluesky"]["published"].append(
                                    {"slug": item["slug"], "title": item["title"], "url": meta["url"], "has_thumb": meta["has_thumb"]}
                                )
                                print(f"[Syndicate][Bluesky] Published: {item['slug']} -> {meta['url']}")
                            else:
                                had_error = True
                                report["bluesky"]["errors"].append(f"{item['slug']}: {err}")
                                print(f"[Syndicate][Bluesky] Error for {item['slug']}: {err}")
                        if report["bluesky"]["errors"] and not report["bluesky"]["published"]:
                            report["bluesky"]["status"] = "error"
        else:
            print("[Syndicate][Bluesky] BLUESKY_HANDLE or BLUESKY_APP_PASSWORD not set — skipping Bluesky.")

    # 4. Mastodon (Official REST API)
    if args.only in ("all", "mastodon"):
        if masto_instance and masto_token:
            if masto_quota == 0:
                report["mastodon"]["status"] = "quota_reached"
                print(
                    f"[Syndicate][Mastodon] Daily limit reached ({today_counts.get('mastodon', 0)}/{args.max_mastodon})."
                )
            else:
                masto_cands = select_candidates(all_items, state, "mastodon", masto_quota, args.slugs)
                if not masto_cands:
                    report["mastodon"]["status"] = "up_to_date"
                    print("[Syndicate][Mastodon] All live tools and articles are already posted.")
                else:
                    report["mastodon"]["status"] = "ok"
                    for idx, item in enumerate(masto_cands):
                        if idx > 0:
                            time.sleep(2)
                        ok, meta, err = publish_to_mastodon(masto_instance, masto_token, item)
                        if ok and meta:
                            _record_item(state, item, "mastodon", meta)
                            today_counts["mastodon"] = int(today_counts.get("mastodon") or 0) + 1
                            state_dirty = True
                            report["mastodon"]["published"].append(
                                {
                                    "slug": item["slug"],
                                    "title": item["title"],
                                    "url": meta["url"],
                                    "has_media": meta["has_media"],
                                }
                            )
                            print(f"[Syndicate][Mastodon] Published: {item['slug']} -> {meta['url']}")
                        else:
                            had_error = True
                            report["mastodon"]["errors"].append(f"{item['slug']}: {err}")
                            print(f"[Syndicate][Mastodon] Error for {item['slug']}: {err}")
                    if report["mastodon"]["errors"] and not report["mastodon"]["published"]:
                        report["mastodon"]["status"] = "error"
        else:
            print("[Syndicate][Mastodon] MASTODON_INSTANCE or MASTODON_ACCESS_TOKEN not set — skipping Mastodon.")

    if state_dirty or not args.state_path.exists():
        save_state(args.state_path, state)

    summary_line = build_compact_summary(report)
    report["summary_ru"] = summary_line
    try:
        args.report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except OSError:
        pass

    _write_github_output(
        {
            "syndication_summary": summary_line,
            "syndication_devto_new": len(report["devto"]["published"]),
            "syndication_gists_new": len(report["gists"]["published"]),
            "syndication_bluesky_new": len(report["bluesky"]["published"]),
            "syndication_mastodon_new": len(report["mastodon"]["published"]),
        }
    )
    print(f"[Syndicate] Summary: {summary_line}")

    if had_error and args.strict:
        sys.exit(1)
    sys.exit(0)


if __name__ == "__main__":
    main()
