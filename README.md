# Physical AI Hub

*Everything about AI that sees, thinks and moves, in one place.* Live at https://physicalaihub.in/, built by [RUNTIME Robotics](https://runtimerobotics.com/).

An interactive history of **Physical AI**, AI that senses and acts in the physical world. It runs from Grey Walter's robot tortoises (1948) to today's vision-language-action models and humanoids. It covers papers, software frameworks, robots, companies and funding, and every entry links to its source.

- **Timeline** (the home page), with a Story / List switch:
  - **Story**: a scrolling timeline in five eras. Cards sit on either side of a central spine, and key milestones and funding amounts are highlighted
  - **List**: a sortable table that becomes stacked cards on phones
  - **Overview strip**: a mini chart of entries per year that stays at the top of the page. Click a year to jump to it, and it shows where you are as you scroll
- **Funding**: disclosed deal totals per year, plus the deals as a timeline by year (following the Newest / Oldest first order) or a table
- **News**: robotics stories of the last 7 days from about 40 sites (`FEEDS` in `scripts/update_feeds.py`), each with a picture, as a newest-first timeline by day or a list. Earlier stories move to the Older news page (`data/news-archive.json`, which each deploy carries over from the live site)
- **Papers**: about 230 important research papers (`data/papers.json`) by topic, with titles, authors and years from arXiv and Crossref, code links, and a live list of the newest arXiv cs.RO papers; shown as a scrolling timeline by era (or a list), newest or oldest first
- **Robots**: robots you can buy to learn and train Physical AI models (`data/robots.json`), with type, price band, supported frameworks, a photo (required) and the maker's official page
- **Models**: AI models for robots (`data/models.json`): VLAs, imitation-learning policies, vision-language and reasoning models, world models, perception and navigation models, each with its paper and official code or weights; shown as a timeline by year or as a list
- **Companies**: a directory of about 225 Physical AI companies from over 20 countries (`data/companies.json`) by area and country, with logos and links to their website, timeline entries and open roles
- **Jobs**: open roles at about 80 Physical AI companies, read from their public Greenhouse, Ashby, Lever, Workable and SmartRecruiters job boards
- **Events**: upcoming conferences, ROSCons, industry shows, competitions and summer schools (`data/events.json`), soonest first, with the official site for each and its logo where there is one (`assets/events/`); past events are hidden automatically
- **Community**: the invite to the Physical AI Hub Discord server, and how to suggest or correct entries (static text in `index.html`)
- **Learn**: a guided tour of the field; tutorials and courses, hands-on projects, documentation and software frameworks (`data/learn.json`), filterable by topic and level; plus the latest tutorial videos (with thumbnails) from NVIDIA, Google DeepMind, MATLAB, The Construct, Articulated Robotics and Robocademy, read from their YouTube channel feeds into `data/tutorials.json` every 6 hours

News and jobs (`data/news.json`, `data/jobs.json`) are refreshed several times a day by the Pages workflow, which runs `scripts/update_feeds.py` and redeploys. Add a company or feed by editing the lists at the top of that script. Timeline entries are still added by hand, because each one needs a checked source.
- Search, category, tag and year filters, and a "key milestones only" toggle. The filter state is kept in the URL so views can be shared, and each entry has its own link (`#/item/<id>`)

It is a static site: plain HTML, CSS and JS with no build step and no JavaScript libraries. Fonts (Inter, Space Grotesk) load from Google Fonts.

## Run locally

```bash
python3 -m http.server 8000
```

Then open http://localhost:8000. Opening `index.html` directly from disk won't work, because browsers block `fetch` of local files.

## Publish on GitHub Pages

1. Create a GitHub repository and push this folder to its `main` branch.
2. In the repository, open **Settings → Pages → Build and deployment → Source** and choose **GitHub Actions**.
3. Every push to `main` runs `.github/workflows/pages.yml`, which validates the data, checks links (warnings only) and deploys. The site appears at `https://<user>.github.io/<repo>/`.
4. If you fork this, change the `og:image` URL in `index.html` to your own `https://<user>.github.io/<repo>/assets/og-image.png`.

## Project layout

