/* DeskCheatSheet — AI Token Counter & LLM API Cost Calculator (Vanilla JS) */
(function () {
  "use strict";

  var MODELS = [
    { name: "Gemini 2.5 Flash-Lite", inputPer1M: 0.10, outputPer1M: 0.40 },
    { name: "GPT-4o mini", inputPer1M: 0.15, outputPer1M: 0.60 },
    { name: "DeepSeek-V3", inputPer1M: 0.27, outputPer1M: 1.10 },
    { name: "Gemini 2.5 Flash", inputPer1M: 0.30, outputPer1M: 2.50 },
    { name: "Claude 3.5 Haiku", inputPer1M: 0.80, outputPer1M: 4.00 },
    { name: "Gemini 2.5 Pro", inputPer1M: 1.25, outputPer1M: 10.00 },
    { name: "GPT-4o", inputPer1M: 2.50, outputPer1M: 10.00 },
    { name: "Claude 3.7 Sonnet", inputPer1M: 3.00, outputPer1M: 15.00 },
  ];

  var PRESETS = {
    email: {
      mode: "english",
      outTokens: 250,
      requests: 1000,
      text: "Act as a senior operations analyst. Summarize the attached weekly project notes into a 1-page executive update with three sections: (1) Wins & Completed Milestones, (2) Blocked Items with Owner & Target Date, and (3) Decisions Needed This Week. Keep every bullet under 18 words, preserve exact metrics, and flag missing dates as [VERIFY DATE].",
    },
    meeting: {
      mode: "english",
      outTokens: 600,
      requests: 500,
      text: "Meeting Date: Q4 Product Review\nAttendees: VP Product, Eng Lead, Finance Partner, Support Manager\n\nDiscussion Summary:\n- Enterprise onboarding time dropped from 14 days to 8.5 days after launching automated CSV import templates.\n- Support tickets about permission roles rose 19% following the November release; documentation and a 3-step checklist are due by Friday.\n- Cloud infrastructure spend came in 6% under forecast because image rendering shifted to scheduled batch runs.\n- Decision required: approve $12,000 budget for automated QA telemetry before January 10 or defer rollout to Q2.\n- Action items: Sarah to publish role migration FAQ by Wednesday; Devon to share latency benchmarks for the new search index; Priya to finalize vendor renewal terms with Finance.\n\nTask: Convert these raw notes into a Markdown Action Item Table (Owner | Action | Due Date | Risk) plus a 5-sentence recap email ready to send to stakeholders.",
    },
    code: {
      mode: "code",
      outTokens: 450,
      requests: 2000,
      text: 'Review this JSON payload and SQL query for edge cases, null handling, and index usage:\n\n```sql\nSELECT c.account_id, COUNT(o.order_id) AS total_orders, SUM(COALESCE(o.net_amount, 0)) AS revenue\nFROM customers c\nLEFT JOIN orders o ON o.account_id = c.account_id AND o.status = \'completed\'\nWHERE c.created_at >= CURRENT_DATE - INTERVAL \'90 days\'\nGROUP BY c.account_id\nHAVING SUM(COALESCE(o.net_amount, 0)) > 500;\n```\n\nReturn a compact JSON object: {"issues": [], "optimized_sql": "...", "recommended_indexes": []}.',
    },
    report: {
      mode: "english",
      outTokens: 1200,
      requests: 250,
      text: (function () {
        var para =
          "Quarterly Financial & Operational Brief: North America recurring revenue grew 14.2% quarter-over-quarter while net retention held at 108%. Customer acquisition payback improved from 11.4 months to 9.8 months after shifting paid spend toward high-intent comparison pages and interactive self-serve calculators. Key operational risks include seasonal support volume spikes in January, two pending SOC 2 evidence items, and migration of legacy reporting spreadsheets into unified dynamic array templates. ";
        return para + "\n\n" + para + "\n\n" + para + "\n\n" + para + "\n\nTask: Produce a board-ready executive brief with a KPI table, top 3 risks with owners, and 5 probing CFO Q&A questions.";
      })(),
    },
  };

  function estimateTokens(text, mode) {
    var trimmed = text.trim();
    if (!trimmed) return 0;
    var chars = text.length;
    var words = trimmed.split(/\s+/).length;
    if (mode === "code") {
      return Math.max(1, Math.round(chars / 3.2));
    }
    if (mode === "multilingual") {
      return Math.max(1, Math.round(chars / 2.4));
    }
    // English prose: blended char & word heuristic
    var byChars = chars / 4.0;
    var byWords = words * 1.33;
    return Math.max(1, Math.round((byChars + byWords) / 2));
  }

  function formatUsd(val) {
    if (val === 0) return "$0.00";
    if (val < 0.0001) return "$" + val.toFixed(6);
    if (val < 0.01) return "$" + val.toFixed(4);
    if (val < 10) return "$" + val.toFixed(2);
    return "$" + val.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  function formatCompact(n) {
    if (n >= 1000000) return (n / 1000000).toFixed(2) + "M";
    if (n >= 1000) return (n / 1000).toFixed(1) + "K";
    return String(n);
  }

  function init() {
    var root = document.getElementById("ai-token-calc");
    if (!root) return;

    var inputEl = document.getElementById("tok-input");
    var modeEl = document.getElementById("tok-mode");
    var outEl = document.getElementById("tok-output");
    var reqEl = document.getElementById("tok-requests");
    var clearBtn = document.getElementById("tok-clear-btn");

    var resTokens = document.getElementById("tok-res-tokens");
    var resRange = document.getElementById("tok-res-range");
    var resWords = document.getElementById("tok-res-words");
    var resLines = document.getElementById("tok-res-lines");
    var resChars = document.getElementById("tok-res-chars");
    var resNoSpace = document.getElementById("tok-res-nospace");
    var resMonthlyTok = document.getElementById("tok-res-monthly-tok");
    var resTotalReq = document.getElementById("tok-res-total-req");
    var tbodyEl = document.getElementById("tok-cost-tbody");
    var presetBtns = root.querySelectorAll("[data-tok-preset]");

    function update() {
      var text = inputEl.value || "";
      var trimmed = text.trim();
      var chars = text.length;
      var noSpace = text.replace(/\s+/g, "").length;
      var words = trimmed ? trimmed.split(/\s+/).length : 0;
      var lines = text === "" ? 0 : text.replace(/\r\n/g, "\n").split("\n").length;

      var inTokens = estimateTokens(text, modeEl.value);
      var outTokens = Math.max(0, parseInt(outEl.value, 10) || 0);
      var reqs = Math.max(1, parseInt(reqEl.value, 10) || 1);

      var low = Math.max(0, Math.floor(inTokens * 0.9));
      var high = Math.ceil(inTokens * 1.1);
      var totalMonthlyTokens = (inTokens + outTokens) * reqs;

      resTokens.textContent = inTokens.toLocaleString("en-US");
      resRange.textContent =
        inTokens > 0 ? "~" + low.toLocaleString("en-US") + " – " + high.toLocaleString("en-US") + " range" : "Paste text to estimate";
      resWords.textContent = words.toLocaleString("en-US");
      resLines.textContent = lines + (lines === 1 ? " line" : " lines");
      resChars.textContent = chars.toLocaleString("en-US");
      resNoSpace.textContent = noSpace.toLocaleString("en-US") + " no spaces";
      resMonthlyTok.textContent = formatCompact(totalMonthlyTokens);
      resTotalReq.textContent =
        reqs.toLocaleString("en-US") + " req \u00d7 " + (inTokens + outTokens).toLocaleString("en-US") + " tok";

      var scored = MODELS.map(function (m) {
        var perReq = (inTokens / 1000000) * m.inputPer1M + (outTokens / 1000000) * m.outputPer1M;
        return {
          model: m,
          perReq: perReq,
          per1k: perReq * 1000,
          monthly: perReq * reqs,
        };
      });

      var minMonthly = scored.reduce(function (acc, item) {
        return Math.min(acc, item.monthly);
      }, Infinity);

      tbodyEl.innerHTML = scored
        .map(function (item) {
          var isCheapest = item.monthly === minMonthly && item.monthly > 0;
          return (
            "<tr" +
            (isCheapest ? ' class="is-recommended"' : "") +
            ">" +
            "<td>" +
            item.model.name +
            (isCheapest ? " (Lowest Cost)" : "") +
            "</td>" +
            "<td>$" +
            item.model.inputPer1M.toFixed(2) +
            " / $" +
            item.model.outputPer1M.toFixed(2) +
            "</td>" +
            "<td>" +
            formatUsd(item.perReq) +
            "</td>" +
            "<td>" +
            formatUsd(item.per1k) +
            "</td>" +
            "<td><strong>" +
            formatUsd(item.monthly) +
            "</strong></td>" +
            "</tr>"
          );
        })
        .join("");
    }

    [inputEl, outEl, reqEl].forEach(function (el) {
      el.addEventListener("input", update);
    });
    modeEl.addEventListener("change", update);

    presetBtns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var p = PRESETS[btn.getAttribute("data-tok-preset")];
        if (!p) return;
        inputEl.value = p.text;
        modeEl.value = p.mode;
        outEl.value = p.outTokens;
        reqEl.value = p.requests;
        presetBtns.forEach(function (b) {
          b.classList.toggle("is-active", b === btn);
        });
        update();
      });
    });

    clearBtn.addEventListener("click", function () {
      inputEl.value = "";
      update();
      inputEl.focus();
    });

    update();
  }

  document.addEventListener("DOMContentLoaded", init);
})();
