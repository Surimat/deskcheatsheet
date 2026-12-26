#!/usr/bin/env python3
"""
Auto-syndicate top DeskCheatSheet articles to Dev.to and Hashnode with strict
canonical_url / originalArticleURL pointing back to https://deskcheatsheet.pages.dev/.

Uses Python standard library only (urllib, json, re, datetime, etc.).
Tracks syndicated slugs and daily quotas in `syndicated_articles.json` to publish
up to 2 new articles per UTC day per platform, with OG cover images and a closing
link to the matching interactive browser tool on deskcheatsheet.pages.dev.

Secrets are read strictly from environment variables:
  - DEVTO_API_KEY
  - HASHNODE_TOKEN
  - HASHNODE_PUBLICATION_ID

Never prints or logs API keys/tokens. Exits 0 on transient API/network issues
unless --strict is passed.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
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
HASHNODE_GQL_URL = "https://gql-beta.hashnode.com/"
DEFAULT_DAILY_LIMIT = 2

# Dev.to allows max 4 tags, lowercase alphanumeric only (no hyphens/spaces)
DEVTO_CATEGORY_TAGS: Dict[str, List[str]] = {
    "excel": ["excel", "spreadsheets", "productivity", "cheatsheet"],
    "google-sheets": ["googlesheets", "spreadsheets", "productivity", "cheatsheet"],
    "windows-11": ["windows", "powershell", "productivity", "tutorial"],
    "sql-regex": ["sql", "database", "cheatsheet", "tutorial"],
    "dev-tools": ["vscode", "devtools", "productivity", "cheatsheet"],
    "ai-prompts": ["ai", "promptengineering", "productivity", "cheatsheet"],
}

HASHNODE_CATEGORY_TAGS: Dict[str, List[Dict[str, str]]] = {
    "excel": [
        {"slug": "excel", "name": "Excel"},
        {"slug": "productivity", "name": "Productivity"},
        {"slug": "cheatsheet", "name": "Cheat Sheet"},
        {"slug": "tutorial", "name": "Tutorial"},
    ],
    "google-sheets": [
        {"slug": "google-sheets", "name": "Google Sheets"},
        {"slug": "productivity", "name": "Productivity"},
        {"slug": "cheatsheet", "name": "Cheat Sheet"},
        {"slug": "tutorial", "name": "Tutorial"},
    ],
    "windows-11": [
        {"slug": "windows", "name": "Windows"},
        {"slug": "powershell", "name": "PowerShell"},
        {"slug": "productivity", "name": "Productivity"},
        {"slug": "tutorial", "name": "Tutorial"},
    ],
    "sql-regex": [
        {"slug": "sql", "name": "SQL"},
        {"slug": "databases", "name": "Databases"},
        {"slug": "cheatsheet", "name": "Cheat Sheet"},
        {"slug": "programming", "name": "Programming"},
    ],
    "dev-tools": [
        {"slug": "vscode", "name": "VS Code"},
        {"slug": "developer-tools", "name": "Developer Tools"},
        {"slug": "productivity", "name": "Productivity"},
        {"slug": "cheatsheet", "name": "Cheat Sheet"},
    ],
    "ai-prompts": [
        {"slug": "ai", "name": "AI"},
        {"slug": "prompt-engineering", "name": "Prompt Engineering"},
        {"slug": "productivity", "name": "Productivity"},
        {"slug": "cheatsheet", "name": "Cheat Sheet"},
    ],
}

HASHNODE_FALLBACK_TAGS: List[Dict[str, str]] = [
    {"slug": "productivity", "name": "Productivity"},
    {"slug": "tutorial", "name": "Tutorial"},
]

# Slight affinity boost for developer-heavy topics on Dev.to & Hashnode
CATEGORY_PRIORITY_BOOST: Dict[str, int] = {
    "sql-regex": 25,
    "dev-tools": 25,
    "windows-11": 18,
    "excel": 16,
    "google-sheets": 15,
    "ai-prompts": 14,
}

CTA_STOPWORDS: Set[str] = {
    "a", "an", "and", "are", "as", "at", "be", "by", "cheat", "complete", "desk", "do",
    "excel", "fast", "fix", "fixes", "for", "free", "from", "guide", "how", "in", "into",
    "is", "it", "of", "on", "online", "or", "practical", "prompt", "prompts", "reference",
    "sheet", "sheets", "step", "the", "to", "tool", "tools", "using", "windows", "11",
    "with", "work", "workplace", "your", "ai", "calculator", "formula", "formulas",
}

HASHNODE_PUBLISH_MUTATION = """
mutation PublishPost($input: PublishPostInput!) {
  publishPost(input: $input) {
    post {
      id
      title
      slug
      url
    }
  }
}
""".strip()


def _utc_now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _today_utc() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")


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


def load_tools() -> List[Dict[str, Any]]:
    if not TOOLS_REGISTRY_PATH.exists():
        return []
    try:
        raw = json.loads(TOOLS_REGISTRY_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    entries = raw.get("tools", []) if isinstance(raw, dict) else (raw if isinstance(raw, list) else [])
    return [e for e in entries if isinstance(e, dict) and e.get("slug")]


FALLBACK_TOOL_SLUG: Dict[str, str] = {
    "google-sheets": "vlookup-to-xlookup-converter",
    "sql-regex": "list-to-csv-cleaner",
    "dev-tools": "windows-11-repair-script-builder",
}


def match_related_tool(article: Dict[str, Any], tools: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Find the best interactive tool on deskcheatsheet.pages.dev for this article."""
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
        kw = tool.get("keywords", "")
        if isinstance(kw, list):
            kw = " ".join(str(k) for k in kw)
        t_all = t_slug_tokens | _tokenize(tool.get("title", "")) | _tokenize(kw) | _tokenize(tool.get("description", ""))
        score = len(art_slug_tokens & t_slug_tokens) * 4 + len(art_tokens & t_all)
        if score > best_score:
            best_score = score
            best_tool = tool

    if best_score == 0:
        return candidates[digest % len(candidates)]
    return best_tool


