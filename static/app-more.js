'use strict';

/* EarnStudio: Services, AI Toolkit, Launch Plan, Safety & Money, Settings, boot. */

/* ======================================================================
   SERVICES
   ====================================================================== */
function renderServices(root) {
  root.appendChild(viewHead('Services you can sell',
    'Pick 2–3 that match your skills. Prices are typical beginner rates in India — raise them as you collect reviews. Click any card for the step-by-step playbook.',
    []
  ));

  const cats = ['All'].concat(Array.from(new Set(SERVICES.map((s) => s.category))));
  root.appendChild(h('div', { class: 'chip-row' }, cats.map((c) => h('button', {
    class: 'chip' + (state.serviceFilter === c ? ' active' : ''), type: 'button',
    onclick: () => { state.serviceFilter = c; setView('services'); },
  }, c))));

  const list = SERVICES.filter((s) => state.serviceFilter === 'All' || s.category === state.serviceFilter);
  root.appendChild(h('div', { class: 'svc-grid' }, list.map((svc) => {
    const card = h('div', { class: 'card svc-card', role: 'button', tabindex: '0', 'aria-label': svc.title + ' — view details' },
      h('div', { class: 'svc-top' },
        h('div', { class: 'svc-emoji' }, svc.emoji),
        h('div', null, h('div', { class: 'svc-title' }, svc.title), h('div', { class: 'goal-meta' },
          h('span', { class: 'badge badge-teal' }, svc.category), h('span', { class: 'badge' }, svc.level)
        ))
      ),
      h('div', { class: 'svc-price' }, svc.price),
      h('div', { class: 'svc-meta' }, '⏱ ' + svc.time + ' · 🔥 Demand: ' + svc.demand),
      h('div', { class: 'svc-desc' }, svc.what),
      h('div', { class: 'svc-more' }, 'View playbook →')
    );
    card.addEventListener('click', () => openServiceModal(svc));
    card.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); openServiceModal(svc); } });
    return card;
  })));

  root.appendChild(h('p', { class: 'small muted', style: null },
    '⚠️ No service here is "guaranteed income". A service earns only when you deliver it well to a real customer. Never pay anyone to get work.'));
}

function openServiceModal(svc) {
  const content = h('div', { class: 'svc-detail' },
    h('div', { class: 'svc-top' },
      h('div', { class: 'svc-emoji' }, svc.emoji),
      h('div', null, h('div', { class: 'svc-title', style: null }, svc.title), h('div', { class: 'goal-meta' },
        h('span', { class: 'badge badge-teal' }, svc.category), h('span', { class: 'badge' }, svc.level), h('span', { class: 'badge' }, 'Demand: ' + svc.demand)
      ))
    ),
    h('div', { class: 'price-big', style: null }, svc.price),
    h('div', { class: 'svc-meta' }, '⏱ Time per job: ' + svc.time),
    h('h4', null, 'What you deliver'), h('p', null, svc.what),
    h('h4', null, 'How to start'), h('ol', null, svc.steps.map((s) => h('li', null, s))),
    h('h4', null, 'How AI helps (and what you must check)'), h('p', null, svc.ai),
    h('h4', null, 'Where to find clients'), h('div', { class: 'chips' }, svc.platforms.map((p) => h('span', { class: 'badge badge-blue' }, p))),
    h('h4', null, 'Pro tip'), h('p', null, '💡 ' + svc.tip),
    h('div', { class: 'form-actions', style: null },
      h('button', { class: 'btn btn-ghost', type: 'button', onclick: closeModal }, 'Close'),
      h('button', { class: 'btn btn-primary', type: 'button', onclick: () => { closeModal(); openIncomeModal(null, { source: svc.title }); } }, '＋ Log income from this')
    )
  );
  openModal(svc.emoji + ' ' + svc.title, content, { size: 'lg' });
}

/* ======================================================================
   AI TOOLKIT
   ====================================================================== */
