"""The stats panel: streaks, contributions, and the language bar."""

from collections.abc import Sequence

from profile_gen.config import Palette, Theme
from profile_gen.github import LangShare, Stats, Streak
from profile_gen.svg import COL, embed_font, esc, svg_doc, window

WIDTH = 840
COLUMNS = (24, 304, 584)
NUMBER_Y, LABEL_Y = 84, 106
BAR_X, BAR_Y, BAR_W, BAR_H = 24, 138, 792, 10
LEGEND_SIZE, LEGEND_LINE, LEGEND_GAP = 13, 22, 24
COUNT_STEPS, COUNT_S = 10, 1.2


def _big(x: int, value: int, fill: str, attrs: str = "") -> str:
    return (
        f'<text{attrs} x="{x}" y="{NUMBER_Y}" font-size="32" font-weight="600" '
        f'fill="{fill}">{value:,}</text>'
    )


def _count_up(value: int, x: int, palette: Palette) -> tuple[str, str]:
    """Stacked numbers 0 → value, each one visible for its part of COUNT_S."""
    step_s = COUNT_S / COUNT_STEPS
    texts = []
    for k in range(COUNT_STEPS + 1):
        shown = round(value * k / COUNT_STEPS)
        last = k == COUNT_STEPS
        cls = "cu cu-last" if last else "cu"
        timing = f"appear 0.01s {COUNT_S}s both" if last else f"blip {step_s}s {k * step_s:.2f}s"
        texts.append(_big(x, shown, palette.accent, f' class="{cls}" style="animation:{timing}"'))
    css = (
        ".cu{opacity:0}"
        "@keyframes blip{0%,100%{opacity:1}}"
        "@keyframes appear{from{opacity:0}to{opacity:1}}"
    )
    return "".join(texts), css


def _legend(langs: Sequence[LangShare], palette: Palette) -> tuple[str, float, str]:
    """The legend items, the baseline of the last line, and the text used."""
    parts, used = [], []
    x, y = BAR_X, BAR_Y + BAR_H + 26
    for lang in langs:
        label = f"{lang.name} {lang.share:.0%}"
        width = 16 + len(label) * COL * LEGEND_SIZE
        if x > BAR_X and x + width > WIDTH - 24:
            x, y = BAR_X, y + LEGEND_LINE
        dot = lang.color or palette.fg3
        parts.append(
            f'<circle cx="{x + 5}" cy="{y - 4.5}" r="5" fill="{dot}"/>'
            f'<text x="{x + 16}" y="{y}" font-size="{LEGEND_SIZE}" fill="{palette.fg2}">'
            f"{esc(label)}</text>"
        )
        used.append(label)
        x += width + LEGEND_GAP
    return "".join(parts), y, "".join(used)


def _bar(langs: Sequence[LangShare], palette: Palette) -> str:
    segments, x = [], float(BAR_X)
    for i, lang in enumerate(langs):
        width = lang.share * BAR_W
        gap = 0 if i == len(langs) - 1 else 1
        fill = lang.color or palette.fg3
        segments.append(
            f'<rect x="{x:.2f}" y="{BAR_Y}" width="{max(width - gap, 0):.2f}" '
            f'height="{BAR_H}" fill="{fill}"/>'
        )
        x += width
    return (
        f'<clipPath id="bar-clip"><rect x="{BAR_X}" y="{BAR_Y}" width="{BAR_W}" '
        f'height="{BAR_H}" rx="5"/></clipPath>'
        f'<g clip-path="url(#bar-clip)"><g class="lang-bar">{"".join(segments)}</g></g>'
    )


def render_stats(
    streak: Streak, stats: Stats, langs: Sequence[LangShare], palette: Palette, theme: Theme
) -> str:
    title = "stats"
    labels = ("day streak", "longest streak", "contributions in the last year")
    current, count_css = _count_up(streak.current, COLUMNS[0], palette)
    numbers = [
        current,
        _big(COLUMNS[1], streak.longest, palette.fg),
        _big(COLUMNS[2], stats.contributions, palette.fg),
    ]
    label_svg = "".join(
        f'<text x="{x}" y="{LABEL_Y}" font-size="12" fill="{palette.fg3}">{label}</text>'
        for x, label in zip(COLUMNS, labels, strict=True)
    )
    body = "".join(numbers) + label_svg
    used = "".join(labels) + "0123456789," + title
    if langs:
        legend, last_y, legend_text = _legend(langs, palette)
        body += _bar(langs, palette) + legend
        used += legend_text
        height = round(last_y + 20)
    else:
        height = LABEL_Y + 22
    style = (
        embed_font(used)
        + count_css
        + "@keyframes grow{from{transform:scaleX(0)}to{transform:scaleX(1)}}"
        + f".lang-bar{{transform-origin:{BAR_X}px 0;animation:grow 0.8s ease-out both}}"
        + "@media (prefers-reduced-motion: reduce){"
        + ".cu,.lang-bar{animation:none!important}.cu-last{opacity:1}}"
    )
    svg_body = window(WIDTH, height, title, palette) + body
    return svg_doc(
        WIDTH, height, style, svg_body, "Contribution streak and the languages I write most"
    )
