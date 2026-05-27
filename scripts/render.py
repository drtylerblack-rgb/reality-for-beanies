"""Render listings to a public HTML page and an HTML email body."""
from __future__ import annotations

import html
import json
import math
import sys
from datetime import date, datetime
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(THIS_DIR))

from design import COLORS, FONT_STACK, PAGE_CSS, score_tier  # noqa: E402
from scoring import load_config  # noqa: E402

ROOT = THIS_DIR.parent
DATA_DIR = ROOT / "data"
DOCS_DIR = ROOT / "docs"
EMAIL_DIR = ROOT / "data" / "emails"


def esc(s) -> str:
    if s is None:
        return ""
    return html.escape(str(s), quote=True)


def _money(p):
    return f"${p:,.0f}" if isinstance(p, (int, float)) else "Price on request"


def _photo(photos):
    if not photos:
        return None
    return photos[0]


def _walk_min(eval_dict):
    note = eval_dict["score"]["components"]["distance"]["note"]
    return note  # e.g. "~0.5 km / ~6 min walk"


def _amenity_tag(a):
    a_l = a.lower()
    if any(w in a_l for w in ["furnished", "linens included", "utilities", "all-inclusive"]):
        return f'<span class="tag good">{esc(a)}</span>'
    return f'<span class="tag">{esc(a)}</span>'


