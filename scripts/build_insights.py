"""Build source-backed comparison, profile, funding and landscape views."""
import html
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

from update_feeds import ROBOTICS

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://physicalaihub.in/"
IST = timezone(timedelta(hours=5, minutes=30))
NAV = [
    ("compare-models", "Compare models"), ("compare-robots", "Compare robots"),
    ("compare-compute", "Compare compute"), ("compare-sensors", "Compare sensors"),
    ("compare-actuators", "Compare actuators"), ("stack-builder", "Robot Stack Builder"),
    ("funding-analytics", "Funding analytics"), ("landscape", "Physical AI landscape"),
]
e = html.escape


def load(name):
    return json.loads((ROOT / "data" / (name + ".json")).read_text())


def profile_path(name):
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not slug:
        raise ValueError(f"Missing company slug: {name}")
    return "company-" + slug + ".html"


def label(text):
    return e(str(text))


def link(url, title):
    if not url or not str(url).startswith("https://"):
        return label(title)
    return f'<a href="{e(url)}" rel="noopener noreferrer">{label(title)} ↗</a>'


def internal(path, title):
    return f'<a href="{e(path)}">{label(title)}</a>'


def norm(name):
    return str(name or "").strip().casefold()


def aliases(company):
    return {norm(company["name"]), norm(company.get("timeline_org"))} - {""}


# Roles any company has; Home shows the ones that are about robots.
OFFICE_ROLE = re.compile(r"recruit|talent|payroll|legal|counsel|paralegal|account|ledger|financ|tax\b|human resources|\bhr\b|people|office|assistant|sales|marketing|procurement|buyer", re.I)


def home_jobs(jobs):
    """The three newest dated jobs that are not office roles, one per company."""
    newest = {}
    for j in sorted(jobs, key=lambda j: j.get("posted") or "", reverse=True):
        if j.get("posted") and not OFFICE_ROLE.search(j["title"]):
            newest.setdefault(j["company"], j)
    return list(newest.values())[:3]


def exact_org(name, company):
    # No substring or guessed parent/subsidiary matches.
    return norm(name) in aliases(company)


def usd_amount(f):
    if f.get("completed") is False:
        return 0
    if f.get("currency") == "USD":
        return f.get("amount") or 0
    if f.get("usd_source"):
        return f.get("usd_equivalent") or 0
    return 0


def usd_display(amount):
    return f"${amount:,.0f}"


def deal_amount(f):
    if f.get("display_amount"):
        return f["display_amount"]
    if f.get("amount") is None:
        return "Undisclosed"
    return f"{f.get('currency') or 'Currency not recorded'} {f['amount']:,.0f}"


def table(headings, rows, attributes=""):
    return '<div class="insight-scroll" tabindex="0" role="region" aria-label="'+label(" and ".join(headings[:2]))+' table"><table class="insight-table" '+attributes+'><thead><tr>'+''.join(f'<th scope="col">{label(h)}</th>' for h in headings)+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{v}</td>' for v in row)+'</tr>' for row in rows)+'</tbody></table></div>'


def metric(value, text):
    return f'<div class="insight-metric"><strong>{label(value)}</strong><span>{label(text)}</span></div>'


def card(title, meta, summary, links):
    return f'<article class="directory-card"><p class="directory-meta">{label(meta)}</p><h3>{label(title)}</h3><p>{label(summary)}</p><div class="directory-actions">{" · ".join(filter(None,links))}</div></article>'


def make_page(head, footer, path, title, desc, body, current, script=False):
    header = head(title+" · Physical AI Hub", desc, SITE+path, current).replace('href="../"', 'href="./"').replace('="../','="')
    if script:
        header = header.replace("</head>", '<script defer src="js/insights.js?v=1"></script>\n</head>')
    (ROOT / path).write_text(header + f'<main id="main" tabindex="-1" class="directory-page insight-page"><p class="directory-breadcrumb"><a href="./">Home</a> / {label(title)}</p><h1>{label(title)}</h1><p class="directory-intro">{label(desc)}</p>{body}</main>' + footer() + "</body></html>\n")
    return (SITE+path, None)


