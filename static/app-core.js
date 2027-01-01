'use strict';

/* EarnStudio front-end core: helpers, API client, auth, shell, dashboard. */

const state = {
  profile: null,
  csrf: null,
  goals: [],
  income: [],
  leads: [],
  invoices: [],
  tasks: [],
  view: 'dashboard',
  toolkitTab: 'prompts',
  serviceFilter: 'All',
  promptCategory: 'All',
  promptSearch: '',
  incomeFilter: 'all',
  incomeSearch: '',
  planFilter: 'all',
};

const GOAL_CATS = {
  fees: { emoji: '🎓', label: 'MCA / College fees' },
  laptop: { emoji: '💻', label: 'Laptop' },
  phone: { emoji: '📱', label: 'Mobile phone' },
  other: { emoji: '🎯', label: 'Other goal' },
};

const GOAL_PRESETS = [
  { title: 'MCA Fees', category: 'fees' },
  { title: 'Laptop', category: 'laptop' },
  { title: 'Mobile Phone', category: 'phone' },
];

const LEAD_STAGES = [
  { id: 'lead', label: 'New lead', badge: 'badge' },
  { id: 'contacted', label: 'Contacted', badge: 'badge badge-blue' },
  { id: 'proposal', label: 'Proposal sent', badge: 'badge badge-teal' },
  { id: 'negotiating', label: 'Negotiating', badge: 'badge badge-amber' },
  { id: 'won', label: 'Won ✓', badge: 'badge badge-green' },
  { id: 'lost', label: 'Lost', badge: 'badge badge-red' },
];
const STAGE_MAP = {};
LEAD_STAGES.forEach((s) => { STAGE_MAP[s.id] = s; });

const INVOICE_STATUS = {
  draft: { label: 'Draft', badge: 'badge' },
  sent: { label: 'Sent', badge: 'badge badge-blue' },
  paid: { label: 'Paid ✓', badge: 'badge badge-green' },
};

const PAY_METHODS = ['UPI', 'Bank transfer', 'Cash', 'Fiverr', 'Upwork', 'Freelancer', 'Payoneer', 'Wise', 'PayPal', 'Other'];

const NAV = [
  { id: 'dashboard', label: 'Dashboard', icon: '🏠' },
  { id: 'goals', label: 'Goals', icon: '🎯' },
  { id: 'income', label: 'Income', icon: '💰' },
  { id: 'clients', label: 'Clients', icon: '🤝' },
  { id: 'invoices', label: 'Invoices', icon: '🧾' },
  { id: 'services', label: 'Services', icon: '🛠️' },
  { id: 'toolkit', label: 'AI Toolkit', icon: '🤖' },
  { id: 'plan', label: 'Launch Plan', icon: '🚀' },
  { id: 'safety', label: 'Safety & Money', icon: '🛡️' },
  { id: 'settings', label: 'Settings', icon: '⚙️' },
];

/* ---------------- tiny DOM / format helpers ---------------- */
function addChildren(el, children) {
  for (const c of children) {
    if (c === null || c === undefined || c === false || c === '') continue;
    if (Array.isArray(c)) addChildren(el, c);
    else if (c instanceof Node) el.appendChild(c);
    else el.appendChild(document.createTextNode(String(c)));
  }
}

function h(tag, props, ...children) {
  const el = document.createElement(tag);
  if (props) {
    for (const [k, v] of Object.entries(props)) {
      if (v === null || v === undefined || v === false) continue;
      if (k === 'class') el.className = v;
      else if (k === 'dataset') Object.assign(el.dataset, v);
      else if (k.startsWith('on') && typeof v === 'function') el.addEventListener(k.slice(2).toLowerCase(), v);
      else if (k === 'value' || k === 'checked' || k === 'disabled' || k === 'selected' || k === 'required' || k === 'readOnly') el[k] = v;
      else el.setAttribute(k, v === true ? '' : String(v));
    }
  }
  addChildren(el, children);
  return el;
}

