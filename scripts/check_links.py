#!/usr/bin/env python3
"""Check every link in the timeline, papers, models, robots, companies, events, blogs and Learn data files.

- arXiv links: fetch the paper title from the arXiv API and print it next to the entry title.
- DOI links: fetch the title from Crossref.
- Wikipedia links: confirm the article exists through the REST API.
- Everything else: HTTP GET, expect a 2xx/3xx status.
Prints a report. Exit 1 if any link is broken, unless --warn-only.
"""
import json, os, re, sys, time, pathlib, urllib.request, urllib.parse, urllib.error
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "physical-ai-hub-linkcheck/1.0"}

def get(url, timeout=25, tries=4):
    for n in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read(None if "api" in url else 4096)
        except urllib.error.HTTPError as e:
            if e.code in (500, 502, 503, 504) and n == 0 and tries > 1:
                time.sleep(3)
                continue
            if e.code != 429 or n == tries - 1:
                raise
            time.sleep(5 * (n + 1))  # rate limited: back off and retry
        except (urllib.error.URLError, TimeoutError):  # a brief network failure: one more try
            if n or n == tries - 1:
                raise
            time.sleep(3)

def arxiv_titles(ids):
    out = {}
    for i in range(0, len(ids), 50):
        chunk = ids[i:i + 50]
        _, body = get("https://export.arxiv.org/api/query?max_results=100&id_list=" + ",".join(chunk))
        ns = {"a": "http://www.w3.org/2005/Atom"}
        for entry in ET.fromstring(body).findall("a:entry", ns):
            aid = entry.find("a:id", ns).text.rsplit("/", 1)[-1].split("v")[0]
            out[aid] = " ".join(entry.find("a:title", ns).text.split())
        time.sleep(3)  # arXiv API etiquette
    return out

def wiki_titles(urls):
    """One batched MediaWiki API query per 50 titles: {url: resolved title or None}."""
    names = {u: urllib.parse.unquote(u.split("/wiki/", 1)[1]).replace("_", " ") for u in urls}
    found = {}
    todo = sorted(set(names.values()))
    for i in range(0, len(todo), 50):
        q = urllib.parse.urlencode({"action": "query", "format": "json", "redirects": 1, "titles": "|".join(todo[i:i + 50])})
        _, body = get("https://en.wikipedia.org/w/api.php?" + q)
        data = json.loads(body)["query"]
        alias = {x["from"]: x["to"] for x in data.get("normalized", []) + data.get("redirects", [])}
        ok = {p["title"] for p in data["pages"].values() if "missing" not in p}
        for t in todo[i:i + 50]:
            r = alias.get(alias.get(t, t), alias.get(t, t))
            found[t] = r if r in ok else None
    return {u: found[n] for u, n in names.items()}

def check(url):
    try:
        return _check(url)
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"

def _check(url):
    try:
        if "doi.org/" in url:
            doi = url.split("doi.org/", 1)[1]
            _, body = get("https://api.crossref.org/works/" + urllib.parse.quote(doi, safe="/"))
            return True, "crossref: " + json.loads(body)["message"]["title"][0]
        status, _ = get(url)
        return True, f"HTTP {status}"
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 429):  # site blocks bots; can't tell, so don't count it as broken
            return True, f"HTTP {e.code} (blocked, check by hand)"
        return False, f"HTTP {e.code}"
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"

def collect_links():
    data = lambda name: json.loads((pathlib.Path(__file__).parent.parent / "data" / name).read_text())
    links = [(e["id"], e["title"], l["url"]) for e in data("timeline.json") for l in e["links"]]
    for tab, key in (("papers", "papers"), ("models", "models"), ("robots", "robots"), ("companies", "companies"), ("events", "events"), ("learn", "items")):
        links += [(tab, x.get("title") or x["name"], x[k]) for x in data(f"{tab}.json")[key] for k in ("url", "paper", "code", "licence_url", "base_terms", "deadline_source") if x.get(k)]
    links += [("blogs", post["title"], src["url"]) for post in data("blogs.json") for src in post["sources"]]
    for name in ("hardware", "sensors", "actuators"):
        links += [(name, row["name"], item["url"]) for row in data(name+".json")["products"] for item in row["links"] + row["specs"]]
    import build_workstations
    links += [("workstations", "Workstations", url) for url in build_workstations.urls(build_workstations.load())]
    return links


def main():
    warn_only = "--warn-only" in sys.argv
    links = collect_links()
    arxiv = {u: re.search(r"arxiv\.org/abs/([\w./-]+?)(?:v\d+)?$", u).group(1) for _, _, u in links if "arxiv.org/abs/" in u}
    try:
        titles = arxiv_titles(sorted(set(arxiv.values())))
    except Exception as e:  # arXiv API down or slow: report it, don't crash
        print(f"WARNING: arXiv API unavailable ({type(e).__name__}: {e}); arXiv links not checked")
        titles = None
    wiki = wiki_titles({u for _, _, u in links if "en.wikipedia.org/wiki/" in u})
    others = sorted({u for _, _, u in links if u not in arxiv and u not in wiki})
    with ThreadPoolExecutor(8) as pool:
        results = dict(zip(others, pool.map(check, others)))
    for u, t in wiki.items():
        results[u] = (t is not None, "wikipedia: " + (t or "MISSING"))
    for u, aid in arxiv.items():
        results[u] = (True, "arxiv: not checked") if titles is None else (aid in titles, "arxiv: " + titles.get(aid, "NOT FOUND"))
    bad, retry, blocked = [], [], []
    for eid, title, url in links:
        ok, info = results[url]
        message = f"{eid}: {title}: {url} ({info})"
        status = "OK  "
        if not ok:
            if info.startswith("HTTP 5") or "timed out" in info.lower() or "TimeoutError" in info:
                retry.append(message)
                status = "RETRY"
            else:
                bad.append(message)
                status = "FAIL"
        elif "blocked" in info or "not checked" in info:
            blocked.append(message)
            status = "SKIP"
        print(f"{status} {eid:45} {url}\n      entry: {title}\n      found: {info}")
    print(f"\n{len(links)} links, {len(bad)} failed, {len(retry)} need retry, {len(blocked)} blocked or unchecked")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as out:
            for label, rows in (("Failed checks", bad), ("Timeouts and server errors", retry), ("Blocked or unchecked", blocked)):
                if rows:
                    out.write(f"### {label} ({len(rows)})\n" + "".join(f"- {row}\n" for row in rows))
            if bad or retry:
                print(f"::warning title=Link checks::{len(bad)} failures and {len(retry)} retry candidates. See the run summary.")
    sys.exit(1 if (bad or retry) and not warn_only else 0)

if __name__ == "__main__":
    main()
