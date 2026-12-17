"""Self-hosted GitHub metrics dashboard.

Built from the same single GraphQL response as the arcade, so the profile does
not depend on third-party stats services (which are frequently rate-limited).
Every number shown is computed from real API data.

Panels
------
* Summary tiles: contributions, current streak (ring), longest streak, profile.
* Contribution profile: a six-axis spider chart of the calendar (consistency,
  streak, last 30 days, volume, weekly coverage, weekends), with the year's
  commits, pull requests, issues and code reviews listed beneath it.
* Contributions calendar in 3D: the real calendar as isometric towers.
* Contributions per weekday, the last 14 days, and languages.
"""

from __future__ import annotations

import math
from datetime import date, datetime, timezone
from xml.sax.saxutils import escape

from .contribution_data import Metrics, Profile
from .themes import FONT_MONO, FONT_SANS, Theme

WIDTH = 880
HEIGHT = 520
WEEKDAYS = ("Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat")


def _plural(n: int, word: str) -> str:
    return f"{n:,} {word}{'' if n == 1 else 's'}"


def _span(span: tuple[date, date] | None) -> str:
    if not span:
        return "no streak yet"
    a, b = span
    return f"{a:%d %b}" if a == b else f"{a:%d %b} – {b:%d %b}"


def _since(created: date | None, today: date) -> str:
    if not created:
        return ""
    days = (today - created).days
    if days < 14:
        return f"joined GitHub {_plural(max(days, 0), 'day')} ago"
    if days < 60:
        return f"joined GitHub {_plural(days // 7, 'week')} ago"
    if days < 730:
        return f"joined GitHub {_plural(days // 30, 'month')} ago"
    return f"joined GitHub {_plural(days // 365, 'year')} ago"


def _shade(hex_colour: str, factor: float) -> str:
    """Darken (factor < 1) or lighten (factor > 1) a #rrggbb colour."""
    h = hex_colour.lstrip("#")
    rgb = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    if factor < 1:
        rgb = [round(c * factor) for c in rgb]
    else:
        rgb = [round(c + (255 - c) * (factor - 1)) for c in rgb]
    return "#" + "".join(f"{max(0, min(255, c)):02x}" for c in rgb)


