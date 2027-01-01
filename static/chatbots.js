'use strict';

/* EarnStudio - Chatbots page. Reads /api/chatbots (local, sign-in required).
   Every chatbot field is inserted as a DOM text node, never as raw HTML. */

function $(id) { return document.getElementById(id); }

function el(tag, attrs) {
  const node = document.createElement(tag);
  if (attrs) {
    for (const key of Object.keys(attrs)) {
      const value = attrs[key];
      if (value === null || value === undefined || value === false) continue;
      if (key === 'class') node.className = value;
      else if (key === 'text') node.textContent = value;
      else node.setAttribute(key, value === true ? '' : String(value));
    }
  }
  for (let i = 2; i < arguments.length; i++) {
    const kid = arguments[i];
    if (kid === null || kid === undefined || kid === false) continue;
    if (Array.isArray(kid)) {
      for (const sub of kid) {
        if (sub === null || sub === undefined || sub === false) continue;
        node.appendChild(sub instanceof Node ? sub : document.createTextNode(String(sub)));
      }
    } else {
      node.appendChild(kid instanceof Node ? kid : document.createTextNode(String(kid)));
    }
  }
  return node;
}

function str(value) {
  return value === null || value === undefined ? '' : String(value);
}

function niceStamp(iso) {
  const raw = str(iso);
  if (!raw) return '';
  const d = new Date(raw);
  if (isNaN(d.getTime())) return raw;
  try {
    return d.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
  } catch (e) {
    return d.toLocaleString();
  }
}

let CB_DATA = null;

/* ---------------- renderers ---------------- */

function renderHero(data) {
  const list = Array.isArray(data.chatbots) ? data.chatbots : [];
  const totalFaqs = list.reduce(function (sum, cb) { return sum + (Number(cb.faq_count) || 0); }, 0);
  const hero = $('cb-hero');
  hero.replaceChildren(
    el('h1', { text: 'Chatbots \u2014 inside EarnStudio' }),
    el('p', {
      class: 'cb-lead',
      text: 'Automated FAQ assistants generated locally by hub.py. Each chatbot answers only from its own fixed list of real questions \u2014 no fake AI, no network calls, nothing uploaded or posted.',
    }),
    el('div', { class: 'cb-hero-stats' },
      el('span', { class: 'cb-stat', text: list.length + (list.length === 1 ? ' chatbot deployed' : ' chatbots deployed') }),
      el('span', { class: 'cb-stat', text: totalFaqs + (totalFaqs === 1 ? ' FAQ answer' : ' FAQ answers') })
    ),
    el('p', {
      class: 'cb-meta',
      text: 'Source: Anand\\agents\\output\\chatbots\\*\\config.json'
        + (niceStamp(data.generated_at) ? ' \u00b7 loaded ' + niceStamp(data.generated_at) : ''),
    })
  );
  const pill = $('cb-count');
  if (pill) {
    pill.textContent = list.length + (list.length === 1 ? ' chatbot' : ' chatbots');
    pill.hidden = false;
  }
}

function renderEmpty() {
  return el('div', { class: 'cb-empty' },
    el('h3', { text: 'No chatbots deployed yet' }),
    el('p', {
      text: 'Nothing was found in Anand\\agents\\output\\chatbots\\. Create one from the Anand\\agents folder on this PC \u2014 it shows up here as soon as you refresh:',
    }),
    el('pre', {
      class: 'cb-code',
      text: 'python hub.py chatbot --name "Your Business Name" --slug "your-business-name" --faq "Question|Answer" --faq "Another question|Another answer"',
    }),
    el('p', { text: 'Then click Refresh above (or reload this page) to see it listed with an Open chatbot link.' })
  );
}

function renderCard(cb) {
  const slug = str(cb.slug);
  const name = str(cb.name) || slug || 'Unnamed chatbot';
  const count = Number(cb.faq_count) || 0;
  const href = '/chatbot?slug=' + encodeURIComponent(slug);
  return el('article', { class: 'cb-card' },
    el('div', { class: 'cb-card-top' },
      el('div', { class: 'cb-ico', 'aria-hidden': 'true', text: 'C' }),
      el('div', null,
        el('h3', { text: name }),
        el('span', { class: 'cb-slug', text: 'slug: ' + slug }),
        el('div', { class: 'cb-badges' },
          el('span', { class: 'cb-badge cb-badge-faq', text: count + (count === 1 ? ' FAQ' : ' FAQs') }),
          el('span', { class: 'cb-badge cb-badge-kind', text: 'Scripted FAQ assistant' })
        )
      )
    ),
    cb.note ? el('p', { class: 'cb-note', text: str(cb.note) }) : null,
    el('div', { class: 'cb-card-foot' },
      el('span', { class: 'cb-path', text: 'output\\chatbots\\' + slug + '\\' }),
      el('a', { class: 'cb-open', href: href, text: 'Open chatbot \u2192' })
    )
  );
}

function renderList(data) {
  const list = Array.isArray(data.chatbots) ? data.chatbots : [];
  const box = $('cb-list');
  if (!list.length) {
    box.replaceChildren(renderEmpty());
    return;
  }
  box.replaceChildren.apply(box, list.map(renderCard));
}

function showError(message) {
  const hero = $('cb-hero');
  hero.replaceChildren(
    el('h1', { text: 'Chatbots' }),
    el('p', { text: message }),
    el('a', { class: 'cb-btn', href: '/', text: 'Go to EarnStudio' })
  );
  const box = $('cb-list');
  if (box) box.replaceChildren();
  const pill = $('cb-count');
  if (pill) pill.hidden = true;
}

async function load() {
  try {
    const res = await fetch('/api/chatbots', {
      credentials: 'same-origin',
      headers: { 'Accept': 'application/json' },
    });
    if (res.status === 401) { window.location.href = '/'; return; }
    const data = await res.json();
    if (!res.ok) throw new Error(data && data.error ? data.error : 'Could not load chatbots.');
    CB_DATA = data;
    renderHero(data);
    renderList(data);
  } catch (err) {
    showError('Could not load the chatbots: ' + (err && err.message ? err.message : 'unknown error') + '. Make sure EarnStudio is running and you are signed in.');
  }
}

function init() {
  const refresh = $('cb-refresh');
  if (refresh) refresh.addEventListener('click', load);
  load();
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
else init();
