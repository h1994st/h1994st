"""The neofetch-style card: the ASCII portrait on a CRT screen, and typing."""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from profile_gen.config import Palette
from profile_gen.svg import COL, esc

PORTRAIT = Path(__file__).resolve().parents[2] / "assets" / "portrait.txt"
LINE_HEIGHT = 1.15  # in em, as on the website CRT
SCREEN_PAD = 12
SWEEP_H = 60


def load_portrait(path: Path = PORTRAIT) -> list[str]:
    lines = path.read_text(encoding="utf-8").rstrip("\n").split("\n")
    if len({len(line) for line in lines}) != 1:
        raise ValueError(f"{path}: the lines do not all have the same length")
    return lines


def screen_size(art: Sequence[str], font_size: float = 7) -> tuple[float, float]:
    """The width and height of the CRT screen, padding included."""
    width = len(art[0]) * COL * font_size + 2 * SCREEN_PAD
    height = len(art) * LINE_HEIGHT * font_size + 2 * SCREEN_PAD
    return width, height


def portrait_screen(
    art: Sequence[str], palette: Palette, x: float, y: float, font_size: float = 7
) -> tuple[str, str]:
    """The SVG fragment and the CSS of the CRT screen with the portrait."""
    sw, sh = screen_size(art, font_size)
    text_w = len(art[0]) * COL * font_size
    line_h = LINE_HEIGHT * font_size
    p = palette.phosphor
    defs = (
        "<defs>"
        f'<radialGradient id="crt-bg"><stop offset="0" stop-color="{palette.crt_center}"/>'
        f'<stop offset="0.8" stop-color="{palette.crt_edge}"/></radialGradient>'
        '<filter id="crt-glow" x="-5%" y="-5%" width="110%" height="110%">'
        '<feGaussianBlur stdDeviation="2" result="wide"/>'
        '<feGaussianBlur in="SourceGraphic" stdDeviation="0.6" result="near"/>'
        '<feMerge><feMergeNode in="wide"/><feMergeNode in="near"/>'
        '<feMergeNode in="SourceGraphic"/></feMerge></filter>'
        '<pattern id="crt-scan" width="4" height="3" patternUnits="userSpaceOnUse">'
        '<rect width="4" height="1.5" fill="rgb(0 0 0 / 0.22)"/></pattern>'
        '<linearGradient id="crt-sweep" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{p}" stop-opacity="0"/>'
        f'<stop offset="0.5" stop-color="{p}" stop-opacity="0.10"/>'
        f'<stop offset="1" stop-color="{p}" stop-opacity="0"/></linearGradient>'
        f'<clipPath id="crt-clip"><rect x="{x}" y="{y}" width="{sw}" height="{sh}" rx="8"/>'
        "</clipPath></defs>"
    )
    rows = "".join(
        f'<text x="{x + SCREEN_PAD}" y="{y + SCREEN_PAD + i * line_h + 0.9 * font_size:.2f}" '
        f'textLength="{text_w}" lengthAdjust="spacingAndGlyphs" '
        f'xml:space="preserve">{esc(line)}</text>'
        for i, line in enumerate(art)
    )
    fragment = (
        f"{defs}"
        f'<rect x="{x}" y="{y}" width="{sw}" height="{sh}" rx="8" fill="url(#crt-bg)"/>'
        f'<g clip-path="url(#crt-clip)">'
        f'<g filter="url(#crt-glow)" fill="{p}" font-size="{font_size}">{rows}</g>'
        f'<rect class="crt-sweep" x="{x}" y="{y - SWEEP_H}" width="{sw}" '
        f'height="{SWEEP_H}" fill="url(#crt-sweep)"/>'
        f'<rect x="{x}" y="{y}" width="{sw}" height="{sh}" fill="url(#crt-scan)"/>'
        "</g>"
    )
    css = (
        ".crt-sweep{animation:crt-sweep 8s ease-in-out infinite}"
        f"@keyframes crt-sweep{{from{{transform:translateY(0)}}"
        f"to{{transform:translateY({sh + SWEEP_H}px)}}}}"
        "@media (prefers-reduced-motion: reduce){.crt-sweep{animation:none;display:none}}"
    )
    return fragment, css


@dataclass(frozen=True)
class Slot:
    start: float
    typed: float
    held: float
    end: float


def typing_schedule(
    lines: Sequence[str],
    type_s: float = 0.07,
    hold_s: float = 2.0,
    delete_s: float = 0.03,
    gap_s: float = 0.4,
) -> tuple[list[Slot], float]:
    slots = []
    start = 0.0
    for line in lines:
        n = len(line)
        typed = start + n * type_s
        held = typed + hold_s
        end = held + n * delete_s
        slots.append(Slot(start, typed, held, end))
        start = end + gap_s
    return slots, start
