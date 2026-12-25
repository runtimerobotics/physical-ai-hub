// Physical AI Hub: loads data/timeline.json and renders the story, list and funding views,
// plus news and jobs from data/news.json and data/jobs.json (refreshed daily by scripts/update_feeds.py).
const ICON = {
  publication: '<path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z"/><path d="M14 3v6h6M8 13h8M8 17h5"/>',
  software: '<path d="m8 8-4 4 4 4M16 8l4 4-4 4M14 5l-4 14"/>',
  robot: '<rect x="5" y="8" width="14" height="11" rx="3"/><path d="M12 8V5M9.5 13h.01M14.5 13h.01M9.5 16h5"/><circle cx="12" cy="3.6" r="1.2"/>',
  company: '<path d="M3 21h18M5 21V8l7-4 7 4v13M9 11h1M14 11h1M9 15h1M14 15h1"/>',
  funding: '<circle cx="12" cy="12" r="9"/><path d="M15 9.5c-.5-1-1.6-1.5-3-1.5-1.7 0-3 .8-3 2s1.3 1.8 3 2 3 .9 3 2.1-1.3 1.9-3 1.9c-1.4 0-2.6-.5-3-1.5M12 6.5v11"/>',
  event: '<path d="M5 21V4M5 4h12l-2.5 4L17 12H5"/>',
};
const CATS = {
  publication: 'Paper', software: 'Software', robot: 'Robot', company: 'Company', funding: 'Funding', event: 'Event',
};
const ERAS = [
  { id: 'foundations', n: '01', name: 'Foundations', label: '1948–1979', from: 0, to: 1979,
    intro: 'Cybernetics gives machines feedback, Unimate takes a job at General Motors, and Shakey becomes the first robot to reason about its own actions.' },
  { id: 'behaviour', n: '02', name: 'Industry & behaviour', label: '1980–1999', from: 1980, to: 1999,
    intro: 'Robot arms fill factories, while Rodney Brooks argues that intelligence comes from acting in the world rather than planning about it. Robots reach Mars and living rooms.' },
  { id: 'probabilistic', n: '03', name: 'Probabilistic robots', label: '2000–2011', from: 2000, to: 2011,
    intro: 'Robots learn to live with uncertainty. Particle filters and SLAM carry Stanley across the desert, the Roomba sells by the million, and ROS gives the field a common language.' },
  { id: 'deep', n: '04', name: 'Deep learning meets robots', label: '2012–2021', from: 2012, to: 2021,
    intro: 'AlexNet and DQN show what neural networks can do. Robots start to learn grasping, walking and dexterity from data and from simulation at massive scale.' },
  { id: 'foundation', n: '05', name: 'Foundation models & humanoids', label: '2022–today', from: 2022, to: 9999,
    intro: 'Language models plan for robots, vision-language-action models drive them, and humanoid companies raise billions. "Physical AI" becomes the name of the field.' },
];
const TITLE = document.title;
// Placeholder tint for a news picture that fails to load.
const THUMB_TINT = { 'Humanoids Daily': '--c-robot', 'The Robot Report': '--c-robot', 'IEEE Spectrum': '--c-event', TechCrunch: '--c-funding', 'NVIDIA Blog': '--c-software' };
const VIEWS = ['home', 'story', 'list', 'funding', 'news', 'papers', 'jobs', 'robots', 'companies', 'models', 'events', 'community'];
const TIMELINE_VIEWS = ['story', 'list', 'funding']; // drawn from data/timeline.json and share the toolbar
const FIRST_YEAR = 1948;
const REDUCED = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

const $ = (s) => document.querySelector(s);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const icon = (k) => `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true">${ICON[k]}</svg>`;
const yr = (e) => e._date.getFullYear();
// attribution line required by the CC licences of the Wikimedia Commons images
const credit = (img) => `Image: <a href="${esc(img.source)}" target="_blank" rel="noopener noreferrer">${esc(img.credit)}</a>, ${
  img.license_url ? `<a href="${esc(img.license_url)}" target="_blank" rel="noopener noreferrer">${esc(img.license)}</a>` : esc(img.license)}`;
const eraOf = (y) => ERAS.find((er) => y >= er.from && y <= er.to);
const REPO = 'https://github.com/runtimerobotics/physical-ai-hub';
// opens a pre-filled GitHub issue, so readers can send corrections with a source
const report = (kind, name) => `<a class="report" href="${esc(`${REPO}/issues/new?template=correction.yml&title=${encodeURIComponent(`Correction: ${name}`)}&page=${
  encodeURIComponent(`${kind}: ${name} (${location.href})`)}`)}" target="_blank" rel="noopener noreferrer">Report a mistake ↗</a>`;
// static copy of an entry built at deploy by scripts/build_pages.py: shares with a proper preview and is what search engines index
const entryPage = (id) => `${location.origin}${location.pathname.replace(/[^/]*$/, '')}e/${id}.html`;

function saveItem(label, title, href) {
  return `<button type="button" class="hub-save" data-save-card="${esc(label)}" data-save-title="${esc(title)}" data-save-url="${esc(href)}">Save</button>`;
}
let DATA = [];
let BY_ID = new Map();
let YEARS = [1940, 2030];
let state;
let filtered = [];
let listSort = { key: 'date', dir: -1 };
let observers = [];
let loadError = ''; // set when data/timeline.json cannot be read; the other tabs still work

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
const usdTotal = f => !f || f.completed === false ? 0 : (f.currency === 'USD' ? f.amount : f.usd_equivalent) || 0;
const fmtMoney = (f) => {
  if (f?.display_amount) return f.display_amount;
  if (!f || f.amount == null) return 'Undisclosed';
  const n = f.amount;
  const sym = f.currency === 'USD' ? '$' : f.currency + ' ';
  return n >= 1e9 ? `${sym}${+(n / 1e9).toFixed(2)}B` : `${sym}${+(n / 1e6).toFixed(1)}M`;
};

function defaultState() {
  return { view: 'home', q: '', cats: new Set(Object.keys(CATS)), tag: '', from: YEARS[0], to: YEARS[1], key: false, item: '', order: 'new', paperOrder: 'new', older: false };
}

