#!/usr/bin/env python3
"""
DeskCheatSheet Technical SEO Validator (Pure Python Standard Library)

Scans all generated HTML pages and SEO assets in `dist/` and validates 8 core
technical SEO checks:
  1. Title & Meta Description presence, uniqueness, quality, and length (70-165 chars)
  2. Canonical URL presence, exact path match, absolute HTTPS origin, and trailing slash
  3. Open Graph & Twitter Card tags, og:url == canonical, and existing non-empty og:image
  4. Schema.org JSON-LD validity and required properties (Home, Articles, Interactive Tools)
  5. BreadcrumbList JSON-LD on all hubs, articles, and tools (sequential positions & URLs)
  6. sitemap.xml (valid XML, unique <loc>, ISO lastmod, 100% parity with indexable pages)
     and robots.txt (allows indexing, does not block /static/, /og/, /pins/, /rss/, exact Sitemap)
  7. No duplicate/conflicting HTML routes or duplicate slugs across articles & tools
  8. No broken internal links (<a href>) or local assets (<img src>, <link href>, <script src>)

Exits with code 0 when 0 critical errors are found, or code 1 on any critical error.
"""

from __future__ import annotations

import argparse
import collections
import datetime
import json
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import urljoin, urlparse

DEFAULT_SITE_URL = "https://deskcheatsheet.pages.dev"
DEFAULT_DIST_DIR = Path(__file__).resolve().parent / "dist"

MIN_TITLE_LEN = 10
MAX_TITLE_LEN = 140
MIN_DESC_LEN = 70
MAX_DESC_LEN = 165

PLACEHOLDER_PATTERNS = [
    re.compile(r"\blorem ipsum\b", re.IGNORECASE),
    re.compile(r"\buntitled\b", re.IGNORECASE),
    re.compile(r"\bplaceholder\b", re.IGNORECASE),
    re.compile(r"\btodo\b", re.IGNORECASE),
    re.compile(r"\btbd\b", re.IGNORECASE),
    re.compile(r"\bcoming soon\b", re.IGNORECASE),
    re.compile(r"^practical cheat sheet:\s*$", re.IGNORECASE),
    re.compile(r"^page description$", re.IGNORECASE),
    re.compile(r"^default title$", re.IGNORECASE),
]

SITEMAP_NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"

HUB_PATHS = {
    "excel/index.html",
    "google-sheets/index.html",
    "windows-11/index.html",
    "sql-regex/index.html",
    "dev-tools/index.html",
    "ai-prompts/index.html",
    "calculators/index.html",
}

UTILITY_PATHS = {
    "about/index.html",
    "contact/index.html",
    "privacy-policy/index.html",
}


