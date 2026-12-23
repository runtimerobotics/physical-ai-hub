"""One-time owner-authorized replacement of the 23 Dec test drafts, never publish."""
import json
import os
import struct
from datetime import datetime

import post_buffer as b

DAY = "2026-12-23"
NEW_MARKER = b.PREVIEW_MARKER + " [V2]"


def drafts(token, org, channel, day, url):
    cursor, seen, matches = None, set(), []
    # Do not rely on the API date filter for unscheduled drafts. Verify createdAt locally.
    examined = marker_count = link_count = same_day_count = 0
    for _ in range(50):
        after = ", after: " + json.dumps(cursor) if cursor else ""
        sql = ("query { posts(first: 100" + after + ", input: { organizationId: " + json.dumps(org)
               + ", filter: { channelIds: [" + json.dumps(channel) + "], status: [" + b.STATUSES
               + "] } }) { edges { node { id text status allowedActions createdAt } } pageInfo { hasNextPage endCursor } } }")
        data = b.query(token, sql)["posts"]
        for edge in data["edges"]:
            p = edge["node"]
            text = p.get("text") or ""
            examined += 1
            marker_count += b.PREVIEW_MARKER in text
            link_count += url in text
            same_day = datetime.fromisoformat(p["createdAt"].replace("Z", "+00:00")).astimezone(b.IST).date().isoformat() == day
            same_day_count += same_day
            if same_day and url in text and text.lstrip().startswith(b.PREVIEW_MARKER):
                p = dict(p, text=text.lstrip())
                if p["status"] != "draft":
                    raise RuntimeError("Labeled test is no longer a draft; no change")
                matches.append(p)
        page = data["pageInfo"]
        if not page["hasNextPage"]:
            print(f"Draft scan: {examined} posts, {marker_count} labels, {link_count} exact issue links, {same_day_count} created today, {len(matches)} matching test drafts")
            return matches
        cursor = page["endCursor"]
        if not cursor or cursor in seen:
            raise RuntimeError("Incomplete post history")
        seen.add(cursor)
    raise RuntimeError("Post-history limit reached")


def classify(posts):
    old = [p for p in posts if (p.get("text") or "").startswith(b.PREVIEW_MARKER + "\n")]
    new = [p for p in posts if (p.get("text") or "").startswith(NEW_MARKER + "\n")]
    if len(old) > 1 or len(new) > 1 or len(old) + len(new) != len(posts) or not (old or new):
        raise RuntimeError("Unexpected test draft inventory; refusing changes")
    if old and "deletePost" not in old[0]["allowedActions"]:
        raise RuntimeError("Original draft cannot be deleted")
    return old, new


def create(token, channel, service, asset, title, desc, url, highlights):
    text = b.caption(service, title, desc, url, highlights, preview=True).replace(b.PREVIEW_MARKER, NEW_MARKER, 1)
    inp = {"text": text, "channelId": channel, "mode": "addToQueue", "schedulingType": "automatic",
           "aiAssisted": True, "saveToDraft": True, "assets": [{"image": {"id": asset}}]}
    if service == "instagram":
        inp["metadata"] = {"instagram": {"type": "post", "shouldShareToFeed": True}}
    result = b.query(token, "mutation ReplacePreview($input: CreatePostInput!) { createPost(input: $input) { ... on PostActionSuccess { post { id status } } ... on MutationError { message } } }", {"input": inp})["createPost"].get("post", {})
    if not result.get("id") or result.get("status") != "draft":
        raise RuntimeError("Replacement did not return draft status; original preserved")
    return result["id"]


def replace(token, now):
    title, desc, url, highlights = b.preview_issue(now, DAY)
    org, targets = b.destinations(token)
    # Inspect every target before changing any. Read only the correct date and marker.
    inventory = {}
    for s, c in targets.items():
        print(f"Inspecting {s} test draft inventory")
        inventory[s] = classify(drafts(token, org, c, DAY, url))
    assets = {}
    for service, (old, new) in inventory.items():
        if new:
            continue
        variant, shape = ("cover-instagram.png", (1080, 1350)) if service == "instagram" else ("cover.png", (1200, 630))
        if variant not in assets:
            img = b.get_public(url + variant, 2_000_000)
            if (len(img) < 24 or not img.startswith(b"\x89PNG\r\n\x1a\n")
                or img[12:16] != b"IHDR" or struct.unpack(">II", img[16:24]) != shape):
                raise RuntimeError("Missing or invalid redesigned image")
            assets[variant] = b.upload(token, org, img, DAY + "-redesigned-" + variant)
    for service, channel in targets.items():
        old, new = classify(drafts(token, org, channel, DAY, url))
        if not new:
            variant = "cover-instagram.png" if service == "instagram" else "cover.png"
            created = create(token, channel, service, assets[variant], title, desc, url, highlights)
        else:
            created = new[0]["id"]
        # Confirm replacement is present as a draft before deleting the original.
        old, new = classify(drafts(token, org, channel, DAY, url))
        if not new or new[0]["id"] != created:
            raise RuntimeError("Replacement not confirmed; original preserved")
        if old:
            original = old[0]["id"]
            result = b.query(token, "mutation RemoveOld($input: DeletePostInput!) { deletePost(input: $input) { ... on DeletePostSuccess { id } ... on MutationError { message } } }", {"input": {"id": original}})["deletePost"]
            if result.get("id") != original:
                raise RuntimeError("Original deletion not confirmed")
        old, new = classify(drafts(token, org, channel, DAY, url))
        if old or not new or new[0]["id"] != created:
            raise RuntimeError("Final draft verification failed")
        print(f"{service}: redesigned draft verified; original absent; not published")


if __name__ == "__main__":
    try:
        replace(os.environ["BUFFER_API_KEY"], datetime.now(b.IST))
    except (RuntimeError, KeyError, OSError, ValueError, TypeError) as exc:
        # Never emit IDs, API responses, or credentials.
        raise SystemExit(str(exc) if isinstance(exc, RuntimeError) else "Unexpected replacement response; stopping without blind retry")
