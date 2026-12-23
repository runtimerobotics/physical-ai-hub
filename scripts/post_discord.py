#!/usr/bin/env python3
"""Post one daily update to Discord: a picture of the day, then every new item by section.

Usage: post_discord.py OLD_SHA NEW_SHA [--post]   (without --post: print the messages, save update.png)
Compare the committed directories at both revisions. News is generated at deployment, so use the live
feed for completed publication days between the two daily updates. Run by .github/workflows/discord.yml after a deploy.
"""
from build_digest import cover, headlines

import io, json, os, pathlib, re, subprocess, sys, time, urllib.request
from datetime import datetime, timedelta, timezone

SITE = "https://physicalaihub.in/"
ROOT = pathlib.Path(__file__).resolve().parent.parent
REPORT = "https://github.com/runtimerobotics/physical-ai-hub/issues/new?template=correction.yml"
USER_AGENT = "physical-ai-hub-review/1.0"
IST = timezone(timedelta(hours=5, minutes=30))
COLOR = 0x2852C9  # the site's accent blue
LIMIT = 1900  # Discord allows 2000 characters per message; a big day is split into more messages


def load(sha, path):
    try:
        return json.loads(subprocess.run(["git", "show", f"{sha}:{path}"], capture_output=True, check=True).stdout)
    except (subprocess.CalledProcessError, json.JSONDecodeError):
        return None


def added(old, new, path, key, name):
    """Items in data file `path` (list under `key`, or the file itself) whose `name` is new. An item that only changed
    its name is not: its link belongs to an item whose old name is gone."""
    get = lambda d: (d if key is None else (d or {}).get(key)) or []
    link = lambda x: x.get("url") or x.get("paper") or x.get("code")
    was, now = get(load(old, path)), get(load(new, path))
    before, names = {name(x) for x in was}, {name(x) for x in now}
    if key == "products":
        return [x for x in now if name(x) not in before]
    renamed = {link(x) for x in was if name(x) not in names} - {None}
    # URL corrections in URL-keyed directories must not look like additions.
    # Match an unchanged title when the old identity disappears.
    old_titles = {" ".join((x.get("title") or x.get("name") or "").casefold().split())
                  for x in was if name(x) not in names}
    return [x for x in now if name(x) not in before and link(x) not in renamed
            and " ".join((x.get("title") or x.get("name") or "").casefold().split()) not in old_titles]


def made(sha):
    """When the update was committed: a late or repeated post still carries the update's own date."""
    out = subprocess.run(["git", "show", "-s", "--format=%cI", sha], capture_output=True, text=True, check=True).stdout
    return datetime.fromisoformat(out.strip()).astimezone(IST)


def hiring(old, new):
    """Companies whose job board was added to COMPANIES in scripts/update_feeds.py."""
    def boards(sha):
        src = subprocess.run(["git", "show", f"{sha}:scripts/update_feeds.py"], capture_output=True, text=True).stdout
        return re.findall(r'^\s*\("([^"]+)", "(?:greenhouse|ashby|lever|workable|smartrecruiters)"', src, re.M)
    before = set(boards(old))
    return [{"name": n} for n in boards(new) if n not in before] if before else []


def dates(e):
    a, b = (datetime.strptime(e[k], "%Y-%m-%d") for k in ("start", "end"))
    if a == b:
        return f"{a:%-d %b %Y}"
    return f"{a:%-d}–{b:%-d %b %Y}" if (a.year, a.month) == (b.year, b.month) else f"{a:%-d %b} – {b:%-d %b %Y}"


# Keep the individual categories for counts and image selection.
GROUPS = [
    ("📅 Timeline", ("Timeline",)),
    ("📰 News", ("News",)),
    ("🔬 Research", ("Papers", "AI models")),
    ("🤖 Technology", ("Robots", "Hardware & compute", "Sensors", "Actuators", "Simulation", "Software frameworks")),
    ("🏢 Industry", ("Companies", "Funding", "Job boards")),
    ("📚 Learn & Blogs", ("Blogs", "Tutorials & courses", "Projects", "Documentation", "Learn")),
    ("🌐 Community & Events", ("Events",)),
]