def compare_page(head, footer, kind):
    robots = kind == "robots"
    title = "Compare robots" if robots else "Compare AI models"
    desc = ("Compare robot price bands, software compatibility and applications from the Hub’s manufacturer-linked catalogue."
            if robots else "Compare model type, parameters, access terms and capabilities. Code and weight licences can differ.")
    body = f'''<div id="comparison" data-kind="{kind}" class="insight-box">
      <p class="hint">Choose up to four {kind}. Share a selection by copying the page URL. Unknown characteristics are not inferred.</p>
      <p id="comparison-status" role="status">Loading catalogue…</p>
      <div id="comparison-controls" class="insight-selectors" hidden></div>
      <div id="comparison-output"></div>
      <noscript><p>Enable JavaScript to build a comparison, or <a href="{kind}/">browse the complete catalogue</a>.</p></noscript>
      <p><a href="./#/{kind}">Browse the interactive {kind} catalogue →</a></p>
      </div>'''
    return make_page(head, footer, f"compare-{kind}.html", title, desc, body, f"compare-{kind}", True)


def engineering_pages(head, footer):
    result = []
    for kind, file, title in (("compute", "hardware", "Compare compute"),
                               ("sensors", "sensors", "Compare sensors"),
                               ("actuators", "actuators", "Compare actuators")):
        body = f"""<div id="component-compare" data-file="{file}" class="insight-box">
        <p class="hint">Choose up to four products. Specifications retain original units and test conditions; missing fields are not estimates. Compare like categories and verify requirements in official documentation.</p>
        <p id="component-status" role="status">Loading catalogue…</p>
        <div id="component-controls" class="insight-selectors" hidden></div><div id="component-output"></div>
        <noscript><p><a href="{kind}.html">Browse the complete product catalogue</a>.</p></noscript>
        <p><a href="{kind}.html">Browse products and documentation →</a></p></div>"""
        result.append(make_page(head, footer, "compare-"+kind+".html", title,
                      "Compare source-backed product specifications, manufacturer links, SDKs and documentation side by side.", body, "compare-"+kind))
    body = """<div class="insight-box" id="stack-builder">
    <p class="hint">Create a planning bill of materials, not an electrical or mechanical design. Parts are not certified compatible; review manufacturer documentation before purchase or connection.</p>
    <p id="stack-status" role="status">Loading catalogues…</p>
    <div id="stack-controls" hidden>
      <div class="stack-options"><label>Platform<select id="stack-platform"><option value="Mobile robot">Mobile robot / AMR</option><option>Manipulator</option><option>Humanoid</option><option>Quadruped</option><option>Custom platform</option></select></label>
      <label>Quote currency<select id="stack-currency"><option>USD</option><option>INR</option><option>EUR</option><option>GBP</option><option>AED</option><option>JPY</option><option>CNY</option></select></label></div>
      <h2>Choose parts</h2><div id="stack-pickers" class="stack-picker-grid"></div>
      <div class="stack-actions"><button class="ghost" type="button" id="stack-export">Export parts list (CSV)</button><button class="ghost" type="button" id="stack-reset">Clear selections</button></div>
    </div>
    <section class="insight-section"><h2>System plan</h2><div class="stack-flow" id="stack-flow"></div></section>
    <section class="insight-section"><h2>Bill of materials</h2><p class="hint">Enter supplier quotes for a planning total in one currency. Catalogue prices stay in their source currency; no conversion, tax, shipping or stock estimate is inferred.</p><div id="stack-bom"></div><p id="stack-total" role="status"></p></section>
    <section class="insight-section"><h2>Engineering verification checklist</h2><div id="stack-checklist"></div></section>
    </div>"""
    result.append(make_page(head, footer, "stack-builder.html", "Robot Stack Builder",
                  "Plan compute, perception, motion and software using the Hub's source-linked catalogues.", body, "stack-builder"))
    # Both engineering views use one small, deferred, dependency-free script.
    for url, _ in result:
        path = ROOT / url.removeprefix(SITE)
        path.write_text(path.read_text().replace("</head>", '<script defer src="js/engineering.js"></script>\n</head>'))
    return result


