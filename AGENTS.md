# nuv

nuv is a CLI that scaffolds uv Python projects. `nuv new <name>` renders one archetype (`script`, `spark`, `fastapi`, `polars`, `ds`, or `util`) from templates, runs `uv sync` in the new project, and logs or runs `uv tool install`. Most of the code is a generator, so a change is done only when nuv's own gates pass and the projects that nuv generates pass their gates too. `README.md` describes each archetype and the Claude Code plugin. `docs/architecture.md`, `docs/stack.md`, and `docs/workflow.md` explain the design and the change workflow.

`CLAUDE.md` is a symlink to this file. Edit `AGENTS.md` only. `just check` fails when the symlink is missing or wrong.

## Commands

These are the CI gates. They report problems and do not rewrite source files. Together they take under 10 seconds.

    uv sync --frozen
    uv run --frozen ruff check src/ tests/
    uv run --frozen ruff format --check src/ tests/
    uv run --frozen ty check src/
    uv run --frozen pytest          # fails under 92% coverage of statements and branches

The justfile has shortcuts:

    just check     # just lint, then pytest and the CLAUDE.md symlink check
    just lint      # ruff check --fix and ruff format on the whole repo. It rewrites files.
    just build     # uv build
    just run ...   # uv run nuv ...

`just check` does not run ty, and its lint step fixes files instead of failing. A pass is not proof that the CI gates pass. `just lint` also reformats Python code blocks in Markdown files, for example in `docs/superpowers/plans/`. Revert those changes.

To test a generated project, run:

    uv run --frozen nuv new smoke --at /tmp/smoke --archetype <archetype>
    cd /tmp/smoke && uv sync --frozen && uv run --frozen pytest && uv run --frozen ruff check . && uv run --frozen ruff format --check . && uv run --frozen ty check

The smoke-test steps in `.github/workflows/ci.yml` give the exact commands that CI runs for each archetype. These commands need network access to PyPI. With a warm uv cache, one archetype takes a few seconds. The `spark` archetype also needs Java.

## Layout

- `src/nuv/cli.py`: the click group and the `new` command. It parses options and calls `run_new()`.
- `src/nuv/commands/new.py`: all logic. It holds `ARCHETYPES`, `DEFAULT_PYTHON_VERSIONS`, `run_new()`, `scaffold_files()`, one `_scaffold_<archetype>()` function for each archetype except `script`, and `render_template()`. `scaffold_files()` writes the `script` files itself.
- `src/nuv/templates/<archetype>/*.tpl`: the files that nuv renders into a generated project. `render_template()` uses `templates/shared/` when the archetype has no file of that name.
- `tests/test_new.py`: the unit tests. They patch `subprocess.run`, so they do not prove that a generated project syncs or passes its gates.
- `.claude/skills/verify-nuv/`: drives the real `nuv new` CLI and runs the generated project's gates. `.claude/skills/verify-run-new-safety/`: calls `run_new()` with `uv` mocked and checks that no run deletes or changes a path that existed before it. Use them after a change to `src/nuv/` or to packaging. Each `SKILL.md` gives its commands.
- `plugins/nuv/skills/util/SKILL.md` and `.claude-plugin/marketplace.json`: the Claude Code plugin that this repo publishes. Update the skill when the `util` layout, commands, or flags change. Run `claude plugin validate .` after you edit a manifest.
- `src/nuv/templates/util/agents.md.tpl` and `claude.md.tpl` are templates for generated `util` projects. They are not instructions for this repo.

## Rules

- `src/nuv/` must run on Python 3.11. CI tests 3.11 and 3.14. `.python-version` pins 3.14 for local work only. Template content targets the archetype's version in `DEFAULT_PYTHON_VERSIONS`, not 3.11.
- Templates render with `str.format()`. Double every literal brace as `{{` and `}}`. The only placeholders are `{name}`, `{module_name}`, `{python_version}`, `{python_version_nodot}`, `{uv_docker_image}`, and `{python_docker_image}`. Ruff and ty do not check `.tpl` files. Scaffold the archetype and run its gates to check the rendered output.
- Do not add a `.ipynb.tpl` file. `generate_jupyter_notebook()` and `generate_ds_notebook()` build the notebooks in code.
- After a packaging change, scaffold from the built wheel: `uv build && uvx --from dist/*.whl nuv new wheelcheck --at /tmp/wheelcheck`. `nuv --help` reads no template, so it proves nothing about templates.
- `run_new()` catches `ValueError`, `RuntimeError`, and `OSError`. It then removes the target directory if this run created it and `--keep-on-failure` is off. Any other exception, for example a `KeyError` from an unknown template placeholder, leaves a partial project on disk.
- To add an archetype, change all of these: a `templates/<archetype>/` directory, `ARCHETYPES` and `DEFAULT_PYTHON_VERSIONS` in `commands/new.py`, a `_scaffold_<archetype>()` function with its own `case` arm in `scaffold_files()`, the `--python-version` help text in `cli.py`, `tests/test_new.py`, a smoke-test step in `.github/workflows/ci.yml`, and a section in `README.md`. Without its own arm, the `case _:` arm sends the archetype to `_scaffold_fastapi()`.
- The `fastapi` Dockerfile uses digest-pinned images. A new Python version needs entries in both `UV_DOCKER_IMAGES` and `PYTHON_DOCKER_IMAGES`. Without them, the Dockerfile gets an unpinned tag.
- nuv's only runtime dependency is `click`. An archetype's dependencies go in its `pyproject.toml.tpl`. Do not add an archetype's stack to nuv's `dev` group. `tests/test_new.py` stubs PySpark with `_install_pyspark_stubs()`.
- Templates ship no lockfile. The `uv sync` in `nuv new` resolves current releases and writes `uv.lock`. When CI fails for an archetype that your change did not touch, check that `uv.lock` for a new upstream release first.
- `.gitignore` ignores `.claude`. Add a new file under `.claude/skills/` with `git add -f`.
- To release, bump `[project].version` in `pyproject.toml` and push the tag `vX.Y.Z`. `.github/workflows/publish-pypi.yml` checks that the tag matches, publishes to PyPI, and creates the GitHub release. Only the maintainer pushes a release tag. Do not push one.

## Code style

- Do not use `print()` for output. A module that logs uses `log = logging.getLogger(__name__)`. `cli()` calls `_logging.configure()` once. Generated projects copy the same `_logging.py` pattern.
- Annotate public functions in full. Use `X | None` unions.
- Ruff line length is 180 on purpose. Do not wrap code to a narrower width.
