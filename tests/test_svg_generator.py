import json
import re
import xml.etree.ElementTree as ET
from datetime import date, timedelta

import pytest
from conftest import make_payload

from pacman.__main__ import main
from pacman.animation import build_timeline
from pacman.config import OUTPUT_FILES
from pacman.contribution_data import compute_metrics, parse_profile
from pacman.stats import render_stats
from pacman.svg_generator import render_arcade
from pacman.themes import GHOST_COLOURS, THEMES

NS = "{http://www.w3.org/2000/svg}"


@pytest.fixture(params=list(THEMES))
def theme(request):
    return THEMES[request.param]


def _check_animations(svg: str, loop_dur: str | None):
    root = ET.fromstring(svg)
    anims = [e for e in root.iter() if e.tag in (NS + "animate", NS + "animateTransform")]
    assert anims
    for a in anims:
        if "keyTimes" in a.attrib:
            kts = [float(k) for k in a.attrib["keyTimes"].split(";")]
            vals = a.attrib["values"].split(";")
            assert len(kts) == len(vals), a.attrib
            assert kts[0] == 0 and all(0 <= k <= 1 for k in kts) and kts == sorted(kts)
            if a.attrib.get("calcMode") != "discrete":
                assert kts[-1] == 1
            if loop_dur:
                assert a.attrib["dur"] == loop_dur
    return root


def test_arcade_is_valid_animated_svg(payload, theme):
    cal = parse_profile(payload).calendar
    tl = build_timeline(cal)
    svg = render_arcade(cal, theme, "OmModi-164", timeline=tl)
    assert "<script" not in svg and "javascript:" not in svg and "href=\"http" not in svg
    assert len(svg.encode()) < 350_000  # longer chase levels need more key frames
    loop = re.search(r'keyTimes="0;[0-9.]+" values="#', svg)
    assert loop
    root = _check_animations(svg, None)
    durs = {a.attrib["dur"] for a in root.iter() if a.attrib.get("keyTimes")}
    assert len(durs) == 1, "all timeline animations must share one loop duration"
    for colour in GHOST_COLOURS.values():
        assert colour in svg
    # every cell drawn, every eaten cell animated exactly once
    rects = [r for r in root.iter(NS + "rect") if r.attrib.get("width") == "10"]
    assert len(rects) >= len(cal.days)
    eat_anims = svg.count(f";{theme.eaten}\"/>")
    assert eat_anims == len(tl.eat_step)
    assert f"{cal.total:,} contributions in the last year" in svg


def test_arcade_handles_empty_calendar(theme):
    cal = parse_profile(make_payload(date(2026, 1, 4), date(2026, 3, 1), counts=lambda d: 0)).calendar
    svg = render_arcade(cal, theme, "OmModi-164")
    ET.fromstring(svg)
    assert "0 contributions in the last year" in svg


def test_stats_card(payload, theme):
    p = parse_profile(payload, exclude_repo="OmModi-164")
    svg = render_stats(p, compute_metrics(p.calendar), theme)
    ET.fromstring(svg)
    m = compute_metrics(p.calendar)
    assert f">{m.total:,}<" in svg and "Python" in svg


def test_metrics_dashboard_panels(payload, theme):
    p = parse_profile(payload, exclude_repo="OmModi-164")
    m = compute_metrics(p.calendar)
    svg = render_stats(p, m, theme)
    for title in ("CONTRIBUTION PROFILE", "CONTRIBUTIONS CALENDAR · 3D", "CONTRIBUTIONS PER WEEKDAY", "LAST 14 DAYS",
                  "CURRENT STREAK", "LONGEST STREAK"):
        assert title in svg
    # Spider chart axes, and the four activity types with their real counts beneath it.
    from pacman.stats import profile_axes
    for name, v, _ in profile_axes(p, m):
        assert 0 <= v <= 1 and f">{round(100 * v)}%<" in svg and f">{name}<" in svg
    a = p.activity
    for name, v in (("Commits", a.commits), ("Pull requests", a.pull_requests), ("Issues", a.issues),
                    ("Code review", a.reviews)):
        assert f"{name} · {v:,}" in svg
    assert "4 followers" in svg and "7 following" in svg
    # One top face per calendar day in the 3D calendar.
    assert svg.count('stroke-width=".4"') == len(p.calendar.days)


