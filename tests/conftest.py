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
                 languages=None, extras=None) -> dict:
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
                "id": "U_test",
                "login": login,
                "createdAt": "2026-11-30T10:00:00Z",
                "followers": {"totalCount": 4},
                "following": {"totalCount": 7},
                "repositoriesContributedTo": {"totalCount": 2},
                "repositories": {
                    "totalCount": 2,
                    "nodes": [
                        {"name": "analytics-demo", "stargazerCount": 3, "forkCount": 1, "diskUsage": 2048,
                         "description": "Sales and churn dashboards built in Power BI and SQL",
                         "pushedAt": "2026-12-12T09:30:00Z", "watchers": {"totalCount": 2},
                         "releases": {"totalCount": 1}, "primaryLanguage": {"name": "Python", "color": "#3572A5"},
                         "languages": {"edges": [
                            {"size": s, "node": {"name": n, "color": col}} for n, col, s in languages]}},
                        {"name": login, "stargazerCount": 1, "forkCount": 0, "diskUsage": 512,
                         "description": "My GitHub profile", "pushedAt": "2026-12-14T10:05:00Z",
                         "watchers": {"totalCount": 1}, "releases": {"totalCount": 0},
                         "primaryLanguage": {"name": "Python", "color": "#3572A5"},
                         "languages": {"edges": [
                            {"size": 99999, "node": {"name": "Python", "color": "#3572A5"}}]}},
                    ],
                },
                "contributionsCollection": {
                    "totalCommitContributions": sum(c for _, c in days) - 9,
                    "totalPullRequestContributions": 5, "totalIssueContributions": 3,
                    "totalPullRequestReviewContributions": 1, "restrictedContributionsCount": 0,
                    "contributionCalendar": {
                    "totalContributions": sum(c for _, c in days), "weeks": weeks}},
            }
        },
        "extras": extras if extras is not None else default_extras(seed),
    }


def default_extras(seed: int = 7) -> dict:
    """Commit times (UTC) and public events, as fetch_extras returns them."""
    rng = random.Random(seed)
    commits = []
    for i in range(60):
        hour_ist = rng.choice([9, 10, 13, 19, 20, 21, 21, 22, 22, 23])
        utc_minutes = (hour_ist * 60 - 330) % 1440
        commits.append(f"2026-{1 + i % 12:02d}-{1 + i % 27:02d}T{utc_minutes // 60:02d}:{utc_minutes % 60:02d}:00Z")
    events = [
        {"type": "PushEvent", "created_at": "2026-12-14T10:05:00Z", "repo": {"name": "OmModi-164/OmModi-164"},
         "payload": {"size": 2}},
        {"type": "PushEvent", "created_at": "2026-12-14T09:00:00Z", "repo": {"name": "OmModi-164/OmModi-164"},
         "payload": {"size": 1}},
        {"type": "CreateEvent", "created_at": "2026-12-12T09:00:00Z", "repo": {"name": "OmModi-164/analytics-demo"},
         "payload": {"ref_type": "repository"}},
        {"type": "PullRequestEvent", "created_at": "2026-12-10T12:00:00Z", "repo": {"name": "acme/dash"},
         "payload": {"action": "closed", "number": 7, "pull_request": {"merged": True}}},
        {"type": "WatchEvent", "created_at": "2026-12-08T12:00:00Z", "repo": {"name": "acme/dash"}, "payload": {}},
        {"type": "GollumEvent", "created_at": "2026-12-07T12:00:00Z", "repo": {"name": "acme/dash"}, "payload": {}},
    ]
    return {"commits": commits, "events": events}


@pytest.fixture
def payload():
    return make_payload(date(2025, 12, 7), date(2026, 12, 10))
