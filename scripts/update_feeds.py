#!/usr/bin/env python3
"""Refresh data/jobs.json, data/news.json and data/tutorials.json from public job boards, news feeds
and vendors' YouTube channel feeds.

Run daily by .github/workflows/pages.yml. Standard library only. If a source fails,
its items from the previous run are kept, so one bad source never empties the page.
"""
import concurrent.futures as cf
import html
import json
import pathlib
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
UA = {"User-Agent": "physical-ai-hub-feeds/1.0 (+https://github.com/runtimerobotics/physical-ai-hub)"}
JOBS_PER_COMPANY = 60
NEWS_PER_SOURCE = 20

# (display name, job board system, board id). Public APIs meant for embedding job lists.
COMPANIES = [
    ("Figure AI", "greenhouse", "figureai"),
    ("Agility Robotics", "greenhouse", "agilityrobotics"),
    ("Apptronik", "greenhouse", "apptronik"),
    ("Formic", "greenhouse", "formic"),
    ("Nimble Robotics", "greenhouse", "nimblerobotics"),
    ("Path Robotics", "greenhouse", "pathrobotics"),
    ("Waymo", "greenhouse", "waymo"),
    ("Nuro", "greenhouse", "nuro"),
    ("Netradyne", "greenhouse", "netradyne"),
    ("Gather AI", "greenhouse", "gatherai"),
    ("Zipline", "greenhouse", "flyzipline"),
    ("Motional", "greenhouse", "motional"),
    ("Avride", "greenhouse", "avride"),
    ("Torc Robotics", "greenhouse", "torcrobotics"),
    ("Kodiak", "greenhouse", "kodiak"),
    ("May Mobility", "greenhouse", "maymobility"),
    ("Bot Auto", "greenhouse", "botauto"),
    ("Outrider", "greenhouse", "outrider"),
    ("Corvus Robotics", "greenhouse", "corvusrobotics"),
    ("Stack AV", "greenhouse", "stackav"),
    ("Viam", "greenhouse", "viamrobotics"),
    ("Locus Robotics", "greenhouse", "locusrobotics"),
    ("Diligent Robotics", "greenhouse", "diligentrobotics"),
    ("XPeng", "greenhouse", "xpengmotors"),
    ("Dexory", "greenhouse", "dexory"),
    ("Auterion", "greenhouse", "auterion"),
    ("NavVis", "greenhouse", "navvis"),
    ("Ocado Group", "greenhouse", "ocadogroup"),
    ("Intrinsic", "greenhouse", "intrinsicrobotics"),
    ("Physical Intelligence", "ashby", "physicalintelligence"),
    ("1X", "ashby", "1x"),
    ("Dyna Robotics", "ashby", "dyna-robotics"),
    ("Generalist AI", "ashby", "generalist"),
    ("The Bot Company", "ashby", "thebotcompany"),
    ("Bedrock Robotics", "ashby", "bedrock-robotics"),
    ("Machina Labs", "ashby", "machina-labs"),
    ("Standard Bots", "ashby", "standardbots"),
    ("Collaborative Robotics", "ashby", "cobot"),
    ("World Labs", "ashby", "worldlabs"),
    ("Wayve", "ashby", "wayve"),
    ("Skydio", "ashby", "skydio"),
    ("Gecko Robotics", "ashby", "gecko-robotics"),
    ("Serve Robotics", "ashby", "serverobotics"),
    ("Reflex Robotics", "ashby", "reflexrobotics"),
    ("Carbon Robotics", "ashby", "carbon-robotics"),
    ("Foxglove", "ashby", "foxglove"),
    ("Humanoid", "ashby", "humanoid"),
    ("Sereact", "ashby", "sereact"),
    ("RobCo", "ashby", "robco"),
    ("Oxa", "ashby", "oxa"),
    ("Monumental", "ashby", "monumental"),
    ("Rerun", "ashby", "rerun"),
    ("CynLr", "ashby", "cynlr"),
    ("Dexmate", "ashby", "dexmate"),
    ("Applied Intuition", "ashby", "applied"),
    ("Genesis AI", "ashby", "genesis"),
    ("Ouster", "ashby", "ouster"),
    ("Tutor Intelligence", "ashby", "tutor-intelligence"),
    ("Built Robotics", "ashby", "built-robotics"),
    ("FieldAI", "lever", "field-ai"),
    ("Dexterity", "lever", "dexterity"),
    ("Pickle Robot", "lever", "picklerobot"),
    ("Osaro", "lever", "osaro"),
    ("Bright Machines", "lever", "brightmachines"),
    ("Agtonomy", "lever", "agtonomy"),
    ("Boxbot", "lever", "boxbot"),
    ("Ambi Robotics", "lever", "ambirobotics"),
    ("ANYbotics", "lever", "anybotics"),
    ("Gravis Robotics", "lever", "gravisrobotics"),
    ("Robust AI", "lever", "robust-ai"),
    ("Zoox", "lever", "zoox"),
    ("Mujin", "lever", "mujininc"),
    ("Woven by Toyota", "lever", "woven-by-toyota"),
    ("WeRide", "lever", "weride"),
    ("Toyota Research Institute", "lever", "tri"),
    ("Waabi", "lever", "waabi"),
    ("Exotec", "workable", "exotec"),
    ("Rapyuta Robotics", "workable", "rapyuta-robotics"),
    ("Origin", "workable", "origin-10x"),
    ("Andromeda Robotics", "workable", "andromeda-robotics"),
    ("Agile Robots", "workable", "agile-robots"),
    ("Prime Robotics", "workable", "prime-robotics-1"),
    ("Sorting Robotics", "workable", "sorting-robotics"),
    ("Octavian Robotics", "workable", "octavian-robotics"),
    ("Rovex Technologies", "workable", "rovex-technologies-corporation"),
    ("Intuitive Surgical", "smartrecruiters", "Intuitive"),
    ("AeroVect", "smartrecruiters", "AeroVect"),
]
# Company icons from each company's own website, shown next to its jobs. Optional: a company
# missing here gets no icon.
LOGOS = {
    "Figure AI": "https://www.figure.ai/favicon.png",
    "Agility Robotics": "https://cdn.prod.website-files.com/68d6ca150ffa11fdc25d7575/699377afd9048d7c92197d1b_Favicon-1.png",
    "Apptronik": "https://cdn.prod.website-files.com/6a0dd86942776facbc2f6ba4/6a0dd86942776facbc2f6e8f_apptronik-webclip.png",
    "Formic": "https://formic.co/favicon.svg?v=2",
    "Nimble Robotics": "https://nimble.ai/assets/logos/mark-t125-black.svg",
    "Path Robotics": "https://www.path-robotics.com/icon.png",
    "Waymo": "https://waymo.com/favicon.png",
    "Nuro": "https://www.nuro.ai/_nuxt/icons/icon_512x512.bccc78.png",
    "Netradyne": "https://cdn.prod.website-files.com/691f9a539f7f4834f9f9995c/6ada443f74d60d79727ba696_Netradyne%20Logo%20Green%20Favicon.png",
    "Zipline": "https://www.zipline.com/apple-touch-icon.png",
    "Skydio": "https://www.skydio.com/assets/apple-touch-icon.png",
    "Motional": "https://motional.com/themes/custom/motional/favicon.ico",
    "Torc Robotics": "https://torc.ai/wp-content/uploads/2024/04/torc_circle_icon-2-1.png",
    "Kodiak": "https://kodiak.ai/apple-icon.png?apple-icon.3inl_-lrr-mzm.png",
    "May Mobility": "https://maymobility.com/apple-touch-icon.png?v=2",
    "Bot Auto": "https://framerusercontent.com/images/3Gt78n5aN0jCfU5s2E8wJiQg0.png",
    "Corvus Robotics": "https://www.corvus-robotics.com/favicon.ico",
    "Stack AV": "https://stackav.com/favicon.ico",
    "Viam": "https://cdn.prod.website-files.com/62fba5686b6d47fe2a1ed2a6/62fba8f4a8ca05f38a2b497f_viam-logo-webclip.png",
    "Locus Robotics": "https://locusrobotics.com/wp-content/uploads/2026/09/locus-fav-300x300.png",
    "Diligent Robotics": "https://images.squarespace-cdn.com/content/v1/606f1bb0f7e05e3329035ff8/a4e4d3b6-4adb-494d-97d2-6473c97e2114/favicon.ico?format=100w",
    "Gecko Robotics": "https://www.geckorobotics.com/apple-icon.png?apple-icon.2nfu9bh1yh8up.png",
    "Serve Robotics": "https://www.serverobotics.com/apple-touch-icon.png",
    "Foxglove": "https://foxglove.dev/apple-touch-icon.png",
    "Pickle Robot": "https://cdn.prod.website-files.com/68c45a2873ee1a15a77f7db1/6932fc9541ffa79e7627767c_pr_webcliip.jpg",
    "Osaro": "https://cdn.prod.website-files.com/68701c86565deda53fa2f1b0/689b7ee8c31527585a598c3e_OSARO%20-%20Website%20-%20Global_Webclip.png",
    "Agtonomy": "https://stylish-triumph-0a83d9e756.media.strapiapp.com/favicon_dc24c3c52a.png",
    "Boxbot": "https://images.squarespace-cdn.com/content/v1/66798256bb81fe1f3993da77/596d79dd-e267-459e-b767-8654f577f4e4/favicon.ico",
    "Mujin": "https://framerusercontent.com/images/GaWdMmVtiRxsghsJbNs6ggSBfU.png",
    "Woven by Toyota": "https://woven.toyota/common/favicons/favicon-96x96.png",
    "WeRide": "https://www.weride.ai/favicon.ico",
    "XPeng": "https://a-cdn.xpeng.com/mall/public/favicon.svg",
    "RobCo": "https://cdn.prod.website-files.com/68f2341d705f07db40d6f962/68f2341d705f07db40d6ffee_mark%20dark.png",
    "Oxa": "https://oxa.tech/images/favicons/favicon.svg",
    "Monumental": "https://www.monumental.co/favicon.svg",
    "Dexory": "https://cdn.prod.website-files.com/672df24a07935ada864724fb/67519cffc394bf4deed2f35c_Dexory_monogram_lime%20256x256.png",
    "Auterion": "https://i0.wp.com/auterion.com/wp-content/uploads/2026/09/auterion-favicon-512.png?fit=192%2C192&ssl=1",
    "NavVis": "https://www.navvis.com/hubfs/favicon-2.ico",
    "Ocado Group": "https://cdn.prod.website-files.com/667974bf1bf45146cf81ef19/6a2aa570a58ace3159987ba4_Ocado-Group-new-logo-favicon-light.png",
    "Gravis Robotics": "https://cdn.prod.website-files.com/69016a2658231cb1d2ca58c5/691a473a977f3793e042e069_webclip.png",
    "Generalist AI": "https://generalistai.com/assets/favicon/apple-touch-icon.png",
    "Bedrock Robotics": "https://bedrockrobotics.com/favicon.png",
    "Machina Labs": "https://machinalabs.ai/hubfs/Machina-Labs_Brandmark-Logo.png",
    "Standard Bots": "https://cdn.prod.website-files.com/6a79c2eee1f5842051c44586/6a7da982c54bf3baff2db784_standard-bots_icon_256w.png",
    "Collaborative Robotics": "https://www.co.bot/apple-touch-icon.png",
    "World Labs": "https://worldlabs.ai/favicon.ico",
    "Wayve": "https://wayve.ai/wp-content/uploads/2026/06/cropped-wayve-favicon-2026-1-180x180.png",
    "FieldAI": "https://cdn.prod.website-files.com/66f60ba0b55a2bf61129d179/69b5f837f86ed7221ee9a84c_FAI_favicon_256x256.png",
    "Dexterity": "https://dexterity.ai/apple-icon.png",
    "Robust AI": "https://images.squarespace-cdn.com/content/v1/6658c5126fe477069fe8a5ed/96bbee7b-d581-44e1-845b-b13d394ac232/favicon.ico?format=100w",
    "Zoox": "https://zoox.com/common/favicons/apple-touch-icon.png",
    "Toyota Research Institute": "https://www.tri.global/sites/default/files/favicon-32x32.png",
    "Exotec": "https://www.exotec.com/apple-touch-icon.png",
    "Rapyuta Robotics": "https://www.rapyuta-robotics.com/wp-content/uploads/2022/03/rr-favicon2022-150x150.png",
    "Origin": "https://cdn.prod.website-files.com/696078aa3ca6c4aceece5d00/699813e4ff3cfe0c4aba4267_origin_autonomy_logo_imresizer.jpg",
    "Andromeda Robotics": "https://cdn.prod.website-files.com/68df6f147a002d319954fff7/68df6f147a002d3199550096_Webclip.jpg",
    "Agile Robots": "https://www.agile-robots.com/_assets/b9df004e7f37d8e39e1f5da3327f12bc/Icons/Meta/AgileRobots/apple-touch-icon.1770275987.png",
    "Prime Robotics": "https://www.primerobotics.com/wp-content/uploads/2024/09/cropped-favicons-02-192x192-1.webp",
    "Sorting Robotics": "https://www.sortingrobotics.com/apple-icon.png",
    "Octavian Robotics": "https://octavianrobotics.ai/assets/favicon.svg",
    "AeroVect": "https://cdn.prod.website-files.com/6880effe7ef02352de43642a/688a6abfb4612d20b4a49e52_LogoSq-HiRes_imresizer.jpg",
}
BOARD_URL = {
    "greenhouse": "https://job-boards.greenhouse.io/{}",
    "ashby": "https://jobs.ashbyhq.com/{}",
    "lever": "https://jobs.lever.co/{}",
    "workable": "https://apply.workable.com/{}/",
    "smartrecruiters": "https://careers.smartrecruiters.com/{}",
}
FEEDS = [
    # The Robot Report answers the feed script with HTTP 403 since Dec 2026, so Humanoids Daily replaces it.
    ("Humanoids Daily", "https://www.humanoidsdaily.com/feed.xml"),
    ("IEEE Spectrum", "https://spectrum.ieee.org/feeds/topic/robotics.rss"),
    ("TechCrunch", "https://techcrunch.com/category/robotics/feed/"),
    ("NVIDIA Blog", "https://blogs.nvidia.com/blog/category/robotics/feed/"),
]
# (display name, YouTube channel id, only_physical_ai). Channels that also post non-robotics videos
# are filtered by PHYSICAL_AI so the Learn page shows only robotics tutorials.
CHANNELS = [
    ("NVIDIA Developer", "UCBHcMCGaiJhv-ESTcWGJPcw", True),
    ("NVIDIA Omniverse", "UCSKUoczbGAcMld7HjpCR8OA", True),
    ("Hugging Face", "UCHlNU7kIZhRgSbhHvFoy72w", True),
    ("Google DeepMind", "UCP7jMXSY2xbc3KCAE0MHQ-A", True),
    ("MATLAB", "UCgdHSFcXvkN6O3NXvif0-pA", True),
    ("The Construct", "UCt6Lag-vv25fTX3e11mVY1Q", True),
    ("Articulated Robotics", "UCx9vSJTSZGFrErfPtut5GNQ", False),
    ("Robocademy", "UCcq36rtM7vxkSom0lmHBsmQ", False),
]
PHYSICAL_AI = re.compile(r"robot|isaac|gr00t|groot|cosmos|jetson|\bros ?2?\b|humanoid|lerobot|manipulat|locomot|sim.?to.?real|"
                         r"embodied|physical ai|\bvla\b|grasp|slam|lidar|drone|autonomous|mujoco|newton|point cloud|navigation", re.I)
