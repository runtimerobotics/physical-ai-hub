"""Generate cross-cutting research/technology directories from existing sourced records.
No copies of editorial data are maintained: daily additions flow through these views.
"""
import html
import json
import re
import build_catalogue
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://physicalaihub.in/"
SPECS = [
    ("datasets", "Datasets", "Robot-learning datasets and data collection", "Explore dataset papers, data collection tools and official resources. Check the source for access terms and download instructions."),
    ("benchmarks", "Benchmarks", "Robot evaluation and benchmarks", "Find benchmark papers and evaluation environments. Results from different protocols are not directly comparable."),
    ("simulation", "Simulation", "Robotics simulation and physics engines", "Discover simulators, physics engines, training environments and sim-to-real resources."),
    ("frameworks", "Software frameworks", "Robotics software frameworks", "Explore robotics middleware, inference tools, robot-learning frameworks and development libraries."),
    ("compute", "Hardware & compute", "Robotics compute and controllers", "Browse edge AI computers, accelerators, microcontrollers and robot controllers, with specifications and official integration guides."),
    ("sensors", "Sensors", "Robotics sensors and perception hardware", "Browse perception and sensing hardware, with technical specifications, SDKs and setup guides."),
    ("actuators", "Actuators", "Robot actuation and control hardware", "Browse smart servos, robot actuators and motor drives, with manufacturer specifications and programming guides."),
    ("labs", "Research labs", "Physical AI research labs and institutions", "Explore research organizations represented in the Hub and university courses that link to their research communities."),
]
LABELS = {"papers": "Research paper", "learn": "Learning resource", "companies": "Organization"}


def load():
    return {name: json.loads((ROOT / "data" / (name + ".json")).read_text())[key]
            for name, key in (("papers","papers"), ("learn","items"), ("companies","companies"))}


def matches(directory, kind, row):
    name = row.get("title", row.get("name", ""))
    t = name.casefold()
    topic = row.get("topic")
    if directory == "datasets":
        if kind == "papers":
            return topic == "datasets" or bool(re.search(r"\bdataset\b|\bdatasets\b", t))
        return kind == "learn" and (name in {"Open X-Embodiment", "AgiBot World and GO-1", "LeRobotDataset v3 format", "GELLO", "Universal Manipulation Interface (UMI)", "MCAP", "BEHAVIOR-1K"} or "dataset" in t)
    if directory == "benchmarks":
        return (kind == "papers" and bool(re.search(r"benchmark|\brlbench\b|\blibero\b", t))) or (kind == "learn" and (bool(re.search(r"bench|evaluation", t)) or name in {"ManiSkill", "BEHAVIOR-1K", "RoboCasa", "RoboTwin 2.0", "SimplerEnv", "RoboVerse", "Habitat-Lab"}))
    if directory == "simulation":
        return (kind == "learn" and topic == "simulation") or (kind == "papers" and topic == "simulation")
    if directory == "frameworks":
        return kind == "learn" and row.get("category") == "framework"
    if directory == "compute":
        return kind == "learn" and bool(re.search(r"jetson|raspberry pi|\bcontroller\b|\bunitree_sdk2\b|\bros2_control\b|pixhawk", t))
    if directory == "sensors":
        return kind in ("learn","papers") and bool(re.search(r"sensor|lidar|realsense|tactile|\bdigit\b|\banyskin\b|\bsparsh\b|\bzed x\b|\boak4-d\b|depth_image_proc|pointcloud_to_laserscan", t))
    if directory == "actuators":
        return kind in ("learn","papers") and bool(re.search(r"actuat|dynamixel|odrive|motor modeling|motor control|ros2_control", t))
    if directory == "labs":
        return (kind == "companies" and name in {"Google DeepMind", "Toyota Research Institute", "NAVER LABS"}) or (kind == "learn" and row.get("category") == "tutorial" and bool(re.search(r"\b(?:MIT|Stanford|Berkeley|CMU|ETH Zurich)\b", name)))
    return False