class PageSEOParser(HTMLParser):
    """Extract SEO head metadata, JSON-LD blocks, and internal links/assets from an HTML file."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.titles: List[str] = []
        self._in_title = False
        self._title_parts: List[str] = []

        self.meta_by_name: Dict[str, List[str]] = collections.defaultdict(list)
        self.meta_by_property: Dict[str, List[str]] = collections.defaultdict(list)

        self.canonicals: List[str] = []
        self.json_ld_raw: List[str] = []
        self._in_json_ld = False
        self._json_ld_parts: List[str] = []

        self.links_a: List[str] = []
        self.imgs: List[str] = []
        self.link_tags: List[Tuple[str, str]] = []  # (rel, href)
        self.scripts: List[str] = []
        self.element_ids: Set[str] = set()

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        tag_l = tag.lower()
        attr_map: Dict[str, str] = {}
        for k, v in attrs:
            if k:
                attr_map[k.lower()] = v if v is not None else ""

        if "id" in attr_map and attr_map["id"].strip():
            self.element_ids.add(attr_map["id"].strip())

        if tag_l == "title":
            self._in_title = True
            self._title_parts = []
        elif tag_l == "meta":
            content = attr_map.get("content", "")
            if "name" in attr_map and attr_map["name"].strip():
                self.meta_by_name[attr_map["name"].strip().lower()].append(content)
            if "property" in attr_map and attr_map["property"].strip():
                self.meta_by_property[attr_map["property"].strip().lower()].append(content)
        elif tag_l == "link":
            rel = attr_map.get("rel", "").strip().lower()
            href = attr_map.get("href", "").strip()
            rel_tokens = set(rel.split())
            if "canonical" in rel_tokens:
                self.canonicals.append(href)
            elif href:
                self.link_tags.append((rel, href))
        elif tag_l == "script":
            stype = attr_map.get("type", "").strip().lower()
            src = attr_map.get("src", "").strip()
            if src:
                self.scripts.append(src)
            elif stype == "application/ld+json":
                self._in_json_ld = True
                self._json_ld_parts = []
        elif tag_l == "a":
            href = attr_map.get("href", "").strip()
            if href:
                self.links_a.append(href)
        elif tag_l == "img":
            src = attr_map.get("src", "").strip()
            if src:
                self.imgs.append(src)
            srcset = attr_map.get("srcset", "").strip()
            if srcset:
                for entry in srcset.split(","):
                    candidate = entry.strip().split()[0] if entry.strip() else ""
                    if candidate:
                        self.imgs.append(candidate)

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if tag_l == "title" and self._in_title:
            self._in_title = False
            self.titles.append("".join(self._title_parts).strip())
        elif tag_l == "script" and self._in_json_ld:
            self._in_json_ld = False
            self.json_ld_raw.append("".join(self._json_ld_parts).strip())

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self._title_parts.append(data)
        elif self._in_json_ld:
            self._json_ld_parts.append(data)


def is_placeholder_text(text: str) -> bool:
    s = text.strip()
    if not s:
        return True
    for pat in PLACEHOLDER_PATTERNS:
        if pat.search(s):
            return True
    return False


def expected_canonical_for_file(rel_posix: str, site_url: str) -> Tuple[str, bool]:
    """
    Compute expected canonical URL for a file relative to `dist/`.
    Returns (expected_url, is_valid_route_format).
    """
    if rel_posix == "index.html":
        return f"{site_url}/", True
    if rel_posix == "404.html":
        return f"{site_url}/404.html", True
    if rel_posix.endswith("/index.html"):
        prefix = rel_posix[: -len("index.html")]
        return f"{site_url}/{prefix}", True
    return f"{site_url}/{rel_posix}", False


def classify_page(rel_posix: str) -> str:
    if rel_posix == "index.html":
        return "home"
    if rel_posix == "404.html":
        return "error_404"
    if rel_posix in HUB_PATHS:
        return "hub"
    if rel_posix.startswith("articles/") and rel_posix.endswith("/index.html"):
        return "article"
    if rel_posix.startswith("calculators/") and rel_posix.endswith("/index.html"):
        return "tool"
    if rel_posix in UTILITY_PATHS:
        return "utility"
    return "other"


def extract_json_ld_entities(parsed_doc: Any) -> List[Dict[str, Any]]:
    entities: List[Dict[str, Any]] = []
    if isinstance(parsed_doc, dict):
        if "@graph" in parsed_doc and isinstance(parsed_doc["@graph"], list):
            for node in parsed_doc["@graph"]:
                if isinstance(node, dict):
                    entities.append(node)
        else:
            entities.append(parsed_doc)
    elif isinstance(parsed_doc, list):
        for item in parsed_doc:
            if isinstance(item, dict):
                entities.extend(extract_json_ld_entities(item))
    return entities


def get_entity_types(entity: Dict[str, Any]) -> Set[str]:
    t = entity.get("@type")
    if isinstance(t, str):
        return {t}
    if isinstance(t, list):
        return {str(x) for x in t if isinstance(x, str)}
    return set()


def has_non_empty_value(val: Any) -> bool:
    if val is None:
        return False
    if isinstance(val, str):
        return bool(val.strip())
    if isinstance(val, (list, dict)):
        return len(val) > 0
    return True


def extract_url_from_schema_value(val: Any) -> str:
    if isinstance(val, str):
        return val.strip()
    if isinstance(val, dict):
        for key in ("@id", "url"):
            if isinstance(val.get(key), str) and val[key].strip():
                return val[key].strip()
    if isinstance(val, list) and val:
        return extract_url_from_schema_value(val[0])
    return ""


def is_valid_iso_date(date_str: str) -> bool:
    raw = str(date_str or "").strip()
    if not raw:
        return False
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
        try:
            datetime.date.fromisoformat(raw)
            return True
        except ValueError:
            return False
    cleaned = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
    try:
        datetime.datetime.fromisoformat(cleaned)
        return True
    except ValueError:
        return False


def local_file_for_url(url: str, site_url: str, dist_dir: Path) -> Optional[Path]:
    """Map an absolute site URL (e.g. https://deskcheatsheet.pages.dev/og/x.png) to a Path in dist/."""
    prefix = site_url.rstrip("/")
    if not url.startswith(prefix + "/"):
        return None
    parsed = urlparse(url)
    rel_path = parsed.path.lstrip("/")
    if not rel_path:
        return dist_dir / "index.html"
    if rel_path.endswith("/"):
        return dist_dir / rel_path / "index.html"
    return dist_dir / rel_path


def resolve_internal_target(
    raw_ref: str,
    page_canonical_url: str,
    site_url: str,
    dist_dir: Path,
    *,
    is_anchor: bool,
) -> Tuple[Optional[str], Optional[Path], Optional[str]]:
    """
    Resolve an HTML attribute URL if it is internal to the site.
    Returns: (normalized_path_or_None_if_external, resolved_disk_path_or_None, error_msg_or_None)
    """
    ref = raw_ref.strip()
    if not ref:
        return None, None, None
    lower = ref.lower()
    if (
        ref.startswith("#")
        or ref.startswith("//")
        or lower.startswith(("mailto:", "tel:", "javascript:", "data:", "blob:"))
    ):
        return None, None, None

    site_parsed = urlparse(site_url)
    if lower.startswith(("http://", "https://")):
        parsed = urlparse(ref)
        if parsed.netloc.lower() != site_parsed.netloc.lower():
            return None, None, None
        path = parsed.path or "/"
    else:
        joined = urljoin(page_canonical_url, ref)
        parsed = urlparse(joined)
        if parsed.netloc.lower() != site_parsed.netloc.lower():
            return None, None, None
        path = parsed.path or "/"

    rel = path.lstrip("/")
    if not rel:
        candidate = dist_dir / "index.html"
        if candidate.is_file():
            return path, candidate, None
        return path, None, f"missing target '{ref}' (expected dist/index.html)"

    if rel.endswith("/"):
        candidate = dist_dir / rel / "index.html"
        if candidate.is_file():
            return path, candidate, None
        return path, None, f"broken internal link '{ref}' -> dist/{rel}index.html not found"

    direct = dist_dir / rel
    if direct.is_file():
        return path, direct, None

    dir_index = dist_dir / rel / "index.html"
    if is_anchor and dir_index.is_file():
        return (
            path,
            dir_index,
            f"non-canonical internal link '{ref}' missing trailing slash (should be '{path}/')",
        )

    return path, None, f"broken internal reference '{ref}' -> dist/{rel} not found"


def validate_breadcrumb_list(
    bc_entities: List[Dict[str, Any]],
    rel_posix: str,
    page_kind: str,
    canonical_url: str,
    site_url: str,
    dist_dir: Path,
) -> List[str]:
    errs: List[str] = []
    if not bc_entities:
        errs.append(f"{rel_posix}: missing JSON-LD BreadcrumbList schema")
        return errs

    bc = bc_entities[0]
    items = bc.get("itemListElement")
    if not isinstance(items, list) or not items:
        errs.append(f"{rel_posix}: BreadcrumbList missing non-empty itemListElement list")
        return errs

    min_items = 2 if page_kind in ("hub", "utility") else 3
    if len(items) < min_items:
        errs.append(
            f"{rel_posix}: BreadcrumbList has {len(items)} item(s), expected >= {min_items} for {page_kind}"
        )

    for idx, entry in enumerate(items, start=1):
        if not isinstance(entry, dict):
            errs.append(f"{rel_posix}: BreadcrumbList item #{idx} is not an object")
            continue
        pos = entry.get("position")
        if pos != idx:
            errs.append(f"{rel_posix}: BreadcrumbList item #{idx} has position={pos!r}, expected {idx}")
        name = entry.get("name")
        if not isinstance(name, str) or not name.strip():
            errs.append(f"{rel_posix}: BreadcrumbList item #{idx} has empty/missing name")
        item_url = extract_url_from_schema_value(entry.get("item"))
        if not item_url:
            errs.append(f"{rel_posix}: BreadcrumbList item #{idx} missing item URL")
            continue
        if not item_url.startswith(site_url + "/"):
            errs.append(
                f"{rel_posix}: BreadcrumbList item #{idx} URL '{item_url}' must start with '{site_url}/'"
            )
            continue
        disk_path = local_file_for_url(item_url, site_url, dist_dir)
        if disk_path is None or not disk_path.is_file():
            errs.append(
                f"{rel_posix}: BreadcrumbList item #{idx} URL '{item_url}' does not resolve to a file in dist/"
            )

    last_url = extract_url_from_schema_value(items[-1].get("item")) if isinstance(items[-1], dict) else ""
    if canonical_url and last_url and last_url != canonical_url:
        errs.append(
            f"{rel_posix}: BreadcrumbList final item '{last_url}' does not match canonical '{canonical_url}'"
        )

    return errs


def run_audit(dist_dir: Path, site_url: str) -> Dict[str, Any]:
    site_url = site_url.rstrip("/")
    checks: Dict[int, Dict[str, Any]] = {
        1: {"name": "Title & Description Uniqueness and Quality", "errors": [], "warnings": []},
        2: {"name": "Canonical URL", "errors": [], "warnings": []},
        3: {"name": "Open Graph & Twitter Cards", "errors": [], "warnings": []},
        4: {"name": "Schema.org JSON-LD (Home, Articles, Tools)", "errors": [], "warnings": []},
        5: {"name": "BreadcrumbList JSON-LD", "errors": [], "warnings": []},
        6: {"name": "Sitemap.xml & robots.txt", "errors": [], "warnings": []},
        7: {"name": "No Duplicate Pages or Slugs", "errors": [], "warnings": []},
        8: {"name": "No Broken Internal Links & Assets", "errors": [], "warnings": []},
    }

    if not dist_dir.exists() or not dist_dir.is_dir():
        checks[1]["errors"].append(f"dist directory not found: {dist_dir}")
        return {"passed": False, "pages_scanned": 0, "checks": checks}

    html_files = sorted(dist_dir.rglob("*.html"))
    if not html_files:
        checks[1]["errors"].append(f"no HTML files found in {dist_dir}")
        return {"passed": False, "pages_scanned": 0, "checks": checks}

    titles_seen: Dict[str, List[str]] = collections.defaultdict(list)
    descs_seen: Dict[str, List[str]] = collections.defaultdict(list)
    normalized_routes: Dict[str, List[str]] = collections.defaultdict(list)
    indexable_canonicals: Dict[str, str] = {}  # canonical_url -> rel_posix
    article_slugs: Set[str] = set()
    tool_slugs: Set[str] = set()

    for html_path in html_files:
        rel_posix = html_path.relative_to(dist_dir).as_posix()
        page_kind = classify_page(rel_posix)
        raw_html = html_path.read_text(encoding="utf-8", errors="replace")

        parser = PageSEOParser()
        parser.feed(raw_html)
        parser.close()

        # Track normalized route for duplicate page detection (Check 7)
        if rel_posix == "index.html":
            norm_route = "/"
        elif rel_posix.endswith("/index.html"):
            norm_route = "/" + rel_posix[: -len("index.html")].rstrip("/")
        elif rel_posix.endswith(".html"):
            norm_route = "/" + rel_posix[: -len(".html")].rstrip("/")
        else:
            norm_route = "/" + rel_posix
        normalized_routes[norm_route].append(rel_posix)

        if page_kind == "article":
            parts = rel_posix.split("/")
            if len(parts) >= 3:
                article_slugs.add(parts[1])
        elif page_kind == "tool":
            parts = rel_posix.split("/")
            if len(parts) >= 3:
                tool_slugs.add(parts[1])

        # --- Check 1: Title & Description ---
        if len(parser.titles) != 1:
            checks[1]["errors"].append(
                f"{rel_posix}: expected exactly 1 <title>, found {len(parser.titles)}"
            )
            page_title = parser.titles[0] if parser.titles else ""
        else:
            page_title = parser.titles[0]

        if not page_title or is_placeholder_text(page_title):
            checks[1]["errors"].append(f"{rel_posix}: empty or placeholder <title>: {page_title!r}")
        else:
            if len(page_title) < MIN_TITLE_LEN or len(page_title) > MAX_TITLE_LEN:
                checks[1]["errors"].append(
                    f"{rel_posix}: <title> length {len(page_title)} outside [{MIN_TITLE_LEN}, {MAX_TITLE_LEN}]"
                )
            titles_seen[page_title].append(rel_posix)

        descs = parser.meta_by_name.get("description", [])
        if len(descs) != 1:
            checks[1]["errors"].append(
                f"{rel_posix}: expected exactly 1 <meta name=\"description\">, found {len(descs)}"
            )
            page_desc = descs[0].strip() if descs else ""
        else:
            page_desc = descs[0].strip()

        if not page_desc or is_placeholder_text(page_desc):
            checks[1]["errors"].append(
                f"{rel_posix}: empty or placeholder meta description: {page_desc!r}"
            )
        else:
            if len(page_desc) < MIN_DESC_LEN or len(page_desc) > MAX_DESC_LEN:
                checks[1]["errors"].append(
                    f"{rel_posix}: meta description length {len(page_desc)} outside optimum [{MIN_DESC_LEN}, {MAX_DESC_LEN}]: {page_desc!r}"
                )
            descs_seen[page_desc].append(rel_posix)

        # Determine indexability (for Check 6 sitemap parity)
        robots_vals = " ".join(parser.meta_by_name.get("robots", [])).lower()
        is_noindex = ("noindex" in robots_vals) or (rel_posix == "404.html")

        # --- Check 2: Canonical URL ---
        expected_canonical, valid_route_format = expected_canonical_for_file(rel_posix, site_url)
        if not valid_route_format:
            checks[2]["errors"].append(
                f"{rel_posix}: HTML file does not use standard directory/index.html trailing-slash route format"
            )

        canonical_url = ""
        if len(parser.canonicals) != 1:
            checks[2]["errors"].append(
                f"{rel_posix}: expected exactly 1 <link rel=\"canonical\">, found {len(parser.canonicals)}"
            )
            canonical_url = parser.canonicals[0] if parser.canonicals else ""
        else:
            canonical_url = parser.canonicals[0]
            if not canonical_url.startswith(site_url + "/"):
                checks[2]["errors"].append(
                    f"{rel_posix}: canonical '{canonical_url}' must start with '{site_url}/'"
                )
            if "?" in canonical_url or "#" in canonical_url:
                checks[2]["errors"].append(
                    f"{rel_posix}: canonical '{canonical_url}' must not contain query or fragment"
                )
            if rel_posix != "404.html" and not canonical_url.endswith("/"):
                checks[2]["errors"].append(
                    f"{rel_posix}: canonical '{canonical_url}' must end with a trailing slash '/'"
                )
            if canonical_url != expected_canonical:
                checks[2]["errors"].append(
                    f"{rel_posix}: canonical '{canonical_url}' does not match expected '{expected_canonical}'"
                )

        if not is_noindex and canonical_url:
            if canonical_url in indexable_canonicals:
                checks[2]["errors"].append(
                    f"{rel_posix}: duplicate canonical '{canonical_url}' (also on {indexable_canonicals[canonical_url]})"
                )
            indexable_canonicals[canonical_url] = rel_posix

        # --- Check 3: Open Graph & Twitter Cards ---
        required_og = ("og:title", "og:description", "og:type", "og:url", "og:image", "og:site_name")
        for prop in required_og:
            vals = [v.strip() for v in parser.meta_by_property.get(prop, []) if v.strip()]
            if not vals:
                checks[3]["errors"].append(f"{rel_posix}: missing or empty <meta property=\"{prop}\">")

        required_tw = ("twitter:card", "twitter:title", "twitter:description", "twitter:image")
        for name in required_tw:
            vals = [v.strip() for v in parser.meta_by_name.get(name, []) if v.strip()]
            if not vals:
                checks[3]["errors"].append(f"{rel_posix}: missing or empty <meta name=\"{name}\">")

        og_url_vals = [v.strip() for v in parser.meta_by_property.get("og:url", []) if v.strip()]
        if og_url_vals and canonical_url and og_url_vals[0] != canonical_url:
            checks[3]["errors"].append(
                f"{rel_posix}: og:url '{og_url_vals[0]}' does not match canonical '{canonical_url}'"
            )

        og_img_vals = [v.strip() for v in parser.meta_by_property.get("og:image", []) if v.strip()]
        if og_img_vals:
            og_img_url = og_img_vals[0]
            if not og_img_url.startswith(site_url + "/"):
                checks[3]["errors"].append(
                    f"{rel_posix}: og:image '{og_img_url}' must be an absolute URL under '{site_url}/'"
                )
            else:
                img_disk = local_file_for_url(og_img_url, site_url, dist_dir)
                if img_disk is None or not img_disk.is_file():
                    checks[3]["errors"].append(
                        f"{rel_posix}: og:image file does not exist in dist/: {og_img_url}"
                    )
                elif img_disk.stat().st_size <= 0:
                    checks[3]["errors"].append(
                        f"{rel_posix}: og:image file is empty (0 bytes): {img_disk}"
                    )

        tw_img_vals = [v.strip() for v in parser.meta_by_name.get("twitter:image", []) if v.strip()]
        if tw_img_vals:
            tw_img_url = tw_img_vals[0]
            if tw_img_url.startswith(site_url + "/"):
                tw_disk = local_file_for_url(tw_img_url, site_url, dist_dir)
                if tw_disk is None or not tw_disk.is_file() or tw_disk.stat().st_size <= 0:
                    checks[3]["errors"].append(
                        f"{rel_posix}: twitter:image file missing or empty in dist/: {tw_img_url}"
                    )

        # --- Check 4 & Check 5: Schema.org JSON-LD & BreadcrumbList ---
        all_entities: List[Dict[str, Any]] = []
        for idx, raw_ld in enumerate(parser.json_ld_raw, start=1):
            if not raw_ld:
                checks[4]["errors"].append(f"{rel_posix}: empty JSON-LD script block #{idx}")
                continue
            try:
                parsed_ld = json.loads(raw_ld)
            except json.JSONDecodeError as exc:
                checks[4]["errors"].append(
                    f"{rel_posix}: invalid JSON in JSON-LD block #{idx}: {exc}"
                )
                continue
            all_entities.extend(extract_json_ld_entities(parsed_ld))

        by_type: Dict[str, List[Dict[str, Any]]] = collections.defaultdict(list)
        for ent in all_entities:
            for t in get_entity_types(ent):
                by_type[t].append(ent)

        if page_kind == "home":
            if not by_type.get("WebSite"):
                checks[4]["errors"].append(f"{rel_posix}: homepage missing WebSite JSON-LD schema")
            else:
                ws = by_type["WebSite"][0]
                for field in ("name", "url", "description"):
                    if not has_non_empty_value(ws.get(field)):
                        checks[4]["errors"].append(
                            f"{rel_posix}: WebSite JSON-LD missing '{field}'"
                        )
            if not by_type.get("Organization"):
                checks[4]["errors"].append(
                    f"{rel_posix}: homepage missing Organization JSON-LD schema"
                )
            else:
                org = by_type["Organization"][0]
                for field in ("name", "url"):
                    if not has_non_empty_value(org.get(field)):
                        checks[4]["errors"].append(
                            f"{rel_posix}: Organization JSON-LD missing '{field}'"
                        )

        elif page_kind == "article":
            art_entities = by_type.get("TechArticle", []) + by_type.get("Article", [])
            if not art_entities:
                checks[4]["errors"].append(
                    f"{rel_posix}: article missing Article/TechArticle JSON-LD schema"
                )
            else:
                art = art_entities[0]
                required_art_fields = (
                    "headline",
                    "description",
                    "datePublished",
                    "dateModified",
                    "author",
                    "publisher",
                    "image",
                    "mainEntityOfPage",
                )
                for field in required_art_fields:
                    if not has_non_empty_value(art.get(field)):
                        checks[4]["errors"].append(
                            f"{rel_posix}: Article/TechArticle JSON-LD missing '{field}'"
                        )
                for df in ("datePublished", "dateModified"):
                    if art.get(df) and not is_valid_iso_date(str(art[df])):
                        checks[4]["errors"].append(
                            f"{rel_posix}: Article/TechArticle '{df}' is not a valid ISO date: {art[df]!r}"
                        )
                art_img = extract_url_from_schema_value(art.get("image"))
                if art_img:
                    img_disk = local_file_for_url(art_img, site_url, dist_dir)
                    if img_disk is None or not img_disk.is_file() or img_disk.stat().st_size <= 0:
                        checks[4]["errors"].append(
                            f"{rel_posix}: Article/TechArticle image does not exist in dist/: {art_img}"
                        )
                main_entity = extract_url_from_schema_value(art.get("mainEntityOfPage"))
                if main_entity and canonical_url and main_entity != canonical_url:
                    checks[4]["errors"].append(
                        f"{rel_posix}: Article/TechArticle mainEntityOfPage '{main_entity}' != canonical '{canonical_url}'"
                    )

        elif page_kind == "tool":
            app_entities = by_type.get("WebApplication", []) + by_type.get("SoftwareApplication", [])
            if not app_entities:
                checks[4]["errors"].append(
                    f"{rel_posix}: tool missing WebApplication/SoftwareApplication JSON-LD schema"
                )
            else:
                app = app_entities[0]
                required_app_fields = (
                    "name",
                    "description",
                    "url",
                    "applicationCategory",
                    "operatingSystem",
                    "offers",
                )
                for field in required_app_fields:
                    if not has_non_empty_value(app.get(field)):
                        checks[4]["errors"].append(
                            f"{rel_posix}: WebApplication/SoftwareApplication JSON-LD missing '{field}'"
                        )
                app_url = extract_url_from_schema_value(app.get("url"))
                if app_url and canonical_url and app_url != canonical_url:
                    checks[4]["errors"].append(
                        f"{rel_posix}: WebApplication url '{app_url}' != canonical '{canonical_url}'"
                    )
                offers = app.get("offers")
                if isinstance(offers, list) and offers:
                    offers = offers[0]
                if not isinstance(offers, dict):
                    checks[4]["errors"].append(
                        f"{rel_posix}: WebApplication offers must be an Offer object"
                    )
                else:
                    price = offers.get("price")
                    currency = str(offers.get("priceCurrency") or "").strip().upper()
                    try:
                        price_val = float(str(price))
                    except (TypeError, ValueError):
                        price_val = -1.0
                    if price_val != 0.0 or currency != "USD":
                        checks[4]["errors"].append(
                            f"{rel_posix}: WebApplication offers must specify price 0 USD, got price={price!r}, priceCurrency={currency!r}"
                        )

        # Check 5: BreadcrumbList on hubs, articles, and tools (and validate if present on utility pages)
        bc_entities = by_type.get("BreadcrumbList", [])
        if page_kind in ("hub", "article", "tool"):
            checks[5]["errors"].extend(
                validate_breadcrumb_list(
                    bc_entities, rel_posix, page_kind, canonical_url or expected_canonical, site_url, dist_dir
                )
            )
        elif bc_entities:
            checks[5]["errors"].extend(
                validate_breadcrumb_list(
                    bc_entities, rel_posix, page_kind, canonical_url or expected_canonical, site_url, dist_dir
                )
            )

        # --- Check 8: Internal links and local assets ---
        page_base_url = canonical_url or expected_canonical
        for href in parser.links_a:
            if href.startswith("#") and len(href) > 1:
                anchor_id = href[1:]
                if anchor_id not in parser.element_ids:
                    checks[8]["errors"].append(
                        f"{rel_posix} <a href>: broken in-page anchor '{href}' (no id={anchor_id!r})"
                    )
                continue
            _, _, err = resolve_internal_target(
                href, page_base_url, site_url, dist_dir, is_anchor=True
            )
            if err:
                checks[8]["errors"].append(f"{rel_posix} <a href>: {err}")

        for src in parser.imgs:
            _, target_path, err = resolve_internal_target(
                src, page_base_url, site_url, dist_dir, is_anchor=False
            )
            if err:
                checks[8]["errors"].append(f"{rel_posix} <img src>: {err}")
            elif target_path is not None and target_path.stat().st_size <= 0:
                checks[8]["errors"].append(f"{rel_posix} <img src>: empty file '{src}'")

        for rel_attr, href in parser.link_tags:
            _, target_path, err = resolve_internal_target(
                href, page_base_url, site_url, dist_dir, is_anchor=False
            )
            if err:
                checks[8]["errors"].append(f"{rel_posix} <link rel=\"{rel_attr}\" href>: {err}")
            elif target_path is not None and target_path.stat().st_size <= 0:
                checks[8]["errors"].append(f"{rel_posix} <link href>: empty file '{href}'")

        for src in parser.scripts:
            _, target_path, err = resolve_internal_target(
                src, page_base_url, site_url, dist_dir, is_anchor=False
            )
            if err:
                checks[8]["errors"].append(f"{rel_posix} <script src>: {err}")
            elif target_path is not None and target_path.stat().st_size <= 0:
                checks[8]["errors"].append(f"{rel_posix} <script src>: empty file '{src}'")

    # --- Global duplicate Title & Description checks (Check 1) ---
    for title, pages in sorted(titles_seen.items()):
        if len(pages) > 1:
            checks[1]["errors"].append(
                f"duplicate <title> {title!r} on {len(pages)} pages: {', '.join(pages)}"
            )
    for desc, pages in sorted(descs_seen.items()):
        if len(pages) > 1:
            checks[1]["errors"].append(
                f"duplicate meta description {desc!r} on {len(pages)} pages: {', '.join(pages)}"
            )

    # --- Check 6: sitemap.xml and robots.txt ---
    sitemap_path = dist_dir / "sitemap.xml"
    if not sitemap_path.is_file():
        checks[6]["errors"].append("dist/sitemap.xml is missing")
    else:
        try:
            tree = ET.parse(sitemap_path)
            root = tree.getroot()
            if root.tag not in (f"{SITEMAP_NS}urlset", "urlset"):
                checks[6]["errors"].append(
                    f"dist/sitemap.xml unexpected root tag '{root.tag}', expected urlset"
                )
            url_elems = root.findall(f"{SITEMAP_NS}url") or root.findall("url")
            sitemap_locs: List[str] = []
            seen_locs: Set[str] = set()
            for idx, url_el in enumerate(url_elems, start=1):
                loc_el = url_el.find(f"{SITEMAP_NS}loc")
                if loc_el is None:
                    loc_el = url_el.find("loc")
                lastmod_el = url_el.find(f"{SITEMAP_NS}lastmod")
                if lastmod_el is None:
                    lastmod_el = url_el.find("lastmod")

                loc_val = (loc_el.text or "").strip() if loc_el is not None else ""
                lastmod_val = (lastmod_el.text or "").strip() if lastmod_el is not None else ""

                if not loc_val:
                    checks[6]["errors"].append(f"sitemap.xml entry #{idx}: missing/empty <loc>")
                    continue
                if loc_val in seen_locs:
                    checks[6]["errors"].append(f"sitemap.xml duplicate <loc>: {loc_val}")
                seen_locs.add(loc_val)
                sitemap_locs.append(loc_val)

                if not lastmod_val or not is_valid_iso_date(lastmod_val):
                    checks[6]["errors"].append(
                        f"sitemap.xml '{loc_val}': missing or invalid ISO <lastmod>: {lastmod_val!r}"
                    )

            expected_urls = set(indexable_canonicals.keys())
            sitemap_url_set = set(sitemap_locs)

            for extra_url in sorted(sitemap_url_set - expected_urls):
                checks[6]["errors"].append(
                    f"sitemap.xml contains URL not matching any indexable page in dist/: {extra_url}"
                )
            for missing_url in sorted(expected_urls - sitemap_url_set):
                checks[6]["errors"].append(
                    f"indexable page missing from sitemap.xml: {missing_url} ({indexable_canonicals[missing_url]})"
                )
        except ET.ParseError as exc:
            checks[6]["errors"].append(f"dist/sitemap.xml is invalid XML: {exc}")

    robots_path = dist_dir / "robots.txt"
    if not robots_path.is_file():
        checks[6]["errors"].append("dist/robots.txt is missing")
    else:
        robots_lines = [line.strip() for line in robots_path.read_text(encoding="utf-8").splitlines()]
        expected_sitemap_line = f"Sitemap: {site_url}/sitemap.xml"
        if expected_sitemap_line not in robots_lines:
            checks[6]["errors"].append(
                f"dist/robots.txt missing exact directive '{expected_sitemap_line}'"
            )

        current_agents: List[str] = []
        has_wildcard_agent = False
        forbidden_disallow_prefixes = ("/", "/static", "/assets", "/og", "/pins", "/rss")
        for raw_line in robots_lines:
            line = raw_line.split("#", 1)[0].strip()
            if not line or ":" not in line:
                continue
            key, val = [part.strip() for part in line.split(":", 1)]
            key_l = key.lower()
            if key_l == "user-agent":
                current_agents = [val.lower()]
                if val.strip() == "*":
                    has_wildcard_agent = True
            elif key_l == "disallow" and ("*" in current_agents or not current_agents):
                val_clean = val.strip()
                if not val_clean:
                    continue
                for blocked in forbidden_disallow_prefixes:
                    if val_clean == blocked or val_clean.rstrip("/") == blocked.rstrip("/"):
                        checks[6]["errors"].append(
                            f"dist/robots.txt disallows required path: 'Disallow: {val_clean}'"
                        )

        if not has_wildcard_agent:
            checks[6]["errors"].append("dist/robots.txt missing 'User-agent: *'")

    # --- Check 7: Duplicate / conflicting routes and slugs ---
    for route, files in sorted(normalized_routes.items()):
        if len(files) > 1:
            checks[7]["errors"].append(
                f"conflicting HTML paths map to route '{route}': {', '.join(files)}"
            )

    overlapping_slugs = sorted(article_slugs & tool_slugs)
    for slug in overlapping_slugs:
        checks[7]["errors"].append(
            f"duplicate slug '{slug}' exists in both /articles/{slug}/ and /calculators/{slug}/"
        )

    total_errors = sum(len(c["errors"]) for c in checks.values())
    total_warnings = sum(len(c["warnings"]) for c in checks.values())
    return {
        "passed": total_errors == 0,
        "pages_scanned": len(html_files),
        "indexable_pages": len(indexable_canonicals),
        "articles_count": len(article_slugs),
        "tools_count": len(tool_slugs),
        "total_errors": total_errors,
        "total_warnings": total_warnings,
        "checks": checks,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run DeskCheatSheet 8-point technical SEO audit on dist/."
    )
    parser.add_argument(
        "--dist-dir",
        type=Path,
        default=DEFAULT_DIST_DIR,
        help="Path to built dist/ directory (default: ./dist)",
    )
    parser.add_argument(
        "--site-url",
        default=DEFAULT_SITE_URL,
        help=f"Canonical site origin (default: {DEFAULT_SITE_URL})",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output audit results as JSON.",
    )
    args = parser.parse_args()

    result = run_audit(dist_dir=args.dist_dir, site_url=args.site_url)

    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(
            f"DeskCheatSheet SEO Audit — {args.dist_dir}\n"
            f"  Pages scanned:   {result['pages_scanned']} "
            f"(indexable: {result.get('indexable_pages', 0)}, "
            f"articles: {result.get('articles_count', 0)}, "
            f"tools: {result.get('tools_count', 0)})\n"
        )
        for num in range(1, 9):
            chk = result["checks"][num]
            err_cnt = len(chk["errors"])
            status = "PASS" if err_cnt == 0 else f"FAIL ({err_cnt})"
            print(f"[{status}] {num}. {chk['name']}")
            for msg in chk["errors"]:
                print(f"    ERROR: {msg}")
            for msg in chk["warnings"]:
                print(f"    WARN:  {msg}")
        print(
            f"\nSummary: {result.get('total_errors', 0)} error(s), "
            f"{result.get('total_warnings', 0)} warning(s)."
        )

    sys.exit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
