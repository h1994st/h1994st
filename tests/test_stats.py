import xml.etree.ElementTree as ET

from conftest import PAL
from profile_gen.github import LangShare, Stats, Streak
from profile_gen.stats import render_stats

STREAK = Streak(current=113, longest=140)
STATS = Stats(22, 1234)
LANGS = [
    LangShare("Rust", "#dea584", 0.3),
    LangShare("Python", "#3572A5", 0.27),
    LangShare("Other", None, 0.43),
]


def height(svg: str) -> int:
    return int(ET.fromstring(svg).get("height", "0"))


def test_stats_shows_numbers_and_labels():
    svg = render_stats(STREAK, STATS, LANGS, PAL, "dark")
    ET.fromstring(svg)
    assert ">113<" in svg and ">140<" in svg and "1,234" in svg
    assert "day streak" in svg and "longest streak" in svg
    assert "contributions in the last year" in svg


def test_stats_legend_shows_rounded_percentages():
    svg = render_stats(STREAK, STATS, LANGS, PAL, "dark")
    assert "Rust 30%" in svg and "Python 27%" in svg and "Other 43%" in svg


def test_stats_other_uses_fg3():
    svg = render_stats(STREAK, STATS, LANGS, PAL, "dark")
    assert f'fill="{PAL.fg3}"' in svg


def test_stats_legend_wraps_many_languages():
    many = [LangShare(f"Language{i}", "#123456", 0.1) for i in range(10)]
    assert height(render_stats(STREAK, STATS, many, PAL, "dark")) > height(
        render_stats(STREAK, STATS, LANGS, PAL, "dark")
    )


def test_stats_without_languages_has_no_bar():
    svg = render_stats(STREAK, STATS, [], PAL, "dark")
    ET.fromstring(svg)
    assert 'class="lang-bar"' not in svg


def test_stats_honours_reduced_motion():
    svg = render_stats(STREAK, STATS, LANGS, PAL, "dark")
    assert "animation:none" in svg.split("prefers-reduced-motion: reduce", 1)[1]
