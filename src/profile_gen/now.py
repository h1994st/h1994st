"""The "now building" panel: the repositories with the most recent activity."""

import math
from collections.abc import Sequence
from datetime import datetime

from profile_gen.config import Palette, Theme
from profile_gen.github import RepoRow, Stats, relative_age
from profile_gen.svg import embed_font, esc, svg_doc, window, window_frame, window_title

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


ROW_STYLE = (
    "@keyframes fade{from{opacity:0}to{opacity:1}}"
    ".row{animation:fade 0.4s ease-out both}"
    "@media (prefers-reduced-motion: reduce){.row{animation:none}}"
)
TITLE = "now building"
DESCRIPTION = "Repositories I worked on most recently"


def _render_row(row: RepoRow, index: int, now: datetime, palette: Palette) -> tuple[str, str]:
    top = TOP + index * ROW_H
    base = top + 22
    name = _name(row.name)
    language = row.language or "—"
    age = relative_age(row.active, now)
    dot = row.color or palette.fg3
    cells = [
        f'<text x="{NAME_X}" y="{base}" fill="{palette.accent}" font-weight="600">{esc(name)}</text>',
        f'<circle cx="{LANG_X + 5}" cy="{base - 5}" r="5" fill="{dot}"/>',
        f'<text x="{LANG_X + 18}" y="{base}" fill="{palette.fg2}">{esc(language)}</text>',
        f'<text x="{AGE_X}" y="{base}" fill="{palette.fg3}" text-anchor="end">{age}</text>',
    ]
    if row.stars:
        cells.append(star(STAR_X + 5.5, base - 5, 5.5, palette.fg3))
        cells.append(f'<text x="{STAR_X + 17}" y="{base}" fill="{palette.fg2}">{row.stars}</text>')
    if index:
        cells.insert(
            0,
            f'<line x1="16" y1="{top + 0.5}" x2="{WIDTH - 16}" y2="{top + 0.5}" '
            f'stroke="{palette.line}"/>',
        )
    body = (
        f'<g class="row" font-size="{FONT_SIZE}" style="animation-delay:{0.12 * index:.2f}s">'
        f"{''.join(cells)}</g>"
    )
    return body, name + language + age + str(row.stars)


def _render_footer(stats: Stats, now: datetime, palette: Palette, top: int) -> tuple[str, str]:
    y = top + 26
    footer = f"{stats.stars} stars on my repos · refreshed {now:%Y-%m-%d}"
    return (
        star(30, y - 4, 5, palette.fg3)
        + f'<text x="40" y="{y}" font-size="12" fill="{palette.fg3}">{esc(footer)}</text>',
        footer,
    )


def render_now(
    rows: Sequence[RepoRow], stats: Stats, now: datetime, palette: Palette, theme: Theme
) -> str:
    rendered = [_render_row(row, i, now, palette) for i, row in enumerate(rows)]
    footer_top = TOP + len(rows) * ROW_H
    footer, footer_text = _render_footer(stats, now, palette, footer_top)
    height = footer_top + TOP
    frame = window(WIDTH, height, TITLE, palette)
    style = embed_font("".join(text for _, text in rendered) + footer_text + TITLE) + ROW_STYLE
    return svg_doc(
        WIDTH, height, style, frame + "".join(svg for svg, _ in rendered) + footer, DESCRIPTION
    )


def render_now_parts(
    rows: Sequence[RepoRow], stats: Stats, now: datetime, palette: Palette
) -> tuple[str, list[str], str]:
    """Render the header, each linked row, and the footer as adjacent SVGs."""
    footer_top = TOP + len(rows) * ROW_H
    frame = window_frame(WIDTH, footer_top + TOP, palette)
    header = svg_doc(
        WIDTH, TOP, embed_font(TITLE), window_title(WIDTH, TITLE, palette), TITLE, frame=frame
    )
    images = []
    for i, row in enumerate(rows):
        body, chars = _render_row(row, i, now, palette)
        images.append(
            svg_doc(
                WIDTH,
                ROW_H,
                embed_font(chars) + ROW_STYLE,
                body,
                row.name,
                top=TOP + i * ROW_H,
                frame=frame,
            )
        )
    footer, chars = _render_footer(stats, now, palette, footer_top)
    return (
        header,
        images,
        svg_doc(WIDTH, TOP, embed_font(chars), footer, chars, top=footer_top, frame=frame),
    )
