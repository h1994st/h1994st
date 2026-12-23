"""Shared SVG pieces: escaping, the embedded font, and the document root."""

import base64
import io
from functools import cache
from pathlib import Path
from xml.sax.saxutils import escape

from fontTools import subset
from fontTools.ttLib import TTFont

from profile_gen.config import Palette

FONT = Path(__file__).resolve().parents[2] / "assets" / "fonts" / "geist-mono.woff2"
FAMILY = "GeistMono"
FONT_STACK = f"{FAMILY}, ui-monospace, SFMono-Regular, Menlo, monospace"
COL = 0.6  # the advance of each Geist Mono glyph, in em


def esc(text: str) -> str:
    return escape(text, {'"': "&quot;", "'": "&apos;"})


@cache
def _subset(chars: str) -> bytes:
    options = subset.Options()
    options.flavor = "woff2"
    options.layout_features = ["*"]
    font = TTFont(FONT)
    subsetter = subset.Subsetter(options)
    subsetter.populate(text=chars)
    subsetter.subset(font)
    out = io.BytesIO()
    font.flavor = "woff2"
    font.save(out)
    return out.getvalue()


@cache
def _cmap() -> frozenset[int]:
    return frozenset(TTFont(FONT).getBestCmap() or {})


def missing_glyphs(text: str) -> set[str]:
    """The characters of `text` that Geist Mono has no glyph for."""
    return {char for char in text if ord(char) not in _cmap() and not char.isspace()}


def embed_font(text: str) -> str:
    chars = "".join(sorted(set(text) | {" "}))
    data = base64.b64encode(_subset(chars)).decode()
    return (
        f'@font-face{{font-family:"{FAMILY}";'
        f'src:url(data:font/woff2;base64,{data}) format("woff2");'
        "font-weight:100 900;}"
    )


def window(width: int, height: int, title: str, palette: Palette) -> str:
    """A terminal window: the frame, a title bar with three dots, and a title."""
    return window_frame(width, height, palette) + window_title(width, title, palette)


def window_frame(width: int, height: int, palette: Palette) -> str:
    return (
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="12" '
        f'fill="{palette.surface}" stroke="{palette.line}"/>'
        f'<line x1="0" y1="32.5" x2="{width}" y2="32.5" stroke="{palette.line}"/>'
    )


def window_title(width: int, title: str, palette: Palette) -> str:
    dots = "".join(
        f'<circle cx="{20 + 16 * i}" cy="16" r="5" fill="{palette.fg3}" opacity="0.5"/>'
        for i in range(3)
    )
    return (
        f"{dots}"
        f'<text x="{width / 2}" y="20" text-anchor="middle" font-size="12" '
        f'fill="{palette.fg3}">{esc(title)}</text>'
    )


def svg_doc(
    width: int,
    height: int,
    style: str,
    body: str,
    title: str,
    *,
    top: int = 0,
    frame: str | None = None,
) -> str:
    # WebKit rounds the height of an SVG image down to a full pixel. Without
    # preserveAspectRatio="none", it then also makes the panel narrower.
    view_box = f'viewBox="0 {top} {width} {height}"'
    root_view = f' width="{width}" {view_box} preserveAspectRatio="none"'
    if frame is not None:
        # Let the browser set the strip width. The frame fills the viewport,
        # and the content keeps its aspect ratio.
        viewport = f'width="100%" height="100%" {view_box}'
        body = (
            f'<svg {viewport} preserveAspectRatio="none">{frame}</svg><svg {viewport}>{body}</svg>'
        )
        root_view = ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" height="{height}"{root_view} '
        'role="img" '
        f'font-family="{FONT_STACK}">'
        f"<title>{esc(title)}</title><style>{style}</style>{body}</svg>"
    )