def load_live_articles(site_url: str) -> List[Dict[str, Any]]:
    """Load markdown articles from content/ that have been built into dist/articles/."""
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

        # Only syndicate pages that are actually built and deployed in dist/
        if DIST_DIR.exists() and not (DIST_DIR / "articles" / slug / "index.html").is_file():
            continue

        title = str(meta.get("title") or slug.replace("-", " ").title()).strip()
        category = str(meta.get("category") or md_path.parent.name).strip().lower()
        description = str(meta.get("description") or f"Practical cheat sheet: {title}").strip()
        date_str = str(meta.get("date") or "2026-01-01").strip()
        kw_raw = meta.get("keywords", "")
        keywords = " ".join(kw_raw) if isinstance(kw_raw, list) else str(kw_raw)

        og_file = DIST_DIR / "og" / f"{slug}.png"
        cover_image = f"{base}/og/{slug}.png" if og_file.is_file() else f"{base}/og/default.png"
        canonical_url = f"{base}/articles/{slug}/"

        word_count = len(re.findall(r"\b\w+\b", body))
        has_code = "```" in body
        has_table = "| ---" in body or "|:---" in body or "| :---" in body or "|---" in body

        articles.append(
            {
                "slug": slug,
                "title": title,
                "category": category,
                "description": description,
                "date": date_str,
                "keywords": keywords,
                "body": body,
                "canonical_url": canonical_url,
                "cover_image": cover_image,
                "word_count": word_count,
                "has_code": has_code,
                "has_table": has_table,
            }
        )

    return articles


def _rewrite_relative_links(markdown_body: str, site_url: str) -> str:
    """Convert root-relative Markdown links (/...) to absolute https://deskcheatsheet.pages.dev/... links."""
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
    """Prepare clean English Markdown body with absolute links and a closing interactive tool CTA."""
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


def _hashnode_tags(article: Dict[str, Any]) -> List[Dict[str, str]]:
    cat = article["category"]
    return list(HASHNODE_CATEGORY_TAGS.get(cat, HASHNODE_FALLBACK_TAGS))[:4]


def _article_rank_key(article: Dict[str, Any]) -> Tuple[int, str, int, str]:
    """Higher tuple = better candidate for Dev.to / Hashnode syndication."""
    quality_score = CATEGORY_PRIORITY_BOOST.get(article["category"], 10)
    if article["word_count"] >= 700:
        quality_score += 10
    if article["has_code"]:
        quality_score += 8
    if article["has_table"]:
        quality_score += 6
    return (quality_score, article["date"], article["word_count"], article["slug"])


