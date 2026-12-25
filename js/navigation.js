// Enhance the existing links in place so the site works without JavaScript too.
(() => {
  const nav = document.querySelector('.topbar .views');
  if (!nav) return;
  const header = nav.parentElement;
  const root = new URL('../', document.currentScript.src);
  const url = path => new URL(path, root).href;
  const make = (tag, cls, text) => {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text) el.textContent = text;
    return el;
  };
  const paths = {
    saved: 'M6 3h12v18l-6-4-6 4Z', menu: 'M3 6h18M3 12h18M3 18h18', search: 'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15l6 6',
    sun: 'M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.4 1.4M17.6 17.6 19 19M5 19l1.4-1.4M17.6 6.4 19 5', moon: 'M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5Z',
    close: 'M5 5l14 14M19 5L5 19', timeline: 'M3 12a9 9 0 1 0 3-6L3 9M3 4v5h5M12 7v5l3 2',
    news: 'M3 5h15v14H5a2 2 0 0 1-2-2ZM18 9h3v8q0 2-3 2M7 9h7M7 13h7',
    paper: 'M5 3h9l5 5v13H5ZM14 3v6h5M9 13h6M9 17h5',
    model: 'M12 2l10 5v10l-10 5-10-5V7ZM2 7l10 5 10-5M12 12v10',
    robot: 'M4 7h16v13H4ZM12 3v4M8 12v2M16 12v2M10 17h4M1 11v5M23 11v5',
    code: 'M7 6l-6 6 6 6M17 6l6 6-6 6M14 3l-4 18',
    chart: 'M4 20V10M11 20V4M18 20v-7M2 20h20',
    office: 'M4 21V3h11v18M15 9h5v12M2 21h20M8 7h3M8 11h3M8 15h3',
    jobs: 'M3 7h18v13H3ZM8 7V4h8v3M3 12h18M12 11v3',
    book: 'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14',
    play: 'M5 3l15 9-15 9Z', events: 'M3 5h18v16H3ZM3 10h18M7 3v4M17 3v4',
    chat: 'M3 4h18v13H9l-6 4ZM8 10h8', heart: 'M12 21 3.5 12.5A5.2 5.2 0 0 1 12 6a5.2 5.2 0 0 1 8.5 6.5Z', info: 'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 11v5M12 7v1'
  };
  function icon(key) {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('aria-hidden', 'true');
    svg.setAttribute('class', 'icon');
    const path = document.createElementNS(svg.namespaceURI, 'path');
    path.setAttribute('d', paths[key]);
    svg.append(path);
    return svg;
  }
  const links = new Map([...nav.querySelectorAll('a')].map(a => [a.textContent.trim(), a]));
  const groups = {
    Research: [
      ['Papers', 'paper', 'Publications and preprints'],
      ['Models', 'model', 'Robot policies and foundation models'],
      ['Datasets', 'paper', 'Robot data and collection resources', 'datasets.html'],
      ['Benchmarks', 'chart', 'Evaluation and test environments', 'benchmarks.html'],
      ['Research labs', 'office', 'Research organizations and institutions', 'labs.html']
    ],
    Technology: [
      ['Robots', 'robot', 'Hardware, specifications and pricing'],
      ['Hardware & compute', 'model', 'Edge platforms and controllers', 'compute.html'],
      ['Sensors', 'model', 'Vision, touch and sensing', 'sensors.html'],
      ['Actuators', 'robot', 'Drives, motors and control', 'actuators.html'],
      ['Simulation', 'model', 'Sim-to-real and synthetic data', 'simulation.html'],
      ['Software frameworks', 'code', 'Tools for building robots', 'frameworks.html']
    ],
    Industry: [
      ['Companies', 'office', 'Robotics companies worldwide'],
      ['Physical AI landscape', 'office', 'Company profiles by industry and country', 'landscape.html'],
      ['Funding', 'chart', 'Investments and acquisitions'],
      ['Funding analytics', 'chart', 'Reported deal trends and currencies', 'funding-analytics.html'],
      ['Jobs', 'jobs', 'Open roles in robotics and AI']
    ],
    Learn: [
      ['Learn', 'book', 'Follow the guided learning path'],
      ['Blogs', 'paper', 'Practical engineering articles'],
      ['Daily Digest', 'timeline', 'Daily verified updates', 'digest/'],
      ['Tutorials & courses', 'play', 'Lessons and videos', 'learn.html#tutorials'],
      ['Projects', 'code', 'Hands-on robotics builds', 'learn.html#projects'],
      ['Documentation', 'book', 'Technical references', 'learn.html#docs']
    ],
    Community: [
      ['Community', 'chat', 'Discord and official social channels'],
      ['Events', 'events', 'Conferences and competitions'],
      ["What’s new", 'timeline', 'Recent additions across the hub', 'new/'],
      ['Support', 'heart', 'Support the free Hub', 'about.html#support'],
      ['About', 'info', 'Sources, methods and contributions']
    ]
  };
  const menus = [];
  for (const [label, entries] of Object.entries(groups)) {
    const group = make('details', 'hub-group');
    const toggle = make('summary', '', label);
    const panel = make('div', 'hub-panel');
    for (const [name, glyph, desc, path] of entries) {
      const a = links.get(name) || make('a', '', name);
      if (path) a.href = url(path);
      a.dataset.hint = desc;
      a.prepend(icon(glyph));
      panel.append(a);
      links.set(name, a);
    }
    group.append(toggle, panel);
    nav.append(group);
    menus.push(group);
    group.addEventListener('toggle', () => {
      if (group.open) for (const other of menus) if (other !== group) other.open = false;
    });
  }
  // One "Compare" link; the comparison pages carry the list of what to compare.
  const compares = [
    ['Compare models', 'compare-models.html', 'Models', 'Side-by-side model access and capabilities'],
    ['Compare robots', 'compare-robots.html', 'Robots', 'Compare price bands and compatibility'],
    ['Compare compute', 'compare-compute.html', 'Compute', 'Compare edge platforms and controllers'],
    ['Compare sensors', 'compare-sensors.html', 'Sensors', 'Compare sensor specifications and SDKs'],
    ['Compare actuators', 'compare-actuators.html', 'Actuators', 'Compare motors and drives'],
    ['Robot Stack Builder', 'stack-builder.html', '', 'Plan a source-linked architecture and parts list']
  ];
  for (const [name, path, , desc] of compares) {
    const a = links.get(name) || make('a', '', name);
    a.href = url(path);
    a.dataset.hint = desc;
    a.remove(); // kept in `links` so search still finds it
    links.set(name, a);
  }
  const compare = make('a', '', 'Compare');
  compare.href = url('compare-models.html');
  nav.insertBefore(compare, menus[2]); // before Industry
  const here = compares.find(c => c[2] && location.pathname.endsWith('/' + c[1]));
  const title = document.querySelector('main h1');
  if (here) compare.setAttribute('aria-current', 'page');
  if (here && title) {
    const bar = make('form', 'stack-actions compare-pick');
    const label = make('label', '', 'What do you want to compare? ');
    const select = make('select');
    for (const c of compares) if (c[2]) select.add(new Option(c[2], url(c[1]), c === here, c === here));
    label.append(select);
    // A button, not onchange: arrow keys on a closed list must not leave the page.
    const builder = make('a', '', 'Robot Stack Builder →');
    builder.href = url('stack-builder.html');
    bar.append(label, make('button', 'ghost', 'Show'), builder);
    bar.onsubmit = e => { e.preventDefault(); location.href = select.value; };
    title.after(bar);
  }
  const control = (glyph, label) => {
    const button = make('button', 'hub-control');
    button.type = 'button';
    button.setAttribute('aria-label', label);
    button.title = label;
    button.append(icon(glyph));
    return button;
  };
  const menu = control('menu', 'Menu');
  const search = control('search', 'Search Physical AI Hub');
  menu.classList.add('hub-menu');
  nav.id = 'hub-nav';
  menu.setAttribute('aria-controls', nav.id);
  menu.setAttribute('aria-expanded', 'false');
  header.insertBefore(menu, nav);
  const savedButton = control('saved', 'Saved items');
  // Theme: follows the device until this button picks the other one.
  const device = matchMedia('(prefers-color-scheme: light)');
  const isLight = () => (document.documentElement.dataset.theme || (device.matches ? 'light' : 'dark')) === 'light';
  const themeButton = control('moon', 'Switch theme');
  const showTheme = () => {
    const label = 'Switch to ' + (isLight() ? 'dark' : 'light') + ' theme';
    themeButton.setAttribute('aria-label', label);
    themeButton.title = label;
    themeButton.replaceChildren(icon(isLight() ? 'moon' : 'sun'));
  };
  themeButton.onclick = () => {
    const next = isLight() ? 'dark' : 'light';
    // Choosing what the device already uses goes back to following the device.
    const follow = next === (device.matches ? 'light' : 'dark');
    if (follow) delete document.documentElement.dataset.theme;
    else document.documentElement.dataset.theme = next;
    try {
      if (follow) localStorage.removeItem('physical-ai-hub-theme');
      else localStorage.setItem('physical-ai-hub-theme', next);
    } catch { /* storage blocked: the choice lasts until reload */ }
    showTheme();
  };
  device.addEventListener('change', showTheme);
  showTheme();
  header.append(themeButton, savedButton, search);
  header.classList.add('hub-header');
  const dock = make('nav', 'hub-dock');
  dock.setAttribute('aria-label', 'Shortcuts');
  const shortcuts = new Map();
  for (const [label, glyph] of [['Timeline','timeline'], ['News','news'], ['Robots','robot'], ['Models','model'], ['Learn','book']]) {
    const a = make('a', '', label);
    a.href = links.get(label).href;
    a.prepend(icon(glyph));
    shortcuts.set(label, a);
    dock.append(a);
  }
  document.body.append(dock);
  function updateCurrent() {
    if (location.pathname.endsWith('/learn.html') || location.pathname.endsWith('/new/') || location.pathname.endsWith('/about.html')) {
      const exact = [...links.values()].find(a => a.href === location.href);
      const active = exact || links.get(location.pathname.endsWith('/about.html') ? 'About' : location.pathname.endsWith('/new/') ? 'What’s new' : 'Learn');
      for (const a of links.values()) {
        if (a === active) a.setAttribute('aria-current', 'page');
        else a.removeAttribute('aria-current');
      }
    }
    for (const group of menus) group.classList.toggle('selected', !!group.querySelector('a[aria-current]'));
    for (const [name, a] of shortcuts) {
      if (links.get(name).hasAttribute('aria-current')) a.setAttribute('aria-current', 'page');
      else a.removeAttribute('aria-current');
    }
  }
  if (document.querySelector('#view-story')) {
    new MutationObserver(updateCurrent).observe(nav, {subtree:true, attributes:true, attributeFilter:['aria-current']});
  }
  updateCurrent();
  function collapse() {
    for (const group of menus) group.open = false;
    nav.classList.remove('expanded');
    menu.setAttribute('aria-expanded', 'false');
  }
  menu.onclick = () => {
    if (nav.classList.contains('expanded')) return collapse();
    nav.classList.add('expanded');
    menu.setAttribute('aria-expanded', 'true');
    nav.scrollTop = 0;
  };
  document.addEventListener('click', e => {
    if (!header.contains(e.target) || e.target.closest('a')) collapse();
  });
  header.addEventListener('focusout', e => {
    if (e.relatedTarget && !header.contains(e.relatedTarget)) collapse();
  });
  document.addEventListener('keydown', e => {
    if (e.key !== 'Escape') return;
    const open = menus.find(g => g.open);
    if (open) { open.open = false; open.firstElementChild.focus(); }
    else if (nav.classList.contains('expanded')) { collapse(); menu.focus(); }
  });
  window.addEventListener('hashchange', () => { collapse(); updateCurrent(); });
  matchMedia('(max-width: 74rem)').addEventListener('change', collapse);

  // Load the site's public records only on first search. Never interpolate feed HTML.
  const dialog = make('dialog', 'hub-search');
  dialog.setAttribute('aria-label', 'Search Physical AI Hub');
  const line = make('div', 'hub-input');
  const input = make('input');
  input.type = 'search';
  input.placeholder = 'Search all sections';
  input.setAttribute('aria-label', input.placeholder);
  const close = control('close', 'Close search');
  const status = make('p');
  status.setAttribute('role', 'status');
  const list = make('div', 'hub-results');
  line.append(icon('search'), input, close);
  const filters = make('div', 'hub-filters');
  const scope = make('select');
  scope.setAttribute('aria-label', 'Search in');
  scope.add(new Option('All sections', ''));
  for (const label of ['Section','Timeline','Funding','News','Models','Papers','Robots','Companies','Jobs','Events','Learn','Videos','Blogs','Daily Digest','Hardware & compute','Sensors','Actuators'])
    scope.add(new Option(label, label));
  const savedOnly = make('button', 'ghost', 'Saved');
  savedOnly.type = 'button';
  const storageKey = 'physical-ai-hub-saved-v1';
  let saved = new Map(), temporary = false;
  // Read again before every change: another tab, or a page left with Back, may have saved something since.
  function readSaved() {
    if (temporary) return;
    let raw, data;
    try { raw = localStorage.getItem(storageKey); } catch { temporary = true; return; }
    try { data = JSON.parse(raw); } catch { /* damaged list: start again */ }
    saved = new Map((Array.isArray(data) ? data : [])
      .filter(item => typeof item?.title === 'string' && typeof item.label === 'string' && /^https?:\/\//i.test(item.href))
      .map(item => [item.href, item]));
  }
  readSaved();
  let onlySaved = false;
  function updateButtons() {
    savedOnly.setAttribute('aria-pressed', String(onlySaved));
    savedOnly.textContent = 'Saved (' + saved.size + ')';
    savedButton.classList.toggle('has-saved', saved.size > 0);
    document.querySelectorAll('button[data-save-url]').forEach(b => {
      const active = saved.has(b.dataset.saveUrl);
      b.setAttribute('aria-pressed', String(active));
      b.textContent = active ? 'Saved' : 'Save';
      b.setAttribute('aria-label', (active ? 'Unsave ' : 'Save ') + b.dataset.saveTitle);
    });
  }
  function toggle(item) {
    readSaved();
    if (saved.has(item.href)) saved.delete(item.href);
    else saved.set(item.href, {label:item.label, title:item.title, href:item.href});
    try { localStorage.setItem(storageKey, JSON.stringify([...saved.values()])); }
    catch { temporary = true; }
    updateButtons();
    if (dialog.open && onlySaved) render();
    if (temporary) status.textContent = 'Browser storage unavailable. Saves last until reload.';
  }
  function saveControl(item) {
    const b = make('button', 'hub-save');
    b.type = 'button';
    b.dataset.saveUrl = item.href;
    b.dataset.saveTitle = item.title;
    b.onclick = () => {
      const place = [...list.children].indexOf(b.parentElement);
      toggle(item);
      if (!b.isConnected) (list.children[Math.min(place, list.children.length - 1)]?.querySelector('.hub-save') || savedOnly).focus();
    };
    return b;
  }
  document.addEventListener('click', e => {
    const b = e.target.closest('[data-save-card]');
    if (!b) return;
    e.stopPropagation();
    toggle({title:b.dataset.saveTitle, href:b.dataset.saveUrl, label:b.dataset.saveCard});
  }, true);
  document.addEventListener('hub-cards', updateButtons);
  const refreshSaved = () => {
    readSaved();
    updateButtons();
    if (dialog.open && onlySaved) render();
  };
  window.addEventListener('storage', e => { if (e.key === storageKey || e.key === null) refreshSaved(); });
  window.addEventListener('pageshow', e => { if (e.persisted) refreshSaved(); });
  filters.append(scope, savedOnly);
  dialog.append(line, filters, status, list);
  updateButtons();
  document.body.append(dialog);
  let loading, jobLoading, ready = false, jobsReady = false, missing = 0;
  const records = [];
  const normalize = s => s.toLowerCase().replace(/[-_]/g, ' ');
  function add(label, title, href, more = '') {
    if (!title || !href || !/^https?:\/\//i.test(href)) return;
    records.push({label, title, href, name: normalize(title), terms:normalize(label + ' ' + title + ' ' + more)});
  }
  for (const [name, a] of links) add('Section', name, a.href, a.dataset.hint);
  const sources = [
    ['timeline', '', 'Timeline'], ['blogs', '', 'Blogs'], ['papers','papers','Papers'],
    ['models','models','Models'], ['robots','robots','Robots'], ['companies','companies','Companies'],
    ['events','events','Events'], ['learn','items','Learn'], ['news','items','News'],
    ['tutorials','items','Videos'], ['jobs','jobs','Jobs'],
    ['hardware','products','Hardware & compute'], ['sensors','products','Sensors'], ['actuators','products','Actuators']
  ];
  async function load([file, key, label]) {
    try {
      const response = await fetch(url('data/' + file + '.json'));
      if (!response.ok) throw new Error();
      const data = await response.json();
      for (const x of key ? data[key] : data) {
        let href = x.url || x.paper || x.code;
        let kind = label;
        if (file === 'timeline') {
          href = url('e/' + x.id + '.html');
          if (x.category === 'funding') kind = 'Funding';
        }
        if (file === 'blogs') href = url('blog-' + x.slug + '.html');
        if (file === 'models' && !href) href = url('#/models?q=' + encodeURIComponent(x.name));
        if (file === 'companies') href = url('company-' + x.name.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'') + '.html');
        if (['hardware','sensors','actuators'].includes(file)) href = url('hardware-' + x.id + '.html');
        if (file === 'jobs') kind += ' · ' + x.company + (x.location ? ' · ' + x.location : '');
        add(kind, x.title || x.name, href, [x.summary,x.maker,x.org,x.tags,x.category,x.authors,x.by,x.place,x.source,x.location,x.country,x.date,x.year, ...(Array.isArray(x.specs) ? x.specs : []).map(s => s.value)].join(' '));
      }
    } catch { missing++; }
  }
  async function loadIndex() {
    try {
      const res = await fetch(url('data/search.json'));
      if (!res.ok) throw new Error();
      const rows = await res.json();
      if (!Array.isArray(rows) || !rows.every(r => Array.isArray(r) && r.length === 4)) throw new Error();
      for (const [kind, title, href, terms] of rows) if (!kind.startsWith('Jobs · ')) add(kind, title, url(href), terms);
    } catch { await Promise.all(sources.filter(x => x[0] !== 'jobs').map(load)); }
  }
  async function loadJobs() {
    try {
      const res = await fetch(url('data/search-jobs.json'));
      if (!res.ok) throw Error();
      const rows = await res.json();
      if (!Array.isArray(rows) || !rows.every(r => Array.isArray(r) && r.length === 4)) throw Error();
      for (const [kind,title,href,terms] of rows) add(kind,title,url(href),terms);
    } catch { await load(sources.find(x => x[0] === 'jobs')); }
  }
  function render(limit = 40) {
    if (!onlySaved && (scope.value === 'Jobs' || (!scope.value && input.value.trim())) && !jobLoading) {
      jobLoading = loadJobs().then(() => { jobsReady = true; render(); });
    }
    const q = normalize(input.value.trim());
    const words = q.split(/\s+/);
    const rank = r => r.name === q ? 0 : r.name.startsWith(q) ? 1 : r.name.includes(q) ? 2 : 3;
    const pool = onlySaved ? [...saved.values()].reverse().map(r => ({...r, name:normalize(r.title), terms:normalize(r.label + ' ' + r.title)})) : records;
    const matches = pool.filter(r => (!scope.value || r.label.split(' · ')[0] === scope.value) &&
      (q ? words.every(w => r.terms.includes(w)) : onlySaved || scope.value || r.label === 'Section'));
    if (q) matches.sort((a,b) => rank(a)-rank(b));
    const jobsPending = jobLoading && !jobsReady && !onlySaved && (!scope.value || scope.value === 'Jobs');
    const pending = !onlySaved && (!ready || jobsPending);
    status.textContent = (onlySaved && !saved.size ? 'Use Save beside a result to keep it in this browser.' :
      (q || onlySaved || scope.value) ? (matches.length ? 'Showing ' + Math.min(limit,matches.length) + ' of ' + matches.length + ' matches' : pending ? 'Loading search…' : 'No matches. Try a different term.') : 'Browse sections')
      + (jobsPending && matches.length ? ' · Loading job matches…' : '') + (missing ? ' · Some sources unavailable' : '') + (temporary ? ' · Session only' : '');
    list.replaceChildren();
    for (const r of matches.slice(0,limit)) {
      const a = make('a');
      a.href = r.href;
      const external = a.origin !== root.origin;
      if (external) { a.target = '_blank'; a.rel = 'noopener noreferrer'; }
      a.append(make('small', '', r.label + (external ? ' ↗' : '')), make('span', '', r.title));
      const row = make('div', 'hub-result');
      row.append(a, saveControl(r));
      list.append(row);
    }
    updateButtons();
    if (matches.length > limit) {
      const more = make('button', 'ghost', 'Show more results');
      more.onclick = () => {
        render(limit + 40);
        list.children[limit]?.querySelector('a')?.focus();
      };
      list.append(more);
    }
    if (limit === 40) list.scrollTop = 0;
  }
  scope.onchange = () => render();
  savedOnly.onclick = () => { onlySaved = !onlySaved; scope.value = ''; input.value = ''; render(); };
  savedButton.onclick = () => openSearch(true);
  search.onclick = () => openSearch(false);
  function openSearch(savedMode) {
    onlySaved = savedMode;
    scope.value = '';
    input.value = '';
    collapse();
    dialog.showModal();
    input.focus();
    input.select();
    render();
    if (!loading) {
      if (!savedMode) status.textContent = 'Loading search…';
      loading = loadIndex().then(() => { ready = true; render(); });
    }
  };
  input.oninput = () => render();
  input.onkeydown = e => {
    if (e.key === 'Enter' && input.value.trim()) list.querySelector('a')?.click();
    if (e.key === 'ArrowDown') { e.preventDefault(); list.querySelector('a')?.focus(); }
  };
  close.onclick = () => dialog.close();
  list.onclick = e => { if (e.target.closest('a')) dialog.close(); };
  dialog.onclick = e => { if (e.target === dialog) dialog.close(); };
})();
