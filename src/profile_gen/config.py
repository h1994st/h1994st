"""Load `profile.toml`."""

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

Theme = Literal["dark", "light"]


@dataclass(frozen=True)
class Palette:
    bg: str
    surface: str
    fg: str
    fg2: str
    fg3: str
    line: str
    accent: str
    crt_center: str
    crt_edge: str
    phosphor: str


@dataclass(frozen=True)
class Config:
    login: str
    handle: str
    timezone: str
    card_rows: tuple[tuple[str, str], ...]
    site_front_matter: str
    rows: int
    exclude: tuple[str, ...]
    languages: int
    since_year: int
    palettes: dict[str, Palette]


def load_config(path: Path) -> Config:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return Config(
        login=data["login"],
        handle=data["handle"],
        timezone=data["timezone"],
        card_rows=tuple((label, value) for label, value in data["card"]["rows"]),
        site_front_matter=data["site_front_matter"],
        rows=data["now"]["rows"],
        exclude=tuple(data["now"]["exclude"]),
        languages=data["stats"]["languages"],
        since_year=data["stats"]["since_year"],
        palettes={name: Palette(**values) for name, values in data["palette"].items()},
    )
