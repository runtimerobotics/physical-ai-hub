#!/usr/bin/env python3
"""Build the Discord message for one daily update and print it as JSON (a webhook payload).

Usage: post_discord.py OLD_SHA NEW_SHA > payload.json
What is new is read from the data files at both commits, not from the commit message, so the post
lists exactly what appeared on the site. Run by .github/workflows/discord.yml after a deploy.
"""
import json, subprocess, sys
from datetime import datetime, timedelta, timezone

SITE = "https://physicalaihub.in/"
COLOR = 0x2852C9  # the site's accent blue
MAX_ITEMS = 5  # per section; the rest become "+N more"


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


def section(items, line):
    lines = [line(x) for x in items[:MAX_ITEMS]]
    if len(items) > MAX_ITEMS:
        lines.append(f"*+{len(items) - MAX_ITEMS} more on the site*")
    text = "\n".join(lines)
    return text if len(text) <= 1024 else text[:1000].rsplit("\n", 1)[0] + "\n*…more on the site*"


def payload(old, new):
    entry = lambda e: f"• [{e['title']}]({SITE}e/{e['id']}.html)"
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

    fields = []
    def add(title, items, line, inline=False):
        if items:
            fields.append({"name": title, "value": section(items, line), "inline": inline})
    add("📰  News", news, entry)
    add("💰  Funding", funding, entry)
    add("🏛️  History", history, entry)
    add("🤖  New robots", robots, lambda x: f"• [{x['name']}]({x['url']}) · {x['maker']}")
    add("🧠  New models", models, lambda x: f"• **{x['name']}** · {x['org']}")
    add("📄  Papers", papers, lambda x: f"• [{x['title'].split(':')[0]}]({x['url']})")
    add("🏢  Companies", companies, lambda x: f"• [{x['name']}]({x['url']}) · {x['country']}", inline=True)
    add("📅  Events", events, lambda x: f"• [{x['name']}]({x['url']}) · {datetime.strptime(x['start'], '%Y-%m-%d'):%d %b}", inline=True)
    add("📚  Learn", learn, lambda x: f"• [{x['title']}]({x['url']})")

    counts = [(len(timeline) - len(funding), "timeline"), (len(funding), "funding"), (len(papers), "papers"),
              (len(robots), "robots"), (len(models), "models"), (len(companies), "companies"),
              (len(events), "events"), (len(learn), "learn")]
    summary = "  ·  ".join(f"**{n}** {label}" for n, label in counts if n)
    embed = {
        "title": f"Daily update · {datetime.now():%d %B %Y}",
        "url": SITE,
        "description": (summary or "Rechecks and fixes only today.") + "\n​",
        "color": COLOR,
        "thumbnail": {"url": SITE + "assets/icon-256.png"},
        "fields": fields[:25],
        "footer": {"text": "Physical AI Hub · free and open · physicalaihub.in"},
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    # a thin spacer field before the footer keeps the last section from touching it
    if fields:
        embed["fields"].append({"name": "​", "value": f"[**Open Physical AI Hub →**]({SITE})"})
    return {"username": "Physical AI Hub", "avatar_url": SITE + "assets/icon-256.png",
            "embeds": [embed], "allowed_mentions": {"parse": []}}


if __name__ == "__main__":
    print(json.dumps(payload(sys.argv[1], sys.argv[2]), ensure_ascii=False))
