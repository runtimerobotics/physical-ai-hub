#!/usr/bin/env python3
"""Do the mechanical part of the daily update without an AI agent, so the research run stays small.

    python3 scripts/daily_prep.py [OUT_DIR]      (default /tmp/pah-prep)

1. Writes short name lists of everything already on the site to OUT_DIR/*.txt, so research agents can
   check for duplicates without reading the full data files.
2. Tests every robot image, company website, job board and news feed, and checks events for past
   dates and passed deadlines. Prints only the problems.
3. Picks today's recheck set: about 5 entries each from robots, models, companies, papers and learn,
   rotating by date so every entry comes round again.
"""
import json, pathlib, sys, time, urllib.error, urllib.request, zlib
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

ROOT = pathlib.Path(__file__).resolve().parent.parent
if any(a.startswith("-") for a in sys.argv[1:]) or len(sys.argv) > 2:
    sys.exit(__doc__)  # no options: --help must not become a folder name
OUT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/pah-prep")
UA = "physical-ai-hub-review/1.0"
TODAY = date.today()
RECHECK = 5

sys.path.insert(0, str(ROOT / "scripts"))
import update_feeds as feeds  # noqa: E402  (job board and feed helpers)


def data(name):
    return json.loads((ROOT / "data" / name).read_text())


def status(url):
    """(HTTP status or error text, content type) for one GET, reading only the start of the body."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=20) as r:
            r.read(2048)
            return r.status, r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception as e:
        return type(e).__name__, ""


def inventories(t, robots, models, papers, companies, events, learn):
    OUT.mkdir(parents=True, exist_ok=True)
    lists = {
        "timeline.txt": [f"{e['date']}  {e['id']}  {e['title']}" for e in t],
        "robots.txt": [f"{r['name']}  |  {r['maker']}" for r in robots],
        "models.txt": [f"{m['name']}  |  {m['org']}  |  {m.get('paper') or ''}" for m in models],
        "papers.txt": [f"{p['url']}  {p['title']}" for p in papers],
        "companies.txt": [f"{c['name']}  |  {c['country']}  |  {c['url']}" for c in companies],
        "events.txt": [f"{v['start']}  {v['name']}  |  {v['place']}" for v in events],
        "learn.txt": [f"{i['title']}  |  {i['url']}" for i in learn],
        "jobs.txt": [f"{n}  |  {k}  |  {b}" for n, k, b in feeds.COMPANIES],
        "feeds.txt": [f"{n}  |  {u}" for n, u, _ in feeds.FEEDS],
    }
    for name, rows in lists.items():
        (OUT / name).write_text("\n".join(rows) + "\n")
    print(f"Name lists written to {OUT}/ ({', '.join(lists)})")


def problems(robots, companies, events):
    found = []
    with ThreadPoolExecutor(8) as pool:
        imgs = [(r["name"], r["image"]) for r in robots if r["image"].startswith("https://")]
        for (name, url), (code, ctype) in zip(imgs, pool.map(status, [u for _, u in imgs])):
            if code != 200 or not ctype.startswith("image/"):
                found.append(f"robot image  {name}: {code} {ctype}  {url}")
        for r in robots:
            if not r["image"].startswith("https://") and not (ROOT / r["image"]).is_file():
                found.append(f"robot image  {r['name']}: missing file {r['image']}")
        for c, (code, _) in zip(companies, pool.map(status, [c["url"] for c in companies])):
            if code not in (200, 401, 403, 429):
                found.append(f"company site  {c['name']}: {code}  {c['url']}")
        def board(entry):
            for attempt in range(3):  # Greenhouse answers 429 under load; wait and retry
                try:
                    info, jobs = feeds.open_board(*entry)
                    return len(jobs) if info else "closed: the board and its adverts answer 404"
                except Exception as e:
                    error = f"{type(e).__name__} {getattr(e, 'code', '')}".strip()
                    time.sleep(5 * (attempt + 1))
            return error
        for (name, _, _), n in zip(feeds.COMPANIES, pool.map(board, feeds.COMPANIES)):
            if not isinstance(n, int) or n == 0:
                found.append(f"job board  {name}: {n if n else 'empty'}")
        def feed(entry):
            name, url, only = entry
            try:
                items = feeds.parse_feed(name, feeds.get(url), only)
                return len(items), max((i["date"] for i in items if i["date"]), default="")
            except Exception as e:
                return type(e).__name__, ""
        stale = (TODAY - timedelta(days=60)).isoformat()
        for (name, _, _), (n, newest) in zip(feeds.FEEDS, pool.map(feed, feeds.FEEDS)):
            if not isinstance(n, int) or n == 0 or newest < stale:
                found.append(f"news feed  {name}: {n} items, newest {newest or 'none'}")
    for v in events:
        if v["end"] < (TODAY - timedelta(days=30)).isoformat():
            found.append(f"event  {v['name']}: ended {v['end']}, remove it and its logo")
        if v.get("deadline") and v["deadline"] < TODAY.isoformat():
            found.append(f"event  {v['name']}: deadline {v['deadline']} ({v['deadline_for']}) has passed")
    print(f"\nProblems ({len(found)}):" if found else "\nProblems: none")
    for line in found:
        print("  " + line)


def due(name, day, size):
    """Whether an entry is due today. Its turn comes from its own name, so adding entries moves nobody else's turn;
    the cycle doubles as the list grows, which keeps it to about RECHECK entries a day."""
    cycle = 1
    while cycle * RECHECK < size:
        cycle *= 2
    return zlib.crc32(name.encode()) % cycle == day % cycle


def rechecks(**files):
    print("\nRecheck today (rotating by date):")
    for name, (items, label) in files.items():
        pick = [label(x) for x in items if due(label(x), TODAY.toordinal(), len(items))]
        print(f"  {name}: " + ("; ".join(pick) or "none today"))


if __name__ == "__main__":
    assert all(sum(due(str(n), d, 100) for d in range(32)) == 1 for n in range(100))  # everyone gets one turn per cycle
    t = data("timeline.json")
    robots, models = data("robots.json")["robots"], data("models.json")["models"]
    papers, companies = data("papers.json")["papers"], data("companies.json")["companies"]
    events, learn = data("events.json")["events"], data("learn.json")["items"]
    inventories(t, robots, models, papers, companies, events, learn)
    problems(robots, companies, events)
    rechecks(robots=(robots, lambda x: x["name"]), models=(models, lambda x: x["name"]),
             companies=(companies, lambda x: x["name"]), papers=(papers, lambda x: x["title"][:60]),
             learn=(learn, lambda x: x["title"]))
