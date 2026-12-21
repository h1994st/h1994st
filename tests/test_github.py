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
    fetch_pushes,
    language_shares,
    relative_age,
    select_repos,
    streaks,
    summarize,
)

DATA = json.loads((Path(__file__).parent / "fixtures" / "graphql.json").read_text())["data"]
NOW = datetime(2026, 12, 20, 12, tzinfo=UTC)
EXCLUDE = ("h1994st", "foo", "homebrew-tap", "h1994st.github.io")
# Pushes by h1994st, from the public events. pushedAt in the fixture is newer for
# some repositories: other users or bots can move pushedAt.
PUSHES = {
    "h1994st/dotptr": datetime(2026, 12, 19, 9, tzinfo=UTC),
    "h1994st/HTB": datetime(2026, 11, 8, tzinfo=UTC),
    "h1994st/h1994st.github.io": datetime(2026, 12, 20, 8, tzinfo=UTC),
}


def D(m: int, d: int) -> date:
    return date(2026, m, d)


def test_select_repos_ranks_by_latest_activity():
    rows = select_repos(DATA, "h1994st", EXCLUDE, 6, PUSHES)
    assert [r.name for r in rows] == [
        "dotptr",
        "rllvm",
        "AFLplusplus/Grammar-Mutator",
        "HTB",
    ]


def test_select_repos_uses_latest_contribution_not_push():
    rows = select_repos(DATA, "h1994st", EXCLUDE, 6, PUSHES)
    rllvm = next(r for r in rows if r.name == "rllvm")
    # pushedAt is 2026-12-10, the pull request contribution is 2026-12-18
    assert rllvm.active == datetime(2026, 12, 18, 8, tzinfo=UTC)
    assert (rllvm.language, rllvm.stars) == ("Rust", 7)


def test_select_repos_drops_forks_and_archived():
    names = [r.name for r in select_repos(DATA, "h1994st", (), 20, PUSHES)]
    assert "old-fork" not in names and "sec_eth_lwip" not in names
    assert "h1994st.github.io" in names


def test_select_repos_ignores_push_dates_of_other_users():
    # dotptr has pushedAt 2026-12-19, but no contribution and no push by h1994st
    assert "dotptr" not in [r.name for r in select_repos(DATA, "h1994st", EXCLUDE, 6)]
    older = {"h1994st/dotptr": datetime(2026, 12, 1, tzinfo=UTC)}
    rows = select_repos(DATA, "h1994st", EXCLUDE, 6, older)
    assert next(r for r in rows if r.name == "dotptr").active == older["h1994st/dotptr"]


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
        calls.append(json.loads(request.data) if request.data else request.full_url)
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


def event(kind, repo, when):
    return {"type": kind, "repo": {"name": repo}, "created_at": when}


def test_fetch_pushes_keeps_the_latest_push_of_each_repo(monkeypatch):
    urlopen, calls = fake_urlopen(
        [
            [
                event("PushEvent", "h1994st/rllvm", "2026-12-18T10:00:00Z"),
                event("WatchEvent", "other/thing", "2026-12-18T09:00:00Z"),
                event("PushEvent", "h1994st/rllvm", "2026-12-17T10:00:00Z"),
                event("PushEvent", "AFLplusplus/Grammar-Mutator", "2026-12-17T08:00:00Z"),
            ],
            [],
        ]
    )
    monkeypatch.setattr(github.urllib.request, "urlopen", urlopen)
    assert fetch_pushes("h1994st", "t") == {
        "h1994st/rllvm": datetime(2026, 12, 18, 10, tzinfo=UTC),
        "AFLplusplus/Grammar-Mutator": datetime(2026, 12, 17, 8, tzinfo=UTC),
    }
    assert len(calls) == 2


def test_fetch_pushes_rejects_a_non_list_response(monkeypatch):
    urlopen, _ = fake_urlopen([{"message": "Bad credentials"}])
    monkeypatch.setattr(github.urllib.request, "urlopen", urlopen)
    with pytest.raises(GitHubError):
        fetch_pushes("h1994st", "t")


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


def share_data(sizes):
    """One eligible repository with 1 commit and these language sizes."""
    edges = [{"size": size, "node": {"name": name, "color": "#000000"}} for name, size in sizes]
    repo = {
        "nameWithOwner": "h1994st/x",
        "isFork": False,
        "isArchived": False,
        "isPrivate": False,
        "languages": {"totalSize": sum(size for _, size in sizes), "edges": edges},
    }
    contribution = {"repository": repo, "contributions": {"totalCount": 1, "nodes": []}}
    cc = {"commitContributionsByRepository": [contribution]}
    return {"user": {"contributionsCollection": cc}}


def test_language_shares_fold_tiny_languages_into_other():
    shares = language_shares(share_data([("Rust", 9970), ("Tiny", 30)]), "h1994st", (), 5)
    # Tiny is 0.3 %: it would show as "0%", so it goes into Other, and Other
    # is also under 0.5 %, so it does not show
    assert [s.name for s in shares] == ["Rust"]


def test_language_shares_keep_other_when_it_rounds_to_one_percent():
    sizes = [("Rust", 9000), ("A", 900), ("B", 40), ("C", 40), ("D", 20)]
    shares = language_shares(share_data(sizes), "h1994st", (), 2)
    assert [s.name for s in shares] == ["Rust", "A", "Other"]
    assert shares[-1].share == pytest.approx(0.01)
