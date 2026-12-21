import json
from datetime import date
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
