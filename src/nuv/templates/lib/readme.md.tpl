# {name}

A typed Python library. Scaffolded by [nuv](https://github.com/stevencarpenter/nuv) (`lib` archetype).

## Usage

```bash
uv add --editable path/to/{name}
```

```python
import {module_name}

{module_name}.greet("you")
```

## Release

Read `.github/workflows/publish.yml` first. Then:

1. Run `uv version X.Y.Z`. It updates `pyproject.toml` and `uv.lock`.
2. Commit both files.
3. Push the tag `vX.Y.Z`. The workflow stops when the tag and the version differ.

## Development

```bash
uv run pytest                 # test, with coverage gate
uv run ruff check .           # lint
uv run ruff format .          # format
uv run ty check               # type check
uv build                      # wheel + sdist
```
