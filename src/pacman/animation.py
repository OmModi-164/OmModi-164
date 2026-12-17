"""Game logic: random maze, Pac-Man's coin hunt, power pellets and ghosts.

* The maze is built over the real calendar squares (weeks stay columns,
  weekdays stay rows, exactly as on GitHub). A random spanning tree guarantees
  every square is reachable; extra random openings turn it into scattered road
  blocks rather than a dense labyrinth. Walls run both horizontally and
  vertically, and the pattern is seeded from the date, so it changes every day.
* Pac-Man and the ghosts are simulated together, step by step, so they react
  to each other. Every ghost is faster than Pac-Man and hunts him through the
  maze (Blinky chases, Pinky ambushes ahead of him, Inky flanks, Clyde chases
  from afar). Pac-Man survives by thinking: before each turn he works out which
  squares he can reach before any ghost, goes for the nearest coin inside that
  safe zone, flees towards open space when there is none, and turns back
  mid-corridor when a ghost cuts him off. Sometimes he takes a risk and slips
  past a ghost for a coin.
* Ghosts can close in but never touch him (``min_gap``). A round lasts at
  most ``round_seconds``: LEVEL CLEAR if he eats every coin in time,
  otherwise TIME UP, and the loop restarts.

Everything is computed as a discrete timeline of steps; ``svg_generator``
turns the timeline into SMIL animation.
"""

from __future__ import annotations

import math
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
    path: list[Node]                 # squares Pac-Man reaches, in order (contiguous; may revisit)
    steps: int                       # number of step intervals; there are steps+1 key states
    pac_index: list[int]             # index into ``path`` of the last square reached, per step
    pac_cols: list[float]            # Pac-Man's exact (fractional) position per step
    pac_rows: list[float]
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
    escapes: int = 0                 # times Pac-Man turned back because a ghost cut him off
    time_up: bool = False            # round ended on the clock before every coin was eaten
    coins_total: int = 0



# --------------------------------------------------------------------------- shared helpers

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


def directions(path: list[Node]) -> list[str]:
    for a, b in zip(path, path[1:]):
        if abs(a.col - b.col) + abs(a.row - b.row) != 1:
            raise ValueError(f"Path is not contiguous between {a} and {b}")
    dirs = [direction_of(a.pos, b.pos) for a, b in zip(path, path[1:])]
    dirs.append(dirs[-1] if dirs else DOWN)
    return dirs


class MazeDistances:
    """Shortest walking distance through the maze, computed lazily per source square."""

    def __init__(self, graph: dict[Pos, list[Pos]]):
        self.graph = graph
        self._cache: dict[Pos, dict[Pos, int]] = {}

    def __call__(self, src: Pos) -> dict[Pos, int]:
        d = self._cache.get(src)
        if d is None:
            d = {src: 0}
            frontier = [src]
            while frontier:
                nxt = []
                for p in frontier:
                    for q in self.graph[p]:
                        if q not in d:
                            d[q] = d[p] + 1
                            nxt.append(q)
                frontier = nxt
            self._cache[src] = d
        return d


def choose_pellets(days: dict[Pos, Day], dist: MazeDistances, count: int, min_spacing: int) -> list[Pos]:
    """Highest-count days become power pellets, kept apart in the maze."""
    ranked = sorted((p for p, d in days.items() if d.count > 0), key=lambda p: (-days[p].count, days[p].date))
    chosen: list[Pos] = []
    for p in ranked:
        if len(chosen) >= count:
            break
        if all(dist(p)[q] >= min_spacing for q in chosen):
            chosen.append(p)
    return chosen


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


# --------------------------------------------------------------------------- movers

def _dist(a: Pos, b: Pos) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def ghost_starts(cols: int, nodes, count: int) -> list[Pos]:
    """Ghosts wait side by side in the middle of the calendar, like the ghost house."""
    mid = cols // 2
    starts = [p for off in (-2, -1, 1, 2, -3, 3, -4, 4) if (p := (mid + off, 3)) in nodes][:count]
    fallback = sorted(nodes, key=lambda p: (_dist(p, (mid, 3)), p))
    while len(starts) < count:
        starts.append(fallback[len(starts) % len(fallback)])
    return starts


