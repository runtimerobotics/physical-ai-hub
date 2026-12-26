#!/usr/bin/env python3
"""Build the files search engines and feed readers need, from data/timeline.json:

  e/<id>.html      one static page per entry (the app itself lives behind #/ links, which Google mostly ignores)
  <tab>/index.html one static page per tab (papers/, robots/, models/, companies/, funding/, news/, jobs/, events/) listing every item
  new/index.html   "What's new": the items of the RSS feed as a normal page, grouped by the day they were added
  sitemap.xml      every page of the site
  feed.xml         RSS feed of the newest items in every tab except News and Jobs
  data/added.json  {id: date the entry was first committed}, for the "New on the hub" strip

Run at deploy by .github/workflows/pages.yml (needs the full git history for the added dates).
These files are generated, so they are not committed. Standard library only.
"""
import html
import build_digest
import build_directories
import build_catalogue
import build_insights
import build_workstations
import json
import pathlib
import re
import subprocess
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from urllib.parse import quote

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = "https://physicalaihub.in/"
REPO = "https://github.com/runtimerobotics/physical-ai-hub"
NEW_DAYS, FEED_SIZE = 7, 100  # What's new and the RSS feed go back this many days, and hold at least this many items
TABS = [("story", "Timeline", "#/story"), ("news", "News", "news/"), ("funding", "Funding", "funding/"), ("papers", "Papers", "papers/"),
        ("robots", "Robots", "robots/"), ("models", "Models", "models/"), ("companies", "Companies", "companies/"), ("jobs", "Jobs", "jobs/"), ("events", "Events", "events/")]
# Same names as SEGMENTS, ROBOT_TYPES, MODEL_TYPES and EVENT_TYPES in js/app.js
SEGMENTS = {"humanoids": "Humanoids & general-purpose robots", "foundation": "Robot AI & foundation models", "autonomy": "Autonomous vehicles",
            "warehouse": "Warehouse & logistics", "industrial": "Industrial & construction automation", "arms": "Robot arms & cobots",
            "legged": "Legged & mobile robots", "drones": "Drones", "medical": "Medical & surgical", "field": "Agriculture",
            "home": "Home, service & delivery", "software": "Sensors, simulation & software"}
ROBOT_TYPES = {"arm": "Arm", "bimanual": "Two-arm setup", "mobile-manipulator": "Mobile manipulator", "mobile": "Mobile robot",
               "quadruped": "Quadruped", "humanoid": "Humanoid", "desktop": "Desktop robot"}
MODEL_TYPES = {"vla": "Vision-language-action (VLA)", "policy": "Imitation-learning policy", "vlm": "Vision-language & reasoning",
               "world-model": "World model", "perception": "Perception & 3D vision", "navigation": "Navigation"}
EVENT_TYPES = {"conference": "Research conference", "ros": "ROS community", "industry": "Industry show", "competition": "Competition", "school": "Summer school"}
CATS = {"publication": "Paper", "software": "Software", "robot": "Robot", "company": "Company", "funding": "Funding", "event": "Event"}
esc = html.escape


