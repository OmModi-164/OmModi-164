import json
import re
import xml.etree.ElementTree as ET
from datetime import date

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
    assert len(svg.encode()) < 200_000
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


def test_stats_card_without_languages(theme):
    p = parse_profile(make_payload(date(2026, 1, 4), date(2026, 3, 1), languages=[]), exclude_repo="OmModi-164")
    svg = render_stats(p, compute_metrics(p.calendar), theme)
    ET.fromstring(svg)
    assert "Appears once public repositories contain code" in svg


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
