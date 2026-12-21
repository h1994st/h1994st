"""The "now building" panel: the repositories with the most recent activity."""

import math
from collections.abc import Sequence
from datetime import datetime

from profile_gen.config import Palette, Theme
from profile_gen.github import RepoRow, Stats, relative_age
from profile_gen.svg import embed_font, esc, svg_doc, window

WIDTH = 840
TOP = 44
ROW_H = 34
FONT_SIZE = 14
MAX_NAME = 28
NAME_X, LANG_X, STAR_X, AGE_X = 24, 400, 600, 816


def star(cx: float, cy: float, r: float, fill: str) -> str:
    """A five-point star: Geist Mono has no ★ glyph."""
    points = []
    for i in range(10):
        radius = r if i % 2 == 0 else r * 0.45
        angle = math.pi / 2 + i * math.pi / 5
        points.append(f"{cx + radius * math.cos(angle):.2f},{cy - radius * math.sin(angle):.2f}")
    return f'<polygon points="{" ".join(points)}" fill="{fill}"/>'


def _name(name: str) -> str:
    return name if len(name) <= MAX_NAME else name[: MAX_NAME - 1] + "…"


def render_now(
    rows: Sequence[RepoRow], stats: Stats, now: datetime, palette: Palette, theme: Theme
) -> str:
    parts, used = [], []
    for i, row in enumerate(rows):
        top = TOP + i * ROW_H
        base = top + 22
        name = _name(row.name)
        language = row.language or "—"
        age = relative_age(row.active, now)
        dot = row.color or palette.fg3
        cells = [
            f'<text x="{NAME_X}" y="{base}" fill="{palette.fg}" font-weight="600">{esc(name)}</text>',
            f'<circle cx="{LANG_X + 5}" cy="{base - 5}" r="5" fill="{dot}"/>',
            f'<text x="{LANG_X + 18}" y="{base}" fill="{palette.fg2}">{esc(language)}</text>',
            f'<text x="{AGE_X}" y="{base}" fill="{palette.fg3}" text-anchor="end">{age}</text>',
        ]
        if row.stars:
            cells.append(star(STAR_X + 5.5, base - 5, 5.5, palette.fg3))
            cells.append(
                f'<text x="{STAR_X + 17}" y="{base}" fill="{palette.fg2}">{row.stars}</text>'
            )
        if i:
            cells.insert(
                0,
                f'<line x1="16" y1="{top + 0.5}" x2="{WIDTH - 16}" y2="{top + 0.5}" '
                f'stroke="{palette.line}"/>',
            )
        parts.append(f'<g class="row" style="animation-delay:{0.12 * i:.2f}s">{"".join(cells)}</g>')
        used += [name, language, age, str(row.stars)]

    parts = [f'<g font-size="{FONT_SIZE}">{"".join(parts)}</g>']
    footer_y = TOP + len(rows) * ROW_H + 26
    footer = f"{stats.stars} stars on my repos · refreshed {now:%Y-%m-%d}"
    parts.append(star(30, footer_y - 4, 5, palette.fg3))
    parts.append(
        f'<text x="40" y="{footer_y}" font-size="12" fill="{palette.fg3}">{esc(footer)}</text>'
    )
    height = footer_y + 18
    title = "now building"
    style = (
        embed_font("".join(used) + footer + title)
        + "@keyframes fade{from{opacity:0}to{opacity:1}}"
        + ".row{animation:fade 0.4s ease-out both}"
        + "@media (prefers-reduced-motion: reduce){.row{animation:none}}"
    )
    body = window(WIDTH, height, title, palette) + "".join(parts)
    return svg_doc(WIDTH, height, style, body, "Repositories I worked on most recently")