@dataclass
class _Mover:
    """Something that walks square to square: at ``cur``, heading for ``nxt``, ``prog`` of the way."""

    cur: Pos
    nxt: Pos | None = None
    prog: float = 0.0
    came: Pos | None = None
    facing: str = DOWN

    def at(self) -> tuple[float, float]:
        if self.nxt is None:
            return float(self.cur[0]), float(self.cur[1])
        return (self.cur[0] + (self.nxt[0] - self.cur[0]) * self.prog,
                self.cur[1] + (self.nxt[1] - self.cur[1]) * self.prog)

    def reverse(self) -> None:
        if self.nxt is not None:
            self.came = None
            self.cur, self.nxt = self.nxt, self.cur
            self.prog = 1.0 - self.prog
            self.facing = direction_of(self.cur, self.nxt)

    def snapshot(self):
        return (self.cur, self.nxt, self.prog, self.came, self.facing)

    def restore(self, snap) -> None:
        self.cur, self.nxt, self.prog, self.came, self.facing = snap


def _gap(a: _Mover, b: _Mover) -> float:
    (ax, ay), (bx, by) = a.at(), b.at()
    return math.hypot(ax - bx, ay - by)


class _Game:
    """Joint simulation of Pac-Man and the four ghosts."""

    def __init__(self, cfg: ArcadeConfig, days: dict[Pos, Day], graph, dist: MazeDistances,
                 start: Pos, pellets: list[Pos], ghost_homes: list[Pos], seed: int):
        self.cfg, self.days, self.graph, self.dist = cfg, days, graph, dist
        self.rng = random.Random(seed)
        self.seed = seed
        self.pellet_set = set(pellets)
        self.remaining = {p for p, d in days.items() if d.count > 0}
        self.total_coins = len(self.remaining)
        self.pac = _Mover(start)
        self.path = [Node(start[0], start[1], days[start])]
        self.eat_step: dict[Pos, int] = {}
        self.fright_until = -1
        self.fright_steps: set[int] = set()
        self.last_coin = cfg.ready_steps
        self.last_reverse = -99
        self.escapes = 0
        self.top_speed = cfg.pac_speed
        self._walk_key, self._walk, self._steps_seen = None, 0.0, 0
        self.time_up = False
        self.fleeing = False
        self.ghosts = [_Mover(h) for h in ghost_homes]
        self.ghost_rngs = [random.Random(seed * 31 + i) for i in range(len(ghost_homes))]
        self.tracks = [GhostTrack(spec=g, cols=[], rows=[], visible=[], direction=[]) for g in cfg.ghosts]
        self.pac_cols: list[float] = []
        self.pac_rows: list[float] = []
        self.pac_dir: list[str] = []
        self.pac_index: list[int] = []

    # ------------------------------------------------------------------ helpers
    def frightened(self, step: int) -> bool:
        return step < self.fright_until

    def scattering(self, step: int) -> bool:
        cycle = self.cfg.chase_steps + self.cfg.scatter_steps
        return (step - self.cfg.ready_steps) % cycle >= self.cfg.chase_steps

    def blocked(self) -> set[Pos]:
        """Squares a ghost is standing on or stepping into: Pac-Man never walks into these."""
        out: set[Pos] = set()
        for g in self.ghosts:
            out.add(g.cur)
            if g.nxt is not None:
                out.add(g.nxt)
        return out

    def released(self, i: int, step: int) -> bool:
        return step >= self.cfg.ready_steps + self.cfg.ghosts[i].release_step

    def ghost_speed(self, i: int, step: int) -> float:
        spec = self.cfg.ghosts[i]
        if self.frightened(step):
            return self.cfg.frightened_speed
        speed = spec.speed
        if spec.personality == "chaser" and len(self.remaining) < 0.25 * self.total_coins:
            speed = min(1.0, speed + 0.06)  # "Cruise Elroy": Blinky speeds up near the end
        return speed

    def ghost_eta(self, step: int):
        """Return f(square) -> steps until the first ghost could be there."""
        entries = []
        fr_left = max(0, self.fright_until - step)
        for i, g in enumerate(self.ghosts):
            spec = self.cfg.ghosts[i]
            delay = max(0, self.cfg.ready_steps + spec.release_step - step)
            delay += fr_left * 0.6  # blue ghosts are only a threat once they recover
            if self.scattering(step):
                delay += 4  # heading for their corners: less of a threat
            entries.append((g, spec.speed, delay))
        cache: dict[Pos, float] = {}

        def eta(x: Pos) -> float:
            v = cache.get(x)
            if v is None:
                v = math.inf
                for g, speed, delay in entries:
                    if g.nxt is None:
                        d = self.dist(g.cur)[x]
                    else:
                        d = min(1 - g.prog + self.dist(g.nxt)[x], g.prog + self.dist(g.cur)[x])
                    v = min(v, delay + d / speed)
                cache[x] = v
            return v

        return eta

    # ------------------------------------------------------------------ Pac-Man
    def decide(self, step: int) -> Pos:
        """Pick Pac-Man's next square: nearest coin he can reach safely, else the most open escape."""
        cfg, v, cur = self.cfg, self.cfg.pac_speed, self.pac.cur
        eta = self.ghost_eta(step)
        blocked = self.blocked()
        margin = cfg.safety_margin
        if self.rng.random() < cfg.risk_chance:
            margin = 0.2  # takes a risk: cuts it fine to grab a coin
        starving = step - self.last_coin
        if starving > self.cfg.brave_after:
            margin -= 1.0
        if starving > 2 * self.cfg.brave_after:
            margin = -math.inf  # cornered for too long: dash for it (ghosts still can't touch him)
        best, best_score = None, None
        for q in self.graph[cur]:
            t_q = 1.0 / v
            coin_d, area = None, 0
            if q in blocked:
                score = (3, 0, self.rng.random())
                if best_score is None or score < best_score:
                    best, best_score = q, score
                continue
            if t_q + margin < eta(q):
                seen, frontier, depth = {q}, [q], 0
                first = None  # depth of the nearest coin; look a little further for another one
                while frontier and (first is None or depth <= first + cfg.look_ahead):
                    nxt_frontier = []
                    for x in frontier:
                        area += 1
                        if x in self.remaining:
                            if first is None:
                                first = depth
                            # Wander: each coin gets a random weight that holds for a few seconds,
                            # so he picks among nearby coins at random instead of always the nearest.
                            score = depth + cfg.wander * self.whim(x, step)
                            coin_d = score if coin_d is None else min(coin_d, score)
                        for y in self.graph[x]:
                            if y not in seen and y != cur and y not in blocked and (depth + 2) / v + margin < eta(y):
                                seen.add(y)
                                nxt_frontier.append(y)
                    frontier = nxt_frontier
                    depth += 1
            jitter = self.rng.random()
            if coin_d is not None:
                score = (0, coin_d, jitter)
            elif area:
                score = (1, -min(area, 150), jitter)
            else:
                score = (2, -(eta(q) - t_q), jitter)
            if best_score is None or score < best_score:
                best, best_score = q, score
        if best_score is not None and best_score[0] == 3:
            return cur  # boxed in by ghosts on every side: hold still, they will back off
        return best if best is not None else cur

    def whim(self, square: Pos, step: int) -> float:
        """A random 0..1 weight for a coin, stable for ``wander_period`` steps then re-rolled."""
        period = step // max(1, self.cfg.wander_period)
        return random.Random(hash((self.seed, square, period)) & 0xFFFFFFFF).random()

    def pace(self, step: int) -> float:
        """Pac-Man's speed this step: his normal slow pace, unless he is behind the clock.

        If the coins left would not be eaten before the round ends at the normal pace,
        he speeds up just enough (never above 1 square a step) to finish in time.
        """
        cfg = self.cfg
        v = cfg.pac_speed
        steps_left = cfg.play_steps - (step - cfg.ready_steps) - cfg.finish_buffer_steps
        if steps_left <= 0:
            return 1.0
        needed = self.walk_left() / steps_left
        return min(1.0, max(v, needed))

    def walk_left(self) -> float:
        """Squares still to walk: a rough per-coin estimate, or for the last coins (which are
        scattered stragglers) the real route to each next-nearest coin, recomputed every 10 steps."""
        n = len(self.remaining)
        if n > self.cfg.exact_walk_below:
            return n * self.cfg.cells_per_coin
        key = (n, self._steps_seen // 15)  # refresh every 15 steps, or when a coin is eaten
        if self._walk_key != key:
            here, left, total = self.pac.cur, set(self.remaining), 0
            while left:
                d = self.dist(here)
                nxt = min(left, key=lambda p: (d.get(p, 10**6), p))
                total += d.get(nxt, 0)
                left.discard(nxt)
                here = nxt
            self._walk_key, self._walk = key, total * self.cfg.walk_slack  # room for dodging ghosts
        return self._walk

    def pac_step(self, step: int) -> None:
        self._steps_seen = step
        pac, v = self.pac, self.pace(step)
        self.top_speed = max(self.top_speed, v)
        # A ghost will reach the square ahead first: turn back mid-corridor if behind is safer.
        if pac.nxt is not None and pac.nxt in self.blocked() and pac.cur not in self.blocked():
            pac.reverse()
            self.last_reverse = step
            self.escapes += 1
        desperate = step - self.last_coin > 2 * self.cfg.brave_after
        if pac.nxt is not None and step - self.last_reverse >= 4 and not self.frightened(step) and not desperate:
            eta = self.ghost_eta(step)
            ahead = eta(pac.nxt) - (1 - pac.prog) / v
            behind = eta(pac.cur) - pac.prog / v
            if ahead < 0.5 and behind > ahead + 1:
                pac.reverse()
                self.last_reverse = step
                self.escapes += 1
        budget = v
        while budget > 1e-9 and self.remaining:
            if pac.nxt is None:
                pac.nxt = self.decide(step)
                if pac.nxt == pac.cur:
                    pac.nxt = None
                    break
                pac.facing = direction_of(pac.cur, pac.nxt)
            need = 1.0 - pac.prog
            if budget + 1e-9 >= need:
                budget -= need
                pac.cur, pac.nxt, pac.prog = pac.nxt, None, 0.0
                if self.path[-1].pos != pac.cur:
                    self.path.append(Node(pac.cur[0], pac.cur[1], self.days[pac.cur]))
                if pac.cur in self.remaining:
                    self.remaining.discard(pac.cur)
                    self.eat_step[pac.cur] = step
                    self.last_coin = step
                    if pac.cur in self.pellet_set:
                        self.power_up(step)
            else:
                pac.prog += budget
                budget = 0.0

    def power_up(self, step: int) -> None:
        if not self.frightened(step):
            for i, g in enumerate(self.ghosts):
                if self.released(i, step):
                    g.reverse()  # ghosts turn around when a power pellet is eaten, as in the arcade
        self.fright_until = step + self.cfg.frightened_steps

    # ------------------------------------------------------------------ ghosts
    def ghost_target(self, i: int, at: Pos, step: int, rng: random.Random) -> Pos | None:
        spec = self.cfg.ghosts[i]
        pac = self.pac
        if self.scattering(step):
            cols = max(p[0] for p in self.graph)
            corners = [(cols, 0), (0, 0), (cols, 6), (0, 6)]
            c = corners[i % 4]
            return min(self.graph, key=lambda p: (_dist(p, c), p))
        pac_pos = pac.nxt if (pac.nxt is not None and pac.prog >= 0.5) else pac.cur
        if rng.random() >= spec.bias:
            return None
        if spec.personality == "chaser":
            return pac_pos
        if spec.personality == "ambusher":
            dx, dy = VECTOR[pac.facing]
            ahead = (pac_pos[0] + 4 * dx, pac_pos[1] + 4 * dy)
            return min(self.graph, key=lambda p: (_dist(p, ahead), p))
        if spec.personality == "flanker":
            # aims at the far side of Pac-Man from Blinky, to cut him off
            bx, by = self.ghosts[0].cur
            flank = (2 * pac_pos[0] - bx, 2 * pac_pos[1] - by)
            return min(self.graph, key=lambda p: (_dist(p, flank), p))
        if spec.personality == "shy":
            return pac_pos if self.dist(at)[pac_pos] > 8 else None
        return pac_pos

    def ghost_choose(self, i: int, at: Pos, came: Pos | None, step: int, rng: random.Random) -> Pos:
        pac = self.pac
        options = [q for q in self.graph[at] if q != came] or list(self.graph[at]) or [at]
        avoid = {pac.cur, pac.nxt}
        # Never walk into Pac-Man; if that is the only way forward, turn back instead.
        options = ([q for q in options if q not in avoid]
                   or [q for q in self.graph[at] if q not in avoid]
                   or options)
        if self.fleeing:
            return max(options, key=lambda q: (self.dist(q)[pac.cur], rng.random()))
        if self.frightened(step):
            if rng.random() < 0.75:  # flee
                return max(options, key=lambda q: (self.dist(q)[pac.cur], rng.random()))
            return rng.choice(options)
        target = self.ghost_target(i, at, step, rng)
        if target is not None:
            return min(options, key=lambda q: (self.dist(q)[target], rng.random()))
        return rng.choice(options)

    def advance(self, i: int, budget: float, step: int, moves: list) -> None:
        g, rng = self.ghosts[i], self.ghost_rngs[i]
        while budget > 1e-9:
            if g.nxt is None:
                q = self.ghost_choose(i, g.cur, g.came, step, rng)
                if q == g.cur:
                    return
                g.nxt = q
                g.facing = direction_of(g.cur, g.nxt)
            need = 1.0 - g.prog
            if budget + 1e-9 >= need:
                budget -= need
                moves.append((g.cur, g.nxt))
                g.came, g.cur, g.nxt, g.prog = g.cur, g.nxt, None, 0.0
            else:
                g.prog += budget
                budget = 0.0

    def ghost_step(self, i: int, step: int) -> None:
        if not self.released(i, step):
            return
        g, rng, track = self.ghosts[i], self.ghost_rngs[i], self.tracks[i]
        speed = self.ghost_speed(i, step)
        snap, rstate, n_moves = g.snapshot(), rng.getstate(), len(track.moves)
        # Close in as far as possible without touching Pac-Man.
        for frac in (1.0, 0.75, 0.5, 0.25):
            g.restore(snap)
            rng.setstate(rstate)
            del track.moves[n_moves:]
            self.advance(i, speed * frac, step, track.moves)
            if _gap(g, self.pac) >= self.cfg.min_gap:
                return
        # Can't get any closer (or Pac-Man walked towards it): back off, away from him.
        g.restore(snap)
        rng.setstate(rstate)
        del track.moves[n_moves:]
        before = _gap(g, self.pac)
        if g.nxt is not None and self.dist(g.nxt)[self.pac.cur] < self.dist(g.cur)[self.pac.cur]:
            g.reverse()
        self.fleeing = True
        self.advance(i, speed, step, track.moves)
        self.fleeing = False
        if _gap(g, self.pac) < min(before, self.cfg.min_gap):
            g.restore(snap)  # nowhere better to go: hold position
            del track.moves[n_moves:]

    # ------------------------------------------------------------------ main loop
    def record(self) -> None:
        x, y = self.pac.at()
        self.pac_cols.append(round(x, 3))
        self.pac_rows.append(round(y, 3))
        self.pac_dir.append(self.pac.facing)
        self.pac_index.append(len(self.path) - 1)
        for g, t in zip(self.ghosts, self.tracks):
            x, y = g.at()
            t.cols.append(round(x, 3))
            t.rows.append(round(y, 3))
            t.visible.append(True)
            t.direction.append(g.facing)

    def run(self) -> int:
        cfg = self.cfg
        clear_start = None
        step = 0
        if self.pac.cur in self.remaining:  # a coin on the starting square is eaten at once
            self.remaining.discard(self.pac.cur)
            self.eat_step[self.pac.cur] = cfg.ready_steps
            if self.pac.cur in self.pellet_set:
                self.fright_until = cfg.ready_steps + cfg.frightened_steps
        while True:
            if step >= cfg.ready_steps and clear_start is None:
                if self.remaining:
                    self.pac_step(step)
                if not self.remaining:
                    clear_start = step
                elif step - cfg.ready_steps + 1 >= cfg.play_steps:
                    clear_start = step  # TIME UP
                    self.time_up = True
            if self.frightened(step):
                self.fright_steps.add(step)
            for i in range(len(self.ghosts)):
                self.ghost_step(i, step)
            self.record()
            if clear_start is not None and step >= clear_start + cfg.clear_steps:
                return clear_start
            step += 1
            if step > 50_000:  # pragma: no cover - safety net
                raise RuntimeError("Pac-Man could not finish the level")


def pac_start(days: dict[Pos, Day], homes: list[Pos], dist: MazeDistances, lead: int) -> Pos:
    """Where Pac-Man enters: about ``lead`` squares' walk before the first active day.

    A busy year starts at the first square, as before; a quiet year skips the long walk
    across empty weeks, which keeps the round short.
    """
    taken = set(homes)
    first_square = min(p for p in days if p not in taken)
    coins = [p for p, d in days.items() if d.count > 0]
    if not coins:
        return first_square
    first = min(coins)
    d = dist(first)
    lo = -1
    house_right = max(h[0] for h in homes) if homes else -1
    if first[0] > house_right + 2:
        lo = house_right + 1  # don't make him start behind the ghost house and fight through it
    options = [p for p in days if lo < p[0] < first[0] and p not in taken and d[p] <= lead]
    if not options:
        return first_square
    return max(options, key=lambda p: (d[p], -p[0], -p[1]))


# --------------------------------------------------------------------------- timeline

def default_seed(cal: Calendar) -> int:
    """Changes every day, but identical for every run on the same calendar."""
    return cal.days[-1].date.toordinal()


def build_timeline(cal: Calendar, cfg: ArcadeConfig | None = None, seed: int | None = None) -> Timeline:
    """Build the day's round. If the day's random maze cannot be cleared within the round,
    the next random maze is tried (up to ``maze_attempts``), so LEVEL CLEAR is the norm."""
    cfg = cfg or ArcadeConfig()
    seed = default_seed(cal) if seed is None else seed
    best = None
    for attempt in range(max(1, cfg.maze_attempts)):
        tl = _build_round(cal, cfg, seed + attempt * 7919)
        if not tl.time_up:
            return tl
        if best is None or len(tl.eat_step) > len(best.eat_step):
            best = tl
    return best


def _build_round(cal: Calendar, cfg: ArcadeConfig, seed: int) -> Timeline:
    rng = random.Random(seed)
    days = calendar_nodes(cal)
    walls = build_maze(days, rng, cfg.maze_openness)
    graph = neighbours(set(days), walls)
    dist = MazeDistances(graph)
    pellets = choose_pellets(days, dist, cfg.power_pellets, cfg.pellet_min_spacing)
    homes = ghost_starts(len(cal.weeks), days, len(cfg.ghosts))
    start = pac_start(days, homes, dist, cfg.start_lead)

    game = _Game(cfg, days, graph, dist, start, pellets, homes, seed)
    clear_start = game.run()
    steps = len(game.pac_cols) - 1

    frightened = [s in game.fright_steps and s < clear_start for s in range(steps + 1)]
    flashing = [False] * (steps + 1)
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

    pellet_nodes = sorted((Node(p[0], p[1], days[p]) for p in pellets),
                          key=lambda n: (game.eat_step.get(n.pos, 10**9), n.pos))
    return Timeline(
        path=game.path,
        steps=steps,
        pac_index=game.pac_index,
        pac_cols=game.pac_cols,
        pac_rows=game.pac_rows,
        pac_direction=game.pac_dir,
        eat_step=game.eat_step,
        pellets=pellet_nodes,
        frightened=frightened,
        flashing=flashing,
        ghosts=game.tracks,
        walls=walls | boundary_walls(days),
        ready_steps=cfg.ready_steps,
        clear_start=clear_start,
        seed=seed,
        escapes=game.escapes,
        time_up=game.time_up,
        coins_total=game.total_coins,
    )
