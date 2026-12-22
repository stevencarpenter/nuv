---
name: util
description: Use before writing any Python script outside an existing project, so it gets a pinned environment with uv instead of a loose .py file. Covers a one-off check, a helper you will call again, a data or schema migration, a remediation, cleanup, or backfill, an ops or reporting task, and a throwaway script that is turning into one of those.
---

# Python scripts get a pinned environment, never a loose `.py`

A loose `fix_things.py` has no pinned dependencies, no Python version, and no obvious way to run it again. uv fixes all three without a venv, pyenv, or a global pip install. Pick the smallest tier that fits, and move up when the script grows.

| Tier | Use when | How |
| --- | --- | --- |
| 1. Inline | You will run it exactly once, to inspect something | `uv run --with <pkg> python -c '...'`, no file left behind |
| 2. Script | One file, including a one-off that a subagent writes. No tests needed, read-only or low stakes | `nuv new <name>`, run with `uv run --script` |
| 3. Project | It needs tests or a second module, or it changes real systems (migration, remediation, backfill) | `nuv new --archetype util` |

Never `pip install`, never a bare `python script.py`, never a hand-made venv.

## Tier 2: PEP 723 script

One file that carries its own Python version and dependencies.

1. **Name** it in kebab-case, verb first: `check-orphans.py`, `export-report.py`.
2. **Place** it at the path the user gave. Otherwise, if it operates on the current repo, use `tools/<name>.py` at the repo root. Otherwise, write it in your scratch directory, or a new `mktemp -d` directory, and report the full path. Do not stop to ask.
3. **Create** it with nuv. It writes one executable file with the shebang and the PEP 723 header:

   ```bash
   uvx 'nuv>=0.7.0' new <name> --at tools/<name>.py   # replace tools/<name>.py with the chosen path
   uv add --script tools/<name>.py <pkg>              # only for extra dependencies; click is included
   ```

   Keep the `>=0.7.0` bound. An older nuv creates and syncs a whole project at that path, which can change a uv workspace.

   If that command fails because no such nuv version is available, create the file with uv:

   ```bash
   uv init --script tools/<name>.py --python 3.14
   uv add --script tools/<name>.py click
   ```

   Then add `#!/usr/bin/env -S uv run --script` as the first line, and run `chmod +x tools/<name>.py`.
4. **Run** it with `uv run --script tools/<name>.py`. The `--script` flag keeps a nearby `pyproject.toml` from capturing it. With the shebang in place, `chmod +x` lets the user run it directly.
5. **Hand off** with the exact invocation. For a run the user must reproduce later, `uv lock --script tools/<name>.py` writes `<name>.py.lock` beside it.

Move to tier 3 when the file needs a test, a second module, or starts changing external state. Its body becomes `run()`.

## Tier 3: `util` project

A uv project with a console script, the `uv_build` backend, ruff, ty, and pytest, all green before you write a line.

### Bootstrap

1. **Name** it in kebab-case, verb first: `backfill-orders`, `rotate-iam-keys`, `prune-stale-branches`.
2. **Place** it at the path the user gave. Otherwise, if it operates on the current repo or its infrastructure, use `tools/<name>/` at the repo root. Otherwise, ask the user where it should live.
3. **Scaffold** it, preferring `nuv` on PATH:

   ```bash
   nuv new <name> --archetype util --at <path>
   # without nuv installed, or if this nuv rejects --archetype util as too old:
   uvx nuv@latest new <name> --archetype util --at <path>
   ```

   nuv runs `uv sync` for you. On a non-zero exit it removes what it created, so fix the cause it logs (bad name, directory already exists) and rerun.
4. **Read** `<path>/AGENTS.md`. It is the project's working agreement: layout, conventions, and the rules for tools that change things.

### Build

- Put the logic in `run()` in `src/<module>/main.py`, and options on `_cli`. Add modules beside `main.py` as it grows.
- Add dependencies with `uv add <pkg>` from inside the project. Never pip.
- For anything that changes external state, thread `--dry-run` through every side effect, make reruns no-ops, and rehearse with `--dry-run` before the real run.
- Write tests for the logic in `tests/` as you go.

### Done means green

From the project directory:

```bash
uv run pytest && uv run ruff check . && uv run ruff format --check . && uv run ty check
```

Then update the README's Usage section with the real invocation.

### Hand off

Tell the user where the tool lives and how to run it:

```bash
uv run --project <path> <name> --help     # from anywhere, without installing
uv tool install --editable <path>         # or put it on PATH
```

Only install it on their PATH if they ask.
