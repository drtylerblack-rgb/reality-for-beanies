"""Daily runner — orchestrates the full pipeline for the scheduled task.

Reads any newly-gathered listings from data/today_gathered.json
(written by the scheduled-task prompt via web_fetch / Chrome scraping),
folds them into the master DB, scores, diffs, and prepares outputs.
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(THIS_DIR))

from orchestrator import run, DATA_DIR  # noqa: E402
import render  # noqa: E402


def main() -> dict:
    today = date.today().isoformat()
    # Sources fed in this run:
    #   data/seed_listings.json      — baseline (rarely changes)
    #   data/today_gathered.json     — fresh listings gathered today by the prompt
    #   data/manual_additions.json   — anything Tyler/Beanie added manually
    seeds = [
        DATA_DIR / "seed_listings.json",
        DATA_DIR / "today_gathered.json",
        DATA_DIR / "manual_additions.json",
    ]
    summary = run(seeds, today=today)
    (DATA_DIR / "last_run_summary.json").write_text(
        json.dumps(summary, indent=2, default=str)
    )
    # Generate outputs
    render.main()
    return summary


if __name__ == "__main__":
    s = main()
    print(json.dumps(s, indent=2))
