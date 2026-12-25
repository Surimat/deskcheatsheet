/* DeskCheatSheet — VLOOKUP to XLOOKUP Formula Converter (Vanilla JS) */
(function () {
  "use strict";

  var PRESETS = {
    exact: {
      formula: "=VLOOKUP(A2, $D$2:$G$100, 3, FALSE)",
      fallback: "",
    },
    sheet: {
      formula: "=VLOOKUP(B5, 'Price List'!$A$2:$F$500, 5, 0)",
      fallback: '"N/A"',
    },
    iferror: {
      formula: '=IFERROR(VLOOKUP(A2, Data!B2:F200, 4, 0), "Missing")',
      fallback: "",
    },
    wholecol: {
      formula: "=VLOOKUP(E2, Sheet2!A:D, 4, FALSE)",
      fallback: "",
    },
    approx: {
      formula: "=VLOOKUP(C2, $H$2:$I$10, 2, TRUE)",
      fallback: "",
    },
  };

  function colToNum(col) {
    var s = col.toUpperCase();
    var num = 0;
    for (var i = 0; i < s.length; i++) {
      num = num * 26 + (s.charCodeAt(i) - 64);
    }
    return num;
  }

  function numToCol(num) {
    var col = "";
    var n = num;
    while (n > 0) {
      var rem = (n - 1) % 26;
      col = String.fromCharCode(65 + rem) + col;
      n = Math.floor((n - 1) / 26);
    }
    return col;
  }

  function splitTopLevelArgs(argStr) {
    var sep = ",";
    var hasTopComma = false;
    var depth = 0;
    var inStr = false;
    for (var i = 0; i < argStr.length; i++) {
      var ch = argStr[i];
      if (ch === '"') {
        if (inStr && argStr[i + 1] === '"') {
          i++;
        } else {
          inStr = !inStr;
        }
      } else if (!inStr) {
        if (ch === "(") depth++;
        else if (ch === ")") depth--;
        else if (depth === 0 && ch === ",") hasTopComma = true;
      }
    }
    if (!hasTopComma && argStr.indexOf(";") !== -1) {
      sep = ";";
    }

    var parts = [];
    var buf = "";
    depth = 0;
    inStr = false;
    for (var j = 0; j < argStr.length; j++) {
      var c = argStr[j];
      if (c === '"') {
        buf += c;
        if (inStr && argStr[j + 1] === '"') {
          buf += argStr[++j];
        } else {
          inStr = !inStr;
        }
      } else if (!inStr) {
        if (c === "(") {
          depth++;
          buf += c;
        } else if (c === ")") {
          depth--;
          buf += c;
        } else if (depth === 0 && c === sep) {
          parts.push(buf.trim());
          buf = "";
        } else {
          buf += c;
        }
      } else {
        buf += c;
      }
    }
    if (buf.trim() !== "" || parts.length > 0) {
      parts.push(buf.trim());
    }
    return { args: parts, sep: sep };
  }

  function extractFuncCall(expr, funcName) {
    var trimmed = expr.trim();
    if (trimmed.charAt(0) === "=") trimmed = trimmed.slice(1).trim();
    var rx = new RegExp("^" + funcName + "\\s*\\(", "i");
    var m = trimmed.match(rx);
    if (!m) return null;
    var start = m[0].length;
    var depth = 1;
    var inStr = false;
    for (var i = start; i < trimmed.length; i++) {
      var ch = trimmed[i];
      if (ch === '"') {
        if (inStr && trimmed[i + 1] === '"') i++;
        else inStr = !inStr;
      } else if (!inStr) {
        if (ch === "(") depth++;
        else if (ch === ")") {
          depth--;
          if (depth === 0) {
            var trailing = trimmed.slice(i + 1).trim();
            if (trailing !== "") return null;
            return trimmed.slice(start, i);
          }
        }
      }
    }
    return null;
  }

  function parseTableArray(rawRange, keepLocks) {
    var trimmed = rawRange.trim();
    var sheetPrefix = "";
    var rangePart = trimmed;

    // Split optional sheet prefix at the last "!"
    var bangIdx = trimmed.lastIndexOf("!");
    if (bangIdx !== -1) {
      sheetPrefix = trimmed.slice(0, bangIdx + 1);
      rangePart = trimmed.slice(bangIdx + 1).trim();
    }

    // Cell range e.g. $A$2:$F$100
    var cellRx = /^(\$?)([A-Za-z]{1,3})(\$?)(\d+):(\$?)([A-Za-z]{1,3})(\$?)(\d+)$/;
    var cm = rangePart.match(cellRx);
    if (cm) {
      return {
        kind: "cells",
        sheet: sheetPrefix,
        c1Lock: keepLocks ? cm[1] : "",
        c1: colToNum(cm[2]),
        r1Lock: keepLocks ? cm[3] : "",
        r1: cm[4],
        c2Lock: keepLocks ? cm[5] : "",
        c2: colToNum(cm[6]),
        r2Lock: keepLocks ? cm[7] : "",
        r2: cm[8],
      };
    }

    // Whole column range e.g. $A:$F
    var colRx = /^(\$?)([A-Za-z]{1,3}):(\$?)([A-Za-z]{1,3})$/;
    var wm = rangePart.match(colRx);
    if (wm) {
      return {
        kind: "cols",
        sheet: sheetPrefix,
        c1Lock: keepLocks ? wm[1] : "",
        c1: colToNum(wm[2]),
        c2Lock: keepLocks ? wm[3] : "",
        c2: colToNum(wm[4]),
      };
    }

    return null;
  }

  function buildColumnRange(parsed, colNum) {
    var colLetter = numToCol(colNum);
    if (parsed.kind === "cells") {
      return (
        parsed.sheet +
        parsed.c1Lock +
        colLetter +
        parsed.r1Lock +
        parsed.r1 +
        ":" +
        parsed.c2Lock +
        colLetter +
        parsed.r2Lock +
        parsed.r2
      );
    }
    return parsed.sheet + parsed.c1Lock + colLetter + ":" + parsed.c2Lock + colLetter;
  }

  function convertFormula(rawInput, customFallback, keepLocks) {
    var text = (rawInput || "").trim();
    if (!text) {
      return { error: "Paste a VLOOKUP formula above (for example: =VLOOKUP(A2, $D$2:$G$100, 3, FALSE))." };
    }

    var unwrappedFallback = "";
    var wrappedKind = "";
    var inner = text;

    var ifErrBody = extractFuncCall(inner, "IFERROR");
    if (ifErrBody !== null) {
      var ieSplit = splitTopLevelArgs(ifErrBody);
      if (ieSplit.args.length === 2) {
        inner = ieSplit.args[0];
        unwrappedFallback = ieSplit.args[1];
        wrappedKind = "IFERROR";
      }
    } else {
      var ifNaBody = extractFuncCall(inner, "IFNA");
      if (ifNaBody !== null) {
        var inSplit = splitTopLevelArgs(ifNaBody);
        if (inSplit.args.length === 2) {
          inner = inSplit.args[0];
          unwrappedFallback = inSplit.args[1];
          wrappedKind = "IFNA";
        }
      }
    }

    var vlBody = extractFuncCall(inner, "VLOOKUP");
    if (vlBody === null) {
      return {
        error:
          "Could not detect a complete VLOOKUP(...) call. Make sure parentheses are balanced and the formula starts with =VLOOKUP( or =IFERROR(VLOOKUP(...)).",
      };
    }

    var split = splitTopLevelArgs(vlBody);
    var args = split.args;
    var sep = split.sep;
    if (args.length < 3 || args.length > 4) {
      return {
        error:
          "VLOOKUP expects 3 or 4 arguments (lookup_value, table_array, col_index_num, [range_lookup]), found " +
          args.length +
          ".",
      };
    }

    var lookupVal = args[0];
    var tableArrRaw = args[1];
    var colIdxRaw = args[2];
    var rangeLookupRaw = args.length === 4 ? args[3] : "";

    var colIdx = parseInt(colIdxRaw, 10);
    if (!/^\d+$/.test(colIdxRaw) || isNaN(colIdx) || colIdx < 1) {
      return {
        error:
          'col_index_num ("' +
          colIdxRaw +
          '") must be a positive whole number (e.g., 2, 3, 4) to calculate the exact return column.',
      };
    }

    var parsedRange = parseTableArray(tableArrRaw, keepLocks);
    if (!parsedRange) {
      return {
        error:
          'Could not parse table_array ("' +
          tableArrRaw +
          '"). Use a standard A1 range like $A$2:$F$100, Sheet2!A:D, or \'Price List\'!$B$2:$G$500.',
      };
    }

    var minCol = Math.min(parsedRange.c1, parsedRange.c2);
    var maxCol = Math.max(parsedRange.c1, parsedRange.c2);
    var tableWidth = maxCol - minCol + 1;
    if (colIdx > tableWidth) {
      return {
        error:
          "col_index_num (" +
          colIdx +
          ") exceeds table_array width (" +
          tableWidth +
          " columns: " +
          numToCol(minCol) +
          " to " +
          numToCol(maxCol) +
          "). This VLOOKUP would return #REF! in Excel.",
      };
    }

    var lookupColNum = minCol;
    var returnColNum = minCol + colIdx - 1;
    var lookupArray = buildColumnRange(parsedRange, lookupColNum);
    var returnArray = buildColumnRange(parsedRange, returnColNum);

    var rlNorm = rangeLookupRaw.trim().toUpperCase();
    var isExact = rlNorm === "FALSE" || rlNorm === "0";
    var effectiveFallback = (customFallback || "").trim() || unwrappedFallback;

    var outArgs = [lookupVal, lookupArray, returnArray];
    var modeExplain = "Exact match (XLOOKUP default — no 5th argument needed)";

    if (isExact) {
      if (effectiveFallback) {
        outArgs.push(effectiveFallback);
        modeExplain = "Fallback: " + effectiveFallback + " · Exact match (default)";
      }
    } else {
      outArgs.push(effectiveFallback || "");
      outArgs.push("-1");
      modeExplain =
        (effectiveFallback ? "Fallback: " + effectiveFallback + " · " : "") +
        "Approximate match (match_mode = -1: exact or next smaller)";
    }

    var outSep = sep + " ";
    var formula = "=XLOOKUP(" + outArgs.join(outSep) + ")";

    var notes = [];
    if (wrappedKind) {
      notes.push("Unwrapped outer " + wrappedKind + "() into XLOOKUP's built-in 4th argument.");
    }
    if (!isExact && !rangeLookupRaw) {
      notes.push("4th VLOOKUP argument was omitted (approximate match), so match_mode = -1 was added.");
    } else if (!isExact) {
      notes.push("Converted VLOOKUP approximate match (" + rangeLookupRaw + ") to XLOOKUP match_mode = -1.");
    } else {
      notes.push("Converted cleanly to modern XLOOKUP syntax (column " + numToCol(lookupColNum) + " -> column " + numToCol(returnColNum) + ").");
    }

    return {
      formula: formula,
      lookupVal: lookupVal,
      lookupArray: lookupArray,
      returnArray: returnArray,
      modeExplain: modeExplain,
      note: notes.join(" "),
    };
  }

  function copyText(text, btn, defaultLabel) {
    function done() {
      btn.textContent = "Copied!";
      setTimeout(function () {
        btn.textContent = defaultLabel;
      }, 1500);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done).catch(function () {
        fallbackCopy(text);
        done();
      });
    } else {
      fallbackCopy(text);
      done();
    }
  }

  function fallbackCopy(text) {
    var ta = document.createElement("textarea");
    ta.value = text;
    document.body.appendChild(ta);
    ta.select();
    document.execCommand("copy");
    document.body.removeChild(ta);
  }

  function init() {
    var root = document.getElementById("vlookup-converter");
    if (!root) return;

    var inputEl = document.getElementById("vl-input");
    var fallbackEl = document.getElementById("vl-fallback");
    var keepLocksEl = document.getElementById("vl-keep-locks");
    var statusEl = document.getElementById("vl-status");
    var outputEl = document.getElementById("vl-output");
    var copyBtn = document.getElementById("vl-copy-btn");
    var mapVal = document.getElementById("vl-map-val");
    var mapLookup = document.getElementById("vl-map-lookup");
    var mapReturn = document.getElementById("vl-map-return");
    var mapMode = document.getElementById("vl-map-mode");
    var presetBtns = root.querySelectorAll("[data-vl-preset]");

    function update() {
      var res = convertFormula(inputEl.value, fallbackEl.value, keepLocksEl.checked);
      if (res.error) {
        statusEl.className = "tool-alert tool-alert--warn";
        statusEl.textContent = res.error;
        outputEl.textContent = "— Fix the VLOOKUP input above to generate XLOOKUP —";
        mapVal.textContent = "—";
        mapLookup.textContent = "—";
        mapReturn.textContent = "—";
        mapMode.textContent = "—";
        return;
      }
      statusEl.className = "tool-alert tool-alert--ok";
      statusEl.textContent = res.note;
      outputEl.textContent = res.formula;
      mapVal.textContent = res.lookupVal;
      mapLookup.textContent = res.lookupArray;
      mapReturn.textContent = res.returnArray;
      mapMode.textContent = res.modeExplain;
    }

    inputEl.addEventListener("input", update);
    fallbackEl.addEventListener("input", update);
    keepLocksEl.addEventListener("change", update);

    presetBtns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var key = btn.getAttribute("data-vl-preset");
        var p = PRESETS[key];
        if (!p) return;
        inputEl.value = p.formula;
        fallbackEl.value = p.fallback;
        presetBtns.forEach(function (b) {
          b.classList.toggle("is-active", b === btn);
        });
        update();
      });
    });

    copyBtn.addEventListener("click", function () {
      var text = outputEl.textContent || "";
      if (text.charAt(0) === "=") {
        copyText(text, copyBtn, "Copy Formula");
      }
    });

    update();
  }

  document.addEventListener("DOMContentLoaded", init);
})();