```
index.html, about.html, 404.html
css/style.css
js/app.js              # data loading, filters, routing, story/list/funding views
js/analytics.js        # Google Analytics, only after the visitor accepts
data/timeline.json     # all content (CC BY 4.0)
scripts/validate.py    # schema check (run in CI): timeline, robots, companies, models, papers, learn, events
scripts/check_links.py # link check; prints arXiv/DOI titles for comparison
scripts/build_pages.py # at deploy: e/<id>.html entry pages, papers/ robots/ models/ companies/ funding/ news/ jobs/ events/ tab pages, new/ (What's new), sitemap.xml, feed.xml (RSS) and data/added.json
assets/                # favicon, social image
assets/events/         # event logos, small copies from the organisers' sites; they remain their owners' trademarks
assets/img/            # entry images from Wikimedia Commons (each under its own licence)
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). To add a milestone, edit `data/timeline.json` and open a PR.

## License

The code is under the MIT license ([LICENSE](LICENSE)). The timeline data (`data/timeline.json`) is under CC BY 4.0 ([data/LICENSE](data/LICENSE)). Images in `assets/img/` come from Wikimedia Commons and keep their own licences. Each entry's `image` field records the author, licence and source.

### Daily Digest and social sharing

The [Daily Digest](https://physicalaihub.in/digest/) consolidates committed editorial updates into dated, shareable web pages with a downloadable original cover, social preview metadata and links to LinkedIn and X. The reporting window is 20:00–20:00 IST; commits at or after the cutoff belong to the next issue. An in-progress issue can be browsed before cutoff; only completed issues enter the dedicated [digest RSS](https://physicalaihub.in/digest/feed.xml). If there are no editorial changes, no empty issue is generated. Scheduled Pages builds may be delayed. Live news and individual job vacancies are linked separately rather than reconstructed from incomplete historical caches.

For Buffer, use the direct integration below. The dedicated digest RSS feed is also suitable for other feed readers and integrations. Existing Discord delivery remains independent.

Local build: install Pillow (`python3 -m pip install pillow`) and run `python3 scripts/build_pages.py` from a full Git checkout. Generated digest pages and images are not committed.

#### Direct Buffer integration

The Buffer workflow uses the repository Actions secret `BUFFER_API_KEY`. It runs a read-only authentication and post-history check on changes to its scripts or manual dispatch; it never posts on those triggers. After successful Pages deployment, it considers only a finalized digest for the current IST date, at or after 20:00 IST. It requires exactly one Buffer organization and one LinkedIn, Instagram and X channel apiece, uploads the original public digest cover to Buffer, and requests immediate automatic publishing with platform-specific captions. Delayed deploys may publish later that evening; no historical backfill. Existing Buffer posts (including draft and error states) for that digest are skipped, avoiding automatic duplicate posts. Do not configure a second RSS-to-Buffer automation for the same channels. The API key requires account/channel and post read/write scopes and asset upload permission. Check Buffer for final delivery; API acceptance alone is not proof of visible delivery.

The digest selects up to six highlights from verified editorial additions, prioritizing timeline milestones, funding, models, robots and research while mixing categories and avoiding repeated titles. The same highlights appear in the article, RSS and social captions. LinkedIn and Instagram show up to five, and X uses a shorter caption. The cover uses an original AI-generated, generic robotics illustration and overlays the issue date, two headline titles and counts; it does not depict any particular listed robot.

The digest archive uses cover cards and a featured latest issue. Issue pages present a cover, share links, at-a-glance counts, linked highlights, section navigation and categorized bullet lists with source-linked titles and summaries, plus corrections and adjacent-issue navigation. All layouts are responsive and retain the existing issue permalinks and RSS format.

### Daily social artwork

Each issue gets both a 1200×630 landscape cover (LinkedIn, X, website) and a 1080×1350 portrait cover (Instagram), dynamically composed from the current issue date, actual verified headlines and counts. The original AI-illustrated scene and color palette rotate with the weekday, with perception, navigation, manipulation, humanoids, robot learning, quadrupeds and field robotics themes. To supply an original one-off illustration for a given date, add `assets/digest-art/YYYY-MM-DD.jpg` before that issue's cutoff. The deterministic build uses it instead of the weekly scene and preserves the fallback if no daily art is available. Only generic original imagery is allowed; never represent an illustrated robot as a real listed product. The publisher validates image dimensions, uploads the correct platform variants, and retains the same completed-issue cutoff and duplicate prevention.

### Homepage and Explore directories

The home page is a dashboard. The original interactive timeline remains at `/#/story`; existing hash links still work. The build generates eight crawlable, filterable resource pages at `datasets.html`, `benchmarks.html`, `simulation.html`, `frameworks.html`, `compute.html`, `sensors.html`, `actuators.html` and `labs.html`. They reuse sourced records in `data/papers.json`, `data/learn.json` and `data/companies.json`. The selection rules live in `scripts/build_directories.py`. A record may appear in multiple views, but it is still one editorial record, not an additional digest item. Compute, sensor, actuator and lab pages are initial resource directories, not complete specification or purchasing catalogues. Add eligible new resources to the existing data files; update the selection rules only when needed. Generated pages and `data/home.json` are not committed.