def news_items(old, new):
    """Use non-overlapping publication dates. Same-day updates cannot repeat the previous day's feed."""
    start, stop = made(old).date().isoformat(), made(new).date().isoformat()
    if start >= stop:
        return []
    try:
        req = urllib.request.Request(SITE + "data/news.json", headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=12) as response:
            items = json.load(response)["items"]
        return [x for x in items if start <= x["date"] < stop and isinstance(x.get("title"), str) and x["title"]
                and re.fullmatch(r"https://[^\s<>]+", x.get("url", ""))]
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"News feed unavailable ({type(exc).__name__}), continuing with committed additions", file=sys.stderr)
        return []


def sections(old, new):
    """[(heading, (singular, plural), items, how one item reads, "list" or "line")] with at least one item."""
    timeline = added(old, new, "data/timeline.json", None, lambda e: e["id"])
    resources = added(old, new, "data/learn.json", "items", lambda x: x["url"])

    def resource_kind(x):
        if x["category"] == "framework":
            return "Software frameworks"
        if x.get("topic") == "simulation":
            return "Simulation"
        return {"tutorial": "Tutorials & courses", "docs": "Documentation", "project": "Projects"}.get(x["category"], "Learn")

    link = lambda text, url: f"[{re.sub(r'([][*_`~|])', r'\\\1', text)}](<{url}>)"  # <...> stops a preview card for every link
    page = lambda e: link(e["title"], f"{SITE}e/{e['id']}.html")
    named = lambda key: lambda x: link(x[key], x["url"])
    every = [
        ("Timeline", ("milestone", "milestones"), [e for e in timeline if e["category"] != "funding"], page, "list"),
        ("News", ("news story", "news stories"), news_items(old, new), named("title"), "list"),
        ("Funding", ("deal", "deals"), [e for e in timeline if e["category"] == "funding"], page, "list"),
        ("Robots", ("robot", "robots"), added(old, new, "data/robots.json", "robots", lambda x: x["name"]),
         lambda x: f"{link(x['name'], x['url'])} by {x['maker']}" + (f", {x['price'].replace('<', 'under ')}" if x.get("price") else ""), "list"),
        *((label, words, added(old, new, f"data/{file}.json", "products", lambda x: x["id"]),
           lambda x: f"{link(x['name'], SITE + 'hardware-' + x['id'] + '.html')} by {x['maker']}", "list")
          for file, label, words in (("hardware", "Hardware & compute", ("compute product", "compute products")),
                                    ("sensors", "Sensors", ("sensor", "sensors")),
                                    ("actuators", "Actuators", ("actuator / controller", "actuators / controllers")))),
        ("AI models", ("AI model", "AI models"), added(old, new, "data/models.json", "models", lambda x: x["name"]),
         lambda x: f"{link(x['name'], x.get('paper') or x.get('code') or SITE + 'models/')} by {x['org']}", "list"),
        ("Papers", ("paper", "papers"), added(old, new, "data/papers.json", "papers", lambda x: x["url"]),
         lambda x: f"{link(x['title'], x['url'])} ({x['year']})", "list"),
        ("Events", ("event", "events"), added(old, new, "data/events.json", "events", lambda x: x["name"]),
         lambda x: f"{link(x['name'], x['url'])}, {dates(x)}, {x['place']}", "list"),
        ("Blogs", ("blog post", "blog posts"), added(old, new, "data/blogs.json", None, lambda x: x["slug"]),
         lambda x: link(x["title"], f"{SITE}blog-{x['slug']}.html"), "list"),
        *((kind, ("resource", "resources"), [x for x in resources if resource_kind(x) == kind], named("title"), "list")
          for kind in ("Tutorials & courses", "Projects", "Documentation", "Software frameworks", "Simulation", "Learn")),
        ("Companies", ("company", "companies"), added(old, new, "data/companies.json", "companies", lambda x: x["name"]), named("name"), "line"),
        ("Job boards", ("job board", "job boards"), hiring(old, new), lambda x: link(x["name"], SITE + "#/jobs"), "line"),
    ]
    by_name = {section[0]: section for section in every if section[2]}
    return [by_name[key] for _, keys in GROUPS for key in keys if key in by_name]


def count(n, words):
    return f"{n} {words[n != 1]}"


