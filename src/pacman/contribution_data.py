"""Fetch and model a user's real GitHub contribution calendar.

Data source: the official GitHub GraphQL API (``contributionsCollection``),
called once per run with the workflow's ``GITHUB_TOKEN``. The calendar keeps
GitHub's own structure: one column per week, one row per weekday (Sun=0..Sat=6),
with the first and last weeks possibly partial.

Only the Python standard library is used so the workflow has no runtime
dependencies to break.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Callable

from .config import GRAPHQL_URL

LEVELS = {
    "NONE": 0,
    "FIRST_QUARTILE": 1,
    "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3,
    "FOURTH_QUARTILE": 4,
}

QUERY = """
query($login: String!) {
  user(login: $login) {
    login
    repositories(ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false, first: 100,
                 orderBy: {field: PUSHED_AT, direction: DESC}) {
      totalCount
      nodes {
        name
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays { date weekday contributionCount contributionLevel }
        }
      }
    }
  }
}
"""


class ContributionDataError(RuntimeError):
    """Raised when the calendar cannot be fetched or fails validation."""


@dataclass(frozen=True)
class Day:
    date: date
    weekday: int  # 0 = Sunday .. 6 = Saturday (GitHub convention)
    count: int
    level: int    # 0..4


@dataclass(frozen=True)
class Calendar:
    weeks: tuple[tuple[Day, ...], ...]
    total: int

    @property
    def days(self) -> list[Day]:
        return [d for w in self.weeks for d in w]

    def cell(self, col: int, row: int) -> Day | None:
        if not 0 <= col < len(self.weeks):
            return None
        for d in self.weeks[col]:
            if d.weekday == row:
                return d
        return None


@dataclass(frozen=True)
class Language:
    name: str
    color: str
    size: int


@dataclass(frozen=True)
class Profile:
    login: str
    calendar: Calendar
    public_repos: int
    stars: int
    languages: tuple[Language, ...]


# --------------------------------------------------------------------------- parsing

def parse_calendar(raw: dict[str, Any]) -> Calendar:
    """Parse and validate a ``contributionCalendar`` object."""
    try:
        raw_weeks = raw["weeks"]
        total = int(raw["totalContributions"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ContributionDataError(f"Malformed contribution calendar: {exc!r}") from exc

    weeks: list[tuple[Day, ...]] = []
    for w in raw_weeks:
        days = []
        for d in w.get("contributionDays", []):
            try:
                day = Day(
                    date=date.fromisoformat(d["date"]),
                    weekday=int(d["weekday"]),
                    count=int(d["contributionCount"]),
                    level=LEVELS[d["contributionLevel"]],
                )
            except (KeyError, TypeError, ValueError) as exc:
                raise ContributionDataError(f"Malformed contribution day {d!r}: {exc!r}") from exc
            days.append(day)
        if days:
            weeks.append(tuple(days))

    cal = Calendar(weeks=tuple(weeks), total=total)
    validate_calendar(cal)
    return cal


def validate_calendar(cal: Calendar) -> None:
    days = cal.days
    if not days:
        raise ContributionDataError("Contribution calendar is empty")
    for week in cal.weeks:
        if len(week) > 7:
            raise ContributionDataError("A week has more than 7 days")
        wds = [d.weekday for d in week]
        if wds != sorted(wds) or len(set(wds)) != len(wds):
            raise ContributionDataError("Weekdays inside a week are not ordered")
    prev: Day | None = None
    for d in days:
        if not 0 <= d.weekday <= 6:
            raise ContributionDataError(f"Invalid weekday {d.weekday}")
        if (d.date.weekday() + 1) % 7 != d.weekday:
            raise ContributionDataError(f"{d.date} is not weekday {d.weekday}")
        if d.count < 0 or not 0 <= d.level <= 4:
            raise ContributionDataError(f"Invalid count/level on {d.date}")
        if (d.count == 0) != (d.level == 0):
            raise ContributionDataError(f"Count and level disagree on {d.date}")
        if prev is not None and d.date - prev.date != timedelta(days=1):
            raise ContributionDataError(f"Calendar is not contiguous at {d.date}")
        prev = d
    if cal.total < 0:
        raise ContributionDataError("Negative totalContributions")


def parse_profile(payload: dict[str, Any], exclude_repo: str | None = None) -> Profile:
    """Parse a full GraphQL response payload (``{"data": ...}``)."""
    if payload.get("errors"):
        msgs = "; ".join(e.get("message", "?") for e in payload["errors"])
        raise ContributionDataError(f"GitHub GraphQL returned errors: {msgs}")
    user = (payload.get("data") or {}).get("user")
    if not user:
        raise ContributionDataError("GitHub user not found in GraphQL response")

    cal = parse_calendar(user["contributionsCollection"]["contributionCalendar"])

    repos = user.get("repositories") or {}
    sizes: dict[str, int] = {}
    colours: dict[str, str] = {}
    stars = 0
    for repo in repos.get("nodes") or []:
        stars += int(repo.get("stargazerCount") or 0)
        # The profile repository holds this generator's own Python code; counting it
        # would misreport the owner's languages.
        if exclude_repo and repo.get("name", "").lower() == exclude_repo.lower():
            continue
        for edge in (repo.get("languages") or {}).get("edges") or []:
            name = edge["node"]["name"]
            sizes[name] = sizes.get(name, 0) + int(edge["size"])
            colours[name] = edge["node"].get("color") or "#8b949e"
    langs = tuple(
        Language(n, colours[n], s) for n, s in sorted(sizes.items(), key=lambda kv: (-kv[1], kv[0]))
    )
    return Profile(
        login=user["login"],
        calendar=cal,
        public_repos=int(repos.get("totalCount") or 0),
        stars=stars,
        languages=langs,
    )


# --------------------------------------------------------------------------- fetching

def fetch_payload(
    login: str,
    token: str,
    *,
    retries: int = 3,
    timeout: float = 30.0,
    opener: Callable[..., Any] = urllib.request.urlopen,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    """POST the GraphQL query, retrying transient failures with backoff."""
    if not token:
        raise ContributionDataError("GITHUB_TOKEN is not set")
    body = json.dumps({"query": QUERY, "variables": {"login": login}}).encode()
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        req = urllib.request.Request(
            GRAPHQL_URL,
            data=body,
            headers={
                "Authorization": f"bearer {token}",
                "Content-Type": "application/json",
                "User-Agent": "ommodi-pacman-arcade",
            },
            method="POST",
        )
        try:
            with opener(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            last_error = exc
            # 4xx other than rate limiting will not get better on retry.
            if exc.code < 500 and exc.code not in (403, 429):
                break
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_error = exc
        if attempt < retries:
            sleep(2 ** attempt)
    raise ContributionDataError(f"Could not fetch contributions for {login}: {last_error!r}")


def load_profile(login: str, token: str, exclude_repo: str | None = None, **kw: Any) -> Profile:
    return parse_profile(fetch_payload(login, token, **kw), exclude_repo=exclude_repo)


def load_profile_file(path: str, exclude_repo: str | None = None) -> Profile:
    with open(path, encoding="utf-8") as fh:
        return parse_profile(json.load(fh), exclude_repo=exclude_repo)


# --------------------------------------------------------------------------- metrics

@dataclass(frozen=True)
class Metrics:
    total: int
    active_days: int
    days: int
    current_streak: int
    longest_streak: int
    best_day: Day | None
    weekly_totals: tuple[int, ...]


def compute_metrics(cal: Calendar) -> Metrics:
    days = cal.days
    longest = run = 0
    for d in days:
        run = run + 1 if d.count > 0 else 0
        longest = max(longest, run)
    # Current streak: consecutive active days ending today; today being empty
    # does not break it yet (the day is not over).
    current = 0
    tail = list(days)
    if tail and tail[-1].count == 0:
        tail = tail[:-1]
    for d in reversed(tail):
        if d.count == 0:
            break
        current += 1
    active = [d for d in days if d.count > 0]
    best = max(active, key=lambda d: (d.count, d.date)) if active else None
    return Metrics(
        total=cal.total,
        active_days=len(active),
        days=len(days),
        current_streak=current,
        longest_streak=longest,
        best_day=best,
        weekly_totals=tuple(sum(d.count for d in w) for w in cal.weeks),
    )
