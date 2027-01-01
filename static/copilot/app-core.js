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
  { id: 'aiteam', label: 'AI Team', icon: '👥' },
  { id: 'moneylab', label: 'Money Lab', icon: '💹' },
  { id: 'monitor', label: 'Monitor', icon: '📊' },
  { id: 'jobs', label: 'Jobs', icon: '💼' },
  { id: 'store', label: 'Store', icon: '🛒' },
  { id: 'agents', label: 'All Agents', icon: '🤖' },
  { id: 'dropshipping', label: 'Drop Shipping', icon: '📦' },
  { id: 'bookstudio', label: 'Book Studio / KDP', icon: '📚' },
  { id: 'chatbots', label: 'Chatbots', icon: '💬' },
  { id: 'assistants-dev', label: 'Assistants Dev', icon: '🧠' },
  { id: 'brave', label: 'Brave Browser', icon: '🦁' },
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
  // Callers may pass either a ready JSON string or a plain object.
  const reqBody = opts.body === undefined ? undefined
    : (typeof opts.body === 'string' ? opts.body : JSON.stringify(opts.body));
  const res = await fetch(path, {
    method, headers, credentials: 'same-origin',
    body: reqBody,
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
    h('nav', { class: 'nav' }, NAV.map((item) => h('button', {
      class: 'nav-item', type: 'button', dataset: { view: item.id }, onclick: () => setView(item.id),
    }, h('span', { class: 'nav-ico' }, item.icon), h('span', null, item.label)))),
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
  setView('dashboard');
}

function setView(view) {
  const dynamicAgentId = String(view).startsWith('agent:') ? String(view).slice(6) : null;
  const cachedAgent = dynamicAgentId ? findAgentInCatalog(dynamicAgentId) : null;
  const meta = dynamicAgentId
    ? { id: String(view), label: (cachedAgent && cachedAgent.name) || 'Agent', icon: (cachedAgent && cachedAgent.emoji) || '🤖' }
    : (NAV.find((n) => n.id === view) || NAV[0]);
  state.view = meta.id;
  document.body.classList.remove('nav-open');
  document.querySelectorAll('.nav-item').forEach((b) => b.classList.toggle('active', b.dataset.view === meta.id));
  const titleEl = document.getElementById('topbar-title');
  if (titleEl) titleEl.textContent = meta.label;
  const main = document.getElementById('main');
  if (!main) return;
  main.replaceChildren();
  if (dynamicAgentId) {
    renderAgentChat(main, dynamicAgentId);
    window.scrollTo(0, 0);
    return;
  }
  const renderers = {
    dashboard: renderDashboard, goals: renderGoals, income: renderIncome, clients: renderClients,
    invoices: renderInvoices, services: renderServices, toolkit: renderToolkit, plan: renderPlan,
    safety: renderSafety, settings: renderSettings,
    aiteam: renderAITeam, moneylab: renderMoneyLab, monitor: renderMonitor, jobs: renderJobs,
    store: renderStore,
    agents: renderSpecializedAgents, dropshipping: renderDropShipping, bookstudio: renderBookStudio,
    chatbots: renderChatbots, 'assistants-dev': renderAssistantsDev, brave: renderBrave,
    jarvis: renderJarvis, friday: renderFriday, clara: renderClara,
  };
  (renderers[meta.id] || renderDashboard)(main, meta.id);
  window.scrollTo(0, 0);
}

/* Shared agent catalog cache (filled by All Agents / any agent chat view). */
let agentCatalog = null;

function findAgentInCatalog(agentId) {
  return (agentCatalog || []).find((a) => a.id === agentId) || null;
}

async function ensureAgentCatalog() {
  if (agentCatalog && agentCatalog.length) return agentCatalog;
  const data = await api('/api/specialized-agents');
  agentCatalog = (data && Array.isArray(data.agents)) ? data.agents : [];
  return agentCatalog;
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

/* ======================================================================
   AI TEAM — Job Copilot agents folded into EarnStudio
   ====================================================================== */
function renderAITeam(root) {
  root.appendChild(viewHead('AI Team', 'Six advisory agents: Control, Career, Commerce, Engineer, Developer, Monitor. Advisory only — nothing is submitted, sent, or spent.', [
    h('button', { class: 'btn btn-primary', type: 'button', onclick: () => { atNewChat(); } }, '＋ New chat')
  ]));

  const container = h('div', { class: 'at-layout' });
  root.appendChild(container);

  // Left panel: assistant roster + conversations
  const left = h('div', { class: 'at-panel' });
  container.appendChild(left);

  left.appendChild(h('h3', null, 'Assistants'));
  const rosterBox = h('div', { class: 'at-roster' });
  left.appendChild(rosterBox);

  left.appendChild(h('div', { class: 'at-divider' }));
  left.appendChild(h('h3', null, 'Conversations'));
  const convBox = h('div', { class: 'at-conv-list' });
  left.appendChild(convBox);

  // Right panel: chat
  const right = h('div', { class: 'at-panel at-chat' });
  container.appendChild(right);

  const chatHead = h('div', { class: 'at-chat-head' },
    h('h3', { id: 'at-agent-name' }, 'Control Agent'),
    h('div', { id: 'at-agent-role', class: 'at-muted' }, 'Team lead and supervisor'),
    h('span', { id: 'at-source-pill', class: 'at-pill' }, 'ready')
  );
  right.appendChild(chatHead);

  const messagesBox = h('div', { class: 'at-messages', id: 'at-messages' });
  right.appendChild(messagesBox);

  const quickBox = h('div', { class: 'at-quick' });
  right.appendChild(quickBox);

  const compose = h('div', { class: 'at-compose' });
  const input = h('textarea', { id: 'at-input', placeholder: 'Ask an assistant…', rows: 2 });
  const sendBtn = h('button', { class: 'btn btn-primary', type: 'button', id: 'at-send' }, 'Send');
  compose.appendChild(input);
  compose.appendChild(sendBtn);
  right.appendChild(compose);

  // State
  atState = { assistant: 'control', conversationId: null, messages: [], assistants: [] };

  loadATAssistants().then(() => {
    renderATRoster(rosterBox);
    selectATAgent('control');
    loadATConversations(convBox);
  });

  sendBtn.addEventListener('click', () => sendATMessage(input, messagesBox, quickBox));
  input.addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendATMessage(input, messagesBox, quickBox); } });
}

let atState = null;

async function loadATAssistants() {
  try {
    const data = await api('/api/assistants');
    // The AI Team tab keeps the six original advisory agents; the other
    // (specialized + income) agents live in the All Agents tab.
    atState.assistants = (data.assistants || []).filter((a) => ORIGINAL_TEAM_IDS.includes(a.id));
    if (!atState.assistants.some((a) => a.id === atState.assistant)) {
      atState.assistant = ORIGINAL_TEAM_IDS.includes(data.default_agent) ? data.default_agent : (atState.assistants[0] || { id: 'control' }).id;
    }
  } catch (e) {
    atState.assistants = [];
  }
}

function renderATRoster(box) {
  box.innerHTML = '';
  const colors = { control: '#c6a8ff', career: '#55c2ff', commerce: '#6ee7a8', engineer: '#f59e0b', developer: '#f472b6', monitor: '#5eead4' };
  atState.assistants.forEach((a) => {
    const btn = h('button', {
      class: 'at-roster-btn' + (a.id === atState.assistant ? ' on' : ''),
      type: 'button',
      onclick: () => { selectATAgent(a.id); },
    }, h('span', { class: 'at-dot', style: { background: colors[a.id] || '#55c2ff' } }),
      h('div', null,
        h('b', null, a.name),
        h('div', { class: 'at-muted' }, a.tagline || a.role)
      ));
    box.appendChild(btn);
  });
}

function selectATAgent(agent) {
  atState.assistant = agent;
  atState.conversationId = null;
  atState.messages = [];
  document.getElementById('at-agent-name').textContent = atState.assistants.find((a) => a.id === agent).name || agent;
  document.getElementById('at-agent-role').textContent = atState.assistants.find((a) => a.id === agent).role || '';
  document.getElementById('at-source-pill').textContent = 'new chat';
  document.getElementById('at-input').placeholder = 'Ask ' + agent + '…';
  renderATMessages();
  renderATQuick();
  loadATConversations(document.querySelector('.at-conv-list'));
}

async function loadATConversations(box) {
  if (!box) return;
  try {
    const data = await api('/api/chat?agent=' + encodeURIComponent(atState.assistant));
    const convs = data.conversations || [];
    box.innerHTML = '';
    if (!convs.length) {
      box.appendChild(h('div', { class: 'at-empty' }, 'No saved conversations.'));
      return;
    }
    convs.forEach((c) => {
      const item = h('div', { class: 'at-conv-item' + (c.id === atState.conversationId ? ' on' : ''),
        onclick: () => openATConversation(c.id) },
        h('span', null, c.title || ('Chat #' + c.id)),
        h('button', { class: 'at-conv-del', type: 'button', title: 'Delete', onclick: (e) => { e.stopPropagation(); deleteATConversation(c.id); } }, '×')
      );
      box.appendChild(item);
    });
  } catch (e) { box.innerHTML = '<div class="at-empty">' + e.message + '</div>'; }
}

async function openATConversation(id) {
  try {
    const data = await api('/api/chat?id=' + id);
    const c = data.conversation;
    if (!c) return;
    atState.assistant = c.agent;
    atState.conversationId = c.id;
    atState.messages = c.messages || [];
    renderATRoster(document.querySelector('.at-roster'));
    document.getElementById('at-agent-name').textContent = atState.assistants.find((a) => a.id === c.agent).name || c.agent;
    document.getElementById('at-agent-role').textContent = atState.assistants.find((a) => a.id === c.agent).role || '';
    document.getElementById('at-source-pill').textContent = 'chat #' + c.id;
    renderATMessages();
    renderATQuick();
    loadATConversations(document.querySelector('.at-conv-list'));
  } catch (e) { toast('History error: ' + e.message, 'err'); }
}

