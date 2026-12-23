"""Build one shareable editorial digest per 20:00 IST reporting window.

Use committed editorial records only, so archives do not change as live feeds
roll over. Never contact a social network or send a message from this build.
"""
import html
import json
import pathlib
import re
import subprocess
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from urllib.parse import quote
from xml.etree import ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = "https://physicalaihub.in/"
REPO = "https://github.com/runtimerobotics/physical-ai-hub"
IST = timezone(timedelta(hours=5, minutes=30))
esc = html.escape
CATEGORIES = [
    ("Timeline", ("Timeline",)),
    ("Research", ("Papers", "Models")),
    ("Technology", ("Robots", "Simulation", "Software frameworks")),
    ("Industry", ("Companies", "Funding", "Job boards")),
    ("Learn", ("Blogs", "Tutorials & courses", "Projects", "Documentation", "Learn")),
    ("Community", ("Events",)),
]
FILES = [
    ("timeline", None, "id", "Timeline"), ("papers", "papers", "url", "Papers"),
    ("models", "models", "name", "Models"), ("robots", "robots", "name", "Robots"),
    ("companies", "companies", "name", "Companies"), ("learn", "items", "title", "Learn"),
    ("events", "events", "name", "Events"), ("blogs", None, "slug", "Blogs"),
]


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True)


def issue_date(at):
    # A commit at the exact cutoff belongs to the next issue.
    return (at.astimezone(IST) + timedelta(hours=4)).date()


def read(sha, path):
    result = subprocess.run(["git", "show", f"{sha}:{path}"], cwd=ROOT, capture_output=True, text=True)
    return result.stdout if result.returncode == 0 else ""


def records(sha, file, key, identity):
    raw = read(sha, f"data/{file}.json")
    if not raw:
        return {}
    data = json.loads(raw)
    return {x[identity]: x for x in (data[key] if key else data)}


def boards(sha):
    return set(re.findall(r'^\s*\("([^"]+)", "(?:greenhouse|ashby|lever|workable|smartrecruiters)"', read(sha, "scripts/update_feeds.py"), re.M))


def describe(file, category, x):
    title = x.get("title") or x["name"]
    link = x.get("url") or x.get("paper") or x.get("code")
    summary = x.get("summary", "")
    if file == "timeline":
        category = "Funding" if x["category"] == "funding" else "Timeline"
        link = SITE + "e/" + x["id"] + ".html"
    elif file == "blogs":
        link = SITE + "blog-" + x["slug"] + ".html"
    elif file == "learn":
        category = ("Software frameworks" if x["category"] == "framework" else
                    "Simulation" if x.get("topic") == "simulation" else
                    {"tutorial": "Tutorials & courses", "docs": "Documentation", "project": "Projects"}.get(x["category"], "Learn"))
    elif file == "events":
        summary = f'{x["start"]} – {x["end"]} · {x["place"]}. {summary}'
        if x.get("deadline"):
            summary += f' {x["deadline_for"]}: {x["deadline"]}.'
    return {"category": category, "title": title, "url": link, "summary": summary}


def changes(old, new):
    additions, corrections = [], []
    for file, key, identity, category in FILES:
        before, after = records(old, file, key, identity), records(new, file, key, identity)
        # Match renamed records by official link where a name disappeared.
        removed = {x.get("url") or x.get("paper"): k for k, x in before.items() if k not in after and (x.get("url") or x.get("paper"))}
        renamed = set()
        for k, x in after.items():
            previous = before.get(k)
            if previous is None and (x.get("url") or x.get("paper")) in removed:
                prior = removed[x.get("url") or x.get("paper")]
                previous = before[prior]
                renamed.add(prior)
            row = describe(file, category, x)
            if previous is None:
                additions.append(row)
            elif x != previous:
                row["fields"] = [f for f in sorted(set(x) | set(previous)) if x.get(f) != previous.get(f)]
                corrections.append(row)
        for k in sorted(before.keys() - after.keys() - renamed):
            x = describe(file, category, before[k])
            x["fields"] = ["removed"]
            corrections.append(x)
    for name in sorted(boards(new) - boards(old)):
        additions.append({"category": "Job boards", "title": name, "url": SITE + "jobs/", "summary": "Company recruitment board added to the Hub."})
    for name in sorted(boards(old) - boards(new)):
        corrections.append({"category": "Job boards", "title": name, "url": SITE + "jobs/", "summary": "Recruitment board removed from the Hub.", "fields": ["removed"]})
    return additions, corrections


