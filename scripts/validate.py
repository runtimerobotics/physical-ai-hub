#!/usr/bin/env python3
"""Validate data/timeline.json. Exit 1 on any error."""
import json, re, sys, pathlib
from datetime import datetime

CATS = {"publication", "software", "robot", "company", "funding", "event"}
PREC = {"year": r"\d{4}", "month": r"\d{4}-\d{2}", "day": r"\d{4}-\d{2}-\d{2}"}
ROOT = pathlib.Path(__file__).parent.parent
REQUIRED = ["id", "date", "date_precision", "title", "category", "summary", "links", "significance"]

def validate(items):
    errors, seen = [], set()
    for i, e in enumerate(items):
        where = f"entry {i} ({e.get('id', '?')})"
        for k in REQUIRED:
            if k not in e:
                errors.append(f"{where}: missing '{k}'")
        if errors and errors[-1].startswith(where):
            continue
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", e["id"]):
            errors.append(f"{where}: id must be kebab-case")
        if e["id"] in seen:
            errors.append(f"{where}: duplicate id")
        seen.add(e["id"])
        if e["date_precision"] not in PREC or not re.fullmatch(PREC[e["date_precision"]], e["date"]):
            errors.append(f"{where}: date '{e['date']}' does not match precision '{e['date_precision']}'")
        if e["category"] not in CATS:
            errors.append(f"{where}: unknown category '{e['category']}'")
        if not isinstance(e.get("details", ""), str):
            errors.append(f"{where}: details must be a string")
        if e["significance"] not in (1, 2, 3):
            errors.append(f"{where}: significance must be 1, 2 or 3")
        links = e["links"]
        if not links or not all(isinstance(l, dict) and l.get("label") and str(l.get("url", "")).startswith("https://") for l in links):
            errors.append(f"{where}: needs at least one link, each with a label and an https url")
        img = e.get("image")
        if img is not None:
            if not isinstance(img, dict) or not all(img.get(k) for k in ("src", "alt", "credit", "license", "source")):
                errors.append(f"{where}: image needs src, alt, credit, license and source")
            elif not (ROOT / img["src"]).is_file():
                errors.append(f"{where}: image file {img['src']} not found")
        f = e.get("funding")
        if e["category"] == "funding" and not isinstance(f, dict):
            errors.append(f"{where}: funding entries need a 'funding' object")
        if f is not None and (not isinstance(f, dict) or not (f.get("amount") is None or isinstance(f.get("amount"), (int, float)))):
            errors.append(f"{where}: funding.amount must be a number or null")
    return errors

ROBOT_TYPES = {"arm", "bimanual", "mobile", "mobile-manipulator", "quadruped", "humanoid", "desktop"}
PRICES = {None, "<$1k", "$1k–10k", "$10k–50k", "$50k+"}


def validate_robots(robots, ids):
    """data/robots.json: the Robots tab."""
    errors = []
    for r in robots:
        where = r.get("name", "?")
        for k in ("name", "maker", "summary", "url"):
            if not r.get(k):
                errors.append(f"robot {where}: missing {k}")
        if not str(r.get("url", "")).startswith("https://"):
            errors.append(f"robot {where}: url must be https")
        if r.get("type") not in ROBOT_TYPES:
            errors.append(f"robot {where}: type must be one of {sorted(ROBOT_TYPES)}")
        if not r.get("use") or not set(r["use"]) <= {"education", "research"}:
            errors.append(f"robot {where}: use must list education and/or research")
        if r.get("price") not in PRICES:
            errors.append(f"robot {where}: price must be null or one of the bands")
        if not str(r.get("image") or "").startswith(("https://", "assets/img/")):
            errors.append(f"robot {where}: needs an image (https or assets/img/), shown as its thumbnail")
        if r.get("timeline") and r["timeline"] not in ids:
            errors.append(f"robot {where}: timeline id {r['timeline']} not found")
    return errors


SEGMENTS = {"humanoids", "foundation", "autonomy", "warehouse", "industrial", "arms", "legged", "drones", "medical", "field", "home", "software"}


