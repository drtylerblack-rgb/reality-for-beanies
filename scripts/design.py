"""Shared design system for HTML page + emails. Inline CSS for email portability."""

# Palette
COLORS = {
    "bg": "#f7f6f2",            # warm off-white
    "card": "#ffffff",
    "ink": "#1a1d24",           # deep blue-black
    "ink_soft": "#525a6a",
    "ink_faint": "#8a93a3",
    "border": "#e6e3da",
    "accent": "#2563eb",        # SickKids-y blue
    "accent_soft": "#dbeafe",
    "good": "#0d9268",          # green
    "good_soft": "#d1fae5",
    "warn": "#c2410c",          # amber
    "warn_soft": "#fed7aa",
    "bad": "#b91c1c",
    "bad_soft": "#fee2e2",
    "gold": "#b45309",
    "rule": "#ece8df",
}

FONT_STACK = (
    "system-ui, -apple-system, 'Segoe UI', Inter, 'Helvetica Neue', Arial, sans-serif"
)
MONO_STACK = "ui-monospace, 'SF Mono', Menlo, Consolas, monospace"


def score_tier(score: float) -> tuple[str, str, str]:
    """Return (label, bg, fg) for a score badge."""
    if score >= 80:
        return ("Excellent", COLORS["good"], "#ffffff")
    if score >= 65:
        return ("Strong", "#0ea5e9", "#ffffff")
    if score >= 50:
        return ("Okay", COLORS["gold"], "#ffffff")
    if score >= 35:
        return ("Marginal", "#c2410c", "#ffffff")
    return ("Weak", "#9ca3af", "#ffffff")


# Reusable CSS for the public page (full stylesheet)
PAGE_CSS = f"""
*, *::before, *::after {{ box-sizing: border-box; }}
html, body {{ margin: 0; padding: 0; background: {COLORS['bg']}; color: {COLORS['ink']};
  font-family: {FONT_STACK}; font-size: 16px; line-height: 1.55; -webkit-font-smoothing: antialiased; }}
.container {{ max-width: 1100px; margin: 0 auto; padding: 32px 24px 64px; }}
header.site {{ display: flex; align-items: baseline; gap: 18px; flex-wrap: wrap;
  border-bottom: 1px solid {COLORS['border']}; padding-bottom: 18px; margin-bottom: 28px; }}
header.site h1 {{ margin: 0; font-size: 28px; letter-spacing: -0.01em; }}
header.site .sub {{ color: {COLORS['ink_soft']}; font-size: 14px; }}
.meta-row {{ display: flex; flex-wrap: wrap; gap: 12px 24px; color: {COLORS['ink_soft']};
  font-size: 13px; margin: 6px 0 18px; }}
.meta-row b {{ color: {COLORS['ink']}; }}
.summary {{ background: {COLORS['card']}; border: 1px solid {COLORS['border']};
  border-radius: 14px; padding: 18px 22px; margin-bottom: 22px;
  display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 14px; }}
.summary .stat .n {{ font-size: 28px; font-weight: 600; letter-spacing: -0.02em; }}
.summary .stat .l {{ font-size: 12px; color: {COLORS['ink_faint']}; text-transform: uppercase;
  letter-spacing: 0.08em; }}
.filter-bar {{ display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 20px; }}
.filter-bar button {{ font: inherit; padding: 6px 12px; border-radius: 999px;
  background: {COLORS['card']}; border: 1px solid {COLORS['border']}; cursor: pointer;
  color: {COLORS['ink_soft']}; }}
.filter-bar button.active {{ background: {COLORS['ink']}; color: white; border-color: {COLORS['ink']}; }}
.card {{ background: {COLORS['card']}; border: 1px solid {COLORS['border']};
  border-radius: 14px; padding: 0; margin: 0 0 18px; overflow: hidden;
  display: grid; grid-template-columns: 280px 1fr; }}
@media (max-width: 720px) {{ .card {{ grid-template-columns: 1fr; }} }}
.card.removed {{ opacity: 0.55; }}
.card.fail {{ background: #faf6ee; }}
.card .photo {{ background: #ece8df; min-height: 200px; background-size: cover;
  background-position: center; }}
.card .body {{ padding: 18px 22px; }}
.card .row1 {{ display: flex; justify-content: space-between; align-items: baseline; gap: 10px;
  flex-wrap: wrap; }}
.card h2 {{ font-size: 18px; margin: 0 0 4px; letter-spacing: -0.01em; }}
.card .addr {{ color: {COLORS['ink_soft']}; font-size: 13px; }}
.score {{ display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px;
  border-radius: 999px; font-size: 13px; font-weight: 600; }}
.score .num {{ font-variant-numeric: tabular-nums; }}
.price {{ font-size: 22px; font-weight: 600; letter-spacing: -0.01em; }}
.price.tba {{ color: {COLORS['ink_faint']}; font-weight: 500; font-style: italic; font-size: 15px; }}
.row2 {{ display: flex; flex-wrap: wrap; gap: 8px 14px; color: {COLORS['ink_soft']};
  font-size: 13px; margin: 8px 0 10px; }}
.tag {{ display: inline-block; background: {COLORS['bg']}; padding: 2px 8px; border-radius: 6px;
  border: 1px solid {COLORS['border']}; font-size: 12px; color: {COLORS['ink_soft']}; }}
.tag.good {{ background: {COLORS['good_soft']}; border-color: {COLORS['good_soft']};
  color: #065f46; }}
.tag.warn {{ background: {COLORS['warn_soft']}; border-color: {COLORS['warn_soft']};
  color: #7c2d12; }}
.tag.bad {{ background: {COLORS['bad_soft']}; border-color: {COLORS['bad_soft']};
  color: #7f1d1d; }}
.desc {{ font-size: 14px; color: {COLORS['ink_soft']}; margin: 8px 0 12px; max-height: 4.2em;
  overflow: hidden; text-overflow: ellipsis; }}
.score-breakdown {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(110px, 1fr));
  gap: 8px; padding: 8px 0 0; border-top: 1px solid {COLORS['rule']}; margin-top: 10px; }}
.score-breakdown .b {{ font-size: 12px; }}
.score-breakdown .b .l {{ color: {COLORS['ink_faint']}; text-transform: uppercase;
  letter-spacing: 0.06em; font-size: 10px; }}
.score-breakdown .b .v {{ font-weight: 600; }}
.score-breakdown .b .n {{ color: {COLORS['ink_faint']}; font-size: 11px; }}
.actions {{ margin-top: 10px; display: flex; gap: 10px; flex-wrap: wrap; }}
.btn {{ display: inline-block; padding: 7px 14px; border-radius: 8px; text-decoration: none;
  font-size: 13px; font-weight: 500; border: 1px solid {COLORS['border']};
  color: {COLORS['ink']}; background: {COLORS['card']}; }}
.btn.primary {{ background: {COLORS['ink']}; color: white; border-color: {COLORS['ink']}; }}
footer.foot {{ margin-top: 36px; color: {COLORS['ink_faint']}; font-size: 12px; text-align: center; }}
.fail-reasons {{ background: {COLORS['warn_soft']}; color: #7c2d12; padding: 6px 10px;
  border-radius: 6px; font-size: 12px; margin: 6px 0; }}
.removed-banner {{ background: {COLORS['bad_soft']}; color: #7f1d1d; padding: 6px 10px;
  border-radius: 6px; font-size: 12px; margin: 6px 0; font-weight: 600; }}
.section-h {{ margin: 26px 0 12px; font-size: 18px; }}
"""
