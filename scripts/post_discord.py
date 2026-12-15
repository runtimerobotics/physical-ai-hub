#!/usr/bin/env python3
"""Build the Discord message for one daily update and print it as JSON (a webhook payload).

Usage: post_discord.py OLD_SHA NEW_SHA > payloads.jsonl   (one webhook payload per line)
What is new is read from the data files at both commits, not from the commit message, so the post
lists exactly what appeared on the site. Run by .github/workflows/discord.yml after a deploy.
"""
import json, subprocess, sys
from datetime import datetime, timedelta, timezone

SITE = "https://physicalaihub.in/"
COLOR = 0x2852C9  # the site's accent blue
MAX_ITEMS = 4  # per section; the rest become "+N more"
LINE_ITEMS = 6  # papers, events, companies and learn are shown on one line
LIMIT = 1900  # Discord allows 2000 characters per message; a big day is split into more messages
MAX_MESSAGES = 3


def load(sha, path):
    try:
        return json.loads(subprocess.run(["git", "show", f"{sha}:{path}"], capture_output=True, check=True).stdout)
    except (subprocess.CalledProcessError, json.JSONDecodeError):
        return None


def added(old, new, path, key, name):
    """Items in data file `path` (list under `key`, or the file itself) whose `name` is new."""
    get = lambda d: (d if key is None else (d or {}).get(key)) or []
    before = {name(x) for x in get(load(old, path))}
    return [x for x in get(load(new, path)) if name(x) not in before]


def payload(old, new):
    timeline = added(old, new, "data/timeline.json", None, lambda e: e["id"])
    recent = (datetime.now() - timedelta(days=60)).strftime("%Y-%m-%d")
    funding = [e for e in timeline if e["category"] == "funding"]
    news = [e for e in timeline if e["category"] != "funding" and e["date"] >= recent]
    history = [e for e in timeline if e["category"] != "funding" and e["date"] < recent]
    robots = added(old, new, "data/robots.json", "robots", lambda x: x["name"])
    models = added(old, new, "data/models.json", "models", lambda x: x["name"])
    papers = added(old, new, "data/papers.json", "papers", lambda x: x["url"])
    companies = added(old, new, "data/companies.json", "companies", lambda x: x["name"])
    events = added(old, new, "data/events.json", "events", lambda x: x["name"])
    learn = added(old, new, "data/learn.json", "items", lambda x: x["url"])

    nice = lambda d: datetime.strptime(d, "%Y-%m-%d").strftime("%-d %b")
    link = lambda text, url: f"[{text}](<{url}>)"  # <...> stops Discord from adding a preview card for every link
    page = lambda e: link(e["title"], f"{SITE}e/{e['id']}.html")
    # (heading, items, how one item reads, as a list or on one line, tab page), in the order shown
    sections = [
        ("📰  News", news, page, "list", ""),
        ("💰  Funding", funding, page, "list", "funding/"),
        ("🤖  Robots", robots, lambda x: f"**{x['name']}**  ·  {x['maker']}", "list", "robots/"),
        ("🧠  Models", models, lambda x: f"**{x['name']}**  ·  {x['org']}", "list", "models/"),
        ("📄  Papers", papers, lambda x: x["title"].split(":")[0] if ":" in x["title"][:40] else x["title"][:50].rsplit(" ", 1)[0] + ("…" if len(x["title"]) > 50 else ""), "line", "papers/"),
        ("📅  Events", events, lambda x: f"{x['name']} ({nice(x['start'])})", "line", "events/"),
        ("🏢  Companies", companies, lambda x: x["name"], "line", "companies/"),
        ("📚  Learn", learn, lambda x: x["title"], "line", "learn.html"),
        ("🏛️  History", history, page, "list", ""),
    ]
    counts = "  ·  ".join(f"**{len(items)}** {title.split()[-1].lower()}" for title, items, *_ in sections if items)
    head = [f"## 🦾  Physical AI Hub · Daily update",
            f"-# {datetime.now():%A, %-d %B %Y}  ·  free and open  ·  <{SITE}>", ""]
    head.append(counts if counts else "No new entries today, only rechecks and fixes.")
    blocks = []
    for title, items, line, style, tab in sections:
        if not items:
            continue
        heading = f"### {title}"
        if style == "list":
            block = [heading] + [f"- {line(x)}" for x in items[:MAX_ITEMS]]
            if len(items) > MAX_ITEMS:
                block.append(f"-# +{len(items) - MAX_ITEMS} more on {link('the site', SITE + tab)}")
        else:
            extra = len(items) - LINE_ITEMS
            block = [heading, "  ·  ".join(line(x) for x in items[:LINE_ITEMS])
                     + (f"  ·  {link(f'+{extra} more', SITE + tab)}" if extra > 0 else "")]
        blocks.append("\n".join(block))
    # pack the sections into as few messages as fit Discord's 2000-character limit
    messages = ["\n".join(head)]
    for block in blocks:
        if len(messages[-1]) + len(block) + 2 > LIMIT:
            messages.append(block)
        else:
            messages[-1] += "\n\n" + block
    messages[-1] += f"\n\n**[Open Physical AI Hub →](<{SITE}>)**"
    base = {"username": "Physical AI Hub", "avatar_url": SITE + "assets/icon-256.png", "allowed_mentions": {"parse": []}}
    out = [dict(base, content=m[:2000]) for m in messages[:MAX_MESSAGES]]
    out[-1]["embeds"] = [{"color": COLOR, "url": SITE, "image": {"url": SITE + "assets/og-image.png"}}]
    return out


if __name__ == "__main__":
    for message in payload(sys.argv[1], sys.argv[2]):
        print(json.dumps(message, ensure_ascii=False))
