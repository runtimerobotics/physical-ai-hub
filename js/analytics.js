// Google Analytics, loaded only after the visitor accepts. Nothing is sent or stored by Google before that.
(() => {
  const ID = 'G-SCV4Z6N363', KEY = 'pai-analytics';
  let choice = null, last;
  try { choice = localStorage.getItem(KEY); } catch { /* private mode: ask again next time */ }
  const save = (v) => { choice = v; try { localStorage.setItem(KEY, v); } catch { /* ignore */ } };
  window.dataLayer = [];
  function gtag() { window.dataLayer.push(arguments); }

  // one view per tab: filters and search text in the # part are never sent
  window.pageView = () => {
    const tab = location.hash.match(/^#\/([a-z]+)/)?.[1];
    const path = tab ? `/${tab}` : location.pathname;
    if (choice !== 'yes' || path === last) return;
    last = path;
    gtag('set', { page_location: location.origin + path + location.search, page_title: document.title });
    gtag('event', 'page_view');
  };

  function start() {
    gtag('js', new Date());
    gtag('config', ID, { send_page_view: false });
    if (location.hostname === 'physicalaihub.in') { // local previews are not visits
      const s = document.createElement('script');
      s.async = true;
      s.src = `https://www.googletagmanager.com/gtag/js?id=${ID}`;
      document.head.append(s);
    }
  }

  function ask() {
    const bar = document.createElement('section');
    bar.className = 'consent';
    bar.setAttribute('aria-label', 'Analytics choice');
    bar.innerHTML = `<p>May we use Google Analytics cookies to count visits and see which pages are useful? <a href="/about.html#privacy">Privacy</a></p>
      <div><button type="button" class="ghost" data-choice="no">Decline</button> <button type="button" class="ghost" data-choice="yes">Accept</button></div>`;
    const size = new ResizeObserver(() => document.documentElement.style.setProperty('--consent-h', `${bar.offsetHeight + 16}px`));
    bar.addEventListener('click', (e) => {
      const v = e.target.dataset.choice;
      if (!v) return;
      save(v);
      size.disconnect();
      bar.remove();
      document.documentElement.style.removeProperty('--consent-h');
      if (v === 'yes') { start(); window.pageView(); }
    });
    document.querySelector('.skip').after(bar);
    size.observe(bar);
  }

  if (choice === 'yes') start();
  else if (choice !== 'no') ask();
  if (!document.querySelector('script[type="module"]')) window.pageView(); // the app calls it itself, once the tab is drawn

  // About page: forget the choice, delete Google's cookies and ask again
  document.getElementById('analytics-reset')?.addEventListener('click', () => {
    try { localStorage.removeItem(KEY); } catch { /* ignore */ }
    for (const c of document.cookie.split('; ')) {
      const name = c.split('=')[0];
      if (name.startsWith('_ga')) for (const d of ['', `; domain=${location.hostname}`]) document.cookie = `${name}=; max-age=0; path=/${d}`;
    }
    location.reload();
  });
})();