async function deleteATConversation(id) {
  if (!window.confirm('Delete this conversation?')) return;
  try {
    await api('/api/chat/delete', { method: 'POST', body: JSON.stringify({ id }) });
    if (atState.conversationId === id) { atState.conversationId = null; atState.messages = []; renderATMessages(); }
    loadATConversations(document.querySelector('.at-conv-list'));
  } catch (e) { toast('Delete error: ' + e.message, 'err'); }
}

function renderATMessages() {
  const box = document.getElementById('at-messages');
  if (!box) return;
  box.innerHTML = '';
  if (!atState.messages.length) {
    box.appendChild(h('div', { class: 'at-empty' }, 'No messages yet. Use a quick prompt or type below.'));
    return;
  }
  atState.messages.forEach((msg) => {
    box.appendChild(h('div', { class: 'at-bubble ' + (msg.role === 'user' ? 'at-user' : 'at-assistant') },
      h('span', null, msg.content),
      msg.source || msg.error ? h('div', { class: 'at-meta' }, (msg.source || '') + (msg.error ? ' · fallback: ' + String(msg.error).slice(0, 120) : '')) : null
    ));
  });
  box.scrollTop = box.scrollHeight;
}

function renderATQuick() {
  const box = document.querySelector('.at-quick');
  box.innerHTML = '';
  const meta = atState.assistants.find((a) => a.id === atState.assistant);
  (meta.quick_prompts || []).forEach((p) => {
    box.appendChild(h('button', { class: 'at-chip', type: 'button', onclick: () => { document.getElementById('at-input').value = p; sendATMessage(document.getElementById('at-input'), document.getElementById('at-messages'), box); } }, p));
  });
}

async function sendATMessage(inputEl, messagesBox, quickBox) {
  const message = inputEl.value.trim();
  if (!message) return;
  inputEl.value = '';
  atState.messages.push({ role: 'user', content: message });
  renderATMessages();

  const pending = h('div', { class: 'at-bubble at-assistant at-pending' }, h('span', null, 'Thinking locally…'));
  messagesBox.appendChild(pending);
  messagesBox.scrollTop = messagesBox.scrollHeight;

  try {
    const data = await api('/api/chat', {
      method: 'POST',
      body: JSON.stringify({ agent: atState.assistant, message, conversation_id: atState.conversationId })
    });
    if (state.view !== 'aiteam') return; // user left the AI Team tab while waiting
    if (pending.parentNode) pending.remove();
    atState.conversationId = data.conversation_id || null;
    atState.messages.push({ role: 'assistant', content: data.reply || '', source: data.source || '', error: data.error || '' });
    renderATMessages();
    const pill = document.getElementById('at-source-pill');
    if (pill) pill.textContent = data.source || 'done';
    loadATConversations(document.querySelector('.at-conv-list'));
  } catch (e) {
    if (state.view !== 'aiteam') return;
    if (pending.parentNode) pending.remove();
    atState.messages.push({ role: 'assistant', content: 'Request failed: ' + e.message, source: 'error', error: '' });
    renderATMessages();
  }
}

function atNewChat() {
  atState.conversationId = null;
  atState.messages = [];
  renderATMessages();
  document.getElementById('at-source-pill').textContent = 'new chat';
  document.getElementById('at-input').focus();
}

/* ======================================================================
   MONEY LAB — Job Copilot calculators folded into EarnStudio
   ====================================================================== */
function renderMoneyLab(root) {
  root.appendChild(viewHead('Money Lab', 'Check hype, unit economics and sales targets before spending. Calculators only — not income promises.', []));
  const grid = h('div', { class: 'ml-grid' });
  root.appendChild(grid);

  // Claim evaluator
  grid.appendChild(h('div', { class: 'ml-card' },
    h('h3', null, '🔍 Evaluate a claim'),
    h('p', { class: 'ml-muted' }, 'Paste a get-rich-quick claim, reel text, or offer.'),
    h('textarea', { id: 'ml-claim', rows: 3, placeholder: 'Example: make $4,800 in 10 days with no ads, no clients…' }),
    h('button', { class: 'btn btn-primary', type: 'button', id: 'ml-eval', style: { marginTop: '10px' } }, 'Evaluate claim'),
    h('pre', { id: 'ml-claim-out', class: 'ml-out' })
  ));

  // Unit economics
  grid.appendChild(h('div', { class: 'ml-card' },
    h('h3', null, '📊 Unit economics'),
    h('p', { class: 'ml-muted' }, 'Price, cost, fees, refunds → net profit per unit.'),
    h('div', { class: 'ml-row' },
      h('input', { id: 'ml-price', type: 'number', placeholder: 'Price', value: '1000' }),
      h('input', { id: 'ml-cost', type: 'number', placeholder: 'Product cost', value: '300' }),
      h('input', { id: 'ml-ads', type: 'number', placeholder: 'Ad cost / unit', value: '100' })
    ),
    h('div', { class: 'ml-row' },
      h('input', { id: 'ml-platform', type: 'number', placeholder: 'Platform fee %', value: '5' }),
      h('input', { id: 'ml-refund', type: 'number', placeholder: 'Refund %', value: '3' }),
      h('input', { id: 'ml-units', type: 'number', placeholder: 'Units', value: '100' })
    ),
    h('button', { class: 'btn btn-primary', type: 'button', id: 'ml-calc-unit', style: { marginTop: '10px' } }, 'Calculate margin'),
    h('pre', { id: 'ml-unit-out', class: 'ml-out' })
  ));

  // Goal plan
  grid.appendChild(h('div', { class: 'ml-card' },
    h('h3', null, '🎯 Sales needed for a goal'),
    h('p', { class: 'ml-muted' }, 'Turn a target amount into required sales.'),
    h('div', { class: 'ml-row' },
      h('input', { id: 'ml-target', type: 'number', placeholder: 'Target (₹)', value: '500000' }),
      h('input', { id: 'ml-days', type: 'number', placeholder: 'Days', value: '180' }),
      h('input', { id: 'ml-price2', type: 'number', placeholder: 'Avg price', value: '8000' })
    ),
    h('div', { class: 'ml-row' },
      h('input', { id: 'ml-margin', type: 'number', placeholder: 'Margin %', value: '70' }),
      h('input', { id: 'ml-currency', type: 'text', placeholder: 'Currency', value: 'INR' }),
      h('button', { class: 'btn btn-primary', type: 'button', id: 'ml-calc-goal', style: { marginTop: '10px', gridColumn: 'span 3' } }, 'Calculate sales needed')
    ),
    h('pre', { id: 'ml-goal-out', class: 'ml-out' })
  ));

  // Six-month plan
  grid.appendChild(h('div', { class: 'ml-card' },
    h('h3', null, '📅 Six-month agent plan'),
    h('p', { class: 'ml-muted' }, 'Bounded 6-month earning plan with agent roles and stop rules.'),
    h('button', { class: 'btn btn-primary', type: 'button', id: 'ml-calc-six', style: { marginTop: '10px' } }, 'Generate 6-month plan'),
    h('pre', { id: 'ml-six-out', class: 'ml-out' })
  ));

  // Offer builder
  grid.appendChild(h('div', { class: 'ml-card' },
    h('h3', null, '💼 Service offer builder'),
    h('p', { class: 'ml-muted' }, 'Build a service offer and outreach plan.'),
    h('div', { class: 'ml-row' },
      h('input', { id: 'ml-service', type: 'text', placeholder: 'Service', value: 'invoice extraction agent' }),
      h('input', { id: 'ml-customer', type: 'text', placeholder: 'Customer', value: 'local clinic' })
    ),
    h('div', { class: 'ml-row' },
      h('input', { id: 'ml-offer-price', type: 'number', placeholder: 'Price', value: '15000' }),
      h('input', { id: 'ml-offer-hours', type: 'number', placeholder: 'Delivery hours', value: '6' }),
      h('input', { id: 'ml-offer-currency', type: 'text', placeholder: 'Currency', value: 'INR' })
    ),
    h('input', { id: 'ml-offer-skills', type: 'text', placeholder: 'Skills (comma-separated)', value: 'Python, SQL, Excel' }),
    h('button', { class: 'btn btn-primary', type: 'button', id: 'ml-calc-offer', style: { marginTop: '10px' } }, 'Build offer and outreach plan'),
    h('pre', { id: 'ml-offer-out', class: 'ml-out' })
  ));

  // Wire up handlers
  document.getElementById('ml-eval').addEventListener('click', async () => {
    const text = document.getElementById('ml-claim').value.trim();
    if (!text) return;
    try {
      const data = await api('/api/money/claim', { method: 'POST', body: JSON.stringify({ text }) });
      document.getElementById('ml-claim-out').textContent = `RISK: ${data.risk_score}/100\n${data.verdict}\n\n${(data.flags || []).map((f) => `[${f.severity}] ${f.label}: ${f.why}`).join('\n')}\n\n${data.disclaimer || ''}`;
    } catch (e) { document.getElementById('ml-claim-out').textContent = 'Error: ' + e.message; }
  });
  document.getElementById('ml-calc-unit').addEventListener('click', async () => {
    try {
      const data = await api('/api/money/unit', { method: 'POST', body: JSON.stringify({
        price: Number(document.getElementById('ml-price').value),
        product_cost: Number(document.getElementById('ml-cost').value),
        ad_cost: Number(document.getElementById('ml-ads').value),
        platform_fee_pct: Number(document.getElementById('ml-platform').value),
        refund_rate_pct: Number(document.getElementById('ml-refund').value),
        units: Number(document.getElementById('ml-units').value),
      }) });
      document.getElementById('ml-unit-out').textContent = JSON.stringify(data, null, 2);
    } catch (e) { document.getElementById('ml-unit-out').textContent = 'Error: ' + e.message; }
  });
  document.getElementById('ml-calc-goal').addEventListener('click', async () => {
    try {
      const data = await api('/api/money/goal', { method: 'POST', body: JSON.stringify({
        target: Number(document.getElementById('ml-target').value),
        days: Number(document.getElementById('ml-days').value),
        average_price: Number(document.getElementById('ml-price2').value),
        margin_pct: Number(document.getElementById('ml-margin').value),
        currency: document.getElementById('ml-currency').value || 'INR',
      }) });
      document.getElementById('ml-goal-out').textContent = JSON.stringify(data, null, 2);
    } catch (e) { document.getElementById('ml-goal-out').textContent = 'Error: ' + e.message; }
  });
  document.getElementById('ml-calc-six').addEventListener('click', async () => {
    try {
      const data = await api('/api/money/sixmonth', { method: 'POST', body: JSON.stringify({
        target: Number(document.getElementById('ml-target').value),
        months: 6,
        average_price: Number(document.getElementById('ml-price2').value),
        margin_pct: Number(document.getElementById('ml-margin').value),
        currency: document.getElementById('ml-currency').value || 'INR',
      }) });
      document.getElementById('ml-six-out').textContent = JSON.stringify(data, null, 2);
    } catch (e) { document.getElementById('ml-six-out').textContent = 'Error: ' + e.message; }
  });
  document.getElementById('ml-calc-offer').addEventListener('click', async () => {
    try {
      const data = await api('/api/money/offer', { method: 'POST', body: JSON.stringify({
        service: document.getElementById('ml-service').value,
        customer: document.getElementById('ml-customer').value,
        price: Number(document.getElementById('ml-offer-price').value),
        hours: Number(document.getElementById('ml-offer-hours').value),
        currency: document.getElementById('ml-offer-currency').value || 'INR',
        skills: document.getElementById('ml-offer-skills').value.split(',').map((s) => s.trim()).filter(Boolean),
      }) });
      document.getElementById('ml-offer-out').textContent = JSON.stringify(data, null, 2);
    } catch (e) { document.getElementById('ml-offer-out').textContent = 'Error: ' + e.message; }
  });
}

