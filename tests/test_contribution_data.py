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
