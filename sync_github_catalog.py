#!/usr/bin/env python3
"""
Sync DeskCheatSheet interactive tools and built cheat sheets to the public
GitHub catalog repository (Surimat/awesome-desk-cheatsheets).

Uses Python standard library only. Reads `tools_registry.json` and live built
articles from `dist/`, generates a clean English Awesome-style `README.md` with
canonical links to https://deskcheatsheet.pages.dev/, and pushes updates via
the GitHub Contents REST API (skipping commits when content is unchanged).

Never fails CI/CD on transient network errors by default (exits 0 unless --strict).
Never logs or prints tokens.
"""

from __future__ import annotations

import argparse
import base64
import datetime
import hashlib
import html as html_lib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

BASE_DIR = Path(__file__).resolve().parent
DIST_DIR = BASE_DIR / "dist"
CONTENT_DIR = BASE_DIR / "content"
TOOLS_REGISTRY_PATH = BASE_DIR / "tools_registry.json"

DEFAULT_SITE_URL = "https://deskcheatsheet.pages.dev"
DEFAULT_TARGET_REPO = "Surimat/awesome-desk-cheatsheets"

CATEGORY_ORDER: List[Tuple[str, str, str]] = [
    ("excel", "Excel Formulas", "Copy-ready syntax tables, examples, and fixes for XLOOKUP, INDEX MATCH, SUMIFS, IF/IFS, dynamic arrays, and text cleaning."),
    ("google-sheets", "Google Sheets", "Practical Google Sheets reference for QUERY, IMPORTRANGE, ARRAYFORMULA, REGEXEXTRACT, and formula troubleshooting."),
    ("windows-11", "Windows 11 Fixes & PowerShell", "Safe PowerShell, Command Prompt, and Settings fixes for Update error codes, frozen taskbars, high RAM/CPU, Wi-Fi, Bluetooth, and audio."),
    ("sql-regex", "SQL & Regex", "Instant reference for SQL JOINs, window functions, CTEs, query debugging, and copy-paste regular expressions."),
    ("dev-tools", "VS Code & Terminal", "Fast keyboard shortcuts for VS Code plus safe one-liners for Git, Bash, PowerShell, SSH, Docker, chmod, and cron."),
    ("ai-prompts", "Workplace AI Prompts", "Structured, anti-fluff prompt templates for Excel analysis, SQL debugging, slide decks, emails, meeting notes, SOPs, and research briefs."),
]

TOOL_GROUP_LABELS: Dict[str, str] = {
    "excel": "Excel",
    "google-sheets": "Google Sheets",
    "windows-11": "Windows 11",
    "sql-regex": "SQL & Regex",
    "dev-tools": "VS Code & Terminal",
    "ai-prompts": "AI Prompts",
}

RSS_FEEDS_INFO: List[Tuple[str, str, str]] = [
    ("Excel RSS Feed", "/rss/excel.xml", "Excel formulas and interactive spreadsheet tools"),
    ("Google Sheets RSS Feed", "/rss/sheets.xml", "Google Sheets QUERY guides and builders"),
    ("Windows 11 RSS Feed", "/rss/windows.xml", "Windows 11 troubleshooting guides and PC calculators"),
    ("SQL & Regex RSS Feed", "/rss/sql.xml", "SQL query patterns, regex references, and helpers"),
    ("VS Code & Terminal RSS Feed", "/rss/devtools.xml", "Developer shortcuts, Bash/PowerShell guides, and CLI tools"),
    ("AI Prompts RSS Feed", "/rss/ai.xml", "Workplace AI prompt templates and token calculators"),
]


def _clean_text(value: Any) -> str:
    text = html_lib.unescape(str(value or ""))
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _md_escape_cell(text: str) -> str:
    return _clean_text(text).replace("|", "\\|")


