"""Self-hosted GitHub metrics dashboard.

Built from the same single GraphQL response as the arcade, so the profile does
not depend on third-party stats services (which are frequently rate-limited).
Every number shown is computed from real API data, except the skill profile,
which is a self-assessment and is labelled as one.

Panels
------
* Summary tiles: contributions, current streak (ring), longest streak, profile.
* Skill profile: a five-axis spider chart of skills from the resume with
  self-rated levels (``SKILL_PROFILE`` in config.py), labelled as self-rated.
* Contributions calendar in 3D: the real calendar as isometric towers.
* Contributions per weekday, the last 14 days, and languages.
"""

from __future__ import annotations

import math
from datetime import date, datetime, timezone
from xml.sax.saxutils import escape

from .config import SKILL_PROFILE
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


def _panel(
    a,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    theme: Theme,
    note: str = "",
) -> None:
    a(
        f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{h}" '
        f'rx="10" fill="{theme.surface}" stroke="{theme.border}"/>'
    )
    a(
        f'<text x="{x + 16:.1f}" y="{y + 22}" class="m" font-size="9.5" '
        f'letter-spacing="1.4" fill="{theme.muted}">{escape(title)}</text>'
    )
    if note:
        a(
            f'<text x="{x + w - 16:.1f}" y="{y + 22}" text-anchor="end" '
            f'class="s" font-size="10.5" fill="{theme.faint}">'
            f'{escape(note)}</text>'
        )


# --------------------------------------------------------------------------- radar

def profile_axes(profile: Profile, metrics: Metrics) -> list[tuple[str, float, str]]:
    """Return the five configured skills and their self-rated levels (0..1).

    Skill values come from ``SKILL_PROFILE`` in config.py. They are a
    self-assessment, not GitHub activity data.
    """
    return [
        (name, max(0, min(level, 100)) / 100, "self-rated")
        for name, level in SKILL_PROFILE
    ]


def radar(
    a,
    cx: float,
    cy: float,
    r: float,
    profile: Profile,
    metrics: Metrics,
    theme: Theme,
) -> None:
    """Five-axis spider chart with five 20%-step polygon gridlines.

    The five grid rings represent 20%, 40%, 60%, 80% and 100%.
    No numeric labels are drawn inside the radar.
    """
    axes = profile_axes(profile, metrics)

    if not axes:
        return

    axis_count = len(axes)
    angs = [-90 + (360 / axis_count) * i for i in range(axis_count)]

    # Five solid polygon gridlines: 20%, 40%, 60%, 80%, 100%.
    grid_levels = (0.20, 0.40, 0.60, 0.80, 1.00)

    for ring in grid_levels:
        points = " ".join(
            f"{cx + r * ring * math.cos(math.radians(angle)):.1f},"
            f"{cy + r * ring * math.sin(math.radians(angle)):.1f}"
            for angle in angs
        )
        a(
            f'<polygon points="{points}" fill="none" '
            f'stroke="{theme.border}" stroke-width="1" '
            f'stroke-opacity=".9"/>'
        )

    # Axis spokes from the centre to the 100% boundary.
    for angle in angs:
        x = cx + r * math.cos(math.radians(angle))
        y = cy + r * math.sin(math.radians(angle))
        a(
            f'<line x1="{cx:.1f}" y1="{cy:.1f}" '
            f'x2="{x:.1f}" y2="{y:.1f}" '
            f'stroke="{theme.border}" stroke-width="1"/>'
        )

    # Skill profile polygon and markers.
    values = [
        (cx + r * value * math.cos(math.radians(angle)),
         cy + r * value * math.sin(math.radians(angle)))
        for (_, value, _), angle in zip(axes, angs)
    ]

    if any(value for _, value, _ in axes):
        polygon = " ".join(f"{x:.1f},{y:.1f}" for x, y in values)
        a(
            f'<polygon points="{polygon}" fill="{theme.accent}" '
            f'fill-opacity=".25" stroke="{theme.accent}" '
            f'stroke-width="2" stroke-linejoin="round"/>'
        )
        for x, y in values:
            a(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.8" '
                f'fill="{theme.accent}"/>'
            )

    # Labels are kept outside the chart. The small vertical adjustments
    # keep the top and bottom labels clear of the radar boundary.
    for (name, value, _), angle in zip(axes, angs):
        radians = math.radians(angle)
        cos_angle = math.cos(radians)
        sin_angle = math.sin(radians)

        label_radius = r + 11
        lx = cx + label_radius * cos_angle
        ly = cy + label_radius * sin_angle

        anchor = (
            "middle"
            if abs(cos_angle) < 0.2
            else ("start" if cos_angle > 0 else "end")
        )

        percent_dy = -15 if sin_angle < -0.9 else (9 if sin_angle > 0.9 else -3)

        a(
            f'<text x="{lx:.1f}" y="{ly + percent_dy:.1f}" '
            f'text-anchor="{anchor}" class="s" font-size="11.5" '
            f'font-weight="700" fill="{theme.text}">'
            f'{round(100 * value)}%</text>'
        )
        a(
            f'<text x="{lx:.1f}" y="{ly + percent_dy + 12:.1f}" '
            f'text-anchor="{anchor}" class="s" font-size="9.5" '
            f'fill="{theme.muted}">{escape(name)}</text>'
        )


