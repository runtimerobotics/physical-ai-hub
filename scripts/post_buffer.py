"""Publish the completed IST Daily Digest, once per connected target.

Use Buffer's own post history for deduplication, including error and draft states.
Never backfill earlier dates or retry failed posts by creating a second post.
"""
import base64
import json
import os
import re
import struct
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from xml.etree import ElementTree as ET

from buffer_check import query

SITE = "https://physicalaihub.in"
IST = timezone(timedelta(hours=5, minutes=30))
TARGETS = ("linkedin", "instagram", "twitter")
STATUSES = "draft, error, needs_approval, scheduled, sending, sent"
HEADLINE_NS = "https://physicalaihub.in/rss/digest"


def destinations(token):
    orgs = query(token, "query { account { organizations { id } } }")["account"]["organizations"]
    # Fail closed if the account setup changes; never choose an arbitrary profile.
    if len(orgs) != 1:
        raise RuntimeError("Expected exactly one Buffer organization; review destinations.")
    org = orgs[0]["id"]
    data = query(token, "query { channels(input: { organizationId: " + json.dumps(org) + " }) { id service } }")
    result = {}
    for service in TARGETS:
        ids = [c["id"] for c in data["channels"] if c["service"] == service]
        if len(ids) != 1:
            raise RuntimeError(f"Expected one {service} channel; review destinations.")
        result[service] = ids[0]
    return org, result


