import json
import xml.etree.ElementTree as ET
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


def test_build_writes_profile_images(tmp_path, fetchers):
    assert cli.main(["build", "--out", str(tmp_path)]) == 0
    repos = ["h1994st/dotptr", "h1994st/rllvm", "AFLplusplus/Grammar-Mutator"]
    assert json.loads((tmp_path / "now.json").read_text()) == repos
    for theme in ("dark", "light"):
        assert {str(p.relative_to(tmp_path)) for p in tmp_path.rglob(f"*-{theme}.svg")} == {
            f"{name}-{theme}.svg" for name in ("card", "now", "now-header", "now-footer", "stats")
        } | {f"now/{repo}-{theme}.svg" for repo in repos}


def test_build_updates_readme_with_matching_project_links(tmp_path, fetchers):
    readme = tmp_path / "README.md"
    readme.write_text(f"Before\n{cli.NOW_START}\nold\n{cli.NOW_END}\nAfter\n")
    out = tmp_path / "out"
    args = ["build", "--out", str(out), "--readme", str(readme)]
    assert cli.main(args) == 0
    text = readme.read_text()
    assert text.startswith(f"Before\n{cli.NOW_START}\n")
    assert text.endswith(f"{cli.NOW_END}\nAfter\n")
    elements = ET.fromstring(f"<main>{text}</main>")
    panel = elements.find("./div")
    assert panel is not None
    assert panel[-2].tag == "br" and panel[-2].attrib["clear"] == "all"
    footer = panel[-1].find("./picture/img")
    assert footer is not None
    assert footer.attrib["src"].endswith("/output/now-footer-light.svg")
    assert "align" not in footer.attrib
    for image in panel.findall(".//img")[:-1]:
        assert image.attrib["align"] == "right"
        assert "height" not in image.attrib
    assert "height" not in footer.attrib
    links = elements.findall(".//a")
    assert [link.attrib["href"] for link in links] == [
        "https://github.com/h1994st/dotptr",
        "https://github.com/h1994st/rllvm",
        "https://github.com/AFLplusplus/Grammar-Mutator",
    ]
    for link in links:
        repo = link.attrib["href"].removeprefix("https://github.com/")
        picture = link.find("picture")
        assert picture is not None
        for tag, attr, theme in (("source", "srcset", "dark"), ("img", "src", "light")):
            image = picture.find(tag)
            assert image is not None
            path = f"now/{repo}-{theme}.svg"
            assert image.attrib[attr].endswith(f"/output/{path}")
            root = ET.parse(out / path).getroot()
            assert repo.rsplit("/", 1)[-1] in "".join(root.itertext())
    assert cli.main(args) == 0
    assert readme.read_text() == text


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
    assert (
        html.index("card-dark.svg")
        < html.index("now/h1994st/dotptr-dark.svg")
        < html.index("stats-dark.svg")
    )
    assert 'href="https://github.com/h1994st/dotptr"' in html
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
