# {name}

Scaffolded by [nuv](https://github.com/stevencarpenter/nuv) (`cli` archetype).

## Usage

```bash
uv run {name} --help
uv run {name} greet you
uv tool install --editable .  # put it on your PATH
```

Add a subcommand: write a module in `src/{module_name}/commands/`, then register it in `cli.py`.

## Development

```bash
uv run pytest                 # test, with coverage gate
uv run ruff check .           # lint
uv run ruff format .          # format
uv run ty check               # type check
uv build                      # wheel + sdist
```