def render_listing_card(eval_dict, *, for_email=False) -> str:
    L = eval_dict["listing"]
    status = eval_dict.get("status", "active")
    score = eval_dict["score"]
    tier_label, tier_bg, tier_fg = score_tier(score["total"])
    photo = _photo(L.get("photos") or [])
    classes = ["card"]
    if status == "removed":
        classes.append("removed")
    elif not eval_dict["passes_filters"]:
        classes.append("fail")

    # Tags
    tags = []
    if L.get("furnished") is True:
        tags.append('<span class="tag good">Furnished</span>')
    elif L.get("furnished") is False:
        tags.append('<span class="tag bad">Not furnished</span>')
    else:
        tags.append('<span class="tag warn">Furnishing TBD</span>')
    if L.get("bedrooms") == 0:
        tags.append('<span class="tag">Studio</span>')
    elif L.get("bedrooms") is not None:
        tags.append(f'<span class="tag">{L["bedrooms"]:g} BR</span>')
    if L.get("sqft"):
        tags.append(f'<span class="tag">{L["sqft"]:.0f} sqft</span>')
    if L.get("year_built"):
        tags.append(f'<span class="tag">Built {L["year_built"]}</span>')

    # Score breakdown
    comp = score["components"]
    breakdown_items = []
    for name in ["distance", "price", "size", "newness", "condition", "furnishing_quality"]:
        c = comp[name]
        breakdown_items.append(f'''
        <div class="b">
            <div class="l">{esc(name.replace("_", " "))}</div>
            <div class="v">{c["score"]:.0f}<span class="n"> / 100</span></div>
            <div class="n">{esc(c["note"])}</div>
        </div>''')
    breakdown = '<div class="score-breakdown">' + "".join(breakdown_items) + '</div>'

    # Fail/removed banners
    banners = []
    if status == "removed":
        banners.append('<div class="removed-banner">No longer listed (removed on '
                       f'{esc(eval_dict.get("removed_on") or L.get("last_seen", ""))})</div>')
    if not eval_dict["passes_filters"]:
        banners.append('<div class="fail-reasons">Filter notes: '
                       + esc("; ".join(eval_dict["filter_failures"])) + '</div>')
    note = eval_dict.get("status_note")
    if note:
        banners.append('<div class="fail-reasons" style="background:#fef3c7;color:#78350f;">'
                       + esc(note) + '</div>')

    # Photo block
    if photo:
        # email-safe: img tag; web: background
        if for_email:
            photo_html = (f'<td style="width:200px;vertical-align:top;padding:0;">'
                          f'<img src="{esc(photo)}" alt="" width="200" '
                          f'style="display:block;width:200px;height:auto;border-radius:14px 0 0 14px;border:0;"></td>')
        else:
            photo_html = f'<div class="photo" style="background-image:url(\'{esc(photo)}\')"></div>'
    else:
        if for_email:
            photo_html = ('<td style="width:200px;background:#ece8df;text-align:center;'
                          'vertical-align:middle;color:#8a93a3;font-size:12px;">'
                          'No photo</td>')
        else:
            photo_html = '<div class="photo"></div>'

    desc = (L.get("description") or "").strip()
    desc_short = (desc[:280] + "…") if len(desc) > 280 else desc

    walk_note = comp["distance"]["note"]

    # ===== EMAIL VARIANT (inline CSS, table-based) =====
    if for_email:
        body_html = f"""
        <table role="presentation" cellspacing="0" cellpadding="0" border="0" width="100%"
               style="border:1px solid {COLORS['border']};border-radius:14px;background:{COLORS['card']};margin:0 0 18px;border-collapse:separate;">
            <tr>
                {photo_html}
                <td style="padding:16px 20px;vertical-align:top;font-family:{FONT_STACK};color:{COLORS['ink']};">
                    <div style="display:flex;justify-content:space-between;align-items:baseline;gap:10px;">
                        <div>
                            <div style="font-size:17px;font-weight:600;letter-spacing:-0.01em;margin:0 0 4px;">{esc(L["title"])}</div>
                            <div style="color:{COLORS['ink_soft']};font-size:13px;">{esc(L.get("address") or "")}</div>
                        </div>
                    </div>
                    <table role="presentation" cellspacing="0" cellpadding="0" border="0" style="margin:8px 0;">
                        <tr>
                            <td style="padding-right:14px;">
                                <span style="display:inline-block;padding:4px 10px;border-radius:999px;background:{tier_bg};color:{tier_fg};font-size:12px;font-weight:600;">{tier_label} · {score["total"]:.0f}/100</span>
                            </td>
                            <td>
                                <span style="font-size:20px;font-weight:600;color:{COLORS['ink']};">{esc(_money(L.get("price_cad")))}</span>
                                <span style="font-size:12px;color:{COLORS['ink_faint']};">{ "/mo" if L.get("price_cad") else "" }</span>
                            </td>
                        </tr>
                    </table>
                    <div style="font-size:13px;color:{COLORS['ink_soft']};margin:6px 0 8px;">
                        {walk_note} &nbsp;·&nbsp; {esc(L.get("source",""))}
                    </div>
                    <div style="margin:6px 0;">{"".join(tags)}</div>
                    {"".join(banners)}
                    <div style="font-size:13px;color:{COLORS['ink_soft']};margin:8px 0;">{esc(desc_short)}</div>
                    <div style="margin-top:10px;">
                        <a href="{esc(L["source_url"])}" style="display:inline-block;padding:8px 14px;border-radius:8px;background:{COLORS['ink']};color:#fff;text-decoration:none;font-size:13px;font-weight:500;">View listing →</a>
                    </div>
                </td>
            </tr>
        </table>
        """
        return body_html

    # ===== WEB VARIANT =====
    return f"""
    <article class="{ ' '.join(classes) }" data-score="{score['total']}" data-passes="{str(eval_dict['passes_filters']).lower()}" data-status="{esc(status)}">
        {photo_html}
        <div class="body">
            <div class="row1">
                <div>
                    <h2>{esc(L["title"])}</h2>
                    <div class="addr">{esc(L.get("address") or "")}</div>
                </div>
                <div style="text-align:right;">
                    <span class="score" style="background:{tier_bg};color:{tier_fg};">
                        <span class="num">{score["total"]:.0f}/100</span> · {tier_label}
                    </span>
                    <div style="margin-top:6px;">
                        {'<span class="price">' + _money(L.get("price_cad")) + '</span>' if L.get("price_cad") else '<span class="price tba">Price on request</span>'}
                        {'<span style="color:'+COLORS["ink_faint"]+';font-size:12px;"> /mo</span>' if L.get("price_cad") else ''}
                    </div>
                </div>
            </div>
            <div class="row2">
                <span>{walk_note}</span>
                <span>·</span>
                <span>{esc(L.get("source",""))}</span>
                {('<span>·</span><span>First seen ' + esc(eval_dict.get("first_seen") or "") + '</span>') if eval_dict.get("first_seen") else ''}
            </div>
            <div>{"".join(tags)}</div>
            {"".join(banners)}
            {('<div class="desc">' + esc(desc_short) + '</div>') if desc_short else ''}
            {breakdown}
            <div class="actions">
                <a class="btn primary" href="{esc(L["source_url"])}" target="_blank">View original →</a>
                <a class="btn" href="https://www.google.com/maps/dir/?api=1&origin={L.get("latitude") or ""},{L.get("longitude") or ""}&destination=43.65755,-79.38839&travelmode=walking" target="_blank">Walking route to SickKids</a>
            </div>
        </div>
    </article>
    """


