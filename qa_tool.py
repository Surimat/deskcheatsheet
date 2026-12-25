#!/usr/bin/env python3
"""
DeskCheatSheet Real-Browser QA Gate (Python Playwright + Headless Chromium)

Spins up an ephemeral local HTTP server serving `dist/` and verifies a tool page
at both desktop (1280x900) and mobile (390x844) viewports:
  1. HTTP 200 OK, 0 console.error messages, 0 uncaught pageerror exceptions,
     and 0 failed local asset responses.
  2. 0 horizontal scroll overflow (scrollWidth <= clientWidth) on both viewports.
  3. Required SEO & monetization blocks: AD_SLOT_TOP, AD_SLOT_MIDDLE,
     reference table in `.prose`, FAQ section (>=3 questions), Related Tools (>=3 links),
     and zero inline event handlers (`onclick`, `oninput`, etc.).
  4. Real interactive functional test: clicks presets / tabs / controls, edits
     inputs, tests empty-input safety, and verifies results are non-empty,
     contain no NaN/undefined/Infinity, and genuinely react to user actions.

Usage:
  python qa_tool.py --slug vlookup-to-xlookup-converter
  python qa_tool.py --all
"""

from __future__ import annotations

import argparse
import functools
import http.server
import json
import re
import socketserver
import sys
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import build

BASE_DIR = Path(__file__).resolve().parent
DIST_DIR = BASE_DIR / "dist"

VIEWPORTS: Tuple[Tuple[str, int, int], ...] = (
    ("desktop", 1280, 900),
    ("mobile", 390, 844),
)

FORBIDDEN_OUTPUT_RE = re.compile(r"(\bNaN\b|\bundefined\b|\bInfinity\b|\[object Object\])")

RESULT_COLLECT_JS = """
() => {
  const card = document.querySelector('.calc-card');
  if (!card) return '';
  const selectors = [
    '[data-tool-result]',
    '.results-grid',
    '.tool-code-box',
    'textarea[readonly]',
    '.pct-result-bar',
    '[aria-live="polite"]',
    '.tool-table tbody',
    '.tool-mapping-grid',
    '.tool-alert'
  ];
  const seen = new Set();
  const chunks = [];
  for (const sel of selectors) {
    for (const el of card.querySelectorAll(sel)) {
      if (seen.has(el)) continue;
      seen.add(el);
      const val = (el.tagName === 'TEXTAREA' || el.tagName === 'INPUT')
        ? (el.value || '')
        : (el.innerText || el.textContent || '');
      const trimmed = val.trim();
      if (trimmed) chunks.push(trimmed);
    }
  }
  return chunks.join(' | ');
}
"""

STRUCTURE_CHECK_JS = """
() => {
  const docEl = document.documentElement;
  const body = document.body;
  const topAd = !!document.querySelector('[data-ad-slot="top"]');
  const midAd = !!document.querySelector('[data-ad-slot="middle"]');
  const calcCard = document.querySelector('.calc-card');
  const proseTables = document.querySelectorAll('.prose table').length;
  const allTables = document.querySelectorAll('table').length;

  let faqHeading = false;
  let faqCount = 0;
  const prose = document.querySelector('.prose');
  if (prose) {
    let inFaq = false;
    for (const child of prose.children) {
      const tag = child.tagName.toUpperCase();
      if (tag === 'H2') {
        inFaq = /frequently asked|faq/i.test(child.textContent || '');
        if (inFaq) faqHeading = true;
      } else if (inFaq && tag === 'H3') {
        faqCount += 1;
      }
    }
  }

  const relHeadingEl = document.getElementById('related-tools-heading');
  const relSection = relHeadingEl ? relHeadingEl.closest('section') : null;
  const relLinks = relSection
    ? Array.from(relSection.querySelectorAll('h3 a[href^="/calculators/"]')).map(a => a.getAttribute('href'))
    : [];

  const inlineHandlers = calcCard
    ? calcCard.querySelectorAll('[onclick],[onchange],[oninput],[onsubmit],[onkeyup],[onkeydown]').length
    : 0;

  return {
    scrollWidth: docEl.scrollWidth,
    clientWidth: docEl.clientWidth,
    bodyScrollWidth: body ? body.scrollWidth : 0,
    topAd,
    midAd,
    hasCalcCard: !!calcCard,
    proseTables,
    allTables,
    faqHeading,
    faqCount,
    hasRelatedHeading: !!(relHeadingEl && /related tools/i.test(relHeadingEl.textContent || '')),
    relatedLinkCount: relLinks.length,
    inlineHandlers
  };
}
"""


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return