def profile_pages(head, footer, companies, robots, models, papers, timeline, jobs, segments):
    urls = []
    paths = [profile_path(c["name"]) for c in companies]
    if len(set(paths)) != len(paths):
        raise ValueError("Company profile slug collision")
    for old in ROOT.glob("company-*.html"):
        if old.name not in paths:
            old.unlink()
    for c, path in zip(companies, paths):
        related_models = [m for m in models if exact_org(m["org"], c)]
        related_robots = [r for r in robots if exact_org(r["maker"], c)]
        related_timeline = sorted((t for t in timeline if any(exact_org(org,c) for org in t["organizations"])),key=lambda t:t["date"],reverse=True)
        publications = {m["paper"] for m in related_models if m.get("paper")}
        related_papers = [p for p in papers if p["url"] in publications]
        boards = [j for j in jobs["companies"] if exact_org(j["name"], c)]
        role_names = {norm(b["name"]) for b in boards}
        roles = sorted((j for j in jobs["jobs"] if norm(j["company"]) in role_names), key=lambda j:j.get("posted") or "",reverse=True)
        body = f'<p class="directory-meta">{label(segments.get(c["segment"],c["segment"]))} · {label(c["country"])}</p><p><a class="cta" href="{e(c["url"])}">Official website ↗</a> <a href="landscape.html">Explore landscape</a></p>'
        body += '<div class="insight-metrics">'+metric(len(related_robots),"Linked robots")+metric(len(related_models),"Linked models")+metric(len(related_timeline),"Linked milestones")+'</div>'
        body += '<p class="hint">Connections use exact organization names and the existing explicit timeline alias. Coverage is partial; a missing connection does not imply the company has no products or research.</p>'
        def section(title, content):
            return f'<section class="insight-section"><h2>{title}</h2>{content or "<p class=hint>No linked records in the Hub yet.</p>"}</section>'
        body += section("Robots", '<div class="directory-grid">'+''.join(card(r["name"],r.get("price") or "Price not recorded",r["summary"],[link(r["url"],"Official robot page"),internal("compare-robots.html?item="+quote(r["name"]),"Compare")]) for r in related_robots)+'</div>' if related_robots else "")
        body += section("Models", '<div class="directory-grid">'+''.join(card(m["name"],m.get("access") or "Access not verified",m["summary"],[link(m.get("paper"),"Publication") if m.get("paper") else "",link(m.get("code"),"Code / weights") if m.get("code") else "",internal("compare-models.html?item="+quote(m["name"]),"Compare")]) for m in related_models)+'</div>' if related_models else "")
        body += section("Research papers", '<ul class="insight-list">'+''.join(f'<li>{link(p["url"],p["title"])} <small>{p["year"]}</small></li>' for p in related_papers)+'</ul>' if related_papers else "")
        body += section("Milestones and funding", '<ul class="insight-list">'+''.join(f'<li><small>{label(t["date"])} · {label(t["category"])}{(" · "+label(deal_amount(t["funding"]))) if t.get("funding") else ""}</small>{internal("e/"+t["id"]+".html",t["title"])}<p>{label(t["summary"])}</p></li>' for t in related_timeline)+'</ul>' if related_timeline else "")
        body += section("Recruitment", ''.join(f'<p>{link(b["board"],b["name"]+" job board")} · {b.get("open",0)} roles reported in last refresh</p>' for b in boards)+('<ul class="insight-list">'+''.join(f'<li>{link(j["url"],j["title"])} <small>{label(j["location"])}</small></li>' for j in roles[:8])+'</ul>' if roles else ""))
        urls.append(make_page(head,footer,path,c["name"],c["summary"],body,"companies"))
    return urls


