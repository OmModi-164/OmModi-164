import io
import json
import urllib.error
from datetime import date, timedelta

import pytest
from conftest import make_payload

from pacman.contribution_data import (
    ContributionDataError,
    compute_metrics,
    fetch_payload,
    parse_profile,
)


def test_parses_real_calendar_structure(payload):
    p = parse_profile(payload, exclude_repo="OmModi-164")
    cal = p.calendar
    assert cal.days[0].date == date(2025, 12, 7)
    assert cal.days[-1].date == date(2026, 12, 10)
    assert len(cal.weeks) == 53
    assert all(1 <= len(w) <= 7 for w in cal.weeks)
    assert cal.total == sum(d.count for d in cal.days)
    for col, week in enumerate(cal.weeks):
        for d in week:
            assert cal.cell(col, d.weekday) is d
            assert (d.date.weekday() + 1) % 7 == d.weekday


def test_profile_repo_is_excluded_from_languages(payload):
    p = parse_profile(payload, exclude_repo="ommodi-164")
    assert [l.name for l in p.languages] == ["Python", "Jupyter Notebook", "TSQL"]
    assert sum(l.size for l in p.languages) == 52000 + 31000 + 9000
    assert p.public_repos == 2 and p.stars == 4


def _days(payload):
    return payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]


def test_rejects_level_count_mismatch(payload):
    _days(payload)[3]["contributionDays"][2].update(contributionCount=0, contributionLevel="FOURTH_QUARTILE")
    with pytest.raises(ContributionDataError, match="disagree"):
        parse_profile(payload)


def test_rejects_gap_in_dates(payload):
    del _days(payload)[10]
    with pytest.raises(ContributionDataError, match="contiguous"):
        parse_profile(payload)


def test_rejects_wrong_weekday(payload):
    _days(payload)[5]["contributionDays"][0]["weekday"] = 3
    with pytest.raises(ContributionDataError):
        parse_profile(payload)


def test_graphql_errors_and_missing_user():
    with pytest.raises(ContributionDataError, match="errors"):
        parse_profile({"errors": [{"message": "Bad credentials"}]})
    with pytest.raises(ContributionDataError, match="not found"):
        parse_profile({"data": {"user": None}})


def test_metrics_streaks():
    start = date(2026, 1, 4)
    pattern = {0: 1, 1: 2, 2: 3, 3: 0, 4: 5, 5: 5, 6: 5, 7: 5, 8: 0, 9: 2, 10: 4, 11: 0}
    payload = make_payload(start, start + timedelta(days=11), counts=lambda d: pattern[(d - start).days])
    m = compute_metrics(parse_profile(payload).calendar)
    assert m.longest_streak == 4
    # Today (last day) is empty: the streak ending yesterday still counts.
    assert m.current_streak == 2
    assert m.active_days == 9
    assert m.best_day.count == 5 and m.best_day.date == start + timedelta(days=7)
    assert m.total == sum(pattern.values())


def test_metrics_with_no_activity():
    payload = make_payload(date(2026, 1, 4), date(2026, 3, 1), counts=lambda d: 0)
    m = compute_metrics(parse_profile(payload).calendar)
    assert (m.total, m.current_streak, m.longest_streak, m.best_day) == (0, 0, 0, None)


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_fetch_retries_transient_errors(payload):
    calls = []

    def opener(req, timeout):
        calls.append(req)
        assert req.get_header("Authorization") == "bearer t0ken"
        if len(calls) < 3:
            raise urllib.error.HTTPError(req.full_url, 502, "Bad Gateway", {}, None)
        return _Resp(json.dumps(payload).encode())

    out = fetch_payload("OmModi-164", "t0ken", opener=opener, sleep=lambda s: None)
    assert out == payload and len(calls) == 3
    body = json.loads(calls[0].data)
    assert body["variables"] == {"login": "OmModi-164"}


def test_fetch_does_not_retry_bad_credentials():
    calls = []

    def opener(req, timeout):
        calls.append(1)
        raise urllib.error.HTTPError(req.full_url, 401, "Unauthorized", {}, None)

    with pytest.raises(ContributionDataError):
        fetch_payload("x", "t", opener=opener, sleep=lambda s: None)
    assert len(calls) == 1


def test_fetch_requires_token():
    with pytest.raises(ContributionDataError, match="GITHUB_TOKEN"):
        fetch_payload("x", "")


def test_reads_profile_extras_and_activity_mix(payload):
    p = parse_profile(payload, exclude_repo="OmModi-164")
    assert p.created == date(2026, 11, 30) and p.followers == 4 and p.following == 7 and p.contributed_repos == 2
    assert (p.activity.pull_requests, p.activity.issues, p.activity.reviews) == (5, 3, 1)


def test_missing_extras_default_to_zero(payload):
    user = payload["data"]["user"]
    for k in ("createdAt", "followers", "following", "repositoriesContributedTo"):
        user.pop(k)
    for k in ("totalCommitContributions", "totalPullRequestContributions", "totalIssueContributions",
              "totalPullRequestReviewContributions", "restrictedContributionsCount"):
        user["contributionsCollection"].pop(k)
    p = parse_profile(payload)
    assert p.created is None and p.followers == 0 and p.activity.public_total == 0


