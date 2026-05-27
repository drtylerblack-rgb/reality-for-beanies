"""
Scoring engine for Realty for Beanie.

Scores each listing 0-100 against the user's stated preferences.
Hard filters (furnished, whole-unit, walking distance, lease compatibility)
are applied separately in the filtering step.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, asdict, field
from datetime import date
from pathlib import Path
from typing import Optional

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "settings.json"


def load_config() -> dict:
    return json.loads(CONFIG_PATH.read_text())


# ---------- Geo helpers ----------

def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in km. Approximates walking as ~1.25x straight-line."""
    R = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def walking_km(straight_line_km: float) -> float:
    """Pad straight-line distance to approximate walking distance through streets."""
    return straight_line_km * 1.25


def walking_minutes(walk_km: float, speed_kph: float = 4.5) -> float:
    return (walk_km / speed_kph) * 60


# ---------- Listing model ----------

@dataclass
class Listing:
    """Normalized listing record."""
    id: str                       # stable hash or source+source_id
    source: str                   # site key
    source_url: str
    title: str
    price_cad: Optional[float]
    bedrooms: Optional[float]     # 0 = studio
    bathrooms: Optional[float]
    sqft: Optional[float]
    furnished: Optional[bool]
    whole_unit: Optional[bool]    # True if entire apartment; False if shared/room
    latitude: Optional[float]
    longitude: Optional[float]
    address: Optional[str]
    description: str = ""
    photos: list[str] = field(default_factory=list)
    available_from: Optional[str] = None    # ISO date
    available_to: Optional[str] = None
    min_lease_months: Optional[int] = None
    max_lease_months: Optional[int] = None
    year_built: Optional[int] = None
    amenities: list[str] = field(default_factory=list)
    first_seen: Optional[str] = None        # ISO date of first scrape
    last_seen: Optional[str] = None
    raw: dict = field(default_factory=dict)


# ---------- Hard filters ----------

def passes_hard_filters(listing: Listing, cfg: dict) -> tuple[bool, list[str]]:
    """Return (passes, reasons_failed). All requirements must pass."""
    reasons = []
    req = cfg["requirements"]
    price = cfg["price"]
    target = cfg["target"]

    # Furnished is mandatory
    if req["must_be_furnished"] and listing.furnished is False:
        reasons.append("not furnished")
    # If furnished is unknown, we keep the listing but penalize in scoring.

    # Whole-unit only
    if req["must_be_whole_unit"] and listing.whole_unit is False:
        reasons.append("shared / room only, not whole unit")

    # Studio or larger
    if listing.bedrooms is not None and listing.bedrooms < req["min_bedrooms"]:
        reasons.append(f"bedrooms {listing.bedrooms} < min {req['min_bedrooms']}")

    # Hard price cap
    if listing.price_cad is not None and listing.price_cad > price["hard_max"]:
        reasons.append(f"price ${listing.price_cad:.0f} > hard max ${price['hard_max']}")

    # Walking distance
    if listing.latitude is not None and listing.longitude is not None:
        straight = haversine_km(
            listing.latitude, listing.longitude,
            target["latitude"], target["longitude"],
        )
        walk = walking_km(straight)
        if walk > target["max_walk_km"]:
            reasons.append(
                f"~{walk:.2f} km from SickKids "
                f"(>{target['max_walk_km']} km / {target['max_walk_minutes']} min walk)"
            )

    # Lease compatibility: needs to accept a 5-month stay covering Jul-Nov 2026.
    if listing.min_lease_months is not None and listing.min_lease_months > 5:
        reasons.append(f"min lease {listing.min_lease_months} mo > 5 mo")

    if listing.available_from:
        try:
            af = date.fromisoformat(listing.available_from)
            move_in = date.fromisoformat(cfg["search_meta"]["search_window"]["move_in"])
            # Available from before or on July 1, 2026 — allow a 14-day grace window
            if (af - move_in).days > 14:
                reasons.append(f"not available until {listing.available_from}")
        except ValueError:
            pass

    return (len(reasons) == 0, reasons)


# ---------- Score components (each 0-100, weighted later) ----------

