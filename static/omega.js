// OMEGA Studio dashboard - vanilla JS, no external CDNs.
// Talks to EarnStudio /api/omega/... endpoints. Auth uses the EarnStudio session
// cookie; every POST sends the X-CSRF-Token from /api/me.

(function () {
  "use strict";

  // ---- state ----
  let csrf = null;
  let runbooks = {};
  let selectedRbId = null;
  let selectedTabId = null;
  let browserInfo = { running: false, tabs: [], pending_plans: [], audit_tail: [], port: 9334 };

  // ---- tiny helpers ----
  const $ = (id) => document.getElementById(id);

  // ---- voice (local browser SpeechSynthesis, no external service) ----
  const omegaVoice = {
    key: "omega.voice",
    available: (typeof window !== "undefined" && typeof window.speechSynthesis !== "undefined" && typeof window.SpeechSynthesisUtterance !== "undefined"),
    enabled: true,
    load: function () {
      try {
        const stored = window.localStorage.getItem(this.key);
        if (stored === "0") this.enabled = false;
        else if (stored === "1") this.enabled = true;
        else this.enabled = this.available;
      } catch (e) {
        this.enabled = this.available;
      }
      return this.enabled;
    },
    save: function () {
      try { window.localStorage.setItem(this.key, this.enabled ? "1" : "0"); } catch (e) { /* ignore */ }
    },
    syncUI: function () {
      const btn = $("voice-toggle");
      if (!btn) return;
      btn.textContent = this.enabled ? "Voice: on" : "Voice: off";
      btn.setAttribute("aria-pressed", this.enabled ? "true" : "false");
    },
    say: function (text) {
      if (!this.enabled || !this.available) return;
      try {
        const msg = String(text || "").slice(0, 180);
        if (!msg) return;
        window.speechSynthesis.cancel();
        const u = new window.SpeechSynthesisUtterance(msg);
        u.rate = 1.05;
        u.lang = "en-US";
        window.speechSynthesis.speak(u);
      } catch (e) {
        // Never throw: headless browsers may have no voices or reject speak().
      }
    },
    toggle: function () {
      this.enabled = !this.enabled;
      this.save();
      this.syncUI();
      if (this.enabled && this.available) {
        this.say("OMEGA Studio voice on.");
      } else if (this.enabled && !this.available) {
        showNotice("Voice is not available in this browser.");
      }
    },
    test: function () {
      if (!this.available) {
        showNotice("Voice is not available in this browser.");
        return;
      }
      if (!this.enabled) {
        showNotice("Voice is off. Turn voice on to hear the test.", "warn");
        return;
      }
      this.say("OMEGA Studio is ready.");
    },
  };

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, (c) => (
      { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
    ));
  }

  function showNotice(message, kind) {
    const box = $("omega-notice");
    if (!box) return;
    box.textContent = message || "";
    box.className = "omega-notice" + (kind === "error" ? " error" : kind === "warn" ? " warn" : "");
    if (!message) box.classList.add("hidden");
  }

  function showSignedOut(message) {
    const box = $("omega-notice");
    if (!box) return;
    box.className = "omega-notice warn";
    box.innerHTML = esc(message || "Please sign in on the EarnStudio home page first.") +
      ' <a href="/">Go to EarnStudio sign in</a>';
  }

  async function api(path, method, body) {
    const opts = { method: method || "GET", credentials: "same-origin", headers: { "Accept": "application/json" } };
    if (body !== undefined && body !== null) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
    if ((method || "GET") !== "GET" && csrf) {
      opts.headers["X-CSRF-Token"] = csrf;
    }
    const resp = await fetch(path, opts);
    if (resp.status === 401) {
      showSignedOut("Your session ended. Sign in again on the EarnStudio home page.");
      throw new Error("Not signed in");
    }
    let data = null;
    try { data = await resp.json(); } catch (e) { data = null; }
    if (!resp.ok) {
      throw new Error((data && data.error) || ("Request failed (" + resp.status + ")"));
    }
    return data || {};
  }

  // ---- runbooks ----

  async function loadRunbooks() {
    try {
      const data = await api("/api/omega/runbooks", "GET");
      runbooks = data.runbooks || {};
      renderRunbooksList();
      if (!selectedRbId || !runbooks[selectedRbId]) {
        selectedRbId = Object.keys(runbooks)[0] || null;
      }
      renderRunbookDetail();
    } catch (e) {
      $("runbook-detail").innerHTML = '<p class="empty">' + esc("Could not load runbooks: " + e.message) + "</p>";
    }
  }

  function renderRunbooksList() {
    const list = $("runbooks-list");
    const ids = Object.keys(runbooks);
    if (!ids.length) {
      list.innerHTML = '<p class="empty">No runbooks found.</p>';
      return;
    }
    list.innerHTML = ids.map((id) => {
      const rb = runbooks[id];
      const steps = rb.steps || [];
      const done = steps.filter((s) => s.status === "done").length;
      return '<button type="button" class="runbook-btn' + (id === selectedRbId ? " active" : "") +
        '" data-rb-id="' + esc(id) + '">' +
        '<span class="rb-title">' + esc(rb.title) + "</span>" +
        '<span class="rb-meta">' + esc(rb.category || "") + " &middot; " + done + "/" + steps.length + " done</span></button>";
    }).join("");
    Array.from(list.querySelectorAll(".runbook-btn")).forEach((btn) => {
      btn.addEventListener("click", () => {
        selectedRbId = btn.getAttribute("data-rb-id");
        renderRunbooksList();
        renderRunbookDetail();
      });
    });
  }

  function renderRunbookDetail() {
    const box = $("runbook-detail");
    const progress = $("runbook-progress");
    const rb = selectedRbId ? runbooks[selectedRbId] : null;
    if (!rb) {
      box.innerHTML = '<p class="empty">Select a runbook.</p>';
      if (progress) progress.textContent = "";
      return;
    }
    const steps = rb.steps || [];
    const done = steps.filter((s) => s.status === "done").length;
    if (progress) progress.textContent = "(" + done + "/" + steps.length + " steps done)";

    const guardrails = (rb.guardrails || []).map((g) => "<li>" + esc(g) + "</li>").join("");
    let html = "<h3>" + esc(rb.title) + '</h3><p class="rb-summary">' + esc(rb.summary || "") + "</p>";
    if (guardrails) html += '<ul class="rb-guardrails">' + guardrails + "</ul>";

    steps.forEach((step) => {
      const status = step.status || "todo";
      html += '<div class="step st-' + esc(status) + '" data-step-id="' + esc(step.id) + '">' +
        '<div class="step-head">' +
        '<span class="step-id">' + esc(step.id) + "</span>" +
        '<span class="badge ' + (step.owner_only ? "owner" : "agent") + '">' + (step.owner_only ? "owner-only" : "assistant may prepare") + "</span>" +
        '<span class="badge status js-status-label">' + esc(status) + "</span>" +
        "</div>" +
        '<p class="step-text">' + esc(step.text) + "</p>" +
        (step.verify ? '<p class="step-verify">Verify: ' + esc(step.verify) + "</p>" : "") +
        '<div class="step-controls">' +
        '<select class="js-step-status" aria-label="Step status">' +
        ["todo", "doing", "done", "blocked"].map((s) =>
          '<option value="' + s + '"' + (s === status ? " selected" : "") + ">" + s + "</option>"
        ).join("") +
        "</select>" +
        '<input type="text" class="js-step-note" maxlength="220" placeholder="Short note (optional)" value="' + esc(step.note || "") + '">' +
        '<button type="button" class="btn btn-secondary js-step-save">Save step</button>' +
        "</div></div>";
    });
    box.innerHTML = html;

    Array.from(box.querySelectorAll(".js-step-save")).forEach((btn) => {
      btn.addEventListener("click", () => saveStep(btn.closest(".step")));
    });
  }

  async function saveStep(stepEl) {
    if (!stepEl || !selectedRbId) return;
    const stepId = stepEl.getAttribute("data-step-id");
    const status = stepEl.querySelector(".js-step-status").value;
    const note = stepEl.querySelector(".js-step-note").value;
    try {
      await api("/api/omega/step-status", "POST", {
        runbook_id: selectedRbId, step_id: stepId, status: status, note: note,
      });
      await Promise.all([loadRunbooks(), loadStatus()]);
      showNotice("Saved " + selectedRbId + " / " + stepId + " as " + status + ".");
      omegaVoice.say("Step saved.");
    } catch (e) {
      showNotice("Could not save the step: " + e.message, "error");
    }
  }

  // ---- browser status / tabs / plans / audit ----

  async function loadStatus() {
    try {
      browserInfo = await api("/api/omega/browser-status", "GET");
    } catch (e) {
      return;
    }
    const running = !!browserInfo.running;
    const st = $("browser-status");
    st.textContent = running
      ? "Running on port " + (browserInfo.port || 9334) + " - " + (browserInfo.tabs || []).length + " tab(s)"
      : "Not running";
    st.className = "browser-status" + (running ? " running" : "");

    const tabs = browserInfo.tabs || [];
    if (selectedTabId && !tabs.some((t) => t.id === selectedTabId)) selectedTabId = null;
    if (!selectedTabId && tabs.length) selectedTabId = tabs[0].id;

    renderTabs();
    renderPlans();
    renderAudit();
    renderSelectedTabLabel();
  }

  function renderSelectedTabLabel() {
    const label = $("selected-tab-label");
    if (!label) return;
    if (!selectedTabId) { label.textContent = "No tab selected"; return; }
    const tab = (browserInfo.tabs || []).find((t) => t.id === selectedTabId);
    label.textContent = tab ? ("Selected tab: " + (tab.title || tab.url || tab.id)) : "No tab selected";
  }

  function renderTabs() {
    const box = $("browser-tabs");
    const tabs = browserInfo.tabs || [];
    if (!browserInfo.running) {
      box.innerHTML = '<p class="empty">OMEGA browser is not running. Click "Launch OMEGA Browser" - it opens a separate window with its own profile.</p>';
      return;
    }
    if (!tabs.length) {
      box.innerHTML = '<p class="empty">No tabs open yet. Enter a URL below and open it.</p>';
      return;
    }
    box.innerHTML = tabs.map((t) =>
      '<div class="tab-row' + (t.id === selectedTabId ? " selected" : "") + '" data-tab-id="' + esc(t.id) + '">' +
      '<div class="tab-info"><span class="tab-title">' + esc(t.title || "(no title)") + "</span>" +
      '<span class="tab-url">' + esc(t.url || "") + "</span></div>" +
      '<button type="button" class="btn btn-secondary js-select-tab">' + (t.id === selectedTabId ? "Selected" : "Select") + "</button>" +
      "</div>"
    ).join("");
    Array.from(box.querySelectorAll(".js-select-tab")).forEach((btn) => {
      btn.addEventListener("click", () => {
        selectedTabId = btn.closest(".tab-row").getAttribute("data-tab-id");
        renderTabs();
        renderSelectedTabLabel();
      });
    });
  }

  function planSummary(plan) {
    if (plan.action === "type") return "Type into: " + plan.target;
    return "Click: " + plan.target;
  }

  function renderPlans() {
    const box = $("plans-list");
    const plans = browserInfo.pending_plans || [];
    if (!plans.length) {
      box.innerHTML = '<p class="empty">No pending plans.</p>';
      return;
    }
    box.innerHTML = plans.map((p) =>
      '<div class="plan-item" data-plan-id="' + esc(p.plan_id) + '">' +
      '<span class="plan-line"><strong>' + esc(planSummary(p)) + "</strong></span>" +
      '<span class="plan-meta">' + esc(p.url || "") + " &middot; tab " + esc(String(p.tab_id || "").slice(0, 8)) +
      " &middot; expires in " + esc(p.expires_in) + "s</span>" +
      '<button type="button" class="btn btn-approve js-approve-plan">Approve &amp; run (once)</button>' +
      "</div>"
    ).join("");
    Array.from(box.querySelectorAll(".js-approve-plan")).forEach((btn) => {
      btn.addEventListener("click", () => approvePlan(btn.closest(".plan-item").getAttribute("data-plan-id")));
    });
  }

  function auditSummary(entry) {
    const bits = [entry.timestamp || "", entry.event || ""];
    if (entry.runbook_id) bits.push(entry.runbook_id + ":" + (entry.step_id || "") + " -> " + (entry.status || ""));
    if (entry.action) bits.push(entry.action);
    if (entry.target) bits.push("target=" + entry.target);
    if (entry.url) bits.push(entry.url);
    if (entry.status && entry.status !== "done" && entry.event === "step_status") { /* already shown */ }
    if (entry.already_running === false) bits.push("launched");
    if (entry.ok === true) bits.push("ok");
    if (entry.ok === false) bits.push("failed");
    if (entry.error) bits.push("error=" + entry.error);
    if (entry.reason) bits.push("reason=" + entry.reason);
    return bits.filter(Boolean).join(" - ");
  }

  function renderAudit() {
    const box = $("audit-list");
    const entries = (browserInfo.audit_tail || []).slice().reverse();
    if (!entries.length) {
      box.innerHTML = '<p class="empty">No audit entries yet.</p>';
      return;
    }
    box.innerHTML = entries.map((entry) => {
      const isError = entry.reason || entry.ok === false;
      const isOk = entry.ok === true;
      const cls = isError ? " ev-error" : (isOk ? " ev-ok" : "");
      return '<div class="audit-item' + cls + '">' + esc(auditSummary(entry)) + "</div>";
    }).join("");
  }

  // ---- browser actions ----

  async function launchBrowser() {
    const btn = $("launch-browser");
    btn.disabled = true;
    showNotice("Launching OMEGA browser on port 9334...");
    try {
      const data = await api("/api/omega/browser-launch", "POST", {});
      if (data.ok) {
        showNotice("OMEGA browser is running on port " + (data.port || 9334) + ". Sign in to any site yourself in that window.");
        omegaVoice.say("Browser launched.");
      } else {
        showNotice(data.error || "Could not launch the browser.", "error");
        omegaVoice.say("Something went wrong.");
      }
    } catch (e) {
      showNotice("Browser launch failed: " + e.message, "error");
      omegaVoice.say("Something went wrong.");
    }
    btn.disabled = false;
    await loadStatus();
  }

  async function openUrl(useSelectedTab) {
    const url = $("url-input").value.trim();
    if (!url) { showNotice("Enter a URL first.", "warn"); return; }
    if (useSelectedTab && !selectedTabId) { showNotice("Select a tab first.", "warn"); return; }
    try {
      const body = useSelectedTab ? { url: url, tab_id: selectedTabId } : { url: url };
      const data = await api("/api/omega/open-url", "POST", body);
      if (data.ok) {
        if (data.tab && data.tab.id) selectedTabId = data.tab.id;
        showNotice("Opened " + url);
        $("url-input").value = "";
      } else {
        showNotice(data.error || "Could not open that URL.", "error");
        omegaVoice.say("Something went wrong.");
      }
    } catch (e) {
      showNotice("Could not open that URL: " + e.message, "error");
      omegaVoice.say("Something went wrong.");
    }
    await loadStatus();
  }

  async function readPage() {
    if (!selectedTabId) { showNotice("Select a tab first.", "warn"); return; }
    const out = $("read-output");
    out.classList.remove("hidden");
    out.textContent = "Reading...";
    try {
      const data = await api("/api/omega/read-page", "POST", { tab_id: selectedTabId });
      if (data.ok) {
        out.textContent = "Title: " + (data.title || "") + "\nURL: " + (data.url || "") + "\n\n" + (data.text || "");
      } else {
        out.textContent = data.error || "Could not read the page.";
      }
    } catch (e) {
      out.textContent = "Read failed: " + e.message;
    }
  }

  async function takeScreenshot() {
    if (!selectedTabId) { showNotice("Select a tab first.", "warn"); return; }
    try {
      const data = await api("/api/omega/screenshot", "POST", { tab_id: selectedTabId });
      if (data.ok && data.url) {
        const box = $("screenshot-box");
        box.classList.remove("hidden");
        $("screenshot-img").src = data.url + "?t=" + Date.now();
        const link = $("screenshot-link");
        link.href = data.url;
        showNotice("Screenshot saved locally (" + data.file + ").");
      } else {
        showNotice(data.error || "Screenshot failed.", "error");
        omegaVoice.say("Something went wrong.");
      }
    } catch (e) {
      showNotice("Screenshot failed: " + e.message, "error");
      omegaVoice.say("Something went wrong.");
    }
  }

  async function planClick() {
    if (!selectedTabId) { showNotice("Select a tab first.", "warn"); return; }
    const input = $("plan-click-target");
    const target = input.value.trim();
    if (!target) { showNotice("Enter the button text or a CSS selector.", "warn"); return; }
    try {
      const data = await api("/api/omega/plan-click", "POST", { tab_id: selectedTabId, text_or_selector: target });
      if (data.ok) {
        input.value = "";
        showNotice("Click plan saved. Approve it in Pending Plans within 3 minutes; nothing has been clicked yet.");
        omegaVoice.say("Plan ready for approval.");
      } else {
        showNotice(data.error || "Could not save the plan.", "error");
        omegaVoice.say("Plan refused.");
      }
    } catch (e) {
      showNotice("Could not save the click plan: " + e.message, "error");
      omegaVoice.say("Plan refused.");
    }
    await loadStatus();
  }

  async function planType() {
    if (!selectedTabId) { showNotice("Select a tab first.", "warn"); return; }
    const targetInput = $("plan-type-target");
    const textInput = $("plan-type-text");
    const target = targetInput.value.trim();
    const text = textInput.value;
    if (!target) { showNotice("Enter the field label or a CSS selector.", "warn"); return; }
    try {
      const data = await api("/api/omega/plan-type", "POST", {
        tab_id: selectedTabId, label_or_selector: target, text: text,
      });
      if (data.ok) {
        targetInput.value = "";
        textInput.value = "";
        showNotice("Typing plan saved (" + data.text_length + " characters). Approve it in Pending Plans within 3 minutes; nothing has been typed yet.");
        omegaVoice.say("Plan ready for approval.");
      } else {
        showNotice(data.error || "Could not save the plan.", "error");
        omegaVoice.say("Plan refused.");
      }
    } catch (e) {
      showNotice("Could not save the typing plan: " + e.message, "error");
      omegaVoice.say("Plan refused.");
    }
    await loadStatus();
  }

  async function approvePlan(planId) {
    if (!planId) return;
    if (!window.confirm("Approve and run this plan once?\n\nPlan: " + planId)) return;
    try {
      const data = await api("/api/omega/run-plan", "POST", { plan_id: planId, approved: true });
      if (data.ok) {
        showNotice("Plan ran: " + (data.action || "") + " - done.");
        omegaVoice.say("Plan executed.");
      } else {
        showNotice("Plan not run: " + (data.error || "unknown error"), "error");
        omegaVoice.say("Plan refused.");
      }
    } catch (e) {
      showNotice("Plan failed: " + e.message, "error");
      omegaVoice.say("Plan refused.");
    }
    await loadStatus();
  }

  // ---- deploy kit ----

  function deploySlug() {
    const el = $("deploy-slug");
    return el ? el.value.trim() : "";
  }

  function renderDeployOutput(data, heading) {
    const out = $("deploy-output");
    if (!out) return;
    const result = data || {};
    out.classList.remove("hidden");
    let html = '<p class="deploy-heading">' + esc(heading || "Deploy Kit") + "</p>";
    if (result.slug) html += '<p class="deploy-meta">Slug: <span class="step-id">' + esc(result.slug) + "</span></p>";
    if (result.dir) html += '<p class="deploy-meta">Folder: <span class="step-id">' + esc(result.dir) + "</span></p>";
    if (result.generated_at) html += '<p class="deploy-meta">Generated: ' + esc(result.generated_at) + "</p>";
    if (result.error) html += '<p class="deploy-error">' + esc(result.error) + "</p>";
    const files = Array.isArray(result.files) ? result.files : [];
    if (files.length) {
      html += '<div class="deploy-rows">' + files.map((f) => {
        const present = f.present === undefined ? "" : (f.present ? "present" : "missing");
        return '<div class="deploy-row"><span>' + esc(f.name || "") + "</span>" +
          '<span class="muted">' + esc(f.bytes == null ? "" : String(f.bytes) + " bytes") +
          (present ? " &middot; " + esc(present) : "") + "</span></div>";
      }).join("") + "</div>";
    }
    if (result.total_bytes != null) {
      html += '<p class="deploy-meta">Total: ' + esc(String(result.total_bytes)) + " bytes</p>";
    }
    const markers = result.markers && typeof result.markers === "object" ? Object.keys(result.markers) : [];
    if (markers.length) {
      html += '<p class="deploy-marker">' + markers.map((k) =>
        esc(k) + ": " + (result.markers[k] ? "yes" : "no")).join(" &middot; ") + "</p>";
    }
    const notes = Array.isArray(result.notes) ? result.notes : [];
    if (notes.length) {
      html += '<ul class="deploy-notes">' + notes.map((n) => "<li>" + esc(n) + "</li>").join("") + "</ul>";
    }
    if (result.dir) {
      html += '<p class="deploy-meta">See DEPLOY-NOTES.txt inside ' + esc(result.dir) + " for the upload reminder.</p>";
    }
    out.innerHTML = html;
  }

  async function deployPreflight() {
    const slug = deploySlug();
    if (!slug) { showNotice("Enter a deploy slug first (for example portfolio).", "warn"); return; }
    try {
      const data = await api("/api/omega/deploy-preflight", "POST", { slug: slug });
      renderDeployOutput(data, "Deploy preflight");
      if (data.ok) {
        showNotice("Deploy preflight OK for " + slug + ". Nothing has been uploaded.");
        omegaVoice.say("Files checked.");
      } else {
        showNotice(data.error || "Deploy preflight found problems; see the file list below.", "error");
        omegaVoice.say("Check failed.");
      }
    } catch (e) {
      renderDeployOutput({ ok: false, slug: slug, error: e.message }, "Deploy preflight");
      showNotice("Deploy preflight failed: " + e.message, "error");
      omegaVoice.say("Check failed.");
    }
    await loadStatus();
  }

  async function deployKit() {
    const slug = deploySlug();
    if (!slug) { showNotice("Enter a deploy slug first (for example portfolio).", "warn"); return; }
    try {
      const data = await api("/api/omega/deploy-kit", "POST", { slug: slug });
      renderDeployOutput(data, "Deploy kit");
      if (data.ok) {
        showNotice("Deploy kit staged at " + (data.dir || "deploy-kit/" + slug) + ". Owner uploads these files manually; OMEGA does not publish.");
        omegaVoice.say("Deploy kit built.");
      } else {
        showNotice(data.error || "Could not build the deploy kit.", "error");
        omegaVoice.say("Something went wrong.");
      }
    } catch (e) {
      renderDeployOutput({ ok: false, slug: slug, error: e.message }, "Deploy kit");
      showNotice("Build deploy kit failed: " + e.message, "error");
      omegaVoice.say("Something went wrong.");
    }
    await loadStatus();
  }

  // ---- agents hub ----

  function renderHub(data) {
    const status = $("hub-status");
    const list = $("hub-list");
    const delegBox = $("hub-delegations");
    if (!status || !list || !delegBox) return;
    if (!data || data.available !== true) {
      const err = (data && data.error) ? data.error : "Hub snapshot unavailable.";
      status.textContent = "Hub unavailable: " + err;
      list.innerHTML = "";
      delegBox.innerHTML = "";
      omegaVoice.say("Hub snapshot unavailable.");
      return;
    }
    const agents = Array.isArray(data.agents) ? data.agents : [];
    const delegations = Array.isArray(data.delegations) ? data.delegations : [];
    const generated = data.generated_at ? (" · " + data.generated_at) : "";
    status.textContent = agents.length + " agents · " + delegations.length + " delegations" + generated;

    if (!agents.length) {
      list.innerHTML = '<p class="empty">No agents in the hub snapshot.</p>';
    } else {
      list.innerHTML = agents.map((agent) => {
        const sites = Array.isArray(agent.sites) ? agent.sites : [];
        const siteButtons = sites.map((site) =>
          '<button type="button" class="btn btn-secondary js-hub-site" data-url="' + esc(site.url || "") + '">' +
          esc(site.label || "Open site") + "</button>"
        ).join("");
        const meta = [
          esc(agent.status || "unknown"),
          "progress " + esc(String(agent.progress == null ? 0 : agent.progress)) + "%",
          "open tasks " + esc(String(agent.open_tasks == null ? 0 : agent.open_tasks)),
        ].join(" · ");
        return '<div class="hub-row" data-agent-id="' + esc(agent.id || "") + '">' +
          '<div class="hub-main">' +
            '<div class="hub-title">' +
              '<span class="hub-icon">' + esc(agent.icon || "") + "</span>" +
              '<span class="hub-name">' + esc(agent.name || agent.id || "Agent") + "</span>" +
              '<span class="badge status">' + esc(agent.status || "unknown") + "</span>" +
            "</div>" +
            '<div class="hub-meta">' + meta + "</div>" +
            '<div class="hub-tagline">' + esc(agent.tagline || "") + "</div>" +
            (agent.next_action ? '<div class="hub-next">Next: ' + esc(agent.next_action) + "</div>" : "") +
          "</div>" +
          '<div class="hub-sites">' + (siteButtons || '<span class="muted">No allowed site</span>') + "</div>" +
        "</div>";
      }).join("");

      Array.from(list.querySelectorAll(".js-hub-site")).forEach((btn) => {
        btn.addEventListener("click", () => openHubSite(btn));
      });
    }

    if (!delegations.length) {
      delegBox.innerHTML = "";
    } else {
      delegBox.innerHTML = '<h3 class="hub-subhead">Delegations</h3>' +
        '<div class="hub-deleg-list">' + delegations.map((d) =>
          '<div class="hub-deleg">' +
            '<span class="hub-deleg-id">' + esc(d.id || "") + "</span>" +
            '<span class="hub-deleg-title">' + esc(d.title || "") + "</span>" +
            '<span class="hub-deleg-meta">' + esc(d.status || "") + (d.worker ? " · " + esc(d.worker) : "") + (d.updated ? " · " + esc(d.updated) : "") + "</span>" +
          "</div>"
        ).join("") + "</div>";
    }
  }

  async function openHubSite(btn) {
    const url = btn ? String(btn.getAttribute("data-url") || "").trim() : "";
    if (!url) { showNotice("No site URL is configured for this agent.", "warn"); return; }
    try {
      const data = await api("/api/omega/open-url", "POST", { url: url });
      if (data.ok) {
        if (data.tab && data.tab.id) selectedTabId = data.tab.id;
        showNotice("Opened " + url + " in the OMEGA browser.");
        await loadStatus();
      } else {
        showNotice(data.error || "Could not open that site.", "error");
        omegaVoice.say("Something went wrong.");
      }
    } catch (e) {
      showNotice("Could not open that site: " + e.message, "error");
      omegaVoice.say("Something went wrong.");
    }
  }

  async function loadHub() {
    try {
      const data = await api("/api/omega/hub", "GET");
      renderHub(data);
    } catch (e) {
      const status = $("hub-status");
      if (status) status.textContent = "Could not load hub snapshot: " + e.message;
    }
  }

  // ---- boot ----

  async function refreshAll() {
    await Promise.all([loadRunbooks(), loadStatus(), loadHub()]);
  }

  async function init() {
    try {
      const resp = await fetch("/api/me", { credentials: "same-origin", headers: { "Accept": "application/json" } });
      if (resp.status === 401) { showSignedOut(); return; }
      if (!resp.ok) throw new Error("session check failed");
      const me = await resp.json();
      csrf = me.csrf || null;
    } catch (e) {
      showSignedOut("Could not reach EarnStudio. Is the server running?");
      return;
    }

    omegaVoice.load();
    omegaVoice.syncUI();

    $("refresh-all").addEventListener("click", refreshAll);
    $("launch-browser").addEventListener("click", launchBrowser);
    $("open-new-tab").addEventListener("click", () => openUrl(false));
    $("open-selected-tab").addEventListener("click", () => openUrl(true));
    $("read-page-btn").addEventListener("click", readPage);
    $("screenshot-btn").addEventListener("click", takeScreenshot);
    $("plan-click-btn").addEventListener("click", planClick);
    $("plan-type-btn").addEventListener("click", planType);
    $("deploy-preflight-btn").addEventListener("click", deployPreflight);
    $("deploy-kit-btn").addEventListener("click", deployKit);

    const voiceToggle = $("voice-toggle");
    if (voiceToggle) voiceToggle.addEventListener("click", () => omegaVoice.toggle());
    const voiceTest = $("voice-test-btn");
    if (voiceTest) voiceTest.addEventListener("click", () => omegaVoice.test());

    await refreshAll();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
