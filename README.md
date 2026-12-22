# nuv

[![PyPI version](https://img.shields.io/pypi/v/nuv?logo=pypi&logoColor=white)](https://pypi.org/project/nuv/)
[![Python versions](https://img.shields.io/pypi/pyversions/nuv?logo=python&logoColor=white)](https://pypi.org/project/nuv/)
[![License](https://img.shields.io/pypi/l/nuv)](https://github.com/stevencarpenter/nuv/blob/main/LICENSE)
[![PyPI monthly downloads](https://img.shields.io/pypi/dm/nuv?logo=pypi&logoColor=white)](https://pypi.org/project/nuv/)
[![Downloads](https://static.pepy.tech/badge/nuv)](https://pepy.tech/project/nuv)
[![Wheel](https://img.shields.io/pypi/wheel/nuv)](https://pypi.org/project/nuv/#files)
[![CI](https://img.shields.io/github/actions/workflow/status/stevencarpenter/nuv/ci.yml?branch=main&label=CI)](https://github.com/stevencarpenter/nuv/actions/workflows/ci.yml)
[![Publish to PyPI](https://img.shields.io/github/actions/workflow/status/stevencarpenter/nuv/publish-pypi.yml?label=publish)](https://github.com/stevencarpenter/nuv/actions/workflows/publish-pypi.yml)
[![Lint: Ruff](https://img.shields.io/badge/lint-ruff-46A2F1?logo=ruff&logoColor=white)](https://docs.astral.sh/ruff/)
[![Types: ty](https://img.shields.io/badge/types-ty-0F766E)](https://github.com/astral-sh/ty)

Scaffold opinionated [uv](https://docs.astral.sh/uv/) Python projects — tests passing, linting green, out of the box.

```
nuv new my-tool
```

That's it. You get `./my-tool.py`, a uv script with click and logging. Other archetypes create full projects with tests, ruff, and ty.

## Install

```bash
uv tool install nuv
```

## Run without installing

```bash
uvx nuv new my-tool
```

## Usage

```
nuv new <name>                              # writes ./<name>.py, a single-file uv script
nuv new <name> --at <path>                  # explicit file path (projects: directory)
nuv new <name> --archetype spark            # PySpark 4 project with notebooks
nuv new <name> --archetype fastapi          # FastAPI + Granian + Docker
nuv new <name> --archetype polars           # Polars + DuckDB + Delta Lake for local data work
nuv new <name> --archetype ds               # Data science: thin core + commented DS/ML/LLM catalog
nuv new <name> --archetype util             # Lean reusable utility (uv_build, agent-ready) for scripts, migrations, remediations
nuv new <name> --archetype cli              # packaged CLI with click subcommands
nuv new <name> --archetype mcp              # MCP server over stdio
nuv new <name> --archetype lib              # typed library with a PyPI publish workflow
nuv new <name> --archetype fastapi --db     # FastAPI + SQLAlchemy + Alembic
nuv new <name> --python-version 3.13        # override default Python version
nuv new <name> --install none               # print no follow-up command (projects: skip tool install)
nuv new <name> --install command-only       # log the run or install command (default)
nuv new <name> --keep-on-failure            # keep generated files if sync/install fails
```

## Archetypes

For every archetype except `script`, a name that hides or is hidden by a Python module, such as `calendar` or `tests`, is refused.

### script (default)

One executable Python file that carries its Python version and dependencies in a [PEP 723](https://peps.python.org/pep-0723/) header. It runs through uv, not the system Python. There is no project directory, lockfile, or test suite.

```bash
nuv new check-orphans                              # writes ./check-orphans.py
nuv new check-orphans --at tools/check-orphans.py  # explicit file path
./check-orphans.py --help
uv run --script check-orphans.py                   # same, without the executable bit
uv add --script check-orphans.py httpx             # add a dependency to the header
```

`--at` must end in `.py`. A name that hides a Python module, such as `logging`, is refused.

`--install editable` is rejected, because a script has no project to install. Use `util` when the code needs tests or a second module.

Default Python version: 3.14.

### util

The leanest archetype: a reusable utility for the scripts you (or your agents) end up running more than once, such as helpers, migrations, remediations, and backfills. It's built on the [`uv_build`](https://docs.astral.sh/uv/concepts/build-backend/) backend, with click as the only runtime dependency, and ships instructions for coding agents.

```bash
nuv new fix-thing --archetype util
```

```
fix-thing/
├── AGENTS.md                # working agreement for coding agents
├── CLAUDE.md                # @AGENTS.md, so Claude Code loads it even when nested in a repo
├── pyproject.toml           # uv_build, click, pytest + ruff + ty
├── README.md
├── src/fix_thing/
│   ├── __init__.py
│   ├── _logging.py
│   └── main.py              # run() holds the logic; click wrapper with --dry-run
└── tests/
    ├── __init__.py
    └── test_main.py
```

Default Python version: 3.14.

```bash
uv run fix-thing --help       # console script, no root main.py
uv run fix-thing --dry-run    # rehearse without side effects
uv run pytest                 # passing
uv run ruff check .           # clean
uv run ty check               # clean
uv build                      # wheel + sdist via uv_build
```

**Compared with `script`:** `util` is a project, not one file.
- **Build backend:** `uv_build`, with a src-only layout.
- **Tests:** they ship and pass. There is no coverage gate.
- **`run()` / CLI split:** the logic lives in `run()`, separate from the click wrapper, so the tool is as easy to import as it is to run.
- **Exit codes:** `run()` returns the exit code, so a check can return non-zero for "drift found", and `click.ClickException` exits 1 cleanly.
- **Agent instructions:** `AGENTS.md` carries the gates and conventions, including the dry-run and idempotency rules for tools that change things.

**Use this when** a script is going to outlive the conversation that wrote it. Pair it with the [Claude Code plugin](#claude-code-plugin) so agents reach for it on their own.

### spark

A PySpark 4 project with src-layout, chispa testing, and dual notebooks (Jupyter + marimo).

```bash
nuv new my-spark-app --archetype spark
```

```
my-spark-app/
├── main.py
├── pyproject.toml
├── README.md
├── src/my_spark_app/
│   ├── __init__.py
│   ├── _logging.py
│   ├── config.py
│   ├── session.py
│   └── jobs/
│       ├── __init__.py
│       └── example.py
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   └── test_example.py
└── notebooks/
    ├── explore.ipynb
    └── explore_marimo.py
```

Default Python version: 3.13 (PySpark 4 compatibility).

```bash
uv run pytest          # 8 tests, passing
uv run ruff check .    # clean
uv run ty check        # clean
```

Notebooks are an optional dependency group:

```bash
uv sync --group notebooks
uv run jupyter lab notebooks/
uv run marimo run notebooks/explore_marimo.py
```

### fastapi

A production-ready FastAPI project with Granian ASGI server, Pydantic settings, and a multi-stage Dockerfile.

```bash
nuv new my-api --archetype fastapi
```

```
my-api/
├── main.py                         # Granian server entry point
├── pyproject.toml
├── README.md
├── Dockerfile                      # multi-stage build
├── .dockerignore
├── src/my_api/
│   ├── __init__.py
│   ├── app.py                      # FastAPI factory with lifespan
│   ├── config.py                   # Pydantic settings from env vars
│   ├── _logging.py
│   ├── dependencies.py             # shared FastAPI deps
│   └── routes/
│       ├── __init__.py
│       └── health.py               # /healthz endpoint
└── tests/
    ├── __init__.py
    ├── conftest.py                  # async httpx client fixture
    └── test_health.py
```

Default Python version: 3.14.

`--db` adds async SQLAlchemy, Alembic with a first migration, an example `/items` route, and a test that fails when the models and migrations differ. SQLite is the local default. Set `DATABASE_URL` for Postgres.

```bash
uv run pytest          # passing
uv run ruff check .    # clean
uv run ty check        # clean
```

Run locally:

```bash
uv run python main.py
uv run python main.py --host 0.0.0.0 --port 8000
```

Docker:

```bash
docker build -t my-api .
docker run -p 8000:8000 my-api
```

With `--db`, the container user cannot write a SQLite file, so set `DATABASE_URL`:

```bash
docker run --rm -e DATABASE_URL=postgresql+asyncpg://... my-api alembic upgrade head
docker run -p 8000:8000 -e DATABASE_URL=postgresql+asyncpg://... my-api
```

### polars

A single-node data project with Polars, DuckDB, and Delta Lake. For local analysis, ETL, and feature engineering when Spark is overkill.

```bash
nuv new my-pipeline --archetype polars
```

```
my-pipeline/
├── main.py                          # Click CLI entry point
├── pyproject.toml
├── README.md
├── data/
│   ├── raw/                         # input datasets (gitignored)
│   └── features/                    # derived datasets (gitignored)
├── src/my_pipeline/
│   ├── __init__.py
│   ├── _logging.py
│   ├── _io.py                       # read/write CSV, Parquet, JSON, Delta + show/glimpse helpers
│   ├── _db.py                       # DuckDB SQL → Polars DataFrame
│   ├── config.py                    # Pydantic settings
│   └── main.py
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   └── test_io.py                   # roundtrip tests for every supported format
└── notebooks/
    └── explore.py                   # marimo
```

Default Python version: 3.13.

```bash
uv run pytest          # passing, ≥90% branch coverage enforced
uv run ruff check .    # clean
uv run ty check        # clean
```

Run locally:

```bash
uv run python main.py --help
uv run python main.py --log-level INFO
```

Notebooks are an optional dependency group:

```bash
uv sync --group notebooks
uv run marimo edit notebooks/explore.py
```

**Use this when:**
- You want fast single-node dataframes without the JVM (Polars instead of PySpark).
- You want to mix Polars expressions with SQL on the same data — `_db.sql("...")` returns a Polars DataFrame via DuckDB.
- You're reading or writing Parquet, CSV, JSON, or Delta Lake tables.
- You want a marimo notebook for exploration with the I/O helpers pre-wired.

**Pick `spark` instead when** the dataset doesn't fit on one machine, or you need a long-running cluster.

### ds

A batteries-included data science project. **Manifesto: all of what you need or want, but off by default.**

```bash
nuv new my-ds-project --archetype ds
```

`pyproject.toml` ships a deliberately thin active core — numpy, pandas, Arrow, a Click CLI, and typed config — alongside a large, curated, **commented-out** catalog of the rest of the modern stack: classical ML (scikit-learn, scipy, statsmodels, XGBoost/LightGBM/CatBoost), deep learning & neural nets (PyTorch, TensorFlow, Keras, JAX/Flax/Optax), LLMs & NLP (transformers, datasets, accelerate, peft, vLLM, OpenAI/Anthropic clients, LangChain, LlamaIndex, spaCy), vector stores, viz, and experiment tracking (MLflow, Weights & Biases, DVC, Hydra, Ray). Uncomment a line, run `uv sync`, and uv resolves it against everything already locked.

```
my-ds-project/
├── main.py                          # Click CLI entry point
├── pyproject.toml                   # thin core + commented catalog
├── src/my_ds_project/
│   ├── __init__.py
│   ├── _logging.py
│   ├── config.py                    # Pydantic settings (paths, seed, ...)
│   ├── data.py                      # CSV/Parquet/JSON I/O + quick-look helpers
│   └── main.py
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   └── test_data.py
├── notebooks/
│   ├── explore.ipynb                # Jupyter / IPython
│   └── explore_marimo.py            # marimo
├── data/
│   ├── raw/                         # inputs (gitignored)
│   └── processed/                   # derived data (gitignored)
└── models/                          # trained artifacts (gitignored)
```

Default Python version: 3.13 (broadest compatibility across the DS/ML ecosystem).

```bash
uv run pytest          # passing, 100% coverage
uv run ruff check .    # clean
uv run ty check        # clean
```

Notebooks ship in two flavors and are an optional dependency group (Jupyter/IPython **and** marimo):

```bash
uv sync --group notebooks
uv run jupyter lab notebooks/                  # Jupyter / IPython
uv run marimo edit notebooks/explore_marimo.py # marimo
```

The generated `.gitignore` is comprehensive for AI/ML work: datasets, model weights and checkpoints (`*.safetensors`, `*.ckpt`, `*.gguf`, ...), experiment-tracking dirs (`mlruns/`, `wandb/`, `lightning_logs/`), notebook and library caches, and `.env` secrets.

### cli

A packaged command line tool with click subcommands, a `src/` layout, and a coverage gate.

```bash
nuv new my-cli --archetype cli
cd my-cli && uv run my-cli greet you
```

Add one module for each subcommand in `src/my_cli/commands/`, then register it in `cli.py`. Default Python version: 3.14.

### mcp

An MCP server over stdio, built on the official `mcp` SDK, with one typed tool and tests that use the SDK client.

```bash
nuv new my-server --archetype mcp
cd my-server && claude mcp add my-server -- uv run --directory "$PWD" my-server
```

Default Python version: 3.14.

### lib

A typed library with `py.typed`, a public API in `__init__.py`, and a GitHub workflow that publishes to PyPI on a `v*` tag. It has no command, so `--install editable` is rejected and nuv prints the `uv add --editable` command.

```bash
nuv new my-lib --archetype lib
```

Default Python version: 3.12, which is also the minimum that the library declares.

## Claude Code plugin

This repo is also a Claude Code plugin marketplace. The `nuv` plugin adds one skill, `/nuv:util`. Claude invokes it on its own when it's about to write Python outside an existing project. The skill routes the script to the smallest tier that gives it a pinned environment: an inline `uv run --with` for a one-off, a single file with a PEP 723 header run by `uv run --script`, or a `util` project from `nuv new --archetype util` when it needs tests or changes real systems. No loose `.py` file is left behind.

```bash
claude plugin marketplace add stevencarpenter/nuv
claude plugin install nuv@nuv
```

To pick up skill changes later, run `claude plugin update nuv@nuv`, or turn on auto-update for the `nuv` marketplace under `/plugin` → **Marketplaces**. To skip the plugin, copy `plugins/nuv/skills/util/` to `~/.claude/skills/nuv-util/` instead.

The same skill works in Codex. Copy it (Codex skips symlinks), then restart Codex:

```bash
cp -r plugins/nuv/skills/util ~/.codex/skills/util
```

The skill tells Claude to:
- Name the tool verb-first in kebab-case.
- Put it where you said, or under `tools/` when it operates on the current repo, or ask you where it belongs.
- For a single file, run `nuv new <name> --at <path>.py`, add dependencies with `uv add --script`, and run it with `uv run --script`.
- For a project, run `nuv new` (falling back to `uvx nuv@latest`), then follow the generated `AGENTS.md`.
- Finish only when pytest, ruff, and ty are green.

## Quality out of the box

Every generated project (all archetypes except `script`) ships with these tools configured and green:

| Tool | Config |
|---|---|
| pytest | branch coverage enforced (`util`: tests only, no coverage gate) |
| ruff | lint + format |
| ty | type checking |

By default, `nuv new` logs the next command and does not run it. For a script it is `uv run --script <path>`. For `lib` it is `uv add --editable <project-path>`. For any other project it installs the tool:

```bash
uv tool install --editable <project-path>
```

## Why

`uv init` produces a stub. The gap between that and "actually writing code" is annoying when you create projects frequently. `nuv` closes it.

## Publishing to PyPI

This project uses trusted publishing from GitHub Actions.

1. Bump `[project].version` in `pyproject.toml`.
2. Push a matching tag: `vX.Y.Z`.
3. GitHub Actions builds and publishes to PyPI, then creates the GitHub release page for the tag.

After release:

```bash
uv tool install nuv
```
