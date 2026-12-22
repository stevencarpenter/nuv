# Publishes to PyPI when you push a v* tag. It uses trusted publishing, so it needs no token.
# Before the first release: add this repository, this workflow file, and the "pypi"
# environment as a trusted publisher at https://pypi.org/manage/account/publishing/
name: Publish to PyPI

on:
  push:
    tags: ["v*"]

# Actions are pinned to commit SHAs, because a tag can move. Update the pins from time to time.
permissions: {{}}

# Only the publish job can request the PyPI token. It runs no project code.
jobs:
  build:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - uses: astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2
        with:
          version: "0.14.0"
      # PyPI never lets you reuse a version, so stop when the tag and the version differ.
      - run: test "v$(uv version --short)" = "$GITHUB_REF_NAME"
      - run: uv sync --locked
      - run: uv run --locked pytest
      - run: uv build
      - uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2
        with:
          name: dist
          path: dist/

  publish:
    needs: build
    runs-on: ubuntu-latest
    environment: pypi
    permissions:
      id-token: write
    steps:
      - uses: actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333 # v8.0.2
        with:
          name: dist
          path: dist/
      - uses: pypa/gh-action-pypi-publish@7245906fb61fa33a13554f9d5fb856fe61758086 # v1.14.3
