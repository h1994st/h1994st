from pathlib import Path

from profile_gen.config import load_config


def test_load_config_reads_profile_toml():
    cfg = load_config(Path("profile.toml"))
    assert cfg.login == "h1994st"
    assert cfg.exclude == ("h1994st", "foo", "homebrew-tap", "h1994st.github.io")
    assert cfg.card_rows[0] == ("Name", "Shengtuo Hu (nu1lptr)")
    assert cfg.card_rows[-1] == ("Streak", "{streak} days")
    assert cfg.rows == 6
    assert (cfg.languages, cfg.since_year) == (5, 2013)
    assert cfg.timezone == "America/Los_Angeles"
    assert cfg.palettes["dark"].accent == "#9bc0ae"
    assert cfg.palettes["light"].phosphor == "#9bc0ae"