/* ======================================================================
   MONITOR — Job Copilot read-only watcher folded into EarnStudio
   ====================================================================== */
function renderMonitor(root) {
  root.appendChild(viewHead('Monitor', 'Read-only watcher: worker health, Ollama models, profile issues, and lead follow-ups.', []));
  const box = h('div', { class: 'ml-card', id: 'mon-box' });
  root.appendChild(box);
  box.innerHTML = '<div class="at-empty">Checking…</div>';

  const modelBox = h('div', { class: 'ml-card', id: 'mon-models' });
  root.appendChild(h('h3', { class: 'agents-section-title' }, 'Local model (Ollama)'));
  root.appendChild(h('p', { class: 'ml-muted' }, 'Pick which installed local model the advisory agents use. It is free and local; when Ollama is offline or slow, agents fall back to their built-in checklists.'));
  root.appendChild(modelBox);

  async function refresh() {
    try {
      const s = await api('/api/monitor');
      const att = s.status === 'attention' || (s.alerts || []).length > 0;
      const bits = [];
      bits.push(h('div', null, h('span', { class: 'at-pill' + (att ? ' at-bad' : ' at-ok') }, att ? 'needs attention' : 'all clear')));
      (s.alerts || []).forEach((a) => bits.push(h('div', { class: 'ml-alert' }, '! ' + a)));
      (s.next_actions || []).forEach((a) => bits.push(h('div', { class: 'ml-next' }, '→ ' + a)));
      bits.push(h('div', { class: 'ml-muted' }, `Pipeline: ${(s.pipeline || {}).total || 0} leads · ${(s.pipeline || {}).follow_ups_due || 0} due · ${(s.pipeline || {}).overdue || 0} overdue`));
      const wk = s.worker || {};
      const ol = s.ollama || {};
      const models = Array.isArray(ol.models) ? ol.models : [];
      bits.push(h('div', { class: 'ml-muted' }, `Worker: ${wk.running ? 'running' : 'stopped'} · Ollama: ${ol.available ? 'online' : 'offline'} · model: ${ol.model || '(none)'}${ol.available ? (ol.model_installed ? ' (installed)' : ' (not installed)') : ''}`));
      if (models.length) bits.push(h('div', { class: 'ml-muted' }, `Models on this machine: ${models.join(', ')}.`));
      box.innerHTML = '';
      bits.forEach((b) => box.appendChild(b));

      modelBox.replaceChildren();
      if (!ol.available) {
        modelBox.appendChild(h('div', { class: 'at-empty' }, 'Ollama is offline. Start it on this PC (for example `ollama serve`), then press Check now.'));
      } else if (!models.length) {
        modelBox.appendChild(h('div', { class: 'at-empty' }, 'Ollama is online but has no models installed. Pull a small one (for example `ollama pull qwen2.5:3b`), then press Check now.'));
      } else {
        models.forEach((name) => {
          const active = name === ol.model;
          modelBox.appendChild(h('div', { class: 'task-row' },
            h('b', null, name),
            h('span', { class: 'at-pill' + (active ? ' at-ok' : '') }, active ? 'in use' : 'installed'),
            h('span', { class: 'task-text' }, ''),
            active ? h('span', { class: 'ml-muted' }, 'active model') : h('button', { class: 'btn btn-ghost', type: 'button', onclick: async (ev) => {
              const b = ev.currentTarget;
              b.disabled = true;
              try {
                await api('/api/models/use', { method: 'POST', body: { model: name } });
                toast('Local model set to ' + name);
                await refresh();
              } catch (e) {
                handleApiError(e);
                b.disabled = false;
              }
            } }, 'Use this model')
          ));
        });
      }
    } catch (e) { box.innerHTML = '<div class="at-empty">Error: ' + (e && e.message ? e.message : 'unknown') + '</div>'; }
  }
  refresh();
  const btn = h('button', { class: 'btn btn-ghost', type: 'button', onclick: refresh }, 'Check now');
  root.appendChild(btn);
}

/* ======================================================================
   JOBS — Job Copilot job tracking folded into EarnStudio
   ====================================================================== */
function renderJobs(root) {
  root.appendChild(viewHead('Jobs', 'Track jobs you want to apply for. Applications are prepared by you — never auto-submitted.', []));
  const addCard = h('div', { class: 'ml-card' },
    h('h3', null, 'Add a job'),
    h('div', { class: 'ml-row' },
      h('input', { id: 'jb-title', type: 'text', placeholder: 'Role title' }),
      h('input', { id: 'jb-company', type: 'text', placeholder: 'Company' })
    ),
    h('div', { class: 'ml-row' },
      h('input', { id: 'jb-location', type: 'text', placeholder: 'Location' }),
      h('input', { id: 'jb-url', type: 'text', placeholder: 'URL' })
    ),
    h('textarea', { id: 'jb-desc', rows: 3, placeholder: 'Job description' }),
    h('button', { class: 'btn btn-primary', type: 'button', id: 'jb-add', style: { marginTop: '10px' } }, 'Add and score job'),
    h('pre', { id: 'jb-out', class: 'ml-out' })
  );
  root.appendChild(addCard);

  const listBox = h('div', { class: 'ml-card', id: 'jb-list' });
  root.appendChild(listBox);

  async function refresh() {
    try {
      const data = await api('/api/jobs');
      const jobs = data.jobs || [];
      listBox.innerHTML = '';
      if (!jobs.length) {
        listBox.appendChild(h('div', { class: 'at-empty' }, 'No jobs yet.'));
        return;
      }
      const table = h('table', { class: 'at-data' },
        h('thead', null, h('tr', null,
          h('th', null, '#'), h('th', null, 'Role'), h('th', null, 'Company'), h('th', null, 'Score'), h('th', null, 'Status')
        )),
        h('tbody', null, jobs.map((j) => h('tr', null,
          h('td', null, j.id),
          h('td', null, j.title),
          h('td', null, j.company),
          h('td', null, j.score ?? '–'),
          h('td', null, j.recommendation || 'unscored')
        )))
      );
      listBox.appendChild(table);
    } catch (e) { listBox.innerHTML = '<div class="at-empty">Error: ' + e.message + '</div>'; }
  }
  refresh();

  document.getElementById('jb-add').addEventListener('click', async () => {
    const title = document.getElementById('jb-title').value.trim();
    const desc = document.getElementById('jb-desc').value.trim();
    if (!title || !desc) return;
    try {
      const data = await api('/api/jobs', {
        method: 'POST',
        body: JSON.stringify({
          title, company: document.getElementById('jb-company').value,
          location: document.getElementById('jb-location').value,
          url: document.getElementById('jb-url').value,
          description: desc,
        })
      });
      document.getElementById('jb-out').textContent = `Job #${data.job_id} added.\n${JSON.stringify(data.analysis, null, 2)}`;
      ['jb-title', 'jb-company', 'jb-location', 'jb-url', 'jb-desc'].forEach((id) => document.getElementById(id).value = '');
      refresh();
    } catch (e) { document.getElementById('jb-out').textContent = 'Error: ' + e.message; }
  });
}

/* ======================================================================
   STORE — OMEGA AI Store preview (read-only)
   ====================================================================== */
function renderStore(root) {
  root.appendChild(viewHead('OMEGA AI Store', 'Read-only preview of generated storefront. No payment is taken here.', [
    h('a', { class: 'btn btn-primary', href: '/store/', target: '_blank', rel: 'noopener' }, 'OPEN STORE IN NEW TAB ⤍')
  ]));
  root.appendChild(h('p', { class: 'ml-muted' }, 'Only the generated site/ files are served. Paid zips and product sources are never published.'));
}

/* ======================================================================
   SPECIALIZED AGENTS CATALOG — All agents in one place
   ====================================================================== */
