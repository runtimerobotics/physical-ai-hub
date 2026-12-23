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
    ("Technology", ("Robots", "Hardware & compute", "Sensors", "Actuators", "Simulation", "Software frameworks")),
    ("Industry", ("Companies", "Funding", "Job boards")),
    ("Learn", ("Blogs", "Tutorials & courses", "Projects", "Documentation", "Learn")),
    ("Community", ("Events",)),
]
FILES = [
    ("timeline", None, "id", "Timeline"), ("papers", "papers", "url", "Papers"),
    ("models", "models", "name", "Models"), ("robots", "robots", "name", "Robots"),
    ("companies", "companies", "name", "Companies"), ("learn", "items", "title", "Learn"),
    ("hardware", "products", "id", "Hardware & compute"),
    ("sensors", "products", "id", "Sensors"), ("actuators", "products", "id", "Actuators"),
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
    elif file in ("hardware", "sensors", "actuators"):
        link = SITE + "hardware-" + x["id"] + ".html"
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
        # If a URL key was repaired, the unchanged title identifies the record.
        # Only use a unique disappeared title, never an ambiguous match.
        old_titles = defaultdict(list)
        for k, x in before.items():
            if k not in after:
                old_titles[" ".join((x.get("title") or x.get("name") or "").casefold().split())].append(k)
        renamed = set()
        for k, x in after.items():
            previous = before.get(k)
            if key != "products" and previous is None and (x.get("url") or x.get("paper")) in removed:
                prior = removed[x.get("url") or x.get("paper")]
                previous = before[prior]
                renamed.add(prior)
            if key != "products" and previous is None:
                matches = old_titles.get(" ".join((x.get("title") or x.get("name") or "").casefold().split()), [])
                if len(matches) == 1 and matches[0] not in renamed:
                    prior = matches[0]
                    previous = before[prior]
                    renamed.add(prior)
            row = describe(file, category, x)
            if previous is None:
                additions.append(row)
            elif x != previous:
                row["fields"] = [f for f in sorted(set(x) | set(previous)) if x.get(f) != previous.get(f)]
                if key != "products" or row["fields"] != ["checked"]:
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
    # Preserve completed historical issues; from the catalogue launch onward,
    # include editorial changes regardless of commit subject, but not code-only commits.
    paths = [f"data/{file}.json" for file, *_ in FILES] + ["scripts/update_feeds.py"]
    editorial = set(git("log", "--first-parent", "--format=%H", "--", *paths).splitlines())
    for line in git("log", "--first-parent", "--reverse", "--format=%H%x09%P%x09%cI%x09%s").splitlines():
        sha, parents, stamp, subject = line.split("\t", 3)
        day = issue_date(datetime.fromisoformat(stamp))
        if parents and (subject.startswith("Daily update ") or
                        (day.isoformat() >= "2026-12-23" and sha in editorial)):
            batches[day].append((sha, parents.split()[0]))
    for day, commits in sorted(batches.items(), reverse=True):
        # Compare endpoints to capture net editorial changes and avoid counting
        # an item twice when successive research runs revise it.
        rows, fixes = changes(commits[0][1], commits[-1][0])
        if rows or fixes:
            yield day, rows, fixes, [sha for sha, _ in commits]


HEADLINE_NS = "https://physicalaihub.in/rss/digest"
PRIORITY = {"Timeline": 0, "Funding": 1, "Models": 2, "Robots": 3, "Hardware & compute": 3.5, "Sensors": 3.5, "Actuators": 3.5, "Papers": 4,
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


# Weekday themes (IST), different original robotics scenes every day of the week.
SCENES = ((0,2), (1,1), (0,1), None, (0,0), (1,0), (1,2))
PALETTES = ("#9ad7ff", "#68e9c9", "#b9a3ff", "#62def6", "#ffc27a", "#a4d6ff", "#f8b99b")


def daily_art(day):
    from PIL import Image
    # Optional one-off artwork may be supplied for a date; the rotating
    # original illustration set is the reliable zero-network fallback.
    custom = ROOT / "assets" / "digest-art" / (day.isoformat() + ".jpg")
    if custom.is_file():
        return Image.open(custom).convert("RGB")
    cell = SCENES[day.weekday()]
    if cell is None:
        return Image.open(ROOT / "assets/digest-robot.jpg").convert("RGB")
    with Image.open(ROOT / "assets/digest-scenes.jpg") as sheet:
        w,h = sheet.size
        col,row = cell
        return sheet.crop((w*col//2+2,h*row//3+2,w*(col+1)//2-2,h*(row+1)//3-2)).convert("RGB")


def cover_font(size, bold=False):
    from PIL import ImageFont
    # Condensed editorial type gives headlines room without tiny lettering.
    for family in ("dejavu/DejaVuSansCondensed", "dejavu/DejaVuSans", "liberation2/LiberationSans", "liberation/LiberationSans"):
        p = "/usr/share/fonts/truetype/" + family + ("-Bold" if bold else "-Regular" if "liberation" in family else "") + ".ttf"
        if pathlib.Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default(size)


def wrap_cover(draw, text, face, width, max_lines=2):
    lines, line = [], ""
    for word in text.split():
        trial = (line + " " + word).strip()
        if draw.textlength(trial,font=face) <= width:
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
        while draw.textlength(line,font=face) > width and len(line)>1:
            line = line[:-2].rstrip()+"…"
        lines[i] = line
    return lines


def cover(path, day, rows, fixes, highlights=None, portrait=False):
    """Editorial social artwork featuring three verified additions, never maintenance."""
    from PIL import Image, ImageDraw, ImageOps
    font = cover_font
    art = daily_art(day)
    accent = PALETTES[day.weekday()]
    highlights = highlights if highlights is not None else headlines(rows, fixes)
    highlights = [(category, title) for category, title in highlights
                  if category.casefold() not in ("correction", "corrections", "maintenance")][:3]
    date = day.strftime("%d %B %Y").lstrip("0")
    bg, ink, muted = "#091320", "#f6f9fc", "#a9bdcf"
    mark = Image.open(ROOT / "assets/icon-256.png").convert("RGBA")

    def heading(d, x, y, category, title, width, size, step):
        d.text((x, y), category.upper(), font=font(max(15, size - 7), True), fill=accent)
        face = font(size, True)
        # Keep long research titles readable, shrinking only a few points
        # before using a clearly marked excerpt.
        lines = wrap_cover(d, title, face, width, max_lines=2)
        for smaller in range(size - 1, size - 5, -1):
            if not any(line.endswith("…") for line in lines):
                break
            face = font(smaller, True)
            lines = wrap_cover(d, title, face, width, max_lines=2)
        for i, line in enumerate(lines):
            d.text((x, y + size - 1 + i * step), line, font=face, fill=ink)

    if portrait:
        im = Image.new("RGB", (1080, 1350), bg)
        im.paste(ImageOps.fit(art,(1080,495),centering=(0.5,0.38)),(0,107))
        d = ImageDraw.Draw(im)
        mark = mark.resize((54,54),Image.Resampling.LANCZOS)
        im.paste(mark,(48,26),mark)
        d.text((121,35),"PHYSICAL AI HUB",font=font(31,True),fill=ink)
        d.text((1030,41),date,font=font(25,True),fill=accent,anchor="ra")
        d.rounded_rectangle((826,554,1045,586),radius=7,fill=bg)
        d.text((839,558),"AI illustration",font=font(19),fill=muted)
        d.rectangle((0,598,1080,605),fill=accent)
        d.text((49,625),"Daily Digest",font=font(72,True),fill=ink)
        d.text((54,714),"TOP STORIES",font=font(25,True),fill=accent)
        d.text((1026,718),f"{len(rows)} new entries",font=font(24),fill=muted,anchor="ra")
        for i, (category, title) in enumerate(highlights):
            y = 765 + i * 144
            d.line((54,y-11,1026,y-11),fill="#31465b",width=2)
            heading(d,54,y,category,title,972,35,42)
        d.line((54,1191,1026,1191),fill="#31465b",width=2)
        d.text((54,1220),"Read the complete digest",font=font(31,True),fill=ink)
        d.text((54,1265),"physicalaihub.in/digest/",font=font(29),fill=accent)
    else:
        im = Image.new("RGB",(1200,630),bg)
        im.paste(ImageOps.fit(art,(495,630),centering=(0.5,0.32)),(705,0))
        d = ImageDraw.Draw(im)
        d.rectangle((699,0,705,630),fill=accent)
        mark = mark.resize((42,42),Image.Resampling.LANCZOS)
        im.paste(mark,(40,27),mark)
        d.text((95,36),"PHYSICAL AI HUB",font=font(24,True),fill=ink)
        d.text((665,40),date,font=font(21,True),fill=accent,anchor="ra")
        d.text((39,88),"Daily Digest",font=font(64,True),fill=ink)
        d.text((43,165),"TOP STORIES",font=font(19,True),fill=accent)
        d.text((665,165),f"{len(rows)} new entries",font=font(19),fill=muted,anchor="ra")
        for i, (category, title) in enumerate(highlights):
            y = 207 + i * 104
            d.line((43,y-11,665,y-11),fill="#31465b",width=2)
            heading(d,43,y,category,title,622,27,32)
        d.line((43,510,665,510),fill="#31465b",width=2)
        d.text((43,530),"Read the complete digest",font=font(26,True),fill=ink)
        d.text((43,565),"physicalaihub.in/digest/",font=font(24),fill=accent)
        d.rounded_rectangle((1003,580,1180,609),radius=7,fill=bg)
        d.text((1014,585),"AI illustration",font=font(16),fill=muted)
    im.save(path,format="PNG",optimize=True)



GROUP_STYLE = {
    "Timeline": "timeline", "Research": "research", "Technology": "technology",
    "Industry": "industry", "Learn": "learn", "Community": "community",
    "Corrections and maintenance": "corrections",
}


def digest_groups(rows, fixes):
    groups = []
    for group, categories in CATEGORIES:
        parts = [(c, [r for r in rows if r["category"] == c]) for c in categories]
        parts = [(c, entries) for c, entries in parts if entries]
        if parts:
            groups.append((group, parts))
    if fixes:
        groups.append(("Corrections and maintenance", [("Corrections", fixes)]))
    return groups


def row_title(row, removed=False):
    title = esc(row["title"])
    if row.get("url") and not removed:
        return f'<a href="{esc(row["url"])}" rel="noopener">{title}</a>'
    return title


def bullet(row, correction=False):
    fields = row.get("fields", [])
    removed = "removed" in fields
    title = row_title(row, removed)
    summary = "Removed from the directory." if removed else row.get("summary", "")
    change = (f'<span class="digest-change">{esc(row["category"] + " · " + ", ".join(fields))}</span>'
              if correction else "")
    return (f'<li>{change}<strong class="digest-bullet-title">{title}</strong>'
            + (f'<p>{esc(summary)}</p>' if summary else "") + '</li>')


def issue_body(day, title, desc, url, complete, rows, fixes, highlights, commits, older=None, newer=None):
    """Accessible magazine-style issue, with Discord-style category bullets."""
    date = day.isoformat()
    status = "Completed issue" if complete else "In progress · closes at 8 PM IST"
    pretty_date = day.strftime("%d %B %Y").lstrip("0")
    groups = digest_groups(rows, fixes)
    hero = (
        '<div class="digest-intro">'
        '<a class="digest-back" href="../">← All daily digests</a>'
        f'<div class="digest-byline"><time datetime="{date}">{esc(pretty_date)}</time>'
        f'<span aria-hidden="true">·</span><span class="digest-status{" is-complete" if complete else ""}">{esc(status)}</span></div>'
        f'<h1>{esc(title)}</h1>'
        f'<p class="digest-lede">{esc(desc)} Research, technology, industry and learning resources, collected in one place.</p>'
        f'<figure class="digest-cover"><img src="cover.png" width="1200" height="630" alt="{esc(title + ": " + desc + " Generic AI-generated robot illustration.")}"></figure>'
        '<div class="digest-share" aria-label="Share this issue">'
        f'<a class="digest-share-primary" href="https://www.linkedin.com/sharing/share-offsite/?url={quote(url, safe="")}" rel="noopener">Share on LinkedIn</a>'
        f'<a href="https://twitter.com/intent/tweet?text={quote(title, safe="")}&amp;url={quote(url, safe="")}" rel="noopener">Share on X</a>'
        '<a href="cover.png" download>Download cover</a>'
        '<a href="cover-instagram.png" download>Instagram portrait</a>'
        '<a href="../feed.xml">RSS</a></div>'
        f'<label class="digest-copy">Issue link<input readonly value="{esc(url)}" aria-label="Permalink"></label>'
        '</div>')
    counts = [(len(rows), "New entries"), (len(fixes), "Corrections"),
              (len({r["category"] for r in rows + fixes}), "Categories")]
    stats = '<dl class="digest-stats">' + "".join(f'<div><dt>{label}</dt><dd>{n}</dd></div>' for n,label in counts) + '</dl>'
    toc = '<nav class="digest-toc" aria-label="In this issue"><h2>In this issue</h2><ul>'
    if highlights:
        toc += '<li><a href="#highlights">Top highlights</a></li>'
    for group, parts in groups:
        num = sum(len(entries) for _, entries in parts)
        toc += f'<li><a href="#{GROUP_STYLE[group]}">{esc(group)} <span>{num}</span></a></li>'
    toc += '</ul><p>Reporting window closes at 8 PM IST.</p></nav>'
    body = [stats]
    if highlights:
        by_title = {(r["category"], " ".join(r["title"].split())): r for r in rows}
        body.append('<section class="digest-highlights" id="highlights"><h2>Top highlights</h2><ul>')
        for category, name in highlights:
            row = by_title.get((category, name))
            linked = row_title(row) if row else esc(name)
            body.append(f'<li><span>{esc(category)}</span><strong>{linked}</strong></li>')
        body.append('</ul></section>')
    for group, parts in groups:
        key = GROUP_STYLE[group]
        num = sum(len(entries) for _, entries in parts)
        body.append(f'<section class="digest-section digest-{key}" id="{key}">'
                    f'<h2>{esc(group)}<span aria-label="{num} entries">{num}</span></h2>')
        for category, entries in parts:
            if category != group and group != "Corrections and maintenance":
                body.append(f'<h3>{esc(category)} <small>({len(entries)})</small></h3>')
            body.append('<ul class="digest-bullets">' + "".join(bullet(r, key == "corrections") for r in entries) + '</ul>')
        body.append('</section>')
    body.append('<aside class="digest-note"><h2>More from the Hub</h2>'
                '<p>These updates reflect the committed editorial record for the reporting window. '
                'For the latest articles and open roles, explore the live <a href="../../news/">News</a> '
                'and <a href="../../jobs/">Jobs</a> sections.</p>'
                '<p class="digest-source">Source commits: ' + " · ".join(
                    f'<a href="{REPO}/commit/{sha}" rel="noopener">{sha[:7]}</a>' for sha in commits) + '</p></aside>')
    pagination = '<nav class="digest-pagination" aria-label="Other issues">'
    if older:
        pagination += f'<a href="../{older.isoformat()}/"><span>← Older issue</span><strong>{esc(older.strftime("%d %B %Y"))}</strong></a>'
    if newer:
        pagination += f'<a href="../{newer.isoformat()}/"><span>Newer issue →</span><strong>{esc(newer.strftime("%d %B %Y"))}</strong></a>'
    pagination += '</nav>' if older or newer else '</nav>'
    return hero + '<div class="digest-layout">' + toc + '<article class="digest-article">' + "".join(body) + pagination + '</article></div>'


def archive_card(day, title, desc, complete, highlights, first=False):
    date = day.isoformat()
    status = "Completed" if complete else "In progress"
    lead = highlights[0][1] if highlights else ""
    return (f'<article class="digest-archive-card{" digest-featured" if first else ""}">'
            f'<a href="{date}/"><img src="{date}/cover.png" alt="" width="1200" height="630" loading="{"eager" if first else "lazy"}">'
            f'<div class="digest-archive-info"><p class="digest-archive-meta"><time datetime="{date}">{esc(day.strftime("%d %B %Y"))}</time> · {status}</p>'
            f'<h2>{esc(title)}</h2>'
            + (f'<p class="digest-archive-lead">{esc(lead)}</p>' if lead else "")
            + f'<p class="digest-archive-count">{esc(desc)}</p><span class="digest-read">Read issue →</span></div></a></article>')


def build(head, item, now=None, footer=lambda: ""):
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
    all_issues = list(issues())
    for index, (day, rows, fixes, commits) in enumerate(all_issues):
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
        cover(path / "cover-instagram.png", day, rows, fixes, highlights, portrait=True)
        ld = {"@context": "https://schema.org", "@type": "Article", "headline": title,
              "description": desc, "url": url, "image": img,
              "publisher": {"@type": "Organization", "name": "Physical AI Hub", "url": SITE}}
        if complete:
            ld["datePublished"] = cutoff.isoformat()
        header = head(title + " · Physical AI Hub", desc, url, "digest", "article", img=img, ld=ld)
        header = header.replace('="../', '="../../')
        header = header.replace("</head>", '<link rel="alternate" type="application/rss+xml" title="Daily Digest" href="../feed.xml">\n</head>')
        older = all_issues[index + 1][0] if index + 1 < len(all_issues) else None
        newer = all_issues[index - 1][0] if index else None
        body = issue_body(day, title, desc, url, complete, rows, fixes, highlights, commits, older, newer)
        (path / "index.html").write_text(header + '<main class="prose digest-page digest-issue" id="main" tabindex="-1">' + body + '</main>' + footer() + '</body></html>\n')
        cards.append(archive_card(day, title, desc, complete, highlights, first=index == 0))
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
            ET.SubElement(node, "{" + HEADLINE_NS + "}portrait", url=url + "cover-instagram.png", type="image/png")
    desc = "A permanent archive of the Hub’s research and industry updates, consolidated each evening at 8 PM IST."
    (output / "index.html").write_text(head("Daily Digest · Physical AI Hub", desc, SITE + "digest/", "digest") +
        '<main class="prose digest-page digest-archive" id="main" tabindex="-1"><div class="digest-archive-header">'
        '<h1>Daily Digest</h1><p>' + esc(desc) +
        '</p><div class="digest-share"><a href="feed.xml">Subscribe via RSS</a><a href="../blogs.html">Engineering blogs</a></div></div>'
        '<div class="digest-archive-grid">' + "".join(cards) + '</div></main>' + footer() + '</body></html>\n')
    ET.ElementTree(xml).write(output / "feed.xml", encoding="utf-8", xml_declaration=True)
    sitemap.append((SITE + "digest/", None))
    return rss, sitemap, search
