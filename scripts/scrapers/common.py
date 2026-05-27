"""Shared utilities for scrapers."""
from __future__ import annotations

import hashlib
import re
import sys
import time
import urllib.parse
from pathlib import Path
from typing import Optional

import requests

# Make the scoring module importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scoring import Listing  # noqa: E402

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

DEFAULT_HEADERS = {
    "User-Agent": UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-CA,en;q=0.9",
}


def http_get(url: str, headers: Optional[dict] = None, timeout: int = 20) -> Optional[requests.Response]:
    """Polite GET; returns None on error."""
    h = dict(DEFAULT_HEADERS)
    if headers:
        h.update(headers)
    try:
        r = requests.get(url, headers=h, timeout=timeout)
        if r.status_code == 200:
            return r
        return None
    except Exception:
        return None


def http_json(url: str, headers: Optional[dict] = None, timeout: int = 20):
    r = http_get(url, headers=headers, timeout=timeout)
    if r is None:
        return None
    try:
        return r.json()
    except Exception:
        return None


def hash_id(*parts: str) -> str:
    s = "|".join(parts)
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:16]


PRICE_RE = re.compile(r"\$?\s*([\d,]+(?:\.\d+)?)")


def parse_price(text: str) -> Optional[float]:
    if not text:
        return None
    m = PRICE_RE.search(text)
    if not m:
        return None
    try:
        return float(m.group(1).replace(",", ""))
    except ValueError:
        return None


SQFT_RE = re.compile(r"(\d{2,4})\s*(?:sq\s*ft|sqft|sf|square feet)", re.I)


def parse_sqft(text: str) -> Optional[float]:
    if not text:
        return None
    m = SQFT_RE.search(text)
    return float(m.group(1)) if m else None


BR_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:br|bed|bedroom)", re.I)
STUDIO_RE = re.compile(r"\bstudio\b|\bbachelor\b", re.I)


def parse_bedrooms(text: str) -> Optional[float]:
    if not text:
        return None
    if STUDIO_RE.search(text):
        return 0.0
    m = BR_RE.search(text)
    return float(m.group(1)) if m else None


FURNISHED_POS = re.compile(r"\bfurnished\b|\bturnkey\b|\bturn-key\b|\bmove[\s-]?in ready\b", re.I)
FURNISHED_NEG = re.compile(r"\bunfurnished\b", re.I)


def parse_furnished(text: str) -> Optional[bool]:
    if not text:
        return None
    if FURNISHED_NEG.search(text):
        return False
    if FURNISHED_POS.search(text):
        return True
    return None


SHARED_RE = re.compile(
    r"\b(shared|roommate|room in|private room|room for rent|share house|share apartment)\b",
    re.I,
)


def is_whole_unit(text: str) -> Optional[bool]:
    if not text:
        return None
    if SHARED_RE.search(text):
        return False
    if re.search(r"\b(studio|bachelor|1\s*br|1-bedroom|2\s*br|condo|apartment|loft|suite)\b", text, re.I):
        return True
    return None


def absolute_url(base: str, href: str) -> str:
    return urllib.parse.urljoin(base, href)


def safe_sleep(seconds: float = 1.0):
    time.sleep(seconds)