def added_dates():
    """Date each entry id first appeared in data/timeline.json, from git history (one entry per line)."""
    try:
        log = subprocess.run(["git", "log", "--reverse", "--format=@@%cI", "-p", "--unified=0", "--", "data/timeline.json"],
                             cwd=ROOT, capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return {}
    seen, day = {}, None
    for line in log.splitlines():
        if line.startswith("@@") and not line.startswith("@@ "):
            day = datetime.fromisoformat(line[2:]).astimezone(timezone.utc).isoformat()  # one zone, so they sort as text
        elif entry := re.match(r'\+\{.*?"id": "([^"]+)"', line):  # "id" is not always the first key
            seen.setdefault(entry[1], day)
    return seen


def tab_items():
    """Feed rows for items added to the tabs that have their own data file, dated from git history."""
    git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    name = lambda x: x.get("title") or x["name"]
    link = lambda x: x.get("url") or x.get("paper") or x.get("code")
    rows = []
    for tab, key, category in [("papers", "papers", "Paper"), ("robots", "robots", "Robot"), ("models", "models", "AI model"),
                               ("companies", "companies", "Company"), ("events", "events", "Event"), ("learn", "items", "Learn")]:
        path, added, last = f"data/{tab}.json", {}, []
        try:
            # shortcut: reads only the last 60 versions of each file, raise it if the feed must reach further back
            for line in reversed(git("log", "-60", "--format=%H %cI", "--", path).splitlines()):
                sha, day = line.split()
                # the oldest version read is the starting point, so its items are not new
                day = datetime.fromisoformat(day).astimezone(timezone.utc).isoformat() if added else None
                items = json.loads(git("show", f"{sha}:{path}"))[key]
                names = {name(x) for x in items}
                renamed = {link(x): name(x) for x in last if name(x) not in names}  # gone by name: a new name on the same link is a rename
                for x in items:
                    added.setdefault(name(x), added[renamed[link(x)]] if link(x) in renamed else day)
                last = items
        except (OSError, subprocess.CalledProcessError):
            continue
        page = f"{SITE}learn.html" if tab == "learn" else f"{SITE}{tab}/"
        for x in json.loads((ROOT / path).read_text())[key]:
            if added.get(name(x)):
                rows.append({"added": added[name(x)], "date": "", "title": name(x), "category": category, "text": x["summary"],
                             "link": link(x) or page, "guid": f"{page}#{quote(name(x))}"})
    # Stable product IDs: a documentation or specification correction is not a new product.
    for group, (file, category) in build_catalogue.GROUPS.items():
        path = f"data/{file}.json"
        try:
            history = list(reversed(git("log", "-60", "--format=%H %cI", "--", path).splitlines()))
            created = set(git("log", "--diff-filter=A", "--format=%H", "--", path).splitlines())
            observed = {}
            for index, line in enumerate(history):
                sha, stamp = line.split()
                day = datetime.fromisoformat(stamp).astimezone(timezone.utc).isoformat() if index or sha in created else None
                for x in json.loads(git("show", f"{sha}:{path}"))["products"]:
                    observed.setdefault(x["id"], day)
            for x in build_catalogue.load(group):
                day = observed.get(x["id"])
                if day:
                    url = SITE + build_catalogue.path_for(x)
                    rows.append({"added": day, "date": "", "title": x["name"], "category": category,
                                 "text": x["summary"], "link": url, "guid": url})
        except (OSError, subprocess.CalledProcessError):
            continue
    return rows


def when(e):
    parts = e["date"].split("-")
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    if e.get("date_precision") == "day" and len(parts) == 3:
        return f"{int(parts[2])} {months[int(parts[1]) - 1]} {parts[0]}"
    if e.get("date_precision") == "month" and len(parts) >= 2:
        return f"{months[int(parts[1]) - 1]} {parts[0]}"
    return parts[0]


def money(f):
    if f and f.get("display_amount"):
        return f["display_amount"]
    if not f or f.get("amount") is None:
        return ""
    n, sym = f["amount"], "$" if f.get("currency") == "USD" else f.get("currency", "") + " "
    return f"{sym}{n / 1e9:.2f}B".replace(".00B", "B") if n >= 1e9 else f"{sym}{n / 1e6:.1f}M".replace(".0M", "M")


def nav(current=""):
    """Top menu for the static pages, which all sit one folder down (e/, papers/, ...)."""
    links = [f'<a href="../{path}"{' aria-current="page"' if key == current else ""}>{name}</a>' for key, name, path in TABS]
    links += ['<a href="../#/community">Community</a>', '<a href="../blogs.html">Blogs</a>', '<a href="../digest/">Daily Digest</a>', '<a href="../learn.html">Learn</a>', '<a href="../about.html#support">Support</a>', '<a href="../about.html">About</a>']
    for key, label, _, _ in build_directories.SPECS:
        active = ' aria-current="page"' if current == key else ""
        links.append(f'<a href="../{key}.html"{active}>{esc(label)}</a>')
    active = ' aria-current="page"' if current == "workstations" else ""
    links.append(f'<a href="../workstations.html"{active}>Workstations</a>')
    for key, label in build_insights.NAV:
        active = ' aria-current="page"' if current == key else ""
        links.append(f'<a href="../{key}.html"{active}>{esc(label)}</a>')
    if current == "blogs":
        links = [link.replace('">Blogs', '" aria-current="page">Blogs') for link in links]
    if current == "digest":
        links = [link.replace('">Daily Digest', '" aria-current="page">Daily Digest') for link in links]
    return f'<nav class="views" aria-label="Views">{"".join(links)}</nav>'


def footer():
    """Official outbound channels, available without JavaScript on every generated page."""
    return """<footer class="site-footer"><nav class="hub-social-links" aria-label="Follow and support Physical AI Hub"><a href="https://x.com/physicalaihub" target="_blank" rel="noopener noreferrer">X</a><a href="https://www.instagram.com/physicalaihub/" target="_blank" rel="noopener noreferrer">Instagram</a><a href="https://www.linkedin.com/showcase/physicalai-hub" target="_blank" rel="noopener noreferrer">LinkedIn</a><a href="mailto:hubphysicalai@gmail.com">Email us</a><a class="coffee-link" href="https://buymeacoffee.com/physicalaihub" target="_blank" rel="noopener noreferrer">Buy me a coffee</a></nav></footer>"""


def head(title, desc, url, current="", og_type="website", img=SITE + "assets/og-image.png", ld=None):
    """Everything above <main> for a static page one folder down."""
    ld = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")}</script>' if ld else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(desc)}">
  <link rel="canonical" href="{url}">
  <meta property="og:type" content="{og_type}">
  <meta property="og:site_name" content="Physical AI Hub">
  <meta property="og:title" content="{esc(title.removesuffix(' · Physical AI Hub'))}">
  <meta property="og:description" content="{esc(desc)}">
  <meta property="og:url" content="{url}">
  <meta property="og:image" content="{esc(img)}">
  <meta name="twitter:card" content="summary_large_image">
  <link rel="icon" href="../assets/favicon.svg" type="image/svg+xml">
  <link rel="alternate" type="application/rss+xml" title="Physical AI Hub: new entries" href="../feed.xml">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Space+Grotesk:wght@500;700&display=swap">
  <script src="../js/theme.js"></script>
  <link rel="stylesheet" href="../css/style.css">
  {ld}
  <script defer src="../js/navigation.js?v=7"></script>
  <script defer src="../js/analytics.js"></script>
</head>
<body>
  <a class="skip" href="#main">Skip to content</a>
  <header class="topbar">
    <a class="logo" href="../"><span class="logo-mark" aria-hidden="true"></span>Physical AI <span>Hub</span></a>
    {nav(current)}
  </header>
"""


def page(e):
    url = f"{SITE}e/{e['id']}.html"
    title = f"{e['title']} ({e['date'][:4]}) · Physical AI Hub"
    img = e.get("image")
    og_img = SITE + img["src"] if img else SITE + "assets/og-image.png"
    rows = [("Category", CATS.get(e["category"], e["category"])), ("Date", when(e))]
    if money(e.get("funding")):
        rows.append(("Amount", f"{money(e['funding'])} {e['funding'].get('round') or ''}".strip()))
    if (e.get("funding") or {}).get("investors"):
        rows.append(("Investors", ", ".join(e["funding"]["investors"])))
    if e["organizations"]:
        rows.append(("Organizations", ", ".join(e["organizations"])))
    if e["people"]:
        rows.append(("People", ", ".join(e["people"])))
    ld = {"@context": "https://schema.org", "@type": "Article", "headline": e["title"], "description": e["summary"],
          "url": url, "image": og_img, "about": e["organizations"] or None,
          "publisher": {"@type": "Organization", "name": "Physical AI Hub", "url": SITE}}
    figure = (f'<figure class="detail-img"><img src="../{esc(img["src"])}" alt="{esc(img["alt"])}">'
              f'<figcaption>{esc(img["alt"])}. Image: <a href="{esc(img["source"])}">{esc(img["credit"])}</a>, {esc(img["license"])}</figcaption></figure>') if img else ""
    ld = {k: v for k, v in ld.items() if v}
    return head(title, e["summary"], url, og_type="article", img=og_img, ld=ld) + f"""  <main class="prose entry-page" id="main" tabindex="-1">
    <p class="meta">{esc(CATS.get(e['category'], ''))} · {esc(when(e))}{' · ★ Key milestone' if e['significance'] == 3 else ''}</p>
    <h1>{esc(e['title'])}</h1>
    {figure}
    <p class="detail-summary">{esc(e['summary'])}</p>
    {f'<p>{esc(e["details"])}</p>' if e.get('details') else ''}
    <dl class="facts">{''.join(f'<dt>{k}</dt><dd>{esc(v)}</dd>' for k, v in rows)}</dl>
    <h2>Sources</h2>
    <ul>{''.join(f'<li><a href="{esc(l["url"])}" rel="noopener">{esc(l["label"])}</a></li>' for l in e['links'])}</ul>
    {f'<p class="tags">{" ".join(f"#{esc(t)}" for t in e["tags"])}</p>' if e['tags'] else ''}
    <p><a class="cta" href="../#/item/{esc(e['id'])}">See it on the interactive timeline →</a></p>
    <p class="hint"><a href="{esc(REPO + '/issues/new?template=correction.yml&title=' + quote('Correction: ' + e['title']) + '&page=' + quote(url))}" rel="noopener">Report a mistake on this page</a></p>
  </main>
  {footer()}
</body>
</html>
"""


def ext(url, label):
    return f'<a href="{esc(url)}" rel="noopener">{label}</a>'


def item(title, meta, summary="", links=()):
    links = " · ".join(l for l in links if l)
    return (f'<li><p class="meta">{meta}</p><h3>{title}</h3>' + (f"<p>{esc(summary)}</p>" if summary else "")
            + (f'<p class="links">{links}</p>' if links else "") + "</li>")


def groups(rows, key, label=str):
    """[(heading, [rows])] in the order rows first show each key."""
    out = {}
    for r in rows:
        out.setdefault(key(r), []).append(r)
    return [(label(k), v) for k, v in out.items()]


def tab_page(key, title, h1, intro, sections, names):
    """One crawlable page per tab: every item as plain HTML, and a link into the interactive view."""
    path = dict((k, p) for k, _, p in TABS)[key]
    url = SITE + path
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": h1, "description": intro, "url": url,
          "isPartOf": {"@type": "WebSite", "name": "Physical AI Hub", "url": SITE},
          "mainEntity": {"@type": "ItemList", "numberOfItems": len(names),
                         "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n} for i, n in enumerate(names[:100])]}}
    body = "".join(f'<section><h2>{esc(h)} <small>· {len(rows)}</small></h2><ul class="tab-list">{"".join(rows)}</ul></section>'
                   for h, rows in sections)
    tool = {"robots": ("compare-robots.html", "Compare robots"), "models": ("compare-models.html", "Compare models"), "companies": ("landscape.html", "Explore the landscape"), "funding": ("funding-analytics.html", "Funding analytics")}.get(key)
    tool_link = f'<p><a class="cta" href="../{tool[0]}">{tool[1]} →</a></p>' if tool else ""
    return path, head(title, intro, url, key, ld=ld) + f"""  <main class="prose tab-page" id="main" tabindex="-1">
    <h1>{esc(h1)}</h1>
    <p class="hint">{esc(intro)}</p>
    <p><a class="cta" href="../#/{key}">Open the interactive view, with filters and search →</a></p>
    {tool_link}
    {body}
  </main>
  {footer()}
</body>
</html>
"""


def tab_pages(data):
    """[(path, html, lastmod)] for every tab. Reads the same data files as js/app.js."""
    load = lambda f: json.loads((ROOT / "data" / f).read_text())
    pages = []

    p = load("papers.json")
    papers = sorted(p["papers"], key=lambda x: -x["year"])
    pages.append((*tab_page("papers", "Important research papers in robotics and Physical AI · Physical AI Hub", "Important research papers",
        f"{len(papers)} papers that shaped robotics and Physical AI, from cybernetics to vision-language-action models, newest first, each with a link to read it and, where released, its code.",
        [(y, [item(ext(x["url"], esc(x["title"])), f'{esc(p["topics"].get(x["topic"], x["topic"]))} · {esc(x["authors"])} · {esc(x["venue"])}{"" if str(x["year"]) in x["venue"] else f" {x["year"]}"}',
                   x.get("summary", ""), [ext(x["code"], "Code") if x.get("code") else "", f'<a href="../e/{esc(x["timeline"])}.html">On the timeline</a>' if x.get("timeline") else ""])
              for x in rows]) for y, rows in groups(papers, lambda x: x["year"])],
        [x["title"] for x in papers]), p["checked"]))

    r = load("robots.json")
    pages.append((*tab_page("robots", "Robots for learning Physical AI: arms, humanoids and quadrupeds you can buy · Physical AI Hub", "Robots for learning Physical AI",
        f"{len(r['robots'])} robots you can buy to learn and research Physical AI, from sub-$1k open-source arms to humanoids, with price range and the software each works with.",
        [(t, [item(ext(x["url"], esc(x["name"])), ' · '.join(esc(v) for v in [x["maker"], x.get("price") or ""] if v), x["summary"], [f'Works with: {esc(", ".join(x["stack"]))}' if x.get("stack") else ""])
              for x in rows]) for t, rows in groups(r["robots"], lambda x: x["type"], lambda k: ROBOT_TYPES.get(k, k))],
        [x["name"] for x in r["robots"]]), r["checked"]))

    m = load("models.json")
    models = sorted(m["models"], key=lambda x: -x["year"])
    pages.append((*tab_page("models", "AI models for robots: VLAs, robot policies and world models · Physical AI Hub", "AI models for robots",
        f"{len(models)} AI models that give robots perception, reasoning and control: vision-language-action models, imitation-learning policies, world models, perception and navigation models, newest first.",
        [(y, [item(esc(x["name"]), f'{esc(MODEL_TYPES.get(x["type"], x["type"]))} · {esc(x["org"])} · {esc(x.get("access", "Licence unverified"))}', x["summary"],
                   [esc(x.get("licence", "")), ext(x["licence_url"], "Access details" if x.get("access") == "Limited access" else "Terms") if x.get("licence_url") else "", ext(x["paper"], "Paper") if x.get("paper") else "", ext(x["code"], "Code / weights") if x.get("code") else ""])
              for x in rows]) for y, rows in groups(models, lambda x: x["year"])],
        [x["name"] for x in models]), m["checked"]))

    c = load("companies.json")
    comps = sorted(c["companies"], key=lambda x: list(SEGMENTS).index(x["segment"]) if x["segment"] in SEGMENTS else 99)
    pages.append((*tab_page("companies", "Physical AI and robotics companies by sector · Physical AI Hub", "Physical AI companies",
        f"{len(comps)} companies building robots and Physical AI, grouped by sector: humanoids, robot foundation models, autonomous vehicles, warehouse, industrial, medical and more.",
        [(s, [item(f'<a href="../{build_insights.profile_path(x["name"])}">{esc(x["name"])}</a>', esc(x.get("country", "")), x["summary"], [ext(x["url"], "Official website")]) for x in rows])
         for s, rows in groups(comps, lambda x: x["segment"], lambda k: SEGMENTS.get(k, k))],
        [x["name"] for x in comps]), c["checked"]))

    deals = sorted((e for e in data if e["category"] == "funding"), key=lambda e: e["date"], reverse=True)
    pages.append((*tab_page("funding", "Physical AI and robotics funding rounds and acquisitions · Physical AI Hub", "Follow the money",
        f"{len(deals)} notable funding rounds and acquisitions in robotics and Physical AI, newest first, each with its amount, round and sources.",
        [(y, [item(f'<a href="../e/{esc(e["id"])}.html">{esc(e["title"])}</a>',
                   " · ".join(esc(v) for v in [when(e), (e.get("funding") or {}).get("round") or "", money(e.get("funding"))] if v), e["summary"])
              for e in rows]) for y, rows in groups(deals, lambda e: e["date"][:4])],
        [e["title"] for e in deals]), deals[0]["_added"][:10] if deals else None))

    n = load("news.json")
    news = sorted(n["items"], key=lambda x: x.get("date") or "", reverse=True)
    pages.append((*tab_page("news", "Latest Physical AI and robotics news · Physical AI Hub", "Latest news",
        f"{len(news)} robotics and Physical AI stories from the last 7 days, gathered from {len({x['source'] for x in news})} robotics and technology sites and refreshed several times a day.",
        [(d, [item(ext(x["url"], esc(x["title"])), esc(x["source"]), x.get("summary", "")) for x in rows])
         for d, rows in groups(news, lambda x: x.get("date") or "Undated")],
        [x["title"] for x in news]), n["updated"][:10]))

    j = load("jobs.json")
    hiring = sorted(j["companies"], key=lambda x: -x.get("open", 0))
    pages.append((*tab_page("jobs", "Jobs in Physical AI and robotics · Physical AI Hub", "Jobs in Physical AI",
        f"{sum(x.get('open', 0) for x in hiring):,} open roles at {len(hiring)} robotics and Physical AI companies, refreshed several times a day. Each company links to its own job board.",
        [("Companies hiring", [item(ext(x["board"], esc(x["name"])), f'{x.get("open", 0)} open roles') for x in hiring])],
        [x["name"] for x in hiring]), j["updated"][:10]))

    v = load("events.json")
    day = lambda d: when({"date": d, "date_precision": "day"})
    events = sorted((x for x in v["events"] if x["end"] >= datetime.now(timezone.utc).date().isoformat()), key=lambda x: x["start"])
    pages.append((*tab_page("events", "Robotics and Physical AI conferences and events · Physical AI Hub", "Robotics and Physical AI events",
        f"{len(events)} upcoming robotics conferences, ROSCons, industry shows, competitions and summer schools, soonest first, each with its dates, place and official site.",
        [(y, [item(ext(x["url"], esc(x["name"])), f'{esc(EVENT_TYPES.get(x["type"], x["type"]))} · {day(x["start"])} to {day(x["end"])} · {esc(x["place"])}', x["summary"])
              for x in rows]) for y, rows in groups(events, lambda x: x["start"][:4])],
        [x["name"] for x in events]), v["checked"]))
    return pages


def new_page(rows):
    """The RSS feed as a page people can read: one section per day, sorted by kind within the day."""
    title, intro = "What's new", f"The {len(rows)} newest additions to Physical AI Hub: milestones, deals, papers, robots, AI models, companies, hardware, sensors, actuators, events, blogs and learning resources."
    link = lambda r: (f'<a href="{esc(r["link"].replace(SITE, "../"))}">{esc(r["title"])}</a>' if r["link"].startswith(SITE) else ext(r["link"], esc(r["title"])))
    body = "".join(f'<section><h2>{when({"date": day, "date_precision": "day"})} <small>· {len(items)}</small></h2><ul class="tab-list">'
                   + "".join(item(link(r), esc(r["category"]), r["text"]) for r in sorted(items, key=lambda r: r["category"])) + "</ul></section>"
                   for day, items in groups(rows, lambda r: r["added"][:10]))
    return head(f"{title} · Physical AI Hub", intro, SITE + "new/") + f"""  <main class="prose tab-page" id="main" tabindex="-1">
    <h1>{title}</h1>
    <p class="hint">{intro} Read the <a href="../digest/">Daily Digest</a>. Also on <a href="../#/community">Discord</a> and as an <a href="../feed.xml">RSS feed</a> for reader apps.</p>
    {body}
  </main>
  {footer()}
</body>
</html>
"""


def blog_pages():
    """Build root HTML files included by the Pages workflow's *.html glob."""
    posts = json.loads((ROOT / "data/blogs.json").read_text())
    rows, cards, urls, seen = [], [], [], set()

    def figure(f):
        if not (f["src"].startswith("assets/blog/") and (ROOT / f["src"]).is_file() and f.get("alt")):
            raise ValueError(f"Blog image missing or without alt text: {f['src']}")
        caption = f'<figcaption class="hint">{esc(f["caption"])}</figcaption>' if f.get("caption") else ""
        return (f'<figure style="margin:1.5rem 0"><img src="{esc(f["src"])}" alt="{esc(f["alt"])}" width="{int(f["width"])}" '
                f'height="{int(f["height"])}" style="max-width:100%;height:auto;border-radius:12px">{caption}</figure>')

    def write(path, title, summary, body, day, kind="website", cover=None):
        extra = {"img": SITE + cover["src"]} if cover else {}
        header = head(title + " · Physical AI Hub", summary, SITE + path, "blogs", kind, **extra)
        header = header.replace('href="../"', 'href="./"').replace('="../', '="')
        (ROOT / path).write_text(header + '<main class="prose tab-page" id="main" tabindex="-1">'
                                 + body + '</main>' + footer() + '</body></html>\n')
        urls.append((SITE + path, day))

    for post in sorted(posts, key=lambda x: x["date"], reverse=True):
        slug, day = post["slug"], post["date"]
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug) or slug in seen:
            raise ValueError(f"Invalid or duplicate blog slug: {slug}")
        seen.add(slug)
        date = datetime.strptime(day, "%Y-%m-%d")
        title, summary = post["title"], post["summary"]
        if not post["sections"] or not post["sources"] or any(not s["url"].startswith("https://") for s in post["sources"]):
            raise ValueError(f"Missing blog content or HTTPS sources for {slug}")
        path = f"blog-{slug}.html"
        meta = f'{esc(post["category"])} · <time datetime="{day}">{date:%d %B %Y}</time>'
        cards.append(item(f'<a href="{path}">{esc(title)}</a>', meta, summary).replace("h3>", "h2>"))
        body = f'<article><a href="blogs.html">All blogs</a><p class="hint">{meta}</p><h1>{esc(title)}</h1>'
        if post.get("cover"):
            body += figure(post["cover"])
        for section in post["sections"]:
            body += f'<h2>{esc(section["heading"])}</h2>'
            body += "".join(f"<p>{esc(p)}</p>" for p in section["paragraphs"])
            if section.get("widget"):
                if section["widget"] not in {"capture-point", "pixel-depth", "timing-error", "fleet-trials"}:
                    raise ValueError(f"Unknown blog widget: {section['widget']}")
                body += f'<div class="blog-widget" data-widget="{section["widget"]}"></div>'
            if section.get("figure"):
                body += figure(section["figure"])
        body += "<h2>Sources</h2><ul>" + "".join(f'<li>{ext(s["url"], esc(s["label"]))}</li>' for s in post["sources"])
        write(path, title, summary, body + "</ul></article>" + ('<script src="js/blog-widgets.js" defer></script>' if any(s.get("widget") for s in post["sections"]) else ""), day, "article", post.get("cover"))
        rows.append(dict(added=day + "T00:00:00+05:30", date=day, title=title, category="Blog",
                         text=summary, link=SITE + path, guid=SITE + path))
    intro = "Practical guides to robot learning, perception and control."
    write("blogs.html", "Blogs", intro, f'<h1>Blogs</h1><p>{intro}</p><p><a class="cta" href="digest/">Read the Daily Digest →</a></p><ul class="tab-list">{"".join(cards)}</ul>', rows[0]["date"])
    return rows, urls


