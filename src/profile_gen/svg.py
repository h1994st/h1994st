"""Shared SVG pieces: escaping, the embedded font, and the document root."""

import base64
import io
from functools import cache
from pathlib import Path
from xml.sax.saxutils import escape

from fontTools import subset
from fontTools.ttLib import TTFont

FONT = Path(__file__).resolve().parents[2] / "assets" / "fonts" / "geist-mono.woff2"
FAMILY = "GeistMono"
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


def embed_font(text: str) -> str:
    chars = "".join(sorted(set(text) | {" "}))
    data = base64.b64encode(_subset(chars)).decode()
    return (
        f'@font-face{{font-family:"{FAMILY}";'
        f'src:url(data:font/woff2;base64,{data}) format("woff2");'
        "font-weight:100 900;}"
    )


def svg_doc(width: int, height: int, style: str, body: str, title: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img">'
        f"<title>{esc(title)}</title><style>{style}</style>{body}</svg>"
    )