# --------------------------------------------------------------------------- 3D calendar

# Projection: weeks run right and slightly down, weekdays run left and down
# (a low 3D angle).
COL_VEC = (8.2, 2.1)
ROW_VEC = (-4.4, 3.4)
TOWER = 36


def iso_extent(n_weeks: int) -> tuple[float, float, float]:
    """Return calendar strip width, height and first-column x offset."""
    w = n_weeks * COL_VEC[0] - 7 * ROW_VEC[0]
    h = n_weeks * COL_VEC[1] + 7 * ROW_VEC[1]
    return w, h, -7 * ROW_VEC[0]


def isometric(
    a,
    ox: float,
    oy: float,
    profile: Profile,
    theme: Theme,
    tall: float = TOWER,
) -> None:
    """Render the real contribution calendar as 3D towers."""
    cal = profile.calendar
    peak = max((day.count for day in cal.days), default=0)
    cells = [(column, day) for column, week in enumerate(cal.weeks) for day in week]
    cells.sort(
        key=lambda item: (
            item[0] * COL_VEC[1] + item[1].weekday * ROW_VEC[1],
            item[0],
        )
    )

    def p(column: float, row: float, z: float = 0.0) -> str:
        return (
            f"{ox + column * COL_VEC[0] + row * ROW_VEC[0]:.1f},"
            f"{oy + column * COL_VEC[1] + row * ROW_VEC[1] - z:.1f}"
        )

    for column, day in cells:
        row = day.weekday
        top = theme.levels[day.level]
        height = 0.0 if day.count == 0 or not peak else 3 + tall * (day.count / peak)

        if height:
            # Front face (towards the viewer) and right face.
            a(
                f'<polygon points="{p(column, row + 1)} '
                f'{p(column + 1, row + 1)} '
                f'{p(column + 1, row + 1, height)} '
                f'{p(column, row + 1, height)}" '
                f'fill="{_shade(top, .62)}"/>'
            )
            a(
                f'<polygon points="{p(column + 1, row)} '
                f'{p(column + 1, row + 1)} '
                f'{p(column + 1, row + 1, height)} '
                f'{p(column + 1, row, height)}" '
                f'fill="{_shade(top, .8)}"/>'
            )

        a(
            f'<polygon points="{p(column, row, height)} '
            f'{p(column + 1, row, height)} '
            f'{p(column + 1, row + 1, height)} '
            f'{p(column, row + 1, height)}" fill="{top}" '
            f'stroke="{theme.surface}" stroke-width=".4"/>'
        )


# --------------------------------------------------------------------------- dashboard