function field(labelText, control, hint) {
  return h('label', { class: 'field' },
    h('span', { class: 'field-label' }, labelText),
    control,
    hint ? h('span', { class: 'field-hint' }, hint) : null
  );
}

const INR_FMT = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2 });
function money(n) {
  const v = Math.round((Number(n) || 0) * 100) / 100;
  return '₹' + INR_FMT.format(v);
}
function sum(arr) { return arr.reduce((a, b) => a + (Number(b) || 0), 0); }
function firstName(name) { return String(name || 'there').trim().split(/\s+/)[0]; }
function plural(n, word) { return n + ' ' + word + (n === 1 ? '' : 's'); }
function pad2(n) { return String(n).padStart(2, '0'); }
function todayStr() { const d = new Date(); return d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate()); }
function parseDate(s) {
  if (!s || !/^\d{4}-\d{2}-\d{2}$/.test(s)) return null;
  const p = s.split('-').map(Number);
  const d = new Date(p[0], p[1] - 1, p[2]);
  return isNaN(d.getTime()) ? null : d;
}
function daysUntil(s) {
  const d = parseDate(s);
  if (!d) return null;
  const t = parseDate(todayStr());
  return Math.round((d - t) / 86400000);
}
function fmtDate(s) {
  const d = parseDate(s);
  return d ? d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }) : '—';
}
function fmtShort(s) {
  const d = parseDate(s);
  return d ? d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short' }) : '—';
}
function goalStats(g) {
  const saved = Number(g.saved_amount || 0);
  const target = Number(g.target_amount || 0);
  const remaining = Math.max(target - saved, 0);
  const pct = target > 0 ? Math.min(100, Math.round((saved / target) * 100)) : 0;
  const days = g.deadline ? daysUntil(g.deadline) : null;
  return { saved, target, remaining, pct, days };
}
function badgeFor(text, cls) { return h('span', { class: cls || 'badge' }, text); }

/* ---------------- toast / modal / confirm ---------------- */
function toast(msg, type = 'ok') {
  let root = document.getElementById('toast-root');
  if (!root) { root = h('div', { id: 'toast-root' }); document.body.appendChild(root); }
  const t = h('div', { class: 'toast ' + (type === 'err' ? 'err' : '') }, msg);
  root.appendChild(t);
  while (root.children.length > 3) root.firstElementChild.remove();
  setTimeout(() => { t.classList.add('hide'); setTimeout(() => t.remove(), 320); }, 3200);
}

function closeModal() {
  const r = document.getElementById('modal-root');
  if (r) r.remove();
}

function openModal(title, content, opts = {}) {
  closeModal();
  const root = h('div', { id: 'modal-root' });
  const backdrop = h('div', { class: 'modal-backdrop' });
  backdrop.addEventListener('mousedown', (e) => {
    if (e.target === backdrop) { if (opts.onClose) opts.onClose(); else closeModal(); }
  });
  const modal = h('div', {
    class: 'modal' + (opts.size === 'sm' ? ' modal-sm' : opts.size === 'lg' ? ' modal-lg' : ''),
    role: 'dialog', 'aria-modal': 'true',
  });
  const closeBtn = h('button', { class: 'icon-btn modal-close', type: 'button', title: 'Close', 'aria-label': 'Close' }, '✕');
  closeBtn.addEventListener('click', () => { if (opts.onClose) opts.onClose(); else closeModal(); });
  const head = h('div', { class: 'modal-head' }, h('h3', null, title), closeBtn);
  const body = h('div', { class: 'modal-body' }, content);
  modal.appendChild(head); modal.appendChild(body);
  backdrop.appendChild(modal); root.appendChild(backdrop);
  root._onClose = opts.onClose || closeModal;
  document.body.appendChild(root);
  const focusable = modal.querySelector('input:not([type=hidden]):not([type=checkbox]), select, textarea, button.btn-primary');
  if (focusable) setTimeout(() => { try { focusable.focus(); } catch (e) { /* ignore */ } }, 40);
  return { root, modal, body, closeBtn };
}

