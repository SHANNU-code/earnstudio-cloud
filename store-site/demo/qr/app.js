/* QR Studio — all logic runs locally in the browser. */
(function () {
  "use strict";

  var $ = function (id) { return document.getElementById(id); };
  var form = $("qrForm");
  var canvas = $("qrCanvas");
  var placeholder = $("qrPlaceholder");
  var summary = $("qrSummary");
  var errorEl = $("qrError");
  var downloadBtn = $("downloadBtn");
  var downloadNote = $("downloadNote");
  var tabs = Array.prototype.slice.call(document.querySelectorAll(".qr-tab"));
  var panels = Array.prototype.slice.call(document.querySelectorAll(".qr-panel"));
  var currentType = "link";
  var currentLabel = "";

  function clean(v) { return String(v == null ? "" : v).replace(/^\s+|\s+$/g, ""); }

  function showError(msg) {
    errorEl.textContent = msg;
    errorEl.hidden = false;
  }
  function clearError() {
    errorEl.textContent = "";
    errorEl.hidden = true;
  }

  /* ---- Build the QR payload for the active tab ---- */
  function buildPayload(type) {
    if (type === "link") {
      var text = clean($("qrText").value);
      if (!text) { throw new Error("Enter a link or some text first."); }
      if (text.length > 1000) { throw new Error("Please keep the text under 1,000 characters."); }
      return { text: text, label: "Link / text QR" };
    }

    if (type === "upi") {
      var pa = clean($("upiId").value);
      var pn = clean($("upiName").value);
      var am = clean($("upiAmount").value);
      var tn = clean($("upiNote").value);
      if (!/^[A-Za-z0-9._-]{2,64}@[A-Za-z][A-Za-z0-9.-]{1,40}$/.test(pa)) {
        throw new Error("Enter a valid UPI ID, for example name@bank.");
      }
      if (pn.length < 2) { throw new Error("Enter the payee name shown in the UPI app."); }
      if (am && !/^\d{1,8}(\.\d{1,2})?$/.test(am)) {
        throw new Error("Amount must be a number like 499 or 499.50.");
      }
      if (am && Number(am) <= 0) { throw new Error("Amount must be greater than zero."); }
      if (tn.length > 50) { throw new Error("Keep the note under 50 characters."); }
      var parts = ["pa=" + encodeURIComponent(pa), "pn=" + encodeURIComponent(pn)];
      if (am) { parts.push("am=" + encodeURIComponent(am)); }
      parts.push("cu=INR");
      if (tn) { parts.push("tn=" + encodeURIComponent(tn)); }
      return { text: "upi://pay?" + parts.join("&"), label: "UPI payment QR" };
    }

    if (type === "phone") {
      var raw = clean($("phoneNumber").value).replace(/[\s\-().]/g, "");
      if (!/^\+?\d{7,15}$/.test(raw)) {
        throw new Error("Enter a valid phone number (7–15 digits, with country code if needed).");
      }
      return { text: "tel:" + raw, label: "Phone number QR" };
    }

    if (type === "wifi") {
      var ssid = clean($("wifiSsid").value);
      var security = $("wifiSecurity").value;
      var pass = $("wifiPassword").value;
      if (!ssid) { throw new Error("Enter the Wi-Fi network name (SSID)."); }
      if (ssid.length > 64) { throw new Error("Wi-Fi names are at most 64 characters."); }
      if (security !== "nopass" && !pass) { throw new Error("Enter the Wi-Fi password, or choose Open."); }
      if (pass.length > 64) { throw new Error("Wi-Fi passwords are at most 64 characters."); }
      function escWifi(value) {
        return String(value).replace(/([\\;,:"])/g, "\\$1");
      }
      var out = "WIFI:T:" + security + ";S:" + escWifi(ssid) + ";";
      if (security !== "nopass") { out += "P:" + escWifi(pass) + ";"; }
      if ($("wifiHidden").checked) { out += "H:true;"; }
      out += ";";
      return { text: out, label: "Wi-Fi network QR" };
    }

    throw new Error("Choose a QR type first.");
  }

  /* ---- Draw the QR on a canvas using the bundled library ---- */
  function drawQR(text) {
    var qr = qrcode(0, "M");
    qr.addData(text);
    qr.make();

    var count = qr.getModuleCount();
    var quiet = 4;
    var total = count + quiet * 2;
    var cell = Math.max(1, Math.floor(1024 / total));
    var size = cell * total;

    canvas.width = size;
    canvas.height = size;
    var ctx = canvas.getContext("2d");
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, size, size);
    ctx.fillStyle = "#000000";
    for (var row = 0; row < count; row++) {
      for (var col = 0; col < count; col++) {
        if (qr.isDark(row, col)) {
          ctx.fillRect((col + quiet) * cell, (row + quiet) * cell, cell, cell);
        }
      }
    }
    return { count: count, size: size };
  }

  function handleGenerate(event) {
    if (event) { event.preventDefault(); }
    clearError();
    var payload;
    try {
      payload = buildPayload(currentType);
      drawQR(payload.text);
    } catch (err) {
      showError(err && err.message ? err.message : "Could not generate the QR code. Check your input.");
      return;
    }
    currentLabel = payload.label;
    placeholder.hidden = true;
    canvas.hidden = false;
    summary.hidden = false;
    var shown = payload.text.length > 96 ? payload.text.slice(0, 96) + "…" : payload.text;
    summary.textContent = payload.label + " ready · " + shown;
    downloadBtn.disabled = false;
    downloadNote.textContent = "High-resolution PNG, " + canvas.width + " × " + canvas.height + " px, with a quiet zone — ready for print or WhatsApp.";
  }

  function handleDownload() {
    if (downloadBtn.disabled) { return; }
    try {
      var link = document.createElement("a");
      var stamp = new Date().toISOString().slice(0, 19).replace(/[:T]/g, "-");
      link.download = "qr-code-" + stamp + ".png";
      link.href = canvas.toDataURL("image/png");
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
    } catch (err) {
      showError("Your browser blocked the download. Try right-clicking the QR preview and saving it, or use a newer browser.");
    }
  }

  function resetAll() {
    form.reset();
    clearError();
    currentLabel = "";
    canvas.hidden = true;
    placeholder.hidden = false;
    summary.hidden = true;
    summary.textContent = "";
    downloadBtn.disabled = true;
    downloadNote.textContent = "High-resolution PNG (about 1000 px) with a quiet zone — ready for print or WhatsApp.";
  }

  function selectTab(type) {
    currentType = type;
    tabs.forEach(function (tab) {
      var on = tab.getAttribute("data-type") === type;
      tab.classList.toggle("active", on);
      tab.setAttribute("aria-selected", on ? "true" : "false");
      tab.tabIndex = on ? 0 : -1;
    });
    panels.forEach(function (panel) {
      panel.hidden = panel.getAttribute("data-panel") !== type;
    });
    clearError();
    var passRow = $("wifiPassRow");
    if (passRow) { passRow.hidden = $("wifiSecurity").value === "nopass"; }
  }

  tabs.forEach(function (tab) {
    tab.addEventListener("click", function () { selectTab(tab.getAttribute("data-type")); });
    tab.addEventListener("keydown", function (event) {
      if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") { return; }
      event.preventDefault();
      var index = tabs.indexOf(tab);
      var next = (index + (event.key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length;
      tabs[next].focus();
      selectTab(tabs[next].getAttribute("data-type"));
    });
  });

  $("wifiSecurity").addEventListener("change", function () {
    $("wifiPassRow").hidden = this.value === "nopass";
  });

  form.addEventListener("submit", handleGenerate);
  $("resetBtn").addEventListener("click", resetAll);
  downloadBtn.addEventListener("click", handleDownload);

  /* Test hooks: pure functions exposed without touching any network. */
  window.QRStudio = {
    buildPayload: function (type, data) {
      // Populate fields, build and restore so tests can verify payloads.
      var backup = {};
      Object.keys(data).forEach(function (id) {
        var el = $(id);
        if (el) { backup[id] = el.type === "checkbox" ? el.checked : el.value; el.type === "checkbox" ? (el.checked = data[id]) : (el.value = data[id]); }
      });
      try { return buildPayload(type); }
      finally {
        Object.keys(backup).forEach(function (id) {
          var el = $(id);
          if (el) { el.type === "checkbox" ? (el.checked = backup[id]) : (el.value = backup[id]); }
        });
      }
    }
  };

  selectTab("link");
})();