def validate_companies(companies, orgs):
    """data/companies.json: the Companies tab."""
    errors, seen = [], set()
    for c in companies:
        where = c.get("name", "?")
        for k in ("name", "country", "summary", "url"):
            if not c.get(k):
                errors.append(f"company {where}: missing {k}")
        if where in seen:
            errors.append(f"company {where}: duplicate")
        seen.add(where)
        if c.get("segment") not in SEGMENTS:
            errors.append(f"company {where}: segment must be one of {sorted(SEGMENTS)}")
        for k in ("url", "logo"):
            if c.get(k) and not c[k].startswith("https://"):
                errors.append(f"company {where}: {k} must be https")
        if c.get("timeline_org") and c["timeline_org"] not in orgs:
            errors.append(f"company {where}: timeline_org {c['timeline_org']} is not an organization on the timeline")
    return errors


MODEL_TYPES = {"vla", "policy", "vlm", "world-model", "perception", "navigation"}


def validate_models(models, ids):
    """data/models.json: the Models tab."""
    errors, seen = [], set()
    for m in models:
        where = m.get("name", "?")
        for k in ("name", "org", "summary"):
            if not m.get(k):
                errors.append(f"model {where}: missing {k}")
        if where in seen:
            errors.append(f"model {where}: duplicate")
        seen.add(where)
        if m.get("type") not in MODEL_TYPES:
            errors.append(f"model {where}: type must be one of {sorted(MODEL_TYPES)}")
        if not isinstance(m.get("year"), int) or not 1948 <= m["year"] <= 2100:
            errors.append(f"model {where}: year must be a number")
        if not (m.get("paper") or m.get("code")):
            errors.append(f"model {where}: needs a paper or code link")
        for k in ("paper", "code"):
            if m.get(k) and not m[k].startswith("https://"):
                errors.append(f"model {where}: {k} must be https")
        if m.get("timeline") and m["timeline"] not in ids:
            errors.append(f"model {where}: timeline id {m['timeline']} not found")
    return errors


def validate_papers(data, ids):
    """data/papers.json: the Papers tab."""
    errors, seen = [], set()
    topics = data.get("topics") or {}
    for p in data.get("papers", []):
        where = p.get("title", "?")[:60]
        for k in ("title", "summary", "url"):
            if not p.get(k):
                errors.append(f"paper {where}: missing {k}")
        if p.get("url") in seen:
            errors.append(f"paper {where}: duplicate url")
        seen.add(p.get("url"))
        if p.get("topic") not in topics:
            errors.append(f"paper {where}: topic must be one of {sorted(topics)}")
        if not isinstance(p.get("year"), int) or not 1900 <= p["year"] <= 2100:
            errors.append(f"paper {where}: year must be a number")
        if p.get("url") and not p["url"].startswith(("https://arxiv.org/abs/", "https://doi.org/")):
            errors.append(f"paper {where}: url must be an arXiv abs or doi.org link")
        if p.get("code") and not p["code"].startswith("https://"):
            errors.append(f"paper {where}: code must be https")
        if p.get("timeline") and p["timeline"] not in ids:
            errors.append(f"paper {where}: timeline id {p['timeline']} not found")
    return errors


LEARN_CATS = {"tutorial", "project", "docs", "framework"}


def validate_learn(data):
    """data/learn.json: tutorials, projects, documentation and frameworks on the Learn page."""
    errors, seen = [], set()
    for i in data.get("items", []):
        where = f"{i.get('category', '?')} {i.get('title', '?')}"
        for k in ("title", "by", "url", "summary"):
            if not i.get(k):
                errors.append(f"learn {where}: missing {k}")
        if i.get("category") not in LEARN_CATS:
            errors.append(f"learn {where}: category must be one of {sorted(LEARN_CATS)}")
        if i.get("topic") not in data.get("topics", {}):
            errors.append(f"learn {where}: topic must be one of {sorted(data.get('topics', {}))}")
        if i.get("level") not in (None, "beginner", "intermediate", "advanced"):
            errors.append(f"learn {where}: level must be beginner, intermediate or advanced")
        if not str(i.get("url", "")).startswith("https://"):
            errors.append(f"learn {where}: url must be https")
        if (i.get("category"), i.get("title")) in seen:
            errors.append(f"learn {where}: duplicate")
        seen.add((i.get("category"), i.get("title")))
    return errors


