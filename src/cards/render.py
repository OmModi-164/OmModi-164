"""Static, theme-aware SVG cards for the profile README.

All cards share the arcade's 880px design width so text renders at the same
scale everywhere on the page. Generic glyphs only: no third-party logos.
"""

from __future__ import annotations

from xml.sax.saxutils import escape

from pacman.themes import FONT_MONO, FONT_SANS, Theme

from . import content as C

W = 880


def _open(w: float, h: float, title: str, theme: Theme, frame: bool = True) -> list[str]:
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
        f'aria-label="{escape(title)}"><title>{escape(title)}</title>',
        f"<style>.m{{font-family:{FONT_MONO}}}.s{{font-family:{FONT_SANS}}}</style>",
    ]
    if frame:
        out.append(
            f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="14" fill="{theme.background}" stroke="{theme.border}"/>'
        )
    return out


def _text_w(text: str, size: float, mono: bool = False, bold: bool = False) -> float:
    k = 0.62 if mono else (0.6 if bold else 0.56)
    return len(text) * size * k


# --------------------------------------------------------------------------- hero

TILE, GAP = 66, 4
PITCH = TILE + GAP
EMPTY_PATH = [(0, 0), (1, 0), (1, 1), (2, 1), (2, 2), (1, 2), (0, 2), (0, 1), (1, 1), (1, 0), (0, 0)]
LOOP = 10.5
MOVE_START, MOVE_EVERY, MOVE_LEN = 0.7, 0.42, 0.3


def puzzle_frames() -> dict[tuple[int, int], list[tuple[float, tuple[int, int]]]]:
    """Keyframes (time, grid position) for each tile, identified by its home cell."""
    pos = {(c, r): (c, r) for c in range(3) for r in range(3) if (c, r) != (0, 0)}
    empty = (0, 0)
    for nxt in EMPTY_PATH[1:]:  # scramble
        tile = next(t for t, p in pos.items() if p == nxt)
        pos[tile] = empty
        empty = nxt
    frames = {t: [(0.0, p)] for t, p in pos.items()}
    solve = list(reversed(EMPTY_PATH))
    for i, nxt in enumerate(solve[1:]):
        tile = next(t for t, p in pos.items() if p == nxt)
        t0 = MOVE_START + i * MOVE_EVERY
        frames[tile] += [(t0, pos[tile]), (t0 + MOVE_LEN, empty)]
        pos[tile] = empty
        empty = nxt
    for t, p in pos.items():
        assert p == t, "puzzle must end solved"
        frames[t].append((LOOP, p))
    return frames