function confirmDialog(message, confirmLabel = 'Delete', danger = true) {
  return new Promise((resolve) => {
    const done = (val) => { closeModal(); resolve(val); };
    const content = h('div', null,
      h('p', { class: 'confirm-text' }, message),
      h('div', { class: 'form-actions' },
        h('button', { class: 'btn btn-ghost', type: 'button', onclick: () => done(false) }, 'Cancel'),
        h('button', { class: 'btn ' + (danger ? 'btn-danger' : 'btn-primary'), type: 'button', onclick: () => done(true) }, confirmLabel)
      )
    );
    openModal('Please confirm', content, { size: 'sm', onClose: () => done(false) });
  });
}

async function copyText(text) {
  try {
    if (navigator.clipboard && window.isSecureContext) { await navigator.clipboard.writeText(text); return true; }
  } catch (e) { /* fall through */ }
  try {
    const ta = document.createElement('textarea');
    ta.value = text; ta.setAttribute('readonly', '');
    ta.style.position = 'fixed'; ta.style.top = '-1000px';
    document.body.appendChild(ta); ta.select();
    const ok = document.execCommand('copy');
    ta.remove();
    return ok;
  } catch (e) { return false; }
}

/* ---------------- API client ---------------- */
async function api(path, opts = {}) {
  const method = opts.method || 'GET';
  const headers = {};
  if (opts.body !== undefined) headers['Content-Type'] = 'application/json';
  if (method !== 'GET' && state.csrf) headers['X-CSRF-Token'] = state.csrf;
  const res = await fetch(path, {
    method, headers, credentials: 'same-origin',
    body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
  });
  let data = null;
  try { data = await res.json(); } catch (e) { /* empty body */ }
  if (!res.ok) {
    const err = new Error((data && data.error) || ('Request failed (' + res.status + ')'));
    err.status = res.status;
    throw err;
  }
  return data;
}

function handleApiError(e) {
  if (e && e.status === 401) {
    state.profile = null;
    renderLogin('Your session ended. Please sign in again.');
    return;
  }
  toast((e && e.message) || 'Something went wrong', 'err');
}

async function loadData() {
  const [goals, income, leads, invoices, tasks] = await Promise.all([
    api('/api/goals'), api('/api/income'), api('/api/leads'), api('/api/invoices'), api('/api/tasks'),
  ]);
  state.goals = goals;
  state.income = income;
  state.leads = leads;
  state.invoices = invoices;
  state.tasks = tasks.done || [];
}

async function refresh(keepScroll = false) {
  const y = window.scrollY;
  try {
    await loadData();
  } catch (e) { handleApiError(e); return; }
  setView(state.view);
  if (keepScroll) window.scrollTo(0, y);
}

function showFormError(errBox, msg) {
  errBox.textContent = msg || '';
  errBox.classList.toggle('show', !!msg);
}

/* ---------------- Auth screens ---------------- */
function authCard(inner) {
  const app = document.getElementById('app');
  app.replaceChildren();
  app.appendChild(h('div', { class: 'auth-page' },
    h('div', { class: 'auth-card' },
      h('div', { class: 'brand-mark' }, '₹'),
      h('h1', { class: 'auth-title' }, 'EarnStudio'),
      h('p', { class: 'auth-tag' }, 'AI-assisted work · Real clients · Real income'),
      inner,
      h('div', { class: 'auth-foot' },
        h('span', null, '🔒 100% local — your data stays on this PC'),
        h('span', null, '🚫 No tracking · No ads · No cloud')
      )
    )
  ));
}