def test_metrics_dashboard_for_a_brand_new_profile(theme):
    pl = make_payload(date(2025, 12, 15), date(2026, 12, 14), counts=lambda d: 0)
    pl["data"]["user"]["contributionsCollection"].update(
        totalPullRequestContributions=0, totalIssueContributions=0, totalPullRequestReviewContributions=0)
    p = parse_profile(pl, exclude_repo="OmModi-164")
    svg = render_stats(p, compute_metrics(p.calendar), theme)
    ET.fromstring(svg)
    assert "Fills in as you commit" in svg and "no streak yet" in svg


def test_stats_card_without_languages(theme):
    p = parse_profile(make_payload(date(2026, 1, 4), date(2026, 3, 1), languages=[]), exclude_repo="OmModi-164")
    svg = render_stats(p, compute_metrics(p.calendar), theme)
    ET.fromstring(svg)
    assert "Appears once your public repositories contain code" in svg


def test_cli_writes_all_outputs(tmp_path, payload):
    src = tmp_path / "payload.json"
    src.write_text(json.dumps(payload))
    assert main(["--user", "OmModi-164", "--input", str(src), "--out", str(tmp_path / "dist")]) == 0
    names = sorted(p.name for p in (tmp_path / "dist").iterdir())
    expected = sorted(f.format(theme=t) for f in OUTPUT_FILES.values() for t in THEMES)
    assert names == expected


def test_cli_fails_cleanly_on_bad_data(tmp_path, capsys):
    src = tmp_path / "payload.json"
    src.write_text(json.dumps({"errors": [{"message": "rate limited"}]}))
    assert main(["--user", "x", "--input", str(src), "--out", str(tmp_path / "d")]) == 1
    assert "rate limited" in capsys.readouterr().err
    assert not (tmp_path / "d").exists()


def test_round_clears_a_full_year_and_falls_back_to_time_up():
    from dataclasses import replace

    from pacman.config import ArcadeConfig

    cfg = ArcadeConfig()
    # Every day active: Pac-Man still eats every coin within one round (LEVEL CLEAR).
    cal = parse_profile(make_payload(date(2025, 12, 14), date(2026, 12, 14), counts=lambda d: 3)).calendar
    tl = build_timeline(cal, cfg)
    assert not tl.time_up and len(tl.eat_step) == tl.coins_total
    assert tl.steps * cfg.step_seconds <= cfg.round_seconds + 1e-9
    assert "LEVEL CLEAR" in render_arcade(cal, THEMES["dark"], "OmModi-164", cfg, timeline=tl)
    # With a short round the clock wins instead: TIME UP with the count eaten.
    short = replace(cfg, round_seconds=20.0)
    tl = build_timeline(cal, short)
    assert tl.time_up and len(tl.eat_step) < tl.coins_total
    assert tl.steps * short.step_seconds <= short.round_seconds + 1e-9
    svg = render_arcade(cal, THEMES["dark"], "OmModi-164", short, timeline=tl)
    assert "TIME UP" in svg and f"of {tl.coins_total} active days cleared" in svg


# --------------------------------------------------------------------------- activity card

def test_activity_card(payload, theme):
    from datetime import datetime, timezone

    from pacman.activity import habit, hourly, render_activity

    p = parse_profile(payload, exclude_repo="OmModi-164")
    svg = render_activity(p, theme, generated=datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc))
    root = ET.fromstring(svg)
    assert "<script" not in svg and len(svg.encode()) < 60_000
    hours = hourly(p)
    assert sum(hours) == 60 and hours[21] + hours[22] + hours[23] > hours[9]  # synthetic commits favour evenings (IST)
    title, sentence, peak = habit(hours)
    assert title in svg and f"{peak:02d}:00" in svg and "IST" in svg
    for text in ("analytics-demo", "Sales and churn dashboards", "Pushed 2 commits to OmModi-164",
                 "Merged pull request #7 in dash", "2.5 MB"):
        assert text in svg
    assert root.attrib["viewBox"].startswith("0 0 880 ")