def _panel(a, x: float, y: float, w: float, h: float, title: str, theme: Theme, note: str = "") -> None:
    a(f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{h}" rx="10" fill="{theme.surface}" stroke="{theme.border}"/>')
    a(f'<text x="{x + 16:.1f}" y="{y + 22}" class="m" font-size="9.5" letter-spacing="1.4" fill="{theme.muted}">'
      f'{escape(title)}</text>')
    if note:
        a(f'<text x="{x + w - 16:.1f}" y="{y + 22}" text-anchor="end" class="s" font-size="10.5" '
          f'fill="{theme.faint}">{escape(note)}</text>')


# --------------------------------------------------------------------------- radar

def profile_axes(profile: Profile, metrics: Metrics) -> list[tuple[str, float, str]]:
    """Six shares (0..1) that describe the contribution calendar, with a short detail each.

    Every value is computed from the real calendar: how many days, weeks and weekends had
    activity, how long the current streak is, how active the last 30 days were, and the
    year's volume against 1,000 contributions.
    """
    days = profile.calendar.days
    n = max(len(days), 1)
    weeks = [w for w in profile.calendar.weeks if w]
    active_weeks = sum(1 for w in weeks if any(d.count for d in w))
    last30 = days[-30:]
    weekend = [d for d in days if d.weekday in (0, 6)]
    weekend_active = sum(1 for d in weekend if d.count)
    return [
        ("Consistency", metrics.active_days / n, f"{metrics.active_days:,} of {n:,} days"),
        ("Streak", min(1.0, metrics.current_streak / n), f"{metrics.current_streak:,} days running"),
        ("Last 30 days", sum(1 for d in last30 if d.count) / max(len(last30), 1),
         f"{sum(1 for d in last30 if d.count)} of {len(last30)} days"),
        ("Volume", min(1.0, metrics.total / 1000), f"{metrics.total:,} this year"),
        ("Weekly", active_weeks / max(len(weeks), 1), f"{active_weeks} of {len(weeks)} weeks"),
        ("Weekends", weekend_active / max(len(weekend), 1), f"{weekend_active} of {len(weekend)} days"),
    ]


def radar(a, cx: float, cy: float, r: float, profile: Profile, metrics: Metrics, theme: Theme) -> None:
    """Six-axis spider chart of the contribution profile (see ``profile_axes``)."""
    axes = profile_axes(profile, metrics)
    angs = [-90 + 60 * i for i in range(len(axes))]
    for ring in (1 / 3, 2 / 3, 1):
        pts = " ".join(f"{cx + r * ring * math.cos(math.radians(g)):.1f},{cy + r * ring * math.sin(math.radians(g)):.1f}"
                       for g in angs)
        a(f'<polygon points="{pts}" fill="none" stroke="{theme.border}" stroke-dasharray="{"0" if ring == 1 else "2 3"}"/>')
    for g in angs:
        a(f'<line x1="{cx}" y1="{cy}" x2="{cx + r * math.cos(math.radians(g)):.1f}" '
          f'y2="{cy + r * math.sin(math.radians(g)):.1f}" stroke="{theme.border}"/>')
    if any(v for _, v, _ in axes):
        pts = [(cx + r * max(v, 0.04) * math.cos(math.radians(g)), cy + r * max(v, 0.04) * math.sin(math.radians(g)))
               for (_, v, _), g in zip(axes, angs)]
        poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        a(f'<polygon points="{poly}" fill="{theme.accent}" fill-opacity=".25" stroke="{theme.accent}" '
          f'stroke-width="2" stroke-linejoin="round"/>')
        for x, y in pts:
            a(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.6" fill="{theme.accent}"/>')
    for (name, v, _), g in zip(axes, angs):
        c, sn = math.cos(math.radians(g)), math.sin(math.radians(g))
        lx, ly = cx + (r + 10) * c, cy + (r + 10) * sn
        anchor = "middle" if abs(c) < 0.2 else ("start" if c > 0 else "end")
        dy = -16 if sn < -0.9 else (8 if sn > 0.9 else -2)
        a(f'<text x="{lx:.1f}" y="{ly + dy:.1f}" text-anchor="{anchor}" class="s" font-size="11.5" font-weight="700" '
          f'fill="{theme.text}">{round(100 * v)}%</text>')
        a(f'<text x="{lx:.1f}" y="{ly + dy + 12:.1f}" text-anchor="{anchor}" class="s" font-size="9.5" '
          f'fill="{theme.muted}">{escape(name)}</text>')


# --------------------------------------------------------------------------- 3D calendar

# Projection: weeks run right and slightly down, weekdays run left and down (a low 3D angle).
COL_VEC = (8.2, 2.1)
ROW_VEC = (-4.4, 3.4)
TOWER = 36


def iso_extent(n_weeks: int) -> tuple[float, float, float]:
    """(width, height, x offset of the first column) of the calendar strip, without towers."""
    w = n_weeks * COL_VEC[0] - 7 * ROW_VEC[0]
    h = n_weeks * COL_VEC[1] + 7 * ROW_VEC[1]
    return w, h, -7 * ROW_VEC[0]


def isometric(a, ox: float, oy: float, profile: Profile, theme: Theme, tall: float = TOWER) -> None:
    """The real contribution calendar as 3D towers: taller tower, more contributions that day."""
    cal = profile.calendar
    peak = max((d.count for d in cal.days), default=0)
    cells = [(c, d) for c, week in enumerate(cal.weeks) for d in week]
    cells.sort(key=lambda t: (t[0] * COL_VEC[1] + t[1].weekday * ROW_VEC[1], t[0]))  # back to front

    def p(c: float, r: float, z: float = 0.0) -> str:
        return f"{ox + c * COL_VEC[0] + r * ROW_VEC[0]:.1f},{oy + c * COL_VEC[1] + r * ROW_VEC[1] - z:.1f}"

    for c, d in cells:
        r = d.weekday
        top = theme.levels[d.level]
        h = 0.0 if d.count == 0 or not peak else 3 + tall * (d.count / peak)
        if h:
            # front face (towards the viewer) and right face
            a(f'<polygon points="{p(c, r + 1)} {p(c + 1, r + 1)} {p(c + 1, r + 1, h)} {p(c, r + 1, h)}" '
              f'fill="{_shade(top, .62)}"/>')
            a(f'<polygon points="{p(c + 1, r)} {p(c + 1, r + 1)} {p(c + 1, r + 1, h)} {p(c + 1, r, h)}" '
              f'fill="{_shade(top, .8)}"/>')
        a(f'<polygon points="{p(c, r, h)} {p(c + 1, r, h)} {p(c + 1, r + 1, h)} {p(c, r + 1, h)}" fill="{top}" '
          f'stroke="{theme.surface}" stroke-width=".4"/>')


# --------------------------------------------------------------------------- dashboard

def render_stats(profile: Profile, metrics: Metrics, theme: Theme, generated: datetime | None = None) -> str:
    generated = generated or datetime.now(timezone.utc)
    W, H = WIDTH, HEIGHT
    out: list[str] = []
    a = out.append
    a(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
        f'aria-labelledby="t"><title id="t">GitHub metrics for {escape(profile.login)}: '
        f'{metrics.total:,} contributions in the last year, current streak {metrics.current_streak} days, '
        f'longest streak {metrics.longest_streak} days</title>'
    )
    a(f"<style>.m{{font-family:{FONT_MONO}}}.s{{font-family:{FONT_SANS}}}</style>")
    a(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="14" fill="{theme.background}" stroke="{theme.border}"/>')

    # Header -------------------------------------------------------------------------
    a(f'<text x="28" y="36" class="m" font-size="11.5" font-weight="700" letter-spacing="2.4" fill="{theme.text}">'
      f'GITHUB <tspan fill="{theme.accent}">METRICS</tspan></text>')
    bits = [f"@{profile.login}", _since(profile.created, generated.date()),
            _plural(profile.followers, "follower"), f"{profile.following:,} following"]
    a(f'<text x="182" y="36" class="s" font-size="11" fill="{theme.muted}">'
      f'{escape("  ·  ".join(b for b in bits if b))}</text>')
    a(f'<text x="{W - 28}" y="36" text-anchor="end" class="s" font-size="11" fill="{theme.faint}">'
      f'updated {generated:%d %b %Y}</text>')

    # Summary tiles --------------------------------------------------------------------
    first, last = profile.calendar.days[0].date, profile.calendar.days[-1].date
    tw, gap, ty, th = (W - 56 - 3 * 14) / 4, 14, 54, 86
    tiles = (
        (f"{metrics.total:,}", "CONTRIBUTIONS", f"{first:%d %b %Y} – {last:%d %b %Y}"),
        (f"{metrics.current_streak}", "CURRENT STREAK", _span(metrics.current_span)),
        (f"{metrics.longest_streak}", "LONGEST STREAK", _span(metrics.longest_span)),
        (f"{profile.public_repos}", "PUBLIC REPOS",
         f"{_plural(profile.stars, 'star')} · contributed to {profile.contributed_repos}"),
    )
    for i, (value, label, sub) in enumerate(tiles):
        x = 28 + i * (tw + gap)
        a(f'<rect x="{x:.1f}" y="{ty}" width="{tw:.1f}" height="{th}" rx="10" fill="{theme.surface}" stroke="{theme.border}"/>')
        a(f'<text x="{x + 16:.1f}" y="{ty + 24}" class="m" font-size="9.5" letter-spacing="1.4" '
          f'fill="{theme.muted}">{label}</text>')
        a(f'<text x="{x + 16:.1f}" y="{ty + 56}" class="s" font-size="28" font-weight="700" fill="{theme.text}">'
          f'{escape(value)}</text>')
        a(f'<text x="{x + 16:.1f}" y="{ty + 75}" class="s" font-size="10.5" fill="{theme.faint}">{escape(sub)}</text>')
        if label == "CURRENT STREAK":
            # Ring: how close the current streak is to the longest one.
            rcx, rcy, rr = x + tw - 36, ty + 47, 19
            frac = 0 if not metrics.longest_streak else metrics.current_streak / metrics.longest_streak
            circ = 2 * math.pi * rr
            a(f'<circle cx="{rcx:.1f}" cy="{rcy}" r="{rr}" fill="none" stroke="{theme.border}" stroke-width="5"/>')
            if frac:
                a(f'<circle cx="{rcx:.1f}" cy="{rcy}" r="{rr}" fill="none" stroke="{theme.accent}" stroke-width="5" '
                  f'stroke-linecap="round" stroke-dasharray="{circ * frac:.1f} {circ:.1f}" '
                  f'transform="rotate(-90 {rcx:.1f} {rcy})"/>')
            # Flame for an active streak.
            colour = theme.accent if metrics.current_streak else theme.faint
            a(f'<path transform="translate({rcx - 5:.1f} {rcy - 7})" d="M5 0C6 3 10 5 10 9a5 5 0 0 1-10 0c0-2 1-3 2-4 '
              f'0 2 1 3 2 3 0-3-1-5 1-8Z" fill="{colour}"/>')

    # Activity overview (radar) + 3D calendar -----------------------------------------
    py, ph = 154, 220
    lw = 300
    _panel(a, 28, py, lw, ph, "CONTRIBUTION PROFILE", theme)
    radar(a, 28 + lw / 2, py + 114, 47, profile, metrics, theme)
    if not metrics.total:
        a(f'<text x="{28 + lw / 2}" y="{py + 116}" text-anchor="middle" class="s" font-size="10.5" '
          f'fill="{theme.faint}">Fills in as you commit.</text>')
    mix = profile.activity
    a(f'<text x="{28 + lw / 2}" y="{py + ph - 12}" text-anchor="middle" class="s" font-size="9.5" fill="{theme.faint}">'
      f'Commits · {mix.commits:,}  ·  Pull requests · {mix.pull_requests:,}  ·  Issues · {mix.issues:,}  ·  '
      f'Code review · {mix.reviews:,}</text>')

    rx, rw = 28 + lw + 14, W - 28 - (28 + lw + 14)
    note = _plural(metrics.active_days, "active day")
    if metrics.best_day:
        note += f" · tallest {metrics.best_day.count:,} on {metrics.best_day.date:%d %b}"
    _panel(a, rx, py, rw, ph, "CONTRIBUTIONS CALENDAR · 3D", theme, note)
    iw, ih, x_off = iso_extent(len(profile.calendar.weeks))
    top_room = py + 30 + TOWER + 4
    isometric(a, rx + (rw - iw) / 2 + x_off, top_room + (py + ph - 12 - top_room - ih) / 2, profile, theme)

    # Weekday bars ------------------------------------------------------------------------
    by, bh = py + ph + 14, 118
    _panel(a, 28, by, lw, bh, "CONTRIBUTIONS PER WEEKDAY", theme)
    peak = max(metrics.weekday_totals) or 1
    slot = (lw - 32) / 7
    base = by + bh - 24
    for i, v in enumerate(metrics.weekday_totals):
        x = 28 + 16 + i * slot + slot / 2
        h = 0 if not v else max(3, 52 * v / peak)
        fill = theme.accent if v == peak and v else theme.levels[3]
        a(f'<rect x="{x - 7:.1f}" y="{base - h:.1f}" width="14" height="{max(h, 2):.1f}" rx="3" '
          f'fill="{fill if v else theme.border}"/>')
        if v:
            a(f'<text x="{x:.1f}" y="{base - h - 5:.1f}" text-anchor="middle" class="s" font-size="10" '
              f'fill="{theme.muted}">{v:,}</text>')
        a(f'<text x="{x:.1f}" y="{base + 15}" text-anchor="middle" class="s" font-size="10" '
          f'fill="{theme.faint}">{WEEKDAYS[i]}</text>')

    # Last 14 days + languages -------------------------------------------------------------
    _panel(a, rx, by, rw, bh, "LAST 14 DAYS", theme, f"{sum(d.count for d in metrics.recent):,} contributions")
    cell, cgap = 14, 4
    for i, d in enumerate(metrics.recent):
        x = rx + 16 + i * (cell + cgap)
        a(f'<rect x="{x}" y="{by + 34}" width="{cell}" height="{cell}" rx="3" fill="{theme.levels[d.level]}"/>')
    a(f'<text x="{rx + 16 + 14 * (cell + cgap) + 6}" y="{by + 45}" class="s" font-size="10.5" fill="{theme.faint}">'
      f'{metrics.recent[0].date:%d %b} – {metrics.recent[-1].date:%d %b}</text>' if metrics.recent else "")

    ly = by + 66
    a(f'<text x="{rx + 16}" y="{ly}" class="m" font-size="9.5" letter-spacing="1.4" fill="{theme.muted}">'
      f'LANGUAGES · PUBLIC REPOS</text>')
    langs = profile.languages[:4]
    total = sum(l.size for l in profile.languages)
    if not langs or not total:
        a(f'<text x="{rx + 16}" y="{ly + 22}" class="s" font-size="11" fill="{theme.faint}">'
          f'Appears once your public repositories contain code (this profile repository is not counted).</text>')
    else:
        bx, bw = rx + 16, rw - 32
        a(f'<clipPath id="lb"><rect x="{bx}" y="{ly + 9}" width="{bw}" height="7" rx="3.5"/></clipPath><g clip-path="url(#lb)">')
        x = bx
        other = total
        for l in langs:
            w = bw * l.size / total
            a(f'<rect x="{x:.1f}" y="{ly + 9}" width="{w + .5:.1f}" height="7" fill="{escape(l.color)}"/>')
            x += w
            other -= l.size
        if other > 0:
            a(f'<rect x="{x:.1f}" y="{ly + 9}" width="{bx + bw - x:.1f}" height="7" fill="{theme.faint}"/>')
        a("</g>")
        for i, l in enumerate(langs):
            tx = bx + i * (bw / 4)
            pct = 100 * l.size / total
            name = l.name if len(l.name) <= 11 else l.name[:10] + "…"
            a(f'<circle cx="{tx + 4:.1f}" cy="{ly + 30.5}" r="3.5" fill="{escape(l.color)}"/>')
            a(f'<text x="{tx + 12:.1f}" y="{ly + 34}" class="s" font-size="11" fill="{theme.text}">{escape(name)} '
              f'<tspan fill="{theme.faint}">{pct:.0f}%</tspan></text>')

    if profile.activity.private:
        a(f'<text x="28" y="{H - 12}" class="s" font-size="10" fill="{theme.faint}">'
          f'Includes {_plural(profile.activity.private, "private contribution")} (counts only).</text>')
    a("</svg>")
    return "".join(out)
