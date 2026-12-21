"""Read the one-liners from the website front matter."""

import re
import tomllib
import urllib.request
from dataclasses import dataclass

TIMEOUT_S = 20


@dataclass(frozen=True)
class SiteContent:
    intro: tuple[str, ...]


def parse_front_matter(text: str) -> SiteContent:
    parts = re.split(r"^\+\+\+[ \t]*$", text, maxsplit=2, flags=re.MULTILINE)
    if len(parts) < 3 or parts[0].strip():
        raise ValueError("no TOML front matter between +++ lines")
    data = tomllib.loads(parts[1])
    intro = data.get("extra", {}).get("intro")
    if not intro:
        raise ValueError("front matter has no extra.intro list")
    return SiteContent(intro=tuple(intro))


def fetch_site(url: str) -> SiteContent:
    with urllib.request.urlopen(url, timeout=TIMEOUT_S) as response:
        return parse_front_matter(response.read().decode("utf-8"))
