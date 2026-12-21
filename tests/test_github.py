import io
import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from profile_gen import github
from profile_gen.github import (
    GitHubError,
    Stats,
    Streak,
    fetch_calendar,
    fetch_graphql,
    language_shares,
    relative_age,
    select_repos,
    streaks,
    summarize,
)

DATA = json.loads((Path(__file__).parent / "fixtures" / "graphql.json").read_text())["data"]
NOW = datetime(2026, 12, 20, 12, tzinfo=UTC)
EXCLUDE = ("h1994st", "foo", "homebrew-tap", "h1994st.github.io")


def D(m: int, d: int) -> date:
    return date(2026, m, d)


def test_select_repos_ranks_by_latest_activity():
    rows = select_repos(DATA, "h1994st", EXCLUDE, 6)
    assert [r.name for r in rows] == [
        "dotptr",
        "rllvm",
        "AFLplusplus/Grammar-Mutator",
        "HTB",
    ]


def test_select_repos_uses_latest_contribution_not_push():
    rllvm = next(r for r in select_repos(DATA, "h1994st", EXCLUDE, 6) if r.name == "rllvm")
    # pushedAt is 2026-12-10, the pull request contribution is 2026-12-18
    assert rllvm.active == datetime(2026, 12, 18, 8, tzinfo=UTC)
    assert (rllvm.language, rllvm.stars) == ("Rust", 7)


def test_select_repos_drops_forks_and_archived():
    names = [r.name for r in select_repos(DATA, "h1994st", (), 20)]
    assert "old-fork" not in names and "sec_eth_lwip" not in names
    assert "h1994st.github.io" in names


def test_select_repos_respects_row_limit():
    assert len(select_repos(DATA, "h1994st", (), 2)) == 2


def test_select_repos_accepts_full_name_in_exclude():
    rows = select_repos(DATA, "h1994st", ("AFLplusplus/Grammar-Mutator",), 6)
    assert "AFLplusplus/Grammar-Mutator" not in [r.name for r in rows]


def test_summarize_sums_owned_public_stars():
    # archived repositories still count; forks and other owners do not
    assert summarize(DATA) == Stats(stars=22, contributions=1234)


@pytest.mark.parametrize(
    "days,text", [(0, "today"), (2, "2d ago"), (45, "1mo ago"), (400, "1y ago")]
)
def test_relative_age(days, text):
    assert relative_age(NOW - timedelta(days=days), NOW) == text


def test_language_shares_weights_commits_by_bytes():
    shares = language_shares(DATA, "h1994st", EXCLUDE, 5)
    # rllvm: Rust 5.4, Shell 0.6; Grammar-Mutator: Python 1.5, C 1.5; total 9
    assert [(s.name, round(s.share, 3)) for s in shares] == [
        ("Rust", 0.6),
        ("C", 0.167),
        ("Python", 0.167),
        ("Shell", 0.067),
    ]


def test_language_shares_groups_the_rest_as_other():
    shares = language_shares(DATA, "h1994st", EXCLUDE, 1)
    assert [s.name for s in shares] == ["Rust", "Other"]
    assert shares[1].color is None
    assert sum(s.share for s in shares) == pytest.approx(1)


def test_streaks_ignore_future_days():
    days = [(D(12, 18), 1), (D(12, 19), 2), (D(12, 20), 1), (D(12, 21), 0)]
    assert streaks(days, D(12, 20)) == Streak(current=3, longest=3)


def test_streaks_today_zero_keeps_streak():
    days = [(D(12, 18), 1), (D(12, 19), 2), (D(12, 20), 0)]
    assert streaks(days, D(12, 20)).current == 2


def test_streaks_gap_breaks_streak():
    days = [(D(12, 17), 1), (D(12, 18), 0), (D(12, 19), 1), (D(12, 20), 1)]
    assert streaks(days, D(12, 20)) == Streak(current=2, longest=2)


def test_streaks_longest_can_be_in_the_past():
    days = [(D(12, d), 1) for d in range(1, 6)] + [(D(12, 6), 0), (D(12, 7), 1)]
    assert streaks(days, D(12, 7)) == Streak(current=1, longest=5)


def fake_urlopen(payloads):
    calls = []

    def urlopen(request, timeout):
        calls.append(json.loads(request.data))
        return io.BytesIO(json.dumps(payloads[len(calls) - 1]).encode())

    return urlopen, calls


def test_graphql_errors_raise(monkeypatch):
    urlopen, _ = fake_urlopen([{"errors": [{"message": "x"}]}])
    monkeypatch.setattr(github.urllib.request, "urlopen", urlopen)
    with pytest.raises(GitHubError):
        fetch_graphql("h1994st", "t")


def test_graphql_missing_data_raises(monkeypatch):
    urlopen, _ = fake_urlopen([{}])
    monkeypatch.setattr(github.urllib.request, "urlopen", urlopen)
    with pytest.raises(GitHubError):
        fetch_graphql("h1994st", "t")


def calendar(days):
    weeks = [{"contributionDays": [{"date": d, "contributionCount": n} for d, n in days]}]
    cc = {"contributionCalendar": {"weeks": weeks}}
    return {"data": {"user": {"contributionsCollection": cc}}}


def test_fetch_calendar_queries_each_year_and_drops_future_days(monkeypatch):
    urlopen, calls = fake_urlopen(
        [
            calendar([("2025-12-31", 4)]),
            calendar([("2026-12-19", 1), ("2026-12-20", 2), ("2026-12-21", 0)]),
        ]
    )
    monkeypatch.setattr(github.urllib.request, "urlopen", urlopen)
    days = fetch_calendar("h1994st", "t", 2025, D(12, 20))
    assert [c["variables"]["from"][:4] for c in calls] == ["2025", "2026"]
    assert days == [(date(2025, 12, 31), 4), (D(12, 19), 1), (D(12, 20), 2)]