function renderSpecializedAgents(root) {
  root.appendChild(viewHead('All Agents', 'Every agent in one place. Each one is advisory only — nothing is uploaded, published, deployed, spent or submitted automatically. Human approval stays.', [
    h('button', { class: 'btn btn-primary', type: 'button', onclick: () => setView('dropshipping') }, 'Drop Shipping 📦'),
    h('button', { class: 'btn btn-ghost', type: 'button', onclick: () => setView('bookstudio') }, 'Book Studio / KDP 📚'),
    h('button', { class: 'btn btn-ghost', type: 'button', onclick: () => setView('chatbots') }, 'Chatbots 💬'),
    h('button', { class: 'btn btn-ghost', type: 'button', onclick: () => setView('assistants-dev') }, 'Assistants Dev 🧠'),
    h('button', { class: 'btn btn-ghost', type: 'button', onclick: () => setView('brave') }, 'Brave Browser 🦁'),
  ]));

  const status = h('p', { class: 'ml-muted', id: 'agents-status' }, 'Loading agents from the local server…');
  root.appendChild(status);

  root.appendChild(h('h3', { class: 'agents-section-title' }, 'Core specialized agents'));
  const grid = h('div', { class: 'agent-grid', id: 'agents-grid' });
  root.appendChild(grid);

  root.appendChild(h('h3', { class: 'agents-section-title', id: 'income-agents-title' }, '25 passive-income agents'));
  const incomeNote = h('p', { class: 'ml-muted' }, 'One agent for each idea in the 25 Passive Income list: templates, planners, KDP books, media packs, courses and more. Each one plans and drafts; you publish manually in Brave.');
  const incomeGrid = h('div', { class: 'agent-grid', id: 'income-agents-grid' });
  root.appendChild(incomeNote);
  root.appendChild(incomeGrid);

  const emojiFor = { dropshipping: '📦', bookstudio: '📚', chatbots: '💬', assistants: '🧠', jarvis: '🦾', friday: '📊', clara: '🌸' };
  const navFor = { dropshipping: 'dropshipping', bookstudio: 'bookstudio', chatbots: 'chatbots', assistants: 'assistants-dev', jarvis: 'jarvis', friday: 'friday', clara: 'clara' };
  const fallbackAgents = [
    { id: 'dropshipping', name: 'Drop Shipping Agent', role: 'Etsy, Amazon, eBay listings, product research, pricing. Deploy via Brave.' },
    { id: 'bookstudio', name: 'Book Studio / KDP Agent', role: 'Book planning, KDP metadata, cover/interior drafts. Deploy via Brave.' },
    { id: 'chatbots', name: 'Chatbot Developer', role: 'Chatbot flows, widget code, deployment planning for EarnStudio website.' },
    { id: 'assistants', name: 'Assistants & Agents Developer', role: 'AI assistant personas, system prompts, multi-agent workflows.' },
    { id: 'jarvis', name: 'JARVIS Agent', role: 'Engineering, data analysis, code generation, optimization.' },
    { id: 'friday', name: 'FRIDAY Agent', role: 'Financial data, analytics, risk assessment, market intelligence.' },
    { id: 'clara', name: 'CLARA Agent', role: 'Task management, wellness, personal growth, learning paths.' },
  ];

  function agentCard(a) {
    const viewId = navFor[a.id] || ('agent:' + a.id);
    return h('div', { class: 'agent-card' },
      h('div', { class: 'agent-emoji' }, a.emoji || emojiFor[a.id] || '🤖'),
      h('div', { class: 'agent-info' },
        h('div', { class: 'agent-title' }, a.name || a.id),
        h('div', { class: 'agent-role' }, a.role || a.tagline || '')
      ),
      h('button', { class: 'btn btn-primary btn-block', type: 'button', onclick: () => setView(viewId) }, 'Open →')
    );
  }

  fallbackAgents.forEach((a) => grid.appendChild(agentCard(a)));

  ensureAgentCatalog().then((agents) => {
    if (!agents.length) {
      status.textContent = 'Showing built-in agent list.';
      return;
    }
    const core = agents.filter((a) => a.group !== 'income');
    const income = agents.filter((a) => a.group === 'income');
    if (core.length) {
      grid.replaceChildren();
      core.forEach((a) => grid.appendChild(agentCard(a)));
    }
    if (income.length) {
      incomeGrid.replaceChildren();
      income.forEach((a) => incomeGrid.appendChild(agentCard(a)));
    }
    status.textContent = agents.length + ' agents loaded from the local server (' + core.length + ' core + ' + income.length + ' income). Every external action needs human approval.';
  }).catch((e) => {
    handleApiError(e);
    status.textContent = 'Showing built-in core agent list (' + e.message + ').';
  });

  root.appendChild(h('h3', { class: 'agents-section-title' }, 'Original AI Team agents'));
  const teamStatus = h('p', { class: 'ml-muted' }, 'Loading AI Team…');
  const teamGrid = h('div', { class: 'agent-grid', id: 'team-grid' });
  root.appendChild(teamStatus);
  root.appendChild(teamGrid);

  api('/api/assistants').then((data) => {
    const list = ((data && Array.isArray(data.assistants)) ? data.assistants : []).filter((a) => ORIGINAL_TEAM_IDS.includes(a.id));
    if (!list.length) {
      teamStatus.textContent = 'Open the AI Team tab to chat with the original six agents.';
      return;
    }
    teamGrid.replaceChildren();
    list.forEach((a) => {
      teamGrid.appendChild(h('div', { class: 'agent-card' },
        h('div', { class: 'agent-emoji' }, '👥'),
        h('div', { class: 'agent-info' },
          h('div', { class: 'agent-title' }, a.name || a.id),
          h('div', { class: 'agent-role' }, a.role || a.tagline || '')
        ),
        h('button', { class: 'btn btn-ghost btn-block', type: 'button', onclick: () => setView('aiteam') }, 'AI Team →')
      ));
    });
    teamStatus.textContent = list.length + ' original AI Team agents. Open AI Team to chat with them.';
  }).catch((e) => {
    handleApiError(e);
    teamStatus.textContent = 'Open the AI Team tab to chat with the original six agents.';
  });

  root.appendChild(h('h3', { class: 'agents-section-title' }, 'Background task queue'));
  root.appendChild(h('p', { class: 'ml-muted' }, 'Agents can also run as background tasks through the local worker (advisory only). Open any agent, type a task and press “Queue task”.'));
  const taskBox = h('div', { class: 'ml-card', id: 'agents-tasks' }, h('div', { class: 'at-empty' }, 'Loading tasks…'));
  root.appendChild(taskBox);
  root.appendChild(h('div', { class: 'ml-row' },
    h('button', { class: 'btn btn-ghost', type: 'button', id: 'agents-tasks-refresh', onclick: () => loadAgentTasks(taskBox) }, 'Refresh tasks')
  ));
  loadAgentTasks(taskBox);
  // Light auto-refresh while this tab stays open, so queued tasks visibly finish.
  if (window.__agentsTasksTimer) clearInterval(window.__agentsTasksTimer);
  window.__agentsTasksTimer = setInterval(() => {
    if (state.view !== 'agents' || !document.body.contains(taskBox)) {
      clearInterval(window.__agentsTasksTimer);
      window.__agentsTasksTimer = null;
      return;
    }
    loadAgentTasks(taskBox);
  }, 2000);
}

const ORIGINAL_TEAM_IDS = ['control', 'career', 'commerce', 'engineer', 'developer', 'monitor'];

async function loadAgentTasks(box) {
  try {
    const data = await api('/api/agent-tasks');
    const tasks = (data && data.tasks) || [];
    box.replaceChildren();
    if (!tasks.length) {
      box.appendChild(h('div', { class: 'at-empty' }, 'No background tasks yet. Open any agent and press “Queue task”.'));
      return;
    }
    const running = !!(data.worker && data.worker.running);
    box.appendChild(h('div', { class: 'ml-muted' }, 'Worker: ' + (running ? 'running' : 'stopped') + ' · newest first'));
    tasks.slice(0, 10).forEach((t) => {
      const row = h('div', { class: 'task-row' },
        h('span', { class: 'at-pill' + (t.status === 'done' ? ' at-ok' : (t.status === 'failed' ? ' at-bad' : '')) }, t.status || '?'),
        h('b', null, t.agent || '?'),
        h('span', { class: 'task-text' }, t.task || ''),
        h('span', { class: 'ml-muted' }, t.created_at || '')
      );
      if (t.status === 'queued' || t.status === 'running') {
        row.appendChild(h('button', { class: 'btn btn-ghost', type: 'button', onclick: async () => {
          try { await api('/api/agent-tasks/cancel', { method: 'POST', body: { id: t.id } }); loadAgentTasks(box); }
          catch (e) { handleApiError(e); }
        } }, 'Cancel'));
      }
      if (t.result) {
        const text = String(t.result);
        row.appendChild(h('div', { class: 'task-result' }, text.length > 700 ? text.slice(0, 700) + '…' : text));
      }
      if (t.error) row.appendChild(h('div', { class: 'task-error' }, String(t.error).slice(0, 240)));
      box.appendChild(row);
    });
  } catch (e) {
    box.replaceChildren(h('div', { class: 'at-empty' }, 'Could not load tasks: ' + e.message));
  }
}

/* ======================================================================
   GENERIC AGENT CHAT — used by the 25 passive-income agents (and any
   catalog agent opened through setView('agent:<id>')).
   ====================================================================== */
const genericAgentState = {};