def landscape_page(head, footer, companies, segments):
    countries = Counter(country for c in companies for country in set(c["country"].split(" / ")))
    by_segment = defaultdict(list)
    for c in companies:
        by_segment[c["segment"]].append(c)
    opts = lambda values: "".join(f'<option value="{e(k)}">{label(v)}</option>' for k,v in values)
    controls = f'''<div class="directory-controls" id="landscape-controls" hidden>
      <label>Search companies <input type="search" id="landscape-query" placeholder="Name, country or technology"></label>
      <label>Country <select id="landscape-country"><option value="">All countries</option>{opts((k,k) for k in sorted(countries))}</select></label>
      <label>Sector <select id="landscape-sector"><option value="">All sectors</option>{opts((k,segments.get(k,k)) for k in sorted(by_segment))}</select></label></div>'''
    body = '<div class="insight-metrics">'+metric(len(companies),"Company profiles")+metric(len(by_segment),"Sectors")+metric(len(countries),"Country labels")+'</div>'+controls+f'<p id="landscape-count" role="status">{len(companies)} companies</p>'
    body += '<div class="landscape-grid">'
    for sector, rows in sorted(by_segment.items(), key=lambda kv:(-len(kv[1]),kv[0])):
        body += f'<section class="landscape-group" data-sector="{e(sector)}"><h2>{label(segments.get(sector,sector))} <small>{len(rows)}</small></h2><div class="landscape-companies">'
        for c in sorted(rows,key=lambda x:x["name"].casefold()):
            body += f'<a class="landscape-company" data-countries="{e(c["country"])}" data-search="{e(c["name"]+" "+c["country"]+" "+c["summary"])}" href="{profile_path(c["name"])}"><strong>{label(c["name"])}</strong><small>{label(c["country"])}</small></a>'
        body += '</div></section>'
    body += '</div><p id="landscape-empty" hidden>No companies match. Try changing your search or filters.</p><p class="hint">The landscape reflects the Hub’s curated coverage, not all active businesses worldwide. A company with multiple listed countries is one company.</p>'
    return make_page(head,footer,"landscape.html","Physical AI landscape","Explore company profiles by sector and country, with links to related technology and research.",body,"landscape",True)


def deal_country(row, companies):
    """Only attribute a country when all listed organizations match one catalogued country."""
    found = []
    for org in row["organizations"]:
        matches = [c for c in companies if exact_org(org,c)]
        if len(matches)!=1 or " / " in matches[0]["country"]:
            return "Unattributed"
        found.append(matches[0]["country"])
    return found[0] if found and len(set(found)) == 1 else "Unattributed"


