"""Source-linked Physical AI product catalogue, distinct from Learn resources."""
import html
import json
import re
from datetime import date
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


def cards(group):
    rows = sorted(load(group), key=lambda x: (x["category"], x["maker"], x["name"]))
    filters = "".join(f'<option>{esc(c)}</option>' for c in sorted({p["category"] for p in rows}))
    output = []
    for p in rows:
        primary = "".join(link(l["url"], l["label"]) for l in p["links"] if l["label"] in ("Product", "Documentation", "Tutorial", "SDK / integration"))
        output.append(f'''<article class="directory-card catalog-card" data-kind="{esc(p["category"])}">
<p class="directory-meta">{esc(p["category"])} · {esc(p["maker"])}</p>
<h2><a href="{path_for(p)}">{esc(p["name"])}</a></h2>
<p>{esc(p["summary"])}</p>{specs(p, 3)}
<div class="directory-actions">{primary}</div>
<a class="catalog-details" href="{path_for(p)}">Specifications &amp; all resources →</a>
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
<h2>Technical specifications</h2>{specs(p)}
<h2>Product, documentation and tutorials</h2><ul class="catalog-links">{resources}</ul>
<p class="hint">Manufacturer links provide product photos, ordering information and the latest documentation. Prices and availability are not inferred.</p>
<a class="cta" href="{group}.html">Browse all {esc(title)} →</a></main>'''
            header = head(p["name"]+" · Physical AI Hub", p["summary"], SITE+path, group).replace('="../','="')
            header = header.replace('href=""','href="./"')
            (ROOT/path).write_text(header+body+footer()+"</body></html>\n")
            result.append((SITE+path,p["checked"]))
            search.append([title,p["name"],path," ".join([p["maker"],p["category"],p["summary"]]+[s["value"] for s in p["specs"]])])
    return result, search
