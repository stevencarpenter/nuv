from collections.abc import Sequence

import click

from nuv._logging import configure
from nuv.commands.new import ARCHETYPES, INSTALL_MODES, validate_python_version

LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")


def _validate_python_version(ctx: click.Context, param: click.Parameter, value: str | None) -> str | None:
    if value is None:
        return None
    try:
        return validate_python_version(value)
    except ValueError as exc:
        raise click.BadParameter(str(exc), ctx=ctx, param=param) from exc


@click.group(
    name="nuv",
    help="Scaffold opinionated uv Python projects.",
    invoke_without_command=True,
    context_settings={"help_option_names": ["-h", "--help"]},
)
@click.option(
    "--log-level",
    default="WARNING",
    show_default=True,
    type=click.Choice(LOG_LEVELS),
    help="Logging level.",
)
@click.pass_context
def cli(ctx: click.Context, log_level: str) -> None:
    configure(log_level)
    if ctx.invoked_subcommand is None:
        click.echo(ctx.get_help())
        ctx.exit(1)


@cli.command(name="new", help="Create a new script or project.")
@click.argument("name")
@click.option("--at", "at", metavar="PATH", default=None, help="Target path. script: a .py file (default: ./<name>.py). Others: a directory (default: ./<name>).")
@click.option(
    "--archetype",
    default="script",
    show_default=True,
    type=click.Choice(ARCHETYPES),
    help="Script or project archetype.",
)
@click.option(
    "--python-version",
    "python_version",
    default=None,
    metavar="VERSION",
    callback=_validate_python_version,
    help="Python version (default depends on archetype — script=3.14, spark=3.13, fastapi=3.14, polars=3.13, ds=3.13, util=3.14, cli=3.14, mcp=3.14, lib=3.12). MAJOR.MINOR.",
)
@click.option(
    "--install",
    "install_mode",
    default="command-only",
    show_default=True,
    type=click.Choice(INSTALL_MODES),
    help=(
        "Install behavior. script and lib have no tool to install and reject editable. "
        "editable: run `uv tool install --editable`; "
        "none: skip tool installation; "
        "command-only: log the next command (install, or run for script) without running it."
    ),
)
@click.option("--db", "db", is_flag=True, default=False, help="fastapi only: add SQLAlchemy, Alembic, and an example model and route.")
@click.option(
    "--keep-on-failure",
    "keep_on_failure",
    is_flag=True,
    default=False,
    help="Keep partially generated files if setup steps fail.",
)
@click.pass_context
def new_cmd(
    ctx: click.Context,
    name: str,
    at: str | None,
    archetype: str,
    python_version: str | None,
    install_mode: str,
    keep_on_failure: bool,
    db: bool,
) -> None:
    from nuv.commands.new import run_new

    try:
        exit_code = run_new(
            name,
            at=at,
            archetype=archetype,
            python_version=python_version,
            install_mode=install_mode,
            keep_on_failure=keep_on_failure,
            db=db,
        )
    except Exception as exc:
        click.echo("ERROR unexpected failure", err=True)
        raise SystemExit(1) from exc
    ctx.exit(exit_code)


def main(argv: Sequence[str] | None = None) -> int:
    try:
        result = cli.main(
            args=list(argv) if argv is not None else None,
            standalone_mode=False,
        )
    except click.exceptions.UsageError as exc:
        exc.show()
        raise SystemExit(exc.exit_code) from exc
    except click.exceptions.Abort:  # Ctrl-C while the command runs
        click.echo("Aborted!", err=True)
        return 1
    return result if isinstance(result, int) else 0
