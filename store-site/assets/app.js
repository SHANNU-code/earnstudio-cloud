/* OMEGA AI Store — storefront behaviour (vanilla JS, no external requests) */
(function () {
  "use strict";

  var S = window.STORE || { root: "", products: {} };
  var modal = document.getElementById("orderModal");
  var orderBody = document.getElementById("orderBody");
  var toastEl = document.getElementById("toast");
  var lastFocus = null;
  var currentMessage = "";
  var toastTimer = null;

  function esc(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function inr(n) {
    var num = Number(n) || 0;
    try { return "\u20B9" + num.toLocaleString("en-IN"); }
    catch (e) { return "\u20B9" + String(num); }
  }

  function toast(msg) {
    if (!toastEl) {
      toastEl = document.createElement("div");
      toastEl.id = "toast";
      toastEl.className = "toast";
      toastEl.setAttribute("role", "status");
      toastEl.setAttribute("aria-live", "polite");
      document.body.appendChild(toastEl);
    }
    toastEl.textContent = msg;
    toastEl.classList.add("show");
    if (toastTimer) { clearTimeout(toastTimer); }
    toastTimer = setTimeout(function () { toastEl.classList.remove("show"); }, 2600);
  }

  function fallbackCopy(text, done) {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.top = "-1000px";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    var ok = false;
    try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
    document.body.removeChild(ta);
    done(ok);
  }

  function copyText(text, okMsg) {
    function done(ok) { toast(ok ? okMsg : "Copy failed — please select and copy manually."); }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(
        function () { done(true); },
        function () { fallbackCopy(text, done); }
      );
    } else {
      fallbackCopy(text, done);
    }
  }

  /* ---------- Mobile navigation ---------- */
  var header = document.querySelector(".site-header");
  var navToggle = document.getElementById("navToggle");
  if (header && navToggle) {
    navToggle.addEventListener("click", function () {
      var open = header.classList.toggle("nav-open");
      navToggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
    Array.prototype.forEach.call(header.querySelectorAll(".site-nav a"), function (a) {
      a.addEventListener("click", function () {
        header.classList.remove("nav-open");
        navToggle.setAttribute("aria-expanded", "false");
      });
    });
  }

  /* ---------- Category filters (homepage) ---------- */
  var filterBtns = document.querySelectorAll(".filter-btn[data-filter]");
  if (filterBtns.length) {
    Array.prototype.forEach.call(filterBtns, function (btn) {
      btn.addEventListener("click", function () {
        var want = btn.getAttribute("data-filter");
        Array.prototype.forEach.call(filterBtns, function (b) {
          var on = b === btn;
          b.classList.toggle("active", on);
          b.setAttribute("aria-pressed", on ? "true" : "false");
        });
        var shown = 0;
        Array.prototype.forEach.call(document.querySelectorAll(".p-card[data-category]"), function (card) {
          var ok = want === "all" || card.getAttribute("data-category") === want;
          card.classList.toggle("is-hidden", !ok);
          if (ok) { shown += 1; }
        });
        var empty = document.getElementById("emptyNote");
        if (empty) { empty.style.display = shown ? "none" : "block"; }
      });
    });

    // Deep link support: index.html?cat=agents#products preselects a category.
    try {
      var wanted = new URLSearchParams(window.location.search).get("cat");
      if (wanted && /^[a-z]+$/.test(wanted)) {
        var preset = document.querySelector('.filter-btn[data-filter="' + wanted + '"]');
        if (preset) { preset.click(); }
      }
    } catch (e) { /* older browsers simply ignore the deep link */ }
  }

  /* ---------- Order modal ---------- */
  function newOrderId() {
    var d = new Date();
    var y = d.getFullYear();
    var m = String(d.getMonth() + 1).padStart(2, "0");
    var day = String(d.getDate()).padStart(2, "0");
    var chars = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
    var tail = "";
    for (var i = 0; i < 4; i++) { tail += chars.charAt(Math.floor(Math.random() * chars.length)); }
    return (S.order_prefix || "AIS") + "-" + String(y) + m + day + "-" + tail;
  }

  function payLabel(p) {
    if (p.is_advance) { return "Advance to pay now"; }
    return "Full payment (one-time)";
  }

  function renderPreview(p, orderId) {
    var html = "";
    html += '<div class="modal-kicker">Store preview &middot; ' + esc(orderId) + "</div>";
    html += '<h2 id="orderTitle">' + esc(p.title) + "</h2>";
    html += '<div class="modal-sub">' + esc(p.tagline || "") + "</div>";
    html += '<div class="price-line"><b>' + esc(inr(p.price)) + "</b><span>" + esc(payLabel(p)) + "</span></div>";
    html += '<div class="modal-preview"><b>Payments are not live in this preview build.</b><br>' +
            "Add your UPI ID and contact details in <code>config.json</code>, run <code>python3 build.py</code>, and this button will open the UPI QR checkout with your real payment details.</div>";
    html += '<div style="margin-top:16px"><button type="button" class="btn btn-ghost btn-block" data-close>Close</button></div>';
    return html;
  }

  function renderLive(p, orderId) {
    var qr = S.root + (p.qr || "");
    var html = "";
    html += '<div class="modal-kicker">Order &middot; ' + esc(orderId) + "</div>";
    html += '<h2 id="orderTitle">' + esc(p.title) + "</h2>";
    html += '<div class="modal-sub">Pay by UPI, then send your payment reference. Delivery starts only after we verify the payment.</div>';
    html += '<div class="price-line"><b>' + esc(inr(p.price)) + "</b><span>" + esc(payLabel(p)) +
            (p.price_note ? " &middot; " + esc(p.price_note) : "") + "</span></div>";

    html += '<div class="pay-box">';
    if (p.qr) {
      html += '<div class="qr-wrap"><img src="' + esc(qr) + '" alt="UPI QR code to pay ' + esc(inr(p.price)) + ' for ' + esc(p.title) + '" width="152" height="152" loading="lazy"></div>';
    } else {
      html += '<div class="qr-fallback">QR code unavailable.<br>Use the UPI ID beside this box.</div>';
    }
    html += '<div><ol class="pay-steps">' +
            "<li>Scan this QR with any UPI app (GPay, PhonePe, Paytm, bank app).</li>" +
            "<li>Pay the exact amount shown above.</li>" +
            "<li>Enter the <strong>UPI reference / UTR</strong> from your payment app below.</li>" +
            "</ol>";
    html += '<div class="upi-id-row"><code id="upiIdText">' + esc(S.upi_id) + "</code>" +
            '<button type="button" class="copy-btn" data-copy-upi>Copy UPI ID</button></div>';
    if (p.upi) {
      html += '<div class="upi-id-row"><a class="btn btn-soft btn-sm" href="' + esc(p.upi) + '">Open UPI app (mobile)</a></div>';
    }
    html += "</div></div>";

    html += '<div class="safety-note"><strong>Never share your UPI PIN, OTP, CVV, card details or passwords.</strong> Paying by UPI QR only asks you to approve the payment inside your own UPI app. We will never ask for those secrets.</div>';

    html += '<form id="orderForm" novalidate>';
    html += '<div class="form-grid">';
    html += '<div class="field"><label for="ordName">Your name *</label><input id="ordName" name="name" type="text" autocomplete="name" placeholder="Full name" maxlength="80" required></div>';
    html += '<div class="field"><label for="ordContact">WhatsApp number or email *</label><input id="ordContact" name="contact" type="text" autocomplete="email" placeholder="Where we can reply" maxlength="120" required></div>';
    html += '<div class="field full"><label for="ordRef">UPI reference / UTR *</label><input id="ordRef" name="ref" type="text" inputmode="text" autocomplete="off" placeholder="e.g. 123456789012" maxlength="40" required><span class="hint">Shown in your UPI app under the payment details. Usually 12 digits.</span></div>';
    html += '<div class="field full"><label for="ordNote">Anything we should know? (optional)</label><input id="ordNote" name="note" type="text" placeholder="Shop name, preferred language, deadline…" maxlength="160"></div>';
    html += "</div>";
    html += '<div class="checks">' +
            '<label class="check"><input type="checkbox" id="ordPaid" required><span>I have paid ' + esc(inr(p.price)) + " via UPI and entered the correct reference.</span></label>" +
            '<label class="check"><input type="checkbox" id="ordTerms" required><span>I agree to the <a href="' + esc(S.root) + 'terms.html" target="_blank" rel="noopener">Terms</a> and <a href="' + esc(S.root) + 'refund.html" target="_blank" rel="noopener">Refund Policy</a>.</span></label>' +
            "</div>";
    html += '<div class="form-error" id="formError" role="alert"></div>';
    html += '<button type="submit" class="btn btn-primary btn-block">Prepare my order message</button>';
    html += "</form>";

    html += '<div id="msgPanel" hidden style="margin-top:18px">';
    html += '<h3 style="font-size:1rem;margin:0 0 8px">Order message ready</h3>';
    html += '<pre class="msg-box" id="msgBox"></pre>';
    html += '<div class="modal-actions" id="msgActions"></div>';
    html += '<p class="modal-foot">Sending the message does not confirm the order by itself. Your order is confirmed after we check the payment. Digital items are sent by WhatsApp or email after confirmation; services start after confirmation and a short requirements check.</p>';
    html += "</div>";

    html += '<p class="modal-foot">Need help before paying? Close this window and use the WhatsApp button on the site.</p>';
    return html;
  }

  function openOrder(id, trigger) {
    if (!modal || !orderBody) { return; }
    var p = S.products && S.products[id];
    if (!p) { return; }
    lastFocus = trigger || document.activeElement;
    var orderId = newOrderId();
    if (S.live) {
      orderBody.innerHTML = renderLive(p, orderId);
      orderBody.setAttribute("data-product", id);
      orderBody.setAttribute("data-order", orderId);
      currentMessage = "";
    } else {
      orderBody.innerHTML = renderPreview(p, orderId);
      orderBody.removeAttribute("data-product");
    }
    modal.hidden = false;
    document.body.style.overflow = "hidden";
    var closeBtn = modal.querySelector(".modal-close");
    if (closeBtn) { closeBtn.focus(); }
  }

  function closeModal() {
    if (!modal || modal.hidden) { return; }
    modal.hidden = true;
    document.body.style.overflow = "";
    if (lastFocus && typeof lastFocus.focus === "function") { lastFocus.focus(); }
  }

  function showError(text) {
    var el = document.getElementById("formError");
    if (el) { el.textContent = text; el.classList.add("show"); }
  }

  function buildMessage(p, orderId, data) {
    var lines = [];
    lines.push("New order \u2014 " + (S.brand || "AI Store"));
    lines.push("Order ID: " + orderId);
    lines.push("Product: " + p.title);
    lines.push("Amount to pay now: " + inr(p.price) + " (" + payLabel(p) + ")");
    lines.push("Payment done via UPI: Yes");
    lines.push("UPI reference (UTR): " + data.ref);
    lines.push("Name: " + data.name);
    lines.push("Contact: " + data.contact);
    if (data.note) { lines.push("Note: " + data.note); }
    lines.push("Time: " + new Date().toLocaleString("en-IN"));
    lines.push("I agree to the Terms and Refund Policy.");
    return lines.join("\n");
  }

  function handleSubmit(event) {
    if (!event.target || event.target.id !== "orderForm") { return; }
    event.preventDefault();
    var id = orderBody.getAttribute("data-product");
    var orderId = orderBody.getAttribute("data-order") || "";
    var p = S.products && S.products[id];
    if (!p) { return; }
    var nameEl = document.getElementById("ordName");
    var contactEl = document.getElementById("ordContact");
    var refEl = document.getElementById("ordRef");
    var noteEl = document.getElementById("ordNote");
    var paidEl = document.getElementById("ordPaid");
    var termsEl = document.getElementById("ordTerms");
    var name = (nameEl.value || "").trim();
    var contact = (contactEl.value || "").trim();
    var ref = (refEl.value || "").replace(/\s+/g, "");
    var note = (noteEl.value || "").trim();

    if (name.length < 2) { showError("Please enter your name."); nameEl.focus(); return; }
    if (contact.length < 5) { showError("Please enter a WhatsApp number or email so we can reply."); contactEl.focus(); return; }
    if (!/^[A-Za-z0-9-]{6,40}$/.test(ref)) { showError("Enter the UPI reference / UTR shown in your payment app (6\u201340 letters or digits)."); refEl.focus(); return; }
    if (!paidEl.checked) { showError("Please confirm that you have completed the UPI payment."); paidEl.focus(); return; }
    if (!termsEl.checked) { showError("Please accept the Terms and Refund Policy to continue."); termsEl.focus(); return; }

    var errEl = document.getElementById("formError");
    if (errEl) { errEl.classList.remove("show"); errEl.textContent = ""; }

    currentMessage = buildMessage(p, orderId, { name: name, contact: contact, ref: ref, note: note });
    var box = document.getElementById("msgBox");
    var panel = document.getElementById("msgPanel");
    var actions = document.getElementById("msgActions");
    box.textContent = currentMessage;

    var html = "";
    if (S.whatsapp) {
      html += '<a class="btn btn-primary" id="sendWhatsApp" target="_blank" rel="noopener" href="#">Send on WhatsApp</a>';
    }
    if (S.email) {
      html += '<a class="btn btn-ghost" id="sendEmail" href="#">Send by email</a>';
    }
    html += '<button type="button" class="btn btn-ghost" data-copy-msg>Copy message</button>';
    actions.innerHTML = html;

    if (S.whatsapp) {
      var wa = document.getElementById("sendWhatsApp");
      wa.href = "https://wa.me/" + String(S.whatsapp).replace(/\D/g, "") + "?text=" + encodeURIComponent(currentMessage);
    }
    if (S.email) {
      var em = document.getElementById("sendEmail");
      em.href = "mailto:" + S.email + "?subject=" + encodeURIComponent("Order " + orderId + " \u2014 " + p.title) + "&body=" + encodeURIComponent(currentMessage);
    }
    panel.hidden = false;
    toast("Order message ready. Send it on WhatsApp or email.");
    panel.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }

  document.addEventListener("click", function (event) {
    var target = event.target;
    if (!(target instanceof Element)) { return; }

    var buy = target.closest("[data-buy]");
    if (buy) {
      event.preventDefault();
      openOrder(buy.getAttribute("data-buy"), buy);
      return;
    }
    if (target.closest("[data-close]")) {
      event.preventDefault();
      closeModal();
      return;
    }
    if (target.closest("[data-copy-upi]")) {
      if (S.upi_id) { copyText(S.upi_id, "UPI ID copied"); }
      return;
    }
    if (target.closest("[data-copy-msg]")) {
      if (currentMessage) { copyText(currentMessage, "Order message copied"); }
      return;
    }
  });

  if (orderBody) {
    orderBody.addEventListener("submit", handleSubmit);
  }

  document.addEventListener("keydown", function (event) {
    if (!modal || modal.hidden) { return; }
    if (event.key === "Escape") { event.preventDefault(); closeModal(); return; }
    if (event.key === "Tab") {
      var focusables = modal.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]), [tabindex]:not([tabindex="-1"])');
      var visible = Array.prototype.filter.call(focusables, function (el) { return el.offsetParent !== null; });
      if (!visible.length) { return; }
      var first = visible[0];
      var last = visible[visible.length - 1];
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    }
  });

  /* Expose a tiny hook for manual testing in the console. */
  window.StoreUI = { openOrder: openOrder, closeModal: closeModal };
})();