def _extract_meta_from_html(html_text: str) -> Tuple[str, str, str]:
    """Extract (title, description, category_slug) from a built dist HTML page."""
    title = ""
    h1_m = re.search(r"<h1[^>]*>(.*?)</h1>", html_text, flags=re.IGNORECASE | re.DOTALL)
    if h1_m:
        title = _clean_text(re.sub(r"<[^>]+>", "", h1_m.group(1)))
    if not title:
        t_m = re.search(r"<title[^>]*>(.*?)</title>", html_text, flags=re.IGNORECASE | re.DOTALL)
        if t_m:
            title = _clean_text(re.sub(r"\s*[|\u2014-]\s*DeskCheatSheet.*$", "", t_m.group(1)))

    description = ""
    d_m = re.search(
        r'<meta\s+name=["\']description["\']\s+content=["\']([^"\']*)["\']',
        html_text,
        flags=re.IGNORECASE,
    )
    if not d_m:
        d_m = re.search(
            r'<meta\s+content=["\']([^"\']*)["\']\s+name=["\']description["\']',
            html_text,
            flags=re.IGNORECASE,
        )
    if d_m:
        description = _clean_text(d_m.group(1))

    category = ""
    cat_m = re.search(
        r'class=["\'][^"\']*badge--([a-z0-9-]+)[^"\']*["\']',
        html_text,
        flags=re.IGNORECASE,
    )
    if cat_m:
        category = cat_m.group(1).strip().lower()

    return title, description, category


def _load_content_descriptions() -> Dict[str, Dict[str, str]]:
    """Read optional frontmatter descriptions/categories from content/**/*.md keyed by slug."""
    meta_map: Dict[str, Dict[str, str]] = {}
    if not CONTENT_DIR.exists():
        return meta_map
    for md_path in sorted(CONTENT_DIR.rglob("*.md")):
        try:
            raw = md_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        lines = raw.replace("\r\n", "\n").split("\n")
        if not lines or lines[0].strip() != "---":
            continue
        end_idx = None
        for idx in range(1, min(len(lines), 80)):
            if lines[idx].strip() == "---":
                end_idx = idx
                break
        if end_idx is None:
            continue
        fm: Dict[str, str] = {}
        for line in lines[1:end_idx]:
            if ":" in line and not line.lstrip().startswith("- "):
                k, v = line.split(":", 1)
                fm[k.strip()] = v.strip().strip('"').strip("'")
        slug = fm.get("slug") or md_path.stem
        meta_map[slug] = {
            "title": _clean_text(fm.get("title", "")),
            "description": _clean_text(fm.get("description", "")),
            "category": (fm.get("category") or md_path.parent.name).strip().lower(),
            "date": fm.get("date", ""),
        }
    return meta_map


def load_tools(dist_dir: Path) -> List[Dict[str, Any]]:
    """Load interactive tools from tools_registry.json, verifying built URLs."""
    if not TOOLS_REGISTRY_PATH.exists():
        return []
    raw = json.loads(TOOLS_REGISTRY_PATH.read_text(encoding="utf-8"))
    entries = raw.get("tools", []) if isinstance(raw, dict) else (raw if isinstance(raw, list) else [])

    tools: List[Dict[str, Any]] = []
    seen: set[str] = set()
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        slug = str(entry.get("slug") or "").strip()
        if not slug or slug in seen:
            continue
        seen.add(slug)
        url_path = str(entry.get("url") or f"/calculators/{slug}/").strip()
        if not url_path.startswith("/"):
            url_path = "/" + url_path
        built_html = dist_dir / url_path.strip("/") / "index.html"
        if dist_dir.exists() and not built_html.exists():
            # Skip drafts that have not been built into dist/
            continue
        topic_cat = str(entry.get("topic_category") or "excel").strip().lower()
        tools.append(
            {
                "slug": slug,
                "title": _clean_text(entry.get("title") or slug.replace("-", " ").title()),
                "url": url_path,
                "topic_category": topic_cat,
                "category_label": TOOL_GROUP_LABELS.get(topic_cat, "Tools"),
                "description": _clean_text(entry.get("description") or ""),
                "date": str(entry.get("date") or ""),
            }
        )

    cat_rank = {slug: idx for idx, (slug, _, _) in enumerate(CATEGORY_ORDER)}
    tools.sort(key=lambda t: (cat_rank.get(t["topic_category"], 99), t["title"].lower()))
    return tools


