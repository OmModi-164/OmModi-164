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
from datetime import date, datetime, timedelta, timezone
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
    id
    login
    createdAt
    followers { totalCount }
    following { totalCount }
    repositoriesContributedTo(contributionTypes: [COMMIT, PULL_REQUEST, ISSUE, PULL_REQUEST_REVIEW],
                              includeUserRepositories: true) { totalCount }
    repositories(ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false, first: 100,
                 orderBy: {field: PUSHED_AT, direction: DESC}) {
      totalCount
      nodes {
        name
        description
        stargazerCount
        forkCount
        diskUsage
        pushedAt
        watchers { totalCount }
        releases { totalCount }
        primaryLanguage { name color }
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      totalPullRequestReviewContributions
      restrictedContributionsCount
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


# Commit times for "coding habits": the user's own commits on the default branch of
# their public repositories (most recently pushed first).
HABITS_QUERY = """
query($login: String!, $id: ID!) {
  user(login: $login) {
    repositories(ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false, first: 20,
                 orderBy: {field: PUSHED_AT, direction: DESC}) {
      nodes {
        name
        defaultBranchRef { target { ... on Commit {
          history(first: 100, author: {id: $id}) {
            nodes { committedDate messageHeadline }
            pageInfo { hasNextPage endCursor }
          }
        } } }
      }
    }
  }
}
"""

# Older pages of one repository's history, for when the newest commits are all automated.
HABITS_PAGE_QUERY = """
query($login: String!, $name: String!, $id: ID!, $after: String!) {
  repository(owner: $login, name: $name) {
    defaultBranchRef { target { ... on Commit {
      history(first: 100, author: {id: $id}, after: $after) {
        nodes { committedDate messageHeadline }
        pageInfo { hasNextPage endCursor }
      }
    } } }
  }
}
"""
HABITS_MAX_PAGES = 15        # per repository: looks back up to 1,500 commits
HABITS_ENOUGH = 100          # stop paging a repository once this many real commits are found

EVENTS_URL = "https://api.github.com/users/{login}/events/public?per_page=40"

# Commits made by the contribution-graph automation say so in their first line. They are
# left out of "coding habits", which should describe when real commits happen.
AUTOMATED_COMMIT_MARKERS = ("- not code", "empty commit for contribution graph")


def is_automated(headline: str) -> bool:
    return any(m in (headline or "") for m in AUTOMATED_COMMIT_MARKERS)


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
class ActivityMix:
    """What the year's contributions were made of (GitHub's "Activity overview")."""

    commits: int = 0
    pull_requests: int = 0
    issues: int = 0
    reviews: int = 0
    private: int = 0  # contributions to private repositories, shown only as a count

    @property
    def public_total(self) -> int:
        return self.commits + self.pull_requests + self.issues + self.reviews


@dataclass(frozen=True)
class Repo:
    name: str
    description: str = ""
    stars: int = 0
    forks: int = 0
    watchers: int = 0
    releases: int = 0
    disk_kb: int = 0
    pushed: datetime | None = None
    language: str = ""
    language_color: str = ""


@dataclass(frozen=True)
class Event:
    """One line of the recent-activity timeline."""

    when: datetime
    kind: str   # push | create | pr | issue | review | comment | star | fork | release | public | other
    text: str


@dataclass(frozen=True)
class Profile:
    login: str
    calendar: Calendar
    public_repos: int
    stars: int
    languages: tuple[Language, ...]
    created: date | None = None
    followers: int = 0
    following: int = 0
    contributed_repos: int = 0
    activity: ActivityMix = ActivityMix()
    repos: tuple[Repo, ...] = ()
    commit_times: tuple[datetime, ...] = ()   # UTC
    events: tuple[Event, ...] = ()
    habits_known: bool = False                # commit times were fetched (even if there are none)
    events_known: bool = False

    @property
    def forks(self) -> int:
        return sum(r.forks for r in self.repos)

    @property
    def watchers(self) -> int:
        return sum(r.watchers for r in self.repos)

    @property
    def releases(self) -> int:
        return sum(r.releases for r in self.repos)

    @property
    def disk_kb(self) -> int:
        return sum(r.disk_kb for r in self.repos)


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
    coll = user["contributionsCollection"]

    def count(obj: Any, key: str | None = None) -> int:
        try:
            v = obj.get(key) if key else obj
            if isinstance(v, dict):
                v = v.get("totalCount")
            return max(0, int(v or 0))
        except (TypeError, ValueError, AttributeError):
            return 0

    repo_list = []
    for repo in repos.get("nodes") or []:
        lang = repo.get("primaryLanguage") or {}
        repo_list.append(Repo(
            name=str(repo.get("name") or ""),
            description=str(repo.get("description") or ""),
            stars=count(repo, "stargazerCount"),
            forks=count(repo, "forkCount"),
            watchers=count(repo, "watchers"),
            releases=count(repo, "releases"),
            disk_kb=count(repo, "diskUsage"),
            pushed=_parse_time(repo.get("pushedAt")),
            language=str(lang.get("name") or ""),
            language_color=str(lang.get("color") or ""),
        ))
    extras = payload.get("extras") or {}
    commit_times = tuple(sorted(t for t in (_parse_time(x) for x in extras.get("commits") or []) if t))
    events = parse_events(extras.get("events") or [])

    created = None
    if user.get("createdAt"):
        try:
            created = date.fromisoformat(str(user["createdAt"])[:10])
        except ValueError:
            created = None
    return Profile(
        login=user["login"],
        calendar=cal,
        public_repos=int(repos.get("totalCount") or 0),
        stars=stars,
        languages=langs,
        created=created,
        followers=count(user, "followers"),
        following=count(user, "following"),
        contributed_repos=count(user, "repositoriesContributedTo"),
        activity=ActivityMix(
            commits=count(coll, "totalCommitContributions"),
            pull_requests=count(coll, "totalPullRequestContributions"),
            issues=count(coll, "totalIssueContributions"),
            reviews=count(coll, "totalPullRequestReviewContributions"),
            private=count(coll, "restrictedContributionsCount"),
        ),
        repos=tuple(repo_list),
        commit_times=commit_times,
        events=events,
        habits_known="commits" in extras,
        events_known="events" in extras,
    )


def _parse_time(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        t = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def _event_text(e: dict[str, Any]) -> tuple[str, str] | None:
    kind = e.get("type") or ""
    repo = ((e.get("repo") or {}).get("name") or "").split("/")[-1] or "a repository"
    p = e.get("payload") or {}
    if kind == "PushEvent":
        n = p.get("size") if isinstance(p.get("size"), int) else len(p.get("commits") or [])
        what = f"Pushed {n} commit{'s' if n != 1 else ''} to" if n else "Pushed to"
        return "push", f"{what} {repo}"
    if kind == "CreateEvent":
        ref_type = p.get("ref_type") or "repository"
        if ref_type == "repository":
            return "create", f"Created repository {repo}"
        return "create", f"Created {ref_type} {p.get('ref') or ''} in {repo}".replace("  ", " ")
    if kind == "PullRequestEvent":
        pr = p.get("pull_request") or {}
        action = "Merged" if p.get("action") == "closed" and pr.get("merged") else str(p.get("action") or "Updated").capitalize()
        return "pr", f"{action} pull request #{p.get('number') or pr.get('number') or '?'} in {repo}"
    if kind == "IssuesEvent":
        issue = p.get("issue") or {}
        return "issue", f"{str(p.get('action') or 'Updated').capitalize()} issue #{issue.get('number') or '?'} in {repo}"
    if kind == "PullRequestReviewEvent":
        pr = p.get("pull_request") or {}
        return "review", f"Reviewed pull request #{pr.get('number') or '?'} in {repo}"
    if kind in ("IssueCommentEvent", "PullRequestReviewCommentEvent", "CommitCommentEvent"):
        return "comment", f"Commented in {repo}"
    if kind == "WatchEvent":
        return "star", f"Starred {repo}"
    if kind == "ForkEvent":
        return "fork", f"Forked {repo}"
    if kind == "ReleaseEvent":
        rel = p.get("release") or {}
        return "release", f"Published release {rel.get('tag_name') or ''} in {repo}".replace("  ", " ")
    if kind == "PublicEvent":
        return "public", f"Made {repo} public"
    return None


def parse_events(raw: list[Any], limit: int = 6) -> tuple[Event, ...]:
    """Public events -> timeline lines, newest first; repeated pushes to one repo on one day merge."""
    out: list[Event] = []
    for e in raw:
        if not isinstance(e, dict):
            continue
        when = _parse_time(e.get("created_at"))
        txt = _event_text(e)
        if not when or not txt:
            continue
        kind, text = txt
        if out and kind == "push" and out[-1].kind == "push" and out[-1].when.date() == when.date() \
                and out[-1].text.split(" to ")[-1] == text.split(" to ")[-1]:
            continue  # same repo, same day: keep the newest line only
        out.append(Event(when=when, kind=kind, text=text))
    out.sort(key=lambda ev: ev.when, reverse=True)
    return tuple(out[:limit])


# --------------------------------------------------------------------------- fetching

def _request(url: str, token: str, body: bytes | None, *, retries: int, timeout: float,
             opener: Callable[..., Any], sleep: Callable[[float], None], what: str) -> Any:
    last_error: Exception | None = None
    headers = {
        "Authorization": f"bearer {token}",
        "User-Agent": "ommodi-profile-metrics",
        "Accept": "application/vnd.github+json",
    }
    if body is not None:
        headers["Content-Type"] = "application/json"
    for attempt in range(1, retries + 1):
        req = urllib.request.Request(url, data=body, headers=headers, method="POST" if body is not None else "GET")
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
    raise ContributionDataError(f"Could not fetch {what}: {last_error!r}")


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
    return _request(GRAPHQL_URL, token, body, retries=retries, timeout=timeout, opener=opener, sleep=sleep,
                    what=f"contributions for {login}")


def fetch_extras(
    login: str,
    token: str,
    user_id: str,
    *,
    retries: int = 2,
    timeout: float = 30.0,
    opener: Callable[..., Any] = urllib.request.urlopen,
    sleep: Callable[[float], None] = time.sleep,
    warn: Callable[[str], None] = lambda msg: None,
) -> dict[str, Any]:
    """Optional data for the activity card. Each part is skipped (with a warning) if it fails."""
    extras: dict[str, Any] = {}
    kw = dict(retries=retries, timeout=timeout, opener=opener, sleep=sleep)
    if user_id:
        try:
            body = json.dumps({"query": HABITS_QUERY, "variables": {"login": login, "id": user_id}}).encode()
            data = _request(GRAPHQL_URL, token, body, what="commit times", **kw)
            if data.get("errors"):
                raise ContributionDataError("; ".join(e.get("message", "?") for e in data["errors"]))
            times = []

            def history_of(node: Any) -> dict[str, Any]:
                return ((((node or {}).get("defaultBranchRef") or {}).get("target") or {}).get("history")) or {}

            for repo in (((data.get("data") or {}).get("user") or {}).get("repositories") or {}).get("nodes") or []:
                hist, pages, real = history_of(repo), 1, []
                while True:
                    for node in hist.get("nodes") or []:
                        if node.get("committedDate") and not is_automated(node.get("messageHeadline", "")):
                            real.append(node["committedDate"])
                    info = hist.get("pageInfo") or {}
                    if len(real) >= HABITS_ENOUGH or pages >= HABITS_MAX_PAGES or not info.get("hasNextPage") \
                            or not info.get("endCursor") or not repo.get("name"):
                        break
                    body = json.dumps({"query": HABITS_PAGE_QUERY, "variables": {
                        "login": login, "name": repo["name"], "id": user_id, "after": info["endCursor"]}}).encode()
                    page = _request(GRAPHQL_URL, token, body, what="older commit times", **kw)
                    if page.get("errors"):
                        break
                    hist, pages = history_of((page.get("data") or {}).get("repository")), pages + 1
                times.extend(real)
            extras["commits"] = times
        except Exception as exc:  # noqa: BLE001 - optional data must never break the run
            warn(f"Coding habits skipped: {exc}")
    try:
        events = _request(EVENTS_URL.format(login=login), token, None, what="public events", **kw)
        if isinstance(events, list):
            extras["events"] = events
    except Exception as exc:  # noqa: BLE001
        warn(f"Recent activity skipped: {exc}")
    return extras


def load_profile(login: str, token: str, exclude_repo: str | None = None,
                 warn: Callable[[str], None] = lambda msg: None, **kw: Any) -> Profile:
    payload = fetch_payload(login, token, **kw)
    user_id = (((payload.get("data") or {}).get("user")) or {}).get("id") or ""
    if not payload.get("errors"):
        payload["extras"] = fetch_extras(login, token, user_id, warn=warn, **kw)
    return parse_profile(payload, exclude_repo=exclude_repo)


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
    weekday_totals: tuple[int, ...] = (0,) * 7   # Sun..Sat
    longest_span: tuple[date, date] | None = None
    current_span: tuple[date, date] | None = None
    recent: tuple[Day, ...] = ()                  # the last 14 days


def compute_metrics(cal: Calendar) -> Metrics:
    days = cal.days
    longest = run = 0
    longest_span = None
    for i, d in enumerate(days):
        run = run + 1 if d.count > 0 else 0
        if run > longest:
            longest = run
            longest_span = (days[i - run + 1].date, d.date)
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
    current_span = (tail[-current].date, tail[-1].date) if current else None
    weekday = [0] * 7
    for d in days:
        weekday[d.weekday] += d.count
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
        weekday_totals=tuple(weekday),
        longest_span=longest_span,
        current_span=current_span,
        recent=tuple(days[-14:]),
    )
