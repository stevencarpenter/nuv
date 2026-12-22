import logging

import click
import pytest

from {module_name}.main import _cli, main


def test_main_returns_zero() -> None:
    assert main([]) == 0


def test_main_dry_run_is_logged(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO):
        assert main(["--dry-run"]) == 0
    assert "dry run" in caplog.text


def test_main_rejects_unknown_option() -> None:
    assert main(["--bogus"]) == 2


def test_abort_exits_without_a_traceback(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    def abort(**_: object) -> None:
        raise click.exceptions.Abort

    monkeypatch.setattr(_cli, "main", abort)

    assert main([]) == 1
    assert "Aborted!" in capsys.readouterr().err