def render_public_page(evaluations: list[dict], cfg: dict, summary: dict) -> str:
    today = date.today().isoformat()
    active_passing = [e for e in evaluations if e["passes_filters"] and e["status"] == "active"]
    active_failing = [e for e in evaluations if not e["passes_filters"] and e["status"] == "active"]
    removed = [e for e in evaluations if e["status"] == "removed"]

    def fmt_section(title, items, intro=""):
        if not items:
            return ""
        cards = "\n".join(render_listing_card(e) for e in items)
        intro_html = ""
        if intro:
            intro_html = (
                '<p style="color:' + COLORS["ink_soft"]
                + ';font-size:14px;margin:0 0 14px;">' + esc(intro) + '</p>'
            )
        return (
            f'<h2 class="section-h">{esc(title)} '
            f'<span style="color:{COLORS["ink_faint"]};font-weight:400;font-size:14px;">'
            f'({len(items)})</span></h2>' + intro_html + cards
        )

    return f"""<!doctype html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Realty for Beanie — Toronto rentals near SickKids</title>
    <style>{PAGE_CSS}</style>
</head>
<body>
    <div class="container">
        <header class="site">
            <h1>Realty for Beanie</h1>
            <span class="sub">Furnished rentals near SickKids · July–November 2026</span>
        </header>
        <div class="meta-row">
            <span>Target: <b>{cfg["target"]["name"]}</b></span>
            <span>Move-in: <b>{cfg["search_meta"]["search_window"]["move_in"]}</b></span>
            <span>Move-out: <b>{cfg["search_meta"]["search_window"]["move_out"]}</b></span>
            <span>Budget: <b>${cfg["price"]["target"]}</b> target, <b>${cfg["price"]["max_preferred"]}</b> max preferred</span>
            <span>Last updated: <b>{today}</b></span>
        </div>
        <div class="summary">
            <div class="stat"><div class="n">{summary["total_listings"]}</div><div class="l">Total tracked</div></div>
            <div class="stat"><div class="n">{summary["passing_filters"]}</div><div class="l">Pass filters</div></div>
            <div class="stat"><div class="n">{len(summary["new_today"])}</div><div class="l">New today</div></div>
            <div class="stat"><div class="n">{len(summary["updated_today"])}</div><div class="l">Updated today</div></div>
            <div class="stat"><div class="n">{len(summary["removed_today"])}</div><div class="l">Removed today</div></div>
        </div>
        {fmt_section("Top matches", active_passing, "Listings that meet all hard requirements, ranked by overall score.")}
        {fmt_section("Worth knowing about (filters not fully met)", active_failing, "Listings just outside the criteria — kept for context.")}
        {fmt_section("No longer listed", removed, "Removed by the source — kept for history.")}
        <footer class="foot">
            Generated {datetime.now().isoformat(timespec='seconds')} ·
            Scoring weights: distance 30 · price 25 · size 15 · newness 15 · condition 10 · furnishing quality 5 ·
            <a href="https://www.sickkids.ca/" style="color:{COLORS['ink_faint']};">SickKids reference</a>
        </footer>
    </div>
</body>
</html>"""