def build(head, footer):
    data = load()
    counts, urls = {}, []
    e = html.escape
    hub_links = "".join(f'<a href="{key}.html">{e(label)}</a>' for key,label,_,_ in SPECS)
    hub_links = hub_links.replace('<a href="sensors.html">', '<a href="workstations.html">Workstations</a><a href="sensors.html">')
    for key,label,title,desc in SPECS:
        rows = []
        seen = set()
        for kind, records in data.items():
            for row in records:
                href = row.get("url")
                if not href or not href.startswith("https://") or href in seen or not matches(key,kind,row):
                    continue
                seen.add(href)
                name = row.get("title") or row["name"]
                meta = row.get("by") or row.get("authors") or row.get("country") or ""
                kind_label = LABELS[kind]
                if kind == "learn":
                    kind_label = {"framework":"Framework", "docs":"Documentation", "tutorial":"Course / tutorial", "project":"Project"}.get(row.get("category"),kind_label)
                elif kind == "papers" and row.get("year"):
                    meta += f" · {row['year']}"
                links = [f'<a href="{e(href)}" target="_blank" rel="noopener noreferrer">{"Read paper" if kind=="papers" else "Official resource"} ↗</a>']
                code = row.get("code")
                if isinstance(code,str) and code.startswith("https://") and code != href:
                    links.append(f'<a href="{e(code)}" target="_blank" rel="noopener noreferrer">Code / project ↗</a>')
                if row.get("licence"):
                    meta += " · " + str(row["licence"])
                rows.append((kind_label, name, meta, row.get("summary") or "", links))
        rows.sort(key=lambda r:(r[0],r[1].casefold()))
        counts[key] = len(rows)
        filters = "".join(f'<option>{e(kind)}</option>' for kind in sorted({r[0] for r in rows}))
        cards = "".join(f'<article class="directory-card" data-kind="{e(kind)}"><p class="directory-meta">{e(kind)}{" · "+e(meta) if meta else ""}</p><h2>{e(name)}</h2><p>{e(summary)}</p><div class="directory-actions">{"".join(links)}</div></article>' for kind,name,meta,summary,links in rows)
        body = f'''<main id="main" class="directory-page" tabindex="-1">
          <p class="directory-breadcrumb"><a href="./">Home</a> / Explore</p>
          <h1>{e(title)}</h1><p class="directory-intro">{e(desc)}</p>
          <nav aria-label="Related directories" class="directory-tabs">{hub_links}</nav>
          <div class="directory-controls" hidden><label>Search <input id="directory-query" type="search" placeholder="Title, author or topic"></label><label>Resource type <select id="directory-kind"><option value="">All types</option>{filters}</select></label></div>
          <p id="directory-count" role="status">{len(rows)} resources · Curated from the Hub’s existing sources</p>
          <div class="directory-grid">{cards}</div>
          <p id="directory-empty" hidden>No matching resources. Clear your filters to see all entries.</p>
          <p class="hint">These pages share records with <a href="papers/">Papers</a>, <a href="learn.html">Learn</a> and <a href="companies/">Companies</a>. No additional entries are counted for these views.</p>
          </main>'''
        if key in build_catalogue.GROUPS:
            catalogue, count = build_catalogue.cards(key)
            counts[key] = count
            # Existing source-backed resources remain visible independently of product filters.
            resource_cards = cards.replace('class="directory-card"', 'class="directory-card related-resource"')
            body = f'''<main id="main" class="directory-page" tabindex="-1">
              <p class="directory-breadcrumb"><a href="./">Home</a> / Technology</p>
              <h1>{e(title)}</h1><p class="directory-intro">{e(desc)}</p>
              <nav aria-label="Related directories" class="directory-tabs">{hub_links}</nav>
              <p class="stack-actions"><a class="cta" href="compare-{key}.html">Compare products →</a> <a href="stack-builder.html">Build a robot stack →</a></p>
              {catalogue}
              <section class="catalog-related"><h2>Related research and learning resources</h2><p class="hint">{len(rows)} existing Hub resources for further learning.</p><div class="directory-grid">{resource_cards}</div></section>
              </main>'''
        path = key + ".html"
        header = head(title+" · Physical AI Hub", desc, SITE+path, key).replace('href="../"', 'href="./"').replace('="../','="')
        header = header.replace("</head>", '<script defer src="js/directory.js?v=2"></script>\n</head>')
        (ROOT / path).write_text(header + body + footer() + "</body></html>\n")
        urls.append((SITE+path,None))
    return urls,counts