def score_distance(listing: Listing, cfg: dict) -> tuple[float, str]:
    if listing.latitude is None or listing.longitude is None:
        return 50.0, "distance unknown (assumed mid-range)"
    target = cfg["target"]
    straight = haversine_km(
        listing.latitude, listing.longitude,
        target["latitude"], target["longitude"],
    )
    walk = walking_km(straight)
    minutes = walking_minutes(walk)
    ideal = target["scoring_walk_km_ideal"]
    max_km = target["max_walk_km"]
    if walk <= ideal:
        score = 100.0
    elif walk >= max_km:
        score = 0.0
    else:
        # Linear decay from 100 at ideal to 0 at max
        score = 100.0 * (1 - (walk - ideal) / (max_km - ideal))
    return score, f"~{walk:.2f} km / ~{minutes:.0f} min walk"


def score_price(listing: Listing, cfg: dict) -> tuple[float, str]:
    if listing.price_cad is None:
        return 40.0, "price unknown"
    target = cfg["price"]["target"]
    mx = cfg["price"]["max_preferred"]
    p = listing.price_cad
    if p <= target:
        # Below target — still scores well, but not better than target (saving money is good, but might mean less quality)
        # Reward saving up to 20% below; below that, slight penalty (suspicion)
        ratio = p / target
        if ratio >= 0.80:
            score = 100.0 * (ratio ** 0.3)  # roughly 95-100 between 0.80 target
            score = min(100.0, 90 + (ratio - 0.80) * 50)
        else:
            score = 70.0
    elif p <= mx:
        # Linear decay from 100 at target to 60 at max_preferred
        score = 100.0 - 40.0 * (p - target) / (mx - target)
    else:
        # Over preferred max but under hard max: steep decay
        hard_max = cfg["price"]["hard_max"]
        score = max(0.0, 60.0 - 60.0 * (p - mx) / (hard_max - mx))
    return score, f"${p:.0f} CAD (target ${target})"


def score_size(listing: Listing, cfg: dict) -> tuple[float, str]:
    # Prefer larger. Studios get a baseline.
    if listing.sqft is None and listing.bedrooms is None:
        return 50.0, "size unknown"
    score = 0.0
    notes = []
    if listing.sqft is not None:
        # 350 sqft = 30, 500 = 55, 700 = 80, 900+ = 100
        sqft = listing.sqft
        score = max(0, min(100, (sqft - 250) / 6.5))
        notes.append(f"{sqft:.0f} sqft")
    if listing.bedrooms is not None:
        br_score = {0: 50, 0.5: 55, 1: 70, 1.5: 80, 2: 95, 3: 100}.get(
            listing.bedrooms, min(100, 60 + listing.bedrooms * 15)
        )
        if listing.sqft is None:
            score = br_score
        else:
            score = (score + br_score) / 2
        notes.append("studio" if listing.bedrooms == 0 else f"{listing.bedrooms:g} BR")
    return score, ", ".join(notes)


def score_newness(listing: Listing, cfg: dict) -> tuple[float, str]:
    """Newness score. Uses year_built if available; otherwise hunts the description."""
    yr = listing.year_built
    if yr is None:
        # Look for "new", "renovated", "modern", "luxury", "recently built" etc.
        text = (listing.title + " " + listing.description).lower()
        positives = ["brand new", "newly built", "new build", "just built",
                     "newly renovated", "fully renovated", "recently renovated",
                     "modern", "contemporary", "luxury", "brand-new"]
        negatives = ["original", "vintage", "older building", "1950s", "1960s",
                     "1970s", "as is", "needs tlc"]
        score = 55.0  # neutral default
        notes = []
        for p in positives:
            if p in text:
                score += 10
                notes.append(p)
        for n in negatives:
            if n in text:
                score -= 15
                notes.append(f"!{n}")
        score = max(0, min(100, score))
        return score, "; ".join(notes) if notes else "year unknown"
    # Year-based
    current = date.today().year
    age = current - yr
    if age <= 2:
        score = 100.0
    elif age <= 10:
        score = 90.0 - (age - 2) * 3   # 90 down to 66
    elif age <= 30:
        score = 66.0 - (age - 10) * 1.5  # 66 down to 36
    else:
        score = max(15.0, 36.0 - (age - 30) * 0.5)
    return score, f"built {yr} ({age} yrs old)"


