# LSaiko — Portfolio Landing Page

A single-file, dependency-free landing page showcasing all public projects across
medical imaging AI, FDA/ISO regulatory tooling, and public-health data products.

![Portfolio preview](assets/preview.png)

_Screenshot of `index.html` (top of page) captured with headless Chrome at 1280x900._

Live repository data (repo count, stars, primary language, per-project stars/forks
and last-updated time) is fetched at runtime from the GitHub REST API, with a 30-minute
`localStorage` cache and a graceful fallback to the static figures baked into the page.

## Auto-updating projects

- `curated.json` holds the hand-written cards (grouped: imaging, regulatory, health, qa). The page loads it at runtime.
- `scripts/update_projects.py` (stdlib only) lists LSaiko's public repos via the GitHub API and writes `projects.json`
  with those not already in `curated.json`. They show under **Recent builds**, which stays hidden when empty.
- Included repos must be public, not a fork, not archived, not `LSaiko.github.io`, have a description or topics,
  a README of at least 500 characters, and at least 5 commits. Tune the constants at the top of the script.
- `.github/workflows/update-projects.yml` runs daily at 09:00 UTC (and on manual dispatch), commits `projects.json`
  to `main` if it changed, then dispatches `deploy.yml` (pushes made with `GITHUB_TOKEN` do not trigger it).
- To promote a Recent build: copy its card into the right group in `curated.json` (write a better `desc`/`tags`);
  it disappears from Recent builds on the next run. Run locally with `python scripts/update_projects.py`.

## Deployment

Deployed via GitHub Pages using the workflow in `.github/workflows/deploy.yml`
(builds on every push to `main`). No build step — `index.html` is served as-is.

## Local preview

Just open `index.html` in a browser, or serve the folder:

```bash
python -m http.server 8000
```
