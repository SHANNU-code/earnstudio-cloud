'use strict';
/* EarnStudio Agent Team page. Agents produce work in background;
   the owner logs in, publishes and receives payments herself/himself. */

function $(id) { return document.getElementById(id); }

function el(tag, attrs, ...kids) {
  const node = document.createElement(tag);
  if (attrs) {
    for (const [k, v] of Object.entries(attrs)) {
      if (k === 'class') node.className = v;
      else if (k.startsWith('on') && typeof v === 'function') node.addEventListener(k.slice(2), v);
      else if (v !== null && v !== undefined) node.setAttribute(k, v === true ? '' : String(v));
      if (k === 'text') node.textContent = v;
    }
  }
  for (const kid of kids.flat()) {
    if (kid === null || kid === undefined) continue;
    node.appendChild(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  }
  return node;
}

let CSRF = '';
let TEAM = null;
let openDeliverables = new Set();

async function api(path, body) {
  const opts = { credentials: 'same-origin', headers: { Accept: 'application/json' } };
  if (body !== undefined) {
    opts.method = 'POST';
    opts.headers['Content-Type'] = 'application/json';
    if (CSRF) opts.headers['X-CSRF-Token'] = CSRF;
    opts.body = JSON.stringify(body);
  }
  const res = await fetch(path, opts);
  let data = null;
  try { data = await res.json(); } catch (e) { /* empty */ }
  if (res.status === 401) { window.location.href = '/'; throw new Error('signed out'); }
  if (!res.ok) throw new Error((data && data.error) || ('Request failed (' + res.status + ')'));
  return data;
}

function msg(text, isErr) {
  let box = $('wk-msg');
  if (!box) {
    box = el('div', { id: 'wk-msg' });
    $('wk-form').after(box);
  }
  box.className = isErr ? 'wk-err' : 'wk-msg';
  box.textContent = text;
}

function fillKinds() {
  const kindSel = $('wk-kind');
  kindSel.replaceChildren();
  const kinds = (TEAM && TEAM.kinds) || {};
  Object.entries(kinds).forEach(([key, info]) => {
    kindSel.appendChild(el('option', { value: key }, info.label + ' - ' + info.agent));
  });
  fillTargets();
}

function fillTargets() {
  const kind = $('wk-kind').value;
  const targets = ((TEAM && TEAM.kinds[kind]) || {}).targets || [];
  const sel = $('wk-target');
  sel.replaceChildren(el('option', { value: '' }, '(not publishing yet)'));
  targets.forEach((t) => sel.appendChild(el('option', { value: t }, t)));
}

function renderHero() {
  const hero = $('wk-hero');
  const t = TEAM.totals || {};
  hero.replaceChildren(
    el('h1', null, 'Meet your 7-agent team'),
    el('p', null,
      'Background worker is ' + (TEAM.worker_on ? 'ON - queued work runs automatically.' : 'OFF - work runs when you press Run now (or turn the worker on).'),
      TEAM.llm_ready ? ' AI writing is ON (your configured key on this PC).' : ' AI writing uses built-in templates until an AI key is configured on this PC.'),
    el('p', { class: 'ah-muted' },
      'Tasks total: ' + (t.tasks || 0) + ' · Ready for your review: ' + (t.ready_for_review || 0) +
      ' · Published by you: ' + (t.published || 0) + '. No income is counted until a real payment is logged.'),
  );
  const controls = el('div', { class: 'wk-controls' });
  const runBtn = el('button', { class: 'ah-btn ah-btn-primary', type: 'button' }, 'Run queued work now');
  runBtn.addEventListener('click', async () => {
    msg('Agents started working in background…');
    await api('/api/agents-team/run', {});
    setTimeout(load, 2500);
  });
  const toggleBtn = el('button', { class: 'ah-btn', type: 'button' },
    TEAM.worker_on ? 'Turn background worker OFF' : 'Turn background worker ON');
  toggleBtn.addEventListener('click', async () => {
    const r = await api('/api/agents-team/worker', { on: !TEAM.worker_on });
    msg(r.worker_on ? 'Background worker ON. New tasks will be produced automatically.' : 'Background worker OFF.');
    await load();
  });
  controls.append(runBtn, toggleBtn);
  hero.appendChild(controls);

  const grid = el('div', { class: 'ah-grid' });
  (TEAM.agents || []).forEach((a) => {
    grid.appendChild(el('article', { class: 'ah-card' },
      el('div', { class: 'ah-card-top' },
        el('div', { class: 'ah-ico' }, a.icon || '*'),
        el('div', null,
          el('h3', null, a.name),
          el('p', { class: 'ah-tag' }, a.role),
          el('p', { class: 'ah-muted' }, 'Finished drafts: ' + (a.done || 0)))),
    ));
  });
  hero.appendChild(grid);
}

function targetUrl(task) {
  const kinds = (TEAM && TEAM.kinds) || {};
  const targets = ((kinds[task.kind] || {}).targets || {});
  return targets[task.target] || '';
}

function renderTasks(tasks) {
  const wrap = $('wk-tasks');
  wrap.replaceChildren();
  if (!tasks.length) {
    wrap.appendChild(el('div', { class: 'wk-task' },
      el('b', null, 'No tasks yet.'),
      el('p', { class: 'ah-muted' }, 'Use the form above, or tap “Create my first 3 tasks” for ready-made starter work.')));
    return;
  }
  tasks.forEach((task) => {
    const card = el('div', { class: 'wk-task' });
    const head = el('div', { class: 'wk-task-head' },
      el('span', { class: 'wk-badge ' + task.status }, task.status),
      el('b', null, task.title),
      el('span', { class: 'wk-badge' }, task.agent + ' · ' + task.kind));
    card.appendChild(head);
    card.appendChild(el('div', { class: 'wk-meta' },
      'Created ' + (task.created_at || '') +
      (task.target ? ' · Publish target: ' + task.target : '') +
      (task.publish_url ? ' · Live: ' : '') +
      (task.publish_url || '') +
      (task.error ? ' · Error: ' + task.error : '')));

    const actions = el('div', { class: 'wk-actions' });
    if (task.deliverable) {
      const viewBtn = el('button', { class: 'ah-btn', type: 'button' }, 'View draft');
      viewBtn.addEventListener('click', () => {
        if (openDeliverables.has(task.id)) openDeliverables.delete(task.id);
        else openDeliverables.add(task.id);
        renderTasks(currentTasks);
      });
      actions.appendChild(viewBtn);
    }
    if (task.file_path) {
      const a = el('a', { class: 'ah-btn', href: '/api/agents-team/tasks/' + task.id + '/file', target: '_blank' }, 'Open produced page');
      actions.appendChild(a);
    }
    const url = targetUrl(task);
    if (url && (task.status === 'ready' || task.status === 'queued')) {
      const openBtn = el('button', { class: 'ah-btn', type: 'button' }, 'Open publish site (you log in)');
      openBtn.addEventListener('click', async () => {
        try {
          await api('/api/omega/open-url', { url: url });
          msg('Opened in the OMEGA browser on this PC. Log in there yourself, paste the draft, review, then press publish yourself.');
        } catch (e) { msg(e.message, true); }
      });
      actions.appendChild(openBtn);
    }
    if (task.status === 'ready') {
      const pubBtn = el('button', { class: 'ah-btn ah-btn-primary', type: 'button' }, 'I published it - add live link');
      pubBtn.addEventListener('click', async () => {
        const link = window.prompt('Paste the live URL where you published this work:');
        if (!link) return;
        await api('/api/agents-team/tasks/' + task.id + '/status', { status: 'published', publish_url: link });
        msg('Marked published. Now log the real payment in Income when it arrives.');
        await load();
      });
      actions.appendChild(pubBtn);
    }
    const incBtn = el('button', { class: 'ah-btn', type: 'button' }, 'Log payment received');
    incBtn.addEventListener('click', async () => {
      const amt = window.prompt('Actual amount received (INR, only real money):');
      const amount = Number(amt);
      if (!amt || !(amount > 0)) return;
      const today = new Date().toISOString().slice(0, 10);
      const income = await api('/api/income', {
        date: today, amount: amount, source: task.title.slice(0, 80),
        client: '', platform: task.target || '', method: 'UPI', status: 'received',
        notes: 'Agent Team task #' + task.id + ' by ' + task.agent,
      });
      await api('/api/agents-team/tasks/' + task.id + '/status', { status: 'done', income_id: income.id });
      msg('Payment logged in Income. Your totals now include real money only.');
      await load();
    });
    actions.appendChild(incBtn);
    card.appendChild(actions);

    if (task.deliverable && openDeliverables.has(task.id)) {
      card.appendChild(el('div', { class: 'wk-deliverable' }, el('pre', null, task.deliverable)));
    }
    wrap.appendChild(card);
  });
}

let currentTasks = [];

async function load() {
  try {
    if (!CSRF) {
      const me = await api('/api/me');
      CSRF = me.csrf || '';
    }
    const data = await api('/api/agents-team');
    TEAM = data.team;
    currentTasks = data.tasks || [];
    renderHero();
    fillKinds();
    renderTasks(currentTasks);
  } catch (e) {
    if (e.message !== 'signed out') msg(e.message, true);
  }
}

async function assign(agent, kind, title, brief, target) {
  return api('/api/agents-team/tasks', { agent: agent, kind: kind, title: title, brief: brief, target: target });
}

async function main() {
  $('wk-kind').addEventListener('change', fillTargets);
  $('wk-refresh').addEventListener('click', load);
  $('wk-form').addEventListener('submit', async (ev) => {
    ev.preventDefault();
    try {
      const t = await assign($('wk-agent').value, $('wk-kind').value, $('wk-title').value.trim(),
        $('wk-brief').value, $('wk-target').value);
      msg('Assigned to ' + t.agent + '. ' +
        (TEAM.worker_on ? 'The background worker will produce it shortly.' : 'Press “Run queued work now” (or turn the worker ON).'));
      $('wk-title').value = '';
      await api('/api/agents-team/run', {});
      await load();
    } catch (e) { msg(e.message, true); }
  });
  $('wk-seed').addEventListener('click', async () => {
    const brief = 'Service: Website design for small businesses\nPrice: \u20B94,999\nAudience: Local shops and startups';
    try {
      await assign('', 'listing', 'Fiverr gig: I will build a small business website', brief, 'fiverr');
      await assign('', 'portfolio_page', 'Portfolio page: Small business websites', brief, 'github_pages');
      await assign('', 'social_pack', '7-day posts: website design for local shops', brief, '');
      msg('3 starter tasks created. Agents are producing the drafts in background - refresh in a minute.');
      await api('/api/agents-team/run', {});
      await load();
    } catch (e) { msg(e.message, true); }
  });
  await load();
  setInterval(() => {
    if (currentTasks.some((t) => t.status === 'queued' || t.status === 'working')) load();
  }, 8000);
}

main();
