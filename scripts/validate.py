#!/usr/bin/env python3
"""Validate data/timeline.json. Exit 1 on any error."""
import json, re, sys, pathlib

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

if __name__ == "__main__":
    path = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).parent.parent / "data/timeline.json")
    items = json.loads(path.read_text())
    errs = validate(items)
    # self-check: the validator must catch an obviously broken entry
    assert validate([{"id": "Bad Id", "date": "20", "date_precision": "day", "title": "", "category": "x", "summary": "", "links": [], "significance": 9}])
    for e in errs:
        print("ERROR:", e)
    print(f"{len(items)} entries, {len(errs)} errors")
    sys.exit(1 if errs else 0)
