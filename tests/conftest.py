from pathlib import Path

import pytest

from profile_gen.config import load_config

CFG = load_config(Path(__file__).resolve().parents[1] / "profile.toml")
PAL = CFG.palettes["dark"]


@pytest.fixture
def cfg():
    return CFG
