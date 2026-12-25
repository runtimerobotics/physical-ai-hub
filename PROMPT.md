# Prompt: Build the "Physical AI Timeline" website

You are building an interactive, static website that tells the history of **Physical AI**: AI that senses, reasons about and acts in the physical world through robots and other embodied systems. It is hosted on **GitHub Pages**. Every entry links to a primary source.

## 1. Scope and content

**Time span:** from the roots of the field to the present (December 2026).
- Start with the early foundations: Grey Walter's tortoises (1948–49), Turing's 1950 paper, Unimate (1961), Shakey (1966–72), the Stanford Arm, WABOT-1 (1973).
- Continue through behaviour-based robotics (Brooks, 1986), probabilistic robotics and SLAM, the DARPA Grand and Urban Challenges, ROS (2007), deep RL for manipulation, sim-to-real, and robot foundation models and VLAs (RT-1, RT-2, Open X-Embodiment, π0, GR00T, Gemini Robotics and others).
- End with the humanoid and Physical AI wave of 2023–2026.

**Categories:** each entry has exactly one.
| Category | Examples |
|---|---|
| `publication` | Landmark papers and books (Brooks 1986, Thrun *Probabilistic Robotics*, DQN, RT-2, Diffusion Policy) |
| `software` | Frameworks, simulators and datasets (ROS, ROS 2, Gazebo, MuJoCo, Isaac Sim/Lab, PyBullet, Open X-Embodiment, LeRobot) |
| `robot` | Notable robots and platforms (Unimate, ASIMO, PR2, Atlas, Spot, Optimus, Figure 01/02, Unitree G1/H1, Digit) |
| `company` | Founding or major events of robotics and Physical AI companies (Boston Dynamics, iRobot, Kiva, Physical Intelligence, Figure, 1X, Agility, Skild AI) |
| `funding` | Funding rounds, acquisitions and government programs (Amazon buys Kiva 2012, Google buys Boston Dynamics 2013, Figure's Series B, DARPA programs) |
| `event` | Competitions and turning points (DARPA Grand Challenge 2004/2005, DARPA Robotics Challenge 2015, NVIDIA's "Physical AI" keynotes) |

**Volume:** aim for 150–250 entries, weighted toward 2010–2026 but with every decade represented.

## 2. Data accuracy rules (most important)

- **Never invent a URL, date, figure or funding amount.** Every entry needs at least one real source link: the paper (arXiv, DOI or publisher), the official repo or docs, the company's press release, or a reputable news outlet. Use Wikipedia only as a fallback.
- Check each link before you add it. If you cannot verify an item, leave it out. Do not guess.
- Funding entries record the amount, currency, round, lead investors (if known) and the source.
- Use the most precise date you can confirm (`YYYY`, `YYYY-MM` or `YYYY-MM-DD`) and record that precision in the data.

## 3. Data format

Keep all content in one file, `data/timeline.json`, separate from the code, so that people can add entries through a pull request without touching JS. Schema:

```json
{
  "id": "rt-2-2023",
  "date": "2023-07-28",
  "date_precision": "day",
  "title": "RT-2: Vision-Language-Action Models",
  "category": "publication",
  "summary": "One or two sentences on what it is and why it matters.",
  "organizations": ["Google DeepMind"],
  "people": [],
  "tags": ["VLA", "foundation-model", "manipulation"],
  "links": [
    { "label": "Paper (arXiv)", "url": "https://arxiv.org/abs/2307.15818" },
    { "label": "Project page", "url": "https://robotics-transformer2.github.io/" }
  ],
  "funding": null,
  "image": null,
  "significance": 3
}
```
- `funding` (funding entries only): `{ "amount": 675000000, "currency": "USD", "round": "Series B", "investors": ["..."] }`
- `significance` is 1–3. Use it to size markers and to filter to "key milestones only".
- Add a small `scripts/validate.js` (or Python) that checks the schema, unique ids, ISO dates, the allowed categories, and that every entry has at least one link. Run it in CI.

## 4. Website features

1. **Interactive timeline view**
   - A horizontal zoomable and pannable timeline (mouse wheel, drag, pinch on touch) with a vertical list layout on mobile.
   - Coloured era bands as a background layer, for example "Foundations (1948–1979)", "Industrial & Behaviour-based (1980–1999)", "Probabilistic & Field Robotics (2000–2011)", "Deep Learning (2012–2021)" and "Foundation Models & Humanoids (2022–present)".
   - Markers coloured and shaped by category and sized by significance. Overlapping items cluster.
2. **Detail panel:** clicking an entry opens a side panel (or a modal on mobile) with its date, category, summary, organizations, people, tags, funding info and all source links (opening in a new tab with `rel="noopener"`).
3. **Filters and search**
   - Category toggles, tag filter, year-range slider and a "key milestones only" toggle.
   - Full-text search over title, summary, organizations and tags.
   - The filter and search state lives in the URL hash so a view can be shared. Each entry also has a deep link (`#/item/rt-2-2023`).
4. **Alternative views:** a "List" view (a sortable table) and a small "Funding" chart showing total disclosed robotics funding per year, built from the `funding` entries.
5. **Stats strip:** entry counts per category and the year range shown.
6. **About page:** methodology, a definition of Physical AI, how to contribute (edit `data/timeline.json` and open a PR), and a corrections link to GitHub Issues.

## 5. Tech constraints

- **Static only. No backend and no build step required.** Plain HTML, CSS and vanilla JS (ES modules). If you need a timeline library, use one well-maintained library loaded from a pinned CDN version (for example `vis-timeline`) or vendored into `/vendor`. Do not use frameworks or bundlers unless they clearly pay off.
- Use relative paths everywhere so the site works under `https://<user>.github.io/<repo>/`.
- A light theme by default, with a header button that switches to dark, a responsive layout and a fast first load (lazy-load images).
- **Accessibility:** keyboard navigation through entries, visible focus, ARIA labels, colour plus a shape or icon for each category (never colour alone), and WCAG AA contrast.
- Add SEO and social meta tags (Open Graph image) and a `404.html`.

## 6. Repository layout

```
/index.html
/about.html
/404.html
/css/style.css
/js/app.js            # load data, render, filters, routing
/data/timeline.json
/assets/              # icons, og-image, optional entry images (only images with a clear license)
/scripts/validate.js
/.github/workflows/pages.yml   # validate data + link check (lychee) + deploy to GitHub Pages
/README.md            # what it is, local preview (`python3 -m http.server`), how to contribute
/CONTRIBUTING.md
/LICENSE              # MIT for code, CC BY 4.0 for data
```

## 7. Deployment

- A GitHub Actions workflow runs on every push to `main`: it runs the data validator and a link checker (link checks warn but do not fail the build, because some sites block bots), then deploys with `actions/deploy-pages`.
- The README covers enabling Pages (Settings → Pages → Source: GitHub Actions).

## 8. Deliverables and order of work

1. Draft the data in `data/timeline.json` with verified links and run the validator.
2. Build the site and check it locally with `python3 -m http.server`: zoom, filters, search, deep links, the mobile layout and keyboard navigation.
3. Write the README, CONTRIBUTING file, licenses and the Pages workflow.
4. Report the number of entries per category, any items you dropped because you could not verify them, and any links the checker flagged.