def grouped(found):
    by_name = {section[0]: section for section in found}
    for heading, keys in GROUPS:
        parts = [by_name[key] for key in keys if key in by_name]
        if parts:
            yield heading, parts


def payload(found, date):
    """Only nonempty groups, with clickable titles and intact links across message splits."""
    def size(text):
        return len(text.encode("utf-16-le")) // 2

    totals = {}
    for _, words, items, *_ in found:
        totals[words] = totals.get(words, 0) + len(items)
    texts = [f"## Daily update · {date:%-d %B %Y}\n" + ", ".join(count(n, words) for words, n in totals.items()) + "."]
    body = ""
    for heading, parts in grouped(found):
        first = True
        for title, _, items, line, _ in parts:
            for item in items:
                prefix = "" if title in ("Timeline", "News", "Events") else f"**{title}** · "
                row = f"- {prefix}{line(item)}"
                if size(row) > LIMIT - 100:
                    row = f"- {prefix}[{(item.get('title') or item.get('name') or title)[:120]}…](<{SITE}new/>)"
                piece = (f"\n### {heading}\n" if first else "\n") + row
                if body and size(body + piece) > LIMIT:
                    texts.append(body.strip())
                    body = f"### {heading}{'' if first else ' (continued)'}\n{row}"
                else:
                    body += piece
                first = False
    footer = f"\n\n-# Explore everything at [physicalaihub.in](<{SITE}>)  ·  [Daily Digest](<{SITE}digest/>)  ·  Spotted a mistake? [Tell us](<{REPORT}>)"
    if size(body + footer) > LIMIT:
        texts.append(body.strip())
        body = ""
    texts.append((body + footer).strip())
    base = {"username": "Physical AI Hub", "avatar_url": SITE + "assets/icon-256.png", "allowed_mentions": {"parse": []}}
    return [dict(base, content=t) for t in texts]


def picture(found, date):
    """Use the same branded artwork and editorial headline layout as social covers."""
    rows = [{"category": "Models" if title == "AI models" else title,
             "title": item.get("title") or item.get("name"),
             "url": item.get("url") or item.get("paper"),
             "significance": item.get("significance", 0),
             "date": str(item.get("date", item.get("year", "")))}
            for title, _, items, *_ in found for item in items]
    rows = [row for row in rows if row["title"]]
    out = io.BytesIO()
    cover(out, date.date(), rows, [], headlines(rows, []))
    return out.getvalue()


def send(webhook, message, png=None):
    """POST one message; with a PNG, upload it and show it as the message's picture."""
    if png:
        message = dict(message, embeds=[{"color": COLOR, "url": SITE, "image": {"url": "attachment://update.png"}}],
                       attachments=[{"id": 0, "filename": "update.png"}])
        boundary = "----physicalaihub" + str(len(png))
        body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"payload_json\"\r\nContent-Type: application/json\r\n\r\n"
                + json.dumps(message) + f"\r\n--{boundary}\r\nContent-Disposition: form-data; name=\"files[0]\"; filename=\"update.png\"\r\n"
                "Content-Type: image/png\r\n\r\n").encode() + png + f"\r\n--{boundary}--\r\n".encode()
        ctype = f"multipart/form-data; boundary={boundary}"
    else:
        body, ctype = json.dumps(message).encode(), "application/json"
    req = urllib.request.Request(webhook, data=body, headers={"Content-Type": ctype, "User-Agent": USER_AGENT})
    urllib.request.urlopen(req, timeout=30).read()


if __name__ == "__main__":
    # post_discord.py OLD NEW            print the messages and save update.png to look at
    # post_discord.py OLD NEW --post     send them to the webhook in $DISCORD_WEBHOOK_URL
    found = sections(sys.argv[1], sys.argv[2])
    if not found:
        print("nothing new on the site, so nothing to post")
        sys.exit(0)
    date = made(sys.argv[2])
    messages, png = payload(found, date), picture(found, date)
    if "--post" in sys.argv:
        for i, message in enumerate(messages):
            send(os.environ["DISCORD_WEBHOOK_URL"], message, None if i else png)
            time.sleep(2)
    else:
        for message in messages:
            print(json.dumps(message, ensure_ascii=False))
        pathlib.Path("update.png").write_bytes(png)