def search_index():
    """Compact public search records, including freshly generated feeds, without image data."""
    records = []
    jobs_by_key = {}
    for file, key, label in [
        ("timeline", "", "Timeline"), ("blogs", "", "Blogs"), ("papers", "papers", "Papers"),
        ("models", "models", "Models"), ("robots", "robots", "Robots"), ("companies", "companies", "Companies"),
        ("events", "events", "Events"), ("learn", "items", "Learn"), ("news", "items", "News"),
        ("tutorials", "items", "Videos"), ("jobs", "jobs", "Jobs")
    ]:
        path = ROOT / "data" / (file + ".json")
        if not path.exists() and file == "tutorials":
            continue
        data = json.loads(path.read_text())
        for x in (data[key] if key else data):
            href = x.get("url") or x.get("paper") or x.get("code")
            kind = label
            if file == "timeline":
                href = "e/" + x["id"] + ".html"
                if x["category"] == "funding":
                    kind = "Funding"
            elif file == "blogs":
                href = "blog-" + x["slug"] + ".html"
            elif file == "companies":
                href = build_insights.profile_path(x["name"])
            elif file == "jobs":
                # Same posting URL and title may be returned once per location.
                # Aggregate location labels rather than hiding distinct locations.
                if href and href.startswith("https://"):
                    identity = (x["company"], x["title"], href)
                    job = jobs_by_key.setdefault(identity, {"locations": set(), "terms": set()})
                    if x.get("location"):
                        job["locations"].add(x["location"])
                    job["terms"].update(str(x[k]) for k in ("posted", "team", "remote") if x.get(k))
                continue
            if not href or (file not in ("timeline", "blogs", "companies") and not href.startswith("https://")):
                continue
            fields = ("summary", "maker", "org", "tags", "category", "authors", "by", "place", "source",
                      "location", "country", "date", "year", "access", "licence", "stack", "topic", "price")
            terms = " ".join(str(x[k]) for k in fields if x.get(k))
            records.append([kind, x.get("title") or x["name"], href, terms])
    jobs = []
    for (company, title, href), job in jobs_by_key.items():
        locations = " / ".join(sorted(job["locations"]))
        kind = "Jobs · " + company + (" · " + locations if locations else "")
        jobs.append([kind, title, href, " ".join(sorted(job["terms"]))])
    (ROOT / "data/search-jobs.json").write_text(json.dumps(jobs, ensure_ascii=False, separators=(",", ":")))
    (ROOT / "data/search.json").write_text(json.dumps(records, ensure_ascii=False, separators=(",", ":")))