function renderAgentChat(root, agentId) {
  const loading = h('p', { class: 'at-empty' }, 'Loading agent…');
  root.appendChild(loading);
  ensureAgentCatalog().then(() => {
    if (state.view !== 'agent:' + agentId) return; // user navigated away
    root.replaceChildren();
    const a = findAgentInCatalog(agentId);
    if (!a) {
      root.appendChild(viewHead('Agent not found', 'That agent is not in the local catalog.', [
        h('button', { class: 'btn btn-primary', type: 'button', onclick: () => setView('agents') }, '← All Agents')
      ]));
      return;
    }
    const st = genericAgentState[agentId] || (genericAgentState[agentId] = { conversationId: null, messages: [], lastSource: '' });

    root.appendChild(viewHead((a.emoji || '🤖') + ' ' + a.name, (a.tagline || a.role || '') + ' Advisory only — nothing is uploaded, published, deployed, spent or submitted automatically; every real step needs your manual approval in Brave.', [
      h('button', { class: 'btn btn-primary', type: 'button', onclick: () => {
        st.conversationId = null; st.messages = []; st.lastSource = '';
        const pill = document.getElementById('agent-pill-' + agentId);
        if (pill) { pill.textContent = 'new chat'; pill.className = 'at-pill'; }
        renderAgentMessages(agentId);
        const i = document.getElementById('agent-input-' + agentId);
        if (i) i.focus();
      } }, '＋ New chat'),
      h('button', { class: 'btn btn-ghost', type: 'button', onclick: () => setView('agents') }, '← All Agents'),
      h('button', { class: 'btn btn-ghost', type: 'button', onclick: () => setView('brave') }, 'Brave Browser 🦁'),
    ]));

    const container = h('div', { class: 'at-layout' });
    root.appendChild(container);

    const left = h('div', { class: 'at-panel at-side' });
    container.appendChild(left);
    left.appendChild(h('h3', null, 'Quick prompts'));
    const qaBox = h('div', { class: 'at-conv-list' });
    left.appendChild(qaBox);
    left.appendChild(h('div', { class: 'at-divider' }));
    left.appendChild(h('p', { class: 'ml-muted at-side-note' }, 'Every upload, listing, publish or payment step is marked “Human approval needed”. You sign in and publish yourself in Brave — this agent never logs in, never spends and never posts.'));

    const right = h('div', { class: 'at-panel at-chat' });
    container.appendChild(right);
    right.appendChild(h('div', { class: 'at-chat-head' },
      h('h3', null, (a.emoji || '🤖') + ' ' + a.name),
      h('div', { class: 'at-muted' }, a.role || ''),
      h('span', { class: 'at-pill' + (st.lastSource === 'error' ? ' at-bad' : (st.lastSource ? ' at-ok' : '')), id: 'agent-pill-' + agentId }, st.lastSource || 'ready')
    ));
    const messagesBox = h('div', { class: 'at-messages', id: 'agent-messages-' + agentId });
    right.appendChild(messagesBox);

    const compose = h('div', { class: 'at-compose' });
    const input = h('textarea', { id: 'agent-input-' + agentId, placeholder: 'Ask ' + a.name + '…', rows: 2 });
    const sendBtn = h('button', { class: 'btn btn-primary', type: 'button', id: 'agent-send-' + agentId }, 'Send');
    const queueBtn = h('button', { class: 'btn btn-ghost', type: 'button', id: 'agent-queue-' + agentId, title: 'Run this as a background task in the local worker queue' }, 'Queue task');
    compose.appendChild(input);
    compose.appendChild(sendBtn);
    compose.appendChild(queueBtn);
    right.appendChild(compose);

    (a.quick_prompts || []).forEach((p) => {
      qaBox.appendChild(h('button', { class: 'at-chip at-chip-side', type: 'button', onclick: () => { input.value = p; agentSend(agentId); } }, p));
    });

    sendBtn.addEventListener('click', () => agentSend(agentId));
    queueBtn.addEventListener('click', () => agentQueueTask(agentId, queueBtn));
    input.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); agentSend(agentId); }
    });

    renderAgentMessages(agentId);
  }).catch((e) => {
    if (state.view !== 'agent:' + agentId) return;
    root.replaceChildren(viewHead('Agent unavailable', 'Could not load the agent catalog.', [
      h('button', { class: 'btn btn-primary', type: 'button', onclick: () => setView('agents') }, '← All Agents')
    ]));
    if (e && e.status === 401) handleApiError(e);
  });
}

function renderAgentMessages(agentId) {
  const box = document.getElementById('agent-messages-' + agentId);
  if (!box) return;
  const st = genericAgentState[agentId] || { messages: [] };
  box.replaceChildren();
  if (!st.messages.length) {
    const a = findAgentInCatalog(agentId);
    box.appendChild(h('div', { class: 'at-empty' }, (a && a.greeting) || 'No messages yet. Use a quick prompt or type below.'));
    return;
  }
  st.messages.forEach((msg) => {
    box.appendChild(h('div', { class: 'at-bubble ' + (msg.role === 'user' ? 'at-user' : 'at-assistant') },
      h('span', null, msg.content),
      msg.source ? h('div', { class: 'at-meta' }, msg.source) : null
    ));
  });
  box.scrollTop = box.scrollHeight;
}

async function agentSend(agentId) {
  const input = document.getElementById('agent-input-' + agentId);
  if (!input) return;
  const message = input.value.trim();
  if (!message) return;
  const st = genericAgentState[agentId] || (genericAgentState[agentId] = { conversationId: null, messages: [], lastSource: '' });
  input.value = '';
  st.messages.push({ role: 'user', content: message });
  renderAgentMessages(agentId);
  const box = document.getElementById('agent-messages-' + agentId);
  if (box) {
    box.appendChild(h('div', { class: 'at-bubble at-assistant at-pending' }, 'Thinking locally…'));
    box.scrollTop = box.scrollHeight;
  }
  const pill = document.getElementById('agent-pill-' + agentId);
  try {
    const data = await api('/api/specialized-agents/chat', {
      method: 'POST',
      body: { agent: agentId, message, conversation_id: st.conversationId }
    });
    if (data && data.conversation_id) st.conversationId = data.conversation_id;
    st.messages.push({ role: 'assistant', content: data.reply || '', source: data.source || '' });
    st.lastSource = data.source || 'done';
    if (pill) { pill.textContent = st.lastSource; pill.className = 'at-pill at-ok'; }
    renderAgentMessages(agentId);
  } catch (e) {
    st.messages.push({ role: 'assistant', content: 'Request failed: ' + ((e && e.message) || 'unknown error'), source: 'error' });
    st.lastSource = 'error';
    if (pill) { pill.textContent = 'error'; pill.className = 'at-pill at-bad'; }
    renderAgentMessages(agentId);
    if (e && e.status === 401) handleApiError(e);
  }
}

async function agentQueueTask(agentId, btn) {
  const input = document.getElementById('agent-input-' + agentId);
  if (!input) return;
  const task = input.value.trim();
  if (!task) { toast('Type a task first, then press Queue task.', 'err'); return; }
  if (btn) btn.disabled = true;
  try {
    const data = await api('/api/agent-tasks', { method: 'POST', body: { agent: agentId, task } });
    input.value = '';
    toast('Task #' + data.task_id + ' queued for ' + agentId + '. Track it in All Agents → Background task queue.');
  } catch (e) {
    handleApiError(e);
  } finally {
    if (btn) btn.disabled = false;
  }
}

/* ======================================================================
   DROP SHIPPING AGENT
   ====================================================================== */
function renderDropShipping(root) {
  root.appendChild(viewHead('Drop Shipping Agent 📦', 'Product research, marketplace listings (Etsy, Amazon, eBay), pricing and order tracking. Nothing is auto-listed or auto-purchased.', [
    h('button', { class: 'btn btn-primary', type: 'button', onclick: () => { dsNewChat(); } }, '＋ New chat'),
    h('button', { class: 'btn btn-ghost', type: 'button', onclick: () => setView('brave') }, 'Open in Brave 🦁')
  ]));

  const container = h('div', { class: 'at-layout' });
  root.appendChild(container);

  const left = h('div', { class: 'at-panel' });
  container.appendChild(left);
  left.appendChild(h('h3', null, 'Drop Shipping Agent'));
  const rosterBox = h('div', { class: 'at-roster' });
  left.appendChild(rosterBox);
  rosterBox.appendChild(h('button', {
    class: 'at-roster-btn on', type: 'button',
  }, h('span', { class: 'at-dot', style: { background: '#55c2ff' } }),
    h('div', null, h('b', null, 'Drop Shipping Agent'), h('div', { class: 'at-muted' }, 'Etsy · Amazon · eBay · Brave'))));

  left.appendChild(h('div', { class: 'at-divider' }));
  left.appendChild(h('h3', null, 'Quick actions'));
  const qaBox = h('div', { class: 'at-conv-list' });
  left.appendChild(qaBox);

  const right = h('div', { class: 'at-panel at-chat' });
  container.appendChild(right);
  right.appendChild(h('div', { class: 'at-chat-head' },
    h('h3', { id: 'ds-agent-name' }, 'Drop Shipping Agent'),
    h('div', { id: 'ds-agent-role', class: 'at-muted' }, 'Marketplace listings via Brave'),
    h('span', { id: 'ds-source-pill', class: 'at-pill at-ok' }, 'ready')
  ));
  const dsMessages = h('div', { class: 'at-messages', id: 'ds-messages' });
  right.appendChild(dsMessages);
  const dsQuick = h('div', { class: 'at-quick' });
  right.appendChild(dsQuick);
  const dsCompose = h('div', { class: 'at-compose' });
  const dsInput = h('textarea', { id: 'ds-input', placeholder: 'Ask the Drop Shipping Agent…', rows: 2 });
  const dsSend = h('button', { class: 'btn btn-primary', type: 'button', id: 'ds-send' }, 'Send');
  dsCompose.appendChild(dsInput);
  dsCompose.appendChild(dsSend);
  right.appendChild(dsCompose);

  dsState = { conversationId: null, messages: [], messagesBox: dsMessages };
  dsMessagesBox = dsMessages;

  const quickPrompts = [
    'Find trending low-competition products for Etsy drop shipping.',
    'Draft an Etsy product listing title, description and price.',
    'Calculate drop shipping profit with product cost, shipping, platform fees and refunds.',
    'List steps to open an Etsy shop and list the first product (manual, via Brave).',
  ];
  quickPrompts.forEach((p) => {
    qaBox.appendChild(h('button', { class: 'at-chip', type: 'button', onclick: () => { dsInput.value = p; dsSendMessage(dsInput, dsMessages, dsQuick); } }, p));
  });

  dsSend.addEventListener('click', () => dsSendMessage(dsInput, dsMessages, dsQuick));
  dsInput.addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); dsSendMessage(dsInput, dsMessages, dsQuick); } });

  dsRenderMessages();
}

