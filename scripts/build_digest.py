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
    return {"category": category, "title": title, "url": link, "summary": summary, "significance": x.get("significance", 0), "date": str(x.get("date", x.get("year", "")))}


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


HEADLINE_NS = "https://physicalaihub.in/rss/digest"
PRIORITY = {"Timeline": 0, "Funding": 1, "Models": 2, "Robots": 3, "Papers": 4,
            "Blogs": 5, "Companies": 6, "Events": 7, "Simulation": 8,
            "Software frameworks": 8, "Projects": 9, "Tutorials & courses": 10,
            "Documentation": 10, "Learn": 10, "Job boards": 11}


def headlines(rows, fixes, limit=6):
    """Select diverse editorial additions, prioritizing major verified milestones.
    Only use recorded titles, never infer a launch or funding event.
    """
    def rank(row):
        priority = PRIORITY.get(row["category"], 12)
        significance = row.get("significance") or 0
        return (priority, -significance)
    # Stable sort, with newest dated records first within equal priority.
    candidates = sorted(sorted(rows, key=lambda r: r.get("date", ""), reverse=True), key=rank)
    chosen, seen_titles, seen_urls, categories = [], set(), set(), set()
    for diverse in (True, False):
        for row in candidates:
            name = " ".join(row["title"].split())
            key = name.casefold()
            url = row.get("url")
            # A model/robot name may be repeated in a timeline headline.
            related = any((row["category"] in ("Models", "Robots") or cat in ("Models", "Robots"))
                          and min(len(name), len(other)) >= 4
                          and (re.search(r"(?<!\w)" + re.escape(key) + r"(?!\w)", other.casefold())
                               or re.search(r"(?<!\w)" + re.escape(other.casefold()) + r"(?!\w)", key))
                          for cat, other in chosen)
            if (not name or related or key in seen_titles or (url and url in seen_urls)
                    or (diverse and row["category"] in categories)):
                continue
            chosen.append((row["category"], name))
            seen_titles.add(key)
            if url:
                seen_urls.add(url)
            categories.add(row["category"])
            if len(chosen) == limit:
                return chosen
    if not chosen:
        for row in fixes[:limit]:
            chosen.append(("Correction", " ".join(row["title"].split())))
    return chosen


def count_summary(rows, fixes):
    n, f = len(rows), len(fixes)
    return f"{n} addition{'s' if n != 1 else ''} and {f} correction{'s' if f != 1 else ''} across Physical AI Hub."


def cover(path, day, rows, fixes, highlights=None):
    """Original generated editorial illustration, not a photo of any listed robot."""
    from PIL import Image, ImageDraw, ImageFont, ImageOps
    def font(size, bold=False):
        for family in ("dejavu/DejaVuSans", "liberation2/LiberationSans"):
            p = "/usr/share/fonts/truetype/" + family + ("-Bold" if bold else "-Regular" if "liberation" in family else "") + ".ttf"
            if pathlib.Path(p).exists():
                return ImageFont.truetype(p, size)
        return ImageFont.load_default(size)
    im = ImageOps.fit(Image.open(ROOT / "assets/digest-robot.jpg").convert("RGB"),
                      (1200, 630), centering=(0.5, 0.0)).convert("RGBA")
    overlay = Image.new("RGBA", im.size)
    od = ImageDraw.Draw(overlay)
    for x in range(780):
        alpha = 230 if x < 625 else int(230 * (780-x)/155)
        od.line((x,0,x,629), fill=(5,12,25,alpha))
    im = Image.alpha_composite(im, overlay)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((23,23,1177,607), radius=23, outline="#4c657b", width=2)
    d.rectangle((42,58,49,569), fill="#53dcf2")
    mark = Image.open(ROOT / "assets/icon-256.png").convert("RGBA").resize((43,43), Image.Resampling.LANCZOS)
    im.paste(mark,(70,51),mark)
    d.text((125,56),"PHYSICAL AI HUB",font=font(25,True),fill="#eaf2ff")
    d.text((70,110),"Daily Digest",font=font(62,True),fill="#ffffff")
    d.text((74,189),day.strftime("%d %B %Y").lstrip("0"),font=font(29),fill="#92e4f2")
    d.line((73,239,642,239),fill="#385469",width=2)
    d.text((73,259),"TOP HIGHLIGHTS",font=font(19,True),fill="#ffbd75")
    def wrapped(text, face, width, max_lines=2):
        lines, line = [], ""
        for word in text.split():
            trial = (line + " " + word).strip()
            if d.textlength(trial,font=face) <= width:
                line = trial
            else:
                if line:
                    lines.append(line)
                line = word
        if line:
            lines.append(line)
        if len(lines) > max_lines:
            lines = lines[:max_lines]
            lines[-1] += "…"
        for i, line in enumerate(lines):
            while d.textlength(line,font=face) > width and len(line)>1:
                line = line[:-2].rstrip()+"…"
            lines[i] = line
        return lines
    y=295
    face=font(23,True)
    for category,title in (highlights if highlights is not None else headlines(rows,fixes))[:2]:
        d.ellipse((75,y+6,85,y+16),fill="#55def3")
        lines=wrapped(title,face,545)
        for line in lines:
            d.text((99,y),line,font=face,fill="#f3f8fb")
            y+=30
        y+=13
    d.line((73,461,642,461),fill="#385469",width=2)
    text=f"{len(rows)} new  •  {len(fixes)} {'fix' if len(fixes) == 1 else 'fixes'}"
    d.text((73,481),text,font=font(27,True),fill="#8ce9f7")
    d.text((73,538),"physicalaihub.in/digest/",font=font(24),fill="#d7e5ed")
    d.rounded_rectangle((948,566,1154,592),radius=7,fill="#0b1524")
    d.text((960,571),"AI illustration",font=font(15),fill="#d7e5ed")
    im.convert("RGB").save(path,optimize=True)


def build(head, item, now=None):
    now = (now or datetime.now(IST)).astimezone(IST)
    output = ROOT / "digest"
    output.mkdir(exist_ok=True)
    cards, rss, sitemap, search = [], [], [], []
    ns = "http://search.yahoo.com/mrss/"
    ET.register_namespace("media", ns)
    ET.register_namespace("hub", HEADLINE_NS)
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
        desc = count_summary(rows, fixes)
        highlights = headlines(rows, fixes)
        path = output / date
        path.mkdir(exist_ok=True)
        url = SITE + f"digest/{date}/"
        img = url + "cover.png"
        cover(path / "cover.png", day, rows, fixes, highlights)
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
                f'<figure class="digest-cover"><img src="cover.png" width="1200" height="630" alt="{esc(title + ": " + desc + " Generic AI-generated robot illustration.")}"></figure>', share]
        if highlights:
            body.append('<section><h2>Top highlights</h2><ul>' + "".join(
                f'<li><strong>{esc(category)}:</strong> {esc(name)}</li>' for category, name in highlights
            ) + '</ul></section>')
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
            for category, name in highlights:
                ET.SubElement(node, "{" + HEADLINE_NS + "}headline", category=category).text = name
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