def funding_page(head,footer,timeline,companies):
    deals = sorted((x for x in timeline if x["category"]=="funding" and x.get("funding")),key=lambda x:x["date"],reverse=True)
    years = defaultdict(list)
    rounds = defaultdict(list)
    countries = Counter()
    tags = Counter()
    orgs = Counter()
    for row in deals:
        f=row["funding"]
        years[row["date"][:4]].append(row)
        rounds[f.get("round") or "Unknown"].append(row)
        countries[deal_country(row,companies)]+=1
        tags.update(set(row.get("tags",[])))
        orgs.update(set(row["organizations"]))
    def total(rows):return sum(usd_amount(r["funding"]) for r in rows)
    excluded=sum(r["funding"].get("completed") is False for r in deals)
    known=sum(usd_amount(r["funding"]) > 0 for r in deals)
    cards = f'<div class="insight-metrics" id="funding-metrics">{metric(len(deals),"Reported deals")}{metric(usd_display(total(deals)),"Reported USD amounts")}{metric(known,"Deals with included USD")}{metric(excluded,"Explicitly non-completed")}</div>'
    method = '<p class="hint">Counts include reported funding, acquisitions, commitments and other deal types, not only venture funding. USD totals exclude explicitly non-completed deals and foreign-currency amounts without a sourced USD equivalent. Inclusion does not establish closing; the source records may report announcements or commitments. Coverage is curated, not a market-wide total.</p>'
    max_amt=max((total(r) for r in years.values()),default=0) or 1
    bars = '<section class="insight-section"><h2>Reported USD amounts by year</h2><div class="insight-bars">'+''.join(f'<div><strong>{y}</strong><span class="insight-bar"><i style="width:{100*total(rows)/max_amt:.2f}%"></i></span><b>{label(usd_display(total(rows)))}</b><small>{len(rows)} deals</small></div>' for y,rows in sorted(years.items(),reverse=True))+'</div></section>'
    groups='<div class="insight-two"><section class="insight-section"><h2>Deal type</h2>'+table(["Type","Deals","Reported USD"],[[label(k),str(len(v)),label(usd_display(total(v)))] for k,v in sorted(rounds.items(),key=lambda x:-len(x[1]))])+'</section><section class="insight-section"><h2>Country association</h2><p class="hint">Attributed only when every named organization matches the same single catalogued country. Not a recipient-country ranking.</p>'+table(["Country","Deals"],[[label(k),str(n)] for k,n in countries.most_common()])+'</section></div>'
    groups+='<div class="insight-two"><section class="insight-section"><h2>Technology and topic tags</h2><p class="hint">One deal may have several tags.</p>'+table(["Tag","Deals"],[[label(k),str(n)] for k,n in tags.most_common(20)])+'</section><section class="insight-section"><h2>Organizations mentioned</h2><p class="hint">Includes acquirers, recipients and other listed organizations, not a recipient ranking.</p>'+table(["Organization","Deals"],[[label(k),str(n)] for k,n in orgs.most_common(20)])+'</section></div>'
    opts=lambda v:''.join(f'<option>{label(x)}</option>' for x in v)
    currencies=sorted({r["funding"].get("currency") or "Unspecified" for r in deals})
    controls=f'<div class="directory-controls" id="deal-controls" hidden><label>Search deals<input type="search" id="deal-query" placeholder="Company, tag or round"></label><label>Year<select id="deal-year"><option value="">All years</option>{opts(sorted(years,reverse=True))}</select></label><label>Currency<select id="deal-currency"><option value="">All currencies</option>{opts(currencies)}</select></label><label>Deal type<select id="deal-round"><option value="">All types</option>{opts(sorted(rounds))}</select></label></div>'
    rows=[]
    for r in deals:
        f=r["funding"];currency=f.get("currency") or "Unspecified";rnd=f.get("round") or "Unknown"
        attrs=f'data-year="{r["date"][:4]}" data-currency="{e(currency)}" data-round="{e(rnd)}" data-search="{e(" ".join(r.get("tags",[])+r["organizations"]))}"'
        status="Non-completed" if f.get("completed") is False else "Not marked non-completed"
        usd=usd_display(usd_amount(f)) if usd_amount(f) else "Not included"
        cells=[label(r["date"]),internal("e/"+r["id"]+".html",r["title"]),label(rnd),label(deal_amount(f)),label(usd),label(status)]
        rows.append(f'<tr {attrs}>'+''.join(f'<td>{v}</td>' for v in cells)+'</tr>')
    list_table='<div class="insight-scroll" role="region" aria-label="Funding deals" tabindex="0"><table class="insight-table" id="deal-table"><thead><tr>'+''.join(f'<th scope="col">{x}</th>' for x in ["Date","Deal and sources","Type","Reported amount","Included USD","Status"])+'</tr></thead><tbody>'+''.join(rows)+'</tbody></table></div>'
    body=cards+method+bars+f'<section class="insight-section"><h2>Explore reported deals</h2>{controls}<p id="deal-count" role="status">{len(deals)} deals</p>{list_table}<p id="deal-empty" hidden>No matching deals.</p></section>'+groups
    return make_page(head,footer,"funding-analytics.html","Funding analytics","Explore reported Physical AI deals by year, original currency, round and technology. Each deal links back to its evidence.",body,"funding-analytics",True)