def get_public(url, limit):
    request = urllib.request.Request(url, headers={"User-Agent": "PhysicalAIHub-Digest/1.0", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(request, timeout=30) as response:
        if response.geturl() != url or response.status != 200:
            raise RuntimeError("Unexpected public digest URL or HTTP status")
        data = response.read(limit + 1)
        if len(data) > limit:
            raise RuntimeError("Public digest data exceeded size limit")
        return data


def today_issue(now, xml):
    if now.hour < 20:
        return None
    day = now.date().isoformat()
    url = f"{SITE}/digest/{day}/"
    matches = [item for item in ET.fromstring(xml).findall("channel/item") if item.findtext("guid") == url]
    if not matches:
        return None
    if len(matches) != 1:
        raise RuntimeError("Duplicate issue GUID in RSS")
    item = matches[0]
    image = item.find("enclosure")
    portrait = item.find("{" + HEADLINE_NS + "}portrait")
    title, desc = item.findtext("title"), item.findtext("description")
    pub = parsedate_to_datetime(item.findtext("pubDate")).astimezone(IST)
    if (pub.date() != now.date() or pub.hour != 20 or pub.minute != 0 or pub > now
        or item.findtext("link") != url or image is None or image.get("url") != url + "cover.png"
        or portrait is None or portrait.get("url") != url + "cover-instagram.png"
        or not title or not desc or not re.fullmatch(r"\d+ additions? and \d+ corrections? across Physical AI Hub\.", desc)):
        raise RuntimeError("RSS issue did not match expected finalized digest")
    highlights = []
    for h in item.findall("{" + HEADLINE_NS + "}headline"):
        category = h.get("category", "")
        name = " ".join((h.text or "").split())
        if not category or not name or len(name) > 500 or len(category) > 40:
            raise RuntimeError("Invalid RSS headline")
        pair = (category, name)
        if pair not in highlights:
            highlights.append(pair)
    if not highlights or len(highlights) > 6:
        raise RuntimeError("Completed issue lacks valid editorial highlights; wait for new deployment")
    return title, desc, url, highlights


def existing(token, org, channel, now, marker):
    start = datetime.combine(now.date(), datetime.min.time(), IST).isoformat()
    cursor = None
    seen = set()
    for _ in range(50):
        after = ", after: " + json.dumps(cursor) if cursor else ""
        statement = ("query { posts(first: 100" + after + ", input: { organizationId: " + json.dumps(org)
                     + ", filter: { channelIds: [" + json.dumps(channel) + "], status: [" + STATUSES
                     + "], startDate: " + json.dumps(start) + " } }) { edges { node { text status } } pageInfo { hasNextPage endCursor } } }")
        data = query(token, statement)["posts"]
        for edge in data["edges"]:
            post = edge["node"]
            if marker in (post.get("text") or ""):
                return post["status"]
        info = data["pageInfo"]
        if not info["hasNextPage"]:
            return None
        cursor = info["endCursor"]
        if not cursor or cursor in seen:
            raise RuntimeError("Buffer pagination incomplete")
        seen.add(cursor)
    raise RuntimeError("Buffer pagination limit reached; refusing duplicate risk")


def upload(token, org, image, day):
    def enc(s):
        return base64.b64encode(s.encode()).decode()
    request = urllib.request.Request(
        "https://uploads.buffer.com/uploads", data=image,
        headers={"Authorization": "Bearer " + token, "Tus-Resumable": "1.0.0",
                 "Content-Type": "application/offset+octet-stream", "Upload-Length": str(len(image)),
                 "Upload-Metadata": "filename " + enc(day + ".png") + ",organizationId " + enc(org)})
    with urllib.request.urlopen(request, timeout=60) as response:
        asset = json.load(response)
        if response.status != 201 or asset.get("status") != "ready" or asset.get("type") != "image":
            raise RuntimeError("Buffer image upload not ready")
        return asset["id"]


def caption(service, title, desc, url, highlights):
    if service == "twitter":
        # URLs count as 23 characters on X; use a conservative Unicode budget.
        # Prefer full titles, but use a visibly marked excerpt if none fits.
        intro = "🤖 " + title + "\n"
        ending = f"\nRead more: {url}\n#PhysicalAI"
        lines = []
        def fits(candidate):
            return sum(2 if ord(ch) > 127 else 1 for ch in intro + candidate + ending) - len(url) + 23 <= 260
        for category, name in highlights:
            line = f"• {category}: {name}"
            candidate = "\n".join(lines + [line])
            if fits(candidate):
                lines.append(line)
            if len(lines) == 3:
                break
        if not lines:
            category, name = highlights[0]
            words = name.split()
            while words and not fits(f"• {category}: {' '.join(words)}…"):
                words.pop()
            lines = [f"• {category}: {' '.join(words)}…"] if words else [f"• {category} highlight"]
        return intro + "\n".join(lines) + ending
    lines = "\n".join(f"• {category}: {name}" for category, name in highlights[:5])
    if service == "instagram":
        # Instagram captions do not make normal URLs clickable.
        base = f"🤖 {title}\n\nThe latest from the world of Physical AI 👇\n{lines}\n\n{desc}\n\nFull digest: {url}\n\n#PhysicalAI #Robotics #RobotLearning #EmbodiedAI"
        # Stay under Instagram's caption limit without cutting a permalink.
        while len(base) > 2100 and lines:
            lines = lines.rsplit("\n",1)[0] if "\n" in lines else ""
            base = f"🤖 {title}\n\nThe latest from the world of Physical AI 👇\n{lines}\n\n{desc}\n\nFull digest: {url}\n\n#PhysicalAI #Robotics #RobotLearning #EmbodiedAI"
        return base
    return f"🤖 {title}\n\nWhat changed in Physical AI? Here are the highlights worth exploring:\n\n{lines}\n\n{desc}\n\nRead the complete update: {url}\n\n#PhysicalAI #Robotics #EmbodiedAI"


def create(token, service, channel, asset, title, desc, url, highlights):
    inp = {"text": caption(service, title, desc, url, highlights), "channelId": channel,
           "mode": "shareNow", "schedulingType": "automatic", "aiAssisted": True,
           "assets": [{"image": {"id": asset}}]}
    if service == "instagram":
        inp["metadata"] = {"instagram": {"type": "post", "shouldShareToFeed": True}}
    result = query(token, "mutation Publish($input: CreatePostInput!) { createPost(input: $input) { ... on PostActionSuccess { post { id status } } ... on MutationError { message } } }", {"input": inp})["createPost"]
    if not result.get("post", {}).get("id"):
        raise RuntimeError(f"{service}: Buffer rejected post; inspect Buffer dashboard")
    return result["post"]["status"]


def run(token, now, check_only=False):
    org, targets = destinations(token)
    if check_only:
        for service, channel in targets.items():
            existing(token, org, channel, now, "https://physicalaihub.in/digest/connection-check/")
            print(f"{service}: destination and post-history access verified")
        print("Read-only preflight: no image uploaded or post created.")
        return
    if now.hour < 20:
        print("Before 20:00 IST; no publication.")
        return
    issue = today_issue(now, get_public(SITE + "/digest/feed.xml", 2_000_000))
    if not issue:
        print("No completed issue for today; no publication or backfill.")
        return
    title, desc, url, highlights = issue
    if title.encode() not in get_public(url, 2_000_000):
        # HTML escaping may differ; check canonical URL and the known issue title.
        raise RuntimeError("Live digest page does not match RSS title")
    remaining = []
    for service, channel in targets.items():
        status = existing(token, org, channel, now, url)
        if status:
            print(f"{service}: existing digest ({status}); no duplicate")
        else:
            remaining.append(service)
    if not remaining:
        return
    # Verify both required public images before publishing anything. Reuse
    # one landscape upload for LinkedIn and X, a separate portrait for Instagram.
    formats = {}
    for service in remaining:
        variant = "portrait" if service == "instagram" else "landscape"
        if variant in formats:
            continue
        filename, shape = ("cover-instagram.png", (1080,1350)) if variant == "portrait" else ("cover.png", (1200,630))
        image = get_public(url + filename, 2_000_000)
        if (len(image) < 24 or not image.startswith(b"\x89PNG\r\n\x1a\n")
                or image[12:16] != b"IHDR" or struct.unpack(">II", image[16:24]) != shape):
            raise RuntimeError(f"Live {variant} cover is missing or has unexpected dimensions")
        formats[variant] = image
    assets = {variant: upload(token, org, image, now.date().isoformat() + "-" + variant)
              for variant,image in formats.items()}
    for service in remaining:
        asset = assets["portrait" if service == "instagram" else "landscape"]
        status = create(token, service, targets[service], asset, title, desc, url, highlights)
        print(f"{service}: Buffer accepted digest ({status}); public delivery not independently verified")


if __name__ == "__main__":
    try:
        token = os.environ.get("BUFFER_API_KEY")
        if not token:
            raise RuntimeError("BUFFER_API_KEY missing")
        run(token, datetime.now(IST), check_only="--check" in sys.argv)
    except urllib.error.HTTPError as exc:
        sys.exit(f"HTTP {exc.code}; no blind retry")
    except RuntimeError as exc:
        sys.exit(str(exc))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ET.ParseError):
        sys.exit("Unexpected response; stopping without blind retry")
