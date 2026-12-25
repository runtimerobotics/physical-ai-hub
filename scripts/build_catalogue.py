"""Source-linked Physical AI product catalogue, distinct from Learn resources."""
import html
import json
import re
from datetime import date, datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://physicalaihub.in/"
GROUPS = {
    "compute": ("hardware", "Hardware & compute"),
    "sensors": ("sensors", "Sensors"),
    "actuators": ("actuators", "Actuators"),
}
esc = html.escape


def load(group):
    return json.loads((ROOT / "data" / (GROUPS[group][0] + ".json")).read_text())["products"]


def path_for(product):
    return "hardware-" + product["id"] + ".html"


def verify():
    errors, ids = [], set()
    for group, (file, _) in GROUPS.items():
        try:
            rows = load(group)
        except (OSError, KeyError, ValueError) as exc:
            errors.append(f"{file}: {exc}")
            continue
        if not isinstance(rows, list):
            errors.append(f"{file}: products must be a list")
            continue
        for row in rows:
            if not isinstance(row, dict):
                errors.append(f"{file}: invalid product")
                continue
            loc = f"{file}: {row.get('id', '?')}"
            for k in ("id", "name", "maker", "category", "summary", "checked"):
                if not isinstance(row.get(k), str) or not row[k].strip():
                    errors.append(f"{loc}: missing {k}")
            ident = row.get("id", "")
            if not isinstance(ident, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", ident) or ident in ids:
                errors.append(f"{loc}: invalid or duplicate id")
            else:
                ids.add(ident)
            try:
                assert date.fromisoformat(row["checked"]).isoformat() == row["checked"]
            except (ValueError, KeyError, TypeError, AssertionError):
                errors.append(f"{loc}: invalid checked date")
            for key in ("specs", "links"):
                value = row.get(key)
                if not isinstance(value, list) or not value:
                    errors.append(f"{loc}: missing {key}")
                    continue
                if any(not isinstance(x, dict) or not isinstance(x.get("label"), str) or not x["label"].strip() for x in value):
                    errors.append(f"{loc}: malformed {key}")
                    continue
                for x in value:
                    u = x.get("url", "")
                    if not isinstance(u, str) or not u.startswith("https://") or not urlparse(u).hostname:
                        errors.append(f"{loc}: invalid source URL")
                    if key == "specs" and (not isinstance(x.get("value"), str) or not x["value"].strip()):
                        errors.append(f"{loc}: missing spec value")
                if key == "links" and not {"Product", "Documentation", "Tutorial"} <= {x.get("label") for x in value}:
                    errors.append(f"{loc}: product, docs and tutorial required")
    return errors


def link(url, label):
    return f'<a href="{esc(url, quote=True)}" target="_blank" rel="noopener noreferrer">{esc(label)} ↗</a>'


def specs(row, limit=None):
    return '<dl class="catalog-specs">' + "".join(
        f'<div><dt>{esc(s["label"])}</dt><dd>{esc(s["value"])} <a class="catalog-source" href="{esc(s["url"], quote=True)}" target="_blank" rel="noopener noreferrer" aria-label="Source for {esc(s["label"])}">↗</a></dd></div>'
        for s in row["specs"][:limit]
    ) + "</dl>"



# Row-major positions in original AI-generated illustration sheets. Stable IDs,
# not sort order, choose the illustration. Future products can reuse a clearly labelled category illustration.
ART = {
    "compute": (3, ("jetson-orin-nano-super", "jetson-agx-orin", "raspberry-pi-5", "raspberry-pi-ai-hat-plus",
        "raspberry-pi-ai-hat-plus-2", "raspberry-pi-pico-2", "esp32-s3-devkitc-1", "pixhawk-6x",
        "jetson-agx-thor", "radxa-rock-5b")),
    "sensors": (4, ("realsense-d455", "orbbec-gemini-2", "zed-x", "oak-d-pro",
        "livox-mid-360", "ouster-os1", "hokuyo-ust-10lx", "gelsight-mini",
        "adafruit-bno085", "raspberry-pi-camera-module-3", "raspberry-pi-global-shutter", "pololu-vl53l1x",
        "slamtec-rplidar-a2m7", "robotiq-ft-300-s")),
    "actuators": (3, ("dynamixel-xm430-w350", "dynamixel-xl330-m288", "dynamixel-xl430-w250", "odrive-s1",
        "odrive-pro", "pololu-maestro", "pololu-tic-t825", "adafruit-pca9685",
        "cubemars-ak80-9-v3", "unitree-a1-motor")),
}


CATEGORY_ART = {
    "compute": {"Edge AI computer":10, "Single-board computer":2, "AI accelerator":3,
                "Microcontroller board":11, "Flight controller":7},
    "sensors": {"RGB-D camera":0, "Stereo camera":2, "3D LiDAR":5, "2D LiDAR":12,
                "Tactile sensor":7, "IMU":8, "RGB camera":9, "Time-of-flight range sensor":11,
                "Force/torque sensor":13, "Radar":14, "Thermal camera":15},
    "actuators": {"Smart servo":0, "Motor drive":3, "Servo controller":5,
                  "Stepper motor controller":6, "Integrated joint actuator":8,
                  "BLDC motor":10, "Stepper motor":11},
}


# Manufacturer photos used in place of generated art, by product ID, credited to the product's maker.
PHOTOS = frozenset((
    "amd-kria-ai-robotics-developer-platform", "amd-kria-kr260", "arduino-uno-q", "arduino-ventuno-q",
    "beagley-ai", "d-robotics-rdk-x5", "qualcomm-iq-8275-evk", "qualcomm-iq-9075-evk", "qualcomm-rb3-gen-2",
    "radxa-dragon-q6a", "renesas-rzv2h-rdk", "sima-modalix-devkit", "teensy-4-1", "thundercomm-rubik-pi-3",
    "zed-box-2-orin-nx"))
# No clean photo available, and the category art would show a different board.
NO_ART = frozenset(("nxp-frdm-imx95",))


def illustration(group, product):
    if product["id"] in NO_ART:
        return ""
    if product["id"] in PHOTOS:
        return (f'<figure class="catalog-art"><img class="catalog-art-image" src="assets/catalogue/photos/{product["id"]}.webp" '
                f'alt="{esc(product["name"], quote=True)}" width="600" height="600" loading="lazy">'
                f'<figcaption>Product photo: {esc(product["maker"])}</figcaption></figure>')
    rows, ids = ART[group]
    exact = product["id"] in ids
    category = product.get("category", "")
    index = ids.index(product["id"]) if exact else CATEGORY_ART[group].get(category)
    if index is None:
        return ""
    row, col = divmod(index, 4)
    subject = product["name"] if exact else category
    caption = "AI-generated illustration · not an official product photo" if exact else "AI-generated category illustration · not this exact product"
    style = (f"background-image:url('assets/catalogue/{group}.webp');"
             f"background-size:400% {100*rows}%;background-position:{100*col/3:.5f}% {100*row/(rows-1):.5f}%")
    return (f'<figure class="catalog-art"><div class="catalog-art-image" style="{style}" role="img" '
            f'aria-label="AI-generated conceptual illustration of {esc(subject)}"></div>'
            f'<figcaption>{caption}</figcaption></figure>')


def checked_label(product, today=None):
    today = today or datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
    checked = date.fromisoformat(product["checked"])
    stale = (today-checked).days > 90
    return (f'<p class="directory-meta">Sources checked <time datetime="{checked}">{checked}</time>'
            + (' · <strong>Recheck recommended</strong>' if stale else '') + '</p>')


def cards(group):
    rows = sorted(load(group), key=lambda x: (x["category"], x["maker"], x["name"]))
    filters = "".join(f'<option>{esc(c)}</option>' for c in sorted({p["category"] for p in rows}))
    output = []
    for p in rows:
        primary = "".join(link(l["url"], l["label"]) for l in p["links"] if l["label"] in ("Product", "Documentation", "Tutorial", "SDK / integration"))
        output.append(f'''<article class="directory-card catalog-card" data-kind="{esc(p["category"])}">
{illustration(group, p)}
<p class="directory-meta">{esc(p["category"])} · {esc(p["maker"])}</p>
<h2><a href="{path_for(p)}">{esc(p["name"])}</a></h2>
<p>{esc(p["summary"])}</p>{specs(p, 3)}
{checked_label(p)}
<div class="directory-actions">{primary}</div>
<p class="catalog-details"><a href="{path_for(p)}">Specifications &amp; all resources →</a> · <a href="compare-{group}.html?item={p["id"]}">Compare</a></p>
</article>''')
    body = f'''<div class="directory-controls" hidden><label>Search products <input id="directory-query" type="search" placeholder="Name, brand, specification"></label><label>Category <select id="directory-kind"><option value="">All categories</option>{filters}</select></label></div>
<p id="directory-count" role="status">{len(rows)} products</p><div class="directory-grid">{"".join(output)}</div><p id="directory-empty" hidden>No matching products.</p>'''
    return body, len(rows)


def build_details(head, footer):
    result, search = [], []
    for group, (_, title) in GROUPS.items():
        for p in load(group):
            path = path_for(p)
            resources = "".join(f'<li>{link(l["url"], l["label"])}</li>' for l in p["links"])
            body = f'''<main id="main" class="directory-page catalog-detail" tabindex="-1">
<p class="directory-breadcrumb"><a href="./">Home</a> / <a href="{group}.html">{esc(title)}</a></p>
<p class="directory-meta">{esc(p["maker"])} · {esc(p["category"])}</p><h1>{esc(p["name"])}</h1><p class="directory-intro">{esc(p["summary"])}</p>
<p class="hint">Sources checked <time datetime="{p["checked"]}">{p["checked"]}</time>. Specifications vary by configuration; verify with the manufacturer before purchase or integration.</p>
{illustration(group, p)}
<h2>Technical specifications</h2>{specs(p)}
<h2>Product, documentation and tutorials</h2><ul class="catalog-links">{resources}</ul>
<p class="hint">Illustrations are conceptual, not exact depictions or wiring diagrams. Use the manufacturer links for official product photos, ordering information and technical documentation. Prices and availability are not inferred.</p>
<p class="stack-actions"><a class="cta" href="compare-{group}.html?item={p["id"]}">Compare this product →</a> <a href="stack-builder.html?{group}={p["id"]}">Add to stack →</a></p>
<a href="{group}.html">Browse all {esc(title)} →</a></main>'''
            header = head(p["name"]+" · Physical AI Hub", p["summary"], SITE+path, group).replace('="../','="')
            header = header.replace('href=""','href="./"')
            (ROOT/path).write_text(header+body+footer()+"</body></html>\n")
            result.append((SITE+path,p["checked"]))
            search.append([title,p["name"],path," ".join([p["maker"],p["category"],p["summary"]]+[s["value"] for s in p["specs"]])])
    return result, search