EVENT_TYPES = {"conference", "ros", "industry", "competition", "school"}
EVENT_REGIONS = {"india", "asia", "europe", "north-america"}


def validate_events(events):
    """data/events.json: the Events tab."""
    errors, seen = [], set()
    for v in events:
        where = v.get("name", "?")
        for k in ("name", "place", "summary"):
            if not v.get(k):
                errors.append(f"event {where}: missing {k}")
        if where in seen:
            errors.append(f"event {where}: duplicate")
        seen.add(where)
        if v.get("type") not in EVENT_TYPES:
            errors.append(f"event {where}: type must be one of {sorted(EVENT_TYPES)}")
        if v.get("region") not in EVENT_REGIONS:
            errors.append(f"event {where}: region must be one of {sorted(EVENT_REGIONS)}")
        if not str(v.get("url", "")).startswith("https://"):
            errors.append(f"event {where}: url must be https")
        logo = v.get("logo", "https://")
        if not logo.startswith("https://") and not (ROOT / logo).is_file():
            errors.append(f"event {where}: logo must be https or a file in the repo")
        for k in ("start", "end", "deadline"):
            if k == "deadline" and k not in v:
                continue
            try:
                datetime.strptime(str(v.get(k)), "%Y-%m-%d")
            except ValueError:
                errors.append(f"event {where}: {k} must be YYYY-MM-DD")
        if str(v.get("end")) < str(v.get("start")):
            errors.append(f"event {where}: ends before it starts")
        if bool(v.get("deadline")) != bool(v.get("deadline_for")):
            errors.append(f"event {where}: deadline and deadline_for go together")
    return errors


if __name__ == "__main__":
    path = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).parent.parent / "data/timeline.json")
    items = json.loads(path.read_text())
    errs = validate(items)
    robots_path = ROOT / "data/robots.json"
    if len(sys.argv) == 1 and robots_path.exists():
        errs += validate_robots(json.loads(robots_path.read_text())["robots"], {e["id"] for e in items})
    companies_path = ROOT / "data/companies.json"
    if len(sys.argv) == 1 and companies_path.exists():
        errs += validate_companies(json.loads(companies_path.read_text())["companies"], {o for e in items for o in e.get("organizations", [])})
    models_path = ROOT / "data/models.json"
    if len(sys.argv) == 1 and models_path.exists():
        errs += validate_models(json.loads(models_path.read_text())["models"], {e["id"] for e in items})
    papers_path = ROOT / "data/papers.json"
    if len(sys.argv) == 1 and papers_path.exists():
        errs += validate_papers(json.loads(papers_path.read_text()), {e["id"] for e in items})
    learn_path = ROOT / "data/learn.json"
    if len(sys.argv) == 1 and learn_path.exists():
        errs += validate_learn(json.loads(learn_path.read_text()))
    events_path = ROOT / "data/events.json"
    if len(sys.argv) == 1 and events_path.exists():
        errs += validate_events(json.loads(events_path.read_text())["events"])
    assert len(validate_events([{"name": "x", "type": "party", "start": "2027-05-02", "end": "2027-05-01", "url": "http://x", "logo": "nope.png", "deadline": "soon"}])) >= 8
    assert len(validate_learn({"topics": {"a": "A"}, "items": [{"category": "x", "title": "t", "topic": "b", "level": "pro", "url": "http://x"}] * 2})) >= 6
    assert len(validate_papers({"topics": {"a": "A"}, "papers": [{"title": "t", "topic": "b", "year": "1", "url": "http://x"}] * 2}, set())) >= 5
    assert len(validate_models([{"name": "x", "type": "llm", "year": "2024", "paper": "http://x"}], set())) >= 4
    assert len(validate_companies([{"name": "x", "segment": "y", "url": "http://x"}, {"name": "x", "timeline_org": "nobody"}], set())) >= 5
    assert validate_robots([{"name": "x", "type": "car", "use": [], "price": "cheap", "url": "http://x"}], set())
    # self-check: the validator must catch an obviously broken entry
    assert validate([{"id": "Bad Id", "date": "20", "date_precision": "day", "title": "", "category": "x", "summary": "", "links": [], "significance": 9}])
    for e in errs:
        print("ERROR:", e)
    print(f"{len(items)} entries, {len(errs)} errors")
    sys.exit(1 if errs else 0)
