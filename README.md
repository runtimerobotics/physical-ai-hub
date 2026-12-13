# Physical AI Timeline

An interactive history of **Physical AI**, AI that senses and acts in the physical world. It runs from Grey Walter's robot tortoises (1948) to today's vision-language-action models and humanoids. It covers papers, software frameworks, robots, companies and funding, and every entry links to its source.

- **Timeline**: zoomable and pannable, with one lane per category, era bands and clustering
- **List**: a sortable table that becomes stacked cards on phones
- **Funding**: disclosed deal totals per year, plus a table of deals
- Search, category, tag and year filters, and a "key milestones only" toggle. The filter state is kept in the URL so views can be shared, and each entry has its own link (`#/item/<id>`)

It is a static site: plain HTML, CSS and JS with no build step. [vis-timeline](https://github.com/visjs/vis-timeline) loads from a pinned CDN version.

## Run locally

```bash
python3 -m http.server 8000
```

Then open http://localhost:8000. Opening `index.html` directly from disk won't work, because browsers block `fetch` of local files.

## Publish on GitHub Pages

1. Create a GitHub repository and push this folder to its `main` branch.
2. In the repository, open **Settings → Pages → Build and deployment → Source** and choose **GitHub Actions**.
3. Every push to `main` runs `.github/workflows/pages.yml`, which validates the data, checks links (warnings only) and deploys. The site appears at `https://<user>.github.io/<repo>/`.
4. Optional: in `index.html`, change `og:image` to the absolute URL (`https://<user>.github.io/<repo>/assets/og-image.png`) so social previews show the image.

## Project layout

```
index.html, about.html, 404.html
css/style.css
js/app.js              # data loading, filters, routing, timeline/list/funding views
data/timeline.json     # all content (CC BY 4.0)
scripts/validate.py    # schema check (run in CI)
scripts/check_links.py # link check; prints arXiv/DOI titles for comparison
assets/                # favicon, social image
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). To add a milestone, edit `data/timeline.json` and open a PR.

## License

The code is under the MIT license ([LICENSE](LICENSE)). The data is under CC BY 4.0 ([data/LICENSE](data/LICENSE)).
