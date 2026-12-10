"""Game logic: random maze, Pac-Man's coin hunt, power pellets and ghosts.

* The maze is built over the real calendar squares (weeks stay columns,
  weekdays stay rows, exactly as on GitHub). A random spanning tree guarantees
  every square is reachable; extra random openings turn it into scattered road
  blocks rather than a dense labyrinth. Walls run both horizontally and
  vertically, and the pattern is seeded from the date, so it changes every day.
* Pac-Man hunts coins like the arcade: from where he stands he heads for the
  nearest uneaten coin through the maze, so his route is a natural mix of
  horizontal and vertical moves.
* Ghosts roam the maze at random: at every junction they pick a new direction,
  never reverse unless trapped and never pass through walls. Each has a small
  personality bias (Blinky leans towards Pac-Man, Clyde only when far away,
  Inky is pure chance).

Everything is computed as a discrete timeline of steps; ``svg_generator``
turns the timeline into SMIL animation.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from .config import ArcadeConfig, GhostSpec
from .contribution_data import Calendar, Day

RIGHT, LEFT, DOWN, UP = "right", "left", "down", "up"
ANGLE = {RIGHT: 0, DOWN: 90, LEFT: 180, UP: 270}
VECTOR = {RIGHT: (1, 0), LEFT: (-1, 0), DOWN: (0, 1), UP: (0, -1)}

Pos = tuple[int, int]
Edge = frozenset  # frozenset of two adjacent positions


def edge(a: Pos, b: Pos) -> Edge:
    return frozenset((a, b))


def direction_of(a: Pos, b: Pos) -> str:
    dx, dy = b[0] - a[0], b[1] - a[1]
    for name, vec in VECTOR.items():
        if vec == (dx, dy):
            return name
    raise ValueError(f"{a} and {b} are not adjacent")


@dataclass(frozen=True)
class Node:
    col: int
    row: int
    day: Day | None  # None for gap squares Pac-Man passes over (e.g. future days)

    @property
    def pos(self) -> Pos:
        return (self.col, self.row)


@dataclass
class GhostTrack:
    spec: GhostSpec
    cols: list[float]       # fractional grid position per step
    rows: list[float]
    visible: list[bool]
    direction: list[str]
    moves: list[tuple[Pos, Pos]] = field(default_factory=list)  # every edge travelled


@dataclass
class Timeline:
    path: list[Node]
    steps: int                       # number of step intervals; there are steps+1 key states
    pac_index: list[int]
    pac_direction: list[str]
    eat_step: dict[Pos, int]
    pellets: list[Node]
    frightened: list[bool]
    flashing: list[bool]
    ghosts: list[GhostTrack]
    walls: set[Edge]
    ready_steps: int
    clear_start: int
    seed: int


# --------------------------------------------------------------------------- route

def calendar_nodes(cal: Calendar) -> dict[Pos, Day]:
    return {(col, d.weekday): d for col, week in enumerate(cal.weeks) for d in week}


def all_edges(nodes) -> list[Edge]:
    out = []
    for (c, r) in sorted(nodes):
        for q in ((c + 1, r), (c, r + 1)):
            if q in nodes:
                out.append(edge((c, r), q))
    return out


def build_maze(nodes, rng: random.Random, openness: float) -> set[Edge]:
    """Return the set of walls. Random spanning tree (Kruskal) + random extra openings."""
    edges = all_edges(nodes)
    rng.shuffle(edges)
    parent = {p: p for p in nodes}

    def find(p):
        while parent[p] != p:
            parent[p] = parent[parent[p]]
            p = parent[p]
        return p

    walls: set[Edge] = set()
    for e in edges:
        a, b = tuple(e)
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb          # tree edge: always open
        elif rng.random() >= openness:
            walls.add(e)             # loop edge: wall unless randomly opened
    return walls


def build_route(nodes, walls: set[Edge], start: Pos, targets, rng: random.Random) -> list[Pos]:
    """Greedy coin hunt: repeatedly walk the shortest maze path to the nearest uneaten coin."""
    graph = neighbours(set(nodes), walls)
    remaining = set(targets) - {start}
    route = [start]
    cur = start
    while remaining:
        prev = {cur: None}
        frontier = [cur]
        found = None
        while frontier and found is None:
            nxt = []
            for p in frontier:
                opts = graph[p][:]
                rng.shuffle(opts)  # random tie-breaks keep the hunt from looking mechanical
                for q in opts:
                    if q not in prev:
                        prev[q] = p
                        if q in remaining:
                            found = q
                            break
                        nxt.append(q)
                if found is not None:
                    break
            frontier = nxt
        if found is None:
            raise ValueError("Maze is not connected")
        leg = []
        q = found
        while q != cur:
            leg.append(q)
            q = prev[q]
        leg.reverse()
        for q in leg:
            remaining.discard(q)  # coins on the way are eaten too
        route.extend(leg)
        cur = found
    return route


def directions(path: list[Node]) -> list[str]:
    for a, b in zip(path, path[1:]):
        if abs(a.col - b.col) + abs(a.row - b.row) != 1:
            raise ValueError(f"Path is not contiguous between {a} and {b}")
    dirs = [direction_of(a.pos, b.pos) for a, b in zip(path, path[1:])]
    dirs.append(dirs[-1] if dirs else DOWN)
    return dirs


def choose_pellets(path: list[Node], count: int, min_spacing: int) -> list[Node]:
    """Highest-count days become power pellets, kept apart along the route."""
    first: dict[Pos, int] = {}
    for i, n in enumerate(path):
        first.setdefault(n.pos, i)
    ranked = sorted(
        ((first[n.pos], n) for n in {n.pos: n for n in path}.values() if n.day and n.day.count > 0),
        key=lambda t: (-t[1].day.count, t[1].day.date),  # type: ignore[union-attr]
    )
    chosen: list[tuple[int, Node]] = []
    for i, n in ranked:
        if len(chosen) >= count:
            break
        if all(abs(i - j) >= min_spacing for j, _ in chosen):
            chosen.append((i, n))
    return [n for _, n in sorted(chosen, key=lambda t: t[0])]


# --------------------------------------------------------------------------- maze

def wall_segments(walls: set[Edge]) -> list[tuple[str, int, int, int]]:
    """Merge wall edges into drawable runs.

    ("v", gutter_col, first_row, last_row): wall between columns gutter_col and gutter_col+1
    ("h", gutter_row, first_col, last_col): wall between rows gutter_row and gutter_row+1
    """
    lines: dict[tuple[str, int], list[int]] = {}
    for e in walls:
        (c1, r1), (c2, r2) = sorted(e)
        if r1 == r2:
            lines.setdefault(("v", c1), []).append(r1)
        else:
            lines.setdefault(("h", r1), []).append(c1)
    runs = []
    for (kind, g), idx in sorted(lines.items()):
        idx.sort()
        start = prev = idx[0]
        for k in idx[1:]:
            if k != prev + 1:
                runs.append((kind, g, start, prev))
                start = k
            prev = k
        runs.append((kind, g, start, prev))
    return runs


def boundary_walls(nodes) -> set[Edge]:
    """Walls between calendar squares and empty grid slots (before the first / after the last day)."""
    out = set()
    for (c, r) in nodes:
        for q in ((c + 1, r), (c - 1, r), (c, r + 1), (c, r - 1)):
            if q not in nodes and 0 <= q[1] <= 6 and q[0] >= 0 and q[0] <= max(p[0] for p in nodes):
                out.add(edge((c, r), q))
    return out


def neighbours(nodes: set[Pos], walls: set[Edge]) -> dict[Pos, list[Pos]]:
    graph: dict[Pos, list[Pos]] = {}
    for p in nodes:
        graph[p] = [
            q for dx, dy in VECTOR.values()
            if (q := (p[0] + dx, p[1] + dy)) in nodes and edge(p, q) not in walls
        ]
    return graph


# --------------------------------------------------------------------------- ghosts

def _dist(a: Pos, b: Pos) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def ghost_starts(path: list[Node], cols: int, count: int, extra=None) -> list[Pos]:
    """Ghosts wait side by side in the middle of the calendar, like the ghost house."""
    nodes = {n.pos for n in path} | set(extra or ())
    mid = cols // 2
    offsets = [-2, -1, 1, 2, -3, 3, -4, 4]
    starts = []
    for off in offsets:
        p = (mid + off, 3)
        if p in nodes:
            starts.append(p)
        if len(starts) == count:
            return starts
    return [path[len(path) // 2].pos] * count


def simulate_ghost(
    spec: GhostSpec,
    start: Pos,
    graph: dict[Pos, list[Pos]],
    path: list[Node],
    pac_index: list[int],
    frightened: list[bool],
    ready_steps: int,
    rng: random.Random,
) -> GhostTrack:
    release = ready_steps + spec.release_step
    last = len(path) - 1
    cur, nxt, prev = start, None, None
    prog = 0.0
    cols, rows, visible, dirs = [], [], [], []
    moves: list[tuple[Pos, Pos]] = []
    facing = DOWN

    def choose(at: Pos, came: Pos | None, step: int) -> Pos:
        options = [q for q in graph[at] if q != came] or list(graph[at]) or [at]
        pac_i = pac_index[step]
        pac_now = path[pac_i].pos
        pac_next = path[min(pac_i + 1, last)].pos
        safe = [q for q in options if q not in (pac_now, pac_next)]
        options = safe or options
        if frightened[step]:
            if rng.random() < 0.7:  # flee
                return max(options, key=lambda q: (_dist(q, pac_now), rng.random()))
            return rng.choice(options)
        target = None
        if spec.personality == "chaser" and rng.random() < spec.bias:
            target = pac_now
        elif spec.personality == "ambusher" and rng.random() < spec.bias:
            target = path[min(pac_i + 4, last)].pos
        elif spec.personality == "shy" and _dist(at, pac_now) > 10 and rng.random() < spec.bias:
            target = pac_now
        if target is not None:
            return min(options, key=lambda q: (_dist(q, target), rng.random()))
        return rng.choice(options)

    for step in range(len(pac_index)):
        if step >= release and graph.get(cur):
            if nxt is None:
                nxt = choose(cur, prev, step)
            speed = spec.speed
            if spec.personality == "chaser" and pac_index[step] > 0.75 * last:
                speed += 0.1  # "Cruise Elroy": Blinky speeds up near the end
            if frightened[step]:
                speed = 0.45  # frightened ghosts slow down, as in the arcade
            prog += speed
            while prog >= 1.0 and nxt is not None:
                moves.append((cur, nxt))
                prev, cur = cur, nxt
                prog -= 1.0
                nxt = choose(cur, prev, step)
            if nxt != cur and nxt is not None:
                facing = direction_of(cur, nxt)
            tgt = nxt if nxt is not None else cur
            cols.append(round(cur[0] + (tgt[0] - cur[0]) * prog, 3))
            rows.append(round(cur[1] + (tgt[1] - cur[1]) * prog, 3))
        else:
            cols.append(float(cur[0]))
            rows.append(float(cur[1]))
        visible.append(True)
        dirs.append(facing)
    return GhostTrack(spec=spec, cols=cols, rows=rows, visible=visible, direction=dirs, moves=moves)


# --------------------------------------------------------------------------- timeline

def default_seed(cal: Calendar) -> int:
    """Changes every day, but identical for every run on the same calendar."""
    return cal.days[-1].date.toordinal()


def build_timeline(cal: Calendar, cfg: ArcadeConfig | None = None, seed: int | None = None) -> Timeline:
    cfg = cfg or ArcadeConfig()
    seed = default_seed(cal) if seed is None else seed
    rng = random.Random(seed)
    days = calendar_nodes(cal)
    walls = build_maze(days, rng, cfg.maze_openness)
    coins = [p for p, d in days.items() if d.count > 0]
    start = min(days, key=lambda p: (p[0], p[1]))
    route = build_route(days, walls, start, coins, rng)
    path = [Node(c, r, days[(c, r)]) for c, r in route]
    dirs = directions(path)
    last = len(path) - 1
    ready = cfg.ready_steps
    clear_start = ready + last
    steps = clear_start + cfg.clear_steps

    pac_index = [min(max(s - ready, 0), last) for s in range(steps + 1)]
    pac_direction = [dirs[min(i, last)] for i in pac_index]

    eat_step: dict[Pos, int] = {}
    for i, node in enumerate(path):
        if node.day and node.day.count > 0:
            eat_step.setdefault(node.pos, ready + i)

    pellets = choose_pellets(path, cfg.power_pellets, cfg.pellet_min_spacing)
    frightened = [False] * (steps + 1)
    flashing = [False] * (steps + 1)
    for p in pellets:
        start = eat_step[p.pos]
        end = min(start + cfg.frightened_steps, clear_start)
        for s in range(start, end):
            frightened[s] = True
    s = 0
    while s <= steps:
        if frightened[s]:
            e = s
            while e + 1 <= steps and frightened[e + 1]:
                e += 1
            for k in range(max(s, e - cfg.frightened_flash_steps + 1), e + 1):
                flashing[k] = True
            s = e + 1
        else:
            s += 1

    cols = len(cal.weeks)
    graph = neighbours(set(days), walls)
    starts = ghost_starts(path, cols, len(cfg.ghosts), extra=days)
    ghosts = [
        simulate_ghost(g, starts[i], graph, path, pac_index, frightened, ready, random.Random(seed * 31 + i))
        for i, g in enumerate(cfg.ghosts)
    ]
    return Timeline(
        path=path,
        steps=steps,
        pac_index=pac_index,
        pac_direction=pac_direction,
        eat_step=eat_step,
        pellets=pellets,
        frightened=frightened,
        flashing=flashing,
        ghosts=ghosts,
        walls=walls | boundary_walls(days),
        ready_steps=ready,
        clear_start=clear_start,
        seed=seed,
    )
