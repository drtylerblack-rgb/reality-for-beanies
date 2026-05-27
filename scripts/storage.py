"""Persistence layer — JSON-backed listing database."""
from __future__ import annotations

import json
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import Iterable

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from scoring import Listing  # noqa: E402

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATA_DIR.mkdir(exist_ok=True)

LISTINGS_PATH = DATA_DIR / "listings.json"
HISTORY_PATH = DATA_DIR / "history.json"
EVAL_PATH = DATA_DIR / "evaluations.json"


def load_listings() -> dict[str, dict]:
    if LISTINGS_PATH.exists():
        return json.loads(LISTINGS_PATH.read_text())
    return {}


def save_listings(db: dict[str, dict]):
    LISTINGS_PATH.write_text(json.dumps(db, indent=2, default=str))


def load_history() -> list[dict]:
    if HISTORY_PATH.exists():
        return json.loads(HISTORY_PATH.read_text())
    return []


def save_history(events: list[dict]):
    HISTORY_PATH.write_text(json.dumps(events, indent=2, default=str))


def save_evaluations(evals: list[dict]):
    EVAL_PATH.write_text(json.dumps(evals, indent=2, default=str))


def load_evaluations() -> list[dict]:
    if EVAL_PATH.exists():
        return json.loads(EVAL_PATH.read_text())
    return []


def upsert(db: dict[str, dict], listing: Listing, today_iso: str) -> str:
    """Insert or update a listing; return one of new|updated|same."""
    key = listing.id
    existing = db.get(key)
    if existing is None:
        rec = asdict(listing)
        rec["first_seen"] = today_iso
        rec["last_seen"] = today_iso
        rec["price_history"] = [{"date": today_iso, "price": listing.price_cad}]
        rec["status"] = "active"
        db[key] = rec
        return "new"
    # Update existing
    existing["last_seen"] = today_iso
    existing["status"] = "active"
    changed = False
    if existing.get("price_cad") != listing.price_cad and listing.price_cad is not None:
        existing.setdefault("price_history", []).append(
            {"date": today_iso, "price": listing.price_cad}
        )
        existing["price_cad"] = listing.price_cad
        changed = True
    # Refresh enriched fields if newly available
    for field in ("description", "photos", "address", "latitude", "longitude",
                  "bedrooms", "bathrooms", "sqft", "furnished", "whole_unit",
                  "year_built", "amenities", "available_from", "min_lease_months"):
        new_val = getattr(listing, field, None)
        if new_val not in (None, "", [], 0) and existing.get(field) != new_val:
            existing[field] = new_val
            changed = True
    return "updated" if changed else "same"


def mark_unseen_as_removed(db: dict[str, dict], today_iso: str, sources_scraped: list[str]) -> list[str]:
    """For listings whose source was scraped today but the listing wasn't seen,
    mark them as removed. Return the IDs marked removed."""
    removed = []
    for key, rec in db.items():
        if rec.get("source") in sources_scraped and rec.get("last_seen") != today_iso:
            if rec.get("status") != "removed":
                rec["status"] = "removed"
                rec["removed_on"] = today_iso
                removed.append(key)
    return removed


def diff_runs(db: dict[str, dict], today_iso: str) -> dict:
    """Identify new, price-changed, and newly-removed listings for today."""
    out = {"new": [], "price_changed": [], "removed": [], "still_active": []}
    for key, rec in db.items():
        if rec.get("first_seen") == today_iso:
            out["new"].append(key)
        elif rec.get("removed_on") == today_iso:
            out["removed"].append(key)
        else:
            ph = rec.get("price_history", [])
            if ph and ph[-1]["date"] == today_iso and len(ph) > 1:
                out["price_changed"].append(key)
            if rec.get("status") == "active":
                out["still_active"].append(key)
    return out