function renderToolkit(root) {
  root.appendChild(viewHead('AI Toolkit',
    'Copy-ready prompts and free tools to finish client work faster. AI writes the first draft — you check facts, fix the language and deliver quality.',
    []
  ));

  const tabs = h('div', { class: 'tabs' },
    h('button', { class: 'tab-btn' + (state.toolkitTab === 'prompts' ? ' active' : ''), type: 'button', onclick: () => { state.toolkitTab = 'prompts'; setView('toolkit'); } }, '✍️ Prompts (' + PROMPTS.length + ')'),
    h('button', { class: 'tab-btn' + (state.toolkitTab === 'tools' ? ' active' : ''), type: 'button', onclick: () => { state.toolkitTab = 'tools'; setView('toolkit'); } }, '🧰 Tools & Platforms (' + TOOLS.length + ')')
  );
  root.appendChild(tabs);
  const body = h('div');
  root.appendChild(body);
  if (state.toolkitTab === 'tools') renderToolsTab(body); else renderPromptTab(body);
}

function renderPromptTab(body) {
  const cats = ['All'].concat(Array.from(new Set(PROMPTS.map((p) => p.category))));
  const search = h('input', { class: 'input', type: 'search', placeholder: 'Search prompts (e.g., resume, invoice, WhatsApp, price)…', value: state.promptSearch });
  const chipRow = h('div', { class: 'chip-row' });
  const list = h('div', { class: 'prompt-list' });
  body.appendChild(h('div', { class: 'filter-row' }, search));
  body.appendChild(chipRow);
  body.appendChild(list);

  function paint() {
    list.replaceChildren();
    const q = state.promptSearch.trim().toLowerCase();
    const rows = PROMPTS.filter((p) => {
      if (state.promptCategory !== 'All' && p.category !== state.promptCategory) return false;
      if (!q) return true;
      return [p.title, p.desc, p.text, p.category].join(' ').toLowerCase().includes(q);
    });
    if (!rows.length) {
      list.appendChild(h('div', { class: 'card empty' }, h('h3', null, 'No prompts match'), h('p', null, 'Try another word or choose "All".')));
      return;
    }
    rows.forEach((p) => {
      const copyBtn = h('button', { class: 'btn btn-ghost btn-sm', type: 'button' }, '📋 Copy prompt');
      copyBtn.addEventListener('click', async () => {
        const ok = await copyText(p.text);
        if (ok) { copyBtn.textContent = '✓ Copied'; setTimeout(() => { copyBtn.textContent = '📋 Copy prompt'; }, 1600); }
        toast(ok ? 'Prompt copied — paste it into ChatGPT / Gemini / Claude' : 'Could not copy automatically. Select the prompt text and copy it.', ok ? 'ok' : 'err');
      });
      list.appendChild(h('div', { class: 'card prompt-card' },
        h('div', { class: 'prompt-head' },
          h('div', null, h('div', { class: 'prompt-title' }, p.title), h('div', { class: 'prompt-desc' }, p.desc)),
          copyBtn
        ),
        h('pre', { class: 'prompt-text' }, p.text)
      ));
    });
  }

  function paintChips() {
    chipRow.replaceChildren();
    cats.forEach((c) => chipRow.appendChild(h('button', {
      class: 'chip' + (state.promptCategory === c ? ' active' : ''), type: 'button',
      onclick: () => { state.promptCategory = c; paintChips(); paint(); },
    }, c)));
  }
  search.addEventListener('input', () => { state.promptSearch = search.value; paint(); });
  paintChips();
  paint();
}

function renderToolsTab(body) {
  const groups = [];
  const map = {};
  TOOLS.forEach((t) => {
    if (!map[t.cat]) { map[t.cat] = []; groups.push(t.cat); }
    map[t.cat].push(t);
  });
  groups.forEach((cat) => {
    body.appendChild(h('div', { class: 'tool-group' },
      h('h3', null, cat),
      h('div', { class: 'tool-grid' }, map[cat].map((t) => h('div', { class: 'card tool-card' },
        h('div', { class: 'tool-head' }, h('span', { class: 'tool-name' }, t.name), h('span', { class: 'badge badge-teal' }, t.cost)),
        h('div', { class: 'tool-desc' }, t.desc),
        h('a', { class: 'tool-link', href: t.url, target: '_blank', rel: 'noopener noreferrer' }, 'Open website ↗')
      )))
    ));
  });
  body.appendChild(h('p', { class: 'small muted', style: null },
    'These are independent third-party websites — EarnStudio has no affiliation with them. Free tiers and fees can change; always check the official site before paying for anything.'));
}