def score_condition(listing: Listing, cfg: dict) -> tuple[float, str]:
    """Condition / cleanliness from listing text."""
    text = (listing.title + " " + listing.description).lower()
    score = 60.0
    notes = []
    positives = {
        "immaculate": 15, "spotless": 15, "pristine": 12, "meticulous": 12,
        "professionally cleaned": 10, "deep cleaned": 8, "freshly painted": 8,
        "renovated": 8, "updated": 6, "well-maintained": 8, "well maintained": 8,
        "move-in ready": 6, "move in ready": 6, "like new": 10, "clean": 4,
        "modern appliances": 5, "new appliances": 6,
    }
    negatives = {
        "as-is": -20, " as is ": -20, "needs cleaning": -25,
        "needs work": -20, "fixer": -25, "dated": -10,
        "smell": -15, "stain": -10, "damage": -10,
    }
    for kw, pts in positives.items():
        if kw in text:
            score += pts
            notes.append(f"+{kw}")
    for kw, pts in negatives.items():
        if kw in text:
            score += pts
            notes.append(f"-{kw.strip()}")
    score = max(0, min(100, score))
    return score, "; ".join(notes[:4]) if notes else "neutral signals"


def score_furnishing_quality(listing: Listing, cfg: dict) -> tuple[float, str]:
    """Reward listings that explicitly state quality furnishings."""
    if listing.furnished is False:
        return 0.0, "not furnished"
    text = (listing.title + " " + listing.description).lower()
    score = 50.0 if listing.furnished else 30.0
    notes = []
    pluses = [
        "fully furnished", "all-inclusive", "all inclusive",
        "turn-key", "turnkey", "move-in ready",
        "linens included", "dishes included", "fully equipped",
        "wifi included", "internet included", "utilities included",
    ]
    for p in pluses:
        if p in text:
            score += 10
            notes.append(p)
    score = max(0, min(100, score))
    return score, "; ".join(notes[:3]) if notes else "furnished (basic)"


# ---------- Top-level scoring ----------

def score_listing(listing: Listing, cfg: dict) -> dict:
    """Compute weighted score and component breakdown for a listing."""
    weights = cfg["scoring"]["weights"]

    components = {
        "distance": score_distance(listing, cfg),
        "price": score_price(listing, cfg),
        "size": score_size(listing, cfg),
        "newness": score_newness(listing, cfg),
        "condition": score_condition(listing, cfg),
        "furnishing_quality": score_furnishing_quality(listing, cfg),
    }
    weighted = 0.0
    for name, (s, _note) in components.items():
        weighted += s * (weights[name] / 100.0)

    return {
        "total": round(weighted, 1),
        "components": {
            name: {"score": round(s, 1), "weight": weights[name], "note": note}
            for name, (s, note) in components.items()
        },
    }


def evaluate(listing: Listing, cfg: dict) -> dict:
    """Run filters + scoring, return a complete eval dict."""
    passes, reasons = passes_hard_filters(listing, cfg)
    scoring = score_listing(listing, cfg)
    return {
        "listing": asdict(listing),
        "passes_filters": passes,
        "filter_failures": reasons,
        "score": scoring,
    }


if __name__ == "__main__":
    # Quick self-test
    cfg = load_config()
    sample = Listing(
        id="test1",
        source="test",
        source_url="https://example.com/1",
        title="Bright furnished studio steps from SickKids",
        price_cad=2450,
        bedrooms=0,
        bathrooms=1,
        sqft=480,
        furnished=True,
        whole_unit=True,
        latitude=43.6585,
        longitude=-79.3895,
        address="40 Elm St, Toronto",
        description="Immaculate, newly renovated studio with all utilities included. Move-in ready, fully equipped kitchen.",
        photos=[],
        available_from="2026-07-01",
        min_lease_months=3,
        year_built=2018,
    )
    result = evaluate(sample, cfg)
    print(json.dumps(result, indent=2))