def load_dist_articles(dist_dir: Path) -> List[Dict[str, Any]]:
    """Discover all live built cheat sheet articles directly from dist/articles/."""
    articles_dir = dist_dir / "articles"
    if not articles_dir.exists():
        return []

    search_by_url: Dict[str, Dict[str, Any]] = {}
    search_index_path = dist_dir / "search-index.json"
    if search_index_path.exists():
        try:
            idx_data = json.loads(search_index_path.read_text(encoding="utf-8"))
            if isinstance(idx_data, list):
                for item in idx_data:
                    if isinstance(item, dict) and item.get("url"):
                        search_by_url[str(item["url"])] = item
        except (OSError, json.JSONDecodeError):
            pass

    content_meta = _load_content_descriptions()
    valid_cats = {slug for slug, _, _ in CATEGORY_ORDER}
    articles: List[Dict[str, Any]] = []

    for sub in sorted(articles_dir.iterdir()):
        if not sub.is_dir():
            continue
        index_html = sub / "index.html"
        if not index_html.is_file():
            continue
        slug = sub.name
        url_path = f"/articles/{slug}/"
        html_text = index_html.read_text(encoding="utf-8", errors="replace")
        h_title, h_desc, h_cat = _extract_meta_from_html(html_text)
        s_meta = search_by_url.get(url_path, {})
        c_meta = content_meta.get(slug, {})

        title = _clean_text(s_meta.get("title") or h_title or c_meta.get("title") or slug.replace("-", " ").title())
        description = _clean_text(h_desc or c_meta.get("description") or f"Practical cheat sheet: {title}")
        category = str(s_meta.get("category") or h_cat or c_meta.get("category") or "excel").strip().lower()
        if category not in valid_cats:
            category = "excel"

        articles.append(
            {
                "slug": slug,
                "title": title,
                "url": url_path,
                "category": category,
                "description": description,
                "reading_time": _clean_text(s_meta.get("reading_time") or ""),
            }
        )

    cat_rank = {slug: idx for idx, (slug, _, _) in enumerate(CATEGORY_ORDER)}
    articles.sort(key=lambda a: (cat_rank.get(a["category"], 99), a["title"].lower()))
    return articles


def generate_readme(
    site_url: str,
    tools: List[Dict[str, Any]],
    articles: List[Dict[str, Any]],
) -> Tuple[str, str]:
    """
    Build the Awesome-style English README.md and return (full_markdown, content_hash).
    The content hash excludes the footer sync date so unchanged catalogs avoid empty commits.
    """
    base = site_url.rstrip("/")
    active_cats = len({a["category"] for a in articles} | {t["topic_category"] for t in tools})

    lines: List[str] = [
        "# Awesome Desk Cheat Sheets & Free Browser Tools",
        "",
        "> Curated, automatically updated index of free browser-based utilities and zero-fluff desk cheat sheets from [**DeskCheatSheet**](https://deskcheatsheet.pages.dev/) covering Excel formulas, Google Sheets, Windows 11 PowerShell fixes, SQL & Regex, VS Code & Terminal, and practical workplace AI prompts.",
        "",
        f"**Live Directory:** [{base}/]({base}/) · **{len(tools)} Interactive Tools** · **{len(articles)} Copy-Paste Cheat Sheets** · **{active_cats} Categories** · **100% Client-Side (No Login Required)**",
        "",
        "## Contents",
        "",
        "- [Free Browser-Based Interactive Tools](#free-browser-based-interactive-tools)",
    ]

    for cat_slug, cat_title, _ in CATEGORY_ORDER:
        cat_articles = [a for a in articles if a["category"] == cat_slug]
        if cat_articles:
            anchor = re.sub(r"[^a-z0-9\s-]", "", cat_title.lower()).strip()
            anchor = re.sub(r"\s+", "-", anchor)
            lines.append(f"- [{cat_title} ({len(cat_articles)})](#{anchor})")

    lines.extend(
        [
            "- [RSS Feeds, Sitemap & LLM Index](#rss-feeds-sitemap--llm-index)",
            "",
            "---",
            "",
            "## Free Browser-Based Interactive Tools",
            "",
            f"All utilities on [DeskCheatSheet Tools]({base}/calculators/) run locally in your browser with vanilla JavaScript, instant copy-to-clipboard output, and zero external tracking cookies.",
            "",
            "| Tool | Category | What It Does |",
            "| :--- | :--- | :--- |",
        ]
    )

    for tool in tools:
        t_url = f"{base}{tool['url']}"
        t_title = _md_escape_cell(tool["title"])
        t_cat = _md_escape_cell(tool["category_label"])
        t_desc = _md_escape_cell(tool["description"])
        lines.append(f"| [**{t_title}**]({t_url}) | `{t_cat}` | {t_desc} |")

    for cat_slug, cat_title, cat_intro in CATEGORY_ORDER:
        cat_articles = [a for a in articles if a["category"] == cat_slug]
        if not cat_articles:
            continue
        lines.extend(
            [
                "",
                f"## {cat_title}",
                "",
                f"_{cat_intro}_ — [Browse all {cat_title} guides]({base}/{cat_slug}/)",
                "",
            ]
        )
        for art in cat_articles:
            a_url = f"{base}{art['url']}"
            lines.append(f"- [**{art['title']}**]({a_url}) — {art['description']}")

    lines.extend(
        [
            "",
            "---",
            "",
            "## RSS Feeds, Sitemap & LLM Index",
            "",
            f"- [**Full Interactive Tools Directory**]({base}/calculators/) — Browse and filter all free browser calculators and builders.",
            f"- [**llms.txt (AI / LLM Index)**]({base}/llms.txt) — Clean Markdown index of every DeskCheatSheet tool and cheat sheet.",
            f"- [**XML Sitemap**]({base}/sitemap.xml) — Complete list of canonical URLs.",
        ]
    )
    for label, path, desc in RSS_FEEDS_INFO:
        lines.append(f"- [**{label}**]({base}{path}) — {desc}.")

    body_text = "\n".join(lines).strip() + "\n"
    content_hash = hashlib.sha256(body_text.encode("utf-8")).hexdigest()[:16]
    today_utc = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")

    footer = (
        "\n---\n\n"
        f"_Automatically synced from [DeskCheatSheet]({base}/) on {today_utc} (UTC). "
        "Have a formula, PowerShell one-liner, or browser tool idea? "
        f"[Submit a request]({base}/contact/)._\n"
        f"<!-- deskcheatsheet-catalog-hash:{content_hash} -->\n"
    )
    return body_text + footer, content_hash