/* ======================================================================
   LAUNCH PLAN
   ====================================================================== */
async function toggleTask(id, done) {
  try {
    const res = await api('/api/tasks/toggle', { method: 'POST', body: { task_id: id, done: !!done } });
    state.tasks = res.done || [];
    return true;
  } catch (ex) {
    handleApiError(ex);
    return false;
  }
}

function renderPlan(root) {
  const total = ALL_TASKS.length;
  const doneCount = ALL_TASKS.filter((t) => state.tasks.includes(t.id)).length;
  const pct = total ? Math.round((doneCount / total) * 100) : 0;

  root.appendChild(viewHead('30-day launch plan',
    'A realistic path from zero to paying clients. Tick tasks as you finish them — progress is saved automatically.',
    []
  ));

  const bar = h('div', { class: 'progress-bar' });
  bar.style.width = pct + '%';
  let msg = 'Start with Day 1 — just one task today.';
  if (doneCount > 0 && pct < 50) msg = 'Good start. Keep going — outreach is the task that brings money.';
  else if (pct >= 50 && pct < 100) msg = 'More than halfway! Follow up on every lead and invoice.';
  else if (pct === 100) msg = '🎉 Plan complete! Now repeat what worked, raise prices and set next month\'s goal.';
  root.appendChild(h('div', { class: 'card plan-progress' },
    h('div', { class: 'plan-progress-top' },
      h('b', null, doneCount + ' of ' + total + ' tasks done'),
      h('span', { class: 'small muted' }, pct + '% · ' + msg)
    ),
    h('div', { class: 'progress' }, bar)
  ));

  let dayNo = 0;
  PLAN.forEach((week) => {
    const days = week.days.map((day) => {
      dayNo += 1;
      const taskEls = day.tasks.map((t) => {
        const done = state.tasks.includes(t.id);
        const cb = h('input', { type: 'checkbox', checked: done });
        cb.addEventListener('change', async () => {
          const ok = await toggleTask(t.id, cb.checked);
          if (ok) { await refresh(true); } else { cb.checked = !cb.checked; }
        });
        return h('label', { class: 'task' + (done ? ' done' : '') }, cb, h('span', { class: 'task-text' }, t.text));
      });
      return h('div', { class: 'card day-card' },
        h('div', { class: 'day-num' }, h('span', null, 'Day'), h('b', null, String(dayNo))),
        h('div', { class: 'day-body' }, h('div', { class: 'day-title' }, day.title), taskEls)
      );
    });
    root.appendChild(h('div', { class: 'week' },
      h('div', { class: 'week-head' }, h('h2', { class: 'week-title' }, week.title), h('span', { class: 'week-theme' }, week.theme)),
      h('div', { class: 'day-list' }, days)
    ));
  });

  root.appendChild(h('div', { class: 'card card-pad', style: null },
    h('p', { class: 'small muted' }, 'Stuck on a step? Open AI Toolkit → Prompts for outreach, proposals, delivery, invoices and follow-ups. Log every payment in Income so your goals update automatically.')
  ));
}

/* ======================================================================
   SAFETY & MONEY
   ====================================================================== */
function renderSafety(root) {
  root.appendChild(viewHead('Safety & Money',
    'How to earn without getting scammed, get paid safely to your bank, protect your documents and fund your MCA.',
    []
  ));
  GUIDES.forEach((g) => {
    root.appendChild(h('div', { class: 'card guide-card' },
      h('div', { class: 'guide-head' }, h('span', { class: 'guide-icon' }, g.icon), h('h3', { class: 'guide-title' }, g.title)),
      h('ul', { class: 'guide-list' }, g.items.map((item) => h('li', null, item)))
    ));
  });
  root.appendChild(h('div', { class: 'truth-note' },
    h('span', { class: 'tn-ico' }, '🔒'),
    h('div', null, h('b', null, 'EarnStudio will never ask for '), 'your Aadhaar number, bank account number, OTP, UPI PIN or card details. Do not type them into this app, and do not send them to any "client" or "employer" on chat.')
  ));
}

