/**
 * Cloudflare Pages Function: POST /api/stat-bot
 * Interactive 4-button Telegram admin bot webhook for @DeskCheatSheet_Statistic_bot.
 *
 * Security:
 *   - Verifies X-Telegram-Bot-Api-Secret-Token === env.STAT_BOT_WEBHOOK_SECRET (HTTP 403 on mismatch)
 *   - Verifies sender chat.id === env.TELEGRAM_CHAT_ID (silently ignores other chats with HTTP 200)
 *
 * Required encrypted Pages secrets (production):
 *   - STAT_BOT_TOKEN
 *   - STAT_BOT_WEBHOOK_SECRET
 *   - TELEGRAM_CHAT_ID
 *   - CLOUDFLARE_ACCOUNT_ID
 *   - CLOUDFLARE_RUM_SITE_TAG
 *   - CLOUDFLARE_ANALYTICS_TOKEN
 *   - GITHUB_ACTION_TOKEN
 */

const SITE_URL = "https://deskcheatsheet.pages.dev";
const GH_REPO = "Surimat/deskcheatsheet";
const GH_WORKFLOW_FILE = "daily_autopilot.yml";
const GH_WORKFLOW_URL = `https://github.com/${GH_REPO}/actions/workflows/${GH_WORKFLOW_FILE}`;
const GH_401_HINT = "Чтобы исправить, отправь агенту: Продли GITHUB_ACTION_TOKEN по инструкции из SECRETS_GUIDE.md";
const CF_GRAPHQL_URL = "https://api.cloudflare.com/client/v4/graphql";
const DEFAULT_RUM_SITE_TAG = "864f03f2878c45e4b54fcefa77657a13";
const QUEUE_LOW_WATERMARK = 20;
const DAILY_TOOLS_RATE = 3;
const DAILY_ARTICLES_RATE = 12;

const BTN_TRAFFIC = "📊 Трафик и сводка";
const BTN_HEALTH = "🩺 Проверка сайта";
const BTN_CONTENT = "📦 Контент и очереди";
const BTN_DISPATCH = "🚀 Внеплановый выпуск";

const CB_DISPATCH_CONFIRM = "dispatch:confirm";
const CB_DISPATCH_CANCEL = "dispatch:cancel";

const MAIN_KEYBOARD = {
  keyboard: [
    [{ text: BTN_TRAFFIC }, { text: BTN_HEALTH }],
    [{ text: BTN_CONTENT }, { text: BTN_DISPATCH }],
  ],
  resize_keyboard: true,
  is_persistent: true,
};

const HEALTH_TARGETS = [
  { path: "/", label: "Главная" },
  { path: "/sitemap.xml", label: "/sitemap.xml" },
  { path: "/llms.txt", label: "/llms.txt" },
  { path: "/contact/", label: "/contact/" },
  { path: "/rss/excel.xml", label: "/rss/excel.xml" },
  { path: "/rss/windows.xml", label: "/rss/windows.xml" },
  { path: "/rss/ai.xml", label: "/rss/ai.xml" },
];

const QUEUE_CATEGORIES = [
  "excel",
  "google-sheets",
  "windows-11",
  "sql-regex",
  "dev-tools",
  "ai-prompts",
];

const CAT_LABELS = {
  excel: "Excel",
  "google-sheets": "Sheets",
  "windows-11": "Win 11",
  "sql-regex": "SQL",
  "dev-tools": "Dev",
  "ai-prompts": "AI",
};

const CF_RUM_QUERY = `
query DeskCheatSheetRum($accountTag: string!, $siteTag: string!, $since24h: Time!, $since7d: Time!, $until: Time!) {
  viewer {
    accounts(filter: { accountTag: $accountTag }) {
      totals24h: rumPageloadEventsAdaptiveGroups(
        limit: 1
        filter: { siteTag: $siteTag, datetime_geq: $since24h, datetime_leq: $until }
      ) {
        count
        sum { visits }
      }
      totals7d: rumPageloadEventsAdaptiveGroups(
        limit: 1
        filter: { siteTag: $siteTag, datetime_geq: $since7d, datetime_leq: $until }
      ) {
        count
        sum { visits }
      }
      topReferers: rumPageloadEventsAdaptiveGroups(
        limit: 8
        orderBy: [sum_visits_DESC, count_DESC]
        filter: { siteTag: $siteTag, datetime_geq: $since24h, datetime_leq: $until }
      ) {
        count
        sum { visits }
        dimensions { refererHost }
      }
      topPaths: rumPageloadEventsAdaptiveGroups(
        limit: 6
        orderBy: [count_DESC]
        filter: { siteTag: $siteTag, datetime_geq: $since24h, datetime_leq: $until }
      ) {
        count
        sum { visits }
        dimensions { requestPath }
      }
      topCountries: rumPageloadEventsAdaptiveGroups(
        limit: 6
        orderBy: [sum_visits_DESC, count_DESC]
        filter: { siteTag: $siteTag, datetime_geq: $since24h, datetime_leq: $until }
      ) {
        count
        sum { visits }
        dimensions { countryName }
      }
    }
  }
}
`.trim();