def hero(theme: Theme) -> str:
    H = 300
    o = _open(W, H, "Om Modi, Business Analyst. Turning business questions into data-driven decisions.", theme)
    a = o.append
    a(
        f'<defs><radialGradient id="glow" cx="0" cy="0" r="1" gradientUnits="userSpaceOnUse" '
        f'gradientTransform="translate(120 40) scale(520 300)"><stop offset="0" stop-color="{theme.accent}" stop-opacity=".16"/>'
        f'<stop offset="1" stop-color="{theme.accent}" stop-opacity="0"/></radialGradient>'
        f'<pattern id="dots" width="18" height="18" patternUnits="userSpaceOnUse"><circle cx="1.5" cy="1.5" r="1" '
        f'fill="{theme.border}"/></pattern>'
        f'<clipPath id="tc"><rect width="{TILE}" height="{TILE}" rx="9"/></clipPath>'
        f'<clipPath id="card"><rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="13"/></clipPath></defs>'
    )
    a(f'<g clip-path="url(#card)"><rect width="{W}" height="{H}" fill="url(#dots)" opacity=".55"/>'
      f'<rect width="{W}" height="{H}" fill="url(#glow)"/></g>')

    x = 48
    a(f'<rect x="{x}" y="58" width="22" height="3" rx="1.5" fill="{theme.accent}"/>')
    a(
        f'<text x="{x}" y="88" class="m" font-size="10.5" font-weight="600" letter-spacing="1.6" '
        f'fill="{theme.accent}">{escape(C.ROLE)}</text>'
    )
    a(
        f'<text x="{x - 3}" y="152" class="s" font-size="66" font-weight="800" letter-spacing="-1" '
        f'fill="{theme.text}">{escape(C.NAME)}</text>'
    )
    a(
        f'<text x="{x}" y="188" class="s" font-size="20" fill="{theme.muted}">{escape(C.TAGLINE[0])}</text>'
        f'<text x="{x}" y="215" class="s" font-size="20" font-weight="600" fill="{theme.text}">{escape(C.TAGLINE[1])}</text>'
    )
    a(f'<text x="{x}" y="245" class="m" font-size="9.5" letter-spacing="1.4" fill="{theme.faint}">{escape(C.HERO_META)}</text>')
    tx = x
    for i, tool in enumerate(C.HERO_TOOLS):
        if i:
            a(f'<circle cx="{tx + 7:.1f}" cy="265" r="1.6" fill="{theme.faint}"/>')
            tx += 14
        a(f'<text x="{tx:.1f}" y="269" class="m" font-size="10.5" letter-spacing="1.2" fill="{theme.muted}">{tool}</text>')
        tx += _text_w(tool, 10.5, mono=True) + len(tool) * 1.2

    # Puzzle -> chart ----------------------------------------------------------
    px, py = 600, 44
    bars = [(0, 50, theme.levels[2]), (1, 112, theme.levels[3]), (2, 176, theme.levels[4])]
    base = 3 * PITCH - GAP - 12
    chart = [f'<g id="chart">']
    for gy in (50, 100, 150):
        chart.append(f'<line x1="0" y1="{gy}" x2="{3 * PITCH}" y2="{gy}" stroke="{theme.border}" stroke-dasharray="2 4"/>')
    for col, h, fill in bars:
        chart.append(f'<rect x="{col * PITCH + 13}" y="{base - h}" width="40" height="{h}" rx="5" fill="{fill}"/>')
    chart.append("</g>")
    a(f"<defs>{''.join(chart)}</defs>")
    a(f'<rect x="{px - 8}" y="{py - 8}" width="{3 * PITCH - GAP + 16}" height="{3 * PITCH - GAP + 16}" rx="14" '
      f'fill="{theme.surface}" stroke="{theme.border}"/>')

    dur = f"{LOOP}s"
    a(f'<g transform="translate({px},{py})"><g>'
      f'<animate attributeName="opacity" dur="{dur}" repeatCount="indefinite" '
      f'keyTimes="0;{0.45 / LOOP:.4f};{9.9 / LOOP:.4f};{10.35 / LOOP:.4f};1" values="0;1;1;0;0"/>')
    for (hc, hr), frames in sorted(puzzle_frames().items()):
        keys = ";".join(f"{t / LOOP:.4f}" for t, _ in frames)
        vals = ";".join(f"{p[0] * PITCH},{p[1] * PITCH}" for _, p in frames)
        a(
            f'<g><animateTransform attributeName="transform" type="translate" dur="{dur}" repeatCount="indefinite" '
            f'keyTimes="{keys}" values="{vals}"/>'
            f'<rect width="{TILE}" height="{TILE}" rx="9" fill="{theme.background}"/>'
            f'<g clip-path="url(#tc)"><use href="#chart" x="{-hc * PITCH}" y="{-hr * PITCH}"/></g>'
            f'<rect x=".5" y=".5" width="{TILE - 1}" height="{TILE - 1}" rx="8.5" fill="none" stroke="{theme.border}"/></g>'
        )
    # Insight line appears once the puzzle is solved.
    pts = [(col * PITCH + 33, base - h - 14) for col, h, _ in bars]
    d = "M" + " L".join(f"{x},{y}" for x, y in pts)
    length = sum(((pts[i + 1][0] - pts[i][0]) ** 2 + (pts[i + 1][1] - pts[i][1]) ** 2) ** 0.5 for i in range(2))
    solved = MOVE_START + (len(EMPTY_PATH) - 1) * MOVE_EVERY
    k1, k2 = (solved + 0.15) / LOOP, (solved + 1.25) / LOOP
    a(
        f'<path d="{d}" fill="none" stroke="{theme.text}" stroke-width="2.2" stroke-linecap="round" '
        f'stroke-linejoin="round" stroke-dasharray="{length:.1f}" stroke-dashoffset="{length:.1f}">'
        f'<animate attributeName="stroke-dashoffset" dur="{dur}" repeatCount="indefinite" '
        f'keyTimes="0;{k1:.4f};{k2:.4f};1" values="{length:.1f};{length:.1f};0;0"/></path>'
    )
    for i, (x2, y2) in enumerate(pts):
        kt = (solved + 0.15 + 0.55 * i) / LOOP
        a(
            f'<circle cx="{x2}" cy="{y2}" r="4" fill="{theme.background}" stroke="{theme.text}" stroke-width="2" opacity="0">'
            f'<animate attributeName="opacity" dur="{dur}" repeatCount="indefinite" calcMode="discrete" '
            f'keyTimes="0;{kt:.4f}" values="0;1"/></circle>'
        )
    a("</g></g>")
    a(
        f'<text x="{px + (3 * PITCH - GAP) / 2}" y="{py + 3 * PITCH + 26}" text-anchor="middle" class="m" font-size="9.5" '
        f'letter-spacing="2" fill="{theme.faint}">PIECES  →  PATTERN  →  DECISION</text>'
    )
    a("</svg>")
    return "".join(o)


# --------------------------------------------------------------------------- buttons

