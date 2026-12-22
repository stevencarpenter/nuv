# {name}

An MCP server over stdio. Scaffolded by [nuv](https://github.com/stevencarpenter/nuv) (`mcp` archetype).

## Usage

Register it with Claude Code, from this directory:

```bash
claude mcp add {name} -- uv run --directory "$PWD" {name}
```

That registers the server for this directory only. Add `--scope user` to use it from other projects.

Add a tool: write a typed function in `src/{module_name}/server.py` and decorate it with `@mcp.tool()`. The docstring is the tool description.

## Development

```bash
uv run pytest                 # test, with coverage gate
uv run ruff check .           # lint
uv run ruff format .          # format
uv run ty check               # type check
uv build                      # wheel + sdist
```