def _extract_catalog_hash(readme_text: str) -> str:
    m = re.search(r"<!--\s*deskcheatsheet-catalog-hash:([0-9a-f]{16})\s*-->", readme_text)
    return m.group(1) if m else ""


def _resolve_github_token() -> str:
    for var in ("CATALOG_GH_TOKEN", "GH_TOKEN", "GITHUB_TOKEN"):
        val = (os.environ.get(var) or "").strip()
        if val:
            return val
    return ""


def _github_api_request(
    method: str,
    endpoint_path: str,
    token: str,
    payload: Optional[Dict[str, Any]] = None,
    timeout: int = 25,
) -> Tuple[int, Optional[Dict[str, Any]], str]:
    """Call GitHub REST API using urllib with token auth, or fallback to `gh api` locally."""
    clean_path = endpoint_path.lstrip("/")
    if token:
        url = f"https://api.github.com/{clean_path}"
        data_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(
            url,
            data=data_bytes,
            method=method.upper(),
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "Content-Type": "application/json; charset=utf-8",
                "User-Agent": "DeskCheatSheet-CatalogSync/1.0",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                status = int(getattr(resp, "status", resp.getcode()))
                raw = resp.read().decode("utf-8", errors="replace")
                return status, json.loads(raw) if raw.strip() else {}, ""
        except urllib.error.HTTPError as exc:
            err_body = ""
            try:
                err_body = exc.read().decode("utf-8", errors="replace")[:300]
            except Exception:
                pass
            return int(exc.code), None, err_body or str(exc.reason)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            return 0, None, f"{type(exc).__name__}: {exc}"

    # Local fallback via authenticated `gh api` CLI (never logs or echoes token)
    gh_bin = shutil.which("gh") or shutil.which("gh.cmd") or shutil.which("gh.exe")
    if not gh_bin:
        return 0, None, "gh CLI unavailable (not found on PATH)"
    cmd = [gh_bin, "api", clean_path, "-X", method.upper(), "-H", "Accept: application/vnd.github+json"]
    stdin_data: Optional[str] = None
    if payload is not None:
        cmd.extend(["--input", "-"])
        stdin_data = json.dumps(payload, ensure_ascii=False)
    try:
        proc = subprocess.run(
            cmd,
            input=stdin_data,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return 0, None, f"gh CLI unavailable ({type(exc).__name__})"

    if proc.returncode == 0:
        out = proc.stdout.strip()
        try:
            return 200, json.loads(out) if out else {}, ""
        except json.JSONDecodeError:
            return 200, {}, ""
    stderr = (proc.stderr or proc.stdout or "").strip()
    if "HTTP 404" in stderr or '"status": "404"' in stderr or "Not Found" in stderr:
        return 404, None, stderr[:300]
    m_code = re.search(r"HTTP\s+(\d{3})", stderr)
    return int(m_code.group(1)) if m_code else 500, None, stderr[:300]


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


def sync_readme_to_github(
    target_repo: str,
    readme_text: str,
    content_hash: str,
    tools_count: int,
    articles_count: int,
) -> Tuple[str, str]:
    """Push README.md to target_repo via Contents API if content hash changed."""
    token = _resolve_github_token()
    endpoint = f"repos/{target_repo}/contents/README.md"

    status, existing, err = _github_api_request("GET", endpoint, token)
    existing_sha: Optional[str] = None
    if status == 200 and isinstance(existing, dict):
        existing_sha = str(existing.get("sha") or "") or None
        raw_b64 = str(existing.get("content") or "").replace("\n", "")
        if raw_b64:
            try:
                current_text = base64.b64decode(raw_b64).decode("utf-8", errors="replace")
                if _extract_catalog_hash(current_text) == content_hash:
                    return "unchanged", f"Catalog README.md already up to date ({tools_count} tools, {articles_count} cheat sheets)."
            except Exception:
                pass
    elif status not in (404,):
        return "error", f"Failed to read {target_repo}/README.md (HTTP {status}): {err[:180]}"

    encoded = base64.b64encode(readme_text.encode("utf-8")).decode("ascii")
    commit_msg = f"docs(catalog): sync {tools_count} tools and {articles_count} cheat sheets"
    put_payload: Dict[str, Any] = {
        "message": commit_msg,
        "content": encoded,
    }
    if existing_sha:
        put_payload["sha"] = existing_sha

    put_status, put_resp, put_err = _github_api_request("PUT", endpoint, token, payload=put_payload)
    if put_status in (200, 201):
        commit_sha = str(((put_resp or {}).get("commit") or {}).get("sha") or "")[:7]
        return "updated", f"Synced {target_repo}/README.md ({tools_count} tools, {articles_count} cheat sheets, commit {commit_sha or 'ok'})."
    return "error", f"Failed to update {target_repo}/README.md (HTTP {put_status}): {put_err[:180]}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync DeskCheatSheet catalog README.md to GitHub.")
    parser.add_argument("--repo", default=os.environ.get("CATALOG_GITHUB_REPO", DEFAULT_TARGET_REPO))
    parser.add_argument("--site-url", default=os.environ.get("SITE_URL", DEFAULT_SITE_URL))
    parser.add_argument("--dist-dir", type=Path, default=DIST_DIR)
    parser.add_argument("--dry-run", action="store_true", help="Print generated README.md without pushing.")
    parser.add_argument("--strict", action="store_true", help="Exit with non-zero code on sync failure.")
    args = parser.parse_args()

    tools = load_tools(args.dist_dir)
    articles = load_dist_articles(args.dist_dir)
    readme_text, content_hash = generate_readme(args.site_url, tools, articles)

    if args.dry_run:
        print(readme_text)
        print(f"[CatalogSync] Dry run complete: {len(tools)} tools, {len(articles)} articles, hash={content_hash}")
        sys.exit(0)

    status, message = sync_readme_to_github(
        target_repo=args.repo,
        readme_text=readme_text,
        content_hash=content_hash,
        tools_count=len(tools),
        articles_count=len(articles),
    )
    print(f"[CatalogSync] {status.upper()}: {message}")
    _write_github_output(
        {
            "catalog_status": status,
            "catalog_tools": len(tools),
            "catalog_articles": len(articles),
        }
    )

    if status == "error" and args.strict:
        sys.exit(1)
    sys.exit(0)


if __name__ == "__main__":
    main()
