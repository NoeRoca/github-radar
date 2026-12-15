# GitHub Discovery Radar

A free web page that refreshes itself every Monday with new and fast-rising open-source projects.
It installs like an app on iPhone and Mac. No server, no paid service, no extra packages.

- **My topics**: projects matching the topics in `config/topics.json` (about 10 each)
- **Discover**: top new and rising projects (AI left out), top Show HN posts, and an "Off the beaten path" section
- **AI**: new and rising AI / LLM / agent projects
- Each project has a short plain-English "In plain words" summary written by Google Gemini (free tier, needs the `GEMINI_API_KEY` secret in Settings > Secrets and variables > Actions). If that is unavailable, a simple "What it is" label is shown.
- **Top of the week**: the 15 biggest projects created in the last 7 days (AI and non-AI mixed), ranked by stars
- **Trending**: GitHub's own Trending page (most stars gained this week, includes older projects). There is no official feed, so the page is read directly; if it changes, the tab shows a warning instead of breaking the build
- Past weeks: `site/archive/YYYY-MM-DD/`

"Rising" means created in the last 30 days, ranked by stars (an estimate, not real growth).

## Change your topics
Edit `config/topics.json`: each topic name maps to a list of keywords. Changes apply at the next run.

## Run it by hand
On GitHub: **Actions** tab, **Weekly radar**, **Run workflow**.

On your computer (Python 3.11+):
```
python -m pip install pytest
python -m pytest
python -m radar.run
```
The site is written to `site/`.

## How it runs
`.github/workflows/weekly.yml` runs Mondays at 06:00 UTC. It runs the tests, builds the site, saves the
week in `site/archive/`, and publishes with GitHub Pages using the automatic `GITHUB_TOKEN` (no other secrets).
If both data sources fail, the job stops and the previously published site stays as it is.
If only one fails, the site is built with a warning banner.

One-time setup: repo **Settings > Pages > Source: GitHub Actions**.