def main():
    search_index()
    data = json.loads((ROOT / "data/timeline.json").read_text())
    added = added_dates()
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    for e in data:
        e["_added"] = added.get(e["id"], now)  # uncommitted entries count as added today

    out = ROOT / "e"
    out.mkdir(exist_ok=True)
    for old in out.glob("*.html"):
        old.unlink()
    for e in data:
        (out / f"{e['id']}.html").write_text(page(e))

    tabs = tab_pages(data)
    for path, text, _ in tabs:
        (ROOT / path).mkdir(exist_ok=True)
        (ROOT / path / "index.html").write_text(text)

    rows = [{"added": e["_added"], "date": e["date"], "title": f"{e['title']} ({when(e)})", "category": CATS.get(e["category"], ""),
             "text": e["summary"], "link": f"{SITE}e/{e['id']}.html", "guid": f"{SITE}e/{e['id']}.html"} for e in data]
    blogs, blog_urls = blog_pages()
    rows.extend(blogs)
    digests, digest_urls, digest_search = build_digest.build(head, item, footer=footer)
    rows.extend(digests)
    directory_urls, directory_counts = build_directories.build(head, footer)
    catalog_urls, catalog_search = build_catalogue.build_details(head, footer)
    workstation_urls, workstation_search, workstation_count = build_workstations.build(head, footer)
    insight_urls = build_insights.build(head, footer, data, SEGMENTS)
    recent_tabs = tab_items()
    home_counts, highlights = build_insights.home_content(recent_tabs)
    # A tiny generated summary keeps the homepage current without downloading all directories.
    home = {"counts": {**directory_counts, **home_counts, "workstations": workstation_count}, "digest": None, "highlights": highlights}
    if digest_search:
        latest = digest_search[0]
        home["digest"] = {"title": latest[1], "url": latest[2], "summary": latest[3]}
    (ROOT / "data/home.json").write_text(json.dumps(home, ensure_ascii=False))

    search_path = ROOT / "data/search.json"
    search_path.write_text(json.dumps(json.loads(search_path.read_text()) + digest_search + catalog_search + workstation_search, ensure_ascii=False, separators=(",", ":")))
    since = (datetime.now(timezone.utc) - timedelta(days=NEW_DAYS)).isoformat()
    newest, arxiv = [], set()
    for row in sorted(rows + recent_tabs, key=lambda r: (r["added"], r["date"]), reverse=True):
        if row["link"] in arxiv:  # the same paper listed under both Papers and Models
            continue
        if len(newest) >= FEED_SIZE and row["added"] < since:
            break
        if "arxiv.org/" in row["link"]:
            arxiv.add(row["link"])
        newest.append(row)
    (ROOT / "new").mkdir(exist_ok=True)
    (ROOT / "new" / "index.html").write_text(new_page(newest))

    # lastmod must be true, or Google ignores it: home changes when an entry is added, learn when learn.json is re-checked
    learn_checked = json.loads((ROOT / "data" / "learn.json").read_text()).get("checked")
    urls = [(SITE, max(e["_added"][:10] for e in data)), (SITE + "learn.html", learn_checked), (SITE + "about.html", None),
            (SITE + "new/", newest[0]["added"][:10])]
    urls += blog_urls + digest_urls + directory_urls + insight_urls + catalog_urls + workstation_urls
    urls += [(SITE + path, d) for path, _, d in tabs]
    urls += [(f"{SITE}e/{e['id']}.html", e["_added"][:10]) for e in data]
    (ROOT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                      + "".join(f"  <url><loc>{esc(u)}</loc>{f'<lastmod>{d}</lastmod>' if d else ''}</url>\n" for u, d in urls)
                                      + "</urlset>\n")

    rfc = lambda d: format_datetime(datetime.fromisoformat(d) if "T" in d else datetime.fromisoformat(d).replace(tzinfo=timezone.utc))
    items = "".join(f"""  <item>
    <title>{esc(r['title'])}</title>
    <link>{esc(r['link'])}</link>
    <guid isPermaLink="{'true' if r['link'] == r['guid'] else 'false'}">{esc(r['guid'])}</guid>
    <pubDate>{rfc(r['added'])}</pubDate>
    <category>{esc(r['category'])}</category>
    <description>{esc(r['text'])}</description>
  </item>
""" for r in newest)
    (ROOT / "feed.xml").write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