def render_update_email(evaluations: list[dict], cfg: dict, summary: dict) -> tuple[str, str]:
    """Returns (subject, html_body) for a daily update email."""
    today = date.today().isoformat()
    by_id = {e["listing"]["id"]: e for e in evaluations}

    new_evals = [by_id[i] for i in summary["new_today"] if i in by_id]
    updated_evals = [by_id[i] for i in summary["updated_today"] if i in by_id]
    removed_evals = [by_id[i] for i in summary["removed_today"] if i in by_id]

    if not (new_evals or updated_evals or removed_evals):
        return ("", "")  # caller should skip sending

    subject_bits = []
    if new_evals:
        subject_bits.append(f"{len(new_evals)} new")
    if updated_evals:
        subject_bits.append(f"{len(updated_evals)} updated")
    if removed_evals:
        subject_bits.append(f"{len(removed_evals)} removed")
    subject = f"Beanie's Toronto rentals — {today} — " + " · ".join(subject_bits)

    def section(title, items):
        if not items:
            return ""
        # sort by score for new/updated; removed stays as-is
        if title != "Removed":
            items = sorted(items, key=lambda e: -e["score"]["total"])
        cards = "".join(render_listing_card(e, for_email=True) for e in items)
        return f'<h2 style="font-family:{FONT_STACK};font-size:18px;margin:24px 0 12px;color:{COLORS["ink"]};">{esc(title)} <span style="color:{COLORS["ink_faint"]};font-weight:400;font-size:14px;">({len(items)})</span></h2>{cards}'

    body = f"""<!doctype html><html><body style="margin:0;background:{COLORS['bg']};font-family:{FONT_STACK};color:{COLORS['ink']};">
<table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%" style="background:{COLORS['bg']};padding:24px 0;">
<tr><td align="center">
<table role="presentation" cellpadding="0" cellspacing="0" border="0" width="640" style="max-width:640px;width:100%;background:{COLORS['bg']};">
<tr><td>
    <div style="padding:0 8px;">
        <h1 style="margin:0 0 4px;font-size:24px;letter-spacing:-0.01em;">Realty for Beanie</h1>
        <div style="color:{COLORS['ink_soft']};font-size:13px;margin-bottom:18px;">Daily update · {today} · Toronto rentals near SickKids</div>
        <div style="background:{COLORS['card']};border:1px solid {COLORS['border']};border-radius:12px;padding:14px 18px;margin-bottom:16px;font-size:13px;color:{COLORS['ink_soft']};">
            <b>Tracking {summary["total_listings"]} listings.</b> {summary["passing_filters"]} pass all filters.
            Today: <b>{len(new_evals)} new</b>, <b>{len(updated_evals)} updated</b>, <b>{len(removed_evals)} removed</b>.
        </div>
        {section("New listings", new_evals)}
        {section("Price or detail changes", updated_evals)}
        {section("Removed", removed_evals)}
        <div style="margin-top:24px;padding-top:14px;border-top:1px solid {COLORS['border']};font-size:12px;color:{COLORS['ink_faint']};">
            See the full live page for all current matches.<br>
            Scoring: distance 30 · price 25 · size 15 · newness 15 · condition 10 · furnishing 5.
        </div>
    </div>
</td></tr></table>
</td></tr></table>
</body></html>"""
    return subject, body


def main():
    cfg = load_config()
    evals = json.loads((DATA_DIR / "evaluations.json").read_text())
    # Re-derive summary from the latest run if available
    summary_path = DATA_DIR / "last_run_summary.json"
    if summary_path.exists():
        summary = json.loads(summary_path.read_text())
    else:
        summary = {
            "total_listings": len(evals),
            "passing_filters": sum(1 for e in evals if e["passes_filters"] and e["status"] == "active"),
            "new_today": [],
            "updated_today": [],
            "removed_today": [],
        }

    # Write public page
    DOCS_DIR.mkdir(exist_ok=True)
    page = render_public_page(evals, cfg, summary)
    (DOCS_DIR / "index.html").write_text(page, encoding="utf-8")
    print(f"Wrote {DOCS_DIR / 'index.html'} ({len(page):,} bytes)")

    # Write update email if there's anything to report
    subject, body = render_update_email(evals, cfg, summary)
    EMAIL_DIR.mkdir(exist_ok=True, parents=True)
    if subject:
        out = EMAIL_DIR / f"update_{date.today().isoformat()}.html"
        out.write_text(body, encoding="utf-8")
        meta = EMAIL_DIR / f"update_{date.today().isoformat()}.json"
        meta.write_text(json.dumps({"subject": subject, "to": [
            "dr.tylerblack@gmail.com", "lindavchen@gmail.com"
        ]}, indent=2))
        print(f"Wrote email: {out}")
        print(f"  Subject: {subject}")
    else:
        print("No changes today — no email written")


if __name__ == "__main__":
    main()
