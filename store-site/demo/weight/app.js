/* WeightCheck — private BMI + weight tracker. All data stays in this browser. */
(function () {
  "use strict";

  var KEY_HISTORY = "weightcheck.history.v1";
  var KEY_GOAL = "weightcheck.goal.v1";
  var KEY_UNIT = "weightcheck.unit.v1";
  var LB_PER_KG = 2.2046226218;

  var $ = function (id) { return document.getElementById(id); };
  var storageOk = true;
  try {
    var probe = "__wc_probe__";
    window.localStorage.setItem(probe, "1");
    window.localStorage.removeItem(probe);
  } catch (e) { storageOk = false; }

  var entries = [];
  var goalKg = null;
  var unit = "metric";
  var pending = null;
  var toastTimer = null;

  /* ---------- small helpers ---------- */
  function round(n, digits) { var f = Math.pow(10, digits); return Math.round(n * f) / f; }
  function clamp(n, lo, hi) { return Math.min(hi, Math.max(lo, n)); }
  function fmtKg(kg) { return round(kg, 1).toFixed(1) + " kg"; }
  function fmtLb(kg) { return round(kg * LB_PER_KG, 1).toFixed(1) + " lb"; }
  function fmtWeight(kg) { return unit === "metric" ? fmtKg(kg) : fmtLb(kg); }
  function fmtWeightCompact(kg) { return round(kg, 1) + (unit === "metric" ? " kg" : " lb"); }

  function toast(msg) {
    var el = $("wcToast");
    el.textContent = msg;
    el.classList.add("show");
    if (toastTimer) { clearTimeout(toastTimer); }
    toastTimer = setTimeout(function () { el.classList.remove("show"); }, 2600);
  }

  function esc(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function categoryFor(bmi) {
    if (bmi < 18.5) { return { key: "under", label: "Underweight" }; }
    if (bmi < 25) { return { key: "normal", label: "Normal" }; }
    if (bmi < 30) { return { key: "over", label: "Overweight" }; }
    return { key: "obese", label: "Obese" };
  }

  function formatDate(ts) {
    try {
      return new Date(ts).toLocaleString("en-IN", { day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit" });
    } catch (e) { return new Date(ts).toLocaleString(); }
  }

  /* ---------- persistence (fails silently to memory if storage is disabled) ---------- */
  function load() {
    if (!storageOk) { return; }
    try {
      var raw = JSON.parse(window.localStorage.getItem(KEY_HISTORY) || "[]");
      if (Array.isArray(raw)) {
        entries = raw.filter(function (e) {
          return e && typeof e.ts === "number" && typeof e.kg === "number" && typeof e.bmi === "number" && isFinite(e.kg) && isFinite(e.bmi);
        }).map(function (e) {
          return { id: String(e.id || (e.ts + "-" + e.kg)), ts: e.ts, kg: e.kg, bmi: e.bmi };
        });
      }
      var g = parseFloat(window.localStorage.getItem(KEY_GOAL) || "");
      goalKg = (isFinite(g) && g >= 20 && g <= 400) ? g : null;
      var u = window.localStorage.getItem(KEY_UNIT);
      if (u === "imperial" || u === "metric") { unit = u; }
    } catch (e) { /* keep defaults */ }
  }

  function saveHistory() {
    if (!storageOk) { return; }
    try { window.localStorage.setItem(KEY_HISTORY, JSON.stringify(entries)); } catch (e) { /* ignore quota */ }
  }
  function saveGoal() {
    if (!storageOk) { return; }
    try {
      if (goalKg == null) { window.localStorage.removeItem(KEY_GOAL); }
      else { window.localStorage.setItem(KEY_GOAL, String(goalKg)); }
    } catch (e) { /* ignore */ }
  }
  function saveUnit() {
    if (!storageOk) { return; }
    try { window.localStorage.setItem(KEY_UNIT, unit); } catch (e) { /* ignore */ }
  }

  /* ---------- calculator ---------- */
  function setUnit(next, keepValues) {
    if (next !== "metric" && next !== "imperial") { return; }
    if (next === unit) { return; }
    if (next === "imperial" && keepValues) {
      // Convert current metric inputs for convenience.
      var cm = parseFloat($("heightCm").value);
      var kg = parseFloat($("weightKg").value);
      if (isFinite(cm) && cm > 0) {
        var totalIn = cm / 2.54;
        var ft = Math.floor(totalIn / 12);
        $("heightFt").value = ft;
        $("heightIn").value = round(totalIn - ft * 12, 1);
      }
      if (isFinite(kg) && kg > 0) { $("weightLb").value = round(kg * LB_PER_KG, 1); }
    } else if (next === "metric" && keepValues) {
      var ft2 = parseFloat($("heightFt").value);
      var in2 = parseFloat($("heightIn").value) || 0;
      var lb2 = parseFloat($("weightLb").value);
      if (isFinite(ft2) && ft2 > 0) { $("heightCm").value = round(ft2 * 30.48 + in2 * 2.54, 1); }
      if (isFinite(lb2) && lb2 > 0) { $("weightKg").value = round(lb2 / LB_PER_KG, 1); }
    }
    unit = next;
    saveUnit();
    Array.prototype.forEach.call(document.querySelectorAll(".wc-unit"), function (btn) {
      var on = btn.getAttribute("data-unit") === unit;
      btn.classList.toggle("active", on);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
    });
    $("metricFields").hidden = unit !== "metric";
    $("imperialFields").hidden = unit !== "imperial";
    $("goalLabel").textContent = unit === "metric" ? "Goal weight (kg)" : "Goal weight (lb)";
    $("goalInput").placeholder = unit === "metric" ? "e.g. 65" : "e.g. 145";
    $("goalInput").value = goalKg == null ? "" : round(unit === "metric" ? goalKg : goalKg * LB_PER_KG, 1);
    renderHistory();
  }

  function readInputs() {
    var cm, kg;
    if (unit === "metric") {
      cm = parseFloat($("heightCm").value);
      kg = parseFloat($("weightKg").value);
      if (!isFinite(cm) || cm < 80 || cm > 250) { return { error: "Enter a height between 80 and 250 cm." }; }
      if (!isFinite(kg) || kg < 20 || kg > 400) { return { error: "Enter a weight between 20 and 400 kg." }; }
    } else {
      var ft = parseFloat($("heightFt").value);
      var inch = parseFloat($("heightIn").value);
      if (!isFinite(inch)) { inch = 0; }
      var lb = parseFloat($("weightLb").value);
      if (!isFinite(ft) || ft < 2 || ft > 8 || inch < 0 || inch >= 12) { return { error: "Enter a height between 2 ft and 8 ft (inches 0–11.9)." }; }
      cm = ft * 30.48 + inch * 2.54;
      if (cm < 80 || cm > 250) { return { error: "Enter a height between 80 and 250 cm (about 2 ft 7 in to 8 ft 2 in)." }; }
      if (!isFinite(lb) || lb < 44 || lb > 880) { return { error: "Enter a weight between 44 and 880 lb." }; }
      kg = lb / LB_PER_KG;
    }
    var m = cm / 100;
    var bmi = kg / (m * m);
    return { cm: cm, kg: kg, bmi: bmi };
  }

  function showError(msg) {
    var el = $("bmiError");
    if (!msg) { el.hidden = true; el.textContent = ""; return; }
    el.textContent = msg;
    el.hidden = false;
  }

  function renderResult(reading) {
    var cat = categoryFor(reading.bmi);
    $("resultEmpty").hidden = true;
    $("resultBox").hidden = false;
    $("bmiValue").textContent = reading.bmi.toFixed(1);
    var badge = $("bmiCategory");
    badge.textContent = cat.label;
    badge.className = "wc-badge " + cat.key;
    var m = reading.cm / 100;
    var low = 18.5 * m * m, high = 24.9 * m * m;
    $("bmiRange").textContent = "Healthy weight range for your height: " + fmtWeight(low) + " – " + fmtWeight(high) + ".";
    $("meterPin").style.left = clamp((reading.bmi - 15) / 25 * 100, 2, 98).toFixed(1) + "%";
    $("saveReading").disabled = false;
  }

  function resetCalculator() {
    $("bmiForm").reset();
    showError("");
    pending = null;
    $("resultBox").hidden = true;
    $("resultEmpty").hidden = false;
    $("saveReading").disabled = true;
  }

  /* ---------- history ---------- */
  function renderHistory() {
    var list = $("historyList");
    var summary = $("historySummary");
    var hasData = entries.length > 0 || goalKg != null;
    $("exportBtn").disabled = entries.length === 0;
    $("clearBtn").disabled = !hasData;

    if (!entries.length) {
      list.innerHTML = '<p class="wc-empty-list">No readings saved yet. Calculate your BMI and press &ldquo;Save this reading&rdquo;.</p>';
      summary.textContent = goalKg == null ? "No readings saved yet." : "Goal set: " + fmtWeight(goalKg) + ". Save a reading to track progress.";
      return;
    }

    // Newest first.
    var sorted = entries.slice().sort(function (a, b) { return b.ts - a.ts; });
    var latest = sorted[0];
    var summaryText = "Latest: " + fmtWeight(latest.kg) + " on " + formatDate(latest.ts) + ".";
    if (goalKg != null) {
      var diff = latest.kg - goalKg;
      if (Math.abs(diff) < 0.05) { summaryText += " Goal reached!"; }
      else if (diff > 0) { summaryText += " Goal " + fmtWeight(goalKg) + " — " + fmtWeight(diff) + " to go."; }
      else { summaryText += " Goal " + fmtWeight(goalKg) + " — " + fmtWeight(-diff) + " below goal."; }
    }
    summary.textContent = summaryText;

    var rows = sorted.map(function (e) {
      var cat = categoryFor(e.bmi);
      var shownWeight = unit === "metric" ? fmtKg(e.kg) : fmtLb(e.kg);
      return '<div class="wc-entry">' +
        '<span class="wc-entry-date">' + esc(formatDate(e.ts)) + "</span>" +
        '<span class="wc-entry-main"><strong>' + esc(shownWeight) + "</strong>" +
        '<span class="wc-dot ' + cat.key + '" aria-hidden="true"></span>' +
        "<span>BMI " + e.bmi.toFixed(1) + " &middot; " + esc(cat.label) + "</span></span>" +
        '<button type="button" class="wc-del" data-remove="' + esc(e.id) + '" aria-label="Remove reading from ' + esc(formatDate(e.ts)) + '">Remove</button>' +
        "</div>";
    }).join("");
    list.innerHTML = rows;
  }

  function saveReading() {
    if (!pending) { return; }
    var entry = {
      id: Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 7),
      ts: Date.now(),
      kg: round(pending.kg, 2),
      bmi: round(pending.bmi, 2)
    };
    entries.push(entry);
    saveHistory();
    pending = null;
    $("saveReading").disabled = true;
    renderHistory();
    toast(storageOk ? "Reading saved on this device." : "Saved for this session only — browser storage is blocked.");
  }

  function removeEntry(id) {
    entries = entries.filter(function (e) { return e.id !== id; });
    saveHistory();
    renderHistory();
    toast("Reading removed.");
  }

  function setGoal() {
    var raw = $("goalInput").value;
    if (raw === "" || raw == null) {
      goalKg = null;
      saveGoal();
      renderHistory();
      toast("Goal cleared.");
      return;
    }
    var value = parseFloat(raw);
    var kg = unit === "metric" ? value : value / LB_PER_KG;
    if (!isFinite(kg) || kg < 20 || kg > 400) {
      toast(unit === "metric" ? "Enter a goal between 20 and 400 kg, or leave empty to clear." : "Enter a goal between 44 and 880 lb, or leave empty to clear.");
      return;
    }
    goalKg = round(kg, 2);
    saveGoal();
    renderHistory();
    toast("Goal weight set: " + fmtWeight(goalKg));
  }

  function exportCsv() {
    if (!entries.length) { return; }
    var sorted = entries.slice().sort(function (a, b) { return a.ts - b.ts; });
    var lines = ["date_iso,weight_kg,bmi,category"];
    sorted.forEach(function (e) {
      lines.push([new Date(e.ts).toISOString(), e.kg.toFixed(2), e.bmi.toFixed(1), categoryFor(e.bmi).label].join(","));
    });
    // Add BOM so spreadsheet apps read it cleanly.
    var blob = new Blob(["\ufeff" + lines.join("\r\n")], { type: "text/csv;charset=utf-8" });
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url;
    a.download = "weight-history-" + new Date().toISOString().slice(0, 10) + ".csv";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(url); }, 1500);
    toast("CSV downloaded.");
  }

  function clearAll() {
    if (!window.confirm("Delete all saved readings and the goal weight from this browser? This cannot be undone.")) { return; }
    entries = [];
    goalKg = null;
    saveHistory();
    saveGoal();
    $("goalInput").value = "";
    renderHistory();
    toast("All saved data deleted from this browser.");
  }

  /* ---------- events ---------- */
  Array.prototype.forEach.call(document.querySelectorAll(".wc-unit"), function (btn) {
    btn.addEventListener("click", function () { setUnit(btn.getAttribute("data-unit"), true); });
  });

  $("bmiForm").addEventListener("submit", function (event) {
    event.preventDefault();
    showError("");
    var reading = readInputs();
    if (reading.error) {
      pending = null;
      $("saveReading").disabled = true;
      showError(reading.error);
      return;
    }
    pending = reading;
    renderResult(reading);
  });

  $("bmiForm").addEventListener("input", function () {
    // Inputs changed: the displayed result is stale, so block saving it.
    pending = null;
    $("saveReading").disabled = true;
  });

  $("bmiReset").addEventListener("click", resetCalculator);
  $("saveReading").addEventListener("click", saveReading);
  $("goalSave").addEventListener("click", setGoal);
  $("goalInput").addEventListener("keydown", function (event) {
    if (event.key === "Enter") { event.preventDefault(); setGoal(); }
  });
  $("exportBtn").addEventListener("click", exportCsv);
  $("clearBtn").addEventListener("click", clearAll);
  $("historyList").addEventListener("click", function (event) {
    var btn = event.target.closest ? event.target.closest("[data-remove]") : null;
    if (btn) { removeEntry(btn.getAttribute("data-remove")); }
  });

  /* ---------- init ---------- */
  load();
  setUnit(unit, false);
  // setUnit returns early when unit is already metric; initialise UI state explicitly.
  Array.prototype.forEach.call(document.querySelectorAll(".wc-unit"), function (btn) {
    var on = btn.getAttribute("data-unit") === unit;
    btn.classList.toggle("active", on);
    btn.setAttribute("aria-pressed", on ? "true" : "false");
  });
  $("metricFields").hidden = unit !== "metric";
  $("imperialFields").hidden = unit !== "imperial";
  $("goalLabel").textContent = unit === "metric" ? "Goal weight (kg)" : "Goal weight (lb)";
  $("goalInput").placeholder = unit === "metric" ? "e.g. 65" : "e.g. 145";
  $("goalInput").value = goalKg == null ? "" : round(unit === "metric" ? goalKg : goalKg * LB_PER_KG, 1);
  renderHistory();
  if (!storageOk) { toast("Browser storage is blocked — readings will only last for this session."); }

  /* Tiny hook for automated checks (still fully local). */
  window.WeightCheck = {
    categoryFor: categoryFor,
    calculate: function (kg, cm) { var m = cm / 100; var bmi = kg / (m * m); return { bmi: bmi, category: categoryFor(bmi) }; }
  };
})();