def issues():
    batches = defaultdict(list)
    for line in git("log", "--first-parent", "--reverse", "--format=%H %P %cI", "--grep=^Daily update ").splitlines():
        sha, *parents, stamp = line.split()
        if parents:
            batches[issue_date(datetime.fromisoformat(stamp))].append((sha, parents[0]))
    for day, commits in sorted(batches.items(), reverse=True):
        # Compare endpoints to capture net editorial changes and avoid counting
        # an item twice when successive research runs revise it.
        rows, fixes = changes(commits[0][1], commits[-1][0])
        if rows or fixes:
            yield day, rows, fixes, [sha for sha, _ in commits]


def cover(path, day, rows, fixes):
    """Original branded graphic. No third-party photographs or network calls."""
    from PIL import Image, ImageDraw, ImageFont
    def font(size, bold=False):
        for family in ("dejavu/DejaVuSans", "liberation2/LiberationSans"):
            p = "/usr/share/fonts/truetype/" + family + ("-Bold" if bold else "-Regular" if "liberation" in family else "") + ".ttf"
            if pathlib.Path(p).exists():
                return ImageFont.truetype(p, size)
        return ImageFont.load_default(size)
    im = Image.new("RGB", (1200, 630), "#101a2f")
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((26, 26, 1174, 604), radius=32, outline="#344963", width=2)
    d.rectangle((58, 66, 67, 561), fill="#579aff")
    mark = Image.open(ROOT / "assets/icon-256.png").convert("RGBA").resize((54, 54), Image.Resampling.LANCZOS)
    im.paste(mark, (96, 60), mark)
    d.text((166, 69), "PHYSICAL AI HUB", font=font(30, True), fill="#eaf2ff")
    d.text((94, 148), "Daily Digest", font=font(78, True), fill="white")
    d.text((98, 253), day.strftime("%d %B %Y").lstrip("0"), font=font(36), fill="#acc7f6")
    d.line((98, 329, 1100, 329), fill="#344963", width=2)
    stats = [("Additions", len(rows)), ("Corrections", len(fixes)), ("Categories", len({r["category"] for r in rows + fixes}))]
    for i, (label, n) in enumerate(stats):
        x = 98 + i * 344
        d.text((x, 368), str(n), font=font(66, True), fill="#8ab8ff")
        d.text((x, 453), label, font=font(30), fill="#eaf2ff")
    d.text((98, 548), "physicalaihub.in/digest/", font=font(25), fill="#acc7f6")
    im.save(path, optimize=True)