/* ======================================================================
   SETTINGS
   ====================================================================== */
async function logout() {
  try { await api('/api/logout', { method: 'POST', body: {} }); } catch (e) { /* session already gone */ }
  state.profile = null; state.csrf = null;
  closeModal();
  renderLogin();
}

/* ---- Payment QR & Portfolio pay page card (Settings, left column) ---- */
const PAY_QR_TYPES = ['image/png', 'image/jpeg', 'image/webp'];
const PAY_QR_MAX_BYTES = 128 * 1024;
const PAY_PAGE_BOUNDARY = 'Use this only on your own Portfolio and invoices. Never put your UPI or QR on client websites you build for buyers, or on Fiverr/Upwork — those payments go through the marketplace. EarnStudio is local: it cannot confirm a payment. Always check your own UPI app before delivering work.';

function renderPaymentCard() {
  const p = state.profile || {};
  const card = h('div', { class: 'card card-pad pay-card' });
  card.appendChild(h('h2', null, '💳 UPI QR code & pay page'));
  card.appendChild(h('p', null, 'Upload your own UPI QR image to show “Scan to pay via UPI” on your invoices, and generate a pay page for your own Portfolio site.'));

  const previewBox = h('div', { class: 'pay-qr-box' });
  function paintPreview(src, note) {
    previewBox.replaceChildren();
    if (src) {
      previewBox.appendChild(h('img', { class: 'pay-qr-img', src: src, alt: 'UPI QR code preview' }));
      const metaKids = [note || 'Current QR code stored on this computer.'];
      if (p.upi_id) metaKids.push(h('span', { class: 'pay-qr-upi' }, String(p.upi_id)));
      if (p.name) metaKids.push(h('span', { class: 'pay-qr-owner' }, String(p.name)));
      previewBox.appendChild(h('div', { class: 'pay-qr-meta' }, metaKids));
    } else {
      previewBox.appendChild(h('div', { class: 'pay-qr-empty' },
        h('b', null, 'No QR uploaded yet.'),
        h('span', { class: 'pay-qr-meta' }, 'Upload a small PNG, JPEG or WebP image (max 128 KB). Use your own UPI QR image — never a UPI PIN, OTP or bank details.')
      ));
    }
  }
  if (p.has_qr) paintPreview('/api/payment-qr?v=' + encodeURIComponent(String(p.qr_version || 0)), 'Current QR code stored on this computer.');
  else paintPreview('', '');
  card.appendChild(previewBox);

  // ---- Upload / remove QR ----
  const fileInput = h('input', { class: 'input pay-upload-input', type: 'file', accept: 'image/png,image/jpeg,image/webp', 'aria-label': 'Choose UPI QR image' });
  const uploadBtn = h('button', { class: 'btn btn-primary', type: 'button', disabled: true }, 'Upload QR');
  const removeQrBtn = h('button', { class: 'btn btn-ghost', type: 'button', disabled: p.has_qr ? null : true }, 'Remove QR');
  const fileLabel = h('div', { class: 'pay-upload-name small muted' }, 'No file selected.');
  const uploadErr = h('div', { class: 'form-error' });
  let pendingDataUrl = null; // kept in memory only while uploading — never logged

  fileInput.addEventListener('change', () => {
    showFormError(uploadErr, '');
    pendingDataUrl = null;
    uploadBtn.disabled = true;
    const file = fileInput.files && fileInput.files[0];
    if (!file) { fileLabel.textContent = 'No file selected.'; return; }
    fileLabel.textContent = 'Selected: ' + file.name;
    const typeOk = PAY_QR_TYPES.includes(file.type) || (!file.type && /\.(png|jpe?g|webp)$/i.test(file.name || ''));
    if (!typeOk) { showFormError(uploadErr, 'Choose a PNG, JPEG or WebP image. SVG, GIF and other file types are not accepted.'); return; }
    if (!file.size) { showFormError(uploadErr, 'That file is empty. Choose a QR image.'); return; }
    if (file.size > PAY_QR_MAX_BYTES) { showFormError(uploadErr, 'That image is larger than 128 KB. Choose a smaller QR image.'); return; }
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result !== 'string' || !/^data:image\/(png|jpeg|webp);base64,/.test(reader.result)) {
        showFormError(uploadErr, 'Could not read that image as PNG, JPEG or WebP. Try choosing the file again.');
        return;
      }
      pendingDataUrl = reader.result;
      paintPreview(reader.result, 'Preview of “' + file.name + '” — click “Upload QR” to save it.');
      uploadBtn.disabled = false;
    };
    reader.onerror = () => { showFormError(uploadErr, 'Could not read that file. Try choosing it again.'); };
    reader.readAsDataURL(file);
  });

  uploadBtn.addEventListener('click', async () => {
    if (!pendingDataUrl) return;
    showFormError(uploadErr, '');
    uploadBtn.disabled = true; uploadBtn.textContent = 'Uploading…';
    try {
      const res = await api('/api/payment-qr', { method: 'PUT', body: { data_url: pendingDataUrl } });
      state.profile = res.profile || state.profile;
      pendingDataUrl = null;
      toast('UPI QR code saved');
      await refresh(true);
    } catch (ex) {
      uploadBtn.disabled = false; uploadBtn.textContent = 'Upload QR';
      if (ex.status === 401) handleApiError(ex); else showFormError(uploadErr, ex.message);
    }
  });

  removeQrBtn.addEventListener('click', async () => {
    if (!window.confirm('Remove your UPI QR code from EarnStudio? Invoices will stop showing a QR code, and your Portfolio pay page will need a new QR before you update it again.')) return;
    showFormError(uploadErr, '');
    removeQrBtn.disabled = true;
    try {
      const res = await api('/api/payment-qr', { method: 'DELETE' });
      state.profile = res.profile || state.profile;
      toast('UPI QR code removed');
      await refresh(true);
    } catch (ex) {
      removeQrBtn.disabled = false;
      if (ex.status === 401) handleApiError(ex); else showFormError(uploadErr, ex.message);
    }
  });

  card.appendChild(h('div', { class: 'pay-upload-row' },
    h('label', { class: 'field pay-upload-field' },
      h('span', { class: 'field-label' }, 'Choose QR image (PNG, JPEG or WebP, max 128 KB)'),
      fileInput
    ),
    h('div', { class: 'pay-upload-actions' }, uploadBtn, removeQrBtn)
  ));
  card.appendChild(fileLabel);
  card.appendChild(uploadErr);

  // ---- Portfolio pay page ----
  const payStatus = h('div', { class: 'pay-page-status small' });
  function paintPayStatus() {
    const prof = state.profile || {};
    payStatus.replaceChildren();
    if (prof.pay_page_ready) {
      payStatus.appendChild(h('span', { class: 'badge badge-teal' }, 'Ready'));
      payStatus.appendChild(document.createTextNode(' Your UPI ID and QR code are saved — you can create or update pay.html.'));
    } else {
      payStatus.appendChild(h('span', { class: 'badge' }, 'Not ready'));
      const need = [];
      if (!prof.upi_id) need.push('save your UPI ID in the profile card above');
      if (!prof.has_qr) need.push('upload a QR code above');
      payStatus.appendChild(document.createTextNode(' To create the Portfolio pay page: ' + (need.length ? need.join(' and ') : 'save your profile') + '.'));
    }
  }
  const payMsg = h('div', { class: 'pay-page-msg small' });
  function setPayMsg(text, kind) {
    payMsg.textContent = text || '';
    payMsg.className = 'pay-page-msg small' + (kind ? ' ' + kind : '');
  }
  const createPageBtn = h('button', { class: 'btn btn-primary', type: 'button' }, 'Create / Update portfolio pay page');
  createPageBtn.addEventListener('click', async () => {
    setPayMsg('', '');
    createPageBtn.disabled = true; createPageBtn.textContent = 'Creating…';
    try {
      const res = await api('/api/portfolio-pay-page', { method: 'POST', body: {} });
      if (res.linked === false) {
        setPayMsg(res.message || 'pay.html was created, but it could not be linked from index.html (no workspace.html link found, or index.html is missing).', 'err');
        toast('Pay page created, but not linked from index.html', 'err');
      } else {
        setPayMsg('Portfolio pay page updated: pay.html (deployed separately when you publish Portfolio).', 'ok');
        toast('Portfolio pay page updated');
      }
    } catch (ex) {
      if (ex.status === 401) { handleApiError(ex); return; }
      setPayMsg(ex.message, 'err');
      toast(ex.message, 'err');
    } finally {
      createPageBtn.disabled = false; createPageBtn.textContent = 'Create / Update portfolio pay page';
    }
  });
  const removePageBtn = h('button', { class: 'btn btn-ghost', type: 'button' }, 'Remove from portfolio');
  removePageBtn.addEventListener('click', async () => {
    if (!window.confirm('Remove pay.html, its QR copy (pay-qr.*) and the “Pay via UPI” link from your Portfolio folder? A pay.html you replaced or edited yourself (without the EarnStudio marker) is left alone.')) return;
    setPayMsg('', '');
    removePageBtn.disabled = true; removePageBtn.textContent = 'Removing…';
    try {
      const res = await api('/api/portfolio-pay-page', { method: 'DELETE' });
      if (res.page_removed || res.link_removed) {
        const parts = [];
        parts.push(res.page_removed ? 'pay.html deleted' : 'pay.html not removed (missing, or edited by you without the EarnStudio marker)');
        parts.push(res.link_removed ? 'footer link removed' : 'no EarnStudio footer link found');
        setPayMsg('Removed from Portfolio: ' + parts.join('; ') + '.', 'ok');
        toast('Portfolio pay page removed');
      } else {
        setPayMsg('Nothing to remove: no EarnStudio pay page or pay-page link was found in your Portfolio folder.', 'ok');
        toast('Nothing to remove from Portfolio');
      }
    } catch (ex) {
      if (ex.status === 401) { handleApiError(ex); return; }
      setPayMsg(ex.message, 'err');
      toast(ex.message, 'err');
    } finally {
      removePageBtn.disabled = false; removePageBtn.textContent = 'Remove from portfolio';
    }
  });

  card.appendChild(h('div', { class: 'pay-section' },
    h('h3', null, '🌐 Portfolio pay page'),
    h('p', { class: 'small muted' }, 'Creates pay.html and copies your QR image (pay-qr.*) into your Portfolio folder. Nothing is uploaded or published — you deploy Portfolio yourself (for example with GitHub Pages or Netlify).'),
    payStatus,
    h('div', { class: 'form-actions pay-page-actions' }, createPageBtn, removePageBtn),
    payMsg
  ));
  paintPayStatus();

  card.appendChild(h('div', { class: 'pay-boundary' },
    h('b', null, 'Where this may appear: '),
    PAY_PAGE_BOUNDARY
  ));
  return card;
}

