from datetime import date

import pytest
from conftest import make_payload

from pacman.animation import (
    DOWN, LEFT, RIGHT, UP, build_timeline, calendar_nodes, directions, edge, neighbours, wall_segments,
)
from pacman.config import ArcadeConfig
from pacman.contribution_data import parse_profile


def cal_for(start, end, **kw):
    return parse_profile(make_payload(start, end, **kw)).calendar


RANGES = [
    (date(2025, 12, 7), date(2026, 12, 10)),   # full first week, partial last week (even last column)
    (date(2025, 12, 10), date(2026, 12, 8)),   # partial first and last week
    (date(2025, 12, 3), date(2026, 12, 15)),   # partial last week on an odd column
]


@pytest.mark.parametrize("start,end", RANGES)
def test_route_collects_every_coin_without_crossing_walls(start, end):
    cal = cal_for(start, end)
    tl = build_timeline(cal)
    dirs = directions(tl.path)  # raises if not contiguous
    visited = {n.pos for n in tl.path}
    coins = {(c, d.weekday) for c, w in enumerate(cal.weeks) for d in w if d.count > 0}
    assert coins <= visited
    for a, b in zip(tl.path, tl.path[1:]):
        assert edge(a.pos, b.pos) not in tl.walls, "Pac-Man walked through a wall"
    # Every node on the route is a real calendar day.
    assert all(n.day is not None for n in tl.path)
    assert set(dirs) <= {RIGHT, LEFT, DOWN, UP}


def test_route_mixes_horizontal_and_vertical_moves():
    tl = build_timeline(cal_for(*RANGES[0]))
    dirs = directions(tl.path)
    horizontal = sum(d in (LEFT, RIGHT) for d in dirs)
    vertical = sum(d in (UP, DOWN) for d in dirs)
    assert horizontal > 0.2 * len(dirs) and vertical > 0.2 * len(dirs)
    # Not a fixed sweep: the direction changes often and irregularly.
    turns = sum(a != b for a, b in zip(dirs, dirs[1:]))
    assert turns > 0.25 * len(dirs)


def test_maze_is_fully_connected():
    for seed in range(5):
        cal = cal_for(*RANGES[1])
        tl = build_timeline(cal, seed=seed)
        nodes = set(calendar_nodes(cal))
        graph = neighbours(nodes, tl.walls)
        seen, stack = set(), [next(iter(nodes))]
        while stack:
            p = stack.pop()
            if p not in seen:
                seen.add(p)
                stack.extend(graph[p])
        assert seen == nodes


def test_eating_order_follows_route():
    tl = build_timeline(cal_for(*RANGES[0]))
    # Pac-Man may cross cleared squares again; a coin is eaten on the first visit.
    eaten = list(dict.fromkeys((n.col, n.row) for n in tl.path if n.day and n.day.count > 0))
    steps = [tl.eat_step[c] for c in eaten]
    assert steps == sorted(steps) and len(set(steps)) == len(steps)
    assert all(tl.pac_index[s] == tl.path.index(next(n for n in tl.path if (n.col, n.row) == c))
               for c, s in zip(eaten, steps))
    assert tl.pac_index == sorted(tl.pac_index)
    assert len(tl.pac_index) == tl.steps + 1


def test_power_pellets_are_top_days_and_spaced():
    cfg = ArcadeConfig()
    tl = build_timeline(cal_for(*RANGES[0]), cfg)
    assert 1 <= len(tl.pellets) <= cfg.power_pellets
    top = max(n.day.count for n in tl.path if n.day)
    assert tl.pellets and max(p.day.count for p in tl.pellets) == top
    idx = [tl.path.index(p) for p in tl.pellets]
    assert all(b - a >= cfg.pellet_min_spacing for a, b in zip(idx, idx[1:]))
    for p in tl.pellets:
        s = tl.eat_step[(p.col, p.row)]
        assert tl.frightened[s]


def test_ghosts_roam_the_maze_without_crossing_walls():
    cfg = ArcadeConfig()
    cal = cal_for(*RANGES[1])
    tl = build_timeline(cal, cfg)
    assert [g.spec.key for g in tl.ghosts] == ["blinky", "pinky", "inky", "clyde"]
    nodes = set(calendar_nodes(cal))
    for g in tl.ghosts:
        assert len(g.cols) == len(g.rows) == tl.steps + 1
        assert len(g.moves) > 100, f"{g.spec.name} barely moved"
        for a, b in g.moves:
            assert a in nodes and b in nodes
            assert abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1
            assert edge(a, b) not in tl.walls, f"{g.spec.name} walked through a wall"
        # Never more than one cell per step.
        for s in range(1, tl.steps + 1):
            assert abs(g.cols[s] - g.cols[s - 1]) + abs(g.rows[s] - g.rows[s - 1]) <= 1 + 1e-6
        # Waits in the ghost house until released.
        release = tl.ready_steps + g.spec.release_step
        assert len({(g.cols[s], g.rows[s]) for s in range(release)}) == 1


def test_ghosts_wander_rather_than_follow_the_route():
    tl = build_timeline(cal_for(*RANGES[0]))
    route = [n.pos for n in tl.path]
    for g in tl.ghosts:
        on_route_order = sum(
            1 for a, b in g.moves
            if a in route and b in route and route.index(b) == route.index(a) + 1
        )
        assert on_route_order < 0.9 * len(g.moves), f"{g.spec.name} just trails Pac-Man"
    # Different ghosts take different paths.
    assert len({tuple(g.moves[:40]) for g in tl.ghosts}) == len(tl.ghosts)


def test_frightened_ghosts_slow_down():
    tl = build_timeline(cal_for(*RANGES[0]))
    fr = [s for s in range(1, tl.steps) if tl.frightened[s] and tl.frightened[s - 1]]
    assert fr
    for g in tl.ghosts:
        for s in fr:
            assert abs(g.cols[s] - g.cols[s - 1]) + abs(g.rows[s] - g.rows[s - 1]) <= 0.45 + 1e-6


def test_calendar_with_no_contributions():
    tl = build_timeline(cal_for(date(2026, 1, 4), date(2026, 6, 30), counts=lambda d: 0))
    assert tl.eat_step == {} and tl.pellets == [] and not any(tl.frightened)


def test_random_walls_run_both_ways():
    tl = build_timeline(cal_for(*RANGES[1]))
    kinds = {k for k, *_ in wall_segments(tl.walls)}
    assert kinds == {"h", "v"}
    for e in tl.walls:
        (c1, r1), (c2, r2) = sorted(e)
        assert abs(c1 - c2) + abs(r1 - r2) == 1
    for kind, g, a, b in wall_segments(tl.walls):
        assert a <= b


def test_wall_pattern_is_random_but_reproducible():
    cal = cal_for(*RANGES[0])
    a, b, c = build_timeline(cal, seed=1), build_timeline(cal, seed=1), build_timeline(cal, seed=2)
    assert a.walls == b.walls
    assert a.walls != c.walls
    cols = {min(x[0] for x in e) for e in a.walls}
    assert len(cols) > len(cal.weeks) // 2  # spread over the whole maze, no fixed pattern
    assert a.path != c.path  # Pac-Man's route changes with the maze
