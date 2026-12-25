#!/usr/bin/env python3
"""
Submit DeskCheatSheet URLs from dist/sitemap.xml to IndexNow (Bing & partner search engines).

Reads the 32-character hex key file from `static/<KEY>.txt` (or `dist/<KEY>.txt`),
collects all `<loc>` URLs from `dist/sitemap.xml`, and sends a POST JSON payload to
https://api.indexnow.org/indexnow.

Designed for CI/CD safety: logs HTTP status and response details, and always exits
with code 0 on transient network or remote API errors so builds/deploys never fail.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import List, Optional, Tuple

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
DIST_DIR = BASE_DIR / "dist"
DEFAULT_SITEMAP = DIST_DIR / "sitemap.xml"
DEFAULT_SITE_URL = os.environ.get("SITE_URL", "https://deskcheatsheet.pages.dev").rstrip("/")
INDEXNOW_ENDPOINT = "https://api.indexnow.org/indexnow"
KEY_FILE_RE = re.compile(r"^([0-9a-fA-F]{32})\.txt$")


def discover_indexnow_key(explicit_key: Optional[str] = None) -> Tuple[str, str]:
    """Return (key, filename) from CLI override, static/<KEY>.txt, or dist/<KEY>.txt."""
    if explicit_key:
        cleaned = explicit_key.strip()
        if not re.fullmatch(r"[0-9a-fA-F]{32}", cleaned):
            raise ValueError(f"Explicit IndexNow key must be 32 hex characters, got: {cleaned!r}")
        return cleaned, f"{cleaned}.txt"

    for search_dir in (STATIC_DIR, DIST_DIR):
        if not search_dir.exists():
            continue
        for candidate in sorted(search_dir.iterdir()):
            if not candidate.is_file():
                continue
            match = KEY_FILE_RE.fullmatch(candidate.name)
            if not match:
                continue
            file_key = candidate.read_text(encoding="utf-8").strip()
            if file_key != match.group(1):
                raise ValueError(
                    f"Key mismatch in {candidate}: filename expects '{match.group(1)}', content is '{file_key}'."
                )
            return file_key, candidate.name

    raise FileNotFoundError("No 32-char hex IndexNow key file (<KEY>.txt) found in static/ or dist/.")


def load_sitemap_urls(sitemap_path: Path, expected_host: str) -> List[str]:
    """Extract unique URLs matching `expected_host` from sitemap.xml."""
    if not sitemap_path.exists():
        raise FileNotFoundError(f"Sitemap file not found: {sitemap_path}")

    root = ET.fromstring(sitemap_path.read_text(encoding="utf-8"))
    urls: List[str] = []
    seen = set()
    for elem in root.iter():
        if elem.tag.endswith("loc") and elem.text:
            url = elem.text.strip()
            parsed = urllib.parse.urlparse(url)
            if parsed.scheme in ("http", "https") and parsed.netloc.lower() == expected_host.lower():
                if url not in seen:
                    seen.add(url)
                    urls.append(url)
    return urls


def _write_github_output(status: int, url_count: int) -> None:
    """Emit status and url_count into $GITHUB_OUTPUT when running inside GitHub Actions."""
    out_path = (os.environ.get("GITHUB_OUTPUT") or "").strip()
    if not out_path:
        return
    try:
        with open(out_path, "a", encoding="utf-8") as fh:
            fh.write(f"status={status}\n")
            fh.write(f"urls={url_count}\n")
    except OSError as exc:
        print(f"[IndexNow] Warning: could not write GITHUB_OUTPUT: {exc}")


def submit_urls(
    site_url: str = DEFAULT_SITE_URL,
    sitemap_path: Path = DEFAULT_SITEMAP,
    explicit_key: Optional[str] = None,
    endpoint: str = INDEXNOW_ENDPOINT,
    timeout: int = 25,
    dry_run: bool = False,
) -> int:
    """
    Submit sitemap URLs to IndexNow.
    Returns the HTTP status code on response (or 0 on skipped/error), never raising to caller.
    """
    url_count = 0
    try:
        site_url = site_url.rstrip("/")
        parsed_site = urllib.parse.urlparse(site_url)
        host = parsed_site.netloc
        if not host:
            print(f"[IndexNow] Warning: invalid site URL '{site_url}' — skipping submission.")
            _write_github_output(0, 0)
            return 0

        key, key_filename = discover_indexnow_key(explicit_key)
        key_location = f"{site_url}/{key_filename}"
        url_list = load_sitemap_urls(sitemap_path, expected_host=host)
        url_count = len(url_list)

        if not url_list:
            print(f"[IndexNow] Warning: no URLs found in {sitemap_path} for host '{host}' — skipping.")
            _write_github_output(0, 0)
            return 0

        payload = {
            "host": host,
            "key": key,
            "keyLocation": key_location,
            "urlList": url_list,
        }
        body_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")

        if dry_run:
            print(f"[IndexNow] Dry run -> endpoint={endpoint}, host={host}, keyLocation={key_location}, urls={len(url_list)}")
            _write_github_output(0, url_count)
            return 0

        req = urllib.request.Request(
            endpoint,
            data=body_bytes,
            method="POST",
            headers={
                "Content-Type": "application/json; charset=utf-8",
                "User-Agent": "DeskCheatSheet-IndexNow/1.0",
            },
        )

        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = getattr(resp, "status", resp.getcode())
            resp_text = resp.read().decode("utf-8", errors="replace").strip()
            snippet = f" | body={resp_text[:200]}" if resp_text else ""
            print(
                f"[IndexNow] Submitted {len(url_list)} URLs for {host} -> HTTP {status} {resp.reason}{snippet}"
            )
            _write_github_output(int(status), url_count)
            return int(status)

    except urllib.error.HTTPError as exc:
        err_body = ""
        try:
            err_body = exc.read().decode("utf-8", errors="replace").strip()[:200]
        except Exception:
            pass
        detail = f" | body={err_body}" if err_body else ""
        print(f"[IndexNow] Warning: HTTP {exc.code} {exc.reason} from {endpoint}{detail}")
        _write_github_output(int(exc.code), url_count)
        return int(exc.code)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        print(f"[IndexNow] Warning: network error submitting to {endpoint}: {exc}")
        _write_github_output(0, url_count)
        return 0
    except Exception as exc:
        print(f"[IndexNow] Warning: unexpected error ({type(exc).__name__}): {exc}")
        _write_github_output(0, url_count)
        return 0


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Submit URLs from dist/sitemap.xml to IndexNow without failing CI on network errors."
    )
    parser.add_argument(
        "--site-url",
        default=DEFAULT_SITE_URL,
        help="Canonical site URL (default: https://deskcheatsheet.pages.dev).",
    )
    parser.add_argument(
        "--sitemap",
        default=str(DEFAULT_SITEMAP),
        help="Path to sitemap.xml (default: dist/sitemap.xml).",
    )
    parser.add_argument(
        "--key",
        default=None,
        help="Optional explicit 32-char hex IndexNow key (auto-discovered from static/<KEY>.txt by default).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate key and sitemap URLs without sending the HTTP POST request.",
    )
    args = parser.parse_args()
    submit_urls(
        site_url=args.site_url,
        sitemap_path=Path(args.sitemap),
        explicit_key=args.key,
        dry_run=args.dry_run,
    )
    sys.exit(0)


if __name__ == "__main__":
    main()