function renderSetup() {
  const err = h('div', { class: 'form-error' });
  const name = h('input', { class: 'input', type: 'text', maxlength: 60, placeholder: 'e.g., Shanmukha Anand', autocomplete: 'name', required: true });
  const pw = h('input', { class: 'input', type: 'password', maxlength: 128, placeholder: 'At least 8 characters', autocomplete: 'new-password', required: true });
  const pw2 = h('input', { class: 'input', type: 'password', maxlength: 128, placeholder: 'Type it again', autocomplete: 'new-password', required: true });
  const btn = h('button', { class: 'btn btn-primary btn-block', type: 'submit' }, 'Create my private account');
  const form = h('form', { class: 'auth-form' },
    field('Your name', name),
    field('Create a password', pw, 'Used only on this computer to open EarnStudio.'),
    field('Confirm password', pw2),
    err, btn
  );
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    showFormError(err, '');
    if (!name.value.trim()) return showFormError(err, 'Please enter your name.');
    if (pw.value.length < 8) return showFormError(err, 'Password must be at least 8 characters.');
    if (pw.value !== pw2.value) return showFormError(err, 'Passwords do not match.');
    btn.disabled = true; btn.textContent = 'Creating…';
    try {
      const data = await api('/api/setup', { method: 'POST', body: { name: name.value.trim(), password: pw.value } });
      state.profile = data.profile; state.csrf = data.csrf;
      await loadData();
      renderShell();
      toast('Account created. Welcome to EarnStudio!');
    } catch (ex) {
      showFormError(err, ex.message);
      btn.disabled = false; btn.textContent = 'Create my private account';
    }
  });
  authCard(h('div', null,
    h('h2', null, 'Set up your private workspace'),
    h('p', { class: 'auth-sub' }, 'One account, stored only on this computer. There is no cloud server.'),
    form
  ));
}

function renderLogin(message) {
  const err = h('div', { class: 'form-error' });
  if (message) showFormError(err, message);
  const pw = h('input', { class: 'input', type: 'password', maxlength: 128, placeholder: 'Your password', autocomplete: 'current-password', required: true });
  const btn = h('button', { class: 'btn btn-primary btn-block', type: 'submit' }, 'Sign in');
  const form = h('form', { class: 'auth-form' }, field('Password', pw), err, btn);
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    showFormError(err, '');
    if (!pw.value) return showFormError(err, 'Enter your password.');
    btn.disabled = true; btn.textContent = 'Signing in…';
    try {
      const data = await api('/api/login', { method: 'POST', body: { password: pw.value } });
      state.profile = data.profile; state.csrf = data.csrf;
      await loadData();
      renderShell();
      toast('Welcome back, ' + firstName(state.profile.name) + '!');
    } catch (ex) {
      showFormError(err, ex.message);
      btn.disabled = false; btn.textContent = 'Sign in';
      pw.select();
    }
  });
  authCard(h('div', null,
    h('h2', null, 'Welcome back'),
    h('p', { class: 'auth-sub' }, 'Enter your local password to open your workspace.'),
    form,
    h('p', { class: 'auth-note' }, 'Forgot password? There is no reset server. Deleting data/earnstudio.db resets the app and erases saved data.')
  ));
}