<channel>
  <title>Physical AI Hub: new entries</title>
  <link>{SITE}</link>
  <atom:link href="{SITE}feed.xml" rel="self" type="application/rss+xml"/>
  <description>New milestones, deals, papers, robots, AI models, companies, events and learning resources on Physical AI Hub.</description>
  <language>en</language>
  <lastBuildDate>{rfc(now)}</lastBuildDate>
{items}</channel>
</rss>
""")
    (ROOT / "data/added.json").write_text(json.dumps({e["id"]: e["_added"][:10] for e in sorted(data, key=lambda e: (e["_added"], e["date"]), reverse=True)[:30]}, indent=0) + "\n")
    print(f"built {len(data)} entry pages, {len(tabs)} tab pages, sitemap with {len(urls)} urls, feed with {len(newest)} items")


def self_check():
    e = {"id": "x-2020", "date": "2020-03-05", "date_precision": "day", "title": 'A "<b>"', "category": "robot", "summary": "s",
         "organizations": [], "people": [], "tags": [], "links": [{"label": "L", "url": "https://a.b/?x=1&y=2"}], "funding": None,
         "image": None, "significance": 3}
    p = page(e)
    assert "5 Mar 2020" in p and "&lt;b&gt;" in p and "x=1&amp;y=2" in p and "<b>" not in p.split("</script>")[-1], p
    assert money({"amount": 2e9, "currency": "USD"}) == "$2B" and money({"amount": 6.75e8, "currency": "USD"}) == "$675M"
    assert re.search(r"<script type=\"application/ld\+json\">\{", p)
    path, t = tab_page("robots", "T", "H", "I", [("Arm", [item(ext("https://a.b/?x=1&y=2", "N"), "m", "s")])], ["N"])
    assert path == "robots/" and 'aria-current="page">Robots' in t and "x=1&amp;y=2" in t and '"numberOfItems": 1' in t, t


if __name__ == "__main__":
    self_check()
    main()
