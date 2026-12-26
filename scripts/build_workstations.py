"""Workstations page: desktop machines for Physical AI development, from data/workstations.json."""
import html
import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://physicalaihub.in/"
BANDS = ("Under $5k", "$5k–10k", "$10k–25k", "$25k–50k", "$50k+", "Price on request")
e = html.escape


def load():
    return json.loads((ROOT / "data/workstations.json").read_text())


def verify(data=None):
    data = data or load()
    errors = []
    try:
        date.fromisoformat(data["checked"])
    except (KeyError, TypeError, ValueError):
        errors.append("workstations: checked must be YYYY-MM-DD")
    tiers = {t.get("id") for t in data["tiers"]}
    ids = [x.get("id") for x in data["systems"] + data["builds"]]
    errors += [f"workstations: duplicate id {i}" for i in sorted({i for i in ids if ids.count(i) > 1})]
    for x in data["systems"] + data["builds"]:
        where = f"workstation {x.get('id', '?')}"
        if x.get("tier") not in tiers:
            errors.append(f"{where}: unknown tier")
        if x.get("price") not in BANDS:
            errors.append(f"{where}: unknown price band")
    for x in data["systems"]:
        for k in ("name", "maker", "gpu", "cpu", "memory", "storage", "os", "best_for"):
            if not x.get(k):
                errors.append(f"workstation {x.get('id', '?')}: missing {k}")
        if not x.get("links"):
            errors.append(f"workstation {x.get('id', '?')}: needs a link")
    errors += [f"workstations: links must be https: {u}" for u in urls(data) if not u.startswith("https://")]
    return errors


def urls(data):
    rows = [l["url"] for x in data["tiers"] + data["checks"] for l in x["sources"]]
    rows += [l["url"] for x in data["systems"] for l in x["links"]]
    rows += [p["url"] for b in data["builds"] for p in b["parts"] if "url" in p]
    return sorted(set(rows))


def link(url, label):
    return f'<a href="{e(url)}" target="_blank" rel="noopener noreferrer">{e(label)} ↗</a>'


def specs(rows):
    return '<dl class="catalog-specs">' + "".join(f"<div><dt>{e(k)}</dt><dd>{v}</dd></div>" for k, v in rows) + "</dl>"


def build(head, footer):
    data = load()
    names = {t["id"]: t["name"] for t in data["tiers"]}
    title = "Workstations"
    desc = "Desktop workstations for Physical AI development: robot simulation and model training, with configurations, price bands and links to official vendor pages."

    tiers = "".join(
        f'<tr><th scope="row">{e(t["name"])}</th><td>{e(t["gpu"])}</td><td>{e(t["ram"])}</td><td>{e(t["for"])}</td>'
        f'<td>{e(t["evidence"])} {" · ".join(link(s["url"], s["label"]) for s in t["sources"])}</td></tr>' for t in data["tiers"])
    cards = "".join(
        f'<article class="directory-card catalog-card" id="{e(x["id"])}" data-kind="{e(names[x["tier"]])}">'
        f'<p class="directory-meta">{e(x["maker"])} · {e(names[x["tier"]])} · {e(x["price"])}</p><h3>{e(x["name"])}</h3>'
        f'<p>{e(x["best_for"])}</p>'
        + specs([("GPU", e(x["gpu"])), ("CPU", e(x["cpu"])), ("Memory", e(x["memory"])), ("Storage", e(x["storage"])), ("OS", e(x["os"]))])
        + (f'<p>{e(x["note"])}</p>' if x.get("note") else "")
        + f'<div class="directory-actions">{"".join(link(l["url"], l["label"]) for l in x["links"])}</div></article>' for x in data["systems"])
    builds = "".join(
        f'<article class="directory-card related-resource" id="{e(b["id"])}"><p class="directory-meta">{e(names[b["tier"]])} · {e(b["price"])}</p><h3>{e(b["name"])}</h3>'
        + specs([(p["part"], link(p["url"], p["value"]) if "url" in p else e(p["value"])) for p in b["parts"]]) + "</article>" for b in data["builds"])
    checks = "".join(
        f'<article class="directory-card related-resource"><h3>{e(c["title"])}</h3><p>{e(c["text"])}</p>'
        f'<div class="directory-actions">{"".join(link(s["url"], s["label"]) for s in c["sources"])}</div></article>' for c in data["checks"])
    options = "".join(f"<option>{e(t['name'])}</option>" for t in data["tiers"] if any(x["tier"] == t["id"] for x in data["systems"]))
    checked = date.fromisoformat(data["checked"])

    body = f"""<main id="main" class="directory-page workstations-page" tabindex="-1">
      <p class="directory-breadcrumb"><a href="./">Home</a> / Technology</p>
      <h1>{title}</h1>
      <p class="directory-intro">Machines for building Physical AI: simulating robots, generating synthetic data and training models. For computers that run on the robot, see <a href="compute.html">Hardware &amp; compute</a>.</p>
      <p class="hint">Price bands are our rough estimates in USD for the class of configuration shown, not quotes. They exclude tax and import duty. Specs were last checked on {checked.day} {checked:%B %Y}; the vendor's page is authoritative. Listing is not an endorsement.</p>
      <section class="catalog-related"><h2>Which tier do I need?</h2>
      <div class="ws-scroll" tabindex="0" role="region" aria-label="Workstation tiers"><table class="ws-table"><thead><tr><th scope="col">Tier</th><th scope="col">GPU memory</th><th scope="col">System RAM</th><th scope="col">Good for</th><th scope="col">Why</th></tr></thead><tbody>{tiers}</tbody></table></div></section>
      <section class="catalog-related"><h2>Vendor systems</h2>
      <div class="directory-controls" hidden><label>Search <input id="directory-query" type="search" placeholder="Vendor, GPU or CPU"></label><label>Tier <select id="directory-kind"><option value="">All tiers</option>{options}</select></label></div>
      <p id="directory-count" role="status">{len(data["systems"])} products</p>
      <div class="directory-grid">{cards}</div>
      <p id="directory-empty" hidden>No matching systems. Clear your filters to see all entries.</p></section>
      <section class="catalog-related"><h2>Custom builds</h2><p class="hint">Our suggested parts lists, not vendor-certified or tested by us. Check motherboard, case, cooling and power compatibility before buying.</p><div class="directory-grid">{builds}</div></section>
      <section class="catalog-related"><h2>Check before you buy</h2><div class="directory-grid">{checks}</div></section>
      </main>"""
    header = head(title + " for Physical AI development · Physical AI Hub", desc, SITE + "workstations.html", "workstations").replace('href="../"', 'href="./"').replace('="../', '="')
    header = header.replace("</head>", '<script defer src="js/directory.js?v=2"></script>\n</head>')
    (ROOT / "workstations.html").write_text(header + body + footer() + "</body></html>\n")
    search = [["Workstations", x["name"], "workstations.html#" + x["id"], " ".join((x["maker"], x["gpu"], x["cpu"], x["best_for"]))] for x in data["systems"]]
    return [(SITE + "workstations.html", data["checked"])], search, len(data["systems"])
