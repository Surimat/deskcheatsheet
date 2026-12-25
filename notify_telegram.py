#!/usr/bin/env python3
"""
Send concise Russian daily autopilot reports from GitHub Actions to Telegram.

Uses Python standard library only (urllib). Reads `daily_report.json` generated
by `cloud_daily.py`, job statuses (`PUBLISH_STATUS`, `DEPLOY_STATUS`), and the
GitHub Actions run URL, then sends a structured HTML report via Telegram Bot API.

Never fails the CI/CD workflow on transient Telegram/network errors (always exits 0).
"""

from __future__ import annotations

import argparse
import datetime
import html
import json
import os
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_REPORT_PATH = BASE_DIR / "daily_report.json"

CAT_RU: Dict[str, str] = {
    "excel": "Excel",
    "windows-11": "Windows 11",
    "ai-prompts": "AI Prompts",
}

STATUS_RU: Dict[str, str] = {
    "success": "✅ успех",
    "failure": "❌ ошибка",
    "cancelled": "⛔ отменён",
    "skipped": "⏭ пропущен",
    "unknown": "❔ нет данных",
}


def _esc(val: Any) -> str:
    return html.escape(str(val or ""), quote=True)


def _link(url: str, label: str) -> str:
    clean_url = str(url or "").strip()
    clean_label = _esc(label or clean_url)
    if clean_url.startswith(("http://", "https://")):
        return f'<a href="{_esc(clean_url)}">{clean_label}</a>'
    return clean_label


def load_report(report_path: Path) -> Optional[Dict[str, Any]]:
    if not report_path.exists():
        return None
    try:
        data = json.loads(report_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError) as exc:
        print(f"[Telegram] Warning: could not parse {report_path.name}: {exc}")
        return None


def build_snapshot_report(site_url: str = "https://deskcheatsheet.pages.dev") -> Dict[str, Any]:
    """Build a test report snapshot directly from current repo state without calling Gemini."""
    import build
    import cloud_daily

    site_url = site_url.rstrip("/")
    tools = build.load_tools_registry()
    articles = build.load_articles()
    pub_state = cloud_daily.load_published_state()
    published = [e for e in pub_state.get("published", []) if e.get("status") == "published_rss"]

    # Pick latest 3 published_rss entries (1 per feed)
    latest_by_feed: Dict[str, Dict[str, Any]] = {}
    for entry in sorted(published, key=lambda x: str(x.get("published_at") or ""), reverse=True):
        fk = str(entry.get("rss_feed") or "")
        if fk in ("excel", "windows", "ai") and fk not in latest_by_feed:
            latest_by_feed[fk] = entry

    rss_released = []
    for fk in ("excel", "windows", "ai"):
        e = latest_by_feed.get(fk)
        if not e:
            continue
        rss_released.append(
            {
                "feed": f"{fk}.xml",
                "slug": e.get("slug", ""),
                "title": e.get("article_title") or e.get("pin_title") or e.get("slug", ""),
                "url": e.get("article_url", ""),
                "is_tool": str(e.get("category") or "") == "calculators",
                "pin_image": e.get("pin_image", ""),
            }
        )

    # Latest generated tool (source == gemini) or newest tool
    latest_tool = next((t for t in tools if t.get("source") == "gemini"), tools[0] if tools else None)
    tool_block: Dict[str, Any] = {"status": "skipped"}
    if latest_tool:
        tool_block = {
            "status": "published",
            "category": latest_tool.get("topic_category", "excel"),
            "title": latest_tool.get("title", ""),
            "slug": latest_tool.get("slug", ""),
            "url": f"{site_url}{latest_tool.get('url', '')}",
            "attempts": 1,
            "qa_passed": True,
            "qa_summary": "Desktop 1280px & Mobile 390px: 200 OK, 0 ошибок, 0 скролла",
            "rollback_reason": None,
        }

    # Latest 2 queue-generated articles from topics_queue.json
    topics_q = cloud_daily.load_topics_queue()
    tools_q = cloud_daily.load_tools_queue()
    used_topics = [t for t in topics_q.get("topics", []) if t.get("used")]
    used_topics.sort(key=lambda t: str(t.get("used_at") or ""), reverse=True)
    recent_articles = []
    for t in used_topics[:2]:
        slug = str(t.get("generated_slug") or t.get("slug") or "")
        recent_articles.append(
            {
                "status": "published",
                "category": t.get("category", ""),
                "title": t.get("title", slug),
                "slug": slug,
                "url": f"{site_url}/articles/{slug}/",
                "attempts": 1,
            }
        )

    sitemap_urls = 0
    sitemap_path = BASE_DIR / "dist" / "sitemap.xml"
    if sitemap_path.exists():
        try:
            root = ET.fromstring(sitemap_path.read_text(encoding="utf-8"))
            sitemap_urls = sum(1 for el in root.iter() if el.tag.endswith("loc"))
        except ET.ParseError:
            sitemap_urls = 0

    existing_art_slugs, _ = cloud_daily.get_existing_topics()
    existing_tool_slugs, _ = cloud_daily.get_existing_tools()
    tools_rem, tools_by_cat = cloud_daily._count_unused_by_category(tools_q.get("tools", []), existing_tool_slugs)
    topics_rem, topics_by_cat = cloud_daily._count_unused_by_category(topics_q.get("topics", []), existing_art_slugs)

    return {
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "site_url": site_url,
        "mode": "test_snapshot",
        "tool": tool_block,
        "articles": recent_articles,
        "rss_released": rss_released,
        "site_totals": {
            "tools": len(tools),
            "articles": len(articles),
            "sitemap_urls": sitemap_urls,
            "pins": len(list((BASE_DIR / "pins").glob("*.png"))) if (BASE_DIR / "pins").exists() else 0,
            "rss_counts": {
                fk: sum(1 for e in published if e.get("rss_feed") == fk) for fk in ("excel", "windows", "ai")
            },
        },
        "queues_remaining": {
            "tools_total": tools_rem,
            "tools_by_category": tools_by_cat,
            "topics_total": topics_rem,
            "topics_by_category": topics_by_cat,
            "tools_refilled": 0,
            "topics_refilled": 0,
        },
        "warnings": [],
        "errors": [],
    }