let dsState = null;

function dsRenderMessages() {
  const box = document.getElementById('ds-messages') || dsMessagesBox;
  if (!box) return;
  box.innerHTML = '';
  if (!dsState.messages.length) {
    box.appendChild(h('div', { class: 'at-empty' }, 'No messages yet. Use a quick prompt or type below.'));
    return;
  }
  dsState.messages.forEach((msg) => {
    box.appendChild(h('div', { class: 'at-bubble ' + (msg.role === 'user' ? 'at-user' : 'at-assistant') },
      h('span', null, msg.content),
      msg.source ? h('div', { class: 'at-meta' }, msg.source) : null
    ));
  });
  box.scrollTop = box.scrollHeight;
}

let dsMessagesBox = null;

async function dsSendMessage(inputEl, messagesBox, quickBox) {
  dsMessagesBox = messagesBox;
  const message = inputEl.value.trim();
  if (!message) return;
  inputEl.value = '';
  dsState.messages.push({ role: 'user', content: message });
  dsRenderMessages();

  const pending = h('div', { class: 'at-bubble at-assistant at-pending' }, h('span', null, 'Thinking locally…'));
  messagesBox.appendChild(pending);
  messagesBox.scrollTop = messagesBox.scrollHeight;

  try {
    const data = await api('/api/specialized-agents/chat', {
      method: 'POST',
      body: JSON.stringify({ agent: 'dropshipping', message, conversation_id: dsState.conversationId })
    });
    if (data && data.conversation_id) dsState.conversationId = data.conversation_id;
    if (pending.parentNode) pending.remove();
    dsState.messages.push({ role: 'assistant', content: data.reply || '', source: data.source || '' });
    dsRenderMessages();
    document.getElementById('ds-source-pill').textContent = data.source || 'done';
  } catch (e) {
    if (pending.parentNode) pending.remove();
    dsState.messages.push({ role: 'assistant', content: 'Request failed: ' + e.message, source: 'error' });
    dsRenderMessages();
  }
}

function dsNewChat() {
  dsState.conversationId = null;
  dsState.messages = [];
  dsRenderMessages();
  document.getElementById('ds-input').focus();
}

/* ======================================================================
   BOOK STUDIO / KDP AGENT
   ====================================================================== */
function renderBookStudio(root) {
  root.appendChild(viewHead('Book Studio / Amazon KDP Agent 📚', 'Book planning, KDP metadata, cover/interior drafts. Upload and deploy via Brave browser at kdp.amazon.com. Nothing is auto-uploaded.', [
    h('button', { class: 'btn btn-primary', type: 'button', onclick: () => { bsNewChat(); } }, '＋ New chat'),
    h('button', { class: 'btn btn-ghost', type: 'button', onclick: () => setView('brave') }, 'Open KDP in Brave 🦁')
  ]));

  const container = h('div', { class: 'at-layout' });
  root.appendChild(container);

  const left = h('div', { class: 'at-panel' });
  container.appendChild(left);
  left.appendChild(h('h3', null, 'Book Studio / KDP Agent'));
  const rosterBox = h('div', { class: 'at-roster' });
  left.appendChild(rosterBox);
  rosterBox.appendChild(h('button', {
    class: 'at-roster-btn on', type: 'button',
  }, h('span', { class: 'at-dot', style: { background: '#5eead4' } }),
    h('div', null, h('b', null, 'Book Studio / KDP'), h('div', { class: 'at-muted' }, 'Amazon KDP · Brave'))));

  left.appendChild(h('div', { class: 'at-divider' }));
  left.appendChild(h('h3', null, 'Quick actions'));
  const qaBox = h('div', { class: 'at-conv-list' });
  left.appendChild(qaBox);

  const right = h('div', { class: 'at-panel at-chat' });
  container.appendChild(right);
  right.appendChild(h('div', { class: 'at-chat-head' },
    h('h3', { id: 'bs-agent-name' }, 'Book Studio / KDP Agent'),
    h('div', { id: 'bs-agent-role', class: 'at-muted' }, 'KDP publishing via Brave'),
    h('span', { id: 'bs-source-pill', class: 'at-pill at-ok' }, 'ready')
  ));
  const bsMessages = h('div', { class: 'at-messages', id: 'bs-messages' });
  right.appendChild(bsMessages);
  const bsQuick = h('div', { class: 'at-quick' });
  right.appendChild(bsQuick);
  const bsCompose = h('div', { class: 'at-compose' });
  const bsInput = h('textarea', { id: 'bs-input', placeholder: 'Ask the Book Studio Agent…', rows: 2 });
  const bsSend = h('button', { class: 'btn btn-primary', type: 'button', id: 'bs-send' }, 'Send');
  bsCompose.appendChild(bsInput);
  bsCompose.appendChild(bsSend);
  right.appendChild(bsCompose);

  bsState = { conversationId: null, messages: [], messagesBox: bsMessages };
  bsMessagesBox = bsMessages;

  const quickPrompts = [
    'Plan a low-content book (journal, planner, colouring) for Amazon KDP.',
    'Draft KDP book metadata: title, subtitle, description, keywords and categories.',
    'List steps to create a KDP interior PDF and cover PDF.',
    'Create a KDP upload and deploy checklist (manual, via Brave browser).',
  ];
  quickPrompts.forEach((p) => {
    qaBox.appendChild(h('button', { class: 'at-chip', type: 'button', onclick: () => { bsInput.value = p; bsSendMessage(bsInput, bsMessages, bsQuick); } }, p));
  });

  bsSend.addEventListener('click', () => bsSendMessage(bsInput, bsMessages, bsQuick));
  bsInput.addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); bsSendMessage(bsInput, bsMessages, bsQuick); } });

  bsRenderMessages();
}

let bsState = null;
let bsMessagesBox = null;

function bsRenderMessages() {
  const box = document.getElementById('bs-messages') || bsMessagesBox;
  if (!box) return;
  box.innerHTML = '';
  if (!bsState.messages.length) {
    box.appendChild(h('div', { class: 'at-empty' }, 'No messages yet. Use a quick prompt or type below.'));
    return;
  }
  bsState.messages.forEach((msg) => {
    box.appendChild(h('div', { class: 'at-bubble ' + (msg.role === 'user' ? 'at-user' : 'at-assistant') },
      h('span', null, msg.content),
      msg.source ? h('div', { class: 'at-meta' }, msg.source) : null
    ));
  });
  box.scrollTop = box.scrollHeight;
}

async function bsSendMessage(inputEl, messagesBox, quickBox) {
  bsMessagesBox = messagesBox;
  const message = inputEl.value.trim();
  if (!message) return;
  inputEl.value = '';
  bsState.messages.push({ role: 'user', content: message });
  bsRenderMessages();

  const pending = h('div', { class: 'at-bubble at-assistant at-pending' }, h('span', null, 'Thinking locally…'));
  messagesBox.appendChild(pending);
  messagesBox.scrollTop = messagesBox.scrollHeight;

  try {
    const data = await api('/api/specialized-agents/chat', {
      method: 'POST',
      body: JSON.stringify({ agent: 'bookstudio', message, conversation_id: bsState.conversationId })
    });
    if (data && data.conversation_id) bsState.conversationId = data.conversation_id;
    if (pending.parentNode) pending.remove();
    bsState.messages.push({ role: 'assistant', content: data.reply || '', source: data.source || '' });
    bsRenderMessages();
    document.getElementById('bs-source-pill').textContent = data.source || 'done';
  } catch (e) {
    if (pending.parentNode) pending.remove();
    bsState.messages.push({ role: 'assistant', content: 'Request failed: ' + e.message, source: 'error' });
    bsRenderMessages();
  }
}

function bsNewChat() {
  bsState.conversationId = null;
  bsState.messages = [];
  bsRenderMessages();
  document.getElementById('bs-input').focus();
}

/* ======================================================================
   CHATBOTS AGENT
   ====================================================================== */