/* ---------------- Shell & navigation ---------------- */
function renderShell() {
  document.body.classList.remove('nav-open');
  const app = document.getElementById('app');
  app.replaceChildren();
  const nav = h('aside', { class: 'sidebar', id: 'sidebar' },
    h('div', { class: 'side-brand' },
      h('div', { class: 'brand-mark small' }, '₹'),
      h('div', null, h('div', { class: 'side-name' }, 'EarnStudio'), h('div', { class: 'side-sub' }, 'Earning toolkit'))
    ),
    h('nav', { class: 'nav' },
      NAV.map((item) => h('button', {
        class: 'nav-item', type: 'button', dataset: { view: item.id }, onclick: () => setView(item.id),
      }, h('span', { class: 'nav-ico' }, item.icon), h('span', null, item.label))),
      h('a', { class: 'nav-item', href: '/agents', style: 'text-decoration:none' },
        h('span', { class: 'nav-ico' }, '+'), h('span', null, 'Agents Hub')),
      h('a', { class: 'nav-item', href: '/workers', style: 'text-decoration:none' },
        h('span', { class: 'nav-ico' }, '🤖'), h('span', null, 'Agent Team')),
      h('a', { class: 'nav-item', href: '/books', style: 'text-decoration:none' },
        h('span', { class: 'nav-ico' }, 'B'), h('span', null, 'Book Studio')),
      h('a', { class: 'nav-item', href: '/chatbots', style: 'text-decoration:none' },
        h('span', { class: 'nav-ico' }, 'C'), h('span', null, 'Chatbots')),
      h('a', { class: 'nav-item', href: '/copilot/', style: 'text-decoration:none' },
        h('span', { class: 'nav-ico' }, '🧠'), h('span', null, 'AI Team + Money Lab')),
      h('a', { class: 'nav-item', href: '/store/', target: '_blank', rel: 'noopener', style: 'text-decoration:none' },
        h('span', { class: 'nav-ico' }, '🛍'), h('span', null, 'Store preview'))
    ),
    h('div', { class: 'side-foot' },
      h('div', { class: 'side-user' }, '👤 ' + (state.profile.name || 'You')),
      h('div', { class: 'side-note' }, 'Local & private')
    )
  );
  const overlay = h('div', { class: 'nav-overlay', onclick: () => document.body.classList.remove('nav-open') });
  const topbar = h('header', { class: 'topbar' },
    h('button', { class: 'icon-btn menu-btn', type: 'button', 'aria-label': 'Open menu', onclick: () => document.body.classList.toggle('nav-open') }, '☰'),
    h('div', { class: 'topbar-title', id: 'topbar-title' }, 'Dashboard'),
    h('div', { class: 'topbar-right' }, h('span', { class: 'pill pill-local' }, '🔒 Local only'))
  );
  const main = h('main', { class: 'main', id: 'main' });
  app.appendChild(h('div', { class: 'layout' }, nav, overlay, h('div', { class: 'content' }, topbar, main)));
  const initial = viewFromHash();
  setView(initial || 'dashboard');
}

