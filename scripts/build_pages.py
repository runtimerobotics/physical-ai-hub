#!/usr/bin/env python3
"""Build the files search engines and feed readers need, from data/timeline.json:

  e/<id>.html      one static page per entry (the app itself lives behind #/ links, which Google mostly ignores)
  sitemap.xml      every page of the site
  feed.xml         RSS feed of the most recently added entries
  data/added.json  {id: date the entry was first committed}, for the "New on the hub" strip

Run at deploy by .github/workflows/pages.yml (needs the full git history for the added dates).
These files are generated, so they are not committed. Standard library only.
"""
import html
import json
import pathlib
import re
import subprocess
from datetime import datetime, timezone
from email.utils import format_datetime
from urllib.parse import quote

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = "https://physicalaihub.in/"
REPO = "https://github.com/runtimerobotics/physical-ai-hub"
FEED_SIZE = 30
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
        elif line.startswith('+{"id": "'):
            seen.setdefault(line[9:line.index('"', 9)], day)
    return seen


def when(e):
    parts = e["date"].split("-")
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    if e.get("date_precision") == "day" and len(parts) == 3:
        return f"{int(parts[2])} {months[int(parts[1]) - 1]} {parts[0]}"
    if e.get("date_precision") == "month" and len(parts) >= 2:
        return f"{months[int(parts[1]) - 1]} {parts[0]}"
    return parts[0]


def money(f):
    if not f or f.get("amount") is None:
        return ""
    n, sym = f["amount"], "$" if f.get("currency") == "USD" else f.get("currency", "") + " "
    return f"{sym}{n / 1e9:.2f}B".replace(".00B", "B") if n >= 1e9 else f"{sym}{n / 1e6:.1f}M".replace(".0M", "M")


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
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(e['summary'])}">
  <link rel="canonical" href="{url}">
  <meta property="og:type" content="article">
  <meta property="og:site_name" content="Physical AI Hub">
  <meta property="og:title" content="{esc(e['title'])}">
  <meta property="og:description" content="{esc(e['summary'])}">
  <meta property="og:url" content="{url}">
  <meta property="og:image" content="{esc(og_img)}">
  <meta name="twitter:card" content="summary_large_image">
  <link rel="icon" href="../assets/favicon.svg" type="image/svg+xml">
  <link rel="alternate" type="application/rss+xml" title="Physical AI Hub: new entries" href="../feed.xml">
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Space+Grotesk:wght@500;700&display=swap">
  <link rel="stylesheet" href="../css/style.css">
  <script type="application/ld+json">{json.dumps({k: v for k, v in ld.items() if v}, ensure_ascii=False).replace("</", "<\\/")}</script>
</head>
<body>
  <header class="topbar">
    <a class="logo" href="../"><span class="logo-mark" aria-hidden="true"></span>Physical AI <span>Hub</span></a>
    <nav class="views" aria-label="Views"><a href="../#/story">Timeline</a><a href="../#/news">News</a><a href="../#/funding">Funding</a><a href="../#/papers">Papers</a><a href="../#/robots">Robots</a><a href="../#/models">Models</a><a href="../#/companies">Companies</a><a href="../#/jobs">Jobs</a><a href="../learn.html">Learn</a><a href="../about.html">About</a></nav>
  </header>
  <main class="prose entry-page" id="main">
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
</body>
</html>
"""


def main():
    data = json.loads((ROOT / "data/timeline.json").read_text())
    added = added_dates()
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    today = now[:10]
    for e in data:
        e["_added"] = added.get(e["id"], now)  # uncommitted entries count as added today

    out = ROOT / "e"
    out.mkdir(exist_ok=True)
    for old in out.glob("*.html"):
        old.unlink()
    for e in data:
        (out / f"{e['id']}.html").write_text(page(e))

    # lastmod must be true, or Google ignores it: home changes when an entry is added, learn when learn.json is re-checked
    learn_checked = json.loads((ROOT / "data" / "learn.json").read_text()).get("checked")
    urls = [(SITE, max(e["_added"][:10] for e in data)), (SITE + "learn.html", learn_checked), (SITE + "about.html", None)]
    urls += [(f"{SITE}e/{e['id']}.html", e["_added"][:10]) for e in data]
    (ROOT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                      + "".join(f"  <url><loc>{esc(u)}</loc>{f'<lastmod>{d}</lastmod>' if d else ''}</url>\n" for u, d in urls)
                                      + "</urlset>\n")

    newest = sorted(data, key=lambda e: (e["_added"], e["date"]), reverse=True)[:FEED_SIZE]
    rfc = lambda d: format_datetime(datetime.fromisoformat(d) if "T" in d else datetime.fromisoformat(d).replace(tzinfo=timezone.utc))
    items = "".join(f"""  <item>
    <title>{esc(e['title'])} ({esc(when(e))})</title>
    <link>{SITE}e/{e['id']}.html</link>
    <guid isPermaLink="true">{SITE}e/{e['id']}.html</guid>
    <pubDate>{rfc(e['_added'])}</pubDate>
    <category>{esc(CATS.get(e['category'], ''))}</category>
    <description>{esc(e['summary'])}</description>
  </item>
""" for e in newest)
    (ROOT / "feed.xml").write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
<channel>
  <title>Physical AI Hub: new entries</title>
  <link>{SITE}</link>
  <atom:link href="{SITE}feed.xml" rel="self" type="application/rss+xml"/>
  <description>New papers, robots, software, companies and deals added to the Physical AI Hub timeline.</description>
  <language>en</language>
  <lastBuildDate>{rfc(today)}</lastBuildDate>
{items}</channel>
</rss>
""")
    (ROOT / "data/added.json").write_text(json.dumps({e["id"]: e["_added"][:10] for e in newest}, indent=0) + "\n")
    print(f"built {len(data)} entry pages, sitemap with {len(urls)} urls, feed with {len(newest)} items")


def self_check():
    e = {"id": "x-2020", "date": "2020-03-05", "date_precision": "day", "title": 'A "<b>"', "category": "robot", "summary": "s",
         "organizations": [], "people": [], "tags": [], "links": [{"label": "L", "url": "https://a.b/?x=1&y=2"}], "funding": None,
         "image": None, "significance": 3}
    p = page(e)
    assert "5 Mar 2020" in p and "&lt;b&gt;" in p and "x=1&amp;y=2" in p and "<b>" not in p.split("</script>")[1], p
    assert money({"amount": 2e9, "currency": "USD"}) == "$2B" and money({"amount": 6.75e8, "currency": "USD"}) == "$675M"
    assert re.search(r"<script type=\"application/ld\+json\">\{", p)


if __name__ == "__main__":
    self_check()
    main()
