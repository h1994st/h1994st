"""The neofetch-style card: the ASCII portrait on a CRT screen, and typing."""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from profile_gen.config import Config, Palette, Theme
from profile_gen.github import Streak
from profile_gen.svg import COL, embed_font, esc, svg_doc, window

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
        # A faint halo under sharp text: a strong blur fills the dark gaps
        # between the blocks, and then the face is not recognizable.
        '<feGaussianBlur stdDeviation="2" result="blur"/>'
        '<feComponentTransfer in="blur" result="halo">'
        '<feFuncA type="linear" slope="0.35"/></feComponentTransfer>'
        '<feMerge><feMergeNode in="halo"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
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


WIDTH = 840
SCREEN_X, SCREEN_Y = 16, 44
INFO_X, INFO_Y = 404, 70
INFO_SIZE, INFO_LINE = 15, 26
PROMPT_X = 24
MAX_COLS = 86
CURSOR_H = 18


def _cut(line: str) -> str:
    return line if len(line) <= MAX_COLS else line[: MAX_COLS - 1] + "…"


def _pct(t: float, total: float) -> str:
    return f"{100 * t / total:.3f}%"


def _info(cfg: Config, streak: Streak, palette: Palette) -> tuple[str, str]:
    """The info column and the plain text it contains (for the font subset)."""
    host = f"{cfg.login}@github"
    days = f"{streak.current} day" + ("" if streak.current == 1 else "s")
    rows = [(label, value.replace("{streak}", days)) for label, value in cfg.card_rows]
    pad = max((len(label) for label, _ in rows), default=0) + 2
    lines = [
        f'<tspan fill="{palette.accent}">$ </tspan><tspan fill="{palette.fg}">whoami</tspan>',
        f'<tspan fill="{palette.accent}" font-weight="600">{esc(host)}</tspan>',
        f'<tspan fill="{palette.line}">{"─" * len(host)}</tspan>',
    ] + [
        f'<tspan fill="{palette.accent}">{esc(label.ljust(pad))}</tspan>'
        f'<tspan fill="{palette.fg}">{esc(value)}</tspan>'
        for label, value in rows
    ]
    svg = "".join(
        f'<text x="{INFO_X}" y="{INFO_Y + i * INFO_LINE}" font-size="{INFO_SIZE}" '
        f'xml:space="preserve">{line}</text>'
        for i, line in enumerate(lines)
    )
    plain = "$ whoami" + host + "─" + "".join(label + value for label, value in rows)
    return svg, plain


def _typing(intro: Sequence[str], y: float, palette: Palette) -> tuple[str, str]:
    """The typing line: stacked one-liners, and a cover that moves with the cursor.

    Only the one-liner of the current slot is visible. The cover has the color of
    the window and hides the characters to the right of the cursor. Do not animate
    a clipPath instead: WebKit ignores CSS animation in a clipPath.
    """
    cw = COL * INFO_SIZE
    x0 = PROMPT_X + 2 * cw
    area = (MAX_COLS + 1) * cw
    lines = [_cut(line) for line in intro]
    slots, total = typing_schedule(lines)
    texts, css = [], [".ty{opacity:0}"]
    cursor_frames = ["0%{transform:translateX(0)}"]
    for i, (line, slot) in enumerate(zip(lines, slots, strict=True)):
        n = max(len(line), 1)
        p0, p1 = _pct(slot.start, total), _pct(slot.typed, total)
        p2, p3 = _pct(slot.held, total), _pct(slot.end, total)
        texts.append(
            f'<text class="ty ty{i}" x="{x0}" y="{y}" font-size="{INFO_SIZE}" '
            f'fill="{palette.fg}" xml:space="preserve">{esc(line)}</text>'
        )
        css.append(
            f"@keyframes ty{i}{{0%{{opacity:0}}{p0}{{opacity:1}}{p3},100%{{opacity:0}}}}"
            f".ty{i}{{animation:ty{i} {total:.2f}s step-end infinite}}"
        )
        step = f"animation-timing-function:steps({n},end)"
        far = f"translateX({n * cw:.2f}px)"
        cursor_frames += [
            f"{p0}{{transform:translateX(0);{step}}}",
            f"{p1}{{transform:{far}}}",
            f"{p2}{{transform:{far};{step}}}",
            f"{p3}{{transform:translateX(0)}}",
        ]
    first = max(len(lines[0]), 1) if lines else 0
    css.append(
        f"@keyframes cursor{{{''.join(cursor_frames)}100%{{transform:translateX(0)}}}}"
        f".cursor{{animation:cursor {total:.2f}s infinite}}"
        "@keyframes blink{0%,49%{opacity:1}50%,100%{opacity:0}}"
        ".blink{animation:blink 1.2s infinite}"
        "@media (prefers-reduced-motion: reduce){"
        ".ty,.cursor,.blink{animation:none}"
        ".ty0{opacity:1}"
        f".cursor{{transform:translateX({first * cw:.2f}px)}}}}"
    )
    svg = (
        f'<clipPath id="ty-area"><rect x="{x0}" y="{y - 17}" width="{area:.2f}" height="24"/>'
        "</clipPath>"
        f'<text x="{PROMPT_X}" y="{y}" font-size="{INFO_SIZE}" fill="{palette.accent}">$</text>'
        f'<g clip-path="url(#ty-area)">{"".join(texts)}'
        f'<g class="cursor"><rect x="{x0}" y="{y - 17}" width="{area:.2f}" height="24" '
        f'fill="{palette.surface}"/>'
        f'<rect class="blink" x="{x0 + 1}" y="{y - 14}" '
        f'width="{cw - 2:.2f}" height="{CURSOR_H}" fill="{palette.accent}"/></g></g>'
    )
    return svg, "".join(css)


def render_card(
    cfg: Config,
    art: Sequence[str],
    intro: Sequence[str],
    streak: Streak,
    palette: Palette,
    theme: Theme,
) -> str:
    _, sh = screen_size(art)
    prompt_y = SCREEN_Y + sh + 34
    height = round(prompt_y + 22)
    title = f"{cfg.handle}@github: ~"
    screen, screen_css = portrait_screen(art, palette, SCREEN_X, SCREEN_Y)
    info, info_text = _info(cfg, streak, palette)
    typing, typing_css = _typing(intro, prompt_y, palette)
    values = dict(cfg.card_rows)
    label = f"{values.get('Name', cfg.handle)}, {values.get('Role', '').lower()} at {values.get('Work', '')}"
    used = "".join(art) + info_text + "".join(_cut(line) for line in intro) + title + "$"
    style = embed_font(used) + screen_css + typing_css
    body = window(WIDTH, height, title, palette) + screen + info + typing
    return svg_doc(WIDTH, height, style, body, label)
