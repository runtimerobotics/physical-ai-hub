// Physical AI Timeline: loads data/timeline.json and renders timeline, list and funding views.
const CATS = {
  publication: { label: 'Publication', glyph: '■' },
  software:    { label: 'Software', glyph: '◆' },
  robot:       { label: 'Robot', glyph: '●' },
  company:     { label: 'Company', glyph: '▲' },
  funding:     { label: 'Funding', glyph: '$' },
  event:       { label: 'Event', glyph: '★' },
};
const ERAS = [
  ['era-foundations', 'Foundations', 1940, 1980],
  ['era-industrial', 'Industrial & behaviour-based', 1980, 2000],
  ['era-probabilistic', 'Probabilistic & field robotics', 2000, 2012],
  ['era-deep', 'Deep learning', 2012, 2022],
  ['era-foundation', 'Foundation models & humanoids', 2022, 2028],
];
const VIEWS = ['timeline', 'list', 'funding'];
const NARROW = window.matchMedia('(max-width: 700px)');

const $ = (s) => document.querySelector(s);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

let DATA = [];
let BY_ID = new Map();
let YEARS = [1940, 2030];
let state;
let filtered = [];
let timeline = null;
let tlItems = null;
let tlGroups = null;
let listSort = { key: 'date', dir: 1 };

const toDate = (e) => {
  const [y, m = 1, d = 1] = e.date.split('-').map(Number);
  const dt = new Date(2000, m - 1, d);
  dt.setFullYear(y);
  return dt;
};
const fmtDate = (e) => {
  const opts = { year: 'numeric' };
  if (e.date_precision !== 'year') opts.month = 'short';
  if (e.date_precision === 'day') opts.day = 'numeric';
  return e._date.toLocaleDateString('en-GB', opts);
};
const fmtMoney = (f) => {
  if (!f || f.amount == null) return 'Undisclosed';
  const n = f.amount;
  const sym = f.currency === 'USD' ? '$' : f.currency + ' ';
  return n >= 1e9 ? `${sym}${+(n / 1e9).toFixed(2)}B` : `${sym}${+(n / 1e6).toFixed(1)}M`;
};

function defaultState() {
  return { view: NARROW.matches ? 'list' : 'timeline', q: '', cats: new Set(Object.keys(CATS)), tag: '', from: YEARS[0], to: YEARS[1], key: false, item: '' };
}

