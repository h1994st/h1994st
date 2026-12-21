"""The `profile-gen` command: build the images and the local preview page."""

import argparse
import os
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from profile_gen.card import load_portrait, render_card
from profile_gen.config import load_config
from profile_gen.github import (
    GitHubError,
    fetch_calendar,
    fetch_graphql,
    fetch_pushes,
    language_shares,
    select_repos,
    streaks,
    summarize,
)
from profile_gen.now import render_now
from profile_gen.site import fetch_site
from profile_gen.stats import render_stats
from profile_gen.svg import missing_glyphs

IMAGES = ("card", "now", "stats", "snake")  # README order
THEMES = (("dark", "#0d1117"), ("light", "#ffffff"))


def utc_now() -> datetime:
    return datetime.now(UTC)


def build(out: Path, config: Path) -> int:
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        print("error: GITHUB_TOKEN is not set", file=sys.stderr)
        return 1
    cfg = load_config(config)
    now = utc_now()
    today = now.astimezone(ZoneInfo(cfg.timezone)).date()
    try:
        site = fetch_site(cfg.site_front_matter)
        data = fetch_graphql(cfg.login, token)
        days = fetch_calendar(cfg.login, token, cfg.since_year, today)
        pushes = fetch_pushes(cfg.login, token)
    except (GitHubError, OSError, ValueError, KeyError) as error:
        print(f"error: fetch failed: {error}", file=sys.stderr)
        return 1

    # The typing animation steps one 0.6 em column for each character. A
    # character without a Geist Mono glyph uses a fallback font with another
    # width, and the clip and the cursor go out of line.
    intro = []
    for line in site.intro:
        if missing := missing_glyphs(line):
            print(
                f"warning: one-liner skipped, no glyph for {sorted(missing)}: {line}",
                file=sys.stderr,
            )
        else:
            intro.append(line)

    art = load_portrait()
    streak = streaks(days, today)
    stats = summarize(data)
    rows = select_repos(data, cfg.login, cfg.exclude, cfg.rows, pushes)
    langs = language_shares(data, cfg.login, cfg.exclude, cfg.languages)
    files = {}
    for theme, _ in THEMES:
        palette = cfg.palettes[theme]
        files[f"card-{theme}.svg"] = render_card(cfg, art, intro, streak, palette, theme)
        files[f"now-{theme}.svg"] = render_now(rows, stats, now, palette, theme)
        files[f"stats-{theme}.svg"] = render_stats(streak, stats, langs, palette, theme)

    out.mkdir(parents=True, exist_ok=True)
    for name, svg in files.items():
        (out / name).write_text(svg, encoding="utf-8")
    print(f"wrote {len(files)} images to {out}")
    return 0


def preview(out: Path) -> int:
    columns = []
    for theme, background in THEMES:
        images = "".join(
            f'<img src="{name}-{theme}.svg" width="840" alt="{name}">'
            for name in IMAGES
            if (out / f"{name}-{theme}.svg").exists()
        )
        columns.append(f'<div class="col" style="background:{background}">{images}</div>')
    html = (
        "<!doctype html><meta charset=utf-8><title>profile preview</title>"
        "<style>body{margin:0;display:flex}"
        ".col{display:flex;flex-direction:column;gap:16px;padding:24px}</style>" + "".join(columns)
    )
    (out / "preview.html").write_text(html, encoding="utf-8")
    print(f"wrote {out / 'preview.html'}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="profile-gen")
    commands = parser.add_subparsers(dest="command", required=True)
    build_cmd = commands.add_parser("build", help="fetch data and write the SVG images")
    build_cmd.add_argument("--out", type=Path, required=True)
    build_cmd.add_argument("--config", type=Path, default=Path("profile.toml"))
    preview_cmd = commands.add_parser("preview", help="write preview.html for the images")
    preview_cmd.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "build":
        return build(args.out, args.config)
    return preview(args.out)
