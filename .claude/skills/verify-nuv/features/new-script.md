# Create a script

`nuv new <name>` with no other option writes `./<name>.py`, one executable uv script with a PEP 723
header, and prints the command that runs it. It runs no `uv` command and creates no directory.

## Sub-features

- `script-create` writes the file and exits `0`.
- `script-gates` gives a file whose ruff and ty checks pass.
- `script-run` runs the file through its shebang.

## How to get to it (user POV)

- Run `nuv new <name>`, or `nuv new <name> --at <path>.py`.
- Run `uvx nuv new <name>` without an install. See [Root command and wheel](./cli-and-wheel.md).

## Driving it with nuv-verify

Preconditions:

- The baseline in [README](./README.md) holds.
- The scratch directory has no `demo-tool.py` entry.

- **Create.** Run `nv nuv script-create -- new demo-tool`. Exit code `0`. Stderr ends with `WARNING nuv.commands.new: uv run --script <scratch>/demo-tool.py`.
- **Tree.** Run `nv tree script-tree`. It has `./demo-tool.py` and no `./demo-tool` directory.
- **Run.** Run `nv in script-run -- ./demo-tool.py --help`. Exit code `0` and stdout shows `Usage: demo-tool.py [OPTIONS]`.
- **Lint.** Run `nv in script-ruff -- uvx ruff check demo-tool.py` and `nv in script-format -- uvx ruff format --check demo-tool.py`. Both exit `0`.
- **Types.** Run `nv in script-ty -- sh -c 'uv sync --script demo-tool.py && uvx ty check --python "$(uv python find --script demo-tool.py)" demo-tool.py'`. Exit code `0`.
- **Editable refused.** Run `nv nuv script-editable --expect 1 -- new ed-script --install editable`. No `ed-script.py` exists afterward.
- **Proof.** Report the evidence files from `.artifacts/verify-nuv/<run-id>/`.

## Gotchas

- The header gives lower bounds. A new tool or click release can change a gate result.
- `--at` names the file, not a directory. An existing path is refused.
