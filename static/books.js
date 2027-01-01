'use strict';

/* EarnStudio - Book Studio page. Reads /api/books (local, sign-in required).
   All catalogue data is inserted with textContent / DOM nodes, never innerHTML. */

const BS_STATUS_LABEL = {
  ready_to_upload: 'Ready to upload',
  in_review: 'In review',
  idea: 'Idea',
};

const BS_STATUS_CLASS = {
  ready_to_upload: 'ready_to_upload',
  in_review: 'in_review',
  idea: 'idea',
};

const BS_FILTERS = {
  all: function () { return true; },
  ready_to_upload: function (s) { return s === 'ready_to_upload'; },
  in_review: function (s) { return s === 'in_review'; },
  idea: function (s) { return s === 'idea'; },
};

const BS_PREVIEW_ALT = {
  'front-cover': 'Front cover',
  'contact-sheet': 'Contact sheet of all pages',
  'etsy-hero': 'Etsy listing hero image',
};

const BS_PREVIEW_LINK = {
  'front-cover': 'Open front cover',
  'contact-sheet': 'Contact sheet (all pages)',
  'etsy-hero': 'Etsy listing hero',
};

let BS_DATA = null;
let bsFilter = 'all';
let bsSearch = '';
let bsLoading = false;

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

function trim(value, max) {
  const s = str(value).replace(/\s+/g, ' ').trim();
  if (s.length <= max) return s;
  return s.slice(0, max - 1).trimEnd() + '\u2026';
}

