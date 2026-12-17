"""Live "GitHub activity" card: community numbers, coding habits, repositories, recent activity.

Built from the same API run as the arcade and the metrics dashboard (see
``contribution_data.fetch_extras``). Every panel has an honest empty state, so a
new profile looks intentional rather than broken, and fills in as activity grows.

Panels
------
* Community: stars, forks, watchers, releases, disk used, repositories contributed to.
* Coding habits: the user's own commits per hour of the day, in local time (IST),
  with the busiest stretch of the day named.
* Repositories: a pinned-style list (most starred, then most recently pushed).
* Recent activity: a timeline of the latest public events.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from xml.sax.saxutils import escape

from .config import LOCAL_TZ_NAME, LOCAL_TZ_OFFSET_MINUTES
from .contribution_data import Profile
from .themes import FONT_MONO, FONT_SANS, Theme

WIDTH = 880
LOCAL = timezone(timedelta(minutes=LOCAL_TZ_OFFSET_MINUTES))

# (first hour, last hour exclusive, label) — local time
DAY_PARTS = (
    (5, 11, "Early bird", "mornings"),
    (11, 17, "Daytime coder", "afternoons"),
    (17, 22, "Evening builder", "evenings"),
    (22, 29, "Night owl", "late nights"),  # 22:00 – 05:00
)


def _plural(n: int, word: str) -> str:
    return f"{n:,} {word}{'' if n == 1 else 's'}"


def _ago(when: datetime | None, now: datetime) -> str:
    if when is None:
        return ""
    secs = max(0, (now - when).total_seconds())
    if secs < 3600:
        return "just now" if secs < 120 else f"{int(secs // 60)} min ago"
    if secs < 86400:
        return f"{_plural(int(secs // 3600), 'hour')} ago"
    days = int(secs // 86400)
    if days < 14:
        return "yesterday" if days == 1 else f"{days} days ago"
    if days < 60:
        return f"{days // 7} weeks ago"
    return f"on {when:%d %b %Y}"


def _size(kb: int) -> str:
    if kb >= 1024 * 1024:
        return f"{kb / 1024 / 1024:.1f} GB"
    if kb >= 1024:
        return f"{kb / 1024:.1f} MB"
    return f"{kb} KB"


def _clip(text: str, size: float, width: float) -> str:
    max_chars = int(width / (size * 0.55))
    return text if len(text) <= max_chars else text[: max(1, max_chars - 1)].rstrip() + "…"


def hourly(profile: Profile) -> list[int]:
    hours = [0] * 24
    for t in profile.commit_times:
        hours[t.astimezone(LOCAL).hour] += 1
    return hours


def habit(hours: list[int]) -> tuple[str, str, int] | None:
    """(title, sentence, peak hour) describing when the user codes, or None without data."""
    total = sum(hours)
    if not total:
        return None
    best = max(DAY_PARTS, key=lambda p: sum(hours[h % 24] for h in range(p[0], p[1])))
    share = sum(hours[h % 24] for h in range(best[0], best[1])) / total
    peak = max(range(24), key=lambda h: (hours[h], -h))
    return best[2], f"{share:.0%} of commits land in the {best[3]}", peak


# --------------------------------------------------------------------------- icons (generic glyphs)

ICONS = {
    "star": "M8 1.5l1.9 4 4.4.5-3.3 3 .9 4.4L8 11.2l-3.9 2.2.9-4.4-3.3-3 4.4-.5z",
    "fork": "M5 2.5a1.5 1.5 0 1 1 0 3 1.5 1.5 0 0 1 0-3zM11 2.5a1.5 1.5 0 1 1 0 3 1.5 1.5 0 0 1 0-3zM8 10.5a1.5 1.5 0 1 1 0 3 "
            "1.5 1.5 0 0 1 0-3zM5 5.5v1.5a1.5 1.5 0 0 0 1.5 1.5h3A1.5 1.5 0 0 0 11 7V5.5M8 8.5v2",
    "eye": "M1.5 8s2.4-4.5 6.5-4.5S14.5 8 14.5 8 12.1 12.5 8 12.5 1.5 8 1.5 8zM8 6a2 2 0 1 1 0 4 2 2 0 0 1 0-4z",
    "tag": "M2 2.5h5.5l6.5 6.5-5 5-6.5-6.5V2.5zM5 5.5h.01",
    "disk": "M2.5 4c0-1.1 2.5-2 5.5-2s5.5.9 5.5 2v8c0 1.1-2.5 2-5.5 2s-5.5-.9-5.5-2zM2.5 4c0 1.1 2.5 2 5.5 2s5.5-.9 5.5-2"
            "M2.5 8c0 1.1 2.5 2 5.5 2s5.5-.9 5.5-2",
    "repo": "M3.5 2.5h8.5v9.5H5a1.5 1.5 0 0 0-1.5 1.5zM3.5 13.5V4M12 12v2.5H5",
}


def _icon(a, key: str, x: float, y: float, colour: str, scale: float = 1.0) -> None:
    a(f'<path transform="translate({x:.1f} {y:.1f}) scale({scale})" d="{ICONS[key]}" fill="none" stroke="{colour}" '
      f'stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/>')


def _panel(a, x: float, y: float, w: float, h: float, title: str, theme: Theme, note: str = "") -> None:
    a(f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{h}" rx="10" fill="{theme.surface}" stroke="{theme.border}"/>')
    a(f'<text x="{x + 16:.1f}" y="{y + 22}" class="m" font-size="9.5" letter-spacing="1.4" fill="{theme.muted}">'
      f'{escape(title)}</text>')
    if note:
        a(f'<text x="{x + w - 16:.1f}" y="{y + 22}" text-anchor="end" class="s" font-size="10.5" '
          f'fill="{theme.faint}">{escape(note)}</text>')


EVENT_COLOURS = {"push": 3, "create": 4, "pr": 4, "release": 4, "review": 3, "issue": 2, "comment": 2,
                 "star": 2, "fork": 2, "public": 4}


# --------------------------------------------------------------------------- card

def render_activity(profile: Profile, theme: Theme, generated: datetime | None = None) -> str:
    now = generated or datetime.now(timezone.utc)
    W = WIDTH
    out: list[str] = []
    a = out.append

    # Layout ------------------------------------------------------------------------
    top = 54
    comm_h = 66
    habits_y = top + comm_h + 14
    habits_h = 150
    low_y = habits_y + habits_h + 14
    row_h = 46
    repos = sorted(profile.repos, key=lambda r: (-r.stars, -(r.pushed.timestamp() if r.pushed else 0), r.name))[:4]
    n_rows = max(len(repos), len(profile.events), 2)
    low_h = 40 + n_rows * row_h + 6
    H = low_y + low_h + 28

    hours = hourly(profile)
    commits = sum(hours)
    a(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
      f'aria-labelledby="t"><title id="t">GitHub activity for {escape(profile.login)}: '
      f'{_plural(profile.stars, "star")}, {_plural(profile.forks, "fork")}, '
      f'{_plural(commits, "commit")} analysed for coding habits, '
      f'{_plural(len(profile.events), "recent event")}</title>')
    a(f"<style>.m{{font-family:{FONT_MONO}}}.s{{font-family:{FONT_SANS}}}</style>")
    a(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="14" fill="{theme.background}" stroke="{theme.border}"/>')
    a(f'<text x="28" y="36" class="m" font-size="11.5" font-weight="700" letter-spacing="2.4" fill="{theme.text}">'
      f'GITHUB <tspan fill="{theme.accent}">ACTIVITY</tspan></text>')
    a(f'<text x="{W - 28}" y="36" text-anchor="end" class="s" font-size="11" fill="{theme.faint}">'
      f'times in {LOCAL_TZ_NAME} · updated {now.astimezone(LOCAL):%d %b %Y}</text>')

    # Community strip --------------------------------------------------------------------
    a(f'<rect x="28" y="{top}" width="{W - 56}" height="{comm_h}" rx="10" fill="{theme.surface}" stroke="{theme.border}"/>')
    items = (
        ("star", f"{profile.stars:,}", "stars"),
        ("fork", f"{profile.forks:,}", "forks"),
        ("eye", f"{profile.watchers:,}", "watchers"),
        ("tag", f"{profile.releases:,}", "releases"),
        ("disk", _size(profile.disk_kb), "disk used"),
        ("repo", f"{profile.contributed_repos:,}", "repos contributed to"),
    )
    col_w = (W - 56) / len(items)
    for i, (icon, value, label) in enumerate(items):
        x = 28 + i * col_w
        if i:
            a(f'<line x1="{x:.1f}" y1="{top + 14}" x2="{x:.1f}" y2="{top + comm_h - 14}" stroke="{theme.border}"/>')
        _icon(a, icon, x + 18, top + 17, theme.accent)
        a(f'<text x="{x + 42:.1f}" y="{top + 30}" class="s" font-size="20" font-weight="700" fill="{theme.text}">'
          f'{escape(value)}</text>')
        a(f'<text x="{x + 18:.1f}" y="{top + 51}" class="s" font-size="10.5" fill="{theme.muted}">{escape(label)}</text>')

    # Coding habits ------------------------------------------------------------------------
    chart_w = 560
    _panel(a, 28, habits_y, chart_w, habits_h, f"COMMITS PER HOUR OF THE DAY · {LOCAL_TZ_NAME}", theme,
           _plural(commits, "commit") if commits else "")
    peak = max(hours) or 1
    slot = (chart_w - 32) / 24
    base = habits_y + habits_h - 26
    tallest = 78
    for hr, v in enumerate(hours):
        x = 28 + 16 + hr * slot + slot / 2
        h = 0 if not v else max(3, tallest * v / peak)
        fill = theme.accent if v == peak and v else (theme.levels[3] if v else theme.border)
        a(f'<rect x="{x - slot * 0.3:.1f}" y="{base - max(h, 2):.1f}" width="{slot * 0.6:.1f}" height="{max(h, 2):.1f}" '
          f'rx="2" fill="{fill}"/>')
        if v and (v == peak or v >= peak * 0.6):
            a(f'<text x="{x:.1f}" y="{base - h - 5:.1f}" text-anchor="middle" class="s" font-size="9.5" '
              f'fill="{theme.muted}">{v}</text>')
        if hr % 3 == 0:
            a(f'<text x="{x:.1f}" y="{base + 15}" text-anchor="middle" class="m" font-size="9" '
              f'fill="{theme.faint}">{hr:02d}</text>')
    if not commits:
        msg = ("Fills in as you commit to your public repositories (automated commits are not counted)."
               if profile.habits_known
               else "Commit times were not available on this run.")
        a(f'<text x="{28 + chart_w / 2}" y="{habits_y + 72}" text-anchor="middle" class="s" font-size="11" '
          f'fill="{theme.faint}">{escape(msg)}</text>')

    hx = 28 + chart_w + 14
    hw = W - 28 - hx
    _panel(a, hx, habits_y, hw, habits_h, "WHEN I CODE", theme)
    h = habit(hours)
    if h:
        title, sentence, pk = h
        a(f'<text x="{hx + 16}" y="{habits_y + 62}" class="s" font-size="22" font-weight="800" fill="{theme.text}">'
          f'{escape(title)}</text>')
        a(f'<text x="{hx + 16}" y="{habits_y + 84}" class="s" font-size="11.5" fill="{theme.muted}">'
          f'{escape(sentence)}</text>')
        a(f'<text x="{hx + 16}" y="{habits_y + 112}" class="m" font-size="9.5" letter-spacing="1.2" fill="{theme.faint}">'
          f'BUSIEST HOUR</text>')
        a(f'<text x="{hx + 16}" y="{habits_y + 132}" class="s" font-size="15" font-weight="700" fill="{theme.accent}">'
          f'{pk:02d}:00 – {(pk + 1) % 24:02d}:00 {LOCAL_TZ_NAME}</text>')
    else:
        a(f'<text x="{hx + 16}" y="{habits_y + 64}" class="s" font-size="16" font-weight="700" fill="{theme.text}">'
          f'Not enough commits yet</text>')
        a(f'<text x="{hx + 16}" y="{habits_y + 86}" class="s" font-size="11" fill="{theme.muted}">'
          f'Your coding rhythm appears here</text>')
        a(f'<text x="{hx + 16}" y="{habits_y + 102}" class="s" font-size="11" fill="{theme.muted}">'
          f'after a few commits.</text>')

    # Repositories ---------------------------------------------------------------------------
    lw = (W - 56 - 14) / 2
    _panel(a, 28, low_y, lw, low_h, "REPOSITORIES", theme, _plural(len(profile.repos), "public repo"))
    for i, r in enumerate(repos):
        y = low_y + 40 + i * row_h
        if i:
            a(f'<line x1="44" y1="{y - 8}" x2="{28 + lw - 16:.1f}" y2="{y - 8}" stroke="{theme.border}" stroke-dasharray="2 4"/>')
        _icon(a, "repo", 44, y - 1, theme.muted, 0.85)
        a(f'<text x="64" y="{y + 10}" class="s" font-size="13" font-weight="700" fill="{theme.accent}">'
          f'{escape(_clip(r.name, 13, lw - 150))}</text>')
        meta = []
        if r.stars:
            meta.append(f"★ {r.stars:,}")
        if r.forks:
            meta.append(f"⑂ {r.forks:,}")
        meta.append(_ago(r.pushed, now))
        a(f'<text x="{28 + lw - 16:.1f}" y="{y + 10}" text-anchor="end" class="s" font-size="10.5" '
          f'fill="{theme.faint}">{escape("  ·  ".join(m for m in meta if m))}</text>')
        desc = r.description or "No description yet"
        lang_w = 0
        if r.language:
            a(f'<circle cx="68" cy="{y + 25.5}" r="3.5" fill="{escape(r.language_color or theme.faint)}"/>')
            a(f'<text x="76" y="{y + 29}" class="s" font-size="10.5" fill="{theme.muted}">{escape(r.language)}</text>')
            lang_w = 20 + len(r.language) * 6
        a(f'<text x="{64 + lang_w + (8 if lang_w else 0)}" y="{y + 29}" class="s" font-size="10.5" '
          f'fill="{theme.faint if not r.description else theme.muted}">'
          f'{escape(_clip(desc, 10.5, lw - 56 - lang_w))}</text>')
    if not repos:
        a(f'<text x="44" y="{low_y + 60}" class="s" font-size="11" fill="{theme.faint}">'
          f'Public repositories will be listed here.</text>')

    # Recent activity --------------------------------------------------------------------------
    rx = 28 + lw + 14
    _panel(a, rx, low_y, lw, low_h, "RECENT ACTIVITY", theme)
    if profile.events:
        x_line = rx + 24
        first_y = low_y + 40 + 6
        last_y = low_y + 40 + (len(profile.events) - 1) * row_h + 6
        if len(profile.events) > 1:
            a(f'<line x1="{x_line}" y1="{first_y}" x2="{x_line}" y2="{last_y}" stroke="{theme.border}" stroke-width="2"/>')
        for i, e in enumerate(profile.events):
            y = low_y + 40 + i * row_h
            colour = theme.levels[EVENT_COLOURS.get(e.kind, 2)] if i else theme.accent
            a(f'<circle cx="{x_line}" cy="{y + 6}" r="5" fill="{colour}" stroke="{theme.surface}" stroke-width="2"/>')
            a(f'<text x="{x_line + 16}" y="{y + 10}" class="s" font-size="12.5" font-weight="600" fill="{theme.text}">'
              f'{escape(_clip(e.text, 12.5, lw - 64))}</text>')
            a(f'<text x="{x_line + 16}" y="{y + 27}" class="s" font-size="10.5" fill="{theme.faint}">'
              f'{escape(_ago(e.when, now))} · {e.when.astimezone(LOCAL):%d %b, %H:%M}</text>')
    else:
        msg = ("No public activity in the last 90 days." if profile.events_known
               else "Recent activity was not available on this run.")
        a(f'<text x="{rx + 16}" y="{low_y + 60}" class="s" font-size="11" fill="{theme.faint}">{escape(msg)}</text>')

    a(f'<text x="28" y="{H - 10}" class="s" font-size="10" fill="{theme.faint}">'
      f'From the GitHub API: own commits on default branches of public repositories (automated contribution-graph '
      f'commits excluded), and public events.</text>')
    a("</svg>")
    return "".join(out)
