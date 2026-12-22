import xml.etree.ElementTree as ET
from dataclasses import astuple
from pathlib import Path

import pytest

from conftest import CFG, PAL
from profile_gen.card import (
    Slot,
    load_portrait,
    portrait_screen,
    render_card,
    typing_schedule,
)
from profile_gen.github import Streak
from profile_gen.site import parse_front_matter
from profile_gen.svg import esc


def test_load_portrait_is_80_by_42():
    art = load_portrait()
    assert len(art) == 42 and {len(line) for line in art} == {80}
    assert set("".join(art)) <= set(" ░▒▓█")


def test_load_portrait_rejects_ragged_lines(tmp_path):
    path = tmp_path / "art.txt"
    path.write_text("ab\nabc\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_portrait(path)


def test_portrait_screen_is_dark_in_light_theme():
    frag, css = portrait_screen(load_portrait(), CFG.palettes["light"], 16, 44)
    assert "#233b32" in frag and "#9bc0ae" in frag + css
    assert "prefers-reduced-motion: reduce" in css


def test_typing_schedule_chains_slots():
    slots, total = typing_schedule(["ab", "c"])
    assert isinstance(slots[0], Slot)
    assert astuple(slots[0]) == pytest.approx((0, 0.14, 2.14, 2.2))
    assert slots[1].start == pytest.approx(2.6)
    assert total == pytest.approx(slots[1].end + 0.4)


ART = load_portrait()
STREAK = Streak(current=113, longest=113)
SITE = parse_front_matter((Path(__file__).parent / "fixtures" / "_index.md").read_text())


def test_card_shows_info_rows():
    svg = render_card(CFG, ART, ["x"], STREAK, PAL, "dark")
    for text in (
        "whoami",
        "h1994st@github",
        "Shengtuo Hu (nu1lptr)",
        "Palo Alto Networks",
        "113 days",
    ):
        assert text in svg


def test_card_is_valid_xml_in_both_themes():
    for theme in ("dark", "light"):
        ET.fromstring(render_card(CFG, ART, SITE.intro, STREAK, CFG.palettes[theme], theme))


def test_card_contains_every_one_liner():
    svg = render_card(CFG, ART, SITE.intro, STREAK, PAL, "dark")
    assert all(esc(line) in svg for line in SITE.intro)


def test_card_escapes_xml():
    svg = render_card(CFG, ART, ["a < b & c's"], STREAK, PAL, "dark")
    ET.fromstring(svg)
    assert "a &lt; b &amp; c&apos;s" in svg


def test_card_cuts_long_one_liners():
    svg = render_card(CFG, ART, ["x" * 100], STREAK, PAL, "dark")
    assert "x" * 85 + "…" in svg and "x" * 86 not in svg


def test_card_honours_reduced_motion():
    svg = render_card(CFG, ART, SITE.intro, STREAK, PAL, "dark")
    reduced = svg.split("prefers-reduced-motion: reduce", 1)[1]
    assert "animation:none" in reduced


def test_card_streak_of_one_day_is_singular():
    svg = render_card(CFG, ART, ["x"], Streak(current=1, longest=5), PAL, "dark")
    assert ">1 day<" in svg and "1 days" not in svg


def test_card_without_one_liners_is_valid():
    ET.fromstring(render_card(CFG, ART, [], STREAK, PAL, "dark"))


def test_card_does_not_animate_inside_clip_paths():
    # WebKit (Safari and all iOS browsers) ignores CSS animation and transforms
    # in a clipPath, and then all the one-liners show on top of each other.
    svg = render_card(CFG, ART, SITE.intro, STREAK, PAL, "dark")
    ns = "{http://www.w3.org/2000/svg}"
    clips = list(ET.fromstring(svg).iter(f"{ns}clipPath"))
    assert clips
    assert not [el for clip in clips for el in clip.iter() if el.get("class") or el.get("style")]


def test_card_hides_one_liners_by_default():
    svg = render_card(CFG, ART, SITE.intro, STREAK, PAL, "dark")
    assert ".ty{opacity:0}" in svg
    assert svg.count('<text class="ty ') == len(SITE.intro)
    assert ".ty0{opacity:1}" in svg.split("@media (prefers-reduced-motion: reduce){.ty", 1)[1]