/* Deep links: #income, #/income, #/Income/ ... -> view id, or null if unknown. */
function viewFromHash() {
  let raw = String(window.location.hash || '').replace(/^#/, '');
  try { raw = decodeURIComponent(raw); } catch (e) { /* keep raw text */ }
  raw = raw.replace(/^\/+|\/+$/g, '').toLowerCase();
  return NAV.some((n) => n.id === raw) ? raw : null;
}

window.addEventListener('hashchange', () => {
  if (!document.getElementById('main')) return;
  setView(viewFromHash() || 'dashboard');
});

function setView(view, fromHash) {
  const meta = NAV.find((n) => n.id === view) || NAV[0];
  state.view = meta.id;
  if (!fromHash && window.history && history.replaceState) {
    try { history.replaceState(null, '', '#' + meta.id); } catch (e) { /* hash stays as-is */ }
  }
  document.body.classList.remove('nav-open');
  document.querySelectorAll('.nav-item').forEach((b) => b.classList.toggle('active', b.dataset.view === meta.id));
  const titleEl = document.getElementById('topbar-title');
  if (titleEl) titleEl.textContent = meta.label;
  const main = document.getElementById('main');
  if (!main) return;
  main.replaceChildren();
  const renderers = {
    dashboard: renderDashboard, goals: renderGoals, income: renderIncome, clients: renderClients,
    invoices: renderInvoices, services: renderServices, toolkit: renderToolkit, plan: renderPlan,
    safety: renderSafety, settings: renderSettings,
  };
  (renderers[meta.id] || renderDashboard)(main, meta.id);
  window.scrollTo(0, 0);
}

function viewHead(title, subtitle, actions) {
  return h('div', { class: 'view-head' },
    h('div', null, h('h1', null, title), subtitle ? h('p', null, subtitle) : null),
    h('div', { class: 'view-actions' }, actions || [])
  );
}

function emptyState(emoji, title, text, action) {
  return h('div', { class: 'card empty' },
    h('div', { class: 'empty-emoji' }, emoji),
    h('h3', null, title),
    h('p', null, text),
    action || null
  );
}

/* ---------------- Goal card (shared) ---------------- */
function goalCard(g, opts = {}) {
  const s = goalStats(g);
  const cat = GOAL_CATS[g.category] || GOAL_CATS.other;
  const badges = [h('span', { class: 'badge badge-teal' }, cat.label)];
  if (s.days !== null) {
    if (s.remaining <= 0) badges.push(h('span', { class: 'badge badge-green' }, '✓ Reached'));
    else if (s.days < 0) badges.push(h('span', { class: 'badge badge-red' }, Math.abs(s.days) + ' days overdue'));
    else badges.push(h('span', { class: 'badge ' + (s.days <= 14 ? 'badge-amber' : 'badge-blue') }, s.days === 0 ? 'Due today' : plural(s.days, 'day') + ' left'));
  } else {
    badges.push(h('span', { class: 'badge' }, 'No deadline'));
  }

  const bar = h('div', { class: 'progress-bar' + (s.pct >= 100 ? ' over' : '') });
  bar.style.width = s.pct + '%';

  let daily = null;
  if (s.remaining <= 0) daily = 'Goal reached — well done! 🎉';
  else if (s.days !== null && s.days > 0) {
    const perDay = s.remaining / s.days;
    daily = h('span', null, 'Save ', h('b', null, money(Math.ceil(perDay))), ' per day · ', h('b', null, money(Math.ceil(perDay * 7))), ' per week to reach it on time.');
  } else if (s.days !== null && s.days <= 0) daily = 'Deadline passed — update the date or add income to get back on track.';
  else daily = 'Add a deadline to see how much to save each day.';

  const foot = h('div', { class: 'goal-foot' },
    h('span', { class: 'small muted' }, g.deadline ? '📅 ' + fmtDate(g.deadline) : 'No deadline set'),
    opts.actions ? h('div', { class: 'goal-actions' },
      h('button', { class: 'btn btn-ghost btn-sm', type: 'button', onclick: () => openGoalModal(g) }, 'Edit'),
      h('button', { class: 'btn btn-ghost btn-sm', type: 'button', onclick: () => deleteGoal(g) }, 'Delete')
    ) : null
  );

  return h('div', { class: 'card goal-card' },
    h('div', { class: 'goal-top' },
      h('div', { class: 'goal-emoji' }, cat.emoji),
      h('div', { class: 'goal-info' }, h('div', { class: 'goal-title' }, g.title), h('div', { class: 'goal-meta' }, badges))
    ),
    h('div', { class: 'goal-amounts' },
      h('span', { class: 'goal-saved' }, money(s.saved)),
      h('span', { class: 'goal-target' }, 'of ' + money(s.target))
    ),
    h('div', { class: 'progress' }, bar),
    h('div', { class: 'goal-stats' },
      h('span', null, 'Remaining: ', h('b', null, money(s.remaining))),
      h('span', null, s.pct + '% saved')
    ),
    h('div', { class: 'small muted' }, daily),
    g.note ? h('div', { class: 'small muted' }, '📝 ' + g.note) : null,
    foot
  );
}

/* ---------------- Dashboard ---------------- */
const ALL_TASKS = [];
PLAN.forEach((w) => w.days.forEach((d) => d.tasks.forEach((t) => ALL_TASKS.push({ id: t.id, text: t.text, week: w.title, weekTheme: w.theme, dayTitle: d.title }))));

function monthlySeries(received) {
  const arr = [];
  const now = new Date();
  for (let k = 5; k >= 0; k--) {
    const d = new Date(now.getFullYear(), now.getMonth() - k, 1);
    const key = d.getFullYear() + '-' + pad2(d.getMonth() + 1);
    arr.push({
      key,
      label: d.toLocaleDateString('en-IN', { month: 'short' }),
      total: sum(received.filter((i) => String(i.date || '').slice(0, 7) === key).map((i) => i.amount)),
    });
  }
  return arr;
}

function renderDashboard(root) {
  const received = state.income.filter((i) => i.status === 'received');
  const pending = state.income.filter((i) => i.status === 'pending');
  const totalReceived = sum(received.map((i) => i.amount));
  const totalPending = sum(pending.map((i) => i.amount));
  const thisMonth = todayStr().slice(0, 7);
  const monthReceived = sum(received.filter((i) => String(i.date || '').slice(0, 7) === thisMonth).map((i) => i.amount));
  const openLeads = state.leads.filter((l) => !['won', 'lost'].includes(l.stage));

  root.appendChild(viewHead('Hello, ' + firstName(state.profile.name) + ' 👋', 'Track real work, real clients and real money — all on this computer.',
    [
      h('button', { class: 'btn btn-primary', type: 'button', onclick: () => openIncomeModal() }, '＋ Log income'),
      h('button', { class: 'btn btn-ghost', type: 'button', onclick: () => openLeadModal() }, '＋ Add client'),
    ]
  ));

  root.appendChild(h('div', { class: 'truth-note' },
    h('span', { class: 'tn-ico' }, '💡'),
    h('div', null,
      h('b', null, 'No app or AI prompt can auto-deposit money. '),
      'EarnStudio gives you real services to sell, ready prompts, a 30-day plan and clean tracking. Money comes when a customer pays you for work you deliver. Ignore reels promising ₹4 lakh in 10 days — that is bait.'
    )
  ));

  root.appendChild(h('div', { class: 'grid-4' },
    h('div', { class: 'card stat-card' }, h('span', { class: 'stat-ico' }, '📅'), h('div', { class: 'stat-label' }, 'This month'), h('div', { class: 'stat-value' }, money(monthReceived)), h('div', { class: 'stat-sub' }, 'Received in ' + new Date().toLocaleDateString('en-IN', { month: 'long' }))),
    h('div', { class: 'card stat-card' }, h('span', { class: 'stat-ico' }, '💰'), h('div', { class: 'stat-label' }, 'Total received'), h('div', { class: 'stat-value' }, money(totalReceived)), h('div', { class: 'stat-sub' }, plural(received.length, 'payment'))),
    h('div', { class: 'card stat-card' }, h('span', { class: 'stat-ico' }, '⏳'), h('div', { class: 'stat-label' }, 'Pending payments'), h('div', { class: 'stat-value' }, money(totalPending)), h('div', { class: 'stat-sub' }, plural(pending.length, 'payment') + ' awaited')),
    h('div', { class: 'card stat-card' }, h('span', { class: 'stat-ico' }, '🤝'), h('div', { class: 'stat-label' }, 'Active clients'), h('div', { class: 'stat-value' }, String(openLeads.length)), h('div', { class: 'stat-sub' }, 'Open leads in pipeline'))
  ));

  const goalsHead = h('div', { class: 'section-head' },
    h('h2', null, 'Your goals'),
    h('button', { class: 'btn btn-link', type: 'button', onclick: () => setView('goals') }, 'Manage goals →')
  );
  root.appendChild(goalsHead);
  if (!state.goals.length) {
    root.appendChild(h('div', { class: 'card empty' },
      h('div', { class: 'empty-emoji' }, '🎯'),
      h('h3', null, 'What are you earning for?'),
      h('p', null, 'Add your goals — MCA fees, a laptop, a phone — and EarnStudio shows how much to save every day.'),
      h('div', { class: 'chip-row', style: null },
        GOAL_PRESETS.map((p) => h('button', { class: 'btn btn-ghost', type: 'button', onclick: () => openGoalModal(null, p) }, (GOAL_CATS[p.category] || {}).emoji + ' ' + p.title))
      )
    ));
  } else {
    root.appendChild(h('div', { class: 'goal-grid' }, state.goals.map((g) => goalCard(g))));
  }

  // Chart + next tasks
  const series = monthlySeries(received);
  const maxVal = Math.max(...series.map((s) => s.total), 1);
  const chartCard = h('div', { class: 'card card-pad' },
    h('div', { class: 'section-head', style: null }, h('h2', null, 'Income — last 6 months')),
    h('div', { class: 'chart' }, series.map((s) => {
      const bar = h('div', { class: 'chart-bar' + (s.total <= 0 ? ' zero' : ''), title: s.label + ': ' + money(s.total) });
      bar.style.height = s.total > 0 ? Math.max(6, Math.round((s.total / maxVal) * 100)) + '%' : '4px';
      return h('div', { class: 'chart-col' },
        h('div', { class: 'chart-value' }, s.total > 0 ? money(s.total) : ''),
        h('div', { class: 'chart-bar-wrap' }, bar),
        h('div', { class: 'chart-label' }, s.label)
      );
    })),
    totalReceived <= 0 ? h('p', { class: 'small muted', style: null }, 'Log your first payment in Income to see it grow here.') : null
  );

  const nextTasks = ALL_TASKS.filter((t) => !state.tasks.includes(t.id)).slice(0, 3);
  const tasksCard = h('div', { class: 'card card-pad' },
    h('div', { class: 'section-head' }, h('h2', null, 'Next 3 moves'), h('button', { class: 'btn btn-link', type: 'button', onclick: () => setView('plan') }, 'Full plan →')),
    nextTasks.length === 0
      ? h('p', { class: 'small muted' }, '🎉 All launch-plan tasks are done! Review your goals and raise your prices.')
      : h('div', { class: 'next-tasks' }, nextTasks.map((t) => {
        const cb = h('input', { type: 'checkbox' });
        cb.addEventListener('change', async () => {
          if (await toggleTask(t.id, cb.checked)) refresh(true);
          else cb.checked = !cb.checked;
        });
        return h('label', { class: 'next-task' }, cb,
          h('div', null, h('div', null, t.text), h('div', { class: 'mini-sub' }, t.week + ' · ' + t.dayTitle))
        );
      }))
  );
  root.appendChild(h('div', { class: 'section-head' }, h('h2', null, 'Momentum')));
  root.appendChild(h('div', { class: 'dash-grid' }, chartCard, tasksCard));

  // Recent income
  root.appendChild(h('div', { class: 'section-head' }, h('h2', null, 'Recent income'), h('button', { class: 'btn btn-link', type: 'button', onclick: () => setView('income') }, 'All income →')));
  const recent = state.income.slice(0, 6);
  if (!recent.length) {
    root.appendChild(emptyState('💰', 'No income logged yet', 'When your first client pays you, log it here and assign it to a goal.'));
  } else {
    root.appendChild(h('div', { class: 'card card-pad' }, h('div', { class: 'mini-list' }, recent.map((i) => h('div', { class: 'mini-row' },
      h('div', { class: 'mini-ico' }, i.status === 'received' ? '✅' : '⏳'),
      h('div', { class: 'mini-main' },
        h('div', { class: 'mini-title' }, (i.source || 'Income') + (i.client ? ' · ' + i.client : '')),
        h('div', { class: 'mini-sub' }, fmtDate(i.date) + ' · ' + (i.method || 'UPI') + (i.goal_title ? ' · → ' + i.goal_title : ''))
      ),
      h('div', null, h('div', { class: 'amount' + (i.status === 'pending' ? ' amount-pending' : '') }, money(i.amount)),
        h('div', { class: 'mini-sub', style: null }, i.status === 'pending' ? 'Pending' : 'Received'))
    )))));
  }
}