def build(head, item, now=None):
    now = (now or datetime.now(IST)).astimezone(IST)
    output = ROOT / "digest"
    output.mkdir(exist_ok=True)
    cards, rss, sitemap, search = [], [], [], []
    ns = "http://search.yahoo.com/mrss/"
    ET.register_namespace("media", ns)
    xml = ET.Element("rss", version="2.0")
    channel = ET.SubElement(xml, "channel")
    for k, v in [("title", "Physical AI Hub Daily Digest"), ("link", SITE + "digest/"),
                 ("description", "One consolidated editorial issue per completed 20:00 IST reporting window."), ("language", "en")]:
        ET.SubElement(channel, k).text = v
    for day, rows, fixes, commits in issues():
        date = day.isoformat()
        cutoff = datetime.combine(day, datetime.min.time(), IST).replace(hour=20)
        complete = now >= cutoff
        title = f"Physical AI Daily Digest — {day:%d %B %Y}"
        desc = f"{len(rows)} additions and {len(fixes)} corrections across Physical AI Hub."
        path = output / date
        path.mkdir(exist_ok=True)
        url = SITE + f"digest/{date}/"
        img = url + "cover.png"
        cover(path / "cover.png", day, rows, fixes)
        header = head(title + " · Physical AI Hub", desc, url, "digest", "article", img=img)
        header = header.replace('="../', '="../../')
        header = header.replace("</head>", '<link rel="alternate" type="application/rss+xml" title="Daily Digest" href="../feed.xml">\n</head>')
        status = "Completed issue" if complete else "In progress · closes at 8 PM IST"
        share = (f'<div class="digest-share"><a href="https://www.linkedin.com/sharing/share-offsite/?url={quote(url, safe="")}" rel="noopener">Share on LinkedIn</a>'
                 f'<a href="https://twitter.com/intent/tweet?text={quote(title, safe="")}&amp;url={quote(url, safe="")}" rel="noopener">Share on X</a>'
                 '<a href="cover.png" download>Download cover</a></div>'
                 f'<label class="digest-copy">Shareable link<input readonly value="{esc(url)}" aria-label="Permalink"></label>')
        body = [f'<a href="../">← Daily Digest archive</a><p class="meta">{esc(status)} · {date}</p><h1>{esc(title)}</h1>',
                f'<p>{esc(desc)} Covers the previous 24-hour reporting window ending at 20:00 India Standard Time.</p>',
                f'<figure class="digest-cover"><img src="cover.png" width="1200" height="630" alt="{esc(title + ": " + desc)}"></figure>', share]
        for group, categories in CATEGORIES:
            selected = [r for c in categories for r in rows if r["category"] == c]
            if selected:
                body.append(f'<section><h2>{esc(group)} <small>· {len(selected)}</small></h2><ul class="tab-list">')
                for r in selected:
                    label = esc(r["title"])
                    link = f'<a href="{esc(r["url"])}" rel="noopener">{label}</a>' if r["url"] else label
                    body.append(item(link, esc(r["category"]), r["summary"]))
                body.append("</ul></section>")
        if fixes:
            body.append('<section><h2>Corrections and maintenance</h2><ul class="tab-list">')
            for r in fixes:
                body.append(item(esc(r["title"]), esc(r["category"] + " · " + ", ".join(r["fields"])), r["summary"] if "removed" not in r["fields"] else "Removed from the directory."))
            body.append("</ul></section>")
        body.append('<p class="hint">This archive records committed editorial updates. Live news stories and individual job vacancies change separately; see <a href="../../news/">News</a> and <a href="../../jobs/">Jobs</a>.</p>')
        body.append('<p class="hint">Source commits: ' + " · ".join(f'<a href="{REPO}/commit/{sha}" rel="noopener">{sha[:7]}</a>' for sha in commits) + "</p>")
        (path / "index.html").write_text(header + '<main class="prose tab-page digest-page" id="main" tabindex="-1">' + "".join(body) + '</main></body></html>\n')
        cards.append(item(f'<a href="{date}/">{esc(title)}</a>', esc(status), desc).replace("h3>", "h2>"))
        sitemap.append((url, date if complete else now.date().isoformat()))
        search.append(["Daily Digest", title, url, desc])
        if complete:
            row = dict(added=cutoff.isoformat(), date=date, title=title, category="Daily Digest", text=desc, link=url, guid=url)
            rss.append(row)
            node = ET.SubElement(channel, "item")
            for k, v in [("title", title), ("link", url), ("guid", url), ("description", desc), ("pubDate", format_datetime(cutoff))]:
                ET.SubElement(node, k).text = v
            ET.SubElement(node, "enclosure", url=img, type="image/png", length=str((path / "cover.png").stat().st_size))
            ET.SubElement(node, "{" + ns + "}content", url=img, type="image/png", medium="image")
    desc = "A permanent archive of the Hub’s research and industry updates, consolidated each evening at 8 PM IST."
    (output / "index.html").write_text(head("Daily Digest · Physical AI Hub", desc, SITE + "digest/", "digest") +
        '<main class="prose tab-page digest-page" id="main" tabindex="-1"><h1>Daily Digest</h1><p>' + esc(desc) +
        '</p><p><a href="feed.xml">Subscribe to the daily RSS feed</a> · <a href="../blogs.html">Engineering blogs</a></p><ul class="tab-list">' +
        "".join(cards) + "</ul></main></body></html>\n")
    ET.ElementTree(xml).write(output / "feed.xml", encoding="utf-8", xml_declaration=True)
    sitemap.append((SITE + "digest/", None))
    return rss, sitemap, search
