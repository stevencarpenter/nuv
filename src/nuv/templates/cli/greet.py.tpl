"""The `greet` subcommand. Replace it with your first real command."""

import click


@click.command()
@click.argument("who", default="world")
def greet(who: str) -> None:
    """Greet WHO."""
    click.echo(f"hello, {{who}}")
