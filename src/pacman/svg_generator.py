"""Render the Pac-Man contribution arcade as a self-contained animated SVG.

Animation is SMIL (``<animate>``/``<animateTransform>``), which works inside an
``<img>`` on GitHub. No scripts and no external resources are used, so GitHub's
image sanitiser leaves it intact.

Every animation shares one duration and starts at 0, so all parts stay in sync
and the whole scene loops seamlessly.
"""

from __future__ import annotations

from xml.sax.saxutils import escape

from .animation import ANGLE, VECTOR, Timeline, build_timeline, wall_segments
from .config import ArcadeConfig
from .contribution_data import Calendar
from .themes import FONT_MONO, FONT_SANS, GHOST_COLOURS, Theme

WIDTH = 880
GRID_TOP = 78
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

PAC_R = 5.7
GHOST_SCALE = 0.86  # ghosts fit inside a 1-cell maze corridor
TOLERANCE = 0.5  # px
GHOST_BODY_A = "M-6,6V0A6,6 0 0 1 6,0V6L4,4L2,6L0,4L-2,6L-4,4Z"
GHOST_BODY_B = "M-6,6V0A6,6 0 0 1 6,0V6L5,4L3,6L1,4L-1,6L-3,4L-5,6Z"


def _n(v: float) -> str:
    """Compact number formatting for SVG attributes."""
    s = f"{v:.3f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _kt(step: int, steps: int) -> str:
    return _n(step / steps) if step else "0"


def _pac_d(half_angle_deg: float) -> str:
    import math

    a = math.radians(half_angle_deg)
    x, y = PAC_R * math.cos(a), PAC_R * math.sin(a)
    return f"M0,0L{_n(x)},{_n(-y)}A{_n(PAC_R)},{_n(PAC_R)} 0 1 0 {_n(x)},{_n(y)}Z"


def discrete(attr: str, states: list[str], steps: int, dur: str, type_: str | None = None) -> str:
    """A discrete animation that only records the steps where the value changes."""
    keys, vals = [], []
    for s, v in enumerate(states):
        if not vals or v != vals[-1]:
            keys.append(_kt(s, steps))
            vals.append(v)
    if len(vals) == 1:
        return ""
    tag = "animateTransform" if type_ else "animate"
    t = f' type="{type_}"' if type_ else ""
    return (
        f'<{tag} attributeName="{attr}"{t} calcMode="discrete" dur="{dur}" repeatCount="indefinite" '
        f'keyTimes="{";".join(keys)}" values="{";".join(vals)}"/>'
    )


def linear_translate(points: list[tuple[float, float]], steps: int, dur: str) -> str:
    """Linear motion, dropping intermediate key points on straight constant-speed runs."""
    # Greedy simplification: extend each segment while every skipped key point stays
    # within TOLERANCE pixels of where linear interpolation would place it.
    keep = [0]
    i, n = 0, len(points)
    while i < n - 1:
        j = i + 1
        while j + 1 < n and all(
            abs(points[i][0] + (points[j + 1][0] - points[i][0]) * (k - i) / (j + 1 - i) - points[k][0]) <= TOLERANCE
            and abs(points[i][1] + (points[j + 1][1] - points[i][1]) * (k - i) / (j + 1 - i) - points[k][1]) <= TOLERANCE
            for k in range(i + 1, j + 1)
        ):
            j += 1
        keep.append(j)
        i = j
    keys = ";".join(_kt(i, steps) for i in keep)
    vals = ";".join(f"{_n(points[i][0])},{_n(points[i][1])}" for i in keep)
    return (
        f'<animateTransform attributeName="transform" type="translate" calcMode="linear" dur="{dur}" '
        f'repeatCount="indefinite" keyTimes="{keys}" values="{vals}"/>'
    )


