/**
 * Cloudflare Pages Function: POST /api/contact
 * Validates contact form payloads, silently absorbs honeypot bots,
 * and delivers formatted notifications to Telegram via Bot API.
 *
 * Required encrypted Pages environment secrets (production):
 *   - TELEGRAM_BOT_TOKEN
 *   - TELEGRAM_CHAT_ID
 */

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

const MAX_LENGTHS = {
  name: 120,
  email: 160,
  topic: 120,
  message: 3000,
};

function jsonResponse(payload, status = 200) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store",
    },
  });
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function cleanField(val) {
  return typeof val === "string" ? val.trim() : "";
}

export async function onRequestGet() {
  return jsonResponse({ ok: false, error: "Method Not Allowed. Use POST." }, 405);
}

export async function onRequestOptions() {
  return new Response(null, {
    status: 204,
    headers: {
      Allow: "POST, OPTIONS",
      "Cache-Control": "no-store",
    },
  });
}

export async function onRequestPost(context) {
  const { request, env } = context;

  let body;
  try {
    body = await request.json();
  } catch {
    return jsonResponse({ ok: false, error: "Invalid JSON payload." }, 400);
  }

  if (!body || typeof body !== "object" || Array.isArray(body)) {
    return jsonResponse({ ok: false, error: "Request body must be a JSON object." }, 400);
  }

  // Honeypot anti-spam trap: silently succeed without notifying Telegram
  const honeypot = cleanField(body.company_website);
  if (honeypot.length > 0) {
    return jsonResponse({ ok: true }, 200);
  }

  const name = cleanField(body.name);
  const email = cleanField(body.email);
  const topic = cleanField(body.topic);
  const message = cleanField(body.message);

  if (!name) {
    return jsonResponse({ ok: false, error: "Please enter your name." }, 400);
  }
  if (name.length > MAX_LENGTHS.name) {
    return jsonResponse(
      { ok: false, error: `Name must be ${MAX_LENGTHS.name} characters or fewer.` },
      400
    );
  }

  if (!email || !EMAIL_RE.test(email) || email.length > MAX_LENGTHS.email) {
    return jsonResponse({ ok: false, error: "Please enter a valid email address." }, 400);
  }

  if (!topic) {
    return jsonResponse({ ok: false, error: "Please select a topic." }, 400);
  }
  if (topic.length > MAX_LENGTHS.topic) {
    return jsonResponse(
      { ok: false, error: `Topic must be ${MAX_LENGTHS.topic} characters or fewer.` },
      400
    );
  }

  if (!message || message.length < 2) {
    return jsonResponse({ ok: false, error: "Please enter a message." }, 400);
  }
  if (message.length > MAX_LENGTHS.message) {
    return jsonResponse(
      { ok: false, error: `Message must be ${MAX_LENGTHS.message} characters or fewer.` },
      400
    );
  }

  const botToken = env && typeof env.TELEGRAM_BOT_TOKEN === "string" ? env.TELEGRAM_BOT_TOKEN.trim() : "";
  const chatId = env && env.TELEGRAM_CHAT_ID != null ? String(env.TELEGRAM_CHAT_ID).trim() : "";

  if (!botToken || !chatId) {
    return jsonResponse(
      { ok: false, error: "Contact delivery is temporarily unavailable. Please try again later." },
      500
    );
  }

  const utcTimestamp = new Date().toISOString().replace("T", " ").replace(/\.\d+Z$/, " UTC");
  const telegramText = [
    "<b>DeskCheatSheet Contact Form</b>",
    "",
    `<b>Topic:</b> ${escapeHtml(topic)}`,
    `<b>Name:</b> ${escapeHtml(name)}`,
    `<b>Email:</b> ${escapeHtml(email)}`,
    `<b>Time (UTC):</b> ${escapeHtml(utcTimestamp)}`,
    "",
    "<b>Message:</b>",
    escapeHtml(message),
  ].join("\n");

  try {
    const tgResponse = await fetch(`https://api.telegram.org/bot${botToken}/sendMessage`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        chat_id: chatId,
        text: telegramText,
        parse_mode: "HTML",
        disable_web_page_preview: true,
      }),
    });

    if (!tgResponse.ok) {
      return jsonResponse(
        { ok: false, error: "Unable to deliver your message right now. Please try again shortly." },
        500
      );
    }

    const tgResult = await tgResponse.json().catch(() => null);
    if (!tgResult || tgResult.ok !== true) {
      return jsonResponse(
        { ok: false, error: "Message delivery failed upstream. Please try again shortly." },
        500
      );
    }

    return jsonResponse({ ok: true }, 200);
  } catch {
    return jsonResponse(
      { ok: false, error: "Network error while sending your message. Please try again." },
      500
    );
  }
}