// URL hash <-> state. Forms: #/timeline?q=..&cats=a,b&tag=..&from=..&to=..&key=1&item=id  or  #/item/<id>
function parseHash() {
  const s = defaultState();
  const h = decodeURIComponent(location.hash.replace(/^#\/?/, ''));
  if (h.startsWith('item/')) { s.item = h.slice(5); return s; }
  const [view, query = ''] = h.split('?');
  if (VIEWS.includes(view)) s.view = view;
  const p = new URLSearchParams(query);
  if (p.has('q')) s.q = p.get('q');
  if (p.has('cats')) s.cats = new Set(p.get('cats').split(',').filter((c) => c in CATS));
  if (p.has('tag')) s.tag = p.get('tag');
  if (p.has('from')) s.from = +p.get('from') || s.from;
  if (p.has('to')) s.to = +p.get('to') || s.to;
  s.key = p.get('key') === '1';
  if (p.has('item')) s.item = p.get('item');
  return s;
}
function hashFor(s) {
  const d = defaultState();
  const p = new URLSearchParams();
  if (s.q) p.set('q', s.q);
  if (s.cats.size !== d.cats.size) p.set('cats', [...s.cats].join(','));
  if (s.tag) p.set('tag', s.tag);
  if (s.from !== d.from) p.set('from', s.from);
  if (s.to !== d.to) p.set('to', s.to);
  if (s.key) p.set('key', '1');
  if (s.item) p.set('item', s.item);
  const qs = p.toString();
  return `#/${s.view}${qs ? '?' + qs : ''}`;
}
function commit({ push = false } = {}) {
  const h = hashFor(state);
  if (h !== location.hash) history[push ? 'pushState' : 'replaceState'](null, '', h);
  render();
}

function matches(e, ignoreCat = false) {
  if (!ignoreCat && !state.cats.has(e.category)) return false;
  if (state.tag && !e.tags.includes(state.tag)) return false;
  const y = e._date.getFullYear();
  if (y < state.from || y > state.to) return false;
  if (state.key && e.significance !== 3) return false;
  if (state.q) return e._text.includes(state.q.toLowerCase());
  return true;
}

// ---------- controls ----------
function buildControls() {
  $('#cats').innerHTML = Object.entries(CATS).map(([k, c]) =>
    `<button type="button" class="chip cat-${k}" data-cat="${k}" aria-pressed="true"><span class="glyph" aria-hidden="true">${c.glyph}</span>${c.label}</button>`).join('');
  $('#cats').addEventListener('click', (ev) => {
    const b = ev.target.closest('[data-cat]');
    if (!b) return;
    const c = b.dataset.cat;
    state.cats.has(c) ? state.cats.delete(c) : state.cats.add(c);
    commit();
  });

  const counts = {};
  DATA.forEach((e) => e.tags.forEach((t) => (counts[t] = (counts[t] || 0) + 1)));
  $('#tag').insertAdjacentHTML('beforeend', Object.keys(counts).sort()
    .map((t) => `<option value="${esc(t)}">${esc(t)} (${counts[t]})</option>`).join(''));

  for (const id of ['from', 'to']) { $('#' + id).min = YEARS[0]; $('#' + id).max = YEARS[1]; }
  $('#q').addEventListener('input', (ev) => { state.q = ev.target.value.trim(); commit(); });
  $('#tag').addEventListener('change', (ev) => { state.tag = ev.target.value; commit(); });
  $('#from').addEventListener('change', (ev) => { state.from = clampYear(ev.target.value, YEARS[0]); commit(); });
  $('#to').addEventListener('change', (ev) => { state.to = clampYear(ev.target.value, YEARS[1]); commit(); });
  $('#key').addEventListener('change', (ev) => { state.key = ev.target.checked; commit(); });
  $('#reset').addEventListener('click', () => { state = { ...defaultState(), view: state.view }; commit(); });

  document.querySelector('.views').addEventListener('click', (ev) => {
    const a = ev.target.closest('[data-view]');
    if (!a) return;
    ev.preventDefault();
    state.view = a.dataset.view;
    commit({ push: true });
  });

  document.querySelectorAll('#view-list th[data-sort] button').forEach((b) => b.addEventListener('click', () => {
    const key = b.parentElement.dataset.sort;
    listSort = { key, dir: listSort.key === key ? -listSort.dir : 1 };
    render();
  }));
  $('#list-body').addEventListener('click', onOpenClick);
  $('#funding-body').addEventListener('click', onOpenClick);
  $('#funding-chart').addEventListener('click', (ev) => {
    const bar = ev.target.closest('[data-year]');
    if (bar) { state.from = state.to = +bar.dataset.year; state.view = 'list'; state.cats = new Set(['funding']); commit({ push: true }); }
  });

  $('#detail-close').addEventListener('click', closeDetail);
  document.addEventListener('keydown', (ev) => { if (ev.key === 'Escape' && state.item) closeDetail(); });
  $('#detail').addEventListener('click', (ev) => {
    const t = ev.target.closest('[data-tag]');
    if (t) { state.tag = t.dataset.tag; state.item = ''; commit(); }
    const c = ev.target.closest('[data-copy]');
    if (c) navigator.clipboard?.writeText(c.dataset.copy).then(() => { c.textContent = 'Link copied'; });
  });
}
function clampYear(v, fallback) {
  const n = parseInt(v, 10);
  return Number.isFinite(n) ? Math.min(YEARS[1], Math.max(YEARS[0], n)) : fallback;
}
function onOpenClick(ev) {
  const b = ev.target.closest('[data-open]');
  if (b) openItem(b.dataset.open);
}
function openItem(id) {
  if (!BY_ID.has(id)) return;
  state.item = id;
  commit({ push: true });
}
function closeDetail() {
  state.item = '';
  commit();
  (state.view === 'timeline' ? $('#timeline') : $('#main')).focus?.();
}

function syncControls() {
  $('#q').value !== state.q && ($('#q').value = state.q);
  $('#tag').value = state.tag;
  $('#from').value = state.from;
  $('#to').value = state.to;
  $('#key').checked = state.key;
  document.querySelectorAll('#cats [data-cat]').forEach((b) => b.setAttribute('aria-pressed', state.cats.has(b.dataset.cat)));
  document.querySelectorAll('.views [data-view]').forEach((a) => a.toggleAttribute('aria-current', a.dataset.view === state.view));
}

// ---------- render ----------
function render() {
  syncControls();
  filtered = DATA.filter((e) => matches(e));
  const per = Object.keys(CATS).map((k) => `${CATS[k].label}: ${filtered.filter((e) => e.category === k).length}`).join(' · ');
  const years = filtered.length ? `${filtered[0]._date.getFullYear()}–${filtered[filtered.length - 1]._date.getFullYear()}` : '–';
  $('#stats').textContent = `${filtered.length} of ${DATA.length} entries, ${years}. ${per}`;

  for (const v of VIEWS) $('#view-' + v).hidden = v !== state.view;
  if (state.view === 'timeline') renderTimeline();
  if (state.view === 'list') renderList();
  if (state.view === 'funding') renderFunding();
  renderDetail();
}

function renderTimeline() {
  if (!window.vis) {
    $('#timeline').innerHTML = '<p class="hint">The timeline library could not load. Use the <a href="#/list">List view</a> instead.</p>';
    return;
  }
  if (!timeline) {
    tlItems = new vis.DataSet();
    tlGroups = new vis.DataSet(Object.entries(CATS).map(([k, c], i) => ({
      id: k, order: i, className: `cat-${k}`,
      content: `<span class="glyph" aria-hidden="true">${c.glyph}</span> ${c.label}`,
    })));
    timeline = new vis.Timeline($('#timeline'), tlItems, tlGroups, {
      min: new Date(1940, 0, 1), max: new Date(2028, 0, 1),
      start: new Date(1945, 0, 1), end: new Date(2027, 0, 1),
      zoomMin: 1000 * 60 * 60 * 24 * 60, // about 2 months
      stack: true, cluster: { maxItems: 2, titleTemplate: '{count} entries: double-click to zoom', showStipes: false, fitOnDoubleClick: true },
      groupOrder: 'order', orientation: 'top', margin: { item: { horizontal: 4, vertical: 4 } },
      height: '620px', verticalScroll: true, zoomKey: '', tooltip: { followMouse: true, overflowMethod: 'cap' },
    });
    timeline.on('select', ({ items }) => { if (items[0] && BY_ID.has(items[0])) openItem(items[0]); });
    $('#timeline').addEventListener('keydown', onTimelineKey);
  }
  tlGroups.update(Object.keys(CATS).map((k) => ({ id: k, visible: state.cats.has(k) })));
  tlItems.clear();
  tlItems.add(ERAS.map(([id, name, a, b]) => ({
    id, type: 'background', className: id, content: `<span class="era-label">${name}</span>`,
    start: new Date(a, 0, 1), end: new Date(b, 0, 1),
  })));
  tlItems.add(filtered.map((e) => ({
    id: e.id, group: e.category, start: e._date, type: 'point',
    className: `cat-${e.category} sig-${e.significance}`,
    content: `<span class="glyph" aria-hidden="true">${CATS[e.category].glyph}</span>${esc(e.title)}`,
    title: `${esc(fmtDate(e))}: ${esc(e.title)}`,
  })));
  if (state.item && BY_ID.has(state.item)) selectOnTimeline(BY_ID.get(state.item), false);
  else timeline.setSelection([]);
}
// select and pan to an entry without changing the zoom level (focus:true would zoom all the way in on a point)
function selectOnTimeline(e, animate) {
  timeline.setSelection(e.id);
  const { start, end } = timeline.getWindow();
  if (e._date < start || e._date > end) timeline.moveTo(e._date, { animation: animate });
}
function onTimelineKey(ev) {
  if (!filtered.length) return;
  const cur = timeline.getSelection()[0] || state.item;
  let i = filtered.findIndex((e) => e.id === cur);
  if (ev.key === 'ArrowRight' || ev.key === 'ArrowLeft') {
    ev.preventDefault();
    i = i < 0 ? 0 : Math.min(filtered.length - 1, Math.max(0, i + (ev.key === 'ArrowRight' ? 1 : -1)));
    const e = filtered[i];
    selectOnTimeline(e, { duration: 200 });
    $('#tl-announce').textContent = `${fmtDate(e)}: ${e.title} (${CATS[e.category].label}). Press Enter to open.`;
  } else if (ev.key === 'Enter' && cur && BY_ID.has(cur)) {
    openItem(cur);
  }
}

function renderList() {
  const keyFn = {
    date: (e) => e._date.getTime(), title: (e) => e.title.toLowerCase(),
    category: (e) => e.category, org: (e) => (e.organizations[0] || '').toLowerCase(),
  }[listSort.key];
  const rows = [...filtered].sort((a, b) => (keyFn(a) > keyFn(b) ? 1 : keyFn(a) < keyFn(b) ? -1 : 0) * listSort.dir);
  document.querySelectorAll('#view-list th[data-sort]').forEach((th) =>
    th.setAttribute('aria-sort', th.dataset.sort === listSort.key ? (listSort.dir > 0 ? 'ascending' : 'descending') : 'none'));
  $('#list-body').innerHTML = rows.length ? rows.map((e) => `
    <tr class="cat-${e.category}">
      <td class="date">${esc(fmtDate(e))}</td>
      <td><button type="button" class="linklike" data-open="${e.id}">${esc(e.title)}</button>${e.significance === 3 ? ' <span class="key" title="Key milestone">key</span>' : ''}</td>
      <td><span class="badge cat-${e.category}"><span class="glyph" aria-hidden="true">${CATS[e.category].glyph}</span>${CATS[e.category].label}</span></td>
      <td>${esc(e.organizations.join(', '))}</td>
    </tr>`).join('') : '<tr><td colspan="4">No entries match these filters.</td></tr>';
}

function renderFunding() {
  const deals = DATA.filter((e) => e.category === 'funding' && matches(e, true));
  const byYear = new Map();
  deals.forEach((e) => {
    if (e.funding?.amount == null || e.funding.completed === false) return; // deals that never closed don't count
    const y = e._date.getFullYear();
    byYear.set(y, (byYear.get(y) || 0) + e.funding.amount);
  });
  const ys = [...byYear.keys()].sort((a, b) => a - b);
  const chart = $('#funding-chart');
  if (!ys.length) {
    chart.innerHTML = '<p class="hint">No disclosed deals match these filters.</p>';
  } else {
    const years = [];
    for (let y = ys[0]; y <= ys[ys.length - 1]; y++) years.push(y);
    const max = Math.max(...byYear.values());
    const W = 900, H = 300, pad = { l: 60, b: 30, t: 20 }, bw = (W - pad.l) / years.length;
    const yTicks = [0, 0.25, 0.5, 0.75, 1].map((f) => f * max);
    chart.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Bar chart of disclosed funding per year">
      ${yTicks.map((v) => { const y = H - pad.b - (v / max) * (H - pad.b - pad.t); return `<line class="grid" x1="${pad.l}" x2="${W}" y1="${y}" y2="${y}"/><text class="tick" x="${pad.l - 6}" y="${y + 4}" text-anchor="end">${fmtMoney({ amount: v, currency: 'USD' })}</text>`; }).join('')}
      ${years.map((y, i) => {
        const v = byYear.get(y) || 0, h = (v / max) * (H - pad.b - pad.t), x = pad.l + i * bw;
        const label = years.length > 16 && i % 2 ? '' : `<text class="tick" x="${x + bw / 2}" y="${H - 10}" text-anchor="middle">${y}</text>`;
        return (v ? `<rect class="bar" data-year="${y}" tabindex="0" x="${x + bw * 0.15}" y="${H - pad.b - h}" width="${bw * 0.7}" height="${h}"><title>${y}: ${fmtMoney({ amount: v, currency: 'USD' })}. Click to list these deals.</title></rect>` : '') + label;
      }).join('')}
    </svg>`;
  }
  $('#funding-body').innerHTML = deals.length ? deals.map((e) => `
    <tr><td class="date">${esc(fmtDate(e))}</td>
      <td><button type="button" class="linklike" data-open="${e.id}">${esc(e.title)}</button></td>
      <td>${esc(e.funding?.round || '')}${e.funding?.completed === false ? ' · not in totals' : ''}</td><td class="num">${esc(fmtMoney(e.funding))}</td></tr>`).join('')
    : '<tr><td colspan="4">No deals match these filters.</td></tr>';
}

function renderDetail() {
  const panel = $('#detail');
  const e = BY_ID.get(state.item);
  if (!e) { panel.hidden = true; return; }
  const wasHidden = panel.hidden;
  const share = `${location.href.split('#')[0]}#/item/${e.id}`;
  const f = e.funding;
  $('#detail-body').innerHTML = `
    <p class="meta"><span class="badge cat-${e.category}"><span class="glyph" aria-hidden="true">${CATS[e.category].glyph}</span>${CATS[e.category].label}</span>
      <time datetime="${e.date}">${esc(fmtDate(e))}</time>${e.significance === 3 ? ' <span class="key">key milestone</span>' : ''}</p>
    <h2 id="detail-title">${esc(e.title)}</h2>
    <p>${esc(e.summary)}</p>
    ${f ? `<dl class="funding"><dt>Amount</dt><dd>${esc(fmtMoney(f))}</dd><dt>Round</dt><dd>${esc(f.round || '')}</dd>${f.investors?.length ? `<dt>Investors</dt><dd>${esc(f.investors.join(', '))}</dd>` : ''}</dl>` : ''}
    ${e.organizations.length ? `<h3>Organizations</h3><p>${esc(e.organizations.join(', '))}</p>` : ''}
    ${e.people.length ? `<h3>People</h3><p>${esc(e.people.join(', '))}</p>` : ''}
    <h3>Sources</h3>
    <ul class="links">${e.links.map((l) => `<li><a href="${esc(l.url)}" target="_blank" rel="noopener noreferrer">${esc(l.label)}</a></li>`).join('')}</ul>
    ${e.tags.length ? `<h3>Tags</h3><p class="tags">${e.tags.map((t) => `<button type="button" class="tag" data-tag="${esc(t)}">${esc(t)}</button>`).join('')}</p>` : ''}
    <p><button type="button" class="ghost" data-copy="${esc(share)}">Copy link to this entry</button></p>`;
  panel.hidden = false;
  if (wasHidden) $('#detail-close').focus();
}

// ---------- boot ----------
async function main() {
  try {
    const res = await fetch('data/timeline.json');
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    DATA = await res.json();
  } catch (err) {
    $('#main').innerHTML = `<p class="hint">Could not load data/timeline.json (${esc(err.message)}). If you opened the file directly, serve the folder with <code>python3 -m http.server</code>.</p>`;
    return;
  }
  DATA.forEach((e) => {
    e._date = toDate(e);
    e._text = [e.title, e.summary, ...e.organizations, ...e.people, ...e.tags].join(' ').toLowerCase();
  });
  DATA.sort((a, b) => a._date - b._date);
  BY_ID = new Map(DATA.map((e) => [e.id, e]));
  YEARS = [Math.min(1940, DATA[0]._date.getFullYear()), new Date().getFullYear()];
  buildControls();
  const route = () => { state = parseHash(); render(); };
  window.addEventListener('hashchange', route);
  window.addEventListener('popstate', route);
  route();
}
main();