function jsonResponse(payload, status = 200) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store",
    },
  });
}

function escapeHtml(val) {
  return String(val ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function htmlLink(url, label) {
  const cleanUrl = String(url ?? "").trim();
  const cleanLabel = escapeHtml(label || cleanUrl);
  if (cleanUrl.startsWith("https://") || cleanUrl.startsWith("http://")) {
    return `<a href="${escapeHtml(cleanUrl)}">${cleanLabel}</a>`;
  }
  return cleanLabel;
}

function timingSafeEqualStr(a, b) {
  if (typeof a !== "string" || typeof b !== "string") return false;
  const enc = new TextEncoder();
  const ab = enc.encode(a);
  const bb = enc.encode(b);
  if (ab.length !== bb.length || ab.length === 0) return false;
  let diff = 0;
  for (let i = 0; i < ab.length; i += 1) {
    diff |= ab[i] ^ bb[i];
  }
  return diff === 0;
}

function pluralRu(n, form1, form2, form5) {
  const abs = Math.abs(Math.trunc(Number(n) || 0));
  if (abs % 100 >= 11 && abs % 100 <= 19) return form5;
  const mod = abs % 10;
  if (mod === 1) return form1;
  if (mod >= 2 && mod <= 4) return form2;
  return form5;
}

function formatMskParts(inputDate = new Date()) {
  const d = inputDate instanceof Date ? inputDate : new Date(inputDate);
  const valid = Number.isNaN(d.getTime()) ? new Date() : d;
  const msk = new Date(valid.getTime() + 3 * 3600 * 1000);
  const pad = (x) => String(x).padStart(2, "0");
  const dateStr = `${pad(msk.getUTCDate())}.${pad(msk.getUTCMonth() + 1)}.${msk.getUTCFullYear()}`;
  const timeStr = `${pad(msk.getUTCHours())}:${pad(msk.getUTCMinutes())} МСК`;
  return { dateStr, timeStr, fullStr: `${dateStr}, ${timeStr}` };
}

function formatDurationRu(seconds) {
  const total = Math.max(0, Math.round(Number(seconds) || 0));
  if (total <= 0) return "";
  const mins = Math.floor(total / 60);
  const secs = total % 60;
  const hours = Math.floor(mins / 60);
  const remMins = mins % 60;
  if (hours > 0) return `${hours} ч ${remMins} мин`;
  if (mins > 0) return `${mins} мин ${secs} сек`;
  return `${secs} сек`;
}

function formatDisplayPath(rawPath, maxLen = 34) {
  const p = String(rawPath || "/").trim() || "/";
  if (p === "/") return "Главная";
  if (p.length <= maxLen) return p;
  return `${p.slice(0, maxLen - 1).replace(/\/+$/, "")}…`;
}

async function fetchWithTimeout(url, options = {}, timeoutMs = 8000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetch(url, { ...options, signal: controller.signal });
  } finally {
    clearTimeout(timer);
  }
}

async function telegramApi(botToken, method, body, timeoutMs = 15000) {
  try {
    const resp = await fetchWithTimeout(
      `https://api.telegram.org/bot${botToken}/${method}`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json; charset=utf-8" },
        body: JSON.stringify(body),
      },
      timeoutMs
    );
    return await resp.json().catch(() => null);
  } catch {
    return null;
  }
}

async function sendHtmlMessage(botToken, chatId, text, replyMarkup = MAIN_KEYBOARD) {
  const payload = {
    chat_id: chatId,
    text,
    parse_mode: "HTML",
    disable_web_page_preview: true,
  };
  if (replyMarkup) {
    payload.reply_markup = replyMarkup;
  }
  return telegramApi(botToken, "sendMessage", payload);
}

async function editHtmlMessage(botToken, chatId, messageId, text, replyMarkup = null) {
  const payload = {
    chat_id: chatId,
    message_id: messageId,
    text,
    parse_mode: "HTML",
    disable_web_page_preview: true,
  };
  if (replyMarkup !== null) {
    payload.reply_markup = replyMarkup;
  }
  return telegramApi(botToken, "editMessageText", payload);
}

async function answerCallback(botToken, callbackQueryId, text = "") {
  return telegramApi(botToken, "answerCallbackQuery", {
    callback_query_id: callbackQueryId,
    text,
    show_alert: false,
  });
}

async function sendTyping(botToken, chatId) {
  return telegramApi(
    botToken,
    "sendChatAction",
    { chat_id: chatId, action: "typing" },
    4000
  );
}

function getEnvString(env, key) {
  const v = env && env[key];
  return v != null ? String(v).trim() : "";
}

