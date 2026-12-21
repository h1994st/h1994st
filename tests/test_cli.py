import json
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from profile_gen import cli
from profile_gen.github import GitHubError
from profile_gen.site import parse_front_matter

FIXTURES = Path(__file__).parent / "fixtures"
DATA = json.loads((FIXTURES / "graphql.json").read_text())["data"]
SITE = parse_front_matter((FIXTURES / "_index.md").read_text())


@pytest.fixture
def fetchers(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    monkeypatch.setattr(cli, "fetch_site", lambda url: SITE)
    monkeypatch.setattr(cli, "fetch_graphql", lambda login, token: DATA)
    monkeypatch.setattr(
        cli, "fetch_calendar", lambda login, token, since, today: [(date(2026, 12, 20), 1)]
    )
    monkeypatch.setattr(
        cli,
        "fetch_pushes",
        lambda login, token: {"h1994st/dotptr": datetime(2026, 12, 19, tzinfo=UTC)},
    )
    return monkeypatch


def test_build_writes_six_svgs(tmp_path, fetchers):
    assert cli.main(["build", "--out", str(tmp_path)]) == 0
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "card-dark.svg",
        "card-light.svg",
        "now-dark.svg",
        "now-light.svg",
        "stats-dark.svg",
        "stats-light.svg",
    ]


def test_build_exits_nonzero_on_fetch_error(tmp_path, fetchers):
    def fail(login, token):
        raise GitHubError("boom")

    fetchers.setattr(cli, "fetch_graphql", fail)
    assert cli.main(["build", "--out", str(tmp_path)]) == 1
    assert list(tmp_path.iterdir()) == []


def test_build_exits_nonzero_on_network_error(tmp_path, fetchers):
    def fail(url):
        raise OSError("network down")

    fetchers.setattr(cli, "fetch_site", fail)
    assert cli.main(["build", "--out", str(tmp_path)]) == 1


def test_build_needs_a_token(tmp_path, fetchers):
    fetchers.delenv("GITHUB_TOKEN")
    assert cli.main(["build", "--out", str(tmp_path)]) == 1


def test_preview_writes_html(tmp_path, fetchers):
    cli.main(["build", "--out", str(tmp_path)])
    (tmp_path / "snake-dark.svg").write_text("<svg/>")
    assert cli.main(["preview", "--out", str(tmp_path)]) == 0
    html = (tmp_path / "preview.html").read_text()
    assert html.index("card-dark.svg") < html.index("now-dark.svg") < html.index("stats-dark.svg")
    assert "snake-dark.svg" in html and "snake-light.svg" not in html
    assert "#0d1117" in html


def test_build_uses_the_local_date_for_today(tmp_path, fetchers):
    # 03:17 UTC on 2026-12-21 is still 2026-12-20 in Pacific time. A UTC "today"
    # would make the unfinished Pacific day look like a finished one.
    seen = {}

    def calendar(login, token, since, today):
        seen["today"] = today
        return [(date(2026, 12, 20), 1)]

    fetchers.setattr(cli, "fetch_calendar", calendar)
    fetchers.setattr(cli, "utc_now", lambda: datetime(2026, 12, 21, 3, 17, tzinfo=UTC))
    assert cli.main(["build", "--out", str(tmp_path)]) == 0
    assert seen["today"] == date(2026, 12, 20)


def test_build_ranks_repositories_with_push_events(tmp_path, fetchers):
    # dotptr has no contributions in the fixture, only a push by h1994st
    assert cli.main(["build", "--out", str(tmp_path)]) == 0
    assert "dotptr" in (tmp_path / "now-dark.svg").read_text()


def test_build_drops_one_liners_with_missing_glyphs(tmp_path, fetchers, capsys):
    site = parse_front_matter('+++\n[extra]\nintro = ["plain line", "rocket 🚀"]\n+++\n')
    fetchers.setattr(cli, "fetch_site", lambda url: site)
    assert cli.main(["build", "--out", str(tmp_path)]) == 0
    card = (tmp_path / "card-dark.svg").read_text()
    assert "plain line" in card and "rocket" not in card
    assert "rocket" in capsys.readouterr().err