VIDEOS_PER_CHANNEL = 12
ARXIV = ("arXiv cs.RO", "https://export.arxiv.org/api/query?search_query=cat:cs.RO&sortBy=submittedDate&sortOrder=descending&max_results=20")


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read()


def day(value):
    """Any date the sources use (ISO string, RFC 822 string, epoch ms) -> 'YYYY-MM-DD', or ''."""
    if not value:
        return ""
    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value / 1000, timezone.utc).strftime("%Y-%m-%d")
        if re.match(r"\d{4}-\d\d-\d\d", value):
            return value[:10]
        return parsedate_to_datetime(value).strftime("%Y-%m-%d")
    except (ValueError, TypeError, OverflowError):
        return ""


def text(s, limit=240):
    """Strip tags and entities and shorten: we keep only a short excerpt and link to the original."""
    s = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s or "")).split())
    s = re.sub(r"\s*The post .* appeared first on .*$", "", s)  # WordPress feed footer
    return s if len(s) <= limit else s[:limit].rsplit(" ", 1)[0] + "…"


def jobs_for(name, kind, board):
    if kind == "greenhouse":
        raw = json.loads(get(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs"))["jobs"]
        jobs = [dict(title=j["title"], location=(j.get("location") or {}).get("name", ""), url=j["absolute_url"],
                     posted=day(j.get("first_published") or j.get("updated_at"))) for j in raw]
    elif kind == "ashby":
        raw = json.loads(get(f"https://api.ashbyhq.com/posting-api/job-board/{board}"))["jobs"]
        jobs = [dict(title=j["title"], location=j.get("location") or "", url=j["jobUrl"], posted=day(j.get("publishedAt")),
                     team=j.get("department") or "", remote=bool(j.get("isRemote"))) for j in raw if j.get("isListed", True)]
    elif kind == "workable":  # public embed ("widget") API: all published jobs in one response
        raw = json.loads(get(f"https://apply.workable.com/api/v1/widget/accounts/{board}"))["jobs"]
        jobs = [dict(title=j["title"], location=", ".join(x for x in (j.get("city"), j.get("country")) if x), url=j.get("url") or j["shortlink"],
                     posted=day(j.get("published_on") or j.get("created_at")), team=j.get("department") or "",
                     remote=bool(j.get("telecommuting"))) for j in raw]
    elif kind == "smartrecruiters":  # public Posting API, 100 per page
        raw, offset = [], 0
        while offset < 2000:
            page = json.loads(get(f"https://api.smartrecruiters.com/v1/companies/{board}/postings?limit=100&offset={offset}"))
            raw += page["content"]
            offset += 100
            if offset >= page["totalFound"] or not page["content"]:
                break
        jobs = [dict(title=j["name"], location=(j.get("location") or {}).get("fullLocation") or "",
                     url=f"https://jobs.smartrecruiters.com/{board}/{j['id']}", posted=day(j.get("releasedDate")),
                     team=(j.get("department") or {}).get("label") or (j.get("function") or {}).get("label") or "",
                     remote=bool((j.get("location") or {}).get("remote"))) for j in raw]
    else:
        raw = json.loads(get(f"https://api.lever.co/v0/postings/{board}?mode=json"))
        jobs = [dict(title=j["text"], location=(j.get("categories") or {}).get("location") or "", url=j["hostedUrl"],
                     posted=day(j.get("createdAt")), team=(j.get("categories") or {}).get("team") or "",
                     remote=(j.get("workplaceType") == "remote")) for j in raw]
    for j in jobs:
        j["title"] = " ".join(j["title"].split())
        j["company"] = name
    jobs.sort(key=lambda j: j["posted"], reverse=True)
    return {"name": name, "board": BOARD_URL[kind].format(board), "open": len(jobs), "logo": LOGOS.get(name)}, jobs[:JOBS_PER_COMPANY]


MEDIA = "{http://search.yahoo.com/mrss/}"


def feed_image(it):
    """The item's own picture from media:content / media:thumbnail / an image enclosure, or ''."""
    for el in [*it.iter(MEDIA + "content"), *it.iter(MEDIA + "thumbnail"), *it.iter("enclosure")]:
        url = el.get("url") or ""
        if url.startswith("https://") and (el.tag != "enclosure" or (el.get("type") or "").startswith("image/")):
            return url
    return ""


def page_image(url):
    """The article's og:image (its social preview picture), or ''."""
    head = get(url)[:300_000].decode("utf-8", "replace")
    m = (re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', head)
         or re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']', head))
    img = html.unescape(m.group(1)) if m else ""
    # some WordPress sites point og:image at their password-protected WP Engine staging host
    img = re.sub(r"^https://[^/]+\.wpenginepowered\.com/", "https://" + url.split("/")[2] + "/", img)
    return img if img.startswith("https://") else ""


def parse_feed(source, body):
    root = ET.fromstring(re.sub(rb"&(?!#?\w+;)", b"&amp;", body))  # some feeds leave a bare "&" in a tag (Humanoids Daily: "FM&M")
    atom = "{http://www.w3.org/2005/Atom}"
    items = []
    for it in root.iter("item"):
        items.append(dict(title=text(it.findtext("title"), 200), url=(it.findtext("link") or "").strip(),
                          date=day(it.findtext("pubDate")), summary=text(it.findtext("description")), source=source))
        if feed_image(it):
            items[-1]["thumb"] = feed_image(it)
    for it in root.iter(atom + "entry"):  # arXiv API is Atom
        items.append(dict(title=text(it.findtext(atom + "title"), 200), url=(it.findtext(atom + "id") or "").strip().replace("http://", "https://", 1),
                          date=day(it.findtext(atom + "published")), summary=text(it.findtext(atom + "summary")), source=source))
    return [i for i in items if i["title"] and i["url"].startswith("https://")][:NEWS_PER_SOURCE]


def parse_videos(source, body, only_physical_ai):
    """YouTube channel Atom feed -> [{title, url, date, source, thumb}]."""
    atom, yt = "{http://www.w3.org/2005/Atom}", "{http://www.youtube.com/xml/schemas/2015}"
    items = []
    for it in ET.fromstring(body).iter(atom + "entry"):
        vid = it.findtext(yt + "videoId") or ""
        title = text(re.sub(r"\s*#\w+", "", it.findtext(atom + "title") or ""), 160)  # drop hashtags
        if re.fullmatch(r"[\w-]{11}", vid) and title and (not only_physical_ai or PHYSICAL_AI.search(title)):
            items.append(dict(title=title, url=f"https://www.youtube.com/watch?v={vid}", date=day(it.findtext(atom + "published")),
                              source=source, thumb=f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg"))
    return items[:VIDEOS_PER_CHANNEL]


def previous(path, key):
    try:
        return json.loads(path.read_text())[key]
    except (OSError, ValueError, KeyError):
        return []


def run():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    failed = []

    jobs_path = ROOT / "data/jobs.json"
    old_jobs, old_cos = previous(jobs_path, "jobs"), {c["name"]: c for c in previous(jobs_path, "companies")}
    companies, jobs = [], []
    with cf.ThreadPoolExecutor(6) as ex:
        futures = {ex.submit(jobs_for, *c): c[0] for c in COMPANIES}
        for fut, name in futures.items():
            try:
                co, js = fut.result()
            except Exception as err:  # keep last run's jobs for this company
                failed.append(f"{name}: {err}")
                co, js = old_cos.get(name), [j for j in old_jobs if j["company"] == name]
                if not co:
                    continue
            companies.append(co)
            jobs += js
    jobs.sort(key=lambda j: j["posted"], reverse=True)
    jobs_path.write_text(json.dumps({"updated": now, "companies": companies, "jobs": jobs}, ensure_ascii=False, indent=0) + "\n")

    news_path = ROOT / "data/news.json"
    old_news = previous(news_path, "items")
    news = []
    for source, url in FEEDS + [ARXIV]:
        try:
            news += parse_feed(source, get(url))
        except Exception as err:
            failed.append(f"{source}: {err}")
            news += [i for i in old_news if i["source"] == source]
    seen = set()
    news = [i for i in sorted(news, key=lambda i: i["date"], reverse=True) if not (i["url"] in seen or seen.add(i["url"]))]
    known = {i["url"]: i["thumb"] for i in old_news if i.get("thumb")}  # an article page is fetched until it gives a picture
    for i in news:
        if i.get("thumb") or i["source"] == ARXIV[0]:
            continue
        try:
            thumb = known.get(i["url"]) or page_image(i["url"])
        except Exception:
            thumb = ""
        if thumb:
            i["thumb"] = thumb
    news_path.write_text(json.dumps({"updated": now, "items": news}, ensure_ascii=False, indent=0) + "\n")

    tut_path = ROOT / "data/tutorials.json"
    old_tut = previous(tut_path, "items")
    tutorials = []
    for source, cid, only in CHANNELS:
        try:
            tutorials += parse_videos(source, get(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}"), only)
        except Exception as err:
            failed.append(f"{source}: {err}")
            tutorials += [i for i in old_tut if i["source"] == source]
    tutorials.sort(key=lambda i: i["date"], reverse=True)
    tut_path.write_text(json.dumps({"updated": now, "items": tutorials}, ensure_ascii=False, indent=0) + "\n")

    print(f"{len(jobs)} jobs from {len(companies)} companies, {len(news)} news items, {len(tutorials)} tutorials")
    for f in failed:
        print("WARN", f, file=sys.stderr)
    # fail the job only if nearly everything broke, which means the runner has no network
    return 1 if len(failed) > (len(COMPANIES) + len(FEEDS) + len(CHANNELS)) // 2 else 0


def self_check():
    assert day("Fri, 11 Dec 2026 22:37:08 +0000") == "2026-12-11"
    assert day("2026-01-14T10:00:00.000Z") == "2026-01-14"
    assert day(1767225600000) == "2026-01-01"
    assert day("garbage") == ""
    assert text("<p>A &amp; B</p>") == "A & B"
    assert text("Body. The post X appeared first on The Robot Report .") == "Body."
    assert parse_feed("T", b"<rss><channel><item><title>A&B &amp; C</title><link>https://x.y/1</link></item></channel></rss>")[0]["title"] == "A&B & C"
    assert text("word " * 100, 20).endswith("…")
    rss = b"<rss><channel><item><title>T</title><link>https://x.org/a</link><pubDate>Fri, 11 Dec 2026 22:37:08 +0000</pubDate><description>&lt;b&gt;Hi&lt;/b&gt;</description></item><item><title>N</title><link>http://insecure</link></item></channel></rss>"
    yt = (b'<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015">'
          b'<entry><yt:videoId>abcdefghijk</yt:videoId><title>Isaac Lab tutorial</title><published>2026-12-01T10:00:00+00:00</published></entry>'
          b'<entry><yt:videoId>bcdefghijkl</yt:videoId><title>What is new in CUDA</title></entry></feed>')
    assert parse_videos("V", yt, True) == [{"title": "Isaac Lab tutorial", "url": "https://www.youtube.com/watch?v=abcdefghijk",
                                            "date": "2026-12-01", "source": "V", "thumb": "https://i.ytimg.com/vi/abcdefghijk/mqdefault.jpg"}]
    assert len(parse_videos("V", yt, False)) == 2
    assert parse_feed("S", rss) == [{"title": "T", "url": "https://x.org/a", "date": "2026-12-11", "summary": "Hi", "source": "S"}]
    media = b'<rss xmlns:media="http://search.yahoo.com/mrss/"><channel><item><title>T</title><link>https://x.org/b</link><media:content url="https://x.org/p.jpg"/></item></channel></rss>'
    assert parse_feed("S", media)[0]["thumb"] == "https://x.org/p.jpg"
    global get
    real_get, fake = get, {
        "https://apply.workable.com/api/v1/widget/accounts/w": {"jobs": [{"title": "Robot  Engineer", "city": "Chennai", "country": "India",
            "url": "https://apply.workable.com/j/AB12", "published_on": "2026-12-01", "department": "R&D", "telecommuting": False}]},
        "https://api.smartrecruiters.com/v1/companies/S/postings?limit=100&offset=0": {"totalFound": 1, "content": [{"id": "7", "name": "Controls Engineer",
            "releasedDate": "2026-12-02T10:00:00.000Z", "location": {"fullLocation": "Austin, TX, United States", "remote": True}, "department": {}, "function": {"label": "Engineering"}}]},
    }
    get = lambda url: json.dumps(fake[url]).encode()
    try:
        assert jobs_for("W", "workable", "w")[1] == [{"title": "Robot Engineer", "location": "Chennai, India", "url": "https://apply.workable.com/j/AB12",
                                                      "posted": "2026-12-01", "team": "R&D", "remote": False, "company": "W"}]
        info, jobs = jobs_for("S", "smartrecruiters", "S")
        assert info["board"] == "https://careers.smartrecruiters.com/S" and jobs[0]["url"] == "https://jobs.smartrecruiters.com/S/7"
        assert jobs[0]["posted"] == "2026-12-02" and jobs[0]["team"] == "Engineering" and jobs[0]["remote"] is True
        get = lambda url: b'<head><meta content="https://x.org/a.jpg?w=1&amp;h=2" property="og:image"></head>'
        assert page_image("https://x.org/post") == "https://x.org/a.jpg?w=1&h=2"
        get = lambda url: b'<meta property="og:image" content="https://stage1.wpenginepowered.com/wp-content/uploads/p.jpg" />'
        assert page_image("https://www.site.com/post") == "https://www.site.com/wp-content/uploads/p.jpg"
    finally:
        get = real_get


if __name__ == "__main__":
    self_check()
    sys.exit(run())