def render_stats(
    profile: Profile,
    metrics: Metrics,
    theme: Theme,
    generated: datetime | None = None,
) -> str:
    generated = generated or datetime.now(timezone.utc)
    W, H = WIDTH, HEIGHT
    out: list[str] = []
    a = out.append

    a(
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
        f'aria-labelledby="t"><title id="t">GitHub metrics for '
        f'{escape(profile.login)}: {metrics.total:,} contributions in the '
        f'last year, current streak {metrics.current_streak} days, '
        f'longest streak {metrics.longest_streak} days</title>'
    )
    a(f"<style>.m{{font-family:{FONT_MONO}}}.s{{font-family:{FONT_SANS}}}</style>")
    a(
        f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" '
        f'rx="14" fill="{theme.background}" stroke="{theme.border}"/>'
    )

    # Header -------------------------------------------------------------------------
    a(
        f'<text x="28" y="36" class="m" font-size="11.5" font-weight="700" '
        f'letter-spacing="2.4" fill="{theme.text}">'
        f'GITHUB <tspan fill="{theme.accent}">METRICS</tspan></text>'
    )
    bits = [
        f"@{profile.login}",
        _since(profile.created, generated.date()),
        _plural(profile.followers, "follower"),
        f"{profile.following:,} following",
    ]
    a(
        f'<text x="182" y="36" class="s" font-size="11" fill="{theme.muted}">'
        f'{escape("  ·  ".join(bit for bit in bits if bit))}</text>'
    )
    a(
        f'<text x="{W - 28}" y="36" text-anchor="end" class="s" '
        f'font-size="11" fill="{theme.faint}">'
        f'updated {generated:%d %b %Y}</text>'
    )

    # Summary tiles --------------------------------------------------------------------
    first, last = profile.calendar.days[0].date, profile.calendar.days[-1].date
    tw, gap, ty, th = (W - 56 - 3 * 14) / 4, 14, 54, 86
    tiles = (
        (f"{metrics.total:,}", "CONTRIBUTIONS", f"{first:%d %b %Y} – {last:%d %b %Y}"),
        (f"{metrics.current_streak}", "CURRENT STREAK", _span(metrics.current_span)),
        (f"{metrics.longest_streak}", "LONGEST STREAK", _span(metrics.longest_span)),
        (
            f"{profile.public_repos}",
            "PUBLIC REPOS",
            f"{_plural(profile.stars, 'star')} · contributed to {profile.contributed_repos}",
        ),
    )

    for i, (value, label, sub) in enumerate(tiles):
        x = 28 + i * (tw + gap)
        a(
            f'<rect x="{x:.1f}" y="{ty}" width="{tw:.1f}" height="{th}" '
            f'rx="10" fill="{theme.surface}" stroke="{theme.border}"/>'
        )
        a(
            f'<text x="{x + 16:.1f}" y="{ty + 24}" class="m" '
            f'font-size="9.5" letter-spacing="1.4" fill="{theme.muted}">'
            f'{label}</text>'
        )
        a(
            f'<text x="{x + 16:.1f}" y="{ty + 56}" class="s" '
            f'font-size="28" font-weight="700" fill="{theme.text}">'
            f'{escape(value)}</text>'
        )
        a(
            f'<text x="{x + 16:.1f}" y="{ty + 75}" class="s" '
            f'font-size="10.5" fill="{theme.faint}">{escape(sub)}</text>'
        )

        if label == "CURRENT STREAK":
            # Ring: how close the current streak is to the longest one.
            rcx, rcy, rr = x + tw - 36, ty + 47, 19
            frac = (
                0
                if not metrics.longest_streak
                else metrics.current_streak / metrics.longest_streak
            )
            circ = 2 * math.pi * rr
            a(
                f'<circle cx="{rcx:.1f}" cy="{rcy}" r="{rr}" fill="none" '
                f'stroke="{theme.border}" stroke-width="5"/>'
            )
            if frac:
                a(
                    f'<circle cx="{rcx:.1f}" cy="{rcy}" r="{rr}" fill="none" '
                    f'stroke="{theme.accent}" stroke-width="5" '
                    f'stroke-linecap="round" '
                    f'stroke-dasharray="{circ * frac:.1f} {circ:.1f}" '
                    f'transform="rotate(-90 {rcx:.1f} {rcy})"/>'
                )

            # Flame for an active streak.
            colour = theme.accent if metrics.current_streak else theme.faint
            a(
                f'<path transform="translate({rcx - 5:.1f} {rcy - 7})" '
                f'd="M5 0C6 3 10 5 10 9a5 5 0 0 1-10 0c0-2 1-3 2-4 '
                f'0 2 1 3 2 3 0-3-1-5 1-8Z" fill="{colour}"/>'
            )

    # Skill profile (radar) + 3D contribution calendar -------------------------------
    py, ph = 154, 220
    lw = 300
    _panel(a, 28, py, lw, ph, "SKILL PROFILE", theme)
    radar(a, 28 + lw / 2, py + 114, 47, profile, metrics, theme)
    a(
        f'<text x="{28 + lw / 2}" y="{py + ph - 12}" '
        f'text-anchor="middle" class="s" font-size="9.5" '
        f'fill="{theme.faint}">'
        f'Self-rated proficiency  ·  skills from my resume</text>'
    )

    rx, rw = 28 + lw + 14, W - 28 - (28 + lw + 14)
    note = _plural(metrics.active_days, "active day")
    if metrics.best_day:
        note += f" · tallest {metrics.best_day.count:,} on {metrics.best_day.date:%d %b}"
    _panel(a, rx, py, rw, ph, "CONTRIBUTIONS CALENDAR · 3D", theme, note)

    iw, ih, x_off = iso_extent(len(profile.calendar.weeks))
    top_room = py + 30 + TOWER + 4
    isometric(
        a,
        rx + (rw - iw) / 2 + x_off,
        top_room + (py + ph - 12 - top_room - ih) / 2,
        profile,
        theme,
    )

    # Weekday bars ------------------------------------------------------------------------
    by, bh = py + ph + 14, 118
    _panel(a, 28, by, lw, bh, "CONTRIBUTIONS PER WEEKDAY", theme)
    peak = max(metrics.weekday_totals) or 1
    slot = (lw - 32) / 7
    base = by + bh - 24

    for i, value in enumerate(metrics.weekday_totals):
        x = 28 + 16 + i * slot + slot / 2
        bar_height = 0 if not value else max(3, 52 * value / peak)
        fill = theme.accent if value == peak and value else theme.levels[3]

        a(
            f'<rect x="{x - 7:.1f}" y="{base - bar_height:.1f}" '
            f'width="14" height="{max(bar_height, 2):.1f}" rx="3" '
            f'fill="{fill if value else theme.border}"/>'
        )
        if value:
            a(
                f'<text x="{x:.1f}" y="{base - bar_height - 5:.1f}" '
                f'text-anchor="middle" class="s" font-size="10" '
                f'fill="{theme.muted}">{value:,}</text>'
            )
        a(
            f'<text x="{x:.1f}" y="{base + 15}" text-anchor="middle" '
            f'class="s" font-size="10" fill="{theme.faint}">'
            f'{WEEKDAYS[i]}</text>'
        )

    # Last 14 days + languages -------------------------------------------------------------
    _panel(
        a,
        rx,
        by,
        rw,
        bh,
        "LAST 14 DAYS",
        theme,
        f"{sum(day.count for day in metrics.recent):,} contributions",
    )
    cell, cgap = 14, 4

    for i, day in enumerate(metrics.recent):
        x = rx + 16 + i * (cell + cgap)
        a(
            f'<rect x="{x}" y="{by + 34}" width="{cell}" height="{cell}" '
            f'rx="3" fill="{theme.levels[day.level]}"/>'
        )

    if metrics.recent:
        a(
            f'<text x="{rx + 16 + 14 * (cell + cgap) + 6}" '
            f'y="{by + 45}" class="s" font-size="10.5" '
            f'fill="{theme.faint}">'
            f'{metrics.recent[0].date:%d %b} – '
            f'{metrics.recent[-1].date:%d %b}</text>'
        )

    ly = by + 66
    a(
        f'<text x="{rx + 16}" y="{ly}" class="m" font-size="9.5" '
        f'letter-spacing="1.4" fill="{theme.muted}">'
        f'LANGUAGES · PUBLIC REPOS</text>'
    )

    langs = profile.languages[:4]
    total = sum(language.size for language in profile.languages)

    if not langs or not total:
        a(
            f'<text x="{rx + 16}" y="{ly + 22}" class="s" '
            f'font-size="11" fill="{theme.faint}">'
            f'Appears once your public repositories contain code '
            f'(this profile repository is not counted).</text>'
        )
    else:
        bx, bw = rx + 16, rw - 32
        a(
            f'<clipPath id="lb"><rect x="{bx}" y="{ly + 9}" '
            f'width="{bw}" height="7" rx="3.5"/></clipPath>'
            f'<g clip-path="url(#lb)">'
        )
        x = bx
        other = total

        for language in langs:
            width = bw * language.size / total
            a(
                f'<rect x="{x:.1f}" y="{ly + 9}" '
                f'width="{width + .5:.1f}" height="7" '
                f'fill="{escape(language.color)}"/>'
            )
            x += width
            other -= language.size

        if other > 0:
            a(
                f'<rect x="{x:.1f}" y="{ly + 9}" '
                f'width="{bx + bw - x:.1f}" height="7" '
                f'fill="{theme.faint}"/>'
            )
        a("</g>")

        for i, language in enumerate(langs):
            tx = bx + i * (bw / 4)
            pct = 100 * language.size / total
            name = language.name if len(language.name) <= 11 else language.name[:10] + "…"

            a(
                f'<circle cx="{tx + 4:.1f}" cy="{ly + 30.5}" '
                f'r="3.5" fill="{escape(language.color)}"/>'
            )
            a(
                f'<text x="{tx + 12:.1f}" y="{ly + 34}" class="s" '
                f'font-size="11" fill="{theme.text}">{escape(name)} '
                f'<tspan fill="{theme.faint}">{pct:.0f}%</tspan></text>'
            )

    if profile.activity.private:
        a(
            f'<text x="28" y="{H - 12}" class="s" font-size="10" '
            f'fill="{theme.faint}">'
            f'Includes {_plural(profile.activity.private, "private contribution")} '
            f'(counts only).</text>'
        )

    a("</svg>")
    return "".join(out)
