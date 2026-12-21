from dataclasses import astuple

import pytest

from conftest import CFG
from profile_gen.card import Slot, load_portrait, portrait_screen, typing_schedule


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