def test_weekday_totals_and_streak_spans():
    counts = {date(2026, 3, 2): 2, date(2026, 3, 3): 5, date(2026, 3, 4): 1, date(2026, 3, 9): 4}
    p = parse_profile(make_payload(date(2026, 1, 4), date(2026, 3, 9), counts=lambda d: counts.get(d, 0)))
    m = compute_metrics(p.calendar)
    assert m.weekday_totals == (0, 6, 5, 1, 0, 0, 0)  # Sun..Sat
    assert m.longest_span == (date(2026, 3, 2), date(2026, 3, 4)) and m.longest_streak == 3
    assert m.current_span == (date(2026, 3, 9), date(2026, 3, 9)) and m.current_streak == 1
    assert len(m.recent) == 14 and m.recent[-1].date == date(2026, 3, 9)


# --------------------------------------------------------------------------- activity data

def test_repos_and_extras_are_parsed(payload):
    from pacman.contribution_data import parse_profile

    p = parse_profile(payload, exclude_repo="OmModi-164")
    assert [r.name for r in p.repos] == ["analytics-demo", "OmModi-164"]
    demo = p.repos[0]
    assert (demo.stars, demo.forks, demo.watchers, demo.releases, demo.disk_kb) == (3, 1, 2, 1, 2048)
    assert demo.language == "Python" and demo.pushed.isoformat().startswith("2026-12-12")
    assert (p.forks, p.watchers, p.releases, p.disk_kb) == (1, 3, 1, 2560)
    assert p.habits_known and len(p.commit_times) == 60
    assert all(t.tzinfo for t in p.commit_times)
    # Two pushes to the same repo on the same day merge; unknown event types are dropped.
    texts = [e.text for e in p.events]
    assert texts == ["Pushed 2 commits to OmModi-164", "Created repository analytics-demo",
                     "Merged pull request #7 in dash", "Starred dash"]


def test_missing_extras_are_unknown_not_zero(payload):
    from pacman.contribution_data import parse_profile

    payload.pop("extras")
    p = parse_profile(payload)
    assert not p.habits_known and not p.events_known and p.commit_times == () and p.events == ()


def test_fetch_extras_never_raises():
    import urllib.error

    from pacman.contribution_data import fetch_extras

    def broken(req, timeout):
        raise urllib.error.URLError("offline")

    warnings = []
    extras = fetch_extras("someone", "t", "U_1", opener=broken, sleep=lambda s: None, warn=warnings.append)
    assert extras == {} and len(warnings) == 2


def test_fetch_extras_collects_commit_times_and_events():
    import io
    import json as _json

    from pacman.contribution_data import fetch_extras

    graph = {"data": {"user": {"repositories": {"nodes": [
        {"defaultBranchRef": {"target": {"history": {"nodes": [
            {"committedDate": "2026-12-01T15:00:00Z", "messageHeadline": "Update README"},
            {"committedDate": "2026-12-17T07:02:19Z",
             "messageHeadline": "chore(automation): empty commit for contribution graph [backfill] - not code"},
        ]}}}},
        {"defaultBranchRef": None},
    ]}}}}
    events = [{"type": "WatchEvent", "created_at": "2026-12-01T15:00:00Z", "repo": {"name": "a/b"}}]

    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def opener(req, timeout):
        return Resp(_json.dumps(graph if req.get_method() == "POST" else events).encode())

    extras = fetch_extras("someone", "t", "U_1", opener=opener, sleep=lambda s: None)
    assert extras == {"commits": ["2026-12-01T15:00:00Z"], "events": events}


def test_habits_page_past_automated_commits():
    """The newest 100 commits are all automated: older pages are fetched to find real ones."""
    import io
    import json as _json

    from pacman.contribution_data import fetch_extras

    auto = "chore(automation): empty commit for contribution graph [daily] - not code"
    first = {"data": {"user": {"repositories": {"nodes": [{"name": "OmModi-164", "defaultBranchRef": {"target": {
        "history": {"nodes": [{"committedDate": "2026-12-17T07:00:00Z", "messageHeadline": auto}] * 100,
                    "pageInfo": {"hasNextPage": True, "endCursor": "c1"}}}}}]}}}}
    second = {"data": {"repository": {"defaultBranchRef": {"target": {"history": {
        "nodes": [{"committedDate": "2026-12-14T11:59:00Z", "messageHeadline": "Add files via upload"},
                  {"committedDate": "2026-12-10T07:00:00Z", "messageHeadline": auto}],
        "pageInfo": {"hasNextPage": False, "endCursor": "c2"}}}}}}}
    sent = []

    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def opener(req, timeout):
        if req.get_method() == "GET":
            return Resp(b"[]")
        body = _json.loads(req.data)
        sent.append(body["variables"])
        return Resp(_json.dumps(second if "after" in body["variables"] else first).encode())

    extras = fetch_extras("OmModi-164", "t", "U_1", opener=opener, sleep=lambda s: None)
    assert extras["commits"] == ["2026-12-14T11:59:00Z"]
    assert sent[1] == {"login": "OmModi-164", "name": "OmModi-164", "id": "U_1", "after": "c1"}
