# Write the SVG images into out/. Uses $GITHUB_TOKEN, or the gh CLI token.
build readme="":
    GITHUB_TOKEN="${GITHUB_TOKEN:-$(gh auth token)}" uv run profile-gen build --out out {{ if readme == "" { "" } else { "--readme " + quote(readme) } }}

# Build, then write out/preview.html with the images in dark and light.
preview: build
    uv run profile-gen preview --out out

test:
    uv run pytest -q

lint:
    uv run ruff check .
    uv run ruff format --check .
    uv run ty check