class _Layout:
    def __init__(self, cal: Calendar, cfg: ArcadeConfig):
        self.cfg = cfg
        self.cols = len(cal.weeks)
        grid_w = self.cols * cfg.stride - cfg.gap
        self.x0 = round((WIDTH - grid_w) / 2 + 12)
        self.y0 = GRID_TOP
        self.grid_w = grid_w
        self.grid_h = 7 * cfg.stride - cfg.gap
        self.height = self.y0 + self.grid_h + 66

    def cell_xy(self, col: int, row: int) -> tuple[float, float]:
        return self.x0 + col * self.cfg.stride, self.y0 + row * self.cfg.stride

    def centre(self, col: float, row: float) -> tuple[float, float]:
        h = self.cfg.cell / 2
        return self.x0 + col * self.cfg.stride + h, self.y0 + row * self.cfg.stride + h


def _ghost_icon(x: float, y: float, colour: str, theme: Theme, scale: float = 0.8) -> str:
    return (
        f'<g transform="translate({_n(x)},{_n(y)}) scale({scale})">'
        f'<path d="{GHOST_BODY_A}" fill="{colour}"/>'
        f'<ellipse cx="-2.4" cy="-0.6" rx="1.9" ry="2.3" fill="#fff"/><ellipse cx="2.4" cy="-0.6" rx="1.9" ry="2.3" fill="#fff"/>'
        f'<circle cx="-1.8" cy="-0.4" r="1.1" fill="#1e3a8a"/><circle cx="3" cy="-0.4" r="1.1" fill="#1e3a8a"/></g>'
    )


def maze(tl: Timeline, lay: "_Layout", theme: Theme) -> str:
    """Arcade-style maze: an outer wall plus random horizontal and vertical road blocks.

    Wall positions come from ``tl.walls`` (seeded random; every square stays
    reachable). Walls are drawn in the gutters between squares.
    """
    cfg = lay.cfg
    half = cfg.gap / 2
    st = cfg.stride
    segs = []
    for kind, g, a, b in wall_segments(tl.walls):
        if kind == "v":
            x = lay.x0 + (g + 1) * st - half
            segs.append(f"M{_n(x)} {_n(lay.y0 + a * st - half)}V{_n(lay.y0 + (b + 1) * st - half)}")
        else:
            y = lay.y0 + (g + 1) * st - half
            segs.append(f"M{_n(lay.x0 + a * st - half)} {_n(y)}H{_n(lay.x0 + (b + 1) * st - half)}")
    d = "".join(segs)
    w, h = lay.cols * st, 7 * st
    x0, y0 = lay.x0 - half, lay.y0 - half
    walls = f'<path d="{d}" stroke-width="4" opacity=".16"/><path d="{d}" stroke-width="2"/>' if d else ""
    return (
        f'<g fill="none" stroke="{theme.wall}" stroke-linecap="round" stroke-linejoin="round">'
        f'<rect x="{_n(x0 - 4)}" y="{_n(y0 - 4)}" width="{_n(w + 8)}" height="{_n(h + 8)}" rx="8" stroke-width="1.4" opacity=".55"/>'
        f'<rect x="{_n(x0)}" y="{_n(y0)}" width="{_n(w)}" height="{_n(h)}" rx="4" stroke-width="2"/>'
        f"{walls}</g>"
    )


