/* DeskCheatSheet — Multi-Mode Percentage Calculator */
(function () {
  "use strict";

  function val(id) {
    var el = document.getElementById(id);
    if (!el || el.value === "") return NaN;
    return parseFloat(el.value);
  }

  function fmt(n) {
    if (!isFinite(n)) return "—";
    var rounded = Math.round(n * 10000) / 10000;
    return Number(rounded).toLocaleString("en-US", { maximumFractionDigits: 4 });
  }

  function updateMode1() {
    var x = val("p1-percent");
    var y = val("p1-base");
    var out = document.getElementById("p1-result");
    var formula = document.getElementById("p1-formula");
    if (isNaN(x) || isNaN(y)) {
      out.textContent = "—";
      formula.textContent = "Enter both numbers";
      return;
    }
    var res = (x / 100) * y;
    out.textContent = fmt(res);
    formula.textContent = "Excel: =" + y + "*(" + x + "/100)";
  }

  function updateMode2() {
    var x = val("p2-part");
    var y = val("p2-whole");
    var out = document.getElementById("p2-result");
    var formula = document.getElementById("p2-formula");
    if (isNaN(x) || isNaN(y) || y === 0) {
      out.textContent = y === 0 ? "Cannot divide by 0" : "—";
      formula.textContent = "Whole value must be non-zero";
      return;
    }
    var res = (x / y) * 100;
    out.textContent = fmt(res) + "%";
    formula.textContent = "Excel: =(" + x + "/" + y + ")*100";
  }

  function updateMode3() {
    var oldVal = val("p3-from");
    var newVal = val("p3-to");
    var out = document.getElementById("p3-result");
    var formula = document.getElementById("p3-formula");
    if (isNaN(oldVal) || isNaN(newVal) || oldVal === 0) {
      out.textContent = oldVal === 0 ? "Start value cannot be 0" : "—";
      formula.textContent = "Excel: =(New-Old)/ABS(Old)";
      return;
    }
    var diff = newVal - oldVal;
    var pct = (diff / Math.abs(oldVal)) * 100;
    var sign = pct > 0 ? "+" : "";
    var dir = pct > 0 ? "increase" : pct < 0 ? "decrease" : "no change";
    out.textContent = sign + fmt(pct) + "% (" + dir + ", Δ " + (diff > 0 ? "+" : "") + fmt(diff) + ")";
    formula.textContent = "Excel: =(" + newVal + "-" + oldVal + ")/ABS(" + oldVal + ")";
  }

  function updateMode4() {
    var base = val("p4-value");
    var pct = val("p4-percent");
    var op = document.getElementById("p4-op").value;
    var out = document.getElementById("p4-result");
    var formula = document.getElementById("p4-formula");
    if (isNaN(base) || isNaN(pct)) {
      out.textContent = "—";
      formula.textContent = "Enter base value and percentage";
      return;
    }
    var res;
    if (op === "add") {
      res = base * (1 + pct / 100);
      out.textContent = fmt(res) + " (+" + fmt(res - base) + ")";
      formula.textContent = "Excel: =" + base + "*(1+" + pct + "/100)";
    } else if (op === "sub") {
      res = base * (1 - pct / 100);
      out.textContent = fmt(res) + " (-" + fmt(base - res) + ")";
      formula.textContent = "Excel: =" + base + "*(1-" + pct + "/100)";
    } else {
      // Reverse: find original price before +pct% markup/tax
      if (1 + pct / 100 === 0) {
        out.textContent = "Invalid %";
        return;
      }
      res = base / (1 + pct / 100);
      out.textContent = fmt(res) + " (original before +" + fmt(pct) + "%)";
      formula.textContent = "Excel: =" + base + "/(1+" + pct + "/100)";
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    var root = document.getElementById("percentage-calc");
    if (!root) return;

    ["p1-percent", "p1-base"].forEach(function (id) {
      document.getElementById(id).addEventListener("input", updateMode1);
    });
    ["p2-part", "p2-whole"].forEach(function (id) {
      document.getElementById(id).addEventListener("input", updateMode2);
    });
    ["p3-from", "p3-to"].forEach(function (id) {
      document.getElementById(id).addEventListener("input", updateMode3);
    });
    ["p4-value", "p4-percent", "p4-op"].forEach(function (id) {
      var el = document.getElementById(id);
      el.addEventListener("input", updateMode4);
      el.addEventListener("change", updateMode4);
    });

    updateMode1();
    updateMode2();
    updateMode3();
    updateMode4();
  });
})();
