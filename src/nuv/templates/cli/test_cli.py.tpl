import shutil
import subprocess
import sys
from pathlib import Path

import click
import pytest

from {module_name}.cli import cli, main


def test_greet(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["greet", "nuv"]) == 0
    assert capsys.readouterr().out == "hello, nuv\n"


def test_help_lists_subcommands(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--help"]) == 0
    assert "greet" in capsys.readouterr().out


def test_unknown_subcommand_is_a_usage_error() -> None:
    assert main(["bogus"]) == 2


def test_abort_exits_without_a_traceback(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    def abort(**_: object) -> None:
        raise click.exceptions.Abort

    monkeypatch.setattr(cli, "main", abort)

    assert main([]) == 1
    assert "Aborted!" in capsys.readouterr().err


def test_installed_command_runs() -> None:
    command = shutil.which("{name}", path=str(Path(sys.executable).parent))
    assert command is not None

    result = subprocess.run([command, "greet", "nuv"], capture_output=True, text=True, timeout=30, check=True)

    assert result.stdout == "hello, nuv\n"
