/* DeskCheatSheet — PC Electricity Consumption & Cost Calculator */
(function () {
  "use strict";

  var PRESETS = {
    laptop: { activeW: 45, activeH: 6, idleW: 10, idleH: 2, monitorW: 0, eff: 90 },
    office: { activeW: 150, activeH: 8, idleW: 45, idleH: 2, monitorW: 28, eff: 85 },
    gaming: { activeW: 380, activeH: 4, idleW: 75, idleH: 4, monitorW: 40, eff: 90 },
    workstation: { activeW: 620, activeH: 6, idleW: 110, idleH: 3, monitorW: 65, eff: 92 },
    server: { activeW: 65, activeH: 24, idleW: 0, idleH: 0, monitorW: 0, eff: 90 }
  };

  function num(id) {
    var el = document.getElementById(id);
    if (!el) return 0;
    var val = parseFloat(el.value);
    return isNaN(val) || val < 0 ? 0 : val;
  }

  function fmtMoney(amount, symbol) {
    return symbol + amount.toFixed(2);
  }

  function calculate() {
    var activeW = num("pc-active-watts");
    var activeH = Math.min(24, num("pc-active-hours"));
    var idleW = num("pc-idle-watts");
    var idleH = Math.min(Math.max(0, 24 - activeH), num("pc-idle-hours"));
    var monitorW = num("pc-monitor-watts");
    var eff = Math.max(50, Math.min(100, num("pc-psu-eff") || 90)) / 100;
    var rate = num("pc-kwh-rate");
    var days = Math.max(1, Math.min(31, num("pc-days-month") || 30));
    var currencyEl = document.getElementById("pc-currency");
    var sym = currencyEl ? currencyEl.value : "$";

    // Wall draw accounts for PSU AC->DC conversion loss; monitor plugs straight into wall
    var activeWallW = activeW / eff;
    var idleWallW = idleW / eff;
    var totalHours = activeH + idleH;

    var activeKwhDay = (activeWallW * activeH) / 1000;
    var idleKwhDay = (idleWallW * idleH) / 1000;
    var monitorKwhDay = (monitorW * totalHours) / 1000;

    var totalKwhDay = activeKwhDay + idleKwhDay + monitorKwhDay;
    var totalKwhMonth = totalKwhDay * days;
    var totalKwhYear = totalKwhDay * 365;

    var dailyCost = totalKwhDay * rate;
    var monthlyCost = totalKwhMonth * rate;
    var yearlyCost = totalKwhYear * rate;
    // Average grid intensity ~0.385 kg CO2e / kWh (US EPA / global blend)
    var yearlyCo2 = totalKwhYear * 0.385;

    var setText = function (id, value) {
      var el = document.getElementById(id);
      if (el) el.textContent = value;
    };

    setText("res-daily-kwh", totalKwhDay.toFixed(2) + " kWh");
    setText("res-daily-cost", fmtMoney(dailyCost, sym) + " / day");
    setText("res-monthly-cost", fmtMoney(monthlyCost, sym));
    setText("res-monthly-kwh", totalKwhMonth.toFixed(1) + " kWh / mo");
    setText("res-yearly-cost", fmtMoney(yearlyCost, sym));
    setText("res-yearly-kwh", totalKwhYear.toFixed(0) + " kWh / yr");
    setText("res-wall-watts", Math.round(activeWallW + monitorW) + " W");
    setText("res-yearly-co2", yearlyCo2.toFixed(0) + " kg CO₂ / yr");

    var denom = totalKwhDay > 0 ? totalKwhDay : 1;
    var pActive = (activeKwhDay / denom) * 100;
    var pIdle = (idleKwhDay / denom) * 100;
    var pMonitor = (monitorKwhDay / denom) * 100;

    var setWidth = function (id, pct) {
      var el = document.getElementById(id);
      if (el) el.style.width = pct.toFixed(1) + "%";
    };

    setWidth("bar-active", pActive);
    setWidth("bar-idle", pIdle);
    setWidth("bar-monitor", pMonitor);

    setText("legend-active", "Active PC: " + pActive.toFixed(0) + "% (" + activeKwhDay.toFixed(2) + " kWh/d)");
    setText("legend-idle", "Idle PC: " + pIdle.toFixed(0) + "% (" + idleKwhDay.toFixed(2) + " kWh/d)");
    setText("legend-monitor", "Monitor & Peripherals: " + pMonitor.toFixed(0) + "% (" + monitorKwhDay.toFixed(2) + " kWh/d)");
  }

  document.addEventListener("DOMContentLoaded", function () {
    var root = document.getElementById("pc-power-calc");
    if (!root) return;

    var inputs = root.querySelectorAll("input, select");
    inputs.forEach(function (inp) {
      inp.addEventListener("input", calculate);
      inp.addEventListener("change", calculate);
    });

    var presetBtns = root.querySelectorAll("[data-preset]");
    presetBtns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var key = btn.getAttribute("data-preset");
        var p = PRESETS[key];
        if (!p) return;
        document.getElementById("pc-active-watts").value = p.activeW;
        document.getElementById("pc-active-hours").value = p.activeH;
        document.getElementById("pc-idle-watts").value = p.idleW;
        document.getElementById("pc-idle-hours").value = p.idleH;
        document.getElementById("pc-monitor-watts").value = p.monitorW;
        document.getElementById("pc-psu-eff").value = String(p.eff);

        presetBtns.forEach(function (b) {
          b.classList.toggle("is-active", b === btn);
        });
        calculate();
      });
    });

    calculate();
  });
})();
