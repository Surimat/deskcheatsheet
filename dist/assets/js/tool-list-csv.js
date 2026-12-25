/* DeskCheatSheet — List to CSV Cleaner & Delimiter Formatter (Vanilla JS) */
(function () {
  "use strict";

  var PRESETS = {
    emails: {
      input:
        "  SKU-1042  \nsku-1042\n\nSKU-1089\n  SKU-1015   \nSKU-1089\n\nSKU-1120\n  SKU-1015",
      split: "newline",
      delim: ", ",
      quotes: "none",
      sort: "none",
      trim: true,
      collapse: false,
      noEmpty: true,
      dedup: true,
      ci: true,
    },
    sql: {
      input: "  ORD-901 \nORD-902\nORD-901\n\nORD-905\nORD-908 ",
      split: "newline",
      delim: ", ",
      quotes: "single",
      sort: "asc",
      trim: true,
      collapse: false,
      noEmpty: true,
      dedup: true,
      ci: true,
    },
    semicolon: {
      input: "North Region\n  South Region  \nEast Region\nNorth Region\nWest Region",
      split: "newline",
      delim: ";",
      quotes: "double",
      sort: "none",
      trim: true,
      collapse: true,
      noEmpty: true,
      dedup: true,
      ci: true,
    },
    lines: {
      input: "alex@company.com\n  sam@company.com\n\nALEX@company.com\njordan@company.com\n\n",
      split: "newline",
      delim: "\\n",
      quotes: "none",
      sort: "asc",
      trim: true,
      collapse: false,
      noEmpty: true,
      dedup: true,
      ci: true,
    },
  };

  function resolveDelim(val, customVal) {
    if (val === "\\t") return "\t";
    if (val === "\\n") return "\n";
    if (val === "custom") return customVal;
    return val;
  }

  function splitInput(raw, mode) {
    if (!raw) return [];
    var normalized = raw.replace(/\r\n/g, "\n").replace(/\r/g, "\n");
    if (mode === "comma") return normalized.split(",");
    if (mode === "semicolon") return normalized.split(";");
    if (mode === "auto") return normalized.split(/[\n,;]+/);
    return normalized.split("\n");
  }

  function wrapQuote(item, quoteMode) {
    if (quoteMode === "double") {
      return '"' + item.replace(/"/g, '""') + '"';
    }
    if (quoteMode === "single") {
      return "'" + item.replace(/'/g, "''") + "'";
    }
    return item;
  }

  function init() {
    var root = document.getElementById("list-csv-cleaner");
    if (!root) return;

    var inputEl = document.getElementById("csv-input");
    var outputEl = document.getElementById("csv-output");
    var splitEl = document.getElementById("csv-split");
    var delimEl = document.getElementById("csv-delim");
    var customWrap = document.getElementById("csv-custom-wrap");
    var customDelimEl = document.getElementById("csv-custom-delim");
    var quotesEl = document.getElementById("csv-quotes");
    var sortEl = document.getElementById("csv-sort");
    var trimEl = document.getElementById("csv-trim");
    var collapseEl = document.getElementById("csv-collapse");
    var noEmptyEl = document.getElementById("csv-no-empty");
    var dedupEl = document.getElementById("csv-dedup");
    var ciEl = document.getElementById("csv-ci");

    var statOut = document.getElementById("csv-stat-out");
    var statIn = document.getElementById("csv-stat-in");
    var statDupes = document.getElementById("csv-stat-dupes");
    var statBlanks = document.getElementById("csv-stat-blanks");

    var copyBtn = document.getElementById("csv-copy-btn");
    var downloadBtn = document.getElementById("csv-download-btn");
    var clearBtn = document.getElementById("csv-clear-btn");
    var presetBtns = root.querySelectorAll("[data-csv-preset]");

    function run() {
      customWrap.style.display = delimEl.value === "custom" ? "" : "none";

      var rawItems = splitInput(inputEl.value, splitEl.value);
      var blanksRemoved = 0;
      var dupesRemoved = 0;
      var cleaned = [];
      var seen = Object.create(null);

      for (var i = 0; i < rawItems.length; i++) {
        var val = rawItems[i];
        if (trimEl.checked) val = val.trim();
        if (collapseEl.checked) val = val.replace(/\s+/g, " ");
        if (noEmptyEl.checked && val.trim() === "") {
          blanksRemoved++;
          continue;
        }
        if (dedupEl.checked) {
          var key = ciEl.checked ? val.toLowerCase() : val;
          if (seen[key]) {
            dupesRemoved++;
            continue;
          }
          seen[key] = true;
        }
        cleaned.push(val);
      }

      if (sortEl.value === "asc") {
        cleaned.sort(function (a, b) {
          return a.localeCompare(b, undefined, { numeric: true, sensitivity: "base" });
        });
      } else if (sortEl.value === "desc") {
        cleaned.sort(function (a, b) {
          return b.localeCompare(a, undefined, { numeric: true, sensitivity: "base" });
        });
      }

      var quoteMode = quotesEl.value;
      var joiner = resolveDelim(delimEl.value, customDelimEl.value);
      var formatted = cleaned.map(function (item) {
        return wrapQuote(item, quoteMode);
      });

      outputEl.value = formatted.join(joiner);
      statIn.textContent = String(rawItems.length);
      statOut.textContent = String(cleaned.length);
      statDupes.textContent = String(dupesRemoved);
      statBlanks.textContent = String(blanksRemoved);
    }

    [inputEl, customDelimEl].forEach(function (el) {
      el.addEventListener("input", run);
    });
    [splitEl, delimEl, quotesEl, sortEl, trimEl, collapseEl, noEmptyEl, dedupEl, ciEl].forEach(
      function (el) {
        el.addEventListener("change", run);
      }
    );

    presetBtns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var p = PRESETS[btn.getAttribute("data-csv-preset")];
        if (!p) return;
        inputEl.value = p.input;
        splitEl.value = p.split;
        delimEl.value = p.delim;
        quotesEl.value = p.quotes;
        sortEl.value = p.sort;
        trimEl.checked = p.trim;
        collapseEl.checked = p.collapse;
        noEmptyEl.checked = p.noEmpty;
        dedupEl.checked = p.dedup;
        ciEl.checked = p.ci;
        presetBtns.forEach(function (b) {
          b.classList.toggle("is-active", b === btn);
        });
        run();
      });
    });

    copyBtn.addEventListener("click", function () {
      var text = outputEl.value;
      if (!text) return;
      function done() {
        copyBtn.textContent = "Copied!";
        setTimeout(function () {
          copyBtn.textContent = "Copy Output";
        }, 1500);
      }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done).catch(function () {
          outputEl.select();
          document.execCommand("copy");
          done();
        });
      } else {
        outputEl.select();
        document.execCommand("copy");
        done();
      }
    });

    downloadBtn.addEventListener("click", function () {
      var text = outputEl.value;
      if (!text) return;
      var blob = new Blob([text], { type: "text/csv;charset=utf-8" });
      var url = URL.createObjectURL(blob);
      var a = document.createElement("a");
      a.href = url;
      a.download = "cleaned-list.csv";
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      setTimeout(function () {
        URL.revokeObjectURL(url);
      }, 500);
    });

    clearBtn.addEventListener("click", function () {
      inputEl.value = "";
      run();
      inputEl.focus();
    });

    run();
  }

  document.addEventListener("DOMContentLoaded", init);
})();
