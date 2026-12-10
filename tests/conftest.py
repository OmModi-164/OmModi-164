"""Shared test helpers.

All calendars here are SYNTHETIC and exist only for tests. The deploy workflow
always renders from the live GitHub API.
"""

from __future__ import annotations

import random
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

LEVEL_NAMES = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]


def _level(count: int, cuts: list[int]) -> str:
    if count == 0:
        return "NONE"
    for i, c in enumerate(cuts, start=1):
        if count <= c:
            return LEVEL_NAMES[i]
    return LEVEL_NAMES[4]


def make_payload(start: date, end: date, counts=None, seed: int = 7, login: str = "OmModi-164",
                 languages=None) -> dict:
    """Build a GraphQL-shaped response for the inclusive date range."""
    rng = random.Random(seed)
    days = []
    d = start
    while d <= end:
        if counts is None:
            c = 0 if rng.random() < 0.45 else rng.choice([1, 1, 2, 2, 3, 4, 5, 7, 9, 12])
        else:
            c = counts(d)
        days.append((d, c))
        d += timedelta(days=1)
    nz = sorted(c for _, c in days if c)
    cuts = [nz[int(len(nz) * q) - 1] for q in (0.25, 0.5, 0.75)] if nz else [0, 0, 0]
    weeks, cur = [], []
    for d, c in days:
        wd = (d.weekday() + 1) % 7
        if wd == 0 and cur:
            weeks.append({"contributionDays": cur})
            cur = []
        cur.append({"date": d.isoformat(), "weekday": wd, "contributionCount": c,
                    "contributionLevel": _level(c, cuts)})
    if cur:
        weeks.append({"contributionDays": cur})
    if languages is None:
        languages = [("Python", "#3572A5", 52000), ("Jupyter Notebook", "#DA5B0B", 31000), ("TSQL", "#e38c00", 9000)]
    return {
        "data": {
            "user": {
                "login": login,
                "repositories": {
                    "totalCount": 2,
                    "nodes": [
                        {"name": "analytics-demo", "stargazerCount": 3, "languages": {"edges": [
                            {"size": s, "node": {"name": n, "color": col}} for n, col, s in languages]}},
                        {"name": login, "stargazerCount": 1, "languages": {"edges": [
                            {"size": 99999, "node": {"name": "Python", "color": "#3572A5"}}]}},
                    ],
                },
                "contributionsCollection": {"contributionCalendar": {
                    "totalContributions": sum(c for _, c in days), "weeks": weeks}},
            }
        }
    }


@pytest.fixture
def payload():
    return make_payload(date(2025, 12, 7), date(2026, 12, 10))