def test_activity_card_empty_states(theme):
    from pacman.activity import render_activity

    payload = make_payload(date(2026, 1, 4), date(2026, 3, 1), counts=lambda d: 0, extras={"commits": [], "events": []})
    payload["data"]["user"]["repositories"] = {"totalCount": 0, "nodes": []}
    svg = render_activity(parse_profile(payload), theme)
    ET.fromstring(svg)
    assert "Not enough commits yet" in svg and "No public activity" in svg and "Public repositories will be listed" in svg
    payload.pop("extras")
    svg = render_activity(parse_profile(payload), theme)
    assert "not available on this run" in svg  # unknown is not shown as zero


def test_cli_writes_activity_card(tmp_path, payload):
    src = tmp_path / "p.json"
    src.write_text(json.dumps(payload))
    assert main(["--user", "OmModi-164", "--out", str(tmp_path / "d"), "--input", str(src)]) == 0
    for t in THEMES:
        assert (tmp_path / "d" / OUTPUT_FILES["activity"].format(theme=t)).exists()


def test_workflow_publishes_every_output():
    import pathlib

    wf = (pathlib.Path(__file__).resolve().parents[1] / ".github/workflows/pacman.yml").read_text()
    for pattern in OUTPUT_FILES.values():
        assert pattern.format(theme="*") in wf


# --------------------------------------------------------------------------- highlights card

def test_trophy_ranks():
    from pacman.highlights import RANKS, rank

    th = (1, 10, 50, 100, 500)
    assert rank(0, th) == -1 and RANKS[rank(1, th)] == "C" and RANKS[rank(10, th)] == "B"
    assert RANKS[rank(499, th)] == "S" and RANKS[rank(10_000, th)] == "SS"


def test_highlights_card(payload, theme):
    from pacman.highlights import render_highlights, trophies

    p = parse_profile(payload, exclude_repo="OmModi-164")
    m = compute_metrics(p.calendar)
    svg = render_highlights(p, m, theme)
    root = ET.fromstring(svg)
    assert root.attrib["viewBox"].startswith("0 0 880 ")
    for title, value, _, _ in trophies(p, m):
        assert title in svg and f">{value:,}<" in svg
    assert "LAST 31 DAYS" in svg and "<polyline" in svg


def test_highlights_new_profile_shows_locked_trophies(theme):
    from pacman.highlights import render_highlights

    payload = make_payload(date(2026, 1, 4), date(2026, 3, 1), counts=lambda d: 0)
    payload["data"]["user"]["followers"]["totalCount"] = 0
    p = parse_profile(payload)
    svg = render_highlights(p, compute_metrics(p.calendar), theme)
    assert "to unlock" in svg and "No contributions in the last 31 days yet." in svg


def test_contribution_profile_moves_day_to_day():
    import random

    from pacman.stats import profile_axes

    rng = random.Random(3)
    counts = {date(2025, 12, 14) + timedelta(days=i): rng.randint(0, 12) for i in range(380)}
    seen = []
    for end in (date(2026, 12, 14), date(2026, 12, 15), date(2026, 12, 16)):
        p = parse_profile(make_payload(date(2025, 12, 14), end, counts=lambda d: counts[d]))
        axes = profile_axes(p, compute_metrics(p.calendar))
        assert [n for n, _, _ in axes] == ["This week", "This month", "Intensity", "Momentum", "Weekends",
                                           "Consistency"]
        assert all(0 <= v <= 1 for _, v, _ in axes)
        seen.append(tuple(round(v, 3) for _, v, _ in axes))
    assert len(set(seen)) == 3  # a new day gives new numbers


def test_contribution_workflow_uses_0_to_12_commits():
    import pathlib

    import yaml

    wf = yaml.safe_load((pathlib.Path(__file__).resolve().parents[1] / ".github/workflows/contribution-graph.yml").read_text())
    for job in ("backfill", "daily"):
        step = next(s for s in wf["jobs"][job]["steps"] if str(s.get("uses", "")).startswith("bcanseco/"))
        assert (step["env"]["MIN_COMMITS_PER_DAY"], step["env"]["MAX_COMMITS_PER_DAY"]) == (0, 12)
        assert step["env"]["FORCE_PUSH"] is False