def build(head,footer,timeline,segments):
    robots=load("robots")["robots"]
    models=load("models")["models"]
    companies=load("companies")["companies"]
    papers=load("papers")["papers"]
    jobs=load("jobs")
    urls=[compare_page(head,footer,k) for k in ("robots","models")]
    urls.extend(engineering_pages(head,footer))
    urls.append(landscape_page(head,footer,companies,segments))
    urls.append(funding_page(head,footer,timeline,companies))
    urls.extend(profile_pages(head,footer,companies,robots,models,papers,timeline,jobs,segments))
    return urls


# Scenes on assets/home-scenes.webp as "column row", with the timeline tags each one suits.
SCENES=[("1 2",{"drones","aerial","defense","field","agriculture","robotaxi","self-driving","autonomous-driving","autonomous-vehicles","autonomy"}),
        ("1 1",{"logistics","warehouse","autonomous-mobile-robots","navigation"}),
        ("0 1",{"humanoid","humanoids","dexterous-hands","tactile"}),
        ("1 0",{"quadruped","legged","locomotion","inspection"}),
        ("0 0",{"industrial","manufacturing"}),
        ("0 2",{"manipulation","robot-learning","foundation-model","vla","simulation","perception"})]
# Photos from the robots' own openly licensed repositories; other robots need a licensed timeline photo to be featured.
REPO_PHOTOS={"SO-101":"TheRobotStudio, Apache-2.0","LeKiwi":"SIGRobotics-UIUC, Apache-2.0"}


def photo_credit(image):
    return image["credit"]+", "+image["license"]


def top_stories(timeline):
    """Three most significant milestones from the newest few days, from different categories where possible."""
    dated=sorted((x for x in timeline if x["date_precision"]=="day"),key=lambda x:x["date"],reverse=True)
    if not dated:
        return []
    since=(datetime.fromisoformat(dated[0]["date"])-timedelta(days=3)).date().isoformat()
    pool=[x for x in dated if x["date"]>=since]
    if len(pool)<3:
        pool=dated[:3]
    pool.sort(key=lambda x:-x["significance"])  # stable, so newest first within a level
    first,rest,seen=[],[],set()
    for x in pool:
        (rest if x["category"] in seen else first).append(x)
        seen.add(x["category"])
    rows,free=[],list(SCENES)
    for x in (first+rest)[:3]:
        story=dict(title=x["title"],url="e/"+x["id"]+".html",meta=x["category"].capitalize()+" · "+x["date"],text=x["summary"])
        if x.get("image"):
            story.update(image=x["image"]["src"],credit=photo_credit(x["image"]))
        else:
            scene=next((s for s in free if s[1]&set(x["tags"])),free[-1])
            free.remove(scene)
            story["scene"]=scene[0]
        rows.append(story)
    return rows


def news_stories(news,day):
    """Three robotics headlines from the last three days of the news feeds, one per source and event; [] if there are fewer."""
    since=(day-timedelta(days=2)).isoformat()
    rows,sources,seen,free=[],set(),[],list(SCENES)
    for x in sorted(news,key=lambda x:x.get("date") or "",reverse=True):  # stable, so feed order holds within a day
        words=set(re.findall(r"[a-z0-9-]{4,}",x["title"].lower()))
        if (not since<=(x.get("date") or "")<=day.isoformat() or x["source"] in sources or not ROBOTICS.search(x["title"])
                or any(len(words&other)>=3 for other in seen)):  # the same event told by another outlet
            continue
        scene=next((s for s in free if s[1]&words),free[-1])
        free.remove(scene)
        sources.add(x["source"])
        seen.append(words)
        rows.append(dict(title=x["title"],url=x["url"],meta="News · "+x["date"]+" · "+x["source"],text=x.get("summary") or "",scene=scene[0]))
        if len(rows)==3:
            return rows
    return []


