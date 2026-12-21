import xml.etree.ElementTree as ET
from datetime import UTC, datetime, timedelta

from conftest import PAL
from profile_gen.github import RepoRow, Stats
from profile_gen.now import render_now

NOW = datetime(2026, 12, 20, 12, tzinfo=UTC)
STATS = Stats(stars=22, contributions=1234)
ROWS = [
    RepoRow("dotptr", "Shell", "#89e051", 0, NOW - timedelta(days=1)),
    RepoRow("rllvm", "Rust", "#dea584", 7, NOW - timedelta(days=2)),
    RepoRow("AFLplusplus/Grammar-Mutator", "Python", "#3572A5", 279, NOW - timedelta(days=3)),
]


def height(svg: str) -> int:
    return int(ET.fromstring(svg).get("height", "0"))


def test_now_lists_rows_in_order():
    svg = render_now(ROWS, STATS, NOW, PAL, "dark")
    ET.fromstring(svg)
    positions = [svg.index(r.name) for r in ROWS]
    assert positions == sorted(positions)
    assert "1d ago" in svg and "279" in svg and "Rust" in svg


def test_now_hides_zero_stars():
    svg = render_now(ROWS[:1], STATS, NOW, PAL, "dark")
    assert ">0<" not in svg


def test_now_truncates_long_names():
    row = RepoRow("a" * 40, "Rust", "#dea584", 0, NOW)
    svg = render_now([row], STATS, NOW, PAL, "dark")
    assert "a" * 27 + "…" in svg and "a" * 28 not in svg


def test_now_handles_missing_language():
    row = RepoRow("site", None, None, 0, NOW)
    svg = render_now([row], STATS, NOW, PAL, "dark")
    assert "—" in svg and f'fill="{PAL.fg3}"' in svg


def test_now_height_follows_row_count():
    assert height(render_now(ROWS[:2], STATS, NOW, PAL, "dark")) < height(
        render_now(ROWS, STATS, NOW, PAL, "dark")
    )


def test_now_footer_shows_stats_and_date():
    svg = render_now(ROWS, STATS, NOW, PAL, "dark")
    assert "22 stars on my repos" in svg
    assert "refreshed 2026-12-20" in svg


def test_now_honours_reduced_motion():
    svg = render_now(ROWS, STATS, NOW, PAL, "dark")
    assert "animation:none" in svg.split("prefers-reduced-motion: reduce", 1)[1]
