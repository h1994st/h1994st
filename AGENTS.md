<!-- dotptr:conventions -->

## Conventions

Follow these rules. A rule that names a skill has more detail in that skill.

- Write all project instructions for agents in `AGENTS.md`, for Claude Code
  too. `CLAUDE.md` contains only `@AGENTS.md`. Do not add text to `CLAUDE.md`.
- Commits use Conventional Commits. Keep the body empty, or write one or two
  short sentences when necessary. Git hooks (pre-commit) check each commit
  message and each pushed branch name. Do not skip them with `--no-verify`.
- Branch names use Conventional Branch, for example `feat/add-parser`.
- A PR title uses Conventional Commits. The PR body follows the PR template:
  Problem, Changes, and Test, each short. Do not repeat the technical detail of
  the diff. CI checks the title and the body.
- Merge only with squash merge. The squash commit uses the PR title, so the
  title must be a valid Conventional Commit.
- Releases use release-please. Rust projects also use cargo-dist. Do not
  change versions by hand.
- Write documentation, commit messages, and PR text in ASD-STE100. Use the
  `technical-writing` skill.
- Change dependencies only with tools: `brew bundle add` or `brew bundle remove`
  for the `Brewfile`, `uv add` or `uv remove`, `cargo add` or `cargo remove`. Do
  not edit these manifests or lockfiles by hand. Use the `project-tooling`
  skill.
- Use a `justfile` to run commands. Install `just` with Homebrew.
- Hooks format each file that you edit: `cargo fmt`, `ruff`, and `prettier`
  for JSON, YAML, and Markdown. `just lint` runs the linters, for example
  `cargo clippy` and `ty`.
- For GitHub merge settings and branch rules, use the `github-repo-setup`
  skill.

<!-- /dotptr:conventions -->