class _LocalDistServer:
    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self._httpd: Optional[socketserver.TCPServer] = None
        self._thread: Optional[threading.Thread] = None
        self.port: int = 0

    def __enter__(self) -> "_LocalDistServer":
        handler = functools.partial(_QuietHandler, directory=str(self.directory))
        socketserver.TCPServer.allow_reuse_address = True
        self._httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.port = int(self._httpd.server_address[1])
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
        if self._thread is not None:
            self._thread.join(timeout=3)


def _check_forbidden(text: str, stage: str, errors: List[str]) -> None:
    if not text or not text.strip():
        errors.append(f"[{stage}] Result area is empty.")
        return
    m = FORBIDDEN_OUTPUT_RE.search(text)
    if m:
        errors.append(f"[{stage}] Result area contains forbidden value '{m.group(1)}': {text[:180]}")


def _run_interactive_checks(page: Any, errors: List[str]) -> Dict[str, Any]:
    """Drive real clicks/inputs on the tool UI and confirm reactive, safe outputs."""
    initial_text = page.evaluate(RESULT_COLLECT_JS) or ""
    _check_forbidden(initial_text, "initial-load", errors)

    observed_change = False
    actions_taken: List[str] = []

    # 1. Click presets & mode tabs (prefer non-active buttons first so state changes cleanly)
    preset_selectors = [".calc-card .preset-btn", ".calc-card .tool-tab-btn"]
    for sel in preset_selectors:
        loc = page.locator(sel)
        count = loc.count()
        order: List[int] = []
        for idx in range(count):
            cls = loc.nth(idx).get_attribute("class") or ""
            if "is-active" not in cls:
                order.append(idx)
        for idx in range(count):
            if idx not in order:
                order.append(idx)
        for idx in order[:3]:
            btn = loc.nth(idx)
            if not btn.is_visible():
                continue
            label = (btn.inner_text() or "").strip()
            before = page.evaluate(RESULT_COLLECT_JS) or ""
            btn.click(timeout=3000)
            page.wait_for_timeout(80)
            after = page.evaluate(RESULT_COLLECT_JS) or ""
            actions_taken.append(f"click:{label[:30]}")
            _check_forbidden(after, f"after-click({label[:30]})", errors)
            if after != before or after != initial_text:
                observed_change = True

    # 2. Interact with inputs/selects/checkboxes/textareas directly
    # 2a. Number input
    num_inputs = page.locator('.calc-card input[type="number"]')
    if num_inputs.count() > 0:
        for idx in range(min(num_inputs.count(), 2)):
            inp = num_inputs.nth(idx)
            if not inp.is_visible() or inp.is_disabled():
                continue
            orig_val = inp.input_value()
            min_attr = inp.get_attribute("min")
            max_attr = inp.get_attribute("max")
            try:
                cur_num = float(orig_val) if orig_val else 10.0
            except ValueError:
                cur_num = 10.0
            new_num = cur_num + 5 if cur_num < 50 else max(1.0, cur_num * 0.75)
            if min_attr is not None:
                try:
                    new_num = max(new_num, float(min_attr) + 1.0)
                except ValueError:
                    pass
            if max_attr is not None:
                try:
                    new_num = min(new_num, float(max_attr))
                except ValueError:
                    pass
            if str(int(round(new_num))) == orig_val:
                new_num = new_num + 1
            before = page.evaluate(RESULT_COLLECT_JS) or ""
            inp.fill(str(int(round(new_num))))
            page.wait_for_timeout(80)
            after = page.evaluate(RESULT_COLLECT_JS) or ""
            actions_taken.append(f"fill-number:{int(round(new_num))}")
            _check_forbidden(after, "after-number-input", errors)
            if after != before or after != initial_text:
                observed_change = True

            # Empty input safety test
            inp.fill("")
            page.wait_for_timeout(60)
            empty_after = page.evaluate(RESULT_COLLECT_JS) or ""
            m_empty = FORBIDDEN_OUTPUT_RE.search(empty_after)
            if m_empty:
                errors.append(
                    f"[empty-number-input] Clearing number input produced forbidden '{m_empty.group(1)}'."
                )
            inp.fill(orig_val or "10")
            page.wait_for_timeout(60)
            break

    # 2b. Select dropdown
    selects = page.locator(".calc-card select")
    if selects.count() > 0:
        sel_el = selects.first
        if sel_el.is_visible() and not sel_el.is_disabled():
            options = sel_el.locator("option")
            if options.count() >= 2:
                cur_val = sel_el.input_value()
                alt_val = None
                for i in range(options.count()):
                    v = options.nth(i).get_attribute("value")
                    if v is not None and v != cur_val:
                        alt_val = v
                        break
                if alt_val is not None:
                    before = page.evaluate(RESULT_COLLECT_JS) or ""
                    sel_el.select_option(alt_val)
                    page.wait_for_timeout(80)
                    after = page.evaluate(RESULT_COLLECT_JS) or ""
                    actions_taken.append(f"select:{alt_val[:20]}")
                    _check_forbidden(after, "after-select", errors)
                    if after != before or after != initial_text:
                        observed_change = True

    # 2c. Checkboxes
    checks = page.locator('.calc-card input[type="checkbox"]')
    if checks.count() > 0:
        chk = checks.first
        if chk.is_visible() and not chk.is_disabled():
            before = page.evaluate(RESULT_COLLECT_JS) or ""
            chk.click(timeout=3000)
            page.wait_for_timeout(80)
            after = page.evaluate(RESULT_COLLECT_JS) or ""
            actions_taken.append("toggle-checkbox")
            _check_forbidden(after, "after-checkbox", errors)
            if after != before or after != initial_text:
                observed_change = True
            # Restore checkbox
            chk.click(timeout=3000)
            page.wait_for_timeout(60)

    # 2d. Editable textarea or text input (if no change observed yet, or for empty-input test)
    editable_text = page.locator(
        '.calc-card textarea:not([readonly]), .calc-card input[type="text"]:not([readonly])'
    )
    if editable_text.count() > 0:
        t_el = editable_text.first
        if t_el.is_visible() and not t_el.is_disabled():
            orig_txt = t_el.input_value()
            if not observed_change:
                before = page.evaluate(RESULT_COLLECT_JS) or ""
                t_el.fill((orig_txt + "\nTest Item 42").strip() if orig_txt else "Test Item 42")
                page.wait_for_timeout(80)
                after = page.evaluate(RESULT_COLLECT_JS) or ""
                actions_taken.append("fill-text")
                _check_forbidden(after, "after-text-input", errors)
                if after != before or after != initial_text:
                    observed_change = True

            # Empty input resilience test (verify no NaN / undefined / JS exception)
            t_el.fill("")
            page.wait_for_timeout(60)
            empty_txt_after = page.evaluate(RESULT_COLLECT_JS) or ""
            m_empty = FORBIDDEN_OUTPUT_RE.search(empty_txt_after)
            if m_empty:
                errors.append(
                    f"[empty-text-input] Clearing text input produced forbidden '{m_empty.group(1)}'."
                )
            t_el.fill(orig_txt)
            page.wait_for_timeout(60)

    # 2e. Explicit Calculate/Convert/Generate button if present
    action_btns = page.locator(".calc-card button.tool-btn, .calc-card button.btn-primary")
    for idx in range(action_btns.count()):
        btn = action_btns.nth(idx)
        if not btn.is_visible():
            continue
        lbl = (btn.inner_text() or "").strip()
        if re.search(r"calculate|convert|generate|build|compute|clean|format|compare", lbl, flags=re.I):
            before = page.evaluate(RESULT_COLLECT_JS) or ""
            btn.click(timeout=3000)
            page.wait_for_timeout(80)
            after = page.evaluate(RESULT_COLLECT_JS) or ""
            actions_taken.append(f"action-btn:{lbl[:24]}")
            _check_forbidden(after, f"after-action({lbl[:24]})", errors)
            if after != before or after != initial_text:
                observed_change = True
            break

    if not observed_change:
        errors.append(
            "Functional check failed: interacting with presets/inputs did not change any rendered result text."
        )

    return {
        "initial_sample": initial_text[:120],
        "actions_taken": actions_taken,
        "observed_change": observed_change,
    }


