/* DeskCheatSheet — Monitor PPI & Windows 11 Scaling Calculator (Vanilla JS) */
(function () {
  "use strict";

  var PRESETS = {
    "24-1080": { diag: 24, w: 1920, h: 1080, dist: 65 },
    "27-1440": { diag: 27, w: 2560, h: 1440, dist: 65 },
    "32-4k": { diag: 32, w: 3840, h: 2160, dist: 70 },
    "27-4k": { diag: 27, w: 3840, h: 2160, dist: 65 },
    "34-uw": { diag: 34, w: 3440, h: 1440, dist: 70 },
    "14-28k": { diag: 14, w: 2880, h: 1800, dist: 50 },
    "156-1080": { diag: 15.6, w: 1920, h: 1080, dist: 55 },
  };

  function gcd(a, b) {
    a = Math.abs(Math.round(a));
    b = Math.abs(Math.round(b));
    while (b) {
      var t = b;
      b = a % b;
      a = t;
    }
    return a || 1;
  }

  function formatAspect(w, h) {
    var ratio = w / h;
    if (Math.abs(ratio - 16 / 9) < 0.02) return "16:9";
    if (Math.abs(ratio - 16 / 10) < 0.02) return "16:10";
    if (Math.abs(ratio - 21 / 9) < 0.06) return "21:9";
    if (Math.abs(ratio - 32 / 9) < 0.05) return "32:9";
    if (Math.abs(ratio - 3 / 2) < 0.02) return "3:2";
    var d = gcd(w, h);
    return Math.round(w / d) + ":" + Math.round(h / d);
  }

  function recommendWindowsScale(ppi) {
    if (ppi < 112) return { pct: 100, note: "Native 1:1 desktop crispness (Windows 11 baseline)." };
    if (ppi <= 136) return { pct: 125, note: "Comfortable text size without shrinking workspace." };
    if (ppi <= 168) return { pct: 150, note: "Crisp HiDPI fonts with generous desktop space." };
    if (ppi <= 195) return { pct: 175, note: "Balanced HiDPI clarity for compact 4K displays." };
    if (ppi <= 225) return { pct: 200, note: "Clean 2x integer HiDPI scaling (razor-sharp UI)." };
    if (ppi <= 255) return { pct: 225, note: "High-density laptop/Retina scale for readable text." };
    return { pct: 250, note: "Ultra-high pixel density scale for small 4K+ panels." };
  }

  function scaleNote(effPpi, isRec) {
    if (isRec) return "Recommended sweet spot";
    if (effPpi > 128) return "Small text / maximum workspace";
    if (effPpi >= 90) return "Balanced readability & space";
    return "Large UI / extra-comfortable text";
  }

  function init() {
    var root = document.getElementById("monitor-ppi-calc");
    if (!root) return;

    var diagEl = document.getElementById("ppi-diag");
    var wEl = document.getElementById("ppi-width");
    var hEl = document.getElementById("ppi-height");
    var distEl = document.getElementById("ppi-dist");

    var resPpi = document.getElementById("ppi-res-ppi");
    var resPitch = document.getElementById("ppi-res-pitch");
    var resScale = document.getElementById("ppi-res-scale");
    var resLogical = document.getElementById("ppi-res-logical");
    var resSize = document.getElementById("ppi-res-size");
    var resCm = document.getElementById("ppi-res-cm");
    var resRatio = document.getElementById("ppi-res-ratio");
    var resRetina = document.getElementById("ppi-res-retina");
    var adviceEl = document.getElementById("ppi-advice");
    var tbodyEl = document.getElementById("ppi-scale-tbody");
    var presetBtns = root.querySelectorAll("[data-ppi-preset]");

    function update() {
      var diag = Math.max(1, parseFloat(diagEl.value) || 27);
      var w = Math.max(100, parseInt(wEl.value, 10) || 2560);
      var h = Math.max(100, parseInt(hEl.value, 10) || 1440);
      var distCm = Math.max(10, parseFloat(distEl.value) || 65);

      var diagPx = Math.sqrt(w * w + h * h);
      var ppi = diagPx / diag;
      var dotPitch = 25.4 / ppi;
      var widthIn = w / ppi;
      var heightIn = h / ppi;
      var widthCm = widthIn * 2.54;
      var heightCm = heightIn * 2.54;
      var mp = (w * h) / 1000000;
      var aspect = formatAspect(w, h);
      var retinaCm = (3438 / ppi) * 2.54;
      var isRetina = distCm >= retinaCm;

      var rec = recommendWindowsScale(ppi);
      var logW = Math.round(w / (rec.pct / 100));
      var logH = Math.round(h / (rec.pct / 100));

      resPpi.textContent = ppi.toFixed(1) + " PPI";
      resPitch.textContent = dotPitch.toFixed(3) + " mm dot pitch";
      resScale.textContent = rec.pct + "%";
      resLogical.textContent = logW + " \u00d7 " + logH + " logical";
      resSize.textContent = widthIn.toFixed(1) + '" \u00d7 ' + heightIn.toFixed(1) + '"';
      resCm.textContent = widthCm.toFixed(1) + " \u00d7 " + heightCm.toFixed(1) + " cm";
      resRatio.textContent = aspect;
      resRetina.textContent =
        mp.toFixed(2) + " MP \u00b7 " + (isRetina ? "Retina-sharp at " + distCm + " cm" : "Retina at " + Math.round(retinaCm) + "+ cm");

      adviceEl.textContent =
        "Windows 11 recommendation: Set Scale to " +
        rec.pct +
        "% (" +
        logW +
        " \u00d7 " +
        logH +
        " effective workspace, " +
        (ppi / (rec.pct / 100)).toFixed(0) +
        " effective PPI). " +
        rec.note;

      var scales = [100, 125, 150, 175, 200, 225, 250];
      var rowsHtml = scales
        .filter(function (s) {
          return s <= 200 || s === rec.pct || ppi > 190;
        })
        .map(function (s) {
          var lw = Math.round(w / (s / 100));
          var lh = Math.round(h / (s / 100));
          var effPpi = ppi / (s / 100);
          var isRec = s === rec.pct;
          return (
            "<tr" +
            (isRec ? ' class="is-recommended"' : "") +
            ">" +
            "<td>" +
            s +
            "%" +
            (isRec ? " (Recommended)" : "") +
            "</td>" +
            "<td>" +
            lw +
            " &times; " +
            lh +
            "</td>" +
            "<td>" +
            effPpi.toFixed(1) +
            " PPI</td>" +
            "<td>" +
            scaleNote(effPpi, isRec) +
            "</td>" +
            "</tr>"
          );
        })
        .join("");

      tbodyEl.innerHTML = rowsHtml;
    }

    [diagEl, wEl, hEl, distEl].forEach(function (el) {
      el.addEventListener("input", update);
    });

    presetBtns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var p = PRESETS[btn.getAttribute("data-ppi-preset")];
        if (!p) return;
        diagEl.value = p.diag;
        wEl.value = p.w;
        hEl.value = p.h;
        distEl.value = p.dist;
        presetBtns.forEach(function (b) {
          b.classList.toggle("is-active", b === btn);
        });
        update();
      });
    });

    update();
  }

  document.addEventListener("DOMContentLoaded", init);
})();