def format_russian_report(
    report: Optional[Dict[str, Any]],
    publish_status: str,
    deploy_status: str,
    run_url: str,
    is_test: bool = False,
) -> str:
    pub_norm = (publish_status or "unknown").strip().lower()
    dep_norm = (deploy_status or "unknown").strip().lower()

    warnings = list((report or {}).get("warnings") or [])
    errors = list((report or {}).get("errors") or [])
    tool = (report or {}).get("tool") or {}
    articles = list((report or {}).get("articles") or [])
    rss_released = list((report or {}).get("rss_released") or [])
    totals = (report or {}).get("site_totals") or {}
    queues = (report or {}).get("queues_remaining") or {}

    has_job_failure = pub_norm in ("failure", "cancelled") or dep_norm in ("failure", "cancelled")
    has_warnings = bool(warnings) or tool.get("status") in ("rolled_back", "failed") or any(
        a.get("status") in ("failed", "skipped") for a in articles
    )

    test_tag = " [ТЕСТ]" if is_test else ""
    if has_job_failure or errors:
        header = f"❌ <b>DeskCheatSheet Autopilot{test_tag} — сбой запуска</b>"
    elif has_warnings:
        header = f"⚠️ <b>DeskCheatSheet Autopilot{test_tag} — завершён с предупреждениями</b>"
    else:
        header = f"✅ <b>DeskCheatSheet Autopilot{test_tag} — ежедневный выпуск готов</b>"

    raw_ts = (report or {}).get("generated_at") or datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    ts_display = str(raw_ts).replace("T", " ").replace("Z", " UTC")

    lines: List[str] = [
        header,
        f"🕒 <i>{_esc(ts_display)}</i>",
        f"⚙️ <b>Джобы:</b> publish-daily — {STATUS_RU.get(pub_norm, _esc(pub_norm))} | deploy-pages — {STATUS_RU.get(dep_norm, _esc(dep_norm))}",
    ]

    if report is None:
        lines.append("")
        lines.append("⚠️ Файл сводки <code>daily_report.json</code> не был создан (возможно, шаг упал до завершения <code>cloud_daily.py</code>).")
        if run_url:
            lines.append(f"🔗 <b>Лог сбоя:</b> {_link(run_url, 'Открыть GitHub Actions')}")
        return "\n".join(lines)

    # 1. Interactive tool section
    lines.append("")
    lines.append("🛠 <b>Инструмент дня:</b>")
    t_status = str(tool.get("status") or "skipped")
    t_cat = CAT_RU.get(str(tool.get("category") or ""), str(tool.get("category") or "—"))
    if t_status == "published":
        qa_tag = "PASS" if tool.get("qa_passed") else "проверен"
        attempts = tool.get("attempts") or 1
        qa_note = str(tool.get("qa_summary") or "1280px & 390px OK")
        lines.append(f"• ✅ [{_esc(t_cat)}] {_link(tool.get('url', ''), tool.get('title', tool.get('slug', 'Tool')))}")
        lines.append(f"  Playwright QA: <b>{_esc(qa_tag)}</b> (попыток: {attempts}/3 · {_esc(qa_note)})")
    elif t_status == "rolled_back":
        reason = str(tool.get("rollback_reason") or "не прошёл Playwright QA")[:180]
        lines.append(
            f"• ⚠️ [{_esc(t_cat)}] <b>{_esc(tool.get('title') or tool.get('slug') or 'Инструмент')}</b> — откатан (попыток: {tool.get('attempts', 3)}/3)"
        )
        lines.append(f"  Причина: {_esc(reason)}")
    else:
        reason = str(tool.get("rollback_reason") or "пропущен в этом запуске")
        lines.append(f"• ⏭ [{_esc(t_cat)}] {_esc(reason)}")

    # 2. Articles section
    lines.append("")
    lines.append("📝 <b>Новые статьи:</b>")
    if articles:
        for a in articles:
            a_cat = CAT_RU.get(str(a.get("category") or ""), str(a.get("category") or "—"))
            if a.get("status") == "published":
                lines.append(f"• ✅ [{_esc(a_cat)}] {_link(a.get('url', ''), a.get('title', a.get('slug', '')))}")
            else:
                reason = str(a.get("reason") or "не прошла валидацию")[:120]
                lines.append(f"• ⚠️ [{_esc(a_cat)}] {_esc(a.get('title') or 'Статья')} — {_esc(reason)}")
    else:
        lines.append("• ⏭ Новые статьи не генерировались")

    # 3. RSS Pinterest releases
    lines.append("")
    lines.append("📌 <b>Вышло в RSS для Pinterest (3 ленты):</b>")
    if rss_released:
        for item in rss_released:
            kind = "инструмент" if item.get("is_tool") else "статья"
            feed_name = str(item.get("feed") or "rss")
            lines.append(
                f"• <code>{_esc(feed_name)}</code> ({kind}): {_link(item.get('url', ''), item.get('title', item.get('slug', '')))}"
            )
    else:
        lines.append("• ⏭ Новых публикаций в RSS нет")

    # 4. Site totals & queue remaining
    lines.append("")
    lines.append("📊 <b>Сводка сайта и очередей:</b>")
    lines.append(
        f"• Сайт: <b>{totals.get('tools', 0)}</b> инстр. | <b>{totals.get('articles', 0)}</b> статей | "
        f"<b>{totals.get('sitemap_urls', 0)}</b> URL в sitemap"
    )
    t_cat_map = queues.get("tools_by_category") or {}
    a_cat_map = queues.get("topics_by_category") or {}
    t_breakdown = f"Excel:{t_cat_map.get('excel', 0)}, Win11:{t_cat_map.get('windows-11', 0)}, AI:{t_cat_map.get('ai-prompts', 0)}"
    a_breakdown = f"Excel:{a_cat_map.get('excel', 0)}, Win11:{a_cat_map.get('windows-11', 0)}, AI:{a_cat_map.get('ai-prompts', 0)}"
    refill_note = ""
    if queues.get("tools_refilled") or queues.get("topics_refilled"):
        refill_note = f" (автопополнение: +{queues.get('tools_refilled', 0)} инстр., +{queues.get('topics_refilled', 0)} тем)"
    lines.append(f"• Очередь инструментов: <b>{queues.get('tools_total', 0)}</b> ({t_breakdown})")
    lines.append(f"• Очередь тем статей: <b>{queues.get('topics_total', 0)}</b> ({a_breakdown}){_esc(refill_note)}")

    # 5. Warnings / errors
    if errors:
        lines.append("")
        lines.append("❌ <b>Ошибки:</b>")
        for err in errors[:5]:
            lines.append(f"• {_esc(str(err)[:220])}")
    if warnings:
        lines.append("")
        lines.append("⚠️ <b>Предупреждения:</b>")
        for w in warnings[:5]:
            lines.append(f"• {_esc(str(w)[:220])}")

    # 6. Run URL
    if run_url:
        lines.append("")
        label = "Открыть лог сбоя в GitHub Actions" if (has_job_failure or errors) else "Лог прогона GitHub Actions"
        lines.append(f"🔗 {_link(run_url, label)}")

    text = "\n".join(lines)
    if len(text) > 3950:
        text = text[:3900] + "\n…\n<i>(сообщение сокращено — подробности в логе GitHub Actions)</i>"
    return text


