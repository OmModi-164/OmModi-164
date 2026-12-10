"""Self-hosted GitHub statistics card.

Built from the same single GraphQL response as the arcade, so the profile does
not depend on third-party stats services (which are frequently rate-limited).
Every number shown is computed from real API data.
"""

from __future__ import annotations

from datetime import datetime, timezone
from xml.sax.saxutils import escape

from .contribution_data import Metrics, Profile
from .themes import FONT_MONO, FONT_SANS, Theme

WIDTH = 880
HEIGHT = 262


def _plural(n: int, word: str) -> str:
    return f"{n:,} {word}{'' if n == 1 else 's'}"


def render_stats(profile: Profile, metrics: Metrics, theme: Theme, generated: datetime | None = None) -> str:
    generated = generated or datetime.now(timezone.utc)
    W, H = WIDTH, HEIGHT
    out: list[str] = []
    a = out.append
    a(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
        f'aria-labelledby="t"><title id="t">GitHub activity for {escape(profile.login)}: '
        f'{metrics.total:,} contributions in the last year</title>'
    )
    a(f"<style>.m{{font-family:{FONT_MONO}}}.s{{font-family:{FONT_SANS}}}</style>")
    a(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="14" fill="{theme.background}" stroke="{theme.border}"/>')
    a(
        f'<text x="28" y="36" class="m" font-size="11.5" font-weight="700" letter-spacing="2.4" fill="{theme.text}">'
        f'GITHUB <tspan fill="{theme.accent}">ACTIVITY</tspan></text>'
    )
    a(
        f'<text x="{W - 28}" y="36" text-anchor="end" class="s" font-size="11" fill="{theme.faint}">'
        f'Last 12 months · updated {generated:%d %b %Y} UTC</text>'
    )

    best = metrics.best_day
    tiles = [
        (f"{metrics.total:,}", "CONTRIBUTIONS", f"{_plural(metrics.active_days, 'active day')}"),
        (f"{metrics.current_streak}", "CURRENT STREAK", f"longest {_plural(metrics.longest_streak, 'day')}"),
        (f"{best.count}" if best else "0", "BEST DAY", f"{best.date:%d %b %Y}" if best else "no activity yet"),
        (f"{profile.public_repos}", "PUBLIC REPOS", _plural(profile.stars, "star")),
    ]
    tw, gap, ty = (W - 56 - 3 * 14) / 4, 14, 54
    for i, (value, label, sub) in enumerate(tiles):
        x = 28 + i * (tw + gap)
        a(f'<rect x="{x:.1f}" y="{ty}" width="{tw:.1f}" height="82" rx="10" fill="{theme.surface}" stroke="{theme.border}"/>')
        a(f'<rect x="{x + 16:.1f}" y="{ty + 16}" width="14" height="3" rx="1.5" fill="{theme.accent}"/>')
        a(
            f'<text x="{x + 16:.1f}" y="{ty + 50}" class="s" font-size="27" font-weight="700" fill="{theme.text}">'
            f"{escape(value)}</text>"
        )
        a(
            f'<text x="{x + tw - 16:.1f}" y="{ty + 22}" text-anchor="end" class="m" font-size="9.5" letter-spacing="1.4" '
            f'fill="{theme.muted}">{label}</text>'
        )
        a(f'<text x="{x + 16:.1f}" y="{ty + 69}" class="s" font-size="11" fill="{theme.muted}">{escape(sub)}</text>')

    # Weekly trend ------------------------------------------------------------------
    cx, cy, cw, ch = 28, 160, 520, 80
    a(f'<rect x="{cx}" y="{cy}" width="{cw}" height="{ch}" rx="10" fill="{theme.surface}" stroke="{theme.border}"/>')
    a(
        f'<text x="{cx + 16}" y="{cy + 22}" class="m" font-size="9.5" letter-spacing="1.4" fill="{theme.muted}">'
        f"WEEKLY CONTRIBUTIONS</text>"
    )
    weekly = metrics.weekly_totals
    peak = max(weekly) if weekly else 0
    a(
        f'<text x="{cx + cw - 16}" y="{cy + 22}" text-anchor="end" class="s" font-size="10.5" fill="{theme.faint}">'
        f"peak week {peak:,}</text>"
    )
    px0, px1, py0, py1 = cx + 16, cx + cw - 16, cy + ch - 12, cy + 32
    if len(weekly) > 1:
        step = (px1 - px0) / (len(weekly) - 1)
        pts = [
            (px0 + i * step, py0 - (v / peak) * (py0 - py1) if peak else py0) for i, v in enumerate(weekly)
        ]
        line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        a(
            f'<polygon points="{px0:.1f},{py0} {line} {px1:.1f},{py0}" fill="{theme.accent}" opacity=".14"/>'
            f'<polyline points="{line}" fill="none" stroke="{theme.accent}" stroke-width="1.6" '
            f'stroke-linejoin="round" stroke-linecap="round"/>'
        )
        lx, ly = pts[-1]
        a(f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="2.6" fill="{theme.accent}"/>')
    a(f'<line x1="{px0}" y1="{py0 + .5}" x2="{px1}" y2="{py0 + .5}" stroke="{theme.border}"/>')

    # Languages -----------------------------------------------------------------------
    lx, lw = cx + cw + 14, W - 28 - (cx + cw + 14)
    a(f'<rect x="{lx}" y="{cy}" width="{lw}" height="{ch}" rx="10" fill="{theme.surface}" stroke="{theme.border}"/>')
    a(
        f'<text x="{lx + 16}" y="{cy + 22}" class="m" font-size="9.5" letter-spacing="1.4" fill="{theme.muted}">'
        f"LANGUAGES · PUBLIC REPOS</text>"
    )
    langs = profile.languages[:4]
    total = sum(l.size for l in profile.languages)
    if not langs or not total:
        a(
            f'<text x="{lx + 16}" y="{cy + 52}" class="s" font-size="11.5" fill="{theme.faint}">'
            f"Appears once public repositories contain code.</text>"
        )
    else:
        bx, bw = lx + 16, lw - 32
        a(f'<clipPath id="lb"><rect x="{bx}" y="{cy + 33}" width="{bw}" height="7" rx="3.5"/></clipPath><g clip-path="url(#lb)">')
        x = bx
        other = total
        for l in langs:
            w = bw * l.size / total
            a(f'<rect x="{x:.1f}" y="{cy + 33}" width="{w + .5:.1f}" height="7" fill="{escape(l.color)}"/>')
            x += w
            other -= l.size
        if other > 0:
            a(f'<rect x="{x:.1f}" y="{cy + 33}" width="{bx + bw - x:.1f}" height="7" fill="{theme.faint}"/>')
        a("</g>")
        for i, l in enumerate(langs):
            col, row = i % 2, i // 2
            tx, tyy = bx + col * (bw / 2), cy + 56 + row * 16
            pct = 100 * l.size / total
            name = l.name if len(l.name) <= 13 else l.name[:12] + "…"
            a(f'<circle cx="{tx + 4:.1f}" cy="{tyy - 3.5}" r="3.5" fill="{escape(l.color)}"/>')
            a(
                f'<text x="{tx + 12:.1f}" y="{tyy}" class="s" font-size="11" fill="{theme.text}">{escape(name)} '
                f'<tspan fill="{theme.faint}">{pct:.1f}%</tspan></text>'
            )
    a("</svg>")
    return "".join(out)
