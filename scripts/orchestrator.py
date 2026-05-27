"""Main orchestrator: ingest gathered listings, score, persist, diff, generate outputs."""
from __future__ import annotations

import json
import sys
from datetime import date, datetime
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(THIS_DIR))

from scoring import Listing, load_config, evaluate  # noqa: E402
from storage import (  # noqa: E402
    DATA_DIR, load_listings, save_listings, save_evaluations,
    load_history, save_history, upsert, mark_unseen_as_removed, diff_runs,
)


def ingest_seed_file(path: Path) -> list[Listing]:
    """Load a JSON file containing a list of listing-shaped dicts."""
    raw = json.loads(path.read_text())
    out = []
    for r in raw:
        # status_note is metadata for humans, keep it in `raw`
        raw_meta = {}
        for k in ("status_note",):
            if k in r:
                raw_meta[k] = r.pop(k)
        # Coerce shape
        listing = Listing(
            id=r["id"],
            source=r["source"],
            source_url=r["source_url"],
            title=r["title"],
            price_cad=r.get("price_cad"),
            bedrooms=r.get("bedrooms"),
            bathrooms=r.get("bathrooms"),
            sqft=r.get("sqft"),
            furnished=r.get("furnished"),
            whole_unit=r.get("whole_unit"),
            latitude=r.get("latitude"),
            longitude=r.get("longitude"),
            address=r.get("address"),
            description=r.get("description", ""),
            photos=r.get("photos", []) or [],
            available_from=r.get("available_from"),
            available_to=r.get("available_to"),
            min_lease_months=r.get("min_lease_months"),
            max_lease_months=r.get("max_lease_months"),
            year_built=r.get("year_built"),
            amenities=r.get("amenities", []) or [],
            raw=raw_meta,
        )
        out.append(listing)
    return out


def run(seed_paths: list[Path], today: str | None = None) -> dict:
    """Run the full pipeline. Returns a summary dict."""
    cfg = load_config()
    today = today or date.today().isoformat()

    # Gather all listings from seed sources (in production each scraper plugs in here)
    all_listings: list[Listing] = []
    sources_used = set()
    for p in seed_paths:
        if p.exists():
            for L in ingest_seed_file(p):
                all_listings.append(L)
                sources_used.add(L.source)

    # Load DB
    db = load_listings()

    # Track event log
    events = load_history()
    new_ids, updated_ids = [], []
    for L in all_listings:
        action = upsert(db, L, today)
        if action == "new":
            new_ids.append(L.id)
            events.append({"date": today, "event": "new_listing", "id": L.id, "title": L.title, "price": L.price_cad})
        elif action == "updated":
            updated_ids.append(L.id)
            events.append({"date": today, "event": "updated_listing", "id": L.id})

    # Mark listings whose source we hit but didn't see today as "removed"
    removed_ids = mark_unseen_as_removed(db, today, list(sources_used))
    for rid in removed_ids:
        events.append({"date": today, "event": "removed_listing", "id": rid})

    # Score everything
    evaluations = []
    for key, rec in db.items():
        # Build Listing from db record
        listing = Listing(
            id=rec["id"],
            source=rec["source"],
            source_url=rec["source_url"],
            title=rec["title"],
            price_cad=rec.get("price_cad"),
            bedrooms=rec.get("bedrooms"),
            bathrooms=rec.get("bathrooms"),
            sqft=rec.get("sqft"),
            furnished=rec.get("furnished"),
            whole_unit=rec.get("whole_unit"),
            latitude=rec.get("latitude"),
            longitude=rec.get("longitude"),
            address=rec.get("address"),
            description=rec.get("description", "") or "",
            photos=rec.get("photos", []) or [],
            available_from=rec.get("available_from"),
            available_to=rec.get("available_to"),
            min_lease_months=rec.get("min_lease_months"),
            max_lease_months=rec.get("max_lease_months"),
            year_built=rec.get("year_built"),
            amenities=rec.get("amenities", []) or [],
            first_seen=rec.get("first_seen"),
            last_seen=rec.get("last_seen"),
        )
        e = evaluate(listing, cfg)
        e["status"] = rec.get("status", "active")
        e["first_seen"] = rec.get("first_seen")
        e["last_seen"] = rec.get("last_seen")
        e["price_history"] = rec.get("price_history", [])
        e["status_note"] = rec.get("raw", {}).get("status_note") if isinstance(rec.get("raw"), dict) else None
        evaluations.append(e)

    # Sort by score descending, but place removed at the bottom
    evaluations.sort(
        key=lambda e: (
            e["status"] == "removed",
            not e["passes_filters"],
            -(e["score"]["total"]),
        )
    )

    # Persist
    save_listings(db)
    save_evaluations(evaluations)
    save_history(events)

    # Build diff
    diff = diff_runs(db, today)

    return {
        "today": today,
        "total_listings": len(db),
        "new_today": new_ids,
        "updated_today": updated_ids,
        "removed_today": removed_ids,
        "passing_filters": sum(1 for e in evaluations if e["passes_filters"] and e["status"] == "active"),
        "diff": diff,
    }


if __name__ == "__main__":
    seeds = [
        DATA_DIR / "seed_listings.json",
        DATA_DIR / "manual_additions.json",
    ]
    summary = run(seeds)
    print(json.dumps(summary, indent=2))
