"""Live "Trophies & momentum" card.

Two ideas common on profile READMEs, self-hosted instead of relying on outside services:

* Trophies: each ranks a real number from the GitHub API (C, B, A, S, SS) and shows
  progress to the next rank, so the card doubles as a set of goals. A trophy that is
  not earned yet is shown locked, with what unlocks it.
* Momentum: contributions per day over the last 31 days as a line graph with a
  filled area, like the popular "activity graph" cards.
"""

from __future__ import annotations

from datetime import datetime, timezone
from xml.sax.saxutils import escape

from .contribution_data import Metrics, Profile
from .themes import FONT_MONO, FONT_SANS, Theme

WIDTH = 880
RANKS = ("C", "B", "A", "S", "SS")
DAYS = 31


def rank(value: int, thresholds: tuple[int, ...]) -> int:
    """Index into RANKS of the highest threshold reached, or -1 when none is."""
    r = -1
    for i, cut in enumerate(thresholds):
        if value >= cut:
            r = i
    return r


# (title, unit for the hint, thresholds C..SS)
TROPHIES = (
    ("Contributions", "contributions", (10, 100, 500, 1000, 2000)),
    ("Commits", "commits", (10, 50, 200, 500, 1000)),
    ("Active days", "active days", (7, 30, 100, 200, 300)),
    ("Longest streak", "days", (3, 7, 14, 30, 100)),
    ("Repositories", "repositories", (1, 5, 10, 20, 50)),
    ("Stars", "stars", (1, 10, 30, 100, 500)),
    ("Pull requests", "pull requests", (1, 10, 25, 50, 100)),  # "1 pull request to unlock"
    ("Followers", "followers", (1, 10, 30, 100, 500)),
)


def trophies(profile: Profile, metrics: Metrics) -> list[tuple[str, int, int, str]]:
    """(title, value, rank index or -1, hint) for each trophy."""
    values = {
        "Contributions": metrics.total,
        "Commits": profile.activity.commits,
        "Active days": metrics.active_days,
        "Longest streak": metrics.longest_streak,
        "Repositories": profile.public_repos,
        "Stars": profile.stars,
        "Pull requests": profile.activity.pull_requests,
        "Followers": profile.followers,
    }
    out = []
    for title, unit, cuts in TROPHIES:
        v = values[title]
        r = rank(v, cuts)
        if r < 0:
            need = cuts[0]
            word = unit[:-1] if need == 1 and unit.endswith("s") else unit
            hint = f"{need:,} {word} to unlock"
        elif r == len(cuts) - 1:
            hint = "top rank"
        else:
            hint = f"next: {RANKS[r + 1]} at {cuts[r + 1]:,}"
        out.append((title, v, r, hint))
    return out


def _progress(value: int, r: int, cuts: tuple[int, ...]) -> float:
    if r == len(cuts) - 1:
        return 1.0
    lo = cuts[r] if r >= 0 else 0
    hi = cuts[r + 1]
    return max(0.0, min(1.0, (value - lo) / (hi - lo)))


def _cup(a, x: float, y: float, fill: str, stroke: str, locked: bool) -> None:
    a(f'<g transform="translate({x:.1f} {y:.1f})" fill="none" stroke="{stroke}" stroke-width="1.8" '
      f'stroke-linejoin="round" stroke-linecap="round">'
      f'<path d="M6 0h16v8a8 8 0 0 1-16 0zM6 3H1v3a5 5 0 0 0 5 5M22 3h5v3a5 5 0 0 1-5 5M14 16v5M9 25h10M11 21h6v4h-6z"/>'
      + ("" if locked else f'<path d="M7.8 1.6h12.4v6.4a6.2 6.2 0 0 1-12.4 0z" fill="{fill}" stroke="none"/>')
      + "</g>")
    if locked:  # small padlock
        a(f'<g transform="translate({x + 9:.1f} {y + 3:.1f})" fill="none" stroke="{stroke}" stroke-width="1.4">'
          f'<rect x="0" y="4" width="10" height="7" rx="1.5"/><path d="M2.5 4V2.5a2.5 2.5 0 0 1 5 0V4"/></g>')