async function fetchCloudflareAnalytics(env) {
  const accountId = getEnvString(env, "CLOUDFLARE_ACCOUNT_ID");
  const apiToken = getEnvString(env, "CLOUDFLARE_ANALYTICS_TOKEN");
  const siteTag = getEnvString(env, "CLOUDFLARE_RUM_SITE_TAG") || DEFAULT_RUM_SITE_TAG;

  if (!accountId || !apiToken) {
    return { ok: false, note: "Не настроены ключи Cloudflare Analytics" };
  }

  const now = new Date();
  const since24h = new Date(now.getTime() - 24 * 3600 * 1000).toISOString();
  const since7d = new Date(now.getTime() - 7 * 24 * 3600 * 1000).toISOString();
  const until = now.toISOString();

  let resp;
  try {
    resp = await fetchWithTimeout(
      CF_GRAPHQL_URL,
      {
        method: "POST",
        headers: {
          Authorization: `Bearer ${apiToken}`,
          "Content-Type": "application/json; charset=utf-8",
          "User-Agent": "DeskCheatSheet-StatBot/1.0",
        },
        body: JSON.stringify({
          query: CF_RUM_QUERY,
          variables: { accountTag: accountId, siteTag, since24h, since7d, until },
        }),
      },
      10000
    );
  } catch (err) {
    const label = err && err.name === "AbortError" ? "таймаут" : "ошибка сети";
    return { ok: false, note: `Cloudflare Analytics временно недоступен (${label})` };
  }

  if (resp.status === 401 || resp.status === 403) {
    return { ok: false, note: `Нет доступа к Account Analytics (HTTP ${resp.status})` };
  }
  if (!resp.ok) {
    return { ok: false, note: `Cloudflare Analytics вернул HTTP ${resp.status}` };
  }

  const data = await resp.json().catch(() => null);
  if (!data) {
    return { ok: false, note: "Некорректный ответ Cloudflare Analytics" };
  }
  if (Array.isArray(data.errors) && data.errors.length > 0) {
    const msg = String(data.errors[0]?.message || "GraphQL error");
    if (/auth|permission|forbidden|unauthorized|not allowed/i.test(msg)) {
      return { ok: false, note: "У токена нет права Account Analytics: Read" };
    }
    return { ok: false, note: `Ошибка Cloudflare GraphQL (${msg.slice(0, 70)})` };
  }

  const acct = data?.data?.viewer?.accounts?.[0] || {};
  const extractTotals = (groups) => {
    let visits = 0;
    let pageviews = 0;
    for (const g of groups || []) {
      pageviews += Number(g?.count || 0);
      visits += Number(g?.sum?.visits || 0);
    }
    return { visits, pageviews };
  };

  const t24 = extractTotals(acct.totals24h);
  const t7 = extractTotals(acct.totals7d);

  const refMap = new Map();
  for (const g of acct.topReferers || []) {
    const host = String(g?.dimensions?.refererHost || "").trim().toLowerCase();
    const label = host || "direct";
    const v = Number(g?.sum?.visits || 0);
    const c = Number(g?.count || 0);
    const prev = refMap.get(label) || [0, 0];
    refMap.set(label, [prev[0] + v, prev[1] + c]);
  }
  const topReferers = Array.from(refMap.entries())
    .filter(([, vals]) => vals[0] > 0 || vals[1] > 0)
    .sort((a, b) => b[1][0] - a[1][0] || b[1][1] - a[1][1])
    .slice(0, 3)
    .map(([name]) => name);

  const topPaths = (acct.topPaths || [])
    .filter((g) => Number(g?.count || 0) > 0)
    .slice(0, 3)
    .map((g) => formatDisplayPath(g?.dimensions?.requestPath || "/"));

  const topCountries = (acct.topCountries || [])
    .filter((g) => Number(g?.sum?.visits || 0) > 0 || Number(g?.count || 0) > 0)
    .slice(0, 3)
    .map((g) => String(g?.dimensions?.countryName || "").trim() || "Unknown");

  return {
    ok: true,
    visits24h: t24.visits,
    pageviews24h: t24.pageviews,
    visits7d: t7.visits,
    pageviews7d: t7.pageviews,
    topReferers,
    topPaths,
    topCountries,
  };
}