ICONS = {
    "linkedin": '<rect x="1" y="5" width="14" height="9.5" rx="2"/><path d="M5.5 5V3.4a.9.9 0 0 1 .9-.9h3.2a.9.9 0 0 1 .9.9V5M1 9.3h14"/>',
    "email": '<rect x="1" y="3" width="14" height="10" rx="2"/><path d="M1.8 4.2 8 9l6.2-4.8"/>',
    "github": '<path d="M5 4 1.5 8 5 12M11 4l3.5 4-3.5 4M9.3 2.6 6.7 13.4"/>',
    "portfolio": '<rect x="1.5" y="1.5" width="5.5" height="5.5" rx="1.4"/><rect x="9" y="1.5" width="5.5" height="5.5" rx="1.4"/>'
                 '<rect x="1.5" y="9" width="5.5" height="5.5" rx="1.4"/><rect x="9" y="9" width="5.5" height="5.5" rx="1.4"/>',
    "instagram": '<rect x="1" y="4.6" width="14" height="9.6" rx="2"/><path d="M5 4.6l1.2-2h3.6l1.2 2"/><circle cx="8" cy="9.4" r="2.6"/>',
    "theme": '<circle cx="8" cy="8" r="6.5"/><path d="M8 1.5a6.5 6.5 0 0 1 0 13Z" fill="currentColor"/>',
}


