"""The `profile-gen` command: build the images and the local preview page."""

import argparse
import json
import os
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from html import escape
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
from profile_gen.now import render_now, render_now_parts
from profile_gen.site import fetch_site
from profile_gen.stats import render_stats
from profile_gen.svg import missing_glyphs

THEMES = (("dark", "#0d1117"), ("light", "#ffffff"))
NOW_START = "<!-- now building:start -->"
NOW_END = "<!-- now building:end -->"


def utc_now() -> datetime:
    return datetime.now(UTC)


def build(out: Path, config: Path, readme: Path | None = None) -> int:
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
    repos = [row.name if "/" in row.name else f"{cfg.login}/{row.name}" for row in rows]
    langs = language_shares(data, cfg.login, cfg.exclude, cfg.languages)
    files = {}
    for theme, _ in THEMES:
        palette = cfg.palettes[theme]
        files[f"card-{theme}.svg"] = render_card(cfg, art, intro, streak, palette, theme)
        files[f"now-{theme}.svg"] = render_now(rows, stats, now, palette, theme)
        files[f"stats-{theme}.svg"] = render_stats(streak, stats, langs, palette, theme)
        header, images, footer = render_now_parts(rows, stats, now, palette)
        files[f"now-header-{theme}.svg"] = header
        files[f"now-footer-{theme}.svg"] = footer
        for repo, image in zip(repos, images, strict=True):
            files[f"now/{repo}-{theme}.svg"] = image

    if readme is not None:
        repository = os.environ.get("GITHUB_REPOSITORY", f"{cfg.login}/{cfg.login}")
        source = f"https://raw.githubusercontent.com/{repository}/output/"
        before, start, rest = readme.read_text(encoding="utf-8").partition(NOW_START)
        _, end, after = rest.partition(NOW_END)
        if not start or not end:
            print("error: README project markers are missing", file=sys.stderr)
            return 1
        sections = _now_markup(repos, source, width="100%")
        updated_readme = f"{before}{start}\n{sections}\n{end}{after}"

    out.mkdir(parents=True, exist_ok=True)
    for name, svg in files.items():
        path = out / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(svg, encoding="utf-8")
    (out / "now.json").write_text(json.dumps(repos) + "\n", encoding="utf-8")
    if readme is not None:
        readme.write_text(updated_readme, encoding="utf-8")
    print(f"wrote {len(files)} images to {out}")
    return 0


def _now_markup(
    repos: Sequence[str], source: str = "", *, width: str = "840", theme: str | None = None
) -> str:
    sections = [
        ("now-header", "Now building", ""),
        *((f"now/{repo}", f"Open {repo}", f"https://github.com/{repo}") for repo in repos),
        ("now-footer", "Total repository stars and refresh date", ""),
    ]
    markup = ["<div>"]
    for name, alt, url in sections:
        src = escape(f"{source}{name}")
        if name == "now-footer":
            # Give the footer the same baseline spacing as the other panels.
            markup.append('<br clear="all" />')
            alignment = ""
        else:
            # Float the strips to remove inline spacing. Right alignment moves
            # GitHub's image padding outside the visible strip.
            alignment = ' align="right"'
        image = (
            f'<img src="{src}-{theme or "light"}.svg"\nalt="{escape(alt)}" '
            f'width="{width}"{alignment} />'
        )
        if theme is None:
            image = (
                '<picture><source media="(prefers-color-scheme: dark)" '
                f'srcset="{src}-dark.svg"\n/>{image}</picture>'
            )
        if url:
            image = f'<a href="{escape(url)}">{image}</a>'
        markup.append(f"<div>{image}</div>")
    markup.append("</div>")
    return "\n".join(markup)


def preview(out: Path) -> int:
    manifest = out / "now.json"
    repos = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else None
    columns = []
    for theme, background in THEMES:
        images = []
        for name in ("card", "now", "stats", "snake"):
            if name == "now" and repos is not None:
                images.append(_now_markup(repos, theme=theme))
            elif (out / f"{name}-{theme}.svg").exists():
                images.append(f'<img src="{name}-{theme}.svg" width="840" alt="{name}">')
        columns.append(f'<div class="col" style="background:{background}">{"".join(images)}</div>')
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
    build_cmd.add_argument("--readme", type=Path, help="update the project links in this README")
    preview_cmd = commands.add_parser("preview", help="write preview.html for the images")
    preview_cmd.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "build":
        return build(args.out, args.config, args.readme)
    return preview(args.out)
