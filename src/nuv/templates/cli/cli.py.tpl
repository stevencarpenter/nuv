"""{name}: command line interface."""

import logging
from collections.abc import Sequence

import click

from {module_name}._logging import configure
from {module_name}.commands.greet import greet

log = logging.getLogger(__name__)


@click.group(help=__doc__, context_settings={{"help_option_names": ["-h", "--help"]}})
@click.option(
    "--log-level",
    default="WARNING",
    show_default=True,
    type=click.Choice(("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")),
    help="Logging level.",
)
def cli(log_level: str) -> None:
    configure(log_level)
    log.debug("Starting {name}")


cli.add_command(greet)


def main(argv: Sequence[str] | None = None) -> int:
    try:
        result = cli.main(args=list(argv) if argv is not None else None, prog_name="{name}", standalone_mode=False)
    except click.exceptions.ClickException as exc:
        exc.show()
        return exc.exit_code
    except click.exceptions.Abort:  # Ctrl-C, end of input, or a declined confirmation
        click.echo("Aborted!", err=True)
        return 1
    return result if isinstance(result, int) else 0