def button(key: str, theme: Theme, primary: bool = False) -> str:
    label, _ = C.LINKS[key]
    h = 40
    w = round(16 + 16 + 9 + _text_w(label, 13, bold=True) + 18)
    fill, ink, stroke = (theme.accent, theme.background, theme.accent) if primary else (theme.surface, theme.text, theme.border)
    icon_ink = theme.background if primary else theme.accent
    o = _open(w, h, label, theme, frame=False)
    o.append(f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="{h / 2 - .5}" fill="{fill}" stroke="{stroke}"/>')
    o.append(
        f'<g transform="translate(16 12)" fill="none" stroke="{icon_ink}" color="{icon_ink}" stroke-width="1.6" '
        f'stroke-linecap="round" stroke-linejoin="round">{ICONS[key]}</g>'
    )
    o.append(f'<text x="41" y="25" class="s" font-size="13" font-weight="600" fill="{ink}">{escape(label)}</text></svg>')
    return "".join(o)


# --------------------------------------------------------------------------- interests

def interests(theme: Theme) -> str:
    H = 212
    o = _open(W, H, "Professional interests: " + "; ".join(f"{t}: {', '.join(i)}" for t, i in C.INTERESTS), theme)
    a = o.append
    cw = (W - 56 - 2 * 14) / 3
    for n, (title, items) in enumerate(C.INTERESTS):
        x = 28 + n * (cw + 14)
        a(f'<rect x="{x:.1f}" y="24" width="{cw:.1f}" height="{H - 48}" rx="12" fill="{theme.surface}" stroke="{theme.border}"/>')
        a(f'<text x="{x + 20:.1f}" y="56" class="m" font-size="10.5" font-weight="700" fill="{theme.accent}">0{n + 1}</text>')
        a(f'<text x="{x + 44:.1f}" y="56" class="s" font-size="15" font-weight="700" fill="{theme.text}">{escape(title)}</text>')
        a(f'<line x1="{x + 20:.1f}" y1="72" x2="{x + cw - 20:.1f}" y2="72" stroke="{theme.border}"/>')
        for i, item in enumerate(items):
            y = 99 + i * 24
            a(f'<rect x="{x + 20:.1f}" y="{y - 8}" width="7" height="7" rx="1.5" fill="{theme.levels[4 - i]}"/>')
            a(f'<text x="{x + 36:.1f}" y="{y}" class="s" font-size="13" fill="{theme.text}">{escape(item)}</text>')
    a("</svg>")
    return "".join(o)


# --------------------------------------------------------------------------- skills

def skills(theme: Theme) -> str:
    chip_h, line_gap, x_start, x_end = 28, 8, 236, W - 28
    rows = []  # (group, [(item, x, line)], lines)
    for group, items in C.SKILLS:
        x, line, placed = x_start, 0, []
        for item in items:
            w = _text_w(item, 12.5) + 40
            if x + w > x_end and placed:
                x, line = x_start, line + 1
            placed.append((item, x, w, line))
            x += w + 10
        rows.append((group, placed, line + 1))
    H = 24 + sum(lines * (chip_h + line_gap) + 12 for _, _, lines in rows) + 8
    o = _open(W, H, "Technical skills: " + "; ".join(f"{g}: {', '.join(s)}" for g, s in C.SKILLS), theme)
    a = o.append
    y = 20
    for r, (group, placed, lines) in enumerate(rows):
        if r:
            a(f'<line x1="28" y1="{y - 2}" x2="{W - 28}" y2="{y - 2}" stroke="{theme.border}" stroke-dasharray="2 4"/>')
        a(
            f'<text x="44" y="{y + 26}" class="m" font-size="10" font-weight="600" letter-spacing="1.3" '
            f'fill="{theme.muted}">{escape(group.upper())}</text>'
        )
        for item, x, w, line in placed:
            cy = y + 7 + line * (chip_h + line_gap)
            a(f'<rect x="{x:.1f}" y="{cy}" width="{w:.1f}" height="{chip_h}" rx="14" fill="{theme.surface}" stroke="{theme.border}"/>')
            a(f'<circle cx="{x + 15:.1f}" cy="{cy + 14}" r="3" fill="{theme.accent}"/>')
            a(f'<text x="{x + 26:.1f}" y="{cy + 18.5}" class="s" font-size="12.5" fill="{theme.text}">{escape(item)}</text>')
        y += lines * (chip_h + line_gap) + 12
    a("</svg>")
    return "".join(o)


# --------------------------------------------------------------------------- projects

def _glyph(kind: str, theme: Theme) -> str:
    acc, l2, l3, l4, line = theme.accent, theme.levels[2], theme.levels[3], theme.levels[4], theme.border
    if kind == "line":
        return (f'<polyline points="0,24 10,16 18,19 28,9 44,3" fill="none" stroke="{acc}" stroke-width="2" '
                f'stroke-linecap="round" stroke-linejoin="round"/><circle cx="44" cy="3" r="2.4" fill="{acc}"/>')
    if kind == "stack":
        out = []
        for i, (h1, h2) in enumerate(((8, 6), (11, 7), (9, 10), (14, 9))):
            x = i * 12
            out.append(f'<rect x="{x}" y="{28 - h1}" width="8" height="{h1}" rx="1.5" fill="{l3}"/>')
            out.append(f'<rect x="{x}" y="{28 - h1 - h2 - 1.5}" width="8" height="{h2}" rx="1.5" fill="{l4}"/>')
        return "".join(out)
    if kind == "bars":
        return "".join(
            f'<rect x="{i * 9.5}" y="{28 - h}" width="7" height="{h}" rx="1.5" fill="{c}"/>'
            for i, (h, c) in enumerate(((26, l4), (20, l4), (14, l3), (9, l2), (5, l2)))
        )
    if kind == "funnel":
        return "".join(
            f'<rect x="{x}" y="{y}" width="{w}" height="7" rx="2" fill="{c}"/>'
            for x, y, w, c in ((0, 1, 44, l2), (7, 11, 30, l3), (14, 21, 16, l4))
        )
    if kind == "gauge":
        return (f'<path d="M4 26a18 18 0 0 1 36 0" fill="none" stroke="{line}" stroke-width="5" stroke-linecap="round"/>'
                f'<path d="M4 26a18 18 0 0 1 30.7-12.7" fill="none" stroke="{acc}" stroke-width="5" stroke-linecap="round"/>'
                f'<path d="M22 26 31 14" stroke="{theme.text}" stroke-width="2" stroke-linecap="round"/>'
                f'<circle cx="22" cy="26" r="2.6" fill="{theme.text}"/>')
    if kind == "donut":
        c = 2 * 3.14159 * 11
        return (f'<g transform="rotate(-90 30 14)" fill="none" stroke-width="5">'
                f'<circle cx="30" cy="14" r="11" stroke="{line}"/>'
                f'<circle cx="30" cy="14" r="11" stroke="{l4}" stroke-dasharray="{c * .5:.1f} {c:.1f}"/>'
                f'<circle cx="30" cy="14" r="11" stroke="{l3}" stroke-dasharray="{c * .28:.1f} {c:.1f}" '
                f'stroke-dashoffset="{-c * .52:.1f}"/></g>')
    if kind == "segments":
        out = []
        for i, parts in enumerate(((20, 14, 10), (12, 18, 14), (26, 10, 8))):
            x = 0
            for w, c in zip(parts, (l4, l3, l2)):
                out.append(f'<rect x="{x}" y="{i * 10}" width="{w - 1.5}" height="7" rx="2" fill="{c}"/>')
                x += w
        return "".join(out)
    if kind == "scatter":
        pts = ((3, 22), (9, 17), (13, 20), (18, 12), (24, 14), (29, 8), (34, 9), (40, 3))
        dots = "".join(f'<circle cx="{x}" cy="{y}" r="2.2" fill="{l3 if i % 3 else l4}"/>' for i, (x, y) in enumerate(pts))
        return f'<line x1="0" y1="27" x2="44" y2="1" stroke="{line}" stroke-dasharray="2 3"/>{dots}'
    if kind == "flow":
        return (f'<rect x="0" y="9" width="10" height="10" rx="2.5" fill="{l2}"/>'
                f'<rect x="17" y="9" width="10" height="10" rx="2.5" fill="{l3}"/>'
                f'<rect x="34" y="9" width="10" height="10" rx="2.5" fill="{l4}"/>'
                f'<path d="M11 14h5M28 14h5" stroke="{acc}" stroke-width="1.6" stroke-linecap="round"/>')
    raise ValueError(kind)


def projects(theme: Theme) -> str:
    cols, tw, th, gap = 3, (W - 56 - 28) / 3, 132, 14
    rows = -(-len(C.PROJECTS) // cols)
    H = 28 * 2 + rows * th + (rows - 1) * gap
    o = _open(W, H, "Featured analytics projects: " + "; ".join(" ".join(t) for t, *_ in C.PROJECTS), theme)
    a = o.append
    for i, (title, focus, glyph, tag) in enumerate(C.PROJECTS):
        x = 28 + (i % cols) * (tw + gap)
        y = 28 + (i // cols) * (th + gap)
        a(f'<rect x="{x:.1f}" y="{y}" width="{tw:.1f}" height="{th}" rx="12" fill="{theme.surface}" stroke="{theme.border}"/>')
        a(f'<text x="{x + 20:.1f}" y="{y + 32}" class="m" font-size="10.5" font-weight="700" fill="{theme.accent}">'
          f'{i + 1:02d}<tspan fill="{theme.faint}" font-weight="400" font-size="9" letter-spacing="1"> {escape(tag)}</tspan></text>')
        a(f'<g transform="translate({x + tw - 64:.1f} {y + 16})">{_glyph(glyph, theme)}</g>')
        for j, line in enumerate(title):
            a(f'<text x="{x + 20:.1f}" y="{y + 70 + j * 20}" class="s" font-size="15" font-weight="700" '
              f'fill="{theme.text}">{escape(line)}</text>')
        a(f'<text x="{x + 20:.1f}" y="{y + th - 18}" class="s" font-size="11.5" fill="{theme.muted}">{escape(focus)}</text>')
    a("</svg>")
    return "".join(o)


# --------------------------------------------------------------------------- impact

def impact(theme: Theme) -> str:
    cols, gap, th = 3, 14, 84
    tw = (W - 56 - (cols - 1) * gap) / cols
    rows = -(-len(C.IMPACT) // cols)
    H = 28 * 2 + rows * th + (rows - 1) * gap
    o = _open(W, H, "Impact at a glance: " + "; ".join(f"{v} {l}" for v, l in C.IMPACT), theme)
    a = o.append
    for i, (value, label) in enumerate(C.IMPACT):
        x = 28 + (i % cols) * (tw + gap)
        y = 28 + (i // cols) * (th + gap)
        a(f'<rect x="{x:.1f}" y="{y}" width="{tw:.1f}" height="{th}" rx="12" fill="{theme.surface}" stroke="{theme.border}"/>')
        a(f'<rect x="{x:.1f}" y="{y + 18}" width="3" height="{th - 36}" rx="1.5" fill="{theme.accent}"/>')
        a(f'<text x="{x + 22:.1f}" y="{y + 44}" class="s" font-size="28" font-weight="800" fill="{theme.text}">{escape(value)}</text>')
        a(f'<text x="{x + 22:.1f}" y="{y + 66}" class="s" font-size="12" fill="{theme.muted}">{escape(label)}</text>')
    a("</svg>")
    return "".join(o)


# --------------------------------------------------------------------------- experience

def experience(theme: Theme) -> str:
    entry_head, bullet_h, entry_gap = 46, 21, 18
    H = 28 + sum(entry_head + len(e[4]) * bullet_h + entry_gap for e in C.EXPERIENCE) + 10
    o = _open(W, H, "Experience: " + "; ".join(f"{r}, {c} ({d})" for r, c, d, _, _ in C.EXPERIENCE), theme)
    a = o.append
    y = 30
    line_x = 44
    tops = []
    for n, (role, company, dates, place, bullets) in enumerate(C.EXPERIENCE):
        tops.append(y)
        current = n == 0
        a(f'<circle cx="{line_x}" cy="{y + 10}" r="{6 if current else 5}" fill="{theme.accent if current else theme.background}" '
          f'stroke="{theme.accent}" stroke-width="2"/>')
        a(f'<text x="{line_x + 24}" y="{y + 15}" class="s" font-size="15.5" font-weight="700" fill="{theme.text}">{escape(role)}'
          f'<tspan fill="{theme.accent}" font-weight="600">  ·  {escape(company)}</tspan></text>')
        a(f'<text x="{W - 36}" y="{y + 14}" text-anchor="end" class="m" font-size="10.5" letter-spacing=".8" '
          f'fill="{theme.muted}">{escape(dates.upper())}</text>')
        a(f'<text x="{W - 36}" y="{y + 30}" text-anchor="end" class="s" font-size="11" fill="{theme.faint}">{escape(place)}</text>')
        by = y + entry_head
        for b in bullets:
            a(f'<rect x="{line_x + 25}" y="{by - 8}" width="5" height="5" rx="1" fill="{theme.levels[3]}"/>')
            a(f'<text x="{line_x + 38}" y="{by - 2}" class="s" font-size="12" fill="{theme.muted}">{escape(b)}</text>')
            by += bullet_h
        y = by + entry_gap
    a(f'<line x1="{line_x}" y1="{tops[0] + 18}" x2="{line_x}" y2="{tops[-1] + 2}" stroke="{theme.border}" stroke-width="2"/>')
    a("</svg>")
    return "".join(o)


# --------------------------------------------------------------------------- education

def education(theme: Theme) -> str:
    H = 28 + 30 + max(len(C.EDUCATION) * 66, len(C.CERTIFICATIONS) * 38) + 38
    o = _open(W, H, "Education: " + "; ".join(f"{d}, {i}" for d, i, _ in C.EDUCATION)
              + ". Certifications: " + "; ".join(f"{c} ({b})" for c, b in C.CERTIFICATIONS), theme)
    a = o.append
    lw = 330
    rx = 28 + lw + 14
    rw = W - 28 - rx
    for x, w, title in ((28, lw, "EDUCATION"), (rx, rw, "CERTIFICATIONS")):
        a(f'<rect x="{x}" y="22" width="{w}" height="{H - 44}" rx="12" fill="{theme.surface}" stroke="{theme.border}"/>')
        a(f'<text x="{x + 20}" y="48" class="m" font-size="10" font-weight="700" letter-spacing="1.6" fill="{theme.accent}">{title}</text>')
    y = 82
    for degree, inst, meta in C.EDUCATION:
        a(f'<text x="48" y="{y}" class="s" font-size="14" font-weight="700" fill="{theme.text}">{escape(degree)}</text>')
        words, lines, cur = inst.split(), [], ""
        for wd in words:  # wrap long institute names
            if _text_w((cur + " " + wd).strip(), 11.5) > lw - 40 and cur:
                lines.append(cur)
                cur = wd
            else:
                cur = (cur + " " + wd).strip()
        lines.append(cur)
        for k, ln in enumerate(lines):
            a(f'<text x="48" y="{y + 18 + k * 15}" class="s" font-size="11.5" fill="{theme.muted}">{escape(ln)}</text>')
        a(f'<text x="48" y="{y + 18 + len(lines) * 15}" class="m" font-size="9.5" letter-spacing="1" fill="{theme.faint}">'
          f'{escape(meta.upper())}</text>')
        y += 66 + (len(lines) - 1) * 15
    y = 80
    for cert, issuer in C.CERTIFICATIONS:
        a(f'<rect x="{rx + 20}" y="{y - 9}" width="6" height="6" rx="1.5" fill="{theme.levels[4]}"/>')
        a(f'<text x="{rx + 34}" y="{y - 2}" class="s" font-size="12.5" fill="{theme.text}">{escape(cert)}</text>')
        a(f'<text x="{rx + 34}" y="{y + 14}" class="s" font-size="11" fill="{theme.faint}">{escape(issuer)}</text>')
        y += 38
    a("</svg>")
    return "".join(o)


# --------------------------------------------------------------------------- shared

def _wrap(text: str, size: float, width: float, bold: bool = False, mono: bool = False) -> list[str]:
    lines, cur = [], ""
    for wd in text.split():
        trial = (cur + " " + wd).strip()
        if cur and _text_w(trial, size, mono=mono, bold=bold) > width:
            lines.append(cur)
            cur = wd
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines


# --------------------------------------------------------------------------- key achievements

def achievements(theme: Theme) -> str:
    cols, gap, th = 2, 14, 148
    tw = (W - 56 - gap) / cols
    rows = -(-len(C.ACHIEVEMENTS) // cols)
    H = 28 * 2 + rows * th + (rows - 1) * gap
    o = _open(W, H, "Key achievements: " + "; ".join(f"{t}: {' '.join(s)}" for _, _, t, s in C.ACHIEVEMENTS), theme)
    a = o.append
    for i, (metric, label, title, story) in enumerate(C.ACHIEVEMENTS):
        x = 28 + (i % cols) * (tw + gap)
        y = 28 + (i // cols) * (th + gap)
        a(f'<rect x="{x:.1f}" y="{y}" width="{tw:.1f}" height="{th}" rx="12" fill="{theme.surface}" stroke="{theme.border}"/>')
        a(f'<rect x="{x:.1f}" y="{y + 20}" width="3" height="{th - 40}" rx="1.5" fill="{theme.accent}"/>')
        a(f'<text x="{x + 24:.1f}" y="{y + 46}" class="s" font-size="26" font-weight="800" fill="{theme.text}">{escape(metric)}'
          f'<tspan dx="10" class="m" font-size="9.5" font-weight="600" letter-spacing="1.2" fill="{theme.accent}">'
          f'{escape(label)}</tspan></text>')
        a(f'<text x="{x + 24:.1f}" y="{y + 74}" class="s" font-size="14" font-weight="700" fill="{theme.text}">{escape(title)}</text>')
        for j, ln in enumerate(story):
            a(f'<text x="{x + 24:.1f}" y="{y + 96 + j * 17}" class="s" font-size="12" fill="{theme.muted}">{escape(ln)}</text>')
    a("</svg>")
    return "".join(o)


# --------------------------------------------------------------------------- core competencies

def competencies(theme: Theme) -> str:
    most = max(len(items) for _, items in C.COMPETENCIES)
    H = 99 + (most - 1) * 24 + 40
    o = _open(W, H, "Core competencies: " + "; ".join(f"{t}: {', '.join(i)}" for t, i in C.COMPETENCIES), theme)
    a = o.append
    n = len(C.COMPETENCIES)
    cw = (W - 56 - (n - 1) * 14) / n
    for k, (title, items) in enumerate(C.COMPETENCIES):
        x = 28 + k * (cw + 14)
        a(f'<rect x="{x:.1f}" y="24" width="{cw:.1f}" height="{H - 48}" rx="12" fill="{theme.surface}" stroke="{theme.border}"/>')
        a(f'<text x="{x + 20:.1f}" y="56" class="m" font-size="10.5" font-weight="700" fill="{theme.accent}">0{k + 1}</text>')
        a(f'<text x="{x + 44:.1f}" y="56" class="s" font-size="15" font-weight="700" fill="{theme.text}">{escape(title)}</text>')
        a(f'<line x1="{x + 20:.1f}" y1="72" x2="{x + cw - 20:.1f}" y2="72" stroke="{theme.border}"/>')
        for i, item in enumerate(items):
            y = 99 + i * 24
            a(f'<circle cx="{x + 23.5:.1f}" cy="{y - 4.5}" r="3" fill="{theme.levels[4] if i % 2 == 0 else theme.levels[3]}"/>')
            a(f'<text x="{x + 36:.1f}" y="{y}" class="s" font-size="13" fill="{theme.text}">{escape(item)}</text>')
    a("</svg>")
    return "".join(o)


# --------------------------------------------------------------------------- tech stack

def stack(theme: Theme) -> str:
    tile, gap, label_w = 78, 12, 196
    tier_h = tile + 34
    chips, cx, line = [], 100.0, 0
    for m in C.STACK_METHODS:
        w = _text_w(m, 11.5) + 26
        if cx + w > W - 28:
            cx, line = 100.0, line + 1
        chips.append((m, cx, w, line))
        cx += w + 8
    H = 24 + len(C.STACK) * (tier_h + 14) + 32 + (line + 1) * 32
    o = _open(W, H, "Tech stack. " + " ".join(f"{t.title()}: {', '.join(n for _, n, _ in items)}."
                                             for t, _, items in C.STACK)
              + " Methods: " + ", ".join(C.STACK_METHODS) + ".", theme)
    a = o.append
    fills = (theme.accent, theme.levels[3], theme.levels[2])
    y = 24
    for k, (tier, sub, items) in enumerate(C.STACK):
        a(f'<rect x="28" y="{y}" width="{W - 56}" height="{tier_h}" rx="12" fill="{theme.surface}" stroke="{theme.border}"/>')
        a(f'<rect x="28" y="{y + 18}" width="3" height="{tier_h - 36}" rx="1.5" fill="{fills[k]}"/>')
        a(f'<text x="48" y="{y + 44}" class="m" font-size="10.5" font-weight="700" letter-spacing="1.4" '
          f'fill="{theme.text}">{escape(tier)}</text>')
        a(f'<text x="48" y="{y + 62}" class="s" font-size="11.5" fill="{theme.muted}">{escape(sub)}</text>')
        a(f'<text x="48" y="{y + 80}" class="m" font-size="9.5" fill="{theme.faint}">{len(items)} tools</text>')
        x = 28 + label_w
        for mono, name, note in items:
            ty = y + 12
            a(f'<rect x="{x}" y="{ty}" width="{tile}" height="{tile - 18}" rx="10" fill="{theme.background}" '
              f'stroke="{theme.border}"/>')
            size = 20 if len(mono) <= 2 else (17 if len(mono) == 3 else 14)
            a(f'<text x="{x + tile / 2}" y="{ty + 38}" text-anchor="middle" class="m" font-size="{size}" '
              f'font-weight="800" fill="{fills[k]}">{escape(mono)}</text>')
            a(f'<text x="{x + tile / 2}" y="{ty + tile + 2}" text-anchor="middle" class="s" font-size="11" '
              f'font-weight="600" fill="{theme.text}">{escape(name)}</text>')
            a(f'<text x="{x + tile / 2}" y="{ty + tile + 16}" text-anchor="middle" class="s" font-size="9.5" '
              f'fill="{theme.faint}">{escape(note)}</text>')
            x += tile + gap
        y += tier_h + 14
    a(f'<text x="28" y="{y + 16}" class="m" font-size="9.5" font-weight="700" letter-spacing="1.4" '
      f'fill="{theme.muted}">METHODS</text>')
    for m, x, w, ln in chips:
        cy = y + 1 + ln * 32
        a(f'<rect x="{x:.1f}" y="{cy}" width="{w:.1f}" height="24" rx="12" fill="{theme.surface}" stroke="{theme.border}"/>')
        a(f'<text x="{x + 13:.1f}" y="{cy + 16.5}" class="s" font-size="11.5" fill="{theme.text}">{escape(m)}</text>')
    a("</svg>")
    return "".join(o)


# --------------------------------------------------------------------------- typing headline

TYPE_CHAR, TYPE_HOLD, TYPE_ERASE_CHAR, TYPE_GAP = 0.055, 1.6, 0.018, 0.35


def typing_timeline() -> tuple[float, list[tuple[float, float, float, float]]]:
    """Total loop and, per line, (start, typed, erase start, end) in seconds."""
    t, slots = 0.0, []
    for line in C.TYPING:
        typed = t + len(line) * TYPE_CHAR
        erase = typed + TYPE_HOLD
        end = erase + len(line) * TYPE_ERASE_CHAR
        slots.append((t, typed, erase, end))
        t = end + TYPE_GAP
    return t, slots


def typing(theme: Theme) -> str:
    H, size = 56, 17
    cw = size * 0.6  # monospace advance
    loop, slots = typing_timeline()
    o = _open(W, H, "Om Modi: " + " / ".join(C.TYPING), theme, frame=False)
    a = o.append
    a(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="12" fill="{theme.surface}" stroke="{theme.border}"/>')
    a(f'<text x="28" y="34" class="m" font-size="{size}" font-weight="700" fill="{theme.accent}">&gt;</text>')
    x0 = 52
    dur = f"{loop:.3f}s"
    for i, (line, (start, typed, erase, end)) in enumerate(zip(C.TYPING, slots)):
        n = len(line)
        # Step the clip width one character at a time while typing and erasing.
        keys, vals = [0.0], [0.0]
        for k in range(1, n + 1):
            keys.append(start + k * TYPE_CHAR)
            vals.append(k * cw + 2)
        keys.append(erase)
        vals.append(n * cw + 2)
        for k in range(1, n + 1):
            keys.append(erase + k * TYPE_ERASE_CHAR)
            vals.append((n - k) * cw)
        keys.append(loop)
        vals.append(0)
        kt = ";".join(f"{min(1.0, k / loop):.4f}" for k in keys)
        vv = ";".join(f"{v:.1f}" for v in vals)
        a(f'<clipPath id="tc{i}"><rect x="{x0}" y="8" width="0" height="40">'
          f'<animate attributeName="width" calcMode="discrete" dur="{dur}" repeatCount="indefinite" '
          f'keyTimes="{kt}" values="{vv}"/></rect></clipPath>')
        a(f'<text x="{x0}" y="34" class="m" font-size="{size}" fill="{theme.text}" clip-path="url(#tc{i})" '
          f'textLength="{n * cw:.1f}" lengthAdjust="spacingAndGlyphs">{escape(line)}</text>')
        # Cursor follows the typed text.
        cx = ";".join(f"{x0 + v:.1f}" for v in vals)
        vis = ";".join("1" if start - 0.001 <= k < end - 0.001 else "0" for k in keys)
        a(f'<rect x="{x0}" y="19" width="9" height="20" rx="1" fill="{theme.accent}" opacity="0">'
          f'<animate attributeName="x" calcMode="discrete" dur="{dur}" repeatCount="indefinite" keyTimes="{kt}" values="{cx}"/>'
          f'<animate attributeName="opacity" calcMode="discrete" dur="{dur}" repeatCount="indefinite" keyTimes="{kt}" '
          f'values="{vis}"/></rect>')
    a("</svg>")
    return "".join(o)


def all_cards(theme: Theme) -> dict[str, str]:
    cards = {
        "hero": hero(theme),
        "interests": interests(theme),
        "projects": projects(theme),
        "impact": impact(theme),
        "experience": experience(theme),
        "education": education(theme),
        "achievements": achievements(theme),
        "stack": stack(theme),
        "typing": typing(theme),
        "competencies": competencies(theme),
    }
    for key in C.LINKS:
        cards[f"btn-{key}"] = button(key, theme, primary=(key == "linkedin"))
    return cards