function renderChatbots(root) {
  root.appendChild(viewHead('Chatbot Developer Agent 💬', 'Design chatbot flows, generate widget code, plan deployment to your EarnStudio website. Nothing is auto-deployed.', [
    h('button', { class: 'btn btn-primary', type: 'button', onclick: () => { cbNewChat(); } }, '＋ New chat'),
  ]));

  const container = h('div', { class: 'at-layout' });
  root.appendChild(container);

  const left = h('div', { class: 'at-panel' });
  container.appendChild(left);
  left.appendChild(h('h3', null, 'Chatbot Developer Agent'));
  const rosterBox = h('div', { class: 'at-roster' });
  left.appendChild(rosterBox);
  rosterBox.appendChild(h('button', {
    class: 'at-roster-btn on', type: 'button',
  }, h('span', { class: 'at-dot', style: { background: '#f59e0b' } }),
    h('div', null, h('b', null, 'Chatbot Developer'), h('div', { class: 'at-muted' }, 'Flows · Widget code · Deploy'))));

  left.appendChild(h('div', { class: 'at-divider' }));
  left.appendChild(h('h3', null, 'Quick actions'));
  const qaBox = h('div', { class: 'at-conv-list' });
  left.appendChild(qaBox);

  const right = h('div', { class: 'at-panel at-chat' });
  container.appendChild(right);
  right.appendChild(h('div', { class: 'at-chat-head' },
    h('h3', { id: 'cb-agent-name' }, 'Chatbot Developer Agent'),
    h('div', { id: 'cb-agent-role', class: 'at-muted' }, 'Chatbot flows & widget code'),
    h('span', { id: 'cb-source-pill', class: 'at-pill at-ok' }, 'ready')
  ));
  const cbMessages = h('div', { class: 'at-messages', id: 'cb-messages' });
  right.appendChild(cbMessages);
  const cbQuick = h('div', { class: 'at-quick' });
  right.appendChild(cbQuick);
  const cbCompose = h('div', { class: 'at-compose' });
  const cbInput = h('textarea', { id: 'cb-input', placeholder: 'Ask the Chatbot Developer…', rows: 2 });
  const cbSend = h('button', { class: 'btn btn-primary', type: 'button', id: 'cb-send' }, 'Send');
  cbCompose.appendChild(cbInput);
  cbCompose.appendChild(cbSend);
  right.appendChild(cbCompose);

  cbState = { conversationId: null, messages: [], messagesBox: cbMessages };
  cbMessagesBox = cbMessages;

  const quickPrompts = [
    'Design a customer-support chatbot conversation flow for a local business website.',
    'Generate HTML/JS code for a website chatbot widget.',
    'Plan chatbot deployment to the EarnStudio website (manual file upload).',
    'Draft chatbot greeting, FAQ answers and escalation to human.',
  ];
  quickPrompts.forEach((p) => {
    qaBox.appendChild(h('button', { class: 'at-chip', type: 'button', onclick: () => { cbInput.value = p; cbSendMessage(cbInput, cbMessages, cbQuick); } }, p));
  });

  cbSend.addEventListener('click', () => cbSendMessage(cbInput, cbMessages, cbQuick));
  cbInput.addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); cbSendMessage(cbInput, cbMessages, cbQuick); } });

  cbRenderMessages();
}

let cbState = null;
let cbMessagesBox = null;

function cbRenderMessages() {
  const box = document.getElementById('cb-messages') || cbMessagesBox;
  if (!box) return;
  box.innerHTML = '';
  if (!cbState.messages.length) {
    box.appendChild(h('div', { class: 'at-empty' }, 'No messages yet. Use a quick prompt or type below.'));
    return;
  }
  cbState.messages.forEach((msg) => {
    box.appendChild(h('div', { class: 'at-bubble ' + (msg.role === 'user' ? 'at-user' : 'at-assistant') },
      h('span', null, msg.content),
      msg.source ? h('div', { class: 'at-meta' }, msg.source) : null
    ));
  });
  box.scrollTop = box.scrollHeight;
}

async function cbSendMessage(inputEl, messagesBox, quickBox) {
  cbMessagesBox = messagesBox;
  const message = inputEl.value.trim();
  if (!message) return;
  inputEl.value = '';
  cbState.messages.push({ role: 'user', content: message });
  cbRenderMessages();

  const pending = h('div', { class: 'at-bubble at-assistant at-pending' }, h('span', null, 'Thinking locally…'));
  messagesBox.appendChild(pending);
  messagesBox.scrollTop = messagesBox.scrollHeight;

  try {
    const data = await api('/api/specialized-agents/chat', {
      method: 'POST',
      body: JSON.stringify({ agent: 'chatbots', message, conversation_id: cbState.conversationId })
    });
    if (data && data.conversation_id) cbState.conversationId = data.conversation_id;
    if (pending.parentNode) pending.remove();
    cbState.messages.push({ role: 'assistant', content: data.reply || '', source: data.source || '' });
    cbRenderMessages();
    document.getElementById('cb-source-pill').textContent = data.source || 'done';
  } catch (e) {
    if (pending.parentNode) pending.remove();
    cbState.messages.push({ role: 'assistant', content: 'Request failed: ' + e.message, source: 'error' });
    cbRenderMessages();
  }
}

function cbNewChat() {
  cbState.conversationId = null;
  cbState.messages = [];
  cbRenderMessages();
  document.getElementById('cb-input').focus();
}

/* ======================================================================
   ASSISTANTS & AGENTS DEVELOPER AGENT
   ====================================================================== */
function renderAssistantsDev(root) {
  root.appendChild(viewHead('Assistants & Agents Developer Agent 🧠', 'Design AI assistant personas, system prompts, multi-agent workflows for EarnStudio website. Nothing is auto-deployed.', [
    h('button', { class: 'btn btn-primary', type: 'button', onclick: () => { adNewChat(); } }, '＋ New chat'),
  ]));

  const container = h('div', { class: 'at-layout' });
  root.appendChild(container);

  const left = h('div', { class: 'at-panel' });
  container.appendChild(left);
  left.appendChild(h('h3', null, 'Assistants & Agents Developer'));
  const rosterBox = h('div', { class: 'at-roster' });
  left.appendChild(rosterBox);
  rosterBox.appendChild(h('button', {
    class: 'at-roster-btn on', type: 'button',
  }, h('span', { class: 'at-dot', style: { background: '#c6a8ff' } }),
    h('div', null, h('b', null, 'Assistants Dev'), h('div', { class: 'at-muted' }, 'Personas · Prompts · Workflows'))));

  left.appendChild(h('div', { class: 'at-divider' }));
  left.appendChild(h('h3', null, 'Quick actions'));
  const qaBox = h('div', { class: 'at-conv-list' });
  left.appendChild(qaBox);

  const right = h('div', { class: 'at-panel at-chat' });
  container.appendChild(right);
  right.appendChild(h('div', { class: 'at-chat-head' },
    h('h3', { id: 'ad-agent-name' }, 'Assistants & Agents Developer'),
    h('div', { id: 'ad-agent-role', class: 'at-muted' }, 'Assistant personas & workflows'),
    h('span', { id: 'ad-source-pill', class: 'at-pill at-ok' }, 'ready')
  ));
  const adMessages = h('div', { class: 'at-messages', id: 'ad-messages' });
  right.appendChild(adMessages);
  const adQuick = h('div', { class: 'at-quick' });
  right.appendChild(adQuick);
  const adCompose = h('div', { class: 'at-compose' });
  const adInput = h('textarea', { id: 'ad-input', placeholder: 'Ask the Assistants Developer…', rows: 2 });
  const adSend = h('button', { class: 'btn btn-primary', type: 'button', id: 'ad-send' }, 'Send');
  adCompose.appendChild(adInput);
  adCompose.appendChild(adSend);
  right.appendChild(adCompose);

  adState = { conversationId: null, messages: [], messagesBox: adMessages };
  adMessagesBox = adMessages;

  const quickPrompts = [
    'Design an assistant persona for a local shop owner (tutoring, cafe, boutique).',
    'Write a system prompt for an AI outreach assistant.',
    'Plan a multi-agent workflow for lead follow-up and quoting.',
    'Generate assistant code to embed in the EarnStudio website.',
  ];
  quickPrompts.forEach((p) => {
    qaBox.appendChild(h('button', { class: 'at-chip', type: 'button', onclick: () => { adInput.value = p; adSendMessage(adInput, adMessages, adQuick); } }, p));
  });

  adSend.addEventListener('click', () => adSendMessage(adInput, adMessages, adQuick));
  adInput.addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); adSendMessage(adInput, adMessages, adQuick); } });

  adRenderMessages();
}

let adState = null;
let adMessagesBox = null;

function adRenderMessages() {
  const box = document.getElementById('ad-messages') || adMessagesBox;
  if (!box) return;
  box.innerHTML = '';
  if (!adState.messages.length) {
    box.appendChild(h('div', { class: 'at-empty' }, 'No messages yet. Use a quick prompt or type below.'));
    return;
  }
  adState.messages.forEach((msg) => {
    box.appendChild(h('div', { class: 'at-bubble ' + (msg.role === 'user' ? 'at-user' : 'at-assistant') },
      h('span', null, msg.content),
      msg.source ? h('div', { class: 'at-meta' }, msg.source) : null
    ));
  });
  box.scrollTop = box.scrollHeight;
}

async function adSendMessage(inputEl, messagesBox, quickBox) {
  adMessagesBox = messagesBox;
  const message = inputEl.value.trim();
  if (!message) return;
  inputEl.value = '';
  adState.messages.push({ role: 'user', content: message });
  adRenderMessages();

  const pending = h('div', { class: 'at-bubble at-assistant at-pending' }, h('span', null, 'Thinking locally…'));
  messagesBox.appendChild(pending);
  messagesBox.scrollTop = messagesBox.scrollHeight;

  try {
    const data = await api('/api/specialized-agents/chat', {
      method: 'POST',
      body: JSON.stringify({ agent: 'assistants', message, conversation_id: adState.conversationId })
    });
    if (data && data.conversation_id) adState.conversationId = data.conversation_id;
    if (pending.parentNode) pending.remove();
    adState.messages.push({ role: 'assistant', content: data.reply || '', source: data.source || '' });
    adRenderMessages();
    document.getElementById('ad-source-pill').textContent = data.source || 'done';
  } catch (e) {
    if (pending.parentNode) pending.remove();
    adState.messages.push({ role: 'assistant', content: 'Request failed: ' + e.message, source: 'error' });
    adRenderMessages();
  }
}

function adNewChat() {
  adState.conversationId = null;
  adState.messages = [];
  adRenderMessages();
  document.getElementById('ad-input').focus();
}

/* ======================================================================
   JARVIS / FRIDAY / CLARA — Stark Industries agents
   ====================================================================== */
function renderJarvis(root) { renderStarkAgent(root, 'jarvis', 'JARVIS', '🦾', '#c6a8ff', 'Engineering, data analysis, code generation'); }
function renderFriday(root) { renderStarkAgent(root, 'friday', 'FRIDAY', '📊', '#55c2ff', 'Financial data, analytics, risk assessment'); }
function renderClara(root) { renderStarkAgent(root, 'clara', 'CLARA', '🌸', '#5eead4', 'Task management, wellness, personal growth'); }