function ghHeaders(token, accept = "application/vnd.github+json") {
  const headers = {
    Accept: accept,
    "User-Agent": "DeskCheatSheet-StatBot/1.0",
    "X-GitHub-Api-Version": "2022-11-28",
    "Cache-Control": "no-cache",
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  return headers;
}

async function fetchLatestAutopilotRun(env) {
  const ghToken = getEnvString(env, "GITHUB_ACTION_TOKEN");
  try {
    const resp = await fetchWithTimeout(
      `https://api.github.com/repos/${GH_REPO}/actions/workflows/${GH_WORKFLOW_FILE}/runs?per_page=1`,
      { headers: ghHeaders(ghToken) },
      8000
    );
    if (!resp.ok) {
      if (resp.status === 401) {
        return {
          ok: false,
          note: `GitHub API HTTP 401. ${GH_401_HINT}`,
        };
      }
      return { ok: false, note: `GitHub API HTTP ${resp.status}` };
    }
    const payload = await resp.json().catch(() => null);
    const run = payload?.workflow_runs?.[0];
    if (!run) {
      return { ok: true, empty: true };
    }
    let durationSec = 0;
    if (run.run_started_at && run.updated_at && run.status === "completed") {
      const diff = (new Date(run.updated_at).getTime() - new Date(run.run_started_at).getTime()) / 1000;
      if (Number.isFinite(diff) && diff > 0) durationSec = Math.round(diff);
    }
    return {
      ok: true,
      empty: false,
      id: run.id,
      status: String(run.status || ""),
      conclusion: String(run.conclusion || ""),
      event: String(run.event || ""),
      createdAt: run.created_at || run.run_started_at || "",
      htmlUrl: String(run.html_url || GH_WORKFLOW_URL),
      durationSec,
    };
  } catch (err) {
    const label = err && err.name === "AbortError" ? "таймаут" : "ошибка сети";
    return { ok: false, note: `GitHub API недоступен (${label})` };
  }
}

function mapRunStatusRu(run) {
  if (!run || !run.ok) return { dot: "🟡", label: run?.note || "нет данных" };
  if (run.empty) return { dot: "🟡", label: "прогонов еще не было" };
  if (run.status !== "completed") {
    return { dot: "🟡", label: run.status === "in_progress" ? "выполняется сейчас" : "в очереди" };
  }
  if (run.conclusion === "success") return { dot: "🟢", label: "успех" };
  if (run.conclusion === "cancelled") return { dot: "🟡", label: "отменен" };
  return { dot: "🔴", label: `сбой (${run.conclusion || "failure"})` };
}

async function handleTrafficSummary(env, botToken, chatId) {
  const nowMsk = formatMskParts();
  const [analytics, lastRun] = await Promise.all([
    fetchCloudflareAnalytics(env),
    fetchLatestAutopilotRun(env),
  ]);

  const runState = mapRunStatusRu(lastRun);
  const topDot =
    runState.dot === "🔴" ? "🔴" : !analytics.ok || runState.dot === "🟡" ? "🟡" : "🟢";
  const topStatus =
    topDot === "🔴"
      ? "Есть сбой автопилота"
      : topDot === "🟡"
        ? "Есть заметки"
        : "Все системы работают";

  const lines = [
    `${topDot} <b>DeskCheatSheet</b> · ${nowMsk.dateStr}`,
    `<i>${topStatus} · ${nowMsk.timeStr}</i>`,
    "",
    "📈 <b>Трафик</b>",
  ];

  if (analytics.ok) {
    const v7w = pluralRu(analytics.visits7d, "визит", "визита", "визитов");
    const pv7w = pluralRu(analytics.pageviews7d, "просмотр", "просмотра", "просмотров");
    if (analytics.visits24h === 0 && analytics.pageviews24h === 0) {
      lines.push(
        `24 часа: 0 визитов · 7 дней: ${analytics.visits7d} ${v7w}, ${analytics.pageviews7d} ${pv7w}`
      );
    } else {
      const v24w = pluralRu(analytics.visits24h, "визит", "визита", "визитов");
      const pv24w = pluralRu(analytics.pageviews24h, "просмотр", "просмотра", "просмотров");
      lines.push(
        `24 часа: <b>${analytics.visits24h} ${v24w}</b> · ${analytics.pageviews24h} ${pv24w}`
      );
      lines.push(
        `7 дней: ${analytics.visits7d} ${v7w} · ${analytics.pageviews7d} ${pv7w}`
      );
      if (analytics.topReferers.length > 0) {
        lines.push(`Источники: ${analytics.topReferers.map(escapeHtml).join(", ")}`);
      }
      if (analytics.topPaths.length > 0) {
        lines.push(`Страницы: ${analytics.topPaths.map(escapeHtml).join(", ")}`);
      }
      if (analytics.topCountries.length > 0) {
        lines.push(`Страны: ${analytics.topCountries.map(escapeHtml).join(", ")}`);
      }
    }
  } else {
    lines.push(escapeHtml(analytics.note));
  }

  lines.push("");
  lines.push("⚙️ <b>Последний выпуск</b>");
  if (lastRun.ok && !lastRun.empty) {
    const runTime = formatMskParts(lastRun.createdAt).fullStr;
    lines.push(`Статус: <b>${escapeHtml(runState.label)}</b> · ${runTime}`);
  } else {
    lines.push(escapeHtml(runState.label));
  }

  const tech = ["<b>Технические детали</b>", ""];
  tech.push(`Сайт: ${htmlLink(`${SITE_URL}/`, "deskcheatsheet.pages.dev")}`);
  tech.push(`Аналитика: ${analytics.ok ? "Cloudflare GraphQL OK" : escapeHtml(analytics.note)}`);
  if (lastRun.ok && !lastRun.empty) {
    const dur = formatDurationRu(lastRun.durationSec);
    const trigger = lastRun.event === "schedule" ? "по расписанию" : lastRun.event || "manual";
    tech.push(`Прогон #${escapeHtml(lastRun.id)}: ${escapeHtml(trigger)}${dur ? ` · ${escapeHtml(dur)}` : ""}`);
    tech.push("");
    tech.push(htmlLink(lastRun.htmlUrl, "Открыть лог GitHub Actions"));
  } else {
    tech.push("");
    tech.push(htmlLink(GH_WORKFLOW_URL, "Открыть GitHub Actions"));
  }

  lines.push("");
  lines.push(`<blockquote expandable>${tech.join("\n")}</blockquote>`);

  await sendHtmlMessage(botToken, chatId, lines.join("\n"));
}

async function checkSingleEndpoint(target) {
  const url = `${SITE_URL}${target.path}`;
  const started = Date.now();
  try {
    const resp = await fetchWithTimeout(
      url,
      {
        method: "GET",
        headers: {
          "User-Agent": "DeskCheatSheet-HealthCheck/1.0",
          "Cache-Control": "no-cache",
        },
      },
      8000
    );
    const buf = await resp.arrayBuffer();
    const ms = Math.max(1, Date.now() - started);
    if (resp.status === 200 && buf.byteLength > 0) {
      return { ...target, ok: true, status: 200, ms, reason: "200 OK" };
    }
    if (resp.status === 200) {
      return { ...target, ok: false, status: 200, ms, reason: "HTTP 200 (пустое тело)" };
    }
    return { ...target, ok: false, status: resp.status, ms, reason: `HTTP ${resp.status}` };
  } catch (err) {
    const ms = Math.max(1, Date.now() - started);
    const reason = err && err.name === "AbortError" ? "таймаут 8 с" : "ошибка сети";
    return { ...target, ok: false, status: 0, ms, reason };
  }
}

async function handleHealthCheck(botToken, chatId) {
  const nowMsk = formatMskParts();
  const results = await Promise.all(HEALTH_TARGETS.map(checkSingleEndpoint));
  const passed = results.filter((r) => r.ok).length;
  const failed = results.filter((r) => !r.ok);
  const avgMs = Math.round(results.reduce((acc, r) => acc + r.ms, 0) / Math.max(1, results.length));

  const lines = [];
  if (failed.length === 0) {
    lines.push(`🟢 <b>Сайт в норме</b> · ${passed}/${results.length} OK`);
    lines.push(`<i>${nowMsk.fullStr} · среднее ${avgMs} мс</i>`);
  } else {
    lines.push(`🔴 <b>Обнаружены сбои</b> · ${passed}/${results.length} OK`);
    lines.push(`<i>${nowMsk.fullStr}</i>`);
    lines.push("");
    lines.push("🔴 <b>Требует внимания</b>");
    for (const item of failed) {
      lines.push(`- ${escapeHtml(item.label)}: ${escapeHtml(item.reason)} (${item.ms} мс)`);
    }
  }

  const tech = ["<b>Детали проверки</b>", ""];
  for (const r of results) {
    tech.push(`${escapeHtml(r.label)}: ${escapeHtml(r.reason)} · ${r.ms} мс`);
  }

  lines.push("");
  lines.push(`<blockquote expandable>${tech.join("\n")}</blockquote>`);

  await sendHtmlMessage(botToken, chatId, lines.join("\n"));
}

async function fetchRepoJsonRaw(env, filePath) {
  const ghToken = getEnvString(env, "GITHUB_ACTION_TOKEN");
  const url = `https://api.github.com/repos/${GH_REPO}/contents/${filePath}?ref=main`;
  const resp = await fetchWithTimeout(
    url,
    { headers: ghHeaders(ghToken, "application/vnd.github.raw+json") },
    8000
  );
  if (!resp.ok) {
    const err = new Error(`${filePath}: HTTP ${resp.status}`);
    err.httpStatus = resp.status;
    throw err;
  }
  const text = await resp.text();
  const parsed = JSON.parse(text);
  // Fallback if API returned base64 wrapper instead of raw JSON
  if (parsed && typeof parsed.content === "string" && parsed.encoding === "base64") {
    const cleanB64 = parsed.content.replace(/\s+/g, "");
    const bytes = Uint8Array.from(atob(cleanB64), (c) => c.charCodeAt(0));
    return JSON.parse(new TextDecoder("utf-8").decode(bytes));
  }
  return parsed;
}

async function fetchSitemapStats() {
  const resp = await fetchWithTimeout(
    `${SITE_URL}/sitemap.xml`,
    {
      headers: {
        "User-Agent": "DeskCheatSheet-StatBot/1.0",
        "Cache-Control": "no-cache",
      },
    },
    8000
  );
  if (!resp.ok) {
    throw new Error(`sitemap.xml: HTTP ${resp.status}`);
  }
  const xml = await resp.text();
  const locs = [];
  const rx = /<loc>\s*([^<\s]+)\s*<\/loc>/gi;
  let m;
  while ((m = rx.exec(xml)) !== null) {
    locs.push(m[1].trim());
  }
  const articleSlugs = new Set();
  for (const loc of locs) {
    const am = loc.match(/\/articles\/([^/?#]+)\/?$/i);
    if (am) articleSlugs.add(am[1].toLowerCase());
  }
  return { totalUrls: locs.length, articlesCount: articleSlugs.size, articleSlugs };
}

function countUnusedByCategory(items, existingSlugs) {
  const counts = {};
  for (const cat of QUEUE_CATEGORIES) {
    counts[cat] = 0;
  }
  let total = 0;
  for (const item of items || []) {
    if (item && item.used) continue;
    const slug = String(item?.slug || "").trim().toLowerCase();
    if (slug && existingSlugs.has(slug)) continue;
    const cat = String(item?.category || "").trim().toLowerCase();
    if (!cat) continue;
    counts[cat] = (counts[cat] || 0) + 1;
    total += 1;
  }
  return { total, byCat: counts };
}

function formatCategoryRows(byCat) {
  const keys = [
    ...QUEUE_CATEGORIES,
    ...Object.keys(byCat).filter((k) => !QUEUE_CATEGORIES.includes(k)),
  ];
  const parts = keys
    .filter((k) => Object.prototype.hasOwnProperty.call(byCat, k))
    .map((k) => `${escapeHtml(CAT_LABELS[k] || k)}: ${byCat[k] || 0}`);
  // Split neatly into 2 compact rows (3 items per row) for narrow mobile screens
  if (parts.length <= 3) return [parts.join(" · ")];
  const mid = Math.ceil(parts.length / 2);
  return [parts.slice(0, mid).join(" · "), parts.slice(mid).join(" · ")];
}

async function handleContentQueues(env, botToken, chatId) {
  const nowMsk = formatMskParts();
  try {
    const [registry, toolsQueue, topicsQueue, sitemap] = await Promise.all([
      fetchRepoJsonRaw(env, "tools_registry.json"),
      fetchRepoJsonRaw(env, "tools_queue.json"),
      fetchRepoJsonRaw(env, "topics_queue.json"),
      fetchSitemapStats(),
    ]);

    const toolsList = Array.isArray(registry?.tools) ? registry.tools : [];
    const existingToolSlugs = new Set(
      toolsList.map((t) => String(t?.slug || "").trim().toLowerCase()).filter(Boolean)
    );

    const toolsUnused = countUnusedByCategory(toolsQueue?.tools, existingToolSlugs);
    const topicsUnused = countUnusedByCategory(topicsQueue?.topics, sitemap.articleSlugs);

    const runwayFull = Math.min(
      Math.floor(toolsUnused.total / DAILY_TOOLS_RATE),
      Math.floor(topicsUnused.total / DAILY_ARTICLES_RATE)
    );
    const daysToolsToRefill = Math.max(
      0,
      Math.ceil((toolsUnused.total - (QUEUE_LOW_WATERMARK - 1)) / DAILY_TOOLS_RATE)
    );
    const daysTopicsToRefill = Math.max(
      0,
      Math.ceil((topicsUnused.total - (QUEUE_LOW_WATERMARK - 1)) / DAILY_ARTICLES_RATE)
    );
    const daysToRefill = Math.min(daysToolsToRefill, daysTopicsToRefill);

    const rotIdx = Number(toolsQueue?.next_tool_category_index || 0) % QUEUE_CATEGORIES.length;
    const nextToolCat = CAT_LABELS[QUEUE_CATEGORIES[rotIdx]] || "Excel";

    const toolsWord = pluralRu(toolsList.length, "инструмент", "инструмента", "инструментов");
    const artWord = pluralRu(sitemap.articlesCount, "статья", "статьи", "статей");
    const refillDaysWord = pluralRu(daysToRefill, "день", "дня", "дней");
    const fullDaysWord = pluralRu(runwayFull, "день", "дня", "дней");

    const lines = [
      "📦 <b>Контент и очереди</b>",
      `<i>${nowMsk.fullStr}</i>`,
      "",
      `На сайте: <b>${toolsList.length} ${toolsWord}</b> · <b>${sitemap.articlesCount} ${artWord}</b>`,
      `Запас до автопополнения: <b>примерно ${daysToRefill} ${refillDaysWord}</b>`,
      "",
      `🛠 <b>Очередь инструментов: ${toolsUnused.total}</b>`,
      ...formatCategoryRows(toolsUnused.byCat),
      "",
      `📝 <b>Очередь тем: ${topicsUnused.total}</b>`,
      ...formatCategoryRows(topicsUnused.byCat),
      "",
      `<blockquote expandable><b>Технические детали</b>

Категорий на сайте: ${QUEUE_CATEGORIES.length} · URL в sitemap: ${sitemap.totalUrls}
Темп выпуска: ${DAILY_TOOLS_RATE} инстр. + ${DAILY_ARTICLES_RATE} статей в сутки
Следующий инструмент: <code>${escapeHtml(nextToolCat)}</code>
Полный запас очередей: примерно ${runwayFull} ${fullDaysWord}
Автопополнение: при остатке менее ${QUEUE_LOW_WATERMARK} идей</blockquote>`,
    ];

    await sendHtmlMessage(botToken, chatId, lines.join("\n"));
  } catch (err) {
    const msg = err instanceof Error ? err.message : "ошибка чтения данных";
    const isGh401 = (err && err.httpStatus === 401) || /\bHTTP 401\b/.test(msg);
    const errLines = [
      "🟡 <b>Контент и очереди</b>",
      `<i>${nowMsk.fullStr}</i>`,
      "",
      `Не удалось загрузить данные очередей (${escapeHtml(msg.slice(0, 120))}).`,
    ];
    if (isGh401) {
      errLines.push(GH_401_HINT);
    }
    await sendHtmlMessage(botToken, chatId, errLines.join("\n"));
  }
}

async function handleDispatchPrompt(botToken, chatId) {
  const nowMsk = formatMskParts();
  const text = [
    "🚀 <b>Внеплановый выпуск</b>",
    `<i>${nowMsk.fullStr}</i>`,
    "",
    "Запустить внеплановый выпуск (1 инструмент + 4 статьи)?",
  ].join("\n");

  const inlineKeyboard = {
    inline_keyboard: [
      [
        { text: "✅ Да, запустить", callback_data: CB_DISPATCH_CONFIRM },
        { text: "❌ Отмена", callback_data: CB_DISPATCH_CANCEL },
      ],
    ],
  };

  await sendHtmlMessage(botToken, chatId, text, inlineKeyboard);
}

async function handleDispatchCallback(env, botToken, chatId, callbackQuery) {
  const cbId = callbackQuery.id;
  const data = String(callbackQuery.data || "");
  const messageId = callbackQuery.message?.message_id;
  const nowMsk = formatMskParts();

  if (data === CB_DISPATCH_CANCEL) {
    await answerCallback(botToken, cbId, "Отменено");
    const cancelText = [
      "🟡 <b>Запуск отменен</b>",
      `<i>${nowMsk.fullStr}</i>`,
    ].join("\n");
    if (messageId) {
      await editHtmlMessage(botToken, chatId, messageId, cancelText, { inline_keyboard: [] });
    } else {
      await sendHtmlMessage(botToken, chatId, cancelText);
    }
    return;
  }

  if (data !== CB_DISPATCH_CONFIRM) {
    await answerCallback(botToken, cbId, "");
    return;
  }

  const ghToken = getEnvString(env, "GITHUB_ACTION_TOKEN");
  if (!ghToken) {
    await answerCallback(botToken, cbId, "Нет токена GitHub");
    const errText = [
      "🔴 <b>Запуск невозможен</b>",
      `<i>${nowMsk.fullStr}</i>`,
      "",
      "Секрет GITHUB_ACTION_TOKEN не настроен в Cloudflare Pages.",
    ].join("\n");
    if (messageId) {
      await editHtmlMessage(botToken, chatId, messageId, errText, { inline_keyboard: [] });
    }
    return;
  }

  try {
    const resp = await fetchWithTimeout(
      `https://api.github.com/repos/${GH_REPO}/actions/workflows/${GH_WORKFLOW_FILE}/dispatches`,
      {
        method: "POST",
        headers: {
          ...ghHeaders(ghToken),
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ ref: "main" }),
      },
      10000
    );

    if (resp.status === 204 || resp.ok) {
      await answerCallback(botToken, cbId, "Выпуск запущен");
      const okText = [
        "🟢 <b>Внеплановый выпуск запущен</b>",
        `<i>${nowMsk.fullStr}</i>`,
        "",
        "Задача <code>daily_autopilot.yml</code> (ветка <code>main</code>) запущена в GitHub Actions. Итоговый отчет придет автоматически после деплоя.",
        "",
        htmlLink(GH_WORKFLOW_URL, "Открыть GitHub Actions"),
      ].join("\n");
      if (messageId) {
        await editHtmlMessage(botToken, chatId, messageId, okText, { inline_keyboard: [] });
      } else {
        await sendHtmlMessage(botToken, chatId, okText);
      }
      return;
    }

    await answerCallback(botToken, cbId, `Ошибка HTTP ${resp.status}`);
    const failLines = [
      "🔴 <b>Не удалось запустить выпуск</b>",
      `<i>${nowMsk.fullStr}</i>`,
      "",
      `GitHub API вернул HTTP ${resp.status}. Проверьте права токена и статус workflow.`,
    ];
    if (resp.status === 401) {
      failLines.push(GH_401_HINT);
    }
    failLines.push("", htmlLink(GH_WORKFLOW_URL, "Открыть GitHub Actions"));
    const failText = failLines.join("\n");
    if (messageId) {
      await editHtmlMessage(botToken, chatId, messageId, failText, { inline_keyboard: [] });
    }
  } catch (err) {
    const reason = err && err.name === "AbortError" ? "таймаут запроса" : "ошибка сети";
    await answerCallback(botToken, cbId, "Ошибка сети");
    const netText = [
      "🔴 <b>Не удалось запустить выпуск</b>",
      `<i>${nowMsk.fullStr}</i>`,
      "",
      `Сбой при обращении к GitHub API (${escapeHtml(reason)}).`,
    ].join("\n");
    if (messageId) {
      await editHtmlMessage(botToken, chatId, messageId, netText, { inline_keyboard: [] });
    }
  }
}

async function handleWelcomeMenu(botToken, chatId) {
  const nowMsk = formatMskParts();
  const text = [
    "🟢 <b>DeskCheatSheet</b> · панель управления",
    `<i>Меню активно · ${nowMsk.timeStr}</i>`,
    "",
    "Доступно 4 действия на клавиатуре ниже:",
    "📊 Трафик за 24 часа и 7 дней + статус автопилота",
    "🩺 Проверка 7 ключевых страниц и RSS",
    "📦 Статистика контента и запас очередей",
    "🚀 Ручной запуск внепланового выпуска",
  ].join("\n");

  await sendHtmlMessage(botToken, chatId, text, MAIN_KEYBOARD);
}

export async function onRequestGet() {
  return jsonResponse({ ok: false, error: "Method Not Allowed. Use POST." }, 405);
}

export async function onRequestPost(context) {
  const { request, env } = context;

  // 1. Verify Telegram webhook secret token header
  const expectedSecret = getEnvString(env, "STAT_BOT_WEBHOOK_SECRET");
  const headerSecret = request.headers.get("X-Telegram-Bot-Api-Secret-Token") || "";
  if (!expectedSecret || !timingSafeEqualStr(headerSecret, expectedSecret)) {
    return jsonResponse({ ok: false, error: "Forbidden" }, 403);
  }

  let update;
  try {
    update = await request.json();
  } catch {
    return jsonResponse({ ok: false, error: "Invalid JSON" }, 400);
  }

  if (!update || typeof update !== "object") {
    return jsonResponse({ ok: true }, 200);
  }

  const botToken = getEnvString(env, "STAT_BOT_TOKEN");
  const allowedChatId = getEnvString(env, "TELEGRAM_CHAT_ID");
  if (!botToken || !allowedChatId) {
    return jsonResponse({ ok: false, error: "Bot secrets not configured" }, 500);
  }

  // 2. Callback query handling (inline confirm / cancel)
  if (update.callback_query) {
    const cb = update.callback_query;
    const senderChatId = cb.message?.chat?.id ?? cb.from?.id;
    if (String(senderChatId ?? "") !== allowedChatId) {
      return jsonResponse({ ok: true }, 200);
    }
    await handleDispatchCallback(env, botToken, allowedChatId, cb);
    return jsonResponse({ ok: true }, 200);
  }

  // 3. Regular message handling
  const msg = update.message;
  if (!msg || !msg.chat) {
    return jsonResponse({ ok: true }, 200);
  }

  const senderChatId = String(msg.chat.id ?? "");
  if (senderChatId !== allowedChatId) {
    // Silently ignore unauthorized chats
    return jsonResponse({ ok: true }, 200);
  }

  const rawText = typeof msg.text === "string" ? msg.text.trim() : "";
  if (!rawText) {
    return jsonResponse({ ok: true }, 200);
  }

  const cmd = rawText.split(/\s+/)[0].toLowerCase().replace(/@[a-z0-9_]+$/i, "");

  if (cmd === "/start" || cmd === "/menu") {
    await handleWelcomeMenu(botToken, allowedChatId);
  } else if (rawText === BTN_TRAFFIC) {
    await sendTyping(botToken, allowedChatId);
    await handleTrafficSummary(env, botToken, allowedChatId);
  } else if (rawText === BTN_HEALTH) {
    await sendTyping(botToken, allowedChatId);
    await handleHealthCheck(botToken, allowedChatId);
  } else if (rawText === BTN_CONTENT) {
    await sendTyping(botToken, allowedChatId);
    await handleContentQueues(env, botToken, allowedChatId);
  } else if (rawText === BTN_DISPATCH) {
    await handleDispatchPrompt(botToken, allowedChatId);
  } else {
    await sendHtmlMessage(
      botToken,
      allowedChatId,
      "Используйте 4 кнопки меню ниже или команду /menu.",
      MAIN_KEYBOARD
    );
  }

  return jsonResponse({ ok: true }, 200);
}
