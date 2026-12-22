#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">={python_version}"
# dependencies = [
#     "click>=8.5.1",
# ]
# ///
"""{name}."""

import logging

import click

log = logging.getLogger("{name}")


@click.command(context_settings={{"help_option_names": ["-h", "--help"]}})
@click.option(
    "--log-level",
    default="WARNING",
    show_default=True,
    type=click.Choice(("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")),
    help="Logging level.",
)
def cli(log_level: str) -> None:
    logging.basicConfig(level=log_level, format="%(levelname)s %(name)s: %(message)s")
    main()


def main() -> None:
    log.info("Running {name}")  # replace with the script's work


if __name__ == "__main__":
    cli()