### Research and industry tools

The Pages build creates shareable robot and model comparison pages, one company profile for each existing company, a sector/country landscape, and funding analytics. No independent editorial records are created. The comparisons read the live catalogues and leave unavailable structured specifications marked as not recorded. Profiles use exact organization names and the existing explicit timeline alias; missing links are not proof that a company lacks a product. Funding analytics distinguishes original-currency amounts, sourced USD equivalents and explicitly non-completed deals; country associations are conservative, not recipient-country estimates. The generated homepage summary also includes recent existing items and collection counts. All pages are in the sitemap; generated HTML and data are not committed. See `scripts/build_insights.py`, `js/insights.js` and `scripts/test_insights.py`.

### Product catalogues

Hardware & compute, Sensors and Actuators retain their existing URLs and related-resource lists, and now show independently curated physical products. Source data is in `data/hardware.json`, `data/sensors.json`, and `data/actuators.json`. Each product has a stable kebab-case ID, manufacturer, category, summary, individual source-backed specifications, product/documentation/tutorial links, optional SDK links and an ISO checked date. Listed prices are original-currency manufacturer figures as of the checked date, not live quotes or guaranteed stock. Product tiles and detail pages (generated as `hardware-<id>.html`) use clearly labelled AI-generated conceptual illustrations where available. These are not official photos, exact mechanical depictions or wiring diagrams; manufacturer links remain authoritative. The exceptions are manufacturer photos listed in `PHOTOS` in `scripts/build_catalogue.py`, stored in `assets/catalogue/photos/`, captioned with the maker's name and remaining the maker's property. Original generated sheets are stored in `assets/catalogue/`, with stable ID mappings in `scripts/build_catalogue.py`. New products use clearly labelled category illustrations where a matching reviewed category exists; otherwise they remain text-only. New stable IDs appear in What's new, RSS, daily digest and Discord Technology summaries, with links to product detail pages; checked-date-only changes are not news. Buffer uses the daily digest highlights. Product pages are indexed in the sitemap and global search. Existing Learn records are retained separately, not copied as product records. To maintain the catalogues, verify the exact hardware variant, original sources and compatible integrations; update only claims actually checked and omit unverified numbers. Run `python3 scripts/validate.py` and `python3 scripts/build_pages.py` before publishing. The existing link checker also checks catalogue URLs.

### Engineering tools and quality checks
Compare compute, sensors and actuators at `compare-compute.html`, `compare-sensors.html` and `compare-actuators.html`. Comparisons keep each product's recorded specification labels, units, operating conditions, links and check date; unknown values are not estimated. The `stack-builder.html` planner combines catalogue components and Learn frameworks with quantities, user-entered supplier quotes in a single currency, CSV export and a platform-specific review checklist. It is a preliminary planning aid, not a verified compatible system or wiring design. Changing currency clears entered quotes rather than converting them.

The generated search index separates jobs so section-specific searches need not load the larger jobs index; repeated postings sharing company, title and URL retain all recorded locations in one result. Product cards show check dates and request rechecking after 90 days. From the 23 December 2026 reporting window onward, Daily Digest includes commits touching editorial files regardless of subject, without counting code-only edits as news. Earlier issues retain their historical selection logic.

Pages CI runs offline Python tests and, on non-scheduled runs, a local Chromium smoke test for desktop and 390px mobile Timeline, comparison, parts planner and catalogue filters. These tests do not post to social networks. CSS and JavaScript asset references are versioned by the deploy SHA.

### Workstations

`workstations.html` lists desktop machines for Physical AI development (not robot-mounted compute): a tier guide, vendor systems, custom parts lists and buying checks, all from `data/workstations.json`. Prices are rough USD bands, never exact figures. Link only to official maker or system-builder pages, record only specifications those pages state, and update `checked` after rechecking.

## Blog images

A post in `data/blogs.json` may have a `cover`, and each section may have a `figure`: `{"src": "assets/blog/<slug>/name.png", "alt": "...", "caption": "...", "width": 1200, "height": 627}`. Use only images made for the Hub or with a licence that permits reuse, and credit them in the caption. The cover is also the link preview on LinkedIn and X.

A section may also name a `widget` (an interactive calculator from `js/blog-widgets.js`): `capture-point`, `pixel-depth`, `timing-error` or `fleet-trials`.