def render_highlights(profile: Profile, metrics: Metrics, theme: Theme, generated: datetime | None = None) -> str:
    now = generated or datetime.now(timezone.utc)
    W = WIDTH
    tr = trophies(profile, metrics)
    cuts = {t: c for t, _, c in TROPHIES}
    days = profile.calendar.days[-DAYS:]
    cols, gap, th = 4, 12, 104
    rows = -(-len(tr) // cols)
    ty = 54
    gy = ty + rows * th + (rows - 1) * gap + 14
    gh = 170
    H = gy + gh + 22
    out: list[str] = []
    a = out.append
    earned = sum(1 for *_, r, _ in [(t, v, r, h) for t, v, r, h in tr] if r >= 0)
    a(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
      f'aria-labelledby="t"><title id="t">GitHub trophies for {escape(profile.login)}: '
      + "; ".join(f"{t} {v:,} ({'rank ' + RANKS[r] if r >= 0 else 'locked'})" for t, v, r, _ in tr)
      + f". Contributions over the last {DAYS} days: {sum(d.count for d in days):,}.</title>")
    a(f"<style>.m{{font-family:{FONT_MONO}}}.s{{font-family:{FONT_SANS}}}</style>")
    a(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="14" fill="{theme.background}" stroke="{theme.border}"/>')
    a(f'<text x="28" y="36" class="m" font-size="11.5" font-weight="700" letter-spacing="2.4" fill="{theme.text}">'
      f'TROPHIES <tspan fill="{theme.accent}">&amp; MOMENTUM</tspan></text>')
    a(f'<text x="{W - 28}" y="36" text-anchor="end" class="s" font-size="11" fill="{theme.faint}">'
      f'{earned} of {len(tr)} unlocked · ranks C → B → A → S → SS · updated {now:%d %b %Y}</text>')

    # Trophies ----------------------------------------------------------------------------
    rank_fill = (theme.levels[2], theme.levels[3], theme.accent, theme.pacman, theme.pellet)
    tw = (W - 56 - (cols - 1) * gap) / cols
    for i, (title, value, r, hint) in enumerate(tr):
        x = 28 + (i % cols) * (tw + gap)
        y = ty + (i // cols) * (th + gap)
        locked = r < 0
        fill = theme.faint if locked else rank_fill[r]
        a(f'<rect x="{x:.1f}" y="{y}" width="{tw:.1f}" height="{th}" rx="12" fill="{theme.surface}" stroke="{theme.border}"/>')
        _cup(a, x + 16, y + 18, fill, fill, locked)
        badge = "–" if locked else RANKS[r]
        bw = 30 if len(badge) > 1 else 24
        a(f'<rect x="{x + tw - 16 - bw:.1f}" y="{y + 14}" width="{bw}" height="20" rx="6" '
          f'fill="{theme.background}" stroke="{fill}"/>')
        a(f'<text x="{x + tw - 16 - bw / 2:.1f}" y="{y + 28.5}" text-anchor="middle" class="m" font-size="11.5" '
          f'font-weight="800" fill="{fill}">{badge}</text>')
        a(f'<text x="{x + 56:.1f}" y="{y + 30}" class="s" font-size="20" font-weight="800" '
          f'fill="{theme.text if not locked else theme.muted}">{value:,}</text>')
        a(f'<text x="{x + 56:.1f}" y="{y + 46}" class="s" font-size="11" font-weight="600" fill="{theme.muted}">'
          f'{escape(title)}</text>')
        bx, bwid, by = x + 16, tw - 32, y + 66
        a(f'<rect x="{bx:.1f}" y="{by}" width="{bwid:.1f}" height="5" rx="2.5" fill="{theme.border}"/>')
        frac = _progress(value, r, cuts[title])
        if frac > 0:
            a(f'<rect x="{bx:.1f}" y="{by}" width="{max(5, bwid * frac):.1f}" height="5" rx="2.5" '
              f'fill="{theme.accent if not locked else theme.faint}"/>')
        a(f'<text x="{bx:.1f}" y="{by + 22}" class="s" font-size="10" fill="{theme.faint}">{escape(hint)}</text>')

    # Momentum: last 31 days ----------------------------------------------------------------
    a(f'<rect x="28" y="{gy}" width="{W - 56}" height="{gh}" rx="10" fill="{theme.surface}" stroke="{theme.border}"/>')
    total = sum(d.count for d in days)
    a(f'<text x="44" y="{gy + 22}" class="m" font-size="9.5" letter-spacing="1.4" fill="{theme.muted}">'
      f'CONTRIBUTIONS · LAST {DAYS} DAYS</text>')
    a(f'<text x="{W - 44}" y="{gy + 22}" text-anchor="end" class="s" font-size="10.5" fill="{theme.faint}">'
      f'{total:,} contributions · {sum(1 for d in days if d.count)} active days</text>')
    x0, x1 = 64, W - 48
    y0, y1 = gy + 46, gy + gh - 30
    peak = max((d.count for d in days), default=0)
    top = max(peak, 3)
    for k in range(1, 4):
        val = top * k / 3
        yy = y1 - (y1 - y0) * k / 3
        a(f'<line x1="{x0}" y1="{yy:.1f}" x2="{x1}" y2="{yy:.1f}" stroke="{theme.border}" stroke-dasharray="2 4"/>')
        a(f'<text x="{x0 - 8}" y="{yy + 3.5:.1f}" text-anchor="end" class="s" font-size="9.5" fill="{theme.faint}">'
          f'{val:.0f}</text>')
    a(f'<line x1="{x0}" y1="{y1}" x2="{x1}" y2="{y1}" stroke="{theme.border}"/>')
    if days:
        step = (x1 - x0) / max(len(days) - 1, 1)
        pts = [(x0 + i * step, y1 - (y1 - y0) * d.count / top) for i, d in enumerate(days)]
        line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        a(f'<defs><linearGradient id="mg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{theme.accent}" '
          f'stop-opacity=".35"/><stop offset="1" stop-color="{theme.accent}" stop-opacity="0"/></linearGradient></defs>')
        a(f'<polygon points="{x0},{y1} {line} {pts[-1][0]:.1f},{y1}" fill="url(#mg)"/>')
        a(f'<polyline points="{line}" fill="none" stroke="{theme.accent}" stroke-width="2" stroke-linejoin="round" '
          f'stroke-linecap="round"/>')
        shown_peak = False
        for (x, y), d in zip(pts, days):
            if d.count:
                a(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{theme.background}" stroke="{theme.accent}" stroke-width="2"/>')
                if d.count == peak and not shown_peak:
                    shown_peak = True
                    a(f'<text x="{x:.1f}" y="{y - 9:.1f}" text-anchor="middle" class="s" font-size="10" '
                      f'font-weight="700" fill="{theme.text}">{d.count}</text>')
        for i, d in enumerate(days):
            if i % 5 == 0 or i == len(days) - 1:
                a(f'<text x="{x0 + i * step:.1f}" y="{y1 + 16}" text-anchor="middle" class="s" font-size="9.5" '
                  f'fill="{theme.faint}">{d.date:%d %b}</text>')
    if not total:
        a(f'<text x="{W / 2}" y="{(y0 + y1) / 2:.1f}" text-anchor="middle" class="s" font-size="11.5" '
          f'fill="{theme.faint}">No contributions in the last {DAYS} days yet.</text>')
    a("</svg>")
    return "".join(out)