// URL hash <-> state. Forms: #/story?q=..&cats=a,b&tag=..&from=..&to=..&key=1&item=id  or  #/item/<id>
function parseHash() {
  const s = defaultState();
  const h = location.hash.replace(/^#\/?/, '');
  if (h.startsWith('item/')) {
    s.view = 'story';
    s.item = h.slice(5);
    try { s.item = decodeURIComponent(s.item); } catch { /* a stray % stays as typed */ }
    return s;
  }
  let [view, query = ''] = h.split('?');
  if (view === 'timeline') view = 'story'; // links from the first version of the site
  if (VIEWS.includes(view)) s.view = view;
  const p = new URLSearchParams(query);
  if (p.has('q')) s.q = p.get('q');
  const cats = (p.get('cats') || '').split(',').filter((c) => c in CATS);
  if (cats.length || p.get('cats') === '') s.cats = new Set(cats); // cats= means every category is switched off
  if (DATA.some((e) => e.tags.includes(p.get('tag')))) s.tag = p.get('tag');
  setYears(s, clampYear(p.get('from'), s.from), clampYear(p.get('to'), s.to));
  s.key = p.get('key') === '1';
  if (p.get('order') === 'old') s.order = 'old';
  if (p.get('sort') === 'old') s.paperOrder = 'old';
  s.older = s.view === 'news' && p.get('page') === 'older';
  if (p.has('item')) s.item = p.get('item');
  return s;
}
function hashFor(s) {
  const d = defaultState();
  const p = new URLSearchParams();
  if (TIMELINE_VIEWS.includes(s.view)) { // the other tabs have their own filters
    if (s.q) p.set('q', s.q);
    if (s.cats.size !== d.cats.size) p.set('cats', [...s.cats].join(','));
    if (s.tag) p.set('tag', s.tag);
    if (s.from !== d.from) p.set('from', s.from);
    if (s.to !== d.to) p.set('to', s.to);
    if (s.key) p.set('key', '1');
    if (s.order !== d.order) p.set('order', s.order);
  }
  if (s.view === 'papers' && s.paperOrder !== d.paperOrder) p.set('sort', s.paperOrder);
  if (s.view === 'news' && s.older) p.set('page', 'older');
  if (s.item) p.set('item', s.item);
  const qs = p.toString();
  return `#/${s.view}${qs ? '?' + qs : ''}`;
}
// detailOnly: only the open entry changed, so keep the rendered story (and its scroll position) as it is
function commit({ push = false, detailOnly = false } = {}) {
  const h = hashFor(state);
  // "back" remembers the page an entry was opened from, so closing the entry can step back to it
  if (h !== location.hash) push ? history.pushState({ back: location.hash }, '', h) : history.replaceState(history.state, '', h);
  detailOnly ? renderDetail() : render();
}

function matches(e, ignoreCat = false) {
  if (!ignoreCat && !state.cats.has(e.category)) return false;
  if (state.tag && !e.tags.includes(state.tag)) return false;
  const y = yr(e);
  if (y < state.from || y > state.to) return false;
  if (state.key && e.significance !== 3) return false;
  const org = /^"(.+)"$/.exec(state.q)?.[1].toLowerCase(); // a quoted name is a whole organization: "Embo" is not "embodied"
  if (org) return e.organizations.some((o) => o.toLowerCase() === org);
  if (state.q) return e._text.includes(state.q.toLowerCase());
  return true;
}

// ---------- controls ----------
// Runs fn once the reader pauses, so slow phones do not redraw a long list for every letter.
const afterTyping = (fn) => { let timer; return () => { clearTimeout(timer); timer = setTimeout(fn, 150); }; };
function buildControls() {
  $('#cats').innerHTML = Object.entries(CATS).map(([k, label]) =>
    `<button type="button" class="chip cat-${k}" data-cat="${k}" aria-pressed="true">${icon(k)}${label}</button>`).join('');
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
  const commitSoon = afterTyping(() => commit());
  $('#q').addEventListener('input', (ev) => { state.q = ev.target.value.trim(); commitSoon(); });
  $('#tag').addEventListener('change', (ev) => { state.tag = ev.target.value; commit(); });
  $('#from').addEventListener('change', (ev) => { setYears(state, clampYear(ev.target.value, YEARS[0]), state.to); commit(); });
  $('#to').addEventListener('change', (ev) => { setYears(state, state.from, clampYear(ev.target.value, YEARS[1])); commit(); });
  $('#key').addEventListener('change', (ev) => { state.key = ev.target.checked; commit(); });
  $('#reset').addEventListener('click', () => { state = { ...defaultState(), view: state.view }; commit(); });

  document.querySelector('.mode-switch').addEventListener('click', (ev) => {
    const a = ev.target.closest('a[data-mode]');
    if (!a || newTab(ev)) return;
    ev.preventDefault();
    state.view = a.dataset.mode;
    commit({ push: true });
  });
  document.querySelector('.views').addEventListener('click', (ev) => {
    const a = ev.target.closest('a[data-view]'); // body also carries data-view, so match only the nav links
    if (!a || newTab(ev)) return;
    ev.preventDefault();
    state.view = a.dataset.view;
    state.older = false;
    state.item = '';
    commit({ push: true });
    window.scrollTo(0, 0); // after the new page is recorded, so Back finds the old reading position
    focusHeading();
  });

  $('#view-home').addEventListener('click', (ev) => {
    const a = ev.target.closest('a[data-home-view]');
    if (!a || newTab(ev)) return;
    ev.preventDefault();
    state.view = a.dataset.homeView;
    state.item = '';
    commit({ push: true });
    window.scrollTo(0, 0);
    focusHeading();
  });

  // Only actual milestone years are offered, grouped by era.
  const years = [...new Set(DATA.map(yr))].sort((a, b) => b - a);
  $('#era-jump').insertAdjacentHTML('beforeend', [...ERAS].reverse().map((er) => {
    const entries = years.filter((y) => y >= er.from && y <= er.to);
    return entries.length ? `<optgroup label="${esc(er.name)}">${entries.map((y) => `<option value="${y}">${y}</option>`).join('')}</optgroup>` : '';
  }).join(''));
  $('#order').addEventListener('change', (ev) => {
    const v = ev.target.value;
    if (v === 'new' || v === 'old') { state.order = v; listSort.key = 'date'; } else listSort = { key: v, dir: 1 };
    commit();
  });
  $('#era-jump').addEventListener('change', (ev) => { if (ev.target.value) jumpToYear(+ev.target.value); ev.target.value = ''; });

  $('#ov-bars').addEventListener('click', (ev) => {
    const b = ev.target.closest('[data-year]');
    if (b) jumpToYear(+b.dataset.year);
  });

  // a click anywhere on a card opens it, except on its source links
  $('#story').addEventListener('click', (ev) => {
    if (ev.target.closest('a')) return;
    const card = ev.target.closest('[data-id]');
    if (card) openItem(card.dataset.id);
  });

  document.querySelectorAll('#view-list th[data-sort] button').forEach((b) => b.addEventListener('click', () => {
    const key = b.parentElement.dataset.sort;
    if (key === 'date') {  // date order is shared with the story
      if (listSort.key === 'date') state.order = state.order === 'new' ? 'old' : 'new';
      listSort.key = 'date';
      commit();
      return;
    }
    listSort = { key, dir: listSort.key === key ? -listSort.dir : 1 };
    render();
  }));
  $('#list-body').addEventListener('click', onOpenClick);
  $('#funding-body').addEventListener('click', onOpenClick);
  $('#funding-tl').addEventListener('click', onOpenClick);
  document.querySelector('#view-funding .view-switch').addEventListener('click', (ev) => {
    const b = ev.target.closest('[data-funding-view]');
    if (!b) return;
    document.querySelectorAll('[data-funding-view]').forEach((x) => x.setAttribute('aria-pressed', x === b));
    renderFunding();
  });
  const openYear = (ev) => {
    const bar = ev.target.closest('[data-year]');
    if (!bar || (ev.type === 'keydown' && ev.key !== 'Enter' && ev.key !== ' ')) return;
    ev.preventDefault();
    jumpToYear(+bar.dataset.year);
  };
  $('#funding-chart').addEventListener('click', openYear);
  $('#funding-chart').addEventListener('keydown', openYear);

  $('#detail-close').addEventListener('click', closeDetail);
  document.addEventListener('keydown', (ev) => {
    if (ev.key !== 'Escape') return;
    const more = $('.more');
    if (more.open) { more.open = false; more.querySelector('summary').focus(); } else if (state.item) closeDetail();
  });
  window.addEventListener('resize', holdPage);
  $('#detail').addEventListener('click', (ev) => {
    const t = ev.target.closest('[data-tag]');
    if (t) { state.tag = t.dataset.tag; state.item = ''; commit(); $('#main').focus(); }
    const c = ev.target.closest('[data-copy]');
    if (!c) return;
    const note = $('#copy-note');
    (navigator.clipboard?.writeText(c.dataset.copy) ?? Promise.reject()).then(() => { note.textContent = 'Link copied'; },
      () => { note.innerHTML = `Could not copy. The link is <a href="${esc(c.dataset.copy)}">${esc(c.dataset.copy)}</a>`; });
  });
}
const newTab = (ev) => ev.ctrlKey || ev.metaKey || ev.shiftKey;
// after a tab change the keyboard and screen readers continue from the new tab's heading
function focusHeading() {
  const h = ['story', 'list'].includes(state.view) ? $('#timeline-title') : $(`#view-${state.view} h1`);
  if (!h) return;
  h.tabIndex = -1;
  h.focus({ preventScroll: true });
}
function setYears(s, from, to) { s.from = Math.min(from, to); s.to = Math.max(from, to); }
function clampYear(v, fallback) {
  const n = parseInt(v, 10);
  return Number.isFinite(n) ? Math.min(YEARS[1], Math.max(YEARS[0], n)) : fallback;
}
function onOpenClick(ev) {
  const b = ev.target.closest('[data-open]');
  if (b) openItem(b.dataset.open);
}
let lastFocus = null;
function openItem(id) {
  if (!BY_ID.has(id)) return;
  lastFocus = document.activeElement;
  const push = !state.item; // a second entry replaces the first, so one Back always closes the panel
  state.item = id;
  commit({ push, detailOnly: true });
}
// back to whatever opened the entry
function focusOpener(id) {
  const from = lastFocus?.isConnected && lastFocus.getClientRects().length ? lastFocus : document.querySelector(`#story [data-open="${CSS.escape(id)}"]`);
  (from || $('#main')).focus({ preventScroll: true });
}
function closeDetail() {
  const id = state.item;
  state.item = '';
  renderDetail();
  focusOpener(id);
  if (history.state?.back !== hashFor(state)) { commit({ detailOnly: true }); return; }
  const y = scrollY; // stepping back would also restore the scroll position from when the entry was opened
  window.addEventListener('popstate', () => requestAnimationFrame(() => scrollTo({ top: y, behavior: 'instant' })), { once: true });
  history.back();
}
const PHONE = window.matchMedia('(max-width: 760px)');
// on a phone the open entry covers the page, so nothing behind it can be reached or scrolled
function holdPage() {
  const hold = PHONE.matches && !$('#detail').hidden;
  for (const el of document.body.children) if (el.id !== 'detail' && !el.matches('.consent')) el.inert = hold;
  document.documentElement.classList.toggle('held', hold);
  skipCovered();
}
// On a wide screen the entry covers only the right-hand side: Tab passes over the controls under it.
function skipCovered() {
  for (const el of document.querySelectorAll('[data-covered]')) {
    if (el.dataset.covered) el.setAttribute('tabindex', el.dataset.covered); else el.removeAttribute('tabindex');
    delete el.dataset.covered;
  }
  const panel = $('#detail');
  if (panel.hidden || PHONE.matches) return;
  for (const el of document.querySelectorAll('a[href], button, input, select, summary, [tabindex="0"]')) {
    if (el.tabIndex < 0 || el.closest('#detail, .consent, dialog')) continue;
    const { left, width } = el.getBoundingClientRect();
    if (width && left + width / 2 > panel.offsetLeft) {
      el.dataset.covered = el.getAttribute('tabindex') ?? '';
      el.tabIndex = -1;
    }
  }
}

function syncControls() {
  if ($('#q').value.trim() !== state.q) $('#q').value = state.q;
  $('#tag').value = state.tag;
  $('#from').value = state.from;
  $('#to').value = state.to;
  $('#key').checked = state.key;
  const list = state.view === 'list';
  document.querySelectorAll('#order [data-list]').forEach((o) => { o.hidden = o.disabled = !list; });
  $('#order').value = list && listSort.key !== 'date' ? listSort.key : state.order;
  document.querySelectorAll('#cats [data-cat]').forEach((b) => b.setAttribute('aria-pressed', state.cats.has(b.dataset.cat)));
  const tab = state.view === 'list' ? 'story' : state.view; // Story and List are two modes of the Timeline tab
  document.querySelectorAll('.views [data-view]').forEach((a) => a.dataset.view === tab ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'));
  document.querySelectorAll('.mode-switch [data-mode]').forEach((a) => a.dataset.mode === state.view ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'));
  const n = (state.q ? 1 : 0) + (state.tag ? 1 : 0) + (state.key ? 1 : 0) + (state.from !== YEARS[0] || state.to !== YEARS[1] ? 1 : 0);
  document.querySelector('.more summary').textContent = n ? `Filters (${n})` : 'Filters';
}

// ---------- render ----------
// Views with their own data file, so they need not wait for the timeline.
const OWN_DATA = { home: renderHome, news: renderNews, jobs: renderJobs, robots: renderRobots, companies: renderCompanies,
  models: renderModels, events: renderEvents, papers: renderPapers };
let drawnEarly = '';
function drawEarly() {
  state = parseHash();
  document.body.dataset.view = state.view;
  for (const v of VIEWS) $('#view-' + v).hidden = v !== state.view;
  document.documentElement.classList.remove('booting');
  OWN_DATA[state.view]?.();
  drawnEarly = state.view;
}
function render() {
  syncControls();
  const deals = state.view === 'funding', all = deals ? DATA.filter((e) => e.category === 'funding') : DATA;
  filtered = all.filter((e) => matches(e, deals));
  const visibleYears = new Set(filtered.map(yr));
  document.querySelectorAll('#era-jump option[value]:not([value=""])').forEach((option) => { option.disabled = !visibleYears.has(Number(option.value)); });
  $('#stats').textContent = `${filtered.length} of ${all.length} ${deals ? 'deals' : 'entries'}`;
  document.body.dataset.view = state.view;
  const tabName = { story: 'Timeline', list: 'Timeline' }[state.view] || document.querySelector(`.views [data-view="${state.view}"]`)?.textContent;
  document.title = state.view === 'home' ? TITLE : `${tabName} · Physical AI Hub`;
  window.pageView?.();
  const failed = loadError && TIMELINE_VIEWS.includes(state.view);
  for (const v of VIEWS) $('#view-' + v).hidden = v !== state.view || Boolean(failed);
  $('#load-error').textContent = failed ? loadError : '';
  renderOverview();
  if (state.view === 'story') renderStory();
  if (state.view === 'list') renderList();
  if (state.view === 'funding') renderFunding();
  if (drawnEarly !== state.view) OWN_DATA[state.view]?.();
  drawnEarly = '';
  renderDetail();
}

const homePicture = (x) => `<div class="home-pic${x.image ? '' : ' home-scene'}"${x.scene ? ` data-scene="${esc(x.scene)}"` : ''}>${x.image ? `<img src="${esc(x.image)}" alt="" loading="lazy">` : '<i></i>'}<small>${esc(x.image ? `Photo: ${x.credit}` : 'AI illustration')}</small></div>`;

function showLatest(name) {
  document.querySelectorAll('[data-latest]').forEach((b) => b.setAttribute('aria-pressed', b.dataset.latest === name));
  document.querySelectorAll('#home-latest .home-live').forEach((s) => { s.hidden = !s.querySelector(`[data-highlight="${name}"]`); });
}

let homeLoaded = false;
async function renderHome() {
  if (homeLoaded) return;
  try {
    const response = await fetch('data/home.json');
    if (!response.ok) return;
    const data = await response.json();
    for (const el of document.querySelectorAll('[data-count]')) {
      const count = data.counts?.[el.dataset.count];
      if (Number.isInteger(count)) el.textContent = count;
    }
    if (data.digest && /^https:\/\/physicalaihub\.in\/digest\/\d{4}-\d{2}-\d{2}\/$/.test(data.digest.url)) {
      const path = new URL(data.digest.url).pathname.slice(1);
      $('#home-digest').href = path;
    }
    const { today, robot } = data.highlights || {};
    if (today?.length) {
      $('#home-today').innerHTML = today.map((x) => `<a class="home-story" href="${esc(x.url)}"${x.url.startsWith('https://') ? ' target="_blank" rel="noopener noreferrer"' : ''}>${homePicture(x)}<div><p class="home-kicker">${esc(x.meta)}</p><h3>${esc(x.title)}</h3><p>${esc(x.text)}</p><span class="home-go">Read more →</span></div></a>`).join('');
    }
    if (robot?.length) {
      const [r] = robot;
      $('#home-robot .home-robot').innerHTML = `<a class="home-robot-pic" href="${esc(r.url)}" tabindex="-1" aria-hidden="true">${homePicture(r)}</a><div><p class="home-kicker">${esc(r.meta)}</p><h3><a href="${esc(r.url)}">${esc(r.title)}</a></h3><p>${esc(r.text)}</p><a class="cta" href="${esc(r.url)}">Compare this robot →</a></div>`;
    }
    for (const list of document.querySelectorAll('[data-highlight]')) {
      const items = data.highlights?.[list.dataset.highlight];
      if (!Array.isArray(items) || !items.length) continue;
      const children = [];
      for (const item of items) {
        if (!item.title || !item.url) continue;
        const url = new URL(item.url, location.href);
        if (url.protocol !== 'https:' && url.origin !== location.origin) continue;
        const li = document.createElement('li');
        const a = document.createElement('a'); a.href = url.href; a.textContent = item.title;
        if (url.origin !== location.origin) { a.target = '_blank'; a.rel = 'noopener noreferrer'; a.textContent += ' ↗'; }
        const small = document.createElement('small'); small.textContent = item.meta || '';
        li.append(a, small); children.push(li);
      }
      if (children.length) list.replaceChildren(...children);
    }
    homeLoaded = true;
  } catch { /* static links remain usable */ }
}

function renderTimelineStats() {
  const years = DATA.map(yr);
  const stats = [
    [DATA.length.toLocaleString(), 'Milestones'],
    [`${Math.min(...years)}–${Math.max(...years)}`, 'Years covered'],
    [new Set(DATA.map((e) => e.category)).size, 'Categories'],
  ];
  $('#timeline-stats').innerHTML = stats.map(([value, label]) =>
    `<div><dt>${label}</dt><dd>${value}</dd></div>`).join('');
}

function renderOverview() {
  const byYear = new Map();
  filtered.forEach((e) => { const y = yr(e); if (!byYear.has(y)) byYear.set(y, []); byYear.get(y).push(e.category); });
  const max = Math.max(1, ...[...byYear.values()].map((a) => a.length));
  const span = YEARS[1] - FIRST_YEAR + 1;
  let bars = '';
  for (let y = FIRST_YEAR; y <= YEARS[1]; y++) {
    const cats = byYear.get(y) || [];
    const segs = Object.keys(CATS).map((k) => { const n = cats.filter((c) => c === k).length; return n ? `<i class="cat-${k}" style="flex:${n}"></i>` : ''; }).join('');
    bars += cats.length
      ? `<button type="button" class="ov-year" tabindex="-1" data-year="${y}" style="--h:${(0.25 + 0.75 * cats.length / max).toFixed(3)}" aria-label="${y}: ${cats.length} ${cats.length === 1 ? 'entry' : 'entries'}" title="${y} · ${cats.length}"><span class="bar">${segs}</span></button>`
      : `<span class="ov-year ov-none" data-year="${y}"></span>`;
  }
  $('#ov-bars').innerHTML = bars;
  $('#ov-axis').innerHTML = ERAS.map((er) => {
    const a = Math.max(er.from, FIRST_YEAR), b = Math.min(er.to, YEARS[1]);
    return `<span class="era-${er.id}" style="left:${((a - FIRST_YEAR) / span) * 100}%;width:${((b - a + 1) / span) * 100}%"><b>${er.n}</b> ${a}</span>`;
  }).join('');
}

function jumpToYear(y) {
  if (state.view === 'funding') { // stay with the deals
    const el = [...document.querySelectorAll(`#view-funding .tl-year[data-year="${y}"], #funding-body [data-year="${y}"]`)].find((x) => x.getClientRects().length);
    el?.scrollIntoView({ behavior: REDUCED ? 'auto' : 'smooth', block: 'start' });
    el?.querySelector('[data-open]').focus({ preventScroll: true });
    return;
  }
  if (state.view !== 'story') { state.view = 'story'; commit({ push: true }); }
  const marks = [...document.querySelectorAll('#story .year-mark')];
  const ge = marks.filter((m) => +m.dataset.year >= y);  // the earliest year on or after y, whichever way the story runs
  const target = ge.sort((a, b) => a.dataset.year - b.dataset.year)[0] || marks.sort((a, b) => b.dataset.year - a.dataset.year)[0];
  if (!target) return;
  target.scrollIntoView({ behavior: REDUCED ? 'auto' : 'smooth', block: 'start' });
  setCurrentYear(+target.dataset.year);
}

function card(e) {
  const f = e.funding;
  const orgs = e.organizations.slice(0, 3).map((o) => `<span class="org">${esc(o)}</span>`).join('');
  return `
  <li class="entry cat-${e.category} sig-${e.significance}" data-id="${e.id}">
    <span class="node" aria-hidden="true">${icon(e.category)}</span>
    <article class="card${e.image ? ' has-img' : ''}">
      ${e.image ? `<figure class="card-img"><img src="${esc(e.image.src)}" alt="${esc(e.image.alt)}" loading="lazy" decoding="async"><figcaption>${credit(e.image)}</figcaption></figure>` : ''}
      <header class="card-meta">
        <span class="cat-label">${CATS[e.category]}</span>
        <time datetime="${e.date}">${esc(fmtDate(e))}</time>
        ${e.significance === 3 ? '<span class="key">★ Key milestone</span>' : ''}
      </header>
      ${f && (f.amount != null || f.display_amount) ? `<p class="amount">${esc(fmtMoney(f))}<small>${esc(f.round || '')}</small></p>` : ''}
      <h3><button type="button" class="card-title" data-open="${e.id}">${esc(e.title)}</button></h3>
      <p class="summary">${esc(e.summary)}</p>
      <footer class="card-foot">
        <span class="orgs">${orgs}</span>
        <span class="srcs">${e.links.slice(0, 2).map((l) => `<a href="${esc(l.url)}" target="_blank" rel="noopener noreferrer">${esc(l.label)} ↗</a>`).join('')}</span>
      </footer>
    </article>
  </li>`;
}

function renderStory() {
  const out = [];
  const newest = state.order === 'new';
  for (const era of newest ? [...ERAS].reverse() : ERAS) {
    const items = filtered.filter((e) => yr(e) >= era.from && yr(e) <= era.to);
    if (newest) items.reverse();
    if (!items.length) continue;
    out.push(`<section class="era era-${era.id}" aria-labelledby="era-${era.id}">
      <header class="era-head">
        <span class="era-num" aria-hidden="true">${era.n}</span>
        <div>
          <p class="era-years">${era.label} · ${items.length} ${items.length === 1 ? 'entry' : 'entries'}</p>
          <h2 id="era-${era.id}">${era.name}</h2>
          <p class="era-intro">${era.intro}</p>
        </div>
      </header>
      <ol class="track">`);
    let lastY = null, side = 0;
    for (const e of items) {
      const y = yr(e);
      if (y !== lastY) {
        const n = items.filter((x) => yr(x) === y).length;
        out.push(`<li class="year-mark" id="y-${y}" data-year="${y}"><span>${y}</span>${n > 1 ? `<small>${n} entries</small>` : ''}</li>`);
        lastY = y; side = 0;
      }
      out.push(card(e).replace('class="entry ', `class="entry ${side++ % 2 ? 'right' : 'left'} `));
    }
    out.push('</ol></section>');
  }
  $('#story').innerHTML = out.join('') || '<p class="empty">No entries match these filters. <button type="button" class="linklike" id="clear-empty">Reset filters</button></p>';
  $('#clear-empty')?.addEventListener('click', () => { $('#reset').click(); focusHeading(); });
  observeStory();
}

// reveal cards as they scroll in, and track which year is on screen for the toolbar and overview strip
function observeStory() {
  observers.forEach((o) => o.disconnect());
  observers = [];
  const entries = document.querySelectorAll('#story .entry');
  if (REDUCED || !('IntersectionObserver' in window)) {
    entries.forEach((el) => el.classList.add('in'));
  } else {
    const reveal = new IntersectionObserver((list) => list.forEach((it) => {
      if (it.isIntersecting) { it.target.classList.add('in'); reveal.unobserve(it.target); }
    }), { rootMargin: '0px 0px -8% 0px' });
    entries.forEach((el) => reveal.observe(el));
    observers.push(reveal);
  }
  if (!('IntersectionObserver' in window)) return;
  const track = new IntersectionObserver((list) => {
    const vis = list.filter((it) => it.isIntersecting).map((it) => +it.target.dataset.year);
    if (vis.length) setCurrentYear(state.order === 'new' ? Math.max(...vis) : Math.min(...vis));
  }, { rootMargin: `-${$('#toolbar').offsetHeight}px 0px -55% 0px` });
  document.querySelectorAll('#story .year-mark').forEach((el) => track.observe(el));
  observers.push(track);
  setCurrentYear(null);
}
function setCurrentYear(y) {
  document.querySelectorAll('#ov-bars .current').forEach((el) => el.classList.remove('current'));
  if (y == null) { $('#now-year').textContent = ''; $('#now-era').textContent = ''; return; }
  document.querySelector(`#ov-bars [data-year="${y}"]`)?.classList.add('current');
  const era = eraOf(y);
  $('#now-year').textContent = y;
  $('#now-era').textContent = era ? `${era.n} · ${era.name}` : '';
  document.body.dataset.era = era?.id || '';
}

function renderList() {
  const keyFn = {
    date: (e) => e._date.getTime(), title: (e) => e.title.toLowerCase(),
    category: (e) => e.category, org: (e) => (e.organizations[0] || '').toLowerCase(),
  }[listSort.key];
  if (listSort.key === 'date') listSort.dir = state.order === 'new' ? -1 : 1;
  const rows = [...filtered].sort((a, b) => (keyFn(a) > keyFn(b) ? 1 : keyFn(a) < keyFn(b) ? -1 : 0) * listSort.dir);
  document.querySelectorAll('#view-list th[data-sort]').forEach((th) =>
    th.setAttribute('aria-sort', th.dataset.sort === listSort.key ? (listSort.dir > 0 ? 'ascending' : 'descending') : 'none'));
  $('#list-body').innerHTML = rows.length ? rows.map((e) => `
    <tr class="cat-${e.category}">
      <td class="date">${esc(fmtDate(e))}</td>
      <td><button type="button" class="linklike" data-open="${e.id}">${esc(e.title)}</button>${e.significance === 3 ? ' <span class="key">★ Key</span>' : ''}</td>
      <td><span class="badge cat-${e.category}">${icon(e.category)}${CATS[e.category]}</span></td>
      <td>${esc(e.organizations.join(', '))}</td>
    </tr>`).join('') : '<tr><td colspan="4">No entries match these filters.</td></tr>';
}

function renderFunding() {
  const deals = filtered;
  const byYear = new Map();
  deals.forEach((e) => {
    if (!usdTotal(e.funding)) return; // deals that are pending or never closed don't count
    byYear.set(yr(e), (byYear.get(yr(e)) || 0) + usdTotal(e.funding));
  });
  const ys = [...byYear.keys()].sort((a, b) => a - b);
  const chart = $('#funding-chart');
  if (!ys.length) {
    chart.innerHTML = '<p class="hint">No deals with reported USD amounts match these filters.</p>';
  } else {
    const years = [];
    for (let y = ys[0]; y <= ys[ys.length - 1]; y++) years.push(y);
    const max = Math.max(...byYear.values());
    const W = 900, H = 320, pad = { l: 64, b: 30, t: 28 }, bw = (W - pad.l) / years.length;
    const step = [0.25, 0.5, 1, 2, 5, 10].map((s) => s * 1e9).find((s) => max / s <= 5) || 1e10;
    const ticks = [];
    for (let v = 0; v <= max; v += step) ticks.push(v);
    chart.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="group" aria-label="Bar chart of funding in USD per year. Choose a bar to go to that year's deals.">
      <defs><linearGradient id="barg" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="var(--c-funding)"/><stop offset="1" stop-color="var(--c-company)"/></linearGradient></defs>
      ${ticks.map((v) => { const y = H - pad.b - (v / max) * (H - pad.b - pad.t); return `<line class="grid" x1="${pad.l}" x2="${W}" y1="${y}" y2="${y}"/><text class="tick" x="${pad.l - 8}" y="${y + 4}" text-anchor="end">${fmtMoney({ amount: v, currency: 'USD' })}</text>`; }).join('')}
      ${years.map((y, i) => {
        const v = byYear.get(y) || 0, h = (v / max) * (H - pad.b - pad.t), x = pad.l + i * bw;
        const label = years.length > 16 && i % 2 ? '' : `<text class="tick" x="${x + bw / 2}" y="${H - 10}" text-anchor="middle">${y}</text>`;
        const val = v ? `<text class="val" x="${x + bw / 2}" y="${H - pad.b - h - 6}" text-anchor="middle">${fmtMoney({ amount: v, currency: 'USD' })}</text>` : '';
        return (v ? `<rect class="bar" data-year="${y}" tabindex="0" role="button" aria-label="${y}: ${fmtMoney({ amount: v, currency: 'USD' })}. Go to these deals." rx="4" x="${x + bw * 0.18}" y="${H - pad.b - h}" width="${bw * 0.64}" height="${h}"><title>${y}: ${fmtMoney({ amount: v, currency: 'USD' })}. Click to go to these deals.</title></rect>` : '') + val + label;
      }).join('')}
    </svg>`;
    chart.scrollLeft = chart.scrollWidth; // on a phone the chart scrolls sideways: start at the newest years
  }
  const sorted = [...deals].sort((a, b) => (state.order === 'old' ? a._date - b._date : b._date - a._date));
  $('#funding-body').innerHTML = sorted.length ? sorted.map((e) => `
    <tr data-year="${yr(e)}"><td class="date">${esc(fmtDate(e))}</td>
      <td><button type="button" class="linklike" data-open="${e.id}">${esc(e.title)}</button></td>
      <td>${esc(e.funding?.round || '')}${e.funding?.completed === false ? ' · not in totals' : ''}</td><td class="num">${esc(fmtMoney(e.funding))}</td></tr>`).join('')
    : '<tr><td colspan="4">No deals match these filters.</td></tr>';
  const asTimeline = document.querySelector('[data-funding-view="timeline"]').getAttribute('aria-pressed') === 'true';
  $('.funding-table').hidden = asTimeline;
  $('#funding-tl').hidden = !asTimeline;
  if (!asTimeline) return;
  $('#funding-tl').innerHTML = [...new Set(sorted.map(yr))].map((y) => {
    const g = sorted.filter((e) => yr(e) === y), total = byYear.get(y);
    return `<li class="tl-year" data-year="${y}"><h3 class="tl-year-label">${y} <small>${g.length} ${g.length === 1 ? 'deal' : 'deals'}${total ? ` · ${esc(fmtMoney({ amount: total, currency: 'USD' }))} disclosed` : ''}</small></h3>
      <ul class="news">${g.map((e) => `<li class="news-item"><p class="meta"><span>${esc(fmtDate(e))}</span>${e.funding?.round ? ` · ${esc(e.funding.round)}` : ''}${(e.funding?.amount != null || e.funding?.display_amount) ? ` · <b>${esc(fmtMoney(e.funding))}</b>` : ''}${e.funding?.completed === false ? ' · not in totals' : ''}</p>
        <h3><button type="button" class="linklike" data-open="${e.id}">${esc(e.title)}</button></h3><p>${esc(e.summary)}</p></li>`).join('')}</ul></li>`;
  }).join('') || '<li class="hint">No deals match these filters.</li>';
}

function renderDetail() {
  const panel = $('#detail');
  const e = BY_ID.get(state.item);
  document.querySelectorAll('#story .entry.active').forEach((el) => el.classList.remove('active'));
  const wasHidden = panel.hidden;
  const show = () => {
    panel.hidden = false;
    panel.scrollTop = 0;
    holdPage();
    if (wasHidden) $('#detail-close').focus({ preventScroll: true });
  };
  if (!e && state.item && DATA.length) {
    $('#detail-body').innerHTML = `<h2 id="detail-title">We could not find that entry</h2>
      <p>The link may be mistyped, or the entry may have been renamed or removed. Close this panel and search the timeline for it.</p>`;
    show();
    return;
  }
  if (!e) { panel.hidden = true; holdPage(); return; }
  document.querySelector(`#story [data-id="${e.id}"]`)?.classList.add('active');
  const share = entryPage(e.id);
  const f = e.funding;
  $('#detail-body').innerHTML = `
    <div class="detail-head cat-${e.category}">
      <span class="detail-icon">${icon(e.category)}</span>
      <p class="meta"><span>${CATS[e.category]}</span> · <time datetime="${e.date}">${esc(fmtDate(e))}</time>${e.significance === 3 ? ' · <span class="key">★ Key milestone</span>' : ''}</p>
    </div>
    ${e.image ? `<figure class="detail-img"><img src="${esc(e.image.src)}" alt=""><figcaption>${esc(e.image.alt)}. ${credit(e.image)}</figcaption></figure>` : ''}
    <h2 id="detail-title">${esc(e.title)}</h2>
    ${f ? `<p class="amount big">${esc(fmtMoney(f))}<small>${esc(f.round || '')}</small></p>` : ''}
    <p class="detail-summary">${esc(e.summary)}</p>
    ${e.details ? `<p class="detail-more">${esc(e.details)}</p>` : ''}
    ${f?.investors?.length ? `<h3>Investors</h3><p>${esc(f.investors.join(', '))}</p>` : ''}
    ${e.organizations.length ? `<h3>Organizations</h3><p>${esc(e.organizations.join(', '))}</p>` : ''}
    ${e.people.length ? `<h3>People</h3><p>${esc(e.people.join(', '))}</p>` : ''}
    <h3>Sources</h3>
    <ul class="links">${e.links.map((l) => `<li><a href="${esc(l.url)}" target="_blank" rel="noopener noreferrer">${esc(l.label)} ↗</a></li>`).join('')}</ul>
    ${e.tags.length ? `<h3>Tags</h3><p class="tags">${e.tags.map((t) => `<button type="button" class="tag" data-tag="${esc(t)}">#${esc(t)}</button>`).join('')}</p>` : ''}
    <p class="detail-actions"><button type="button" class="ghost" data-copy="${esc(share)}">Copy link to this entry</button><span id="copy-note" role="status"></span>${report('Timeline entry', `${e.title} (${e.id})`)}</p>`;
  show();
}

// ---------- news & jobs (loaded on first visit to the view) ----------
const FEEDS = {};
const loadFeed = (name) => (FEEDS[name] ??= fetch(`data/${name}.json`).then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); })
  .catch((err) => { delete FEEDS[name]; throw err; })); // a failed load is tried again when the tab is reopened
const showCount = (tab, n, total, what) => { $(`#${tab}-count`).textContent = `Showing ${n.toLocaleString('en')} of ${total.toLocaleString('en')} ${what}`; };
// whole days between today and a date, by the reader's calendar; a date without a time is already a calendar day
const localDate = (iso) => new Date(iso.length === 10 ? `${iso}T00:00` : iso);
const daysAgo = (iso) => Math.round((new Date().setHours(0, 0, 0, 0) - localDate(iso).setHours(0, 0, 0, 0)) / 864e5);
const ago = (iso) => {
  const d = daysAgo(iso);
  return d <= 0 ? 'today' : d === 1 ? 'yesterday' : d < 30 ? `${d} days ago` : localDate(iso).toLocaleDateString('en', { year: 'numeric', month: 'short', day: 'numeric' });
};
const ext = (url, label) => `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${label}</a>`;
const mainLink = (url, label) => ext(url, label).replace('<a ', '<a class="card-main" ');
const NEWS_PAGE = 60;
let newsShown = NEWS_PAGE, newsPage = null, newsReady = false;

// Two pages share this view: the last 7 days (#/news) and everything before that (#/news?page=older).
async function renderNews() {
  const older = state.older;
  $('#news-title').textContent = older ? 'Older news' : 'Latest news';
  const link = older ? '<a href="#/news">← Last 7 days</a>' : '<a href="#/news?page=older">Older news →</a>';
  document.querySelectorAll('.news-switch').forEach((x) => (x.innerHTML = link));
  let feed;
  try { feed = await loadFeed(older ? 'news-archive' : 'news'); } catch (err) {
    if (older !== state.older) return;
    newsPage = null;
    $('#news-list').innerHTML = ''; $('#news-more').hidden = true;
    $('#news-meta').textContent = `Could not load news (${err.message}).`; return;
  }
  if (older !== state.older) return; // the reader switched page while this one loaded
  if (!newsReady) {
    newsReady = true;
    $('#news-src').addEventListener('change', () => { newsShown = NEWS_PAGE; renderNews(); });
    $('#news-more').addEventListener('click', () => {
      const first = newsShown;
      newsShown += NEWS_PAGE;
      renderNews().then(() => document.querySelectorAll('#news-list .news-item h3 a')[first]?.focus({ preventScroll: true }));
    });
    document.querySelector('#view-news .view-switch').addEventListener('click', (ev) => {
      const b = ev.target.closest('[data-news-view]');
      if (!b) return;
      document.querySelectorAll('[data-news-view]').forEach((x) => x.setAttribute('aria-pressed', x === b));
      renderNews();
    });
  }
  const counts = {};
  feed.items.forEach((i) => (counts[i.source] = (counts[i.source] || 0) + 1));
  const sources = Object.keys(counts).sort((a, b) => a.localeCompare(b));
  if (newsPage !== older) {
    newsPage = older;
    newsShown = NEWS_PAGE;
    $('#news-src').innerHTML = '<option value="">All sources</option>' + sources.map((s) => `<option value="${esc(s)}">${esc(s)} (${counts[s]})</option>`).join('');
  }
  const asTimeline = document.querySelector('[data-news-view="timeline"]').getAttribute('aria-pressed') === 'true';
  const src = $('#news-src').value;
  const all = feed.items.filter((i) => !src || i.source === src); // already newest first
  const items = older ? all.slice(0, newsShown) : all;
  $('#news-more').hidden = items.length === all.length;
  $('#news-meta').textContent = older ? `${all.length} stories from before the last 7 days. Showing ${items.length}.`
    : `${all.length} robotics stories from the last 7 days, from ${src || `${sources.length} sources`}. Updated ${ago(feed.updated)}; refreshed automatically several times a day.`;
  const card = (i) => `
    <li class="news-item"><a class="news-thumb${i.thumb ? '' : ' news-thumb-ph'}" style="--t: var(${THUMB_TINT[i.source] || '--accent'})" href="${esc(i.url)}" target="_blank" rel="noopener noreferrer" tabindex="-1" aria-hidden="true">${i.thumb ? `<img src="${esc(i.thumb)}" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer" onerror="this.parentNode.classList.add('news-thumb-ph'); this.remove()">` : ''}<span>${esc(i.source)}</span></a><p class="meta"><span>${esc(i.source)}</span>${i.date ? ` · <time datetime="${esc(i.date)}">${esc(ago(i.date))}</time>` : ''}</p>
      <h3>${ext(i.url, esc(i.title))}</h3>${i.summary ? `<p>${esc(i.summary)}</p>` : ''}</li>`;
  // Timeline: one stop per day for the last week, then one per month, so old stories don't make a long run of single-day stops.
  const stop = (iso) => {
    if (!iso) return 'Undated';
    const d = new Date(`${iso.slice(0, 10)}T12:00`), days = daysAgo(iso);
    return days <= 0 ? 'Today' : days === 1 ? 'Yesterday' : days < 7 ? d.toLocaleDateString('en', { weekday: 'long', day: 'numeric', month: 'short' })
      : d.toLocaleDateString('en', { month: 'long', year: 'numeric' });
  };
  const groups = new Map();
  if (asTimeline) items.forEach((i) => { const k = stop(i.date); groups.set(k, [...(groups.get(k) || []), i]); });
  const total = {};
  all.forEach((i) => { const k = stop(i.date); total[k] = (total[k] || 0) + 1; });
  $('#news-list').classList.toggle('models-tl', asTimeline);
  $('#news-list').innerHTML = (asTimeline
    ? [...groups].map(([k, g]) => `<li class="tl-year"><h3 class="tl-year-label">${esc(k)} <small>${total[k]} ${total[k] === 1 ? 'story' : 'stories'}</small></h3><ul class="news">${g.map(card).join('')}</ul></li>`).join('')
    : items.map(card).join('')) || '<li class="hint">No stories here yet.</li>';
}

const JOBS_PAGE = 100;
let jobsReady = false, jobsShown = JOBS_PAGE;
// Boards often give only the city ("Bengaluru", "Munich"), so match main tech hubs too. Whole words only,
// and no city names shared with the US (Cambridge), so "UK" never matches "Milwaukee".
const REGIONS = {
  india: /\b(india|bengaluru|bangalore|hyderabad|pune|chennai|mumbai|delhi|gurugram|gurgaon|noida|ahmedabad|kochi|coimbatore)\b/i,
  // State codes are case-sensitive (", CA"), names are not; no code clashes with a Canadian province.
  // A code is ignored beside a European or Indian place: "Munich, DE" is Germany, not Delaware.
  us: { test: (s) => /\bu\.s\.|\bd\.c\.|^dc$|\b(united states|usa|us|kentucky|connecticut|california|texas|massachusetts|pennsylvania|michigan|colorado|illinois|new york|arizona|ohio|virginia|oregon|florida|utah|nevada|tennessee|north carolina|minnesota|new jersey|maryland|wisconsin|indiana|missouri|san francisco|sf|nyc|bay area|silicon valley|santa clara|mountain view|palo alto|sunnyvale|san jose|san mateo|redwood city|menlo park|los angeles|san diego|chicago|phoenix|miami|boston|pittsburgh|seattle|austin|houston|dallas|detroit|denver|atlanta|fremont|ann arbor|san antonio)\b/i.test(s)
    || !['europe', 'india'].some((r) => REGIONS[r].test(s)) && /[,(]\s*(A[LKZR]|C[AOT]|D[EC]|FL|GA|HI|I[DLNA]|K[SY]|LA|M[EDAINSOT]|N[EVHJMYCD]|O[HKR]|PA|RI|S[CD]|T[NX]|UT|V[TA]|W[AVIY])\b/.test(s) },
  europe: /\b(europe|emea|eu|uk|united kingdom|england|scotland|london|oxford|wallingford|edinburgh|bristol|ireland|dublin|germany|deutschland|munich|münchen|berlin|hamburg|stuttgart|france|paris|cambrai|lyon|toulouse|switzerland|zurich|zürich|lausanne|netherlands|amsterdam|eindhoven|delft|denmark|copenhagen|odense|sweden|stockholm|gothenburg|norway|oslo|finland|helsinki|tampere|poland|warsaw|krakow|spain|madrid|barcelona|italy|milan|turin|portugal|lisbon|austria|vienna|belgium|brussels|czechia|czech republic|european union|prague|estonia|tallinn|slovenia|ljubljana|bulgaria|sofia|romania|bucharest|greece|athens|hungary|budapest|croatia|zagreb|lithuania|vilnius|latvia|riga|ukraine|kyiv)\b/i,
  // CJK place names sit outside \b, which only knows ASCII word characters.
  japan: /\b(japan|tokyo|osaka|yokohama|kyoto|nagoya|fukuoka|aichi|okazaki|shizuoka|susono|kanagawa)\b|日本|東京|大阪|横浜|京都|名古屋|愛知|静岡|神奈川/i,
  china: /\b(china|shanghai|beijing|shenzhen|hangzhou|guangzhou|suzhou|hong kong|wuhan|chengdu|nanjing)\b|中国|上海|北京|深圳|杭州|广州|苏州/i,
};

// Role type from the job title; first match wins, so "Sales Engineer" and "AI Recruiter" are business, "Research Engineer" is research.
const JOB_TYPES = [
  ['business', 'Business & support', /\b(sales|account (executive|manager)|business|marketing|growth|revenue|finance|financial|accountant|accounting|controller|tax|payroll|legal|counsel|paralegal|recruit\w*|talent|people|hr|human resources|partnerships?|customer success|executive assistant|office|procurement|buyer|communications|pr|brand|content|investor)\b/i],
  ['research', 'Research & ML', /\b(research\w*|scientists?|phd|machine learning|ml|deep learning|reinforcement learning)\b/i],
  ['engineering', 'Engineering', /\b(engineer\w*|developer|software|firmware|hardware|architect|programmer|devops|sre|perception|autonomy|controls?|embedded|simulation|robotics|security|tester)\b/i],
  ['operations', 'Operations & manufacturing', /\b(operations?|operators?|technicians?|manufacturing|production|assembly|assemblers?|field|warehouse|logistics|supply chain|quality|maintenance|deployment|drivers?|fleet|safety|facilities|machinists?|test|support|readiness)\b/i],
];
const jobType = (title) => (JOB_TYPES.find(([, , re]) => re.test(title)) || ['other'])[0];

// LinkedIn does not allow its listings to be copied, so its search opens there with the same filters.
function linkedInJobs({ q, co, remote, days, place }) {
  const url = new URL('https://www.linkedin.com/jobs/search/');
  url.searchParams.set('keywords', [co || (/robot/.test(q) ? '' : 'robotics'), q].filter(Boolean).join(' '));
  if (place) url.searchParams.set('location', place);
  if (days) url.searchParams.set('f_TPR', `r${days * 86400}`);
  if (remote) url.searchParams.set('f_WT', '2');
  return url.href;
}

async function renderJobs() {
  let feed;
  try { feed = await loadFeed('jobs'); } catch (err) { $('#jobs-meta').textContent = `Could not load jobs (${err.message}).`; return; }
  if (!jobsReady) {
    jobsReady = true;
    $('#jobs-co').insertAdjacentHTML('beforeend', feed.companies.slice().sort((a, b) => a.name.localeCompare(b.name))
      .map((c) => `<option>${esc(c.name)}</option>`).join(''));
    $('#jobs-type').insertAdjacentHTML('beforeend', JOB_TYPES.map(([k, label]) => `<option value="${k}">${label}</option>`).join('') + '<option value="other">Other</option>');
    for (const id of ['#jobs-q', '#jobs-co', '#jobs-remote', '#jobs-region', '#jobs-type', '#jobs-age']) $(id).addEventListener('input', () => { jobsShown = JOBS_PAGE; renderJobs(); });
    $('#jobs-more').addEventListener('click', () => {
      const first = jobsShown;
      jobsShown += JOBS_PAGE;
      renderJobs().then(() => document.querySelectorAll('#jobs-body tr')[first]?.querySelector('a').focus({ preventScroll: true }));
    });
  }
  const q = $('#jobs-q').value.trim().toLowerCase(), co = $('#jobs-co').value, remote = $('#jobs-remote').checked, region = REGIONS[$('#jobs-region').value];
  const type = $('#jobs-type').value, days = +$('#jobs-age').value;
  const since = days ? new Date(Date.now() - days * 864e5).toISOString().slice(0, 10) : '';
  const jobs = feed.jobs.filter((j) => (!co || j.company === co)
    && (!remote || j.remote || /remote/i.test(j.location))
    && (!region || region.test(j.location))
    && (!type || jobType(j.title) === type)
    && (!since || (j.posted && j.posted >= since))
    && (!q || `${j.title} ${j.team || ''} ${j.location} ${j.company}`.toLowerCase().includes(q)));
  const total = feed.companies.reduce((s, c) => s + c.open, 0);
  const board = feed.companies.find((c) => c.name === co);
  const logo = Object.fromEntries(feed.companies.filter((c) => c.logo).map((c) => [c.name, c.logo]));
  $('#jobs-meta').innerHTML = `${total.toLocaleString('en')} open roles at ${feed.companies.length} Physical AI companies. This list keeps the newest 60 per company. `
    + `Updated ${esc(ago(feed.updated))}; refreshed automatically several times a day.${board ? ` See all ${board.open} roles on ${ext(board.board, `${esc(board.name)}'s job board ↗`)}.` : ''}`;
  showCount('jobs', Math.min(jobsShown, jobs.length), jobs.length, jobs.length === feed.jobs.length ? 'roles' : 'matching roles');
  $('#jobs-more').hidden = jobsShown >= jobs.length;
  $('#jobs-linkedin').href = linkedInJobs({ q, co, remote, days, place: $('#jobs-region').value && $('#jobs-region').selectedOptions[0].text });
  $('#jobs-body').innerHTML = jobs.slice(0, jobsShown).map((j) => `
    <tr><td>${ext(j.url, esc(j.title))}${j.team ? `<br><small class="muted">${esc(j.team)}</small>` : ''}</td>
      <td class="co">${brandMark(j.company, logo[j.company])}${esc(j.company)}</td><td>${esc(j.location)}</td><td class="date">${esc(j.posted ? ago(j.posted) : '')}</td></tr>`).join('')
    || '<tr><td colspan="4">No roles match.</td></tr>';
}

const ROBOT_TYPES = { arm: 'Arm', bimanual: 'Two-arm setup', 'mobile-manipulator': 'Mobile manipulator', mobile: 'Mobile robot', quadruped: 'Quadruped', humanoid: 'Humanoid', desktop: 'Desktop robot' };
const PRICES = ['<$1k', '$1k–10k', '$10k–50k', '$50k+'];
let robotsReady = false;
const compare = new Set(); // robot names ticked for the side-by-side table
async function renderRobots() {
  let feed;
  try { feed = await loadFeed('robots'); } catch (err) { $('#robots-meta').textContent = `Could not load robots (${err.message}).`; return; }
  if (!robotsReady) {
    robotsReady = true;
    for (const tag of [...new Set(feed.robots.flatMap(r => r.stack))].sort()) $('#robots-stack').add(new Option(tag, tag));
    $('#robots-stack').addEventListener('change', renderRobots);
    const types = new Set(feed.robots.map((r) => r.type));
    $('#robots-type').insertAdjacentHTML('beforeend', Object.entries(ROBOT_TYPES).filter(([k]) => types.has(k)).map(([k, v]) => `<option value="${k}">${v}</option>`).join(''));
    $('#robots-price').insertAdjacentHTML('beforeend', PRICES.map((p) => `<option>${esc(p)}</option>`).join(''));
    for (const id of ['#robots-q', '#robots-type', '#robots-use', '#robots-price']) $(id).addEventListener('input', renderRobots);
    $('#robots-list').addEventListener('change', (ev) => {
      const c = ev.target.closest('[data-compare]');
      if (!c) return;
      c.checked ? compare.add(c.dataset.compare) : compare.delete(c.dataset.compare);
      renderCompare(feed);
    });
    $('#robots-compare').addEventListener('click', (ev) => {
      if (!ev.target.closest('[data-clear]')) return;
      const first = [...compare][0];
      compare.clear();
      renderRobots().then(() => (document.querySelector(`[data-compare="${CSS.escape(first)}"]`) || $('#robots-q')).focus({ preventScroll: true }));
    });
  }
  const q = $('#robots-q').value.trim().toLowerCase(), type = $('#robots-type').value, use = $('#robots-use').value, price = $('#robots-price').value;
  const list = feed.robots.filter((r) => (!$('#robots-stack').value || r.stack.includes($('#robots-stack').value)) && (!type || r.type === type) && (!use || r.use.includes(use)) && (!price || r.price === price)
    && (!q || `${r.name} ${r.maker} ${r.summary} ${r.stack.join(' ')}`.toLowerCase().includes(q)));
  $('#robots-meta').textContent = `${feed.robots.length} robots you can buy and use to learn, collect data and train Physical AI models, from sub-$1,000 kits to research humanoids. `
    + `Prices are rough bands from public list prices, last checked ${feed.checked}; check the maker's site for current prices and availability. Listing is not an endorsement.`;
  showCount('robots', list.length, feed.robots.length, 'robots');
  $('#robots-list').innerHTML = list.map((r) => `
    <li class="news-item robot">
      <a class="robot-img news-thumb-ph" style="--t: var(--c-robot)" href="${esc(r.url)}" target="_blank" rel="noopener noreferrer" tabindex="-1" aria-hidden="true">${r.image ? `<img src="${esc(r.image)}" alt="" loading="lazy" referrerpolicy="no-referrer" onload="this.parentNode.classList.remove('news-thumb-ph'); if (this.naturalWidth < this.naturalHeight * 1.4) this.classList.add('fit')" onerror="this.remove()">` : ''}<span>${esc(r.name)}</span></a>
      <p class="meta"><span>${esc(ROBOT_TYPES[r.type] || r.type)}</span> · ${esc(r.use.map((u) => u[0].toUpperCase() + u.slice(1)).join(' & '))}<b class="price">${esc(r.price || 'Price on request')}</b></p>
      <h3>${ext(r.url, `${esc(r.name)} ↗`)}</h3><p class="maker">${esc(r.maker)}</p>
      <p>${esc(r.summary)}</p>
      <p class="tags">${r.stack.map((t) => `<span class="tag">${esc(t)}</span>`).join('')}</p>
      <p class="robot-actions">${mainLink(r.url, 'Official page ↗')}${r.timeline ? ` <a href="#/item/${esc(r.timeline)}">On the timeline</a>` : ''}</p>
      <p class="card-foot2"><label class="check"><input type="checkbox" data-compare="${esc(r.name)}"${compare.has(r.name) ? ' checked' : ''}> Compare<span class="visually-hidden"> ${esc(r.name)}</span></label>${saveItem('Robots', r.name, r.url)}${report('Robot', r.name)}</p>
    </li>`).join('') || '<li class="hint">No robots match.</li>';
  renderCompare(feed);
  document.dispatchEvent(new Event('hub-cards'));
}
function renderCompare(feed) {
  const rows = feed.robots.filter((r) => compare.has(r.name));
  const box = $('#robots-compare');
  box.hidden = !rows.length;
  if (!rows.length) return;
  const field = (label, f) => `<tr><th scope="row">${label}</th>${rows.map((r) => `<td>${f(r)}</td>`).join('')}</tr>`;
  box.innerHTML = `<div class="compare-head"><h3>Compare ${rows.length} robot${rows.length > 1 ? 's' : ''}</h3>`
    + `${rows.length < 2 ? '<span class="muted">Tick another robot to compare.</span>' : ''}<a class="cta" href="compare-robots.html?${rows.map(r=>'item='+encodeURIComponent(r.name)).join('&amp;')}">Full comparison →</a><button type="button" class="ghost" data-clear>Clear</button></div>
    <div class="compare-scroll"><table class="list compare-table">
      <thead><tr><th scope="col"></th>${rows.map((r) => `<th scope="col">${esc(r.name)}</th>`).join('')}</tr></thead>
      <tbody>${field('Maker', (r) => esc(r.maker))}${field('Type', (r) => esc(ROBOT_TYPES[r.type] || r.type))}
        ${field('Price band', (r) => esc(r.price || 'On request'))}${field('For', (r) => esc(r.use.join(' & ')))}
        ${field('Software / stack', (r) => esc(r.stack.join(', ') || 'Not recorded'))}
        ${field('About', (r) => esc(r.summary))}
        ${field('Link', (r) => ext(r.url, 'Official page ↗'))}</tbody></table></div>`;
}

function brandMark(name, src, event = false) {
  const initials = name.split(/\s+/).slice(0,2).map(word => word[0]).join('').toUpperCase();
  const cls = event ? 'event-logo' : 'co-logo';
  const fallback = `<span aria-hidden="true" class="hub-initials ${cls}">${esc(initials)}</span>`;
  if (!src) return fallback;
  return `<img class="${cls}" src="${esc(src)}" alt="" loading="lazy" onerror="this.remove()">${fallback}`;
}

const SEGMENTS = { humanoids: 'Humanoids & general-purpose robots', foundation: 'Robot AI & foundation models', autonomy: 'Autonomous vehicles',
  warehouse: 'Warehouse & logistics', industrial: 'Industrial & construction automation', arms: 'Robot arms & cobots', legged: 'Legged & mobile robots',
  drones: 'Drones', medical: 'Medical & surgical', field: 'Agriculture', home: 'Home, service & delivery', software: 'Sensors, simulation & software' };
let companiesReady = false;
async function renderCompanies() {
  let feed, jobs = { companies: [] };
  try { feed = await loadFeed('companies'); } catch (err) { $('#companies-meta').textContent = `Could not load companies (${err.message}).`; return; }
  try { jobs = await loadFeed('jobs'); } catch { /* the list still works without job links */ }
  if (!companiesReady) {
    companiesReady = true;
    const segs = new Set(feed.companies.map((c) => c.segment));
    $('#companies-seg').insertAdjacentHTML('beforeend', Object.entries(SEGMENTS).filter(([k]) => segs.has(k)).map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join(''));
    $('#companies-country').insertAdjacentHTML('beforeend', [...new Set(feed.companies.flatMap((c) => c.country.split(' / ')))].sort()
      .map((c) => `<option>${esc(c)}</option>`).join(''));
    for (const id of ['#companies-q', '#companies-seg', '#companies-country']) $(id).addEventListener('input', renderCompanies);
    const per = {};
    feed.companies.forEach((c) => c.country.split(' / ').forEach((k) => (per[k] = (per[k] || 0) + 1)));
    const top = Object.entries(per).sort((a, b) => b[1] - a[1]).slice(0, 12);
    $('#companies-countries').innerHTML = `<h3>Where they are</h3><ol>${top.map(([k, n]) =>
      `<li><button type="button" data-country="${esc(k)}"><span>${esc(k)}</span><i style="--w:${(n / top[0][1]) * 100}%"></i><b>${n}</b></button></li>`).join('')}</ol>`;
    $('#companies-countries').addEventListener('click', (ev) => {
      const b = ev.target.closest('[data-country]');
      if (!b) return;
      $('#companies-country').value = $('#companies-country').value === b.dataset.country ? '' : b.dataset.country;
      renderCompanies();
    });
  }
  document.querySelectorAll('#companies-countries [data-country]').forEach((b) => b.setAttribute('aria-pressed', b.dataset.country === $('#companies-country').value));
  const q = $('#companies-q').value.trim().toLowerCase(), seg = $('#companies-seg').value, country = $('#companies-country').value;
  const boards = Object.fromEntries(jobs.companies.map((c) => [c.name, c]));
  const list = feed.companies.filter((c) => (!seg || c.segment === seg) && (!country || c.country.split(' / ').includes(country))
    && (!q || `${c.name} ${c.summary} ${c.country}`.toLowerCase().includes(q)));
  $('#companies-meta').textContent = `${feed.companies.length} companies building Physical AI: robots, robot AI, self-driving, drones, sensors and software. `
    + `Each links to its official website. Last checked ${feed.checked}; listing is not an endorsement.`;
  showCount('companies', list.length, feed.companies.length, 'companies');
  $('#companies-list').innerHTML = list.map((c) => {
    const board = boards[c.name];
    return `
    <li class="news-item company">
      <p class="meta"><span>${esc(SEGMENTS[c.segment] || c.segment)}</span> · ${esc(c.country)}</p>
      <h3>${brandMark(c.name, c.logo)}<a href="company-${c.name.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'')}.html">${esc(c.name)}</a></h3>
      <p>${esc(c.summary)}</p>
      <p class="robot-actions">${ext(c.url, 'Website ↗')}${c.timeline_org ? ` <a href="#/list?q=${encodeURIComponent(`"${c.timeline_org}"`)}">On the timeline</a>` : ''}`
      + `${board ? ` ${ext(board.board, `${board.open} open roles ↗`)}` : ''}${report('Company', c.name)}</p>
    </li>`;
  }).join('') || '<li class="hint">No companies match.</li>';
}

const MODEL_TYPES = { vla: 'Vision-language-action (VLA)', policy: 'Imitation-learning policy', vlm: 'Vision-language & reasoning',
  'world-model': 'World model', perception: 'Perception & 3D vision', navigation: 'Navigation' };
const modelChoices = new Set();
function access(m) {
  return m.access || 'Licence unverified';
}
function showModelComparison(feed) {
  const rows = feed.models.filter(m => modelChoices.has(m.name));
  const box = $('#models-compare');
  box.hidden = !rows.length;
  if (!rows.length) { box.replaceChildren(); return; }
  const field = (label, value) => '<tr><th scope="row">' + label + '</th>' +
    rows.map(m => '<td>' + value(m) + '</td>').join('') + '</tr>';
  box.innerHTML = '<div class="compare-head"><h3>Compare models (' + rows.length + ')</h3>' +
    (rows.length === 1 ? '<span>Choose another model below.</span>' : '') +
    '<a class="cta" href="compare-models.html?' + rows.map(m=>'item='+encodeURIComponent(m.name)).join('&amp;') + '">Full comparison →</a><button class="ghost" type="button" data-clear>Clear</button></div>' +
    '<div class="compare-scroll" tabindex="0"><table class="list compare-table"><thead><tr><th>Model</th>' +
    rows.map(m => '<th scope="col">' + esc(m.name) + '</th>').join('') + '</tr></thead><tbody>' +
    field('Organisation', m => esc(m.org)) + field('Year', m => esc(m.year)) +
    field('Type', m => esc(MODEL_TYPES[m.type])) + field('Access', m => esc(access(m))) +
    field('Parameters', m => esc(m.parameters || 'Not verified')) +
    field('Licence or access details', m => esc(m.licence || 'Licence unverified')) +
    field('Capabilities', m => esc(m.summary)) +
    field('Sources', m => [m.paper && ext(m.paper, 'Publication ↗'), m.code && ext(m.code, 'Repository ↗'),
      m.licence_url && ext(m.licence_url, m.access === 'Limited access' ? 'Access details ↗' : 'Terms ↗')].filter(Boolean).join(' ')) + '</tbody></table></div>';
}
let modelsReady = false;
async function renderModels() {
  let feed;
  try { feed = await loadFeed('models'); } catch (err) { $('#models-meta').textContent = `Could not load models (${err.message}).`; return; }
  if (!modelsReady) {
    modelsReady = true;
    $('#models-type').insertAdjacentHTML('beforeend', Object.entries(MODEL_TYPES).map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join(''));
    for (const v of [...new Set(feed.models.map(access))].sort()) $('#models-access').add(new Option(v, v));
    for (const year of [...new Set(feed.models.map(m => m.year))].sort((a,b) => b-a)) $('#models-year').add(new Option(year, year));
    $('#models-list').addEventListener('change', e => {
      const c = e.target.closest('[data-model-compare]');
      if (!c) return;
      if (c.checked) modelChoices.add(c.dataset.modelCompare);
      else modelChoices.delete(c.dataset.modelCompare);
      showModelComparison(feed);
    });
    $('#models-compare').addEventListener('click', e => {
      if (e.target.closest('[data-clear]')) {
        modelChoices.clear();
        renderModels();
        $('#models-q').focus({preventScroll:true});
      }
    });
    for (const id of ['#models-q', '#models-type', '#models-code', '#models-year', '#models-access']) $(id).addEventListener('input', renderModels);
    document.querySelector('#view-models .view-switch').addEventListener('click', (ev) => {
      const b = ev.target.closest('[data-models-view]');
      if (!b) return;
      document.querySelectorAll('[data-models-view]').forEach((x) => x.setAttribute('aria-pressed', x === b));
      renderModels();
    });
  }
  const asTimeline = document.querySelector('[data-models-view="timeline"]').getAttribute('aria-pressed') === 'true';
  const q = $('#models-q').value.trim().toLowerCase(), type = $('#models-type').value, code = $('#models-code').checked;
  const rights = $('#models-access').value, year = $('#models-year').value;
  const list = feed.models.filter((m) => (!rights || access(m) === rights) && (!year || String(m.year) === year) && (!type || m.type === type) && (!code || m.code)
    && (!q || `${m.name} ${m.org} ${m.summary} ${access(m)} ${m.licence || ''}`.toLowerCase().includes(q)));
  $('#models-meta').textContent = `${feed.models.length} AI models used to give robots perception, reasoning and control: vision-language-action models, `
    + `imitation-learning policies, vision-language models, world models, perception and navigation models. Newest first; a code licence covers the repository and may differ from the terms for weights. Last checked ${feed.checked}.`;
  const card = (m) => {
    const links = [];
    if (m.paper) links.push(m.paper.includes('arxiv.org') ? [m.paper, 'Read paper ↗'] : [m.paper, 'Read announcement ↗']);
    if (m.code) links.push(m.code.includes('huggingface.co') ? [m.code, 'Weights on Hugging Face ↗'] : [m.code, 'Code / weights ↗']);
    const [main, other] = links;
    return `
    <li class="news-item robot model">
      <p class="meta"><span>${esc(MODEL_TYPES[m.type] || m.type)}</span> · ${m.year} <b class="open-badge">${esc(access(m))}</b></p>
      <h3>${ext(main[0], `${esc(m.name)} ↗`)}</h3><p class="maker">${esc(m.org)}</p>
      <p>${esc(m.summary)}</p>
      ${m.licence ? `<p class="hint">${esc(m.licence)} · ${ext(m.licence_url, m.access === 'Limited access' ? 'Access details ↗' : 'Terms ↗')}${m.base_terms ? ' · ' + ext(m.base_terms, 'Base terms ↗') : ''}</p>` : ''}
      <p class="robot-actions">${mainLink(...main)}${other ? ` ${ext(...other)}` : ''}${m.timeline ? ` <a href="#/item/${esc(m.timeline)}">On the timeline</a>` : ''}</p>
      <p class="card-foot2"><label class="check"><input type="checkbox" data-model-compare="${esc(m.name)}"${modelChoices.has(m.name) ? ' checked' : ''}> Compare<span class="visually-hidden"> ${esc(m.name)}</span></label>${saveItem('Models', m.name, m.paper || m.code)}${report('Model', m.name)}</p>
    </li>`;
  };
  showModelComparison(feed);
  showCount('models', list.length, feed.models.length, 'models');
  const years = [...new Set(list.map((m) => m.year))].sort((a, b) => b - a);
  $('#models-list').classList.toggle('models-tl', asTimeline);
  $('#models-list').innerHTML = (asTimeline
    ? years.map((y) => `<li class="tl-year"><h3 class="tl-year-label">${y}</h3><ul class="news models">${list.filter((m) => m.year === y).map(card).join('')}</ul></li>`).join('')
    : list.map(card).join('')) || '<li class="hint">No models match.</li>';
  document.dispatchEvent(new Event('hub-cards'));
}

function deadlineText(e, now = Date.now()) {
  if (!e.deadline) return '';
  if (e.deadline_at) {
    const at = new Date(e.deadline_at);
    if (!Number.isFinite(+at) || now > +at) return '';
    const local = new Intl.DateTimeFormat(undefined, {dateStyle:'medium', timeStyle:'long'}).format(at);
    return e.deadline_for + ' by ' + local + (e.deadline_zone ? ' (' + e.deadline + ' ' + e.deadline_at.slice(11,16) + ' ' + e.deadline_zone + ')' : '');
  }
  // A date alone does not establish a closing instant. Keep it through the last UTC−12 day.
  if (now >= Date.parse(e.deadline + 'T00:00:00Z') + 36 * 3600000) return '';
  return e.deadline_for + ' · ' + eventDates(e.deadline, e.deadline) + ' · Check organiser for closing time';
}
const EVENT_TYPES = { conference: 'Research conference', ros: 'ROS community', industry: 'Industry show', competition: 'Competition', school: 'Summer school' };
const EVENT_REGIONS = { india: 'India', asia: 'Rest of Asia', europe: 'Europe', 'north-america': 'North America' };
const eventDates = (start, end) => new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
  .formatRange(new Date(`${start}T00:00`), new Date(`${end}T00:00`));
let eventsReady = false;
let eventTimer, eventsDrawn;
async function renderEvents() {
  clearTimeout(eventTimer);
  eventTimer = setTimeout(() => { if (state.view === 'events') renderEvents(); }, 60000);
  let feed;
  try { feed = await loadFeed('events'); } catch (err) { $('#events-meta').textContent = `Could not load events (${err.message}).`; return; }
  if (!eventsReady) {
    eventsReady = true;
    for (const [id, names] of [['#events-type', EVENT_TYPES], ['#events-region', EVENT_REGIONS]]) {
      $(id).insertAdjacentHTML('beforeend', Object.entries(names).map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join(''));
      $(id).addEventListener('input', renderEvents);
    }
  }
  const today = new Date().toLocaleDateString('en-CA');  // YYYY-MM-DD in the visitor's time zone
  const upcoming = feed.events.filter((e) => e.end >= today).sort((a, b) => a.start.localeCompare(b.start));
  const type = $('#events-type').value, region = $('#events-region').value;
  const list = upcoming.filter((e) => (!type || e.type === type) && (!region || e.region === region));
  $('#events-meta').textContent = `${upcoming.length} upcoming conferences, ROS meetings, industry shows, competitions and summer schools, soonest first. `
    + `Check the official site before you book.${feed.awaiting?.length ? ` Dates not announced yet: ${feed.awaiting.join(', ')}.` : ''} Last checked ${feed.checked}.`;
  showCount('events', list.length, upcoming.length, 'events');
  const cards = list.map((e) => `
    <li class="news-item robot">
      ${brandMark(e.name, e.logo, true)}
      <p class="meta"><span>${esc(EVENT_TYPES[e.type] || e.type)}</span> · <time datetime="${esc(e.start)}">${esc(eventDates(e.start, e.end))}</time></p>
      <h3>${esc(e.name)}</h3><p class="maker">${esc(e.place)}</p>
      <p>${esc(e.summary)}</p>
      ${deadlineText(e) ? `<p><strong>${esc(deadlineText(e))}</strong> ${e.deadline_source ? ext(e.deadline_source, 'Deadline details ↗') : ''}</p>` : ''}
      <p class="robot-actions">${ext(e.url, 'Official site ↗')} ${report('Event', e.name)}</p>
    </li>`).join('') || '<li class="hint">No upcoming events match.</li>';
  if (cards !== eventsDrawn) $('#events-list').innerHTML = eventsDrawn = cards; // the minute timer must not take the focus away for nothing
}

let papersReady = false;
async function renderPapers() {
  let feed;
  try { feed = await loadFeed('papers'); } catch (err) { $('#papers-meta').textContent = `Could not load papers (${err.message}).`; return; }
  if (!papersReady) {
    papersReady = true;
    const n = {};
    feed.papers.forEach((p) => (n[p.topic] = (n[p.topic] || 0) + 1));
    $('#papers-topic').insertAdjacentHTML('beforeend', Object.entries(feed.topics).filter(([k]) => n[k])
      .map(([k, v]) => `<option value="${k}">${esc(v)} (${n[k]})</option>`).join(''));
    $('#papers-q').addEventListener('input', afterTyping(renderPapers));
    for (const id of ['#papers-topic', '#papers-code']) $(id).addEventListener('input', renderPapers);
    $('#papers-sort').addEventListener('input', (ev) => { state.paperOrder = ev.target.value; commit(); });
    $('#paper-eras').addEventListener('click', (ev) => {
      const b = ev.target.closest('[data-era]');
      if (b) $(`#papers-era-${b.dataset.era}`).scrollIntoView({ behavior: REDUCED ? 'auto' : 'smooth', block: 'start' });
    });
    document.querySelector('#view-papers .view-switch').addEventListener('click', (ev) => {
      const b = ev.target.closest('[data-papers-view]');
      if (!b) return;
      document.querySelectorAll('[data-papers-view]').forEach((x) => x.setAttribute('aria-pressed', x === b));
      renderPapers();
    });
    loadFeed('arxiv').then(({ items: latest }) => {  // the deploy pulls the newest arXiv cs.RO papers several times a day
      if (!latest.length) return;
      $('#papers-latest ul').innerHTML = latest.map((i) => {
        const url = i.url.replace(/v\d+$/, '');
        return `<li><h3>${ext(url, esc(i.title))}</h3><p>${esc(i.summary)}</p><p class="lp-links"><time datetime="${esc(i.date)}">${esc(ago(i.date))}</time>${ext(url.replace('/abs/', '/pdf/'), `PDF<span class="visually-hidden"> of ${esc(i.title)}</span> ↗`)}</p></li>`;
      }).join('');
      $('#papers-latest-meta').textContent = `${latest.length} new robotics papers, refreshed several times a day`;
      $('#papers-latest').hidden = false;
    }).catch(() => {});
  }
  const q = $('#papers-q').value.trim().toLowerCase(), topic = $('#papers-topic').value, code = $('#papers-code').checked;
  $('#papers-sort').value = state.paperOrder;
  const dir = state.paperOrder === 'old' ? -1 : 1;
  const list = feed.papers.filter((p) => (!topic || p.topic === topic) && (!code || p.code)
    && (!q || `${p.title} ${p.authors} ${p.venue} ${p.summary} ${p.year}`.toLowerCase().includes(q)))
    .sort((a, b) => (b.year - a.year) * dir);
  $('#papers-meta').textContent = `${feed.papers.length} important research papers in Physical AI, from Turing (1950) to today's vision-language-action models: `
    + `foundations, perception, SLAM, control, manipulation, locomotion, learning, simulation, datasets and self-driving. `
    + `Titles, authors and years come from arXiv and Crossref; last checked ${feed.checked}.`;
  showCount('papers', list.length, feed.papers.length, 'papers');
  const card = (p) => `
    <li class="news-item paper">
      <p class="meta"><span>${esc(feed.topics[p.topic] || p.topic)}</span> · ${p.year}${p.code ? ' <b class="open-badge">Code</b>' : ''}</p>
      <h3>${ext(p.url, esc(p.title))}</h3>
      <p class="maker">${esc(p.authors)}${p.venue && p.venue !== 'arXiv' ? ` · <i>${esc(p.venue)}</i>` : ''}</p>
      <p>${esc(p.summary)}</p>
      <p class="robot-actions">${ext(p.url, p.url.includes('arxiv.org') ? 'arXiv ↗' : 'Paper ↗')}${p.code ? ` ${ext(p.code, 'Code ↗')}` : ''}${p.timeline ? ` <a href="#/item/${esc(p.timeline)}">On the timeline</a>` : ''}${report('Paper', p.title)}</p>
    </li>`;
  const asTimeline = document.querySelector('[data-papers-view="timeline"]').getAttribute('aria-pressed') === 'true';
  $('#papers-list').hidden = asTimeline;
  $('#papers-story').hidden = $('#paper-eras').hidden = !asTimeline;
  $('#papers-list').innerHTML = asTimeline ? '' : list.map(card).join('') || '<li class="hint">No papers match.</li>';
  if (asTimeline) renderPaperStory(list, feed.topics);
}

// Papers as a scrolling story: the same eras, year marks and alternating cards as the home timeline.
const PAPER_TINT = { foundations: 'event', perception: 'publication', 'slam-nav': 'robot', 'planning-control': 'company', manipulation: 'company',
  locomotion: 'funding', rl: 'software', imitation: 'software', vla: 'robot', 'world-models': 'event', simulation: 'event', datasets: 'publication', driving: 'funding' };
const PAPER_ERA_INTRO = {
  foundations: 'Turing asks whether machines can think, Wiener names cybernetics, and the first papers on planning, control and machine learning set the agenda.',
  behaviour: 'Probabilistic maps, behaviour-based robots and the first neural network that learned to drive: robotics research grows its core toolkit.',
  probabilistic: 'Particle filters, SLAM, SIFT and the DARPA Grand Challenges: robots learn to handle uncertainty in the real world.',
  deep: 'ImageNet-era deep learning reaches robots: learned grasping, deep RL, sim-to-real transfer and end-to-end policies.',
  foundation: 'Transformers and large datasets turn into vision-language-action models, world models and humanoid controllers.',
};
let paperReveal = null;
function renderPaperStory(list, topics) {
  const eras = state.paperOrder === 'old' ? ERAS : [...ERAS].reverse();
  const card = (p, side) => `
  <li class="entry ${side} cat-${PAPER_TINT[p.topic] || 'publication'} sig-2">
    <span class="node" aria-hidden="true">${icon('publication')}</span>
    <article class="card">
      <header class="card-meta"><span class="cat-label">${esc(topics[p.topic] || p.topic)}</span><time datetime="${p.year}">${p.year}</time>${p.code ? '<b class="open-badge">Code</b>' : ''}</header>
      <h3>${ext(p.url, esc(p.title))}</h3>
      <p class="maker">${esc(p.authors)}${p.venue && p.venue !== 'arXiv' ? ` · <i>${esc(p.venue)}</i>` : ''}</p>
      <p class="summary">${esc(p.summary)}</p>
      <footer class="card-foot"><span class="srcs">${ext(p.url, p.url.includes('arxiv.org') ? 'arXiv' : 'Paper')}${p.code ? ext(p.code, 'Code') : ''}${p.timeline ? `<a href="#/item/${esc(p.timeline)}">On the timeline</a>` : ''}</span></footer>
    </article>
  </li>`;
  const out = [], shown = [];
  for (const era of eras) {
    const items = list.filter((p) => p.year >= era.from && p.year <= era.to);
    if (!items.length) continue;
    shown.push(era);
    out.push(`<section class="era era-${era.id}" id="papers-era-${era.id}" aria-labelledby="papers-era-${era.id}-h">
      <header class="era-head"><span class="era-num" aria-hidden="true">${era.n}</span><div>
        <p class="era-years">${era.label} · ${items.length} ${items.length === 1 ? 'paper' : 'papers'}</p>
        <h2 id="papers-era-${era.id}-h">${era.name}</h2><p class="era-intro">${PAPER_ERA_INTRO[era.id] || ''}</p></div></header>
      <ol class="track">`);
    let lastY = null, side = 0;
    for (const p of items) {
      if (p.year !== lastY) {
        const n = items.filter((x) => x.year === p.year).length;
        out.push(`<li class="year-mark" data-year="${p.year}"><span>${p.year}</span>${n > 1 ? `<small>${n} papers</small>` : ''}</li>`);
        lastY = p.year; side = 0;
      }
      out.push(card(p, side++ % 2 ? 'right' : 'left'));
    }
    out.push('</ol></section>');
  }
  $('#papers-story').innerHTML = out.join('') || '<p class="hint">No papers match.</p>';
  $('#paper-eras').innerHTML = shown.map((e) => `<button type="button" class="era-${e.id}" data-era="${e.id}"><b>${e.n}</b> ${esc(e.name)} <small>${e.label}</small></button>`).join('');
  paperReveal?.disconnect();
  const entries = document.querySelectorAll('#papers-story .entry');
  if (REDUCED || !('IntersectionObserver' in window)) { entries.forEach((el) => el.classList.add('in')); return; }
  paperReveal = new IntersectionObserver((l) => l.forEach((it) => {
    if (it.isIntersecting) { it.target.classList.add('in'); paperReveal.unobserve(it.target); }
  }), { rootMargin: '0px 0px -8% 0px' });
  entries.forEach((el) => paperReveal.observe(el));
}

// ---------- boot ----------
// "Skip to content" moves to the content without putting #main in the address, which is kept for the view
document.querySelectorAll('a[href="#main"]').forEach((a) => a.addEventListener('click', (ev) => {
  ev.preventDefault();
  $('#main').scrollIntoView();
  $('#main').focus({ preventScroll: true });
}));
$('#home-latest-switch').hidden = false;
showLatest('news');
$('#home-latest-switch').addEventListener('click', (ev) => {
  const b = ev.target.closest('[data-latest]');
  if (b) showLatest(b.dataset.latest);
});
async function main() {
  drawEarly();
  window.addEventListener('hashchange', drawEarly);
  try {
    const res = await fetch('data/timeline.json');
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    DATA = await res.json();
  } catch (err) {
    loadError = `Could not load the timeline (${err.message}). Please reload the page to try again. The other tabs still work.`;
  }
  DATA.forEach((e) => {
    e._date = toDate(e);
    e._text = [e.title, e.summary, ...e.organizations, ...e.people, ...e.tags].join(' ').toLowerCase();
  });
  DATA.sort((a, b) => a._date - b._date);
  BY_ID = new Map(DATA.map((e) => [e.id, e]));
  YEARS = [Math.min(1940, ...DATA.slice(0, 1).map(yr)), new Date().getFullYear()];
  buildControls();
  if (DATA.length) renderTimelineStats();
  // the sticky toolbar wraps to more rows on a phone; jumps stop just below its real height
  if ('ResizeObserver' in window) new ResizeObserver(() => document.documentElement.style.setProperty('--toolbar-h', `${$('#toolbar').offsetHeight}px`)).observe($('#toolbar'));
  const route = () => {
    if (state && location.hash && !location.hash.startsWith('#/')) return; // in-page anchors are not views, but the first load must still draw
    const prev = state;
    state = parseHash();
    const fresh = history.state === null; // a link was followed; Back and Forward find the mark left here
    if (fresh) history.replaceState({}, '');
    // back/forward that only opens or closes an entry should not rebuild the story
    if (prev && hashFor({ ...prev, item: '' }) === hashFor({ ...state, item: '' })) {
      renderDetail();
      if (prev.item && !state.item) focusOpener(prev.item);
    }
    else {
      lastFocus = null;
      render();
      if (state.item) { // an entry's own address: bring its card into view
        const el = document.querySelector(`#story [data-id="${CSS.escape(state.item)}"]`);
        el?.classList.add('in');
        el?.scrollIntoView({ block: 'center' });
      } else if (prev) {
        if (fresh) scrollTo(0, 0);
        if (fresh || prev.view !== state.view) focusHeading();
      }
    }
  };
  window.removeEventListener('hashchange', drawEarly);
  state = undefined; // from here on route() decides what to draw
  window.addEventListener('popstate', route);
  window.addEventListener('hashchange', route);
  route();
}
main();
