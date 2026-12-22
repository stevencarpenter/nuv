import pytest

from {module_name}.cli import main


def test_greet(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["greet", "nuv"]) == 0
    assert capsys.readouterr().out == "hello, nuv\n"


def test_help_lists_subcommands(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--help"]) == 0
    assert "greet" in capsys.readouterr().out


def test_unknown_subcommand_is_a_usage_error() -> None:
    assert main(["bogus"]) == 2
