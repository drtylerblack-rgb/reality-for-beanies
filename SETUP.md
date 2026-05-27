# Realty for Beanie — Setup Guide

A daily Toronto rental tracker for Beanie's 5-month stay near SickKids Hospital (July 1 – Nov 30, 2026).

**Folder layout:** This project lives at `D:\programming\claudeprojects\realty\` (renamed from "Realty for Beanie" for git-friendly paths). The Cowork project name is still "Realty for Beanie".

## What's in this folder

```
realty/
├── SETUP.md                  ← you are here
├── .git/                     ← your git repo
├── .gitignore                ← excludes pipeline state from the repo
├── config/
│   └── settings.json         ← search criteria, scoring weights, source URLs
├── scripts/
│   ├── scoring.py            ← hard filters + 6-component weighted scorer
│   ├── storage.py            ← JSON-backed listings DB + history
│   ├── orchestrator.py       ← ingests gathered data → DB → evaluations
│   ├── render.py             ← builds docs/index.html + email HTML
│   ├── design.py             ← shared visual design system
│   └── daily_runner.py       ← entry point for the scheduled task
├── data/
│   ├── seed_listings.json    ← baseline listings (initial scrape — Today)
│   ├── manual_additions.json ← (optional) listings Tyler/Beanie find by hand
│   ├── today_gathered.json   ← (auto) written by the daily task before pipeline
│   ├── listings.json         ← master DB, persists across days
│   ├── evaluations.json      ← scored output (re-built each run)
│   ├── history.json          ← event log of new/updated/removed events
│   ├── last_run_summary.json ← summary of the most recent run
│   └── emails/               ← daily email HTML + JSON metadata files
├── docs/
│   └── index.html            ← public-facing page (deploy this to GitHub Pages)
└── logs/                     ← scheduled-task log output
```

## Scoring system

Every listing gets a 0–100 score combining six weighted components:

| Component          | Weight | What it measures                                                   |
| ------------------ | -----: | ------------------------------------------------------------------ |
| Distance           |    30  | Walking distance to SickKids (100 ≤ 600 m, 0 at 1.5 km)            |
| Price              |    25  | Closeness to the $2400 target; decays past $3000                   |
| Size               |    15  | Square footage + bedroom count                                     |
| Newness            |    15  | Year built; bonus signals in description ("renovated", "modern")   |
| Condition          |    10  | Cleanliness signals in description ("immaculate", "spotless")      |
| Furnishing quality |     5  | Reward "fully furnished", "all-inclusive", "linens included" etc.  |

**Hard filters** (a listing must pass all to qualify):
- Furnished (or unknown — listings with unknown status are kept but flagged)
- Whole unit (no shared rooms)
- Within ~1.5 km walking distance (≤ 20 min walk) of SickKids
- Available within 14 days of July 1, 2026 (if available_from known)
- Price ≤ $3500 hard cap
- Compatible with a 5-month lease (if min_lease info known)

Tweak any of this in `config/settings.json`.

## Daily run — what happens

The scheduled task `realty-for-beanie-daily-scrape` runs **every day at 7:05 AM** (Cowork must be open for it to fire; if the app was closed, it runs on next launch).

Each run:
1. Visits ~14 Toronto rental sites, gathers furnished listings near SickKids
2. Writes the new findings to `data/today_gathered.json`
3. Runs the Python pipeline: scores, persists, diffs against yesterday
4. Regenerates `docs/index.html` (the public page)
5. If anything changed, creates a **Gmail draft** addressed to both you and Beanie
6. (If GitHub Pages is configured) pushes the updated page

**You will see a Gmail draft** to review and send. Nothing is auto-sent.

The first scheduled run will *not* email you (today's run is the initial baseline). The next time it finds anything new, you'll get your first update.

## ⚠️ One-time approvals needed

The first time the scheduled task runs, it will pause to ask for permission to use these tools. Click **"Run now"** on the task once to pre-approve them:

- `mcp__workspace__web_fetch` (fetching listing pages)
- `WebSearch` (finding new listings)
- `mcp__Claude_in_Chrome__*` (browser-based scraping for sites that block plain HTTP)
- `mcp__b6023b36-...__create_draft` (Gmail draft creation)
- `mcp__workspace__bash` (running the pipeline)

To find the task: open the **Scheduled** section in the Cowork sidebar.

## GitHub Pages setup (to publish the listings page online)

The system writes `docs/index.html` every day. To get this online as a live page anyone can visit:

### Option A — Quick + free (recommended)

1. Sign in to **github.com**. Create a public repo (e.g. `realty-for-beanies`).
2. From your terminal (`~/code/claudeprojects/realty/`):
   ```bash
   git add .
   git commit -m "Initial baseline"
   git branch -M main
   git remote add origin https://github.com/<YOUR-USERNAME>/<REPO-NAME>.git
   git push -u origin main
   ```
3. On GitHub: **Settings → Pages → Build and deployment → Source: Deploy from a branch → Branch: `main`, folder: `/docs` → Save**.
4. Wait ~1 minute. Your live URL appears at the top: `https://<your-username>.github.io/<repo-name>/`.

The daily scheduled task will `git add docs/index.html && git commit && git push` from this folder automatically after each run. Make sure your git credentials are cached (you said they are) so the push is non-interactive.

### Option B — Just keep it local

If you'd rather not use GitHub, you can simply open `D:\programming\claudeprojects\realty\docs\index.html` in your browser any time to see the current state. The file is updated every day.

### Option C — Share via Cowork artifact

Ask me: *"turn the listings page into a live artifact"*. I can wrap it as a Cowork artifact that you can open from inside Cowork without any hosting setup.

## Adding manual listings

If you or Beanie find a listing through Facebook, a friend, an agent, etc., create or edit `data/manual_additions.json` with the same shape as `data/seed_listings.json`. It gets folded in automatically on the next run.

## Tweaking the search

`config/settings.json` controls everything:
- `target.max_walk_km` — currently 1.5 km. Bump it up to relax distance.
- `price.target` / `price.max_preferred` / `price.hard_max`
- `scoring.weights` — rebalance importance
- `sources.<name>.enabled` — turn sources on/off

Re-run the pipeline manually any time:
```bash
cd ~/code/claudeprojects/realty       # or: cd D:\programming\claudeprojects\realty
python3 scripts/daily_runner.py
```

## Files to look at right now

- `docs/index.html` — the public page with today's baseline (open in browser)
- `data/emails/preview_update.html` — example of what the daily email will look like
- `data/last_run_summary.json` — what the run did