function price(value) {
  const s = str(value).trim();
  return s ? '$' + s : '\u2014';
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

function statusBadge(status) {
  const key = str(status).trim().toLowerCase();
  const cls = BS_STATUS_CLASS[key] || 'other';
  const label = BS_STATUS_LABEL[key] || (key ? key.replace(/_/g, ' ') : 'unknown');
  return el('span', { class: 'bs-badge bs-st-' + cls, text: label });
}

function previewKey(url) {
  const parts = str(url).split('/');
  return parts[parts.length - 1] || '';
}

function docTitle(name) {
  let base = str(name).replace(/^guides\//, '').replace(/\.md$/i, '');
  base = base.replace(/[-_]+/g, ' ').trim().toLowerCase();
  return base ? base.charAt(0).toUpperCase() + base.slice(1) : str(name);
}

function docPath(name) {
  return str(name).indexOf('guides/') === 0 ? 'bookstudio/' + name : 'bookstudio/docs/' + name;
}

/* ---------------- renderers ---------------- */

function renderHero(data) {
  const counts = data.counts || {};
  const cards = [
    { label: 'Total titles', value: counts.total || 0, cls: 'bs-stat-total' },
    { label: 'Ready to upload', value: counts.ready_to_upload || 0, cls: 'bs-stat-ready' },
    { label: 'In review', value: counts.in_review || 0, cls: 'bs-stat-review' },
    { label: 'Ideas', value: counts.idea || 0, cls: 'bs-stat-idea' },
  ];
  const hero = $('bs-hero');
  hero.replaceChildren(
    el('h1', { text: 'Book Studio \u2014 inside EarnStudio' }),
    el('p', {
      class: 'bs-lead',
      text: 'Book Studio now lives inside EarnStudio. A full copy of its catalogue, docs, code and built books sits in bookstudio\\ of this app, and this page reads it directly \u2014 the old standalone Book-Studio app was retired (a backup is kept in the desktop session archive).',
    }),
    el('div', { class: 'bs-stats' }, cards.map(function (c) {
      return el('div', { class: 'bs-stat ' + c.cls },
        el('div', { class: 'bs-stat-num', text: String(c.value) }),
        el('div', { class: 'bs-stat-label', text: c.label })
      );
    })),
    el('p', { class: 'bs-notice', text: 'KDP upload paused until a phone is available; Etsy listings need your approval.' }),
    el('p', {
      class: 'bs-meta',
      text: 'Source: ' + (str(data.source) || 'bookstudio/CATALOGUE.csv')
        + ' \u00b7 loaded ' + (niceStamp(data.generated_at) || 'just now')
        + (counts.other ? ' \u00b7 ' + counts.other + ' title(s) with another status' : ''),
    })
  );
}

function renderBuiltBook(book) {
  const urls = Array.isArray(book.preview_images) ? book.preview_images : [];
  let coverUrl = '';
  for (const u of urls) {
    if (previewKey(u) === 'front-cover') { coverUrl = u; break; }
  }
  if (!coverUrl && urls.length) coverUrl = urls[0];
  const links = urls.map(function (u) {
    const key = previewKey(u);
    return el('a', {
      class: 'bs-link',
      href: u,
      target: '_blank',
      rel: 'noopener noreferrer',
      text: (BS_PREVIEW_LINK[key] || key || 'Open preview') + ' \u2197',
    });
  });
  const notes = str(book.notes).replace(/\s+/g, ' ').trim();
  return el('article', { class: 'bs-card' },
    coverUrl
      ? el('a', { class: 'bs-cover', href: coverUrl, target: '_blank', rel: 'noopener noreferrer', title: 'Open full-size front cover' },
          el('img', { src: coverUrl, alt: (BS_PREVIEW_ALT['front-cover'] || 'Front cover') + ' of ' + str(book.title), loading: 'lazy', decoding: 'async' }))
      : el('div', { class: 'bs-cover bs-cover-empty' }, el('span', { text: 'No preview image available' })),
    el('div', { class: 'bs-card-body' },
      el('div', { class: 'bs-card-top' },
        el('span', { class: 'bs-sku', text: str(book.sku) || '\u2014' }),
        statusBadge(book.status)
      ),
      el('h3', { class: 'bs-card-title', text: str(book.title) || 'Untitled' }),
      el('p', { class: 'bs-card-tags', text: [str(book.type), str(book.audience)].filter(Boolean).join(' \u00b7 ') || '\u2014' }),
      el('div', { class: 'bs-prices' },
        el('span', { class: 'bs-price' }, el('span', { class: 'bs-price-label', text: 'KDP' }), el('strong', { text: price(book.kdp_price_usd) })),
        el('span', { class: 'bs-price' }, el('span', { class: 'bs-price-label', text: 'Etsy' }), el('strong', { text: price(book.etsy_price_usd) }))
      ),
      notes ? el('p', { class: 'bs-card-notes', text: trim(notes, 170), title: notes }) : null,
      el('div', { class: 'bs-card-foot' },
        el('span', {
          class: 'bs-files',
          text: book.folder_exists
            ? (str(book.folder) || str(book.sku)) + ' \u00b7 ' + (Number(book.file_count) || 0) + ' files in bookstudio\\books'
            : 'No matching folder found under bookstudio\\books',
        }),
        links.length ? el('span', { class: 'bs-links' }, links) : null
      )
    )
  );
}

function renderBuilt(data) {
  const built = Array.isArray(data.built_books) ? data.built_books : [];
  const box = $('bs-built');
  const count = $('bs-built-count');
  if (count) count.textContent = built.length + (built.length === 1 ? ' book' : ' books');
  if (!built.length) {
    box.replaceChildren(el('p', { class: 'bs-empty bs-empty-card', text: 'No titles are marked ready_to_upload or in_review in the catalogue yet.' }));
    return;
  }
  box.replaceChildren.apply(box, built.map(renderBuiltBook));
}

function renderRow(book) {
  const notes = str(book.notes).replace(/\s+/g, ' ').trim();
  const kdp = str(book.kdp_price_usd).trim();
  const etsy = str(book.etsy_price_usd).trim();
  return el('tr', null,
    el('td', { class: 'bs-td-sku' }, el('span', { class: 'bs-sku', text: str(book.sku).trim() || '\u2014' })),
    el('td', { class: 'bs-td-title', text: str(book.title).trim() || '\u2014' }),
    el('td', { text: str(book.type).trim() || '\u2014' }),
    el('td', { text: str(book.audience).trim() || '\u2014' }),
    el('td', null, statusBadge(book.status)),
    el('td', { class: 'bs-num', text: kdp || '\u2014' }),
    el('td', { class: 'bs-num', text: etsy || '\u2014' }),
    el('td', { class: 'bs-td-notes' },
      notes
        ? el('span', { title: notes, text: trim(notes, 90) })
        : el('span', { text: '\u2014' })
    )
  );
}

function filteredBooks() {
  const books = (BS_DATA && Array.isArray(BS_DATA.books)) ? BS_DATA.books : [];
  const matchStatus = BS_FILTERS[bsFilter] || BS_FILTERS.all;
  const q = bsSearch.trim().toLowerCase();
  return books.filter(function (b) {
    if (!matchStatus(str(b.status).trim().toLowerCase())) return false;
    if (!q) return true;
    const hay = ['sku', 'title', 'type', 'audience', 'status', 'notes', 'formats', 'trim', 'agent']
      .map(function (k) { return str(b[k]); }).join(' ').toLowerCase();
    return hay.indexOf(q) !== -1;
  });
}

function renderCatalogue() {
  if (!BS_DATA) return;
  const all = Array.isArray(BS_DATA.books) ? BS_DATA.books : [];
  const list = filteredBooks();
  const tbody = $('bs-rows');
  const empty = $('bs-empty');
  tbody.replaceChildren.apply(tbody, list.map(renderRow));
  if (empty) {
    empty.hidden = list.length > 0;
    if (!list.length) {
      empty.textContent = bsSearch.trim()
        ? 'No titles match "' + bsSearch.trim() + '".'
        : 'No titles match this filter.';
    }
  }
  const count = $('bs-cat-count');
  if (count) {
    count.textContent = list.length === all.length
      ? 'Showing all ' + all.length + ' titles.'
      : 'Showing ' + list.length + ' of ' + all.length + ' titles.';
  }
}

function renderGuides(data) {
  const box = $('bs-guides');
  const docs = Array.isArray(data.docs) ? data.docs : [];
  if (!docs.length) {
    box.replaceChildren(el('li', { class: 'bs-guide bs-guide-empty', text: 'No guide files were found under bookstudio\\docs.' }));
    return;
  }
  box.replaceChildren.apply(box, docs.map(function (file) {
    const name = str(file);
    return el('li', { class: 'bs-guide' },
      el('span', { class: 'bs-guide-title', text: docTitle(name) }),
      el('span', { class: 'bs-guide-file', text: docPath(name) })
    );
  }));
}

function showError(message) {
  const hero = $('bs-hero');
  if (hero) {
    hero.replaceChildren(
      el('h1', { text: 'Book Studio \u2014 inside EarnStudio' }),
      el('p', { class: 'bs-error', text: message }),
      el('p', null, el('a', { class: 'bs-btn', href: '/', text: 'Go to EarnStudio' }))
    );
  }
  ['bs-built', 'bs-guides', 'bs-rows'].forEach(function (id) {
    const node = $(id);
    if (node) node.replaceChildren();
  });
  const empty = $('bs-empty');
  if (empty) empty.hidden = true;
  const builtCount = $('bs-built-count');
  if (builtCount) builtCount.textContent = '';
  const catCount = $('bs-cat-count');
  if (catCount) catCount.textContent = '';
}

/* ---------------- data loading ---------------- */

async function load() {
  if (bsLoading) return;
  bsLoading = true;
  const refresh = $('bs-refresh');
  if (refresh) { refresh.disabled = true; refresh.textContent = 'Refreshing\u2026'; }
  const hero = $('bs-hero');
  if (!BS_DATA && hero) {
    hero.replaceChildren(
      el('h1', { text: 'Book Studio \u2014 inside EarnStudio' }),
      el('p', { class: 'bs-lead', text: 'Loading the Book Studio catalogue\u2026' })
    );
  }
  try {
    const res = await fetch('/api/books', {
      credentials: 'same-origin',
      headers: { 'Accept': 'application/json' },
      cache: 'no-store',
    });
    if (res.status === 401) { window.location.href = '/'; return; }
    let data = null;
    try { data = await res.json(); } catch (e) { data = null; }
    if (!res.ok) {
      throw new Error(data && data.error ? data.error : 'Could not load the Book Studio catalogue.');
    }
    if (!data || typeof data !== 'object') {
      throw new Error('Unexpected response from /api/books.');
    }
    BS_DATA = data;
    renderHero(data);
    renderBuilt(data);
    renderCatalogue();
    renderGuides(data);
  } catch (err) {
    showError('Could not load Book Studio: ' + (err && err.message ? err.message : 'unknown error') + '. Make sure EarnStudio is running and you are signed in.');
  } finally {
    bsLoading = false;
    if (refresh) { refresh.disabled = false; refresh.textContent = 'Refresh'; }
  }
}

function init() {
  const refresh = $('bs-refresh');
  if (refresh) refresh.addEventListener('click', load);
  document.querySelectorAll('#bs-filters .bs-chip').forEach(function (btn) {
    btn.addEventListener('click', function () {
      bsFilter = btn.dataset.filter || 'all';
      document.querySelectorAll('#bs-filters .bs-chip').forEach(function (b) {
        b.classList.toggle('bs-chip-on', b === btn);
      });
      renderCatalogue();
    });
  });
  const search = $('bs-search');
  if (search) {
    search.addEventListener('input', function () {
      bsSearch = search.value || '';
      renderCatalogue();
    });
  }
  load();
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
else init();
