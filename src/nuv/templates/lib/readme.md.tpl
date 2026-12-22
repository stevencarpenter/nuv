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

Set `version` in `pyproject.toml`, then push the tag `vX.Y.Z`. Read `.github/workflows/publish.yml` first.

## Development

```bash
uv run pytest                 # test, with coverage gate
uv run ruff check .           # lint
uv run ruff format .          # format
uv run ty check               # type check
uv build                      # wheel + sdist
```