def select_candidates(
    articles: List[Dict[str, Any]],
    state: Dict[str, Any],
    platform: str,
    limit: int,
    specific_slugs: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """Select up to `limit` best unsyndicated articles for `platform`, favoring category diversity."""
    if limit <= 0:
        return []
    tracked = state.get("articles") or {}
    unsyndicated = [
        a for a in articles if not (isinstance(tracked.get(a["slug"]), dict) and tracked[a["slug"]].get(platform))
    ]
    if specific_slugs:
        wanted = [s.strip() for s in specific_slugs if s.strip()]
        by_slug = {a["slug"]: a for a in unsyndicated}
        return [by_slug[s] for s in wanted if s in by_slug][:limit]

    ranked = sorted(unsyndicated, key=_article_rank_key, reverse=True)
    if len(ranked) <= 1 or limit == 1:
        return ranked[:limit]

    # Pick diverse categories first so we don't post two identical topics in one day
    chosen: List[Dict[str, Any]] = []
    used_cats: Set[str] = set()
    for art in ranked:
        if len(chosen) >= limit:
            break
        if art["category"] not in used_cats:
            chosen.append(art)
            used_cats.add(art["category"])
    for art in ranked:
        if len(chosen) >= limit:
            break
        if art not in chosen:
            chosen.append(art)
    return chosen


def load_state(state_path: Path) -> Dict[str, Any]:
    if state_path.exists():
        try:
            data = json.loads(state_path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("version", 1)
                data.setdefault("daily_counts", {})
                data.setdefault("articles", {})
                return data
        except (OSError, json.JSONDecodeError):
            pass
    return {
        "version": 1,
        "updated_at": "",
        "daily_counts": {},
        "articles": {},
    }


def save_state(state_path: Path, state: Dict[str, Any]) -> None:
    state["updated_at"] = _utc_now_iso()
    # Keep daily_counts tidy (last 30 days)
    dc = state.get("daily_counts") or {}
    if isinstance(dc, dict) and len(dc) > 30:
        for old_key in sorted(dc.keys())[:-30]:
            dc.pop(old_key, None)
    state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _find_existing_devto_by_canonical(api_key: str, canonical_url: str, timeout: int = 20) -> Optional[Dict[str, Any]]:
    req = urllib.request.Request(
        DEVTO_ME_URL,
        method="GET",
        headers={
            "api-key": api_key,
            "Accept": "application/vnd.forem.api-v1+json",
            "User-Agent": "DeskCheatSheet-Syndicator/1.0",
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
    """Publish a single article to Dev.to via REST API. Never logs api_key."""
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
            "User-Agent": "DeskCheatSheet-Syndicator/1.0",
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


def _hashnode_graphql_post(
    token: str,
    variables: Dict[str, Any],
    timeout: int = 30,
) -> Tuple[int, Optional[Dict[str, Any]], str]:
    payload = json.dumps(
        {"query": HASHNODE_PUBLISH_MUTATION, "variables": variables},
        ensure_ascii=False,
    ).encode("utf-8")
    auth_header = token if token.lower().startswith("bearer ") else f"Bearer {token}"
    req = urllib.request.Request(
        HASHNODE_GQL_URL,
        data=payload,
        method="POST",
        headers={
            "Authorization": auth_header,
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "application/json",
            "User-Agent": "DeskCheatSheet-Syndicator/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = int(getattr(resp, "status", resp.getcode()))
            body = json.loads(resp.read().decode("utf-8", errors="replace"))
            return status, body, ""
    except urllib.error.HTTPError as exc:
        err_text = ""
        try:
            err_text = exc.read().decode("utf-8", errors="replace")[:260]
        except Exception:
            pass
        return int(exc.code), None, err_text or str(exc.reason)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return 0, None, f"Hashnode network error ({type(exc).__name__})"
    except Exception as exc:
        return 0, None, f"Hashnode unexpected error ({type(exc).__name__})"


def publish_to_hashnode(
    token: str,
    publication_id: str,
    article: Dict[str, Any],
    markdown_body: str,
    timeout: int = 30,
) -> Tuple[bool, Optional[Dict[str, Any]], str]:
    """Publish a single article to Hashnode via GraphQL publishPost mutation. Never logs token."""
    base_input: Dict[str, Any] = {
        "publicationId": publication_id,
        "title": article["title"][:250],
        "subtitle": article["description"][:240],
        "slug": article["slug"][:200],
        "contentMarkdown": markdown_body,
        "originalArticleURL": article["canonical_url"],
        "coverImage": article["cover_image"],
        "ogImage": article["cover_image"],
        "tags": _hashnode_tags(article),
        "metaTitle": article["title"][:70],
        "metaDescription": article["description"][:155],
    }

    status, body, err = _hashnode_graphql_post(token, {"input": base_input}, timeout=timeout)
    if status == 200 and isinstance(body, dict) and not body.get("errors"):
        post = ((body.get("data") or {}).get("publishPost") or {}).get("post") or {}
        if post.get("url"):
            return True, {
                "id": post.get("id"),
                "slug": post.get("slug"),
                "url": str(post.get("url")),
                "published_at": _utc_now_iso(),
            }, ""

    gql_errors = (body or {}).get("errors") if isinstance(body, dict) else None
    err_msg = ""
    err_code = ""
    if gql_errors and isinstance(gql_errors, list):
        first_err = gql_errors[0] or {}
        err_msg = str(first_err.get("message") or "GraphQL error")
        err_code = str((first_err.get("extensions") or {}).get("code") or "")
        if err_code == "FORBIDDEN" or "pro plan" in err_msg.lower():
            return False, None, "PRO_REQUIRED: " + err_msg[:200]
        if "tag" in err_msg.lower():
            retry_input = dict(base_input)
            retry_input["tags"] = HASHNODE_FALLBACK_TAGS
            r_status, r_body, r_err = _hashnode_graphql_post(token, {"input": retry_input}, timeout=timeout)
            if r_status == 200 and isinstance(r_body, dict) and not r_body.get("errors"):
                post = ((r_body.get("data") or {}).get("publishPost") or {}).get("post") or {}
                if post.get("url"):
                    return True, {
                        "id": post.get("id"),
                        "slug": post.get("slug"),
                        "url": str(post.get("url")),
                        "published_at": _utc_now_iso(),
                    }, ""
            if isinstance(r_body, dict) and r_body.get("errors"):
                err_msg = str((r_body["errors"][0] or {}).get("message") or err_msg)
            elif r_err:
                err_msg = r_err

    detail = err_msg or err or f"HTTP {status}"
    return False, None, f"Hashnode error: {detail[:220]}"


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


def build_compact_summary(summary: Dict[str, Any]) -> str:
    """Build a short Russian 1-line summary for notify_telegram.py technical details."""
    dev_st = summary["devto"]["status"]
    hn_st = summary["hashnode"]["status"]
    dev_n = len(summary["devto"]["published"])
    hn_n = len(summary["hashnode"]["published"])

    def _fmt(name: str, st: str, n: int) -> str:
        if st == "unconfigured":
            return f"{name} (не настроен)"
        if st == "pro_required":
            return f"{name} (API: нужен Pro)"
        if st == "error" and n == 0:
            return f"{name} (ошибка)"
        if st == "quota_reached":
            return f"{name} (лимит/д)"
        if st == "up_to_date":
            return f"{name} (все вышли)"
        if n > 0:
            return f"{name} +{n}"
        return f"{name} 0"

    return f"{_fmt('Dev.to', dev_st, dev_n)} · {_fmt('Hashnode', hn_st, hn_n)}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Syndicate top DeskCheatSheet articles to Dev.to and Hashnode.")
    parser.add_argument("--site-url", default=os.environ.get("SITE_URL", DEFAULT_SITE_URL))
    parser.add_argument("--state-path", type=Path, default=STATE_PATH)
    parser.add_argument("--report-path", type=Path, default=REPORT_PATH)
    parser.add_argument("--max-per-day", type=int, default=DEFAULT_DAILY_LIMIT)
    parser.add_argument("--slugs", nargs="*", help="Optional explicit article slugs to syndicate.")
    parser.add_argument("--dry-run", action="store_true", help="Select articles and print payloads without calling APIs.")
    parser.add_argument("--strict", action="store_true", help="Exit non-zero if any configured platform fails.")
    args = parser.parse_args()

    site_url = (args.site_url or DEFAULT_SITE_URL).rstrip("/")
    tools = load_tools()
    articles = load_live_articles(site_url)
    state = load_state(args.state_path)

    today = _today_utc()
    today_counts = state.setdefault("daily_counts", {}).setdefault(today, {"devto": 0, "hashnode": 0})
    devto_used_today = int(today_counts.get("devto") or 0)
    hashnode_used_today = int(today_counts.get("hashnode") or 0)
    devto_quota = max(0, args.max_per_day - devto_used_today)
    hashnode_quota = max(0, args.max_per_day - hashnode_used_today)

    devto_key = (os.environ.get("DEVTO_API_KEY") or "").strip()
    hashnode_token = (os.environ.get("HASHNODE_TOKEN") or "").strip()
    hashnode_pub_id = (os.environ.get("HASHNODE_PUBLICATION_ID") or "").strip()

    report: Dict[str, Any] = {
        "generated_at": _utc_now_iso(),
        "date_utc": today,
        "site_url": site_url,
        "devto": {"status": "unconfigured", "published": [], "errors": []},
        "hashnode": {"status": "unconfigured", "published": [], "errors": []},
    }

    if args.dry_run:
        dev_cands = select_candidates(articles, state, "devto", devto_quota, args.slugs)
        hn_cands = select_candidates(articles, state, "hashnode", hashnode_quota, args.slugs)
        print(f"[Syndicate] Dry run — live articles: {len(articles)}, tools: {len(tools)}")
        print(f"[Syndicate] Dev.to candidates ({len(dev_cands)}/{devto_quota} left today):")
        for a in dev_cands:
            t = match_related_tool(a, tools)
            print(f"  - {a['slug']} | canonical={a['canonical_url']} | tags={_devto_tags(a)} | tool={t['slug'] if t else 'none'}")
        print(f"[Syndicate] Hashnode candidates ({len(hn_cands)}/{hashnode_quota} left today):")
        for a in hn_cands:
            t = match_related_tool(a, tools)
            print(f"  - {a['slug']} | canonical={a['canonical_url']} | tags={[x['slug'] for x in _hashnode_tags(a)]} | tool={t['slug'] if t else 'none'}")
        sys.exit(0)

    state_dirty = False
    had_error = False

    # 1. Dev.to
    if devto_key:
        if devto_quota == 0:
            report["devto"]["status"] = "quota_reached"
            print(f"[Syndicate][Dev.to] Daily limit reached ({devto_used_today}/{args.max_per_day} today).")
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
                        entry = state["articles"].setdefault(
                            art["slug"],
                            {
                                "title": art["title"],
                                "category": art["category"],
                                "canonical_url": art["canonical_url"],
                            },
                        )
                        entry["devto"] = meta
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

    # 2. Hashnode
    if hashnode_token and hashnode_pub_id:
        if hashnode_quota == 0:
            report["hashnode"]["status"] = "quota_reached"
            print(f"[Syndicate][Hashnode] Daily limit reached ({hashnode_used_today}/{args.max_per_day} today).")
        else:
            hn_cands = select_candidates(articles, state, "hashnode", hashnode_quota, args.slugs)
            if not hn_cands:
                report["hashnode"]["status"] = "up_to_date"
                print("[Syndicate][Hashnode] All live articles are already syndicated.")
            else:
                report["hashnode"]["status"] = "ok"
                for idx, art in enumerate(hn_cands):
                    if idx > 0:
                        time.sleep(2)
                    tool = match_related_tool(art, tools)
                    md_body = build_syndicated_markdown(art, site_url, tool)
                    ok, meta, err = publish_to_hashnode(hashnode_token, hashnode_pub_id, art, md_body)
                    if ok and meta:
                        entry = state["articles"].setdefault(
                            art["slug"],
                            {
                                "title": art["title"],
                                "category": art["category"],
                                "canonical_url": art["canonical_url"],
                            },
                        )
                        entry["hashnode"] = meta
                        today_counts["hashnode"] = int(today_counts.get("hashnode") or 0) + 1
                        state_dirty = True
                        report["hashnode"]["published"].append(
                            {"slug": art["slug"], "title": art["title"], "url": meta["url"]}
                        )
                        print(f"[Syndicate][Hashnode] Published: {art['slug']} -> {meta['url']}")
                    else:
                        if err.startswith("PRO_REQUIRED:"):
                            report["hashnode"]["status"] = "pro_required"
                            report["hashnode"]["errors"].append(err)
                            print(f"[Syndicate][Hashnode] Skipped (Pro plan required for GraphQL API): {err}")
                            break
                        had_error = True
                        report["hashnode"]["errors"].append(f"{art['slug']}: {err}")
                        print(f"[Syndicate][Hashnode] Error for {art['slug']}: {err}")
                if report["hashnode"]["errors"] and not report["hashnode"]["published"] and report["hashnode"]["status"] != "pro_required":
                    report["hashnode"]["status"] = "error"
    else:
        print("[Syndicate][Hashnode] HASHNODE_TOKEN or HASHNODE_PUBLICATION_ID not set — skipping Hashnode.")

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
            "syndication_hashnode_new": len(report["hashnode"]["published"]),
            "syndication_devto_status": report["devto"]["status"],
            "syndication_hashnode_status": report["hashnode"]["status"],
        }
    )
    print(f"[Syndicate] Summary: {summary_line}")

    if had_error and args.strict:
        sys.exit(1)
    sys.exit(0)


if __name__ == "__main__":
    main()