def run_tool_qa(slug: str, dist_dir: Path = DIST_DIR) -> Tuple[bool, List[str], Dict[str, Any]]:
    """
    Run full headless Chromium QA against `/calculators/<slug>/` served from `dist_dir`.
    Returns: (passed, errors, report_dict)
    """
    errors: List[str] = []
    report: Dict[str, Any] = {"slug": slug, "viewports": {}, "interactive": {}}

    target_html = dist_dir / "calculators" / slug / "index.html"
    if not target_html.exists():
        return False, [f"Built HTML file not found: {target_html}"], report

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return (
            False,
            ["Playwright is not installed (`pip install playwright && python -m playwright install chromium`)."],
            report,
        )

    with _LocalDistServer(dist_dir) as srv:
        base_url = f"http://127.0.0.1:{srv.port}"
        page_url = f"{base_url}/calculators/{slug}/"

        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage"],
            )
            try:
                for vp_name, width, height in VIEWPORTS:
                    context = browser.new_context(viewport={"width": width, "height": height})
                    page = context.new_page()

                    console_errors: List[str] = []
                    page_errors: List[str] = []
                    failed_local_requests: List[str] = []

                    def _handle_route(route: Any) -> None:
                        url = route.request.url
                        if url.startswith(base_url) or url.startswith("data:") or url.startswith("blob:"):
                            route.continue_()
                        else:
                            # Stub third-party external ad iframes cleanly so CI stays deterministic
                            route.fulfill(status=200, content_type="text/html", body="")

                    page.route("**/*", _handle_route)
                    page.on(
                        "console",
                        lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
                    )
                    page.on("pageerror", lambda exc: page_errors.append(str(exc)))
                    page.on(
                        "response",
                        lambda resp: failed_local_requests.append(f"{resp.status} {resp.url}")
                        if resp.url.startswith(base_url) and resp.status >= 400
                        else None,
                    )

                    resp = page.goto(page_url, wait_until="networkidle", timeout=20000)
                    status = resp.status if resp is not None else 0
                    if status != 200:
                        errors.append(f"[{vp_name}] Expected HTTP 200 for {page_url}, got {status}.")

                    page.wait_for_timeout(120)
                    metrics = page.evaluate(STRUCTURE_CHECK_JS)

                    # Overflow check
                    if metrics["scrollWidth"] > metrics["clientWidth"]:
                        errors.append(
                            f"[{vp_name} {width}x{height}] Horizontal overflow detected: "
                            f"scrollWidth={metrics['scrollWidth']} > clientWidth={metrics['clientWidth']}."
                        )
                    if metrics["bodyScrollWidth"] > metrics["clientWidth"]:
                        errors.append(
                            f"[{vp_name} {width}x{height}] Body horizontal overflow detected: "
                            f"body.scrollWidth={metrics['bodyScrollWidth']} > clientWidth={metrics['clientWidth']}."
                        )

                    # Structural checks (run once on desktop to avoid duplicate error spam)
                    if vp_name == "desktop":
                        if not metrics["topAd"]:
                            errors.append("Missing AD_SLOT_TOP ([data-ad-slot='top']).")
                        if not metrics["midAd"]:
                            errors.append("Missing AD_SLOT_MIDDLE ([data-ad-slot='middle']).")
                        if not metrics["hasCalcCard"]:
                            errors.append("Missing interactive tool container (.calc-card).")
                        if metrics["proseTables"] < 1 and metrics["allTables"] < 1:
                            errors.append("Missing examples/reference <table> on tool page.")
                        if not metrics["faqHeading"] or metrics["faqCount"] < 3:
                            errors.append(
                                f"FAQ check failed: faqHeading={metrics['faqHeading']}, "
                                f"faqCount={metrics['faqCount']} (expected >= 3)."
                            )
                        if not metrics["hasRelatedHeading"] or metrics["relatedLinkCount"] < 3:
                            errors.append(
                                f"Related Tools check failed: heading={metrics['hasRelatedHeading']}, "
                                f"links={metrics['relatedLinkCount']} (expected >= 3)."
                            )
                        if metrics["inlineHandlers"] > 0:
                            errors.append(
                                f"Found {metrics['inlineHandlers']} disallowed inline event handler(s) "
                                "(onclick/onchange/oninput) inside .calc-card."
                            )

                        report["interactive"] = _run_interactive_checks(page, errors)

                        # Re-check overflow after interactions
                        post_metrics = page.evaluate(STRUCTURE_CHECK_JS)
                        if post_metrics["scrollWidth"] > post_metrics["clientWidth"]:
                            errors.append(
                                f"[{vp_name} post-interaction] Horizontal overflow: "
                                f"scrollWidth={post_metrics['scrollWidth']} > clientWidth={post_metrics['clientWidth']}."
                            )
                    else:
                        # On mobile, also click first non-active preset and re-check horizontal scroll
                        presets = page.locator(".calc-card .preset-btn")
                        if presets.count() >= 2 and presets.nth(1).is_visible():
                            presets.nth(1).click(timeout=3000)
                            page.wait_for_timeout(80)
                            post_mob = page.evaluate(STRUCTURE_CHECK_JS)
                            if post_mob["scrollWidth"] > post_mob["clientWidth"]:
                                errors.append(
                                    f"[mobile post-preset] Horizontal overflow: "
                                    f"scrollWidth={post_mob['scrollWidth']} > clientWidth={post_mob['clientWidth']}."
                                )

                    if console_errors:
                        errors.append(f"[{vp_name}] console.error ({len(console_errors)}): " + " ; ".join(console_errors[:5]))
                    if page_errors:
                        errors.append(f"[{vp_name}] uncaught pageerror ({len(page_errors)}): " + " ; ".join(page_errors[:5]))
                    if failed_local_requests:
                        errors.append(f"[{vp_name}] failed local requests: " + " ; ".join(failed_local_requests[:5]))

                    report["viewports"][vp_name] = {
                        "http_status": status,
                        "viewport": f"{width}x{height}",
                        "scrollWidth": metrics["scrollWidth"],
                        "clientWidth": metrics["clientWidth"],
                        "console_errors": len(console_errors),
                        "page_errors": len(page_errors),
                        "failed_local_requests": len(failed_local_requests),
                    }
                    context.close()
            finally:
                browser.close()

    passed = len(errors) == 0
    report["passed"] = passed
    report["errors"] = errors
    return passed, errors, report


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Playwright Chromium QA gate on DeskCheatSheet tools.")
    parser.add_argument("--slug", help="Single tool slug to verify (e.g. vlookup-to-xlookup-converter).")
    parser.add_argument("--all", action="store_true", help="Verify all tools listed in tools_registry.json.")
    parser.add_argument("--dist-dir", type=Path, default=DIST_DIR, help="Path to built dist/ directory.")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON output.")
    args = parser.parse_args()

    if not args.slug and not args.all:
        parser.error("Specify --slug <tool-slug> or --all.")

    slugs: List[str] = []
    if args.all:
        tools = build.load_tools_registry()
        slugs = [t["slug"] for t in tools]
    else:
        slugs = [args.slug]

    all_passed = True
    results: List[Dict[str, Any]] = []
    for slug in slugs:
        passed, errs, rep = run_tool_qa(slug, dist_dir=args.dist_dir)
        results.append(rep)
        if not passed:
            all_passed = False
        if not args.json:
            status_tag = "PASS" if passed else "FAIL"
            d = rep.get("viewports", {}).get("desktop", {})
            m = rep.get("viewports", {}).get("mobile", {})
            print(
                f"[QA {status_tag}] /calculators/{slug}/ | "
                f"desktop={d.get('http_status', '?')} ({d.get('scrollWidth', '?')}/{d.get('clientWidth', '?')}px, err={d.get('console_errors', '?')}/{d.get('page_errors', '?')}) | "
                f"mobile={m.get('http_status', '?')} ({m.get('scrollWidth', '?')}/{m.get('clientWidth', '?')}px, err={m.get('console_errors', '?')}/{m.get('page_errors', '?')}) | "
                f"reactive={rep.get('interactive', {}).get('observed_change', False)}"
            )
            for e in errs:
                print(f"    ERROR: {e}")

    if args.json:
        print(json.dumps({"passed": all_passed, "results": results}, indent=2, ensure_ascii=False))

    sys.exit(0 if all_passed else 1)


if __name__ == "__main__":
    main()