def render_arcade(cal: Calendar, theme: Theme, login: str, cfg: ArcadeConfig | None = None,
                  timeline: Timeline | None = None) -> str:
    cfg = cfg or ArcadeConfig()
    tl = timeline or build_timeline(cal, cfg)
    lay = _Layout(cal, cfg)
    steps = tl.steps
    dur = f"{_n(steps * cfg.step_seconds)}s"
    W, H = WIDTH, lay.height
    out: list[str] = []
    a = out.append

    total_txt = f"{cal.total:,} contribution{'s' if cal.total != 1 else ''} in the last year"
    first, last = cal.days[0].date, cal.days[-1].date
    a(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
        f'role="img" aria-labelledby="t d">'
    )
    a(f'<title id="t">Pac-Man contribution arcade for {escape(login)}</title>')
    a(
        f'<desc id="d">Pac-Man explores {escape(login)}\'s real GitHub contribution calendar from '
        f'{first.isoformat()} to {last.isoformat()} ({escape(total_txt)}), hunting a coin on every day with contributions '
        f'through a randomly generated maze while Blinky, Pinky, Inky and Clyde hunt him.</desc>'
    )
    a(
        f'<style>.m{{font-family:{FONT_MONO}}}.s{{font-family:{FONT_SANS}}}</style>'
    )
    a(f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="14" fill="{theme.background}" stroke="{theme.border}"/>')

    # Header ---------------------------------------------------------------
    hx = lay.x0 - 34
    a(f'<g transform="translate({hx + 6},31)"><path d="{_pac_d(35)}" fill="{theme.pacman}"/></g>')
    a(
        f'<text x="{hx + 20}" y="35" class="m" font-size="11.5" font-weight="700" letter-spacing="2.4" '
        f'fill="{theme.text}">PAC-MAN <tspan fill="{theme.accent}">CONTRIBUTION ARCADE</tspan></text>'
    )
    a(
        f'<text x="{lay.x0 + lay.grid_w}" y="35" text-anchor="end" class="s" font-size="12" '
        f'fill="{theme.muted}">{escape(total_txt)}</text>'
    )

    # Month and weekday labels ---------------------------------------------------
    last_label_col = -10
    prev_month = None
    labels: list[tuple[int, str]] = []
    for col, week in enumerate(cal.weeks):
        m = week[0].date.month
        if m != prev_month:
            if col - last_label_col >= 3 and not (col == 0 and len(week) < 4):
                labels.append((col, MONTHS[m - 1]))
                last_label_col = col
            prev_month = m
    for col, name in labels:
        x, _ = lay.cell_xy(col, 0)
        a(f'<text x="{_n(x)}" y="{lay.y0 - 13}" class="s" font-size="10" fill="{theme.muted}">{name}</text>')
    for row, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        _, y = lay.cell_xy(0, row)
        a(
            f'<text x="{lay.x0 - 13}" y="{_n(y + 8.5)}" text-anchor="end" class="s" font-size="10" '
            f'fill="{theme.muted}">{name}</text>'
        )

    # Maze ------------------------------------------------------------------------
    a(maze(tl, lay, theme))

    # Cells ----------------------------------------------------------------------
    a("<g>")
    for col, week in enumerate(cal.weeks):
        for d in week:
            x, y = lay.cell_xy(col, d.weekday)
            fill = theme.levels[d.level]
            attrs = f'x="{_n(x)}" y="{_n(y)}" width="{cfg.cell}" height="{cfg.cell}" rx="2"'
            step = tl.eat_step.get((col, d.weekday))
            if step is None:
                a(f'<rect {attrs} fill="{fill}"/>')
            else:
                a(
                    f'<rect {attrs} fill="{fill}"><animate attributeName="fill" calcMode="discrete" '
                    f'dur="{dur}" repeatCount="indefinite" keyTimes="0;{_kt(step, steps)}" '
                    f'values="{fill};{theme.eaten}"/></rect>'
                )
    a("</g>")

    # Coins ------------------------------------------------------------------------
    pellet_cells = {(p.col, p.row) for p in tl.pellets}
    a(f'<g fill="{theme.coin}">')
    for (col, row), step in sorted(tl.eat_step.items(), key=lambda kv: kv[1]):
        if (col, row) in pellet_cells:
            continue
        cx, cy = lay.centre(col, row)
        a(
            f'<circle cx="{_n(cx)}" cy="{_n(cy)}" r="1.7"><animate attributeName="r" calcMode="discrete" '
            f'dur="{dur}" repeatCount="indefinite" keyTimes="0;{_kt(step, steps)}" values="1.7;0"/></circle>'
        )
    a("</g>")

    # Power pellets ------------------------------------------------------------------
    for p in tl.pellets:
        cx, cy = lay.centre(p.col, p.row)
        step = tl.eat_step.get((p.col, p.row))
        fade = ("" if step is None else
                f'<animate attributeName="opacity" calcMode="discrete" dur="{dur}" repeatCount="indefinite" '
                f'keyTimes="0;{_kt(step, steps)}" values="1;0"/>')
        a(
            f'<g>{fade}'
            f'<circle cx="{_n(cx)}" cy="{_n(cy)}" r="6.5" fill="{theme.pellet}" opacity=".22">'
            f'<animate attributeName="r" values="4.5;7.5;4.5" dur="1.1s" repeatCount="indefinite"/></circle>'
            f'<circle cx="{_n(cx)}" cy="{_n(cy)}" r="3.2" fill="{theme.pellet}">'
            f'<animate attributeName="r" values="2.6;3.6;2.6" dur="1.1s" repeatCount="indefinite"/></circle></g>'
        )

    # Ghosts ------------------------------------------------------------------------
    for g in tl.ghosts:
        colour = GHOST_COLOURS[g.spec.key]
        pts = [(round(x, 1), round(y, 1)) for x, y in (lay.centre(c, r) for c, r in zip(g.cols, g.rows))]
        body_states = []
        for s in range(steps + 1):
            if tl.frightened[s] and g.visible[s]:
                body_states.append(theme.frightened_flash if tl.flashing[s] and s % 2 else theme.frightened)
            else:
                body_states.append(colour)
        scared = ["1" if tl.frightened[s] else "0" for s in range(steps + 1)]
        calm = ["0" if tl.frightened[s] else "1" for s in range(steps + 1)]
        pupils = [f"{_n(VECTOR[d][0] * 0.9)},{_n(VECTOR[d][1] * 0.9)}" for d in g.direction]
        vis = ["1" if v else "0" for v in g.visible]
        vis_anim = discrete("opacity", vis, steps, dur)
        a(f'<g opacity="{"0" if vis_anim else "1"}">{vis_anim}')
        a(f'<g>{linear_translate(pts, steps, dur)}<g transform="scale({GHOST_SCALE})">')
        a(
            f'<path d="{GHOST_BODY_A}" fill="{colour}">'
            f'<animate attributeName="d" values="{GHOST_BODY_A};{GHOST_BODY_B}" calcMode="discrete" dur=".36s" repeatCount="indefinite"/>'
            f'{discrete("fill", body_states, steps, dur)}</path>'
        )
        a(
            f'<g>{discrete("opacity", calm, steps, dur)}'
            f'<ellipse cx="-2.4" cy="-0.6" rx="1.9" ry="2.3" fill="#fff"/>'
            f'<ellipse cx="2.4" cy="-0.6" rx="1.9" ry="2.3" fill="#fff"/>'
            f'<g>{discrete("transform", pupils, steps, dur, type_="translate")}'
            f'<circle cx="-2.4" cy="-0.6" r="1.1" fill="#1e3a8a"/><circle cx="2.4" cy="-0.6" r="1.1" fill="#1e3a8a"/></g></g>'
        )
        a(
            f'<g opacity="0">{discrete("opacity", scared, steps, dur)}'
            f'<rect x="-3.2" y="-2" width="1.6" height="1.6" fill="#fde68a"/><rect x="1.6" y="-2" width="1.6" height="1.6" fill="#fde68a"/>'
            f'<path d="M-4,2.6l1.3,-1l1.3,1l1.4,-1l1.4,1l1.3,-1l1.3,1" fill="none" stroke="#fde68a" stroke-width=".9"/></g>'
        )
        a("</g></g></g>")

    # Pac-Man -------------------------------------------------------------------------
    pac_pts = [(round(x, 1), round(y, 1)) for x, y in (lay.centre(c, r) for c, r in zip(tl.pac_cols, tl.pac_rows))]
    angles = [str(ANGLE[d]) for d in tl.pac_direction]
    a(f'<g>{linear_translate(pac_pts, steps, dur)}')
    a(f'<g>{discrete("transform", angles, steps, dur, type_="rotate")}')
    a(
        f'<path d="{_pac_d(42)}" fill="{theme.pacman}">'
        f'<animate attributeName="d" values="{_pac_d(42)};{_pac_d(2)};{_pac_d(42)}" dur=".3s" repeatCount="indefinite"/>'
        f"</path></g></g>"
    )

    # READY! / LEVEL CLEAR overlays ----------------------------------------------------
    cx = lay.x0 + lay.grid_w / 2
    cy = lay.y0 + lay.grid_h / 2
    ready_y = lay.y0 + 5 * cfg.stride + cfg.cell / 2  # below the ghost house, as in the arcade
    ready = ["1" if s < tl.ready_steps else "0" for s in range(steps + 1)]
    clear = ["1" if s >= tl.clear_start + 3 else "0" for s in range(steps + 1)]
    if tl.time_up:
        end_title = "TIME UP"
        end_note = f"{len(tl.eat_step)} of {tl.coins_total} active days cleared"
    else:
        end_title = "LEVEL CLEAR"
        end_note = f"{cal.total:,} contributions eaten"
    a(
        f'<g>{discrete("opacity", ready, steps, dur)}'
        f'<rect x="{_n(cx - 52)}" y="{_n(ready_y - 13)}" width="104" height="26" rx="6" fill="{theme.background}" opacity=".9"/>'
        f'<text x="{_n(cx)}" y="{_n(ready_y + 4.5)}" text-anchor="middle" class="m" font-size="13" font-weight="700" '
        f'letter-spacing="3" fill="{theme.pacman}">READY!</text></g>'
    )
    a(
        f'<g opacity="0">{discrete("opacity", clear, steps, dur)}'
        f'<rect x="{_n(cx - 120)}" y="{_n(cy - 22)}" width="240" height="44" rx="8" fill="{theme.background}" opacity=".93" stroke="{theme.border}"/>'
        f'<text x="{_n(cx)}" y="{_n(cy - 2)}" text-anchor="middle" class="m" font-size="13" font-weight="700" '
        f'letter-spacing="3" fill="{theme.accent}">{end_title}</text>'
        f'<text x="{_n(cx)}" y="{_n(cy + 13)}" text-anchor="middle" class="s" font-size="10.5" fill="{theme.muted}">'
        f'{escape(end_note)}</text></g>'
    )

    # Footer legend ----------------------------------------------------------------------
    fy = lay.y0 + lay.grid_h + 34
    x = lay.x0
    a(f'<text x="{x}" y="{fy + 4}" class="s" font-size="10.5" fill="{theme.muted}">Less</text>')
    x += 28
    for lvl in range(5):
        a(f'<rect x="{x}" y="{fy - 5}" width="10" height="10" rx="2" fill="{theme.levels[lvl]}"/>')
        x += 13
    a(f'<text x="{x + 3}" y="{fy + 4}" class="s" font-size="10.5" fill="{theme.muted}">More</text>')
    x += 50
    a(f'<circle cx="{x}" cy="{fy}" r="1.9" fill="{theme.coin}"/>')
    a(f'<text x="{x + 8}" y="{fy + 4}" class="s" font-size="10.5" fill="{theme.muted}">Coin: active day</text>')
    x += 108
    a(f'<circle cx="{x}" cy="{fy}" r="3.2" fill="{theme.pellet}"/>')
    a(f'<text x="{x + 9}" y="{fy + 4}" class="s" font-size="10.5" fill="{theme.muted}">Power pellet: top day</text>')
    gx = lay.x0 + lay.grid_w
    for g in reversed(cfg.ghosts):
        label = g.name
        width = len(label) * 6.2 + 26
        gx -= width
        a(_ghost_icon(gx + 6, fy - 0.5, GHOST_COLOURS[g.key], theme))
        a(f'<text x="{_n(gx + 15)}" y="{fy + 4}" class="m" font-size="10" fill="{theme.muted}">{label}</text>')

    a("</svg>")
    return "".join(out)
