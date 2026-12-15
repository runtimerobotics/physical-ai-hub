#!/usr/bin/env python3
"""Post one daily update to Discord: the text messages plus a collage of the day's pictures.

Usage: post_discord.py OLD_SHA NEW_SHA [--post]   (without --post: print the messages, save update.png)
What is new is read from the data files at both commits, not from the commit message, so the post
lists exactly what appeared on the site. Run by .github/workflows/discord.yml after a deploy.
"""
import io, json, os, pathlib, re, subprocess, sys, time, urllib.request
from datetime import datetime, timedelta, timezone

SITE = "https://physicalaihub.in/"
ROOT = pathlib.Path(__file__).resolve().parent.parent
USER_AGENT = "physical-ai-hub-review/1.0"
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
    # (caption, picture, "photo" fills its tile, "logo" sits centred on white)
    tiles = ([(x["name"], x.get("image"), "photo") for x in robots] + [(x["name"], x.get("logo"), "logo") for x in events]
             + [(x["name"], x.get("logo"), "logo") for x in companies])
    return out, [t for t in tiles if t[1]]


def fetch_image(src):
    """A picture from the repo (assets/...) or the web, or None if it cannot be read."""
    from PIL import Image
    try:
        if src.startswith("https://"):
            req = urllib.request.Request(src, headers={"User-Agent": USER_AGENT})
            data = urllib.request.urlopen(req, timeout=20).read()
        else:
            data = (ROOT / src).read_bytes()
        img = Image.open(io.BytesIO(data))
        img.load()
        return img.convert("RGBA")
    except Exception as e:  # a missing picture only drops its tile
        print("collage: skipped", src, e, file=sys.stderr)
        return None


def font(size, bold=False):
    from PIL import ImageFont
    for path in (f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' if bold else ''}.ttf",
                 f"/usr/share/fonts/truetype/liberation/LiberationSans-{'Bold' if bold else 'Regular'}.ttf"):
        if pathlib.Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size)


def collage(tiles, date):
    """PNG bytes: the day's robot photos and logos as captioned white tiles on the site's dark
    background, under a title bar. None when fewer than two pictures could be read."""
    from PIL import Image, ImageDraw
    pics = [(name, img, kind) for name, img, kind in ((n, fetch_image(src), k) for n, src, k in tiles[:12])
            if img is not None and min(img.size) >= 48][:8]
    if len(pics) < 2:
        return None
    W, H, top, pad, gap = 1200, 675, 104, 36, 20
    bg, ink, muted, accent = (22, 24, 29), (232, 234, 239), (150, 156, 168), (143, 180, 255)
    canvas = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(canvas)
    d.text((pad, 30), "Physical AI Hub", font=font(40, True), fill=ink)
    x = pad + d.textlength("Physical AI Hub", font=font(40, True)) + 18
    d.text((x, 40), f"Daily update  ·  {date}", font=font(28), fill=accent)
    d.text((W - pad, 44), "physicalaihub.in", font=font(22), fill=muted, anchor="ra")
    cols = min(4, len(pics)) if len(pics) != 5 else 3
    rows = (len(pics) + cols - 1) // cols
    caption = 32
    tw = (W - 2 * pad - (cols - 1) * gap) // cols
    th = (H - top - pad - (rows - 1) * gap) // rows
    for i, (name, img, kind) in enumerate(pics):
        r, c = divmod(i, cols)
        in_row = min(cols, len(pics) - r * cols)  # centre a short last row
        x0 = pad + c * (tw + gap) + (cols - in_row) * (tw + gap) // 2
        y0 = top + r * (th + gap)
        box = (tw, th - caption)
        tile = Image.new("RGBA", box, (255, 255, 255, 255))
        if kind == "photo":  # fill the tile, cropping the edges evenly
            scale = max(box[0] / img.width, box[1] / img.height)
            img = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)
            left, upper = (img.width - box[0]) // 2, (img.height - box[1]) // 2
            img = img.crop((left, upper, left + box[0], upper + box[1]))
            tile.alpha_composite(img)
        else:  # whole logo, at most 70 % of the tile's width and 55 % of its height
            scale = min(box[0] * 0.7 / img.width, box[1] * 0.55 / img.height)
            img = img.resize((max(1, round(img.width * scale)), max(1, round(img.height * scale))), Image.LANCZOS)
            tile.alpha_composite(img, ((box[0] - img.width) // 2, (box[1] - img.height) // 2))
        mask = Image.new("L", box, 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, box[0] - 1, box[1] - 1), radius=14, fill=255)
        canvas.paste(tile.convert("RGB"), (x0, y0), mask)
        label, f = re.sub(r"\s+20\d\d$", "", name), font(17, True)  # the year is in the title bar
        while d.textlength(label, font=f) > tw and len(label) > 4:
            label = label[:-2].rstrip() + "…"
        d.text((x0 + tw // 2, y0 + th - caption + 8), label, font=f, fill=ink, anchor="ma")
    out = io.BytesIO()
    canvas.save(out, "PNG", optimize=True)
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
    messages, tiles = payload(sys.argv[1], sys.argv[2])
    png = collage(tiles, datetime.now().strftime("%-d %B %Y"))
    if not png:  # too few pictures today: show the site banner instead
        messages[-1]["embeds"] = [{"color": COLOR, "url": SITE, "image": {"url": SITE + "assets/og-image.png"}}]
    if "--post" in sys.argv:
        for i, message in enumerate(messages):
            send(os.environ["DISCORD_WEBHOOK_URL"], message, png if i == len(messages) - 1 else None)
            time.sleep(2)
    else:
        for message in messages:
            print(json.dumps(message, ensure_ascii=False))
        if png:
            pathlib.Path("update.png").write_bytes(png)