function renderStarkAgent(root, agentId, name, emoji, color, role) {
  root.appendChild(viewHead(name + ' Agent ' + emoji, role + '. Advisory only — nothing is auto-submitted, auto-spent or auto-deployed.', [
    h('button', { class: 'btn btn-primary', type: 'button', onclick: () => { starkNewChat(agentId); } }, '＋ New chat'),
  ]));

  const container = h('div', { class: 'at-layout' });
  root.appendChild(container);

  const left = h('div', { class: 'at-panel' });
  container.appendChild(left);
  left.appendChild(h('h3', null, name + ' Agent'));
  const rosterBox = h('div', { class: 'at-roster' });
  left.appendChild(rosterBox);
  rosterBox.appendChild(h('button', {
    class: 'at-roster-btn on', type: 'button',
  }, h('span', { class: 'at-dot', style: { background: color } }),
    h('div', null, h('b', null, name), h('div', { class: 'at-muted' }, role))));

  left.appendChild(h('div', { class: 'at-divider' }));
  left.appendChild(h('h3', null, 'Quick actions'));
  const qaBox = h('div', { class: 'at-conv-list' });
  left.appendChild(qaBox);

  const right = h('div', { class: 'at-panel at-chat' });
  container.appendChild(right);
  right.appendChild(h('div', { class: 'at-chat-head' },
    h('h3', { id: 'stark-name-' + agentId }, name + ' Agent'),
    h('div', { id: 'stark-role-' + agentId, class: 'at-muted' }, role),
    h('span', { id: 'stark-pill-' + agentId, class: 'at-pill at-ok' }, 'ready')
  ));
  const starkMessages = h('div', { class: 'at-messages', id: 'stark-messages-' + agentId });
  right.appendChild(starkMessages);
  const starkQuick = h('div', { class: 'at-quick' });
  right.appendChild(starkQuick);
  const starkCompose = h('div', { class: 'at-compose' });
  const starkInput = h('textarea', { id: 'stark-input-' + agentId, placeholder: 'Ask ' + name + '…', rows: 2 });
  const starkSend = h('button', { class: 'btn btn-primary', type: 'button', id: 'stark-send-' + agentId }, 'Send');
  starkCompose.appendChild(starkInput);
  starkCompose.appendChild(starkSend);
  right.appendChild(starkCompose);

  starkState[agentId] = { conversationId: null, messages: [] };

  const quickPrompts = {
    jarvis: [
      'Analyze this data and suggest optimizations.',
      'Generate code for a calculation or automation script.',
      'Review my system architecture for failure modes.',
      'Help me plan an engineering build step by step.',
    ],
    friday: [
      'Analyze my income and expense trends.',
      'Assess risk for a proposed business expense.',
      'Calculate break-even and unit economics for a product.',
      'Review market trends for drop shipping or KDP.',
    ],
    clara: [
      'Help me organize my daily tasks and priorities.',
      'Create a learning path for a new skill.',
      'Suggest a short relaxation or mindfulness break.',
      'Help me track my progress toward a personal goal.',
    ],
  };
  (quickPrompts[agentId] || []).forEach((p) => {
    qaBox.appendChild(h('button', { class: 'at-chip', type: 'button', onclick: () => {
      document.getElementById('stark-input-' + agentId).value = p;
      starkSendMessage(agentId, document.getElementById('stark-input-' + agentId), starkMessages, starkQuick);
    } }, p));
  });

  document.getElementById('stark-send-' + agentId).addEventListener('click', () => {
    starkSendMessage(agentId, document.getElementById('stark-input-' + agentId), starkMessages, starkQuick);
  });
  document.getElementById('stark-input-' + agentId).addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); starkSendMessage(agentId, document.getElementById('stark-input-' + agentId), starkMessages, starkQuick); }
  });

  starkRenderMessages(agentId);
}

let starkState = {};

function starkRenderMessages(agentId) {
  const box = document.getElementById('stark-messages-' + agentId);
  if (!box) return;
  box.innerHTML = '';
  const s = starkState[agentId] || { messages: [] };
  if (!s.messages.length) {
    box.appendChild(h('div', { class: 'at-empty' }, 'No messages yet. Use a quick prompt or type below.'));
    return;
  }
  s.messages.forEach((msg) => {
    box.appendChild(h('div', { class: 'at-bubble ' + (msg.role === 'user' ? 'at-user' : 'at-assistant') },
      h('span', null, msg.content),
      msg.source ? h('div', { class: 'at-meta' }, msg.source) : null
    ));
  });
  box.scrollTop = box.scrollHeight;
}

async function starkSendMessage(agentId, inputEl, messagesBox, quickBox) {
  const message = inputEl.value.trim();
  if (!message) return;
  inputEl.value = '';
  if (!starkState[agentId]) starkState[agentId] = { conversationId: null, messages: [] };
  starkState[agentId].messages.push({ role: 'user', content: message });
  starkRenderMessages(agentId);

  const pending = h('div', { class: 'at-bubble at-assistant at-pending' }, h('span', null, 'Thinking locally…'));
  messagesBox.appendChild(pending);
  messagesBox.scrollTop = messagesBox.scrollHeight;

  try {
    const data = await api('/api/specialized-agents/chat', {
      method: 'POST',
      body: JSON.stringify({ agent: agentId, message, conversation_id: starkState[agentId].conversationId })
    });
    if (data && data.conversation_id) starkState[agentId].conversationId = data.conversation_id;
    if (pending.parentNode) pending.remove();
    starkState[agentId].messages.push({ role: 'assistant', content: data.reply || '', source: data.source || '' });
    starkRenderMessages(agentId);
    document.getElementById('stark-pill-' + agentId).textContent = data.source || 'done';
  } catch (e) {
    if (pending.parentNode) pending.remove();
    starkState[agentId].messages.push({ role: 'assistant', content: 'Request failed: ' + e.message, source: 'error' });
    starkRenderMessages(agentId);
  }
}

function starkNewChat(agentId) {
  if (!starkState[agentId]) starkState[agentId] = { conversationId: null, messages: [] };
  starkState[agentId].conversationId = null;
  starkState[agentId].messages = [];
  starkRenderMessages(agentId);
  document.getElementById('stark-input-' + agentId).focus();
}

/* ======================================================================
   BRAVE BROWSER INTEGRATION
   ====================================================================== */
function renderBrave(root) {
  root.appendChild(viewHead('Brave Browser Integration 🦁', 'Open marketplace and publishing URLs manually in Brave. EarnStudio never auto-browses or auto-logs in. You sign in yourself.', []));

  const out = h('div', { id: 'brave-out', class: 'ml-out' },
    'Choose a site below or enter a custom URL. Nothing opens automatically — copy the URL into Brave and sign in yourself.');
  root.appendChild(out);

  const grid = h('div', { class: 'ml-grid' });
  root.appendChild(grid);

  const braveCards = [
    {
      name: 'Etsy', url: 'https://www.etsy.com/seller/dashboard', label: 'Etsy Seller Dashboard',
      desc: 'Manage your Etsy shop, listings and orders. Sign in yourself in Brave.',
    },
    {
      name: 'Amazon KDP', url: 'https://kdp.amazon.com/', label: 'Amazon KDP Dashboard',
      desc: 'Upload and publish books on Amazon Kindle Direct Publishing. Manual approval only.',
    },
    {
      name: 'Amazon Seller', url: 'https://sellercentral.amazon.com/', label: 'Amazon Seller Central',
      desc: 'Manage Amazon FBA and merchant-fulfilled drop shipping. Sign in yourself.',
    },
    {
      name: 'eBay', url: 'https://www.ebay.com/', label: 'eBay Homepage',
      desc: 'List items and manage sales on eBay. Manual listing only.',
    },
    {
      name: 'EarnStudio Website', url: 'http://127.0.0.1:8765', label: 'EarnStudio Dashboard',
      desc: 'Your private EarnStudio control room. Open in Brave from any device.',
    },
  ];

  braveCards.forEach((c) => {
    const inputId = 'brave-url-' + c.name.toLowerCase().replace(/[^a-z0-9]/g, '');
    grid.appendChild(h('div', { class: 'ml-card' },
      h('h3', null, c.name),
      h('p', { class: 'ml-muted' }, c.desc),
      h('div', { class: 'ml-row' },
        h('input', { id: inputId, type: 'text', value: c.url, readonly: true, class: 'ml-grow' }),
        h('a', { class: 'btn btn-ghost', href: c.url, target: '_blank', rel: 'noopener noreferrer' }, 'Open link ↗'),
        h('button', { class: 'btn btn-primary', type: 'button', onclick: () => braveOpen(c.url, c.label) }, 'Brave steps')
      ),
      h('p', { class: 'ml-muted brave-warn' }, '⚠ EarnStudio cannot auto-log in. Sign in manually in Brave. Never share passwords with EarnStudio.')
    ));
  });

  root.appendChild(h('div', { class: 'ml-card' },
    h('h3', null, 'Custom URL'),
    h('p', { class: 'ml-muted' }, 'Ask the local server for safe manual-open steps for any http(s) URL. EarnStudio does not browse or sign in for you.'),
    h('div', { class: 'ml-row' },
      h('input', { id: 'brave-custom-url', type: 'text', placeholder: 'https://example.com', class: 'ml-grow' }),
      h('button', { class: 'btn btn-primary', type: 'button', id: 'brave-custom-open' }, 'Brave steps')
    )
  ));

  document.getElementById('brave-custom-open').addEventListener('click', async () => {
    const url = document.getElementById('brave-custom-url').value.trim();
    if (!url) return;
    await braveOpen(url, 'Custom');
  });
}

async function braveOpen(url, label) {
  const out = document.getElementById('brave-out');
  try {
    const data = await api('/api/brave/open', { method: 'POST', body: { url, label } });
    if (out) out.textContent = (data.instruction || '') + '\n' + (data.brave_note || '') + '\nURL: ' + (data.url || url);
  } catch (e) {
    handleApiError(e);
    if (out) out.textContent = 'Error: ' + e.message;
  }
}