function renderSettings(root) {
  root.appendChild(viewHead('Settings', 'Your invoice details, password and local backup.', []));
  const p = state.profile || {};
  const grid = h('div', { class: 'settings-grid' });
  root.appendChild(grid);

  // ---- Profile card ----
  const fName = h('input', { class: 'input', type: 'text', maxlength: 60, value: p.name || '', required: true });
  const fBiz = h('input', { class: 'input', type: 'text', maxlength: 80, value: p.business_name || '', placeholder: 'e.g., Anand Digital Studio (optional)' });
  const fUpi = h('input', { class: 'input', type: 'text', maxlength: 80, value: p.upi_id || '', placeholder: 'e.g., yourname@bank', autocomplete: 'off', spellcheck: 'false' });
  const fEmail = h('input', { class: 'input', type: 'email', maxlength: 120, value: p.email || '', placeholder: 'you@example.com' });
  const fPhone = h('input', { class: 'input', type: 'tel', maxlength: 20, value: p.phone || '', placeholder: '+91 9xxxxxxxxx' });
  const profErr = h('div', { class: 'form-error' });
  const profBtn = h('button', { class: 'btn btn-primary', type: 'submit' }, 'Save profile');
  const profForm = h('form', { class: 'form' },
    h('div', { class: 'form-grid' }, field('Your name', fName), field('Business name (shown on invoices)', fBiz)),
    field('UPI ID (for receiving payments on invoices)', fUpi, 'Only your UPI ID — like name@bank. Never enter a UPI PIN, OTP, password or bank account number here. Add your UPI QR code in “UPI QR code & pay page” below.'),
    h('div', { class: 'form-grid' }, field('Email (optional, on invoices)', fEmail), field('Phone (optional, on invoices)', fPhone)),
    profErr,
    h('div', { class: 'form-actions' }, profBtn)
  );
  profForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    showFormError(profErr, '');
    profBtn.disabled = true; profBtn.textContent = 'Saving…';
    try {
      const res = await api('/api/profile', { method: 'PUT', body: {
        name: fName.value.trim(), business_name: fBiz.value.trim(), upi_id: fUpi.value.trim(),
        email: fEmail.value.trim(), phone: fPhone.value.trim(),
      } });
      state.profile = res.profile;
      toast('Profile saved');
      await refresh(true);
    } catch (ex) {
      profBtn.disabled = false; profBtn.textContent = 'Save profile';
      if (ex.status === 401) handleApiError(ex); else showFormError(profErr, ex.message);
    }
  });
  grid.appendChild(h('div', { class: 'stack' },
    h('div', { class: 'card card-pad' },
      h('h2', null, '👤 Profile & payment details'),
      h('p', null, 'Shown on invoices and used for UPI payment details. Upload your UPI QR code in the card below.'),
      profForm
    ),
    renderPaymentCard()
  ));

  // ---- Right column ----
  const right = h('div', { class: 'stack' });

  const cur = h('input', { class: 'input', type: 'password', maxlength: 128, autocomplete: 'current-password', placeholder: 'Current password', required: true });
  const nw = h('input', { class: 'input', type: 'password', maxlength: 128, autocomplete: 'new-password', placeholder: 'New password (8+ characters)', required: true });
  const nw2 = h('input', { class: 'input', type: 'password', maxlength: 128, autocomplete: 'new-password', placeholder: 'Repeat new password', required: true });
  const pwErr = h('div', { class: 'form-error' });
  const pwBtn = h('button', { class: 'btn btn-primary', type: 'submit' }, 'Update password');
  const pwForm = h('form', { class: 'form' }, field('Current password', cur), field('New password', nw), field('Confirm new password', nw2), pwErr, h('div', { class: 'form-actions' }, pwBtn));
  pwForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    showFormError(pwErr, '');
    if (nw.value.length < 8) return showFormError(pwErr, 'New password must be at least 8 characters.');
    if (nw.value !== nw2.value) return showFormError(pwErr, 'New passwords do not match.');
    pwBtn.disabled = true; pwBtn.textContent = 'Updating…';
    try {
      const res = await api('/api/change-password', { method: 'POST', body: { current_password: cur.value, new_password: nw.value } });
      state.csrf = res.csrf;
      cur.value = ''; nw.value = ''; nw2.value = '';
      toast('Password updated. Other sessions were signed out.');
      pwBtn.disabled = false; pwBtn.textContent = 'Update password';
    } catch (ex) {
      pwBtn.disabled = false; pwBtn.textContent = 'Update password';
      if (ex.status === 401 && ex.message === 'Current password is incorrect.') showFormError(pwErr, ex.message);
      else if (ex.status === 401) handleApiError(ex);
      else showFormError(pwErr, ex.message);
    }
  });
  right.appendChild(h('div', { class: 'card card-pad' },
    h('h2', null, '🔑 Change password'),
    h('p', null, 'Changing your password signs out all existing sessions.'),
    pwForm
  ));

  const otherBtn = h('button', { class: 'btn btn-ghost', type: 'button' }, '📱 Sign out all other devices');
  const otherMsg = h('div', { class: 'form-error' });
  otherBtn.addEventListener('click', async () => {
    if (!window.confirm('Sign out every OTHER device or browser signed in to EarnStudio? This device stays signed in.')) return;
    otherMsg.textContent = '';
    otherBtn.disabled = true; otherBtn.textContent = 'Signing out…';
    try {
      await api('/api/logout-others', { method: 'POST', body: {} });
      toast('All other devices were signed out.');
    } catch (ex) {
      if (ex.status === 401) handleApiError(ex); else otherMsg.textContent = ex.message;
    } finally {
      otherBtn.disabled = false; otherBtn.textContent = '📱 Sign out all other devices';
    }
  });
  right.appendChild(h('div', { class: 'card card-pad' },
    h('h2', null, '📱 Other devices'),
    h('p', null, 'Used EarnStudio on another laptop or phone? End those sessions here without changing your password. This device stays signed in. To sign out THIS device, use “Sign out” below.'),
    h('div', { class: 'form-actions' }, otherBtn),
    otherMsg
  ));

  right.appendChild(h('div', { class: 'card card-pad' },
    h('h2', null, '🔒 Privacy & your data'),
    h('p', null, 'EarnStudio runs only on this computer. There is no cloud account, no analytics and no third-party request.'),
    h('div', { class: 'kv' }, h('span', null, 'Data location'), h('b', null, 'data/earnstudio.db (this folder)')),
    h('div', { class: 'kv' }, h('span', null, 'Server address'), h('b', null, '127.0.0.1 only (not on the internet)')),
    h('div', { class: 'kv' }, h('span', null, 'Password storage'), h('b', null, 'PBKDF2-SHA256 salted hash')),
    h('div', { class: 'kv' }, h('span', null, 'Version'), h('b', null, 'EarnStudio 1.0.0')),
    h('div', { class: 'form-actions', style: null },
      h('a', { class: 'btn btn-ghost', href: '/api/export', download: 'earnstudio-backup.json' }, '⬇ Download backup (JSON)'),
      h('button', { class: 'btn btn-ghost', type: 'button', onclick: logout }, 'Sign out')
    )
  ));

  right.appendChild(h('div', { class: 'card card-pad' },
    h('h2', null, '🛡️ Keep your documents safe'),
    h('ul', { class: 'guide-list' },
      h('li', null, 'Never store Aadhaar, PAN, bank account numbers, passbooks, OTPs, PINs or passwords in this app or any chat.'),
      h('li', null, 'The documents in your Downloads folder (passbook, Aadhaar, UPI QR) are sensitive — move them to a locked folder and never send them to clients.'),
      h('li', null, 'Before sharing any document, mask all but the last 4 digits of account/Aadhaar numbers.'),
      h('li', null, 'Download a backup regularly (Settings → Download backup) and keep it somewhere safe.')
    )
  ));

  grid.appendChild(right);
}

/* ======================================================================
   Boot
   ====================================================================== */
async function boot() {
  let status;
  try {
    status = await fetch('/api/status').then((r) => r.json());
  } catch (e) {
    const app = document.getElementById('app');
    app.replaceChildren(h('div', { class: 'boot-screen' }, 'Cannot reach the EarnStudio server. Make sure app.py is running (double-click "Start EarnStudio.bat"), then reload this page.'));
    return;
  }
  if (status.setup_required) { renderSetup(); return; }
  try {
    const me = await api('/api/me');
    state.profile = me.profile;
    state.csrf = me.csrf;
    await loadData();
    renderShell();
  } catch (e) {
    if (e && e.status === 401) { renderLogin(); return; }
    const app = document.getElementById('app');
    app.replaceChildren(h('div', { class: 'boot-screen' }, 'Could not load EarnStudio: ' + ((e && e.message) || 'unknown error')));
  }
}

document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    const r = document.getElementById('modal-root');
    if (r && r._onClose) { r._onClose(); return; }
    document.body.classList.remove('nav-open');
  }
});

document.addEventListener('DOMContentLoaded', boot);
