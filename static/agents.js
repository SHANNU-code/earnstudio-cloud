'use strict';

/* EarnStudio - Agents Hub page. Reads /api/agents (local, sign-in required). */

const STATUS_LABEL = {
  todo: 'To do', doing: 'Doing', done: 'Done',
  'needs-you': 'Needs you', blocked: 'Blocked', optional: 'Optional',
};
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

function $(id) { return document.getElementById(id); }

function el(tag, attrs, ...kids) {
  const node = document.createElement(tag);
  if (attrs) {
    for (const [k, v] of Object.entries(attrs)) {
      if (v === null || v === undefined || v === false) continue;
      if (k === 'class') node.className = v;
      else if (k === 'text') node.textContent = v;
      else if (k.startsWith('on') && typeof v === 'function') node.addEventListener(k.slice(2), v);
      else node.setAttribute(k, v === true ? '' : String(v));
    }
  }
  for (const kid of kids.flat()) {
    if (kid === null || kid === undefined || kid === false) continue;
    node.appendChild(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  }
  return node;
}

function rupees(n) {
  try { return '₹' + Number(n).toLocaleString('en-IN'); } catch (e) { return '₹' + n; }
}

function niceDate(iso) {
  const parts = String(iso || '').split('-');
  if (parts.length !== 3) return iso || '';
  const m = MONTHS[Number(parts[1]) - 1] || parts[1];
  return Number(parts[2]) + ' ' + m + ' ' + parts[0];
}

let DATA = null;
let ideaFilter = 'all';

function renderHero(data) {
  const meta = data.meta || {};
  const hero = $('ah-hero');
  hero.replaceChildren(
    el('h1', { text: 'Your local assistants — ' + (data.agents || []).length + ' agents ready to help' }),
    el('p', { text: meta.note || '' }),
    el('div', { class: 'ah-goals' },
      (meta.goals || []).map((g) => el('span', { class: 'ah-goal', text: g.title + ': ' + rupees(g.amount_inr) + ' by ' + niceDate(g.by) }))
    ),
    el('p', { class: 'ah-muted', text: 'Last refreshed: ' + (meta.generated_at || '') + ' · Rebuild any time with: python hub.py run' })
  );
}

function taskItem(t) {
  return el('li', null,
    el('div', { class: 'ah-task-head' },
      el('span', { class: 'ah-badge st-' + t.status, text: STATUS_LABEL[t.status] || t.status }),
      el('span', { text: t.title })
    ),
    t.detail ? el('div', { class: 'ah-task-detail', text: t.detail }) : null,
    t.note ? el('div', { class: 'ah-task-detail', text: 'Note: ' + t.note }) : null
  );
}

function renderAgent(a) {
  const c = a.counts || {};
  const total = (a.tasks || []).length;
  const live = a.live || {};
  const card = el('article', { class: 'ah-card' },
    el('div', { class: 'ah-card-top' },
      el('div', { class: 'ah-ico', text: a.icon || '*' }),
      el('div', null,
        el('h3', { text: a.name }),
        el('span', { class: 'ah-badge b-' + a.status, text: a.status }),
        el('p', { class: 'ah-tag', text: a.tagline })
      )
    ),
    el('div', { class: 'ah-progress', title: a.progress + '% done' }, el('span', { style: 'width:' + (a.progress || 0) + '%' })),
    el('div', { class: 'ah-meta' },
      el('span', { text: (c.done || 0) + ' of ' + total + ' tasks done' }),
      el('span', { text: (c['needs-you'] || 0) + ' need you · ' + (c.blocked || 0) + ' blocked' })
    ),
    a.next_action
      ? el('div', { class: 'ah-next' }, el('strong', { text: 'Next action' }), a.next_action.title)
      : null,
    a.description ? el('p', { class: 'ah-desc', text: a.description }) : null,
    (live.available)
      ? el('div', { class: 'ah-live' },
          el('strong', { text: 'Book-Studio catalogue (read-only)' }),
          el('div', { text: live.total_titles + ' titles · ' + live.ready_to_upload + ' ready to upload · ' + live.in_review + ' in review · ' + live.idea + ' ideas' }),
          (live.books_built && live.books_built.length)
            ? el('ul', null, live.books_built.map((b) => el('li', { text: b.sku + ' — ' + b.title + ' (' + b.status.replace('_', ' ') + ')' })))
            : null
        )
      : null,
    el('details', { open: true },
      el('summary', { text: 'Tasks (' + total + ')' }),
      el('ul', { class: 'ah-tasks' }, (a.tasks || []).map(taskItem))
    ),
    (a.guardrails && a.guardrails.length)
      ? el('details', null,
          el('summary', { text: 'Guardrails (' + a.guardrails.length + ')' }),
          el('ul', { class: 'ah-guard' }, a.guardrails.map((g) => el('li', { text: g }))))
      : null
  );
  return card;
}

function renderDelegation(d) {
  return el('div', { class: 'ah-idea ah-del' },
    el('div', { class: 'ah-num', text: String((d.id || '').replace('del-', '') || '·') }),
    el('div', null,
      el('div', { class: 'ah-idea-title', text: d.title || '' }),
      el('div', { class: 'ah-idea-how', text: (d.worker ? 'Worker: ' + d.worker : '') + (d.started ? ' · started ' + d.started : '') }),
      el('div', { class: 'ah-tags' },
        el('span', { class: 'ah-badge st-' + (d.status || 'todo'), text: STATUS_LABEL[d.status] || d.status || 'To do' }),
        d.output ? el('span', { class: 'ah-badge ah-cost', text: d.output }) : null
      )
    ),
    el('div', { class: 'ah-idea-step', text: d.note || '' })
  );
}

function renderDelegations() {
  const box = $('ah-delegations');
  if (!box) return;
  const list = (DATA && DATA.delegations) || [];
  box.replaceChildren(...(list.length ? list.map(renderDelegation) : [el('div', { class: 'ah-idea' }, el('div', null, el('div', { class: 'ah-idea-title', text: 'No delegations yet. Assign a task with: python hub.py delegate --id del-001 --title "..." --worker "..."' })))]));
}

function renderIdea(i) {
  return el('div', { class: 'ah-idea' },
    el('div', { class: 'ah-num', text: String(i.n) }),
    el('div', null,
      el('div', { class: 'ah-idea-title', text: i.title }),
      el('div', { class: 'ah-idea-how', text: i.how }),
      el('div', { class: 'ah-tags' },
        i.recommended ? el('span', { class: 'ah-badge ah-pick', text: 'Recommended pick' }) : null,
        el('span', { class: 'ah-badge ah-fit-' + i.fit, text: i.fit + ' fit' }),
        el('span', { class: 'ah-badge ah-cost', text: i.zero_cost ? 'Zero cost' : 'Needs card' })
      )
    ),
    el('div', { class: 'ah-idea-step', text: i.first_step })
  );
}

function renderIdeas() {
  if (!DATA) return;
  const list = (DATA.ideas || []).filter((i) => {
    if (ideaFilter === 'pick') return i.recommended;
    if (ideaFilter === 'free') return i.zero_cost;
    return true;
  });
  const box = $('ah-ideas');
  box.replaceChildren(...(list.length ? list.map(renderIdea) : [el('div', { class: 'ah-idea' }, el('div', null, el('div', { class: 'ah-idea-title', text: 'Nothing matches this filter.' })))]));
}

function showError(message) {
  const hero = $('ah-hero');
  hero.replaceChildren(
    el('h1', { text: 'Agents Hub' }),
    el('p', { text: message }),
    el('p', null, el('a', { class: 'ah-btn', href: '/', text: 'Go to EarnStudio' }))
  );
}

async function load() {
  try {
    const res = await fetch('/api/agents', { credentials: 'same-origin', headers: { 'Accept': 'application/json' } });
    if (res.status === 401) { window.location.href = '/'; return; }
    const data = await res.json();
    if (!res.ok) throw new Error(data && data.error ? data.error : 'Could not load agents.');
    DATA = data;
    renderHero(data);
    $('ah-agents').replaceChildren(...(data.agents || []).map(renderAgent));
    renderDelegations();
    renderIdeas();
  } catch (err) {
    showError('Could not load the Agent Hub: ' + (err && err.message ? err.message : 'unknown error') + '. Make sure EarnStudio is running and you are signed in.');
  }
}

function init() {
  $('ah-refresh').addEventListener('click', load);
  document.querySelectorAll('#ah-idea-filters .ah-chip').forEach((btn) => {
    btn.addEventListener('click', () => {
      ideaFilter = btn.dataset.filter || 'all';
      document.querySelectorAll('#ah-idea-filters .ah-chip').forEach((b) => b.classList.toggle('ah-chip-on', b === btn));
      renderIdeas();
    });
  });
  load();
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
else init();
