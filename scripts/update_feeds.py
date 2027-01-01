#!/usr/bin/env python3
"""Refresh data/jobs.json, data/news.json (last 7 days), data/news-archive.json (older news), data/arxiv.json
and data/tutorials.json from public job boards, news feeds and vendors' YouTube channel feeds.

Run daily by .github/workflows/pages.yml. Standard library only. If a source fails,
its items from the previous run are kept, so one bad source never empties the page.
"""
import collections
import concurrent.futures as cf
import functools
import html
import json
import pathlib
import re
import os
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
UA = {"User-Agent": "physical-ai-hub-feeds/1.0 (+https://github.com/runtimerobotics/physical-ai-hub)"}
JOBS_PER_COMPANY = 60
NEWS_PER_SOURCE = 40
NEWS_DAYS = 7  # the News page; anything older moves to data/news-archive.json
ARCHIVE_MAX = 3000  # shortcut: one JSON file of about 1.5 MB, split it by year if older stories must be kept
SITE_DATA = "https://physicalaihub.in/data/"
KEPT = ROOT / ".feed-cache"  # copies of the last run's files; pages.yml keeps this folder between runs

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
    ("XPENG", "greenhouse", "xpengmotors"),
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
    ("Matic", "ashby", "maticrobots"),
    ("Glacier", "ashby", "glacier"),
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
    ("Skild AI", "greenhouse", "skildai-careers"),
    ("Rhoda AI", "ashby", "rhoda-ai"),
    ("Sunday Robotics", "ashby", "sunday"),
    ("RoboForce", "greenhouse", "roboforce"),
    ("Brain Corp", "greenhouse", "braincorporation"),
    ("Mendaera", "greenhouse", "mendaerainc"),
    ("Vay", "greenhouse", "vay"),
    ("Aeva", "lever", "aeva"),
    ("Wing", "greenhouse", "wing"),
    ("Persona AI", "ashby", "persona.ai"),
    ("Mecka", "ashby", "mecka.ai"),
    ("PlusAI", "lever", "plus-2"),
    ("Matternet", "workable", "matternet"),
    ("Sunrise Robotics", "ashby", "sunrise"),
    ("Eka Robotics", "ashby", "ekarobotics"),
    ("Embo", "ashby", "embo"),
    ("Flyability", "workable", "flyability"),
    ("Multiply Labs", "lever", "multiplylabs"),
    ("Seyond", "greenhouse", "seyond"),
    ("Anduril", "greenhouse", "andurilindustries"),
    ("Contoro", "ashby", "contoro"),
    ("XDOF", "ashby", "xdof"),
    ("General Robotics", "ashby", "generalrobotics"),
    ("Promise Robotics", "lever", "promiserobotics"),
    ("BRINC", "ashby", "brinc"),
    ("Marso Robotics", "ashby", "marsorobotics"),
    ("Andromeda Surgical", "ashby", "andromedasurgical"),
    ("Noah Medical", "greenhouse", "noahmedical"),
    ("Maven Robotics", "greenhouse", "mavenrobotics"),
    ("microagi", "ashby", "microagi"),
    ("Analog", "ashby", "analog"),
    ("Shield AI", "ashby", "shield"),
    ("42dot", "ashby", "42dot"),
    ("Slip Robotics", "workable", "slip-robotics"),
    ("Westmag", "ashby", "westmag"),
    ("World Mechanics", "ashby", "worldmechanics"),
    ("Rendezvous Robotics", "greenhouse", "rendezvousrobotics"),
    ("Foundry Robotics", "ashby", "foundry-robotics"),
    ("BrightAI", "greenhouse", "brightai"),
    ("Remedy Robotics", "ashby", "remedyrobotics"),
    ("Enact Intelligence", "ashby", "enactintelligence"),
    ("Reflection Robotics", "ashby", "reflectionrobotics"),
    ("Stereolabs", "ashby", "Stereolabs"),
    ("Axelera AI", "ashby", "axelera"),
    ("Parallel Domain", "lever", "paralleldomain"),
    ("Helsing", "greenhouse", "helsing"),
    ("Neros", "greenhouse", "nerostechnologies"),
    ("Elroy Air", "lever", "elroyair"),
    ("Lumotive", "lever", "lumotive"),
    ("coprod", "ashby", "coprod"),
    ("Watney", "ashby", "watney"),
    ("Mach Industries", "greenhouse", "machindustries"),
    ("Scout AI", "ashby", "scout-ai"),
    ("Reliable Robotics", "ashby", "reliable-robotics"),
    ("ISEE", "lever", "isee"),
    ("Maxinsights", "ashby", "maxinsights"),
    ("Persim Labs", "ashby", "persimlabs"),
    ("UFORCE", "ashby", "uforce"),
    ("Saronic", "ashby", "saronic"),
    ("FORT Robotics", "greenhouse", "fortrobotics"),
    ("Mind Robotics", "ashby", "mindrobotics"),
    ("Poseidon Aerospace", "ashby", "poseidonaero"),
]
# Company icons from each company's own website, shown next to its jobs. Optional: a company
# missing here gets no icon.
LOGOS = {
    "Skild AI": "https://www.skild.ai/favicon.ico?favicon.31q1c8icfy2ph.ico",
    "Rhoda AI": "https://www.rhoda.ai/assets/images/logo/favicon.svg",
    "Sunday Robotics": "https://www.sunday.ai/apple-touch-icon.png",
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
    "XPENG": "https://a-cdn.xpeng.com/mall/public/favicon.svg",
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
    "Wayve": "https://wayve.ai/wp-content/uploads/2026/06/cropped-wayve-favicon-2026-1-180x180.png",
    "FieldAI": "https://cdn.prod.website-files.com/66f60ba0b55a2bf61129d179/69b5f837f86ed7221ee9a84c_FAI_favicon_256x256.png",
    "Dexterity": "https://dexterity.ai/apple-icon.png",
    "Robust AI": "https://images.squarespace-cdn.com/content/v1/6658c5126fe477069fe8a5ed/96bbee7b-d581-44e1-845b-b13d394ac232/favicon.ico?format=100w",
    "Zoox": "https://zoox.com/common/favicons/apple-touch-icon.png",
    "Toyota Research Institute": "https://www.tri.global/sites/default/files/favicon-32x32.png",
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
# (display name, RSS or Atom feed, only_robotics). Sites that also cover other topics are filtered by ROBOTICS
# on the headline. News only: research papers (arXiv) belong on the Papers page, not here.
FEEDS = [
    ("The Robot Report", "https://www.therobotreport.com/feed/", False),
    ("Humanoids Daily", "https://www.humanoidsdaily.com/feed.xml", False),
    ("IEEE Spectrum", "https://spectrum.ieee.org/feeds/topic/robotics.rss", False),
    ("TechCrunch", "https://techcrunch.com/category/robotics/feed/", False),
    ("NVIDIA Blog", "https://blogs.nvidia.com/blog/category/robotics/feed/", False),
    ("NVIDIA Developer", "https://developer.nvidia.com/blog/category/robotics/feed/", False),
    ("Robohub", "https://robohub.org/feed/", False),
    ("Humanoid Robotics Technology", "https://humanoidroboticstechnology.com/feed/", False),
    ("Weekly Robotics", "https://www.weeklyrobotics.com/feed.xml", False),
    ("Robotiq", "https://blog.robotiq.com/rss.xml", False),
    ("TechXplore", "https://techxplore.com/rss-feed/robotics-news/", False),
    ("MIT News", "https://news.mit.edu/topic/mitrobotics-rss.xml", False),
    ("New Atlas", "https://newatlas.com/robotics/index.rss", False),
    ("The Verge", "https://www.theverge.com/rss/robot/index.xml", False),
    ("Ars Technica", "https://arstechnica.com/tag/robotics/feed/", False),
    ("The Guardian", "https://www.theguardian.com/technology/robots/rss", False),
    ("Gizmodo", "https://gizmodo.com/tag/robots/feed", False),
    ("Digital Trends", "https://www.digitaltrends.com/tag/robotics/feed/", False),
    ("GeekWire", "https://www.geekwire.com/tag/robotics/feed/", False),
    ("Popular Science", "https://www.popsci.com/category/technology/robots/feed/", False),
    ("Hackaday", "https://hackaday.com/category/robots-hacks/feed/", False),
    ("The Decoder", "https://the-decoder.com/tag/robotics/feed/", False),
    ("TechNode", "https://technode.com/tag/robotics/feed/", False),
    ("SiliconANGLE", "https://siliconangle.com/tag/robotics/feed/", True),
    ("Robotics & Automation News", "https://roboticsandautomationnews.com/feed/", True),
    ("Pandaily", "https://pandaily.com/feed/", True),
    ("South China Morning Post", "https://www.scmp.com/rss/36/feed", True),
    ("CnEVPost", "https://cnevpost.com/feed/", True),
    ("Electrek", "https://electrek.co/guides/robots/feed/", False),
    ("The AI Insider", "https://theaiinsider.tech/feed/", True),
    ("Crunchbase News", "https://news.crunchbase.com/sections/robotics/feed/", True),
    ("Tech.eu", "https://tech.eu/category/robotics/feed/", True),
    ("Sifted", "https://sifted.eu/feed", True),
    ("TechRadar", "https://www.techradar.com/feeds/tag/robots", True),  # replaces The Next Web, whose 10-item feed rarely has a robotics story
    ("Teslarati", "https://www.teslarati.com/feed/", True),
    ("CleanTechnica", "https://cleantechnica.com/tag/robots/feed/", True),
    ("Edge AI and Vision Alliance", "https://www.edge-ai-vision.com/feed/", True),
    ("Live Science", "https://www.livescience.com/feeds/tag/robots", True),
    ("Unite.AI", "https://www.unite.ai/feed/", True),
    ("Interesting Engineering", "https://interestingengineering.com/feed", True),
    ("RoboDK", "https://robodk.com/blog/feed/", False),
]
ROBOTICS = re.compile(r"robot|humanoid|\bcobots?\b|physical ai|embodied|exoskeleton|quadruped|dexterous|self-driving|driverless|"
                      r"autonomous (vehicle|driving|truck|car|mobile)|\boptimus\b|boston dynamics|unitree", re.I)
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


def retry(f, *args):
    """f(*args), tried three times: most failures are a busy or briefly unreachable server."""
    for attempt in (1, 2):
        try:
            return f(*args)
        except Exception:
            time.sleep(5 * attempt)
    return f(*args)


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
    s = re.sub(r"\\(?:text\w+|emph)\{([^}]*)\}", r"\1", s)  # LaTeX in arXiv abstracts: \textbf{X}
    s = re.sub(r"\s*The post .* appeared first on .*$", "", s)  # WordPress feed footer
    return s if len(s) <= limit else s[:limit].rsplit(" ", 1)[0] + "…"


def unique_jobs(jobs):
    """A vacancy can be listed once per location under the same application URL."""
    distinct = {}
    for job in jobs:
        key = job["url"]
        if key not in distinct:
            distinct[key] = job.copy()
            continue
        first = distinct[key]
        locations = [v for row in (first, job) for v in (row.get("location") or "").split(" · ") if v]
        first["location"] = " · ".join(dict.fromkeys(locations))
        if job.get("remote"):
            first["remote"] = True
    return list(distinct.values())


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
        jobs = [dict(title=j["title"], location=", ".join(x for x in (j.get("city"), j.get("state") or j.get("region"), j.get("country")) if x), url=j.get("url") or j["shortlink"],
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
    jobs = [j for j in jobs if j["url"].startswith("https://")]  # the address becomes a link on the site
    jobs.sort(key=lambda j: j["posted"], reverse=True)
    jobs = unique_jobs(jobs)
    # Waymo's "PERM" rows are legal notices for visa applications, not vacancies
    jobs = [j for j in jobs if not NOT_A_JOB.search(j["title"]) and not (j["location"] or "").startswith("PERM")]
    return {"name": name, "board": BOARD_URL[kind].format(board), "open": len(jobs), "logo": LOGOS.get(name)}, jobs[:JOBS_PER_COMPANY]


# Adverts that collect names for later instead of filling a vacancy.
NOT_A_JOB = re.compile(r"job posting template|talent (pool|community)|(general|speculative|spontaneous|open) application"
                       r"|future (opening|opportunit)|(expression of|general) interest|see your role", re.I)


def landing(url):
    """The address a page ends up at after redirects."""
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=15) as r:
        return r.url


def gone(url):
    """True when the page says it does not exist, False when it opens, None when it is blocked or gives no answer."""
    try:
        end = landing(url)
    except urllib.error.HTTPError as err:
        return True if err.code in (404, 410) else None
    except Exception:
        return None
    return end.endswith("/oops") or "error=true" in end  # how Workable and Greenhouse answer for a closed job


def check_adverts(jobs, tried, dead, now, per_site=80, pause=0.3, seconds=150):
    """Open adverts to find closed ones: (jobs without them, the closed URLs). Sets each job's "tried" time.
    Job services block fast or bulk checking, so every site gets one slow queue, starting with the closed ones
    (they may be back) and the adverts not opened for longest; the large services take several runs to get through."""
    sites = collections.defaultdict(list)
    for j in jobs:
        if j["url"] in tried:
            j["tried"] = tried[j["url"]]
        sites[urllib.parse.urlparse(j["url"]).netloc].append(j)

    def visit(rows):
        answers, silent, end = {}, 0, time.time() + seconds
        for j in sorted(rows, key=lambda j: (j["url"] not in dead, j.get("tried", "")))[:per_site]:
            if silent == 3 or time.time() > end:  # blocked: leave the site alone until the next run
                break
            answers[j["url"]] = gone(j["url"])
            j["tried"] = now
            silent = silent + 1 if answers[j["url"]] is None else 0
            time.sleep(pause)
        # One company's own site that answers 404 for every advert (Wing's does, above a working form) tells us nothing.
        if len(answers) > 1 and all(answers.values()) and len({j["company"] for j in rows}) == 1:
            print(f"adverts: {rows[0]['company']}'s site answers 'not found' for all of them, so they are kept")
            return dict.fromkeys(answers, False)
        return answers

    answers = {}
    with cf.ThreadPoolExecutor(20) as ex:
        for found in ex.map(visit, sites.values()):
            answers |= found
    closed = {j["url"] for j in jobs if answers.get(j["url"]) or (answers.get(j["url"]) is None and j["url"] in dead)}
    print(f"adverts: {len(answers)} of {len(jobs)} opened, {len(closed)} closed and left out, "
          f"{sum(a is None for a in answers.values())} gave no answer and are kept")
    return [j for j in jobs if j["url"] not in closed], sorted(closed)


def open_board(name, kind, board):
    """jobs_for(), or (None, []) when the public board and its newest advert are both gone: a job service's API can keep
    answering long after a company has left. Both must be gone, as some careers pages answer 404 to scripts for live adverts."""
    info, jobs = jobs_for(name, kind, board)
    if gone(info["board"]) and (not jobs or gone(jobs[0]["url"])):
        return None, []
    return info, jobs


MEDIA = "{http://search.yahoo.com/mrss/}"


def feed_image(it):
    """The item's widest picture from media:content / media:thumbnail / an image enclosure, or ''.
    One declared under 300 px is too small for a card, so it is skipped and the article's preview picture is used."""
    best, best_width = "", 299
    for el in [*it.iter(MEDIA + "content"), *it.iter(MEDIA + "thumbnail"), *it.iter("enclosure")]:
        url = el.get("url") or ""
        video = re.match(r"https://www\.youtube(?:-nocookie)?\.com/(?:embed/|watch\?v=)([\w-]{11})", url)
        if video:  # a video player, not a picture: use the video's own preview picture
            url = f"https://i.ytimg.com/vi/{video[1]}/hqdefault.jpg"
        elif (el.get("medium") or "image") != "image" or not (el.get("type") or "image/").startswith("image/"):
            continue
        if url.startswith("https://") and (el.tag != "enclosure" or (el.get("type") or "").startswith("image/")):
            width = int(el.get("width")) if (el.get("width") or "").isdigit() else 300
            if width > best_width:
                best, best_width = url, width
    return best


def page_image(url):
    """The article's social preview picture (og:image, else twitter:image), or ''."""
    head = get(url)[:600_000].decode("utf-8", "replace")
    img = ""
    for name in (r"og:image(?::secure_url|:url)?", r"twitter:image(?::src)?"):
        m = (re.search(rf'<meta[^>]+(?:property|name)=["\']?{name}["\']?\s[^>]*?content=["\']([^"\']+)', head)
             or re.search(rf'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\']?{name}["\'\s>/]', head))
        if m:
            img = urllib.parse.urljoin(url, html.unescape(m.group(1)).strip())
            break
    # some WordPress sites point og:image at their password-protected WP Engine staging host
    img = re.sub(r"^https://[^/]+\.wpenginepowered\.com/", "https://" + url.split("/")[2] + "/", img)
    return img if img.startswith("https://") else ""


def parse_feed(source, body, only_robotics=False):
    root = ET.fromstring(re.sub(rb"&(?!#?\w+;)", b"&amp;", body))  # some feeds leave a bare "&" in a tag (Humanoids Daily: "FM&M")
    atom = "{http://www.w3.org/2005/Atom}"
    items = []
    for it in root.iter("item"):
        items.append(dict(title=text(it.findtext("title"), 200), url=(it.findtext("link") or "").strip(),
                          date=day(it.findtext("pubDate")), summary=text(it.findtext("description")), source=source))
        if feed_image(it):
            items[-1]["thumb"] = feed_image(it)
    for it in root.iter(atom + "entry"):
        link = next((x.get("href") or "" for x in it.iter(atom + "link") if x.get("rel", "alternate") == "alternate"), "") or it.findtext(atom + "id") or ""
        items.append(dict(title=text(it.findtext(atom + "title"), 200), url=link.strip().replace("http://", "https://", 1),
                          date=day(it.findtext(atom + "published") or it.findtext(atom + "updated")),
                          summary=text(it.findtext(atom + "summary") or it.findtext(atom + "content")), source=source))
    return [i for i in items if i["title"] and i["url"].startswith("https://") and (not only_robotics or ROBOTICS.search(i["title"]))][:NEWS_PER_SOURCE]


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


@functools.cache
def last_run(name):
    """The parsed copies of a data file kept from earlier runs, newest first; [] if there are none.
    In CI these are the live site's file and the one in KEPT, so the site can be rebuilt while it is down. Elsewhere, the local file."""
    copies = []
    if os.environ.get("GITHUB_ACTIONS"):
        try:
            copies.append(retry(lambda: json.loads(get(f"{SITE_DATA}{name}?t={time.time():.0f}"))))
        except (OSError, ValueError) as err:
            print(f"WARN live {name}: {err}", file=sys.stderr)
        paths = [KEPT / name]
    else:
        paths = [ROOT / "data" / name]
    for path in paths:
        try:
            copies.append(json.loads(path.read_text()))
        except (OSError, ValueError):
            pass
    return copies


def previous(name, key):
    """What the last run had in this file, else the copy committed to the repository, else []."""
    for copy in last_run(name):
        if copy.get(key):
            return copy[key]
    try:
        return json.loads((ROOT / "data" / name).read_text())[key]
    except (OSError, ValueError, KeyError):
        return []


def saved_news():
    """Every news item kept so far. It is never committed, so the copies from earlier runs are the only ones.
    Raises in CI if a file has no copy at all, which stops the deploy; publishing without it would erase the archive."""
    items = []
    for name in ("news.json", "news-archive.json"):
        copies = last_run(name)
        if not copies and os.environ.get("GITHUB_ACTIONS"):
            raise RuntimeError(f"no copy of {name} from an earlier run")
        items += [i for copy in copies for i in copy["items"]]
    return [i for i in items if i["source"] != ARXIV[0]]


def merge_news(new, saved, today):
    """(last NEWS_DAYS days, older), newest first, one item per address and per headline. A saved picture is reused."""
    by_url = {}
    for i in new + saved:
        if i.get("date"):
            kept = by_url.setdefault(i["url"], dict(i, date=min(i["date"], today)))  # a date in the future would pin a story to the top
            if i.get("thumb"):
                kept.setdefault("thumb", i["thumb"])
    seen, items = set(), []
    for i in sorted(by_url.values(), key=lambda i: i["date"], reverse=True):
        key = re.sub(r"\W+", "", i["title"].lower())
        if key not in seen:
            seen.add(key)
            items.append(i)
    since = (datetime.strptime(today, "%Y-%m-%d") - timedelta(days=NEWS_DAYS - 1)).strftime("%Y-%m-%d")
    return [i for i in items if i["date"] >= since], [i for i in items if i["date"] < since][:ARCHIVE_MAX]


def add_thumb(item):
    if not item.get("thumb"):
        try:
            item["thumb"] = page_image(item["url"])
        except Exception:
            item["thumb"] = ""


def run():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    failed = []

    jobs_path = ROOT / "data/jobs.json"
    old_jobs, old_cos = previous("jobs.json", "jobs"), {c["name"]: c for c in previous("jobs.json", "companies")}
    companies, jobs = [], []
    with cf.ThreadPoolExecutor(6) as ex:
        futures = {ex.submit(retry, open_board, *c): c[0] for c in COMPANIES}
        for fut, name in futures.items():
            try:
                co, js = fut.result()
            except Exception as err:  # keep last run's jobs for this company
                failed.append(f"{name}: {err}")
                co, js = old_cos.get(name), [j for j in old_jobs if j["company"] == name]
                if not co:
                    continue
            if not co:
                failed.append(f"{name}: job board closed, so it is left out. Remove or replace its line in COMPANIES")
                continue
            companies.append(co)
            jobs += js
    jobs.sort(key=lambda j: j["posted"], reverse=True)
    jobs, closed = check_adverts(unique_jobs(jobs), {j["url"]: j["tried"] for j in old_jobs if "tried" in j},
                                 set(previous("jobs.json", "closed")), now)
    jobs_path.write_text(json.dumps({"updated": now, "companies": companies, "jobs": jobs, "closed": closed}, ensure_ascii=False, indent=0) + "\n")

    write = lambda name, items: (ROOT / "data" / name).write_text(json.dumps({"updated": now, "items": items}, ensure_ascii=False, indent=0) + "\n")
    saved, news = saved_news(), []
    with cf.ThreadPoolExecutor(8) as ex:
        futures = {ex.submit(retry, lambda f: parse_feed(f[0], get(f[1]), f[2]), f): f[0] for f in FEEDS}
        for fut, source in futures.items():
            try:
                news += fut.result()
            except Exception as err:  # its saved stories stay
                failed.append(f"{source}: {err}")
    recent, older = merge_news(news, saved, now[:10])
    with cf.ThreadPoolExecutor(12) as ex:
        list(ex.map(add_thumb, recent + older))
    # every story shows a picture; one without is left out and tried again while it is still in its feed
    no_thumb = [i for i in recent + older if not i["thumb"]]
    recent, older = [i for i in recent if i["thumb"]], [i for i in older if i["thumb"]]
    write("news.json", recent)
    write("news-archive.json", older)

    # the Papers page lists the newest robotics papers
    try:
        papers = retry(lambda: parse_feed(ARXIV[0], get(ARXIV[1]))[:20])
    except Exception as err:  # keep the last run's list
        failed.append(f"{ARXIV[0]}: {err}")
        papers = previous("arxiv.json", "items")
    write("arxiv.json", papers)

    tut_path = ROOT / "data/tutorials.json"
    old_tut = previous("tutorials.json", "items")
    tutorials = []
    for source, cid, only in CHANNELS:
        try:
            tutorials += parse_videos(source, retry(get, f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}"), only)
        except Exception as err:
            failed.append(f"{source}: {err}")
            tutorials += [i for i in old_tut if i["source"] == source]
    tutorials.sort(key=lambda i: i["date"], reverse=True)
    tut_path.write_text(json.dumps({"updated": now, "items": tutorials}, ensure_ascii=False, indent=0) + "\n")

    print(f"{len(jobs)} jobs from {len(companies)} companies, {len(recent)} news items, {len(older)} older, "
          f"{len(no_thumb)} left out without a picture, {len(tutorials)} tutorials")
    for f in failed:
        print("WARN", f, file=sys.stderr)
    if os.environ.get("GITHUB_ACTIONS"):
        KEPT.mkdir(exist_ok=True)
        for name in ("news.json", "news-archive.json", "arxiv.json", "jobs.json", "tutorials.json"):
            shutil.copy(ROOT / "data" / name, KEPT / name)
        if failed:  # shown on the run's own page, where the log lines above are easy to miss
            lines = [" ".join(f.split()) for f in failed]
            print(f"::warning title={len(failed)} sources failed, their last copy was kept::" + "; ".join(lines)[:900])
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as out:
                out.write("### Sources that failed\n" + "".join(f"- {line}\n" for line in lines))
    # fail the job only if nearly everything broke, which means the runner has no network
    return 1 if len(failed) > (len(COMPANIES) + len(FEEDS) + len(CHANNELS)) // 2 else 0


def self_check():
    assert unique_jobs([{"url": "a", "location": city} for city in ("A", "B", "A")]) == [{"url": "a", "location": "A · B"}]
    assert day("Fri, 11 Dec 2026 22:37:08 +0000") == "2026-12-11"
    assert day("2026-01-14T10:00:00.000Z") == "2026-01-14"
    assert day(1767225600000) == "2026-01-01"
    assert day("garbage") == ""
    assert text("<p>A &amp; B</p>") == "A & B"
    assert text(r"We add \textbf{RUA} and \emph{more}") == "We add RUA and more"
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
    assert [i["title"] for i in parse_feed("S", rss.replace(b"<title>T<", b"<title>A robot hand<"), True)] == ["A robot hand"] and parse_feed("S", rss, True) == []
    item = lambda url, date, **k: {"title": url, "url": url, "date": date, "source": "S", **k}
    recent, older = merge_news([item("a", "2026-12-15"), item("b", "2026-12-09")], [item("a", "2026-12-15", thumb="p"), item("c", "2026-12-08")], "2026-12-15")
    assert [i["url"] for i in recent] == ["a", "b"] and recent[0]["thumb"] == "p" and [i["url"] for i in older] == ["c"]
    assert parse_feed("S", media)[0]["thumb"] == "https://x.org/p.jpg"
    assert parse_feed("S", media.replace(b"https://x.org/p.jpg", b"https://www.youtube.com/embed/abcdefghijk?x=1"))[0]["thumb"] == "https://i.ytimg.com/vi/abcdefghijk/hqdefault.jpg"
    assert "thumb" not in parse_feed("S", media.replace(b"<media:content", b'<media:content type="video/mp4"'))[0]
    assert merge_news([item("f", "2027-11-01")], [], "2026-12-15")[0][0]["date"] == "2026-12-15"
    assert "thumb" not in parse_feed("S", media.replace(b"<media:content", b'<media:content width="90"'))[0]
    global get, landing
    real_landing = landing
    real_get, fake = get, {
        "https://apply.workable.com/api/v1/widget/accounts/w": {"jobs": [{"title": "Robot  Engineer", "city": "Chennai", "state": "Tamil Nadu", "country": "India",
            "url": "https://apply.workable.com/j/AB12", "published_on": "2026-12-01", "department": "R&D", "telecommuting": False}]},
        "https://api.smartrecruiters.com/v1/companies/S/postings?limit=100&offset=0": {"totalFound": 1, "content": [{"id": "7", "name": "Controls Engineer",
            "releasedDate": "2026-12-02T10:00:00.000Z", "location": {"fullLocation": "Austin, TX, United States", "remote": True}, "department": {}, "function": {"label": "Engineering"}}]},
    }
    get = lambda url: json.dumps(fake[url]).encode()
    try:
        assert jobs_for("W", "workable", "w")[1] == [{"title": "Robot Engineer", "location": "Chennai, Tamil Nadu, India", "url": "https://apply.workable.com/j/AB12",
                                                      "posted": "2026-12-01", "team": "R&D", "remote": False, "company": "W"}]
        info, jobs = jobs_for("S", "smartrecruiters", "S")
        assert info["board"] == "https://careers.smartrecruiters.com/S" and jobs[0]["url"] == "https://jobs.smartrecruiters.com/S/7"
        assert jobs[0]["posted"] == "2026-12-02" and jobs[0]["team"] == "Engineering" and jobs[0]["remote"] is True
        def missing(*urls, code=404):
            def fetch(url):
                if any(u in url for u in urls):
                    raise urllib.error.HTTPError(url, code, "Not Found", None, None)
                return url
            return fetch
        landing = missing("apply.workable.com/w/", "/j/AB12")
        assert open_board("W", "workable", "w") == (None, [])
        landing = missing("/j/AB12")  # the board opens: keep it
        assert open_board("W", "workable", "w")[0]["open"] == 1
        row = lambda url, company: {"url": url, "company": company}
        rows = lambda: [row("https://a.co/1", "A"), row("https://a.co/2", "B"), row("https://own.co/1", "C"), row("https://own.co/2", "C")]
        check = lambda dead=(): check_adverts(rows(), {}, set(dead), "now", pause=0)
        landing = missing("a.co/2", "own.co")  # a closed advert goes; a company site that denies all of its adverts is ignored
        kept, closed = check()
        assert closed == ["https://a.co/2"] and len(kept) == 3 and kept[0]["tried"] == "now"
        landing = missing("a.co", code=403)  # blocked: adverts stay as they were
        assert check()[1] == [] and check(["https://a.co/2"])[1] == ["https://a.co/2"]
        landing = missing()
        assert check(["https://a.co/2"])[1] == []  # it opens again
        assert NOT_A_JOB.search("Join our Talent Pool - Cloud") and not NOT_A_JOB.search("Talent Acquisition Partner")
        get = lambda url: b'<head><meta content="https://x.org/a.jpg?w=1&amp;h=2" property="og:image"></head>'
        assert page_image("https://x.org/post") == "https://x.org/a.jpg?w=1&h=2"
        get = lambda url: b'<meta property="og:image" content="https://stage1.wpenginepowered.com/wp-content/uploads/p.jpg" />'
        assert page_image("https://www.site.com/post") == "https://www.site.com/wp-content/uploads/p.jpg"
    finally:
        get, landing = real_get, real_landing


if __name__ == "__main__":
    self_check()
    sys.exit(run())
