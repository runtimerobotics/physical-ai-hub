# Contributing

All content is in [`data/timeline.json`](data/timeline.json). To add or fix a milestone, edit that file and open a pull request.

## Rules

1. **Cite a real source.** Every entry needs at least one working `https://` link. Prefer primary sources: the paper (arXiv or DOI), the official repo or docs, or the company's announcement. Then use reputable news, and Wikipedia only as a fallback.
2. **Don't guess.** If you can't confirm a date, amount or claim, leave it out or use a less precise date.
3. **Be neutral and brief.** Write one or two sentences on what it is and why it matters for Physical AI.

## Entry format

```json
{
  "id": "rt-2-2023",
  "date": "2023-07-28",
  "date_precision": "day",
  "title": "RT-2: vision-language-action models",
  "category": "publication",
  "summary": "What it is and why it matters.",
  "organizations": ["Google DeepMind"],
  "people": [],
  "tags": ["VLA", "foundation-model"],
  "links": [{ "label": "Paper (arXiv)", "url": "https://arxiv.org/abs/2307.15818" }],
  "funding": null,
  "image": null,
  "significance": 3
}
```

| Field | Rules |
|---|---|
| `id` | Unique, kebab-case, usually `<name>-<year>` |
| `date` / `date_precision` | `YYYY` + `year`, `YYYY-MM` + `month`, or `YYYY-MM-DD` + `day` |
| `category` | One of `publication`, `software`, `robot`, `company`, `funding`, `event` |
| `funding` | Required for `funding` entries: `{ "amount": 675000000, "currency": "USD", "round": "Series B", "investors": [] }`. Use `"amount": null` if the amount wasn't disclosed. Add `"completed": false` for deals that were announced but are still pending or never closed; remove it when the deal closes |
| `image` | Optional. Only use public-domain, CC0, CC BY or CC BY-SA images, normally from Wikimedia Commons. Save an ~800px-wide copy as `assets/img/<id>.webp` (WebP, quality about 80) and fill in `{ "src", "alt", "credit", "license", "license_url", "source" }`, where `source` is the Commons file page. Never use logos, press photos or images from company sites |
| `significance` | 1 = notable, 2 = important, 3 = key milestone (use sparingly) |
| `tags` | Lower-case kebab-case. Reuse existing tags where you can |

## Check before you open a PR

```bash
python3 scripts/validate.py      # schema, ids, dates, categories
python3 scripts/check_links.py   # every link resolves; arXiv/DOI titles are printed for you to compare
python3 -m http.server           # preview at http://localhost:8000
```