def robot_spotlight(robots,timeline,day):
    """A different robot each day, only ones whose photo licence allows reuse."""
    photos={x["id"]:x["image"] for x in timeline if x.get("image")}
    ready=[]
    for r in sorted(robots,key=lambda x:x["name"].casefold()):
        if r["name"] in REPO_PHOTOS:
            ready.append((r,r["image"],REPO_PHOTOS[r["name"]]))
        elif r.get("timeline") in photos:
            photo=photos[r["timeline"]]
            ready.append((r,photo["src"],photo_credit(photo)))
    if not ready:
        return []
    r,image,credit=ready[day.toordinal()%len(ready)]
    return [dict(title=r["name"],url="compare-robots.html?item="+quote(r["name"]),meta=r["maker"]+" · "+(r.get("price") or "Price not recorded"),text=r["summary"],image=image,credit=credit)]


def home_content(recent):
    """Only titles/links from current data; feature labels never imply a release date."""
    today=datetime.now(IST).date()
    robots=load("robots")["robots"]
    models=load("models")["models"]
    papers=load("papers")["papers"]
    companies=load("companies")["companies"]
    job_feed=load("jobs")
    jobs=job_feed["jobs"]
    events=load("events")["events"]
    news=load("news")["items"]
    blogs=load("blogs")
    timeline=load("timeline")
    learn=load("learn")["items"]
    counts=dict(robots=len(robots),models=len(models),papers=len(papers),companies=len(companies),jobs=sum(c.get("open",0) for c in job_feed["companies"]),events=sum(x["end"]>=today.isoformat() for x in events),learn=len(learn),funding=sum(x["category"]=="funding" for x in timeline))
    row=lambda title,url,meta:dict(title=title,url=url,meta=meta)
    stories=news_stories(news,today) or top_stories(timeline)  # milestones when the feeds have nothing fresh
    shown={x["url"] for x in stories}
    news_rows=[row(x["title"],x["url"],(x.get("date") or "Undated")+" · "+x["source"]) for x in sorted(news,key=lambda x:x.get("date") or "",reverse=True) if x["url"] not in shown][:3]
    latest_models=[row(x["title"],"compare-models.html?item="+quote(x["title"]),x["added"][:10]+" · Added to Hub") for x in sorted(recent,key=lambda x:x["added"],reverse=True) if x["category"]=="AI model"][:3]
    funding=[row(x["title"],"e/"+x["id"]+".html",x["date"]+" · "+deal_amount(x["funding"])) for x in sorted(timeline,key=lambda x:x["date"],reverse=True) if x["category"]=="funding" and x.get("funding")][:3]
    recent_papers=[row(x["title"],x["link"],x["added"][:10]+" · Added to Hub") for x in sorted(recent,key=lambda x:x["added"],reverse=True) if x["category"]=="Paper"][:3]
    upcoming=[row(x["name"],x["url"],x["start"]+" · "+x["place"]) for x in sorted(events,key=lambda x:x["start"]) if x["end"]>=today.isoformat()][:3]
    job_rows=[row(x["title"],x["url"],x["company"]+" · "+x["location"]+" · "+x["posted"]) for x in home_jobs(jobs)]
    blog_rows=[row(x["title"],"blog-"+x["slug"]+".html",x["date"]+" · "+x["category"]) for x in sorted(blogs,key=lambda x:x["date"],reverse=True)[:1]]
    return counts,dict(news=news_rows,models=latest_models,papers=recent_papers,funding=funding,events=upcoming,jobs=job_rows,blog=blog_rows,today=stories,robot=robot_spotlight(robots,timeline,today))