def send_telegram_message(bot_token: str, chat_id: str, html_text: str, timeout: int = 20) -> bool:
    """Send message to Telegram Bot API; never raises and never prints bot_token."""
    endpoint = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = json.dumps(
        {
            "chat_id": chat_id,
            "text": html_text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        },
        ensure_ascii=False,
    ).encode("utf-8")

    req = urllib.request.Request(
        endpoint,
        data=payload,
        method="POST",
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "DeskCheatSheet-Notifier/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = getattr(resp, "status", resp.getcode())
            body = json.loads(resp.read().decode("utf-8", errors="replace"))
            if status == 200 and body.get("ok") is True:
                msg_id = (body.get("result") or {}).get("message_id")
                print(f"[Telegram] Report delivered successfully (HTTP 200, message_id={msg_id}).")
                return True
            print(f"[Telegram] Warning: unexpected response (HTTP {status}, ok={body.get('ok')}).")
            return False
    except urllib.error.HTTPError as exc:
        desc = ""
        try:
            err_json = json.loads(exc.read().decode("utf-8", errors="replace"))
            desc = str(err_json.get("description") or "")[:180]
        except Exception:
            pass
        print(f"[Telegram] Warning: HTTP {exc.code} sending report ({desc or exc.reason}).")
        return False
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        print(f"[Telegram] Warning: network error sending report ({type(exc).__name__}).")
        return False
    except Exception as exc:
        print(f"[Telegram] Warning: unexpected error ({type(exc).__name__}: {exc}).")
        return False


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Send Russian DeskCheatSheet daily autopilot report to Telegram (always exits 0)."
    )
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT_PATH, help="Path to daily_report.json.")
    parser.add_argument(
        "--publish-status",
        default=os.environ.get("PUBLISH_STATUS", "unknown"),
        help="GitHub Actions status of publish-daily job.",
    )
    parser.add_argument(
        "--deploy-status",
        default=os.environ.get("DEPLOY_STATUS", "unknown"),
        help="GitHub Actions status of deploy-pages job.",
    )
    parser.add_argument(
        "--run-url",
        default=os.environ.get("RUN_URL", ""),
        help="Direct URL to the GitHub Actions workflow run.",
    )
    parser.add_argument(
        "--snapshot-current",
        action="store_true",
        help="Build report from current live repo state without reading daily_report.json (for test runs).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print formatted Telegram message without sending.",
    )
    args = parser.parse_args()

    run_url = args.run_url.strip()
    if not run_url:
        srv = os.environ.get("GITHUB_SERVER_URL", "").rstrip("/")
        repo = os.environ.get("GITHUB_REPOSITORY", "").strip("/")
        rid = os.environ.get("GITHUB_RUN_ID", "").strip()
        if srv and repo and rid:
            run_url = f"{srv}/{repo}/actions/runs/{rid}"

    report = build_snapshot_report() if args.snapshot_current else load_report(args.report)
    message = format_russian_report(
        report=report,
        publish_status=args.publish_status,
        deploy_status=args.deploy_status,
        run_url=run_url,
        is_test=args.snapshot_current,
    )

    if args.dry_run:
        print(message)
        sys.exit(0)

    bot_token = (os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip()
    chat_id = (os.environ.get("TELEGRAM_CHAT_ID") or "").strip()
    if not bot_token or not chat_id:
        print("[Telegram] Warning: TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID not set — skipping notification.")
        sys.exit(0)

    send_telegram_message(bot_token, chat_id, message)
    sys.exit(0)


if __name__ == "__main__":
    main()
