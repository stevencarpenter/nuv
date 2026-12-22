import importlib.util
import os
import re
import sys
import tomllib
import types
from pathlib import Path
from unittest.mock import MagicMock, patch

import click
import pytest

from nuv.cli import main as cli_main
from nuv.commands.new import (
    DEFAULT_PYTHON_VERSION,
    DEFAULT_PYTHON_VERSIONS,
    build_tool_install_command,
    generate_ds_notebook,
    generate_jupyter_notebook,
    render_template,
    resolve_target,
    run_new,
    run_tool_install,
    run_uv_sync,
    scaffold_files,
    validate_install_mode,
    validate_name,
    validate_python_version,
)


def _load_generated_module(path: Path):
    spec = importlib.util.spec_from_file_location(f"generated_{path.parent.name}_{path.stem}", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _install_pyspark_stubs(monkeypatch: pytest.MonkeyPatch) -> None:
    pyspark = types.ModuleType("pyspark")
    sql = types.ModuleType("pyspark.sql")
    sql.__dict__["DataFrame"] = type("DataFrame", (), {})
    sql.__dict__["SparkSession"] = type("SparkSession", (), {})
    monkeypatch.setitem(sys.modules, "pyspark", pyspark)
    monkeypatch.setitem(sys.modules, "pyspark.sql", sql)


def _assert_secret_ignores(content: str) -> None:
    expected_entries = [
        ".env",
        ".env.*",
        "!.env.example",
        "*.pem",
        "*.key",
        "secrets.toml",
        ".secrets/",
    ]
    for entry in expected_entries:
        assert entry in content


def test_no_command_returns_1() -> None:
    assert cli_main([]) == 1


# ---------------------------------------------------------------------------
# validate_name
# ---------------------------------------------------------------------------


def test_validate_name_simple() -> None:
    assert validate_name("my-project") == "my-project"


def test_validate_name_underscores() -> None:
    assert validate_name("my_project") == "my_project"


def test_validate_name_empty() -> None:
    with pytest.raises(ValueError, match="empty"):
        validate_name("")


def test_validate_name_spaces() -> None:
    with pytest.raises(ValueError, match="spaces"):
        validate_name("my project")


def test_validate_name_leading_hyphen() -> None:
    with pytest.raises(ValueError, match="leading hyphen"):
        validate_name("-bad")


def test_validate_name_invalid_chars() -> None:
    with pytest.raises(ValueError, match="invalid"):
        validate_name("bad/name")


@pytest.mark.parametrize("name", ["123app", "123-app", "class", "match", "_bad", "bad_", "bad-"])
def test_validate_name_rejects_names_that_break_packaging_or_imports(name: str) -> None:
    with pytest.raises(ValueError):
        validate_name(name)


# ---------------------------------------------------------------------------
# validate_python_version
# ---------------------------------------------------------------------------


def test_validate_python_version_valid() -> None:
    assert validate_python_version("3.14") == "3.14"


def test_validate_python_version_invalid_patch() -> None:
    with pytest.raises(ValueError, match="MAJOR.MINOR"):
        validate_python_version("3.14.1")


def test_validate_python_version_invalid_bare() -> None:
    with pytest.raises(ValueError, match="MAJOR.MINOR"):
        validate_python_version("3")


# ---------------------------------------------------------------------------
# install mode
# ---------------------------------------------------------------------------


def test_validate_install_mode_valid() -> None:
    assert validate_install_mode("editable") == "editable"


def test_validate_install_mode_invalid() -> None:
    with pytest.raises(ValueError, match="Install mode"):
        validate_install_mode("bad")


def test_build_tool_install_command(tmp_path: Path) -> None:
    target = tmp_path / "my-project"
    assert build_tool_install_command(target) == ["uv", "tool", "install", "--editable", str(target)]


def test_run_tool_install_none(tmp_path: Path) -> None:
    run_tool_install(tmp_path, mode="none")


def test_run_tool_install_command_only(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level("INFO", logger="nuv.commands.new"):
        run_tool_install(tmp_path, mode="command-only")
    assert "uv tool install --editable" in caplog.text


def test_run_tool_install_editable_calls_uv(tmp_path: Path) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run") as mock_run,
    ):
        mock_run.return_value = MagicMock(returncode=0)
        run_tool_install(tmp_path, mode="editable")
    mock_run.assert_called_once_with(
        ["uv", "tool", "install", "--editable", str(tmp_path)],
        cwd=tmp_path,
        check=False,
    )


def test_run_tool_install_editable_logs_success(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run") as mock_run,
        caplog.at_level("INFO", logger="nuv.commands.new"),
    ):
        mock_run.return_value = MagicMock(returncode=0)
        run_tool_install(tmp_path, mode="editable")
    assert "installed tool in editable mode at" in caplog.text


def test_run_tool_install_editable_uv_not_found(tmp_path: Path) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value=None),
        pytest.raises(RuntimeError, match="uv not found"),
    ):
        run_tool_install(tmp_path, mode="editable")


def test_run_tool_install_editable_nonzero_exit(tmp_path: Path) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run") as mock_run,
        pytest.raises(RuntimeError, match="uv tool install failed"),
    ):
        mock_run.return_value = MagicMock(returncode=1)
        run_tool_install(tmp_path, mode="editable")


# ---------------------------------------------------------------------------
# resolve_target
# ---------------------------------------------------------------------------


def test_resolve_target_default(tmp_path: Path) -> None:
    target = resolve_target("my-project", at=None, cwd=tmp_path, archetype="util")
    assert target == tmp_path / "my-project"


def test_resolve_target_explicit(tmp_path: Path) -> None:
    explicit = tmp_path / "elsewhere"
    target = resolve_target("my-project", at=str(explicit), cwd=tmp_path)
    assert target == explicit


def test_resolve_target_already_exists(tmp_path: Path) -> None:
    existing = tmp_path / "my-project"
    existing.mkdir()
    with pytest.raises(ValueError, match="already exists"):
        resolve_target("my-project", at=None, cwd=tmp_path, archetype="util")


def test_run_new_returns_1_for_parent_path_that_is_file(tmp_path: Path) -> None:
    parent_file = tmp_path / "parent-file"
    parent_file.write_text("not a directory")

    result = run_new("my-project", at=str(parent_file / "child"), cwd=tmp_path)

    assert result == 1


# ---------------------------------------------------------------------------
# render_template
# ---------------------------------------------------------------------------


def test_render_template_substitutes_name() -> None:
    result = render_template("readme.md.tpl", archetype="fastapi", name="hello-world", module_name="hello_world")
    assert "hello-world" in result


def test_render_template_pyproject_uses_name() -> None:
    result = render_template("pyproject.toml.tpl", archetype="fastapi", name="hello-world", module_name="hello_world")
    assert "hello-world" in result


def test_render_template_unknown_raises() -> None:
    with pytest.raises(FileNotFoundError):
        render_template("nonexistent.tpl", name="x", module_name="x")


def test_render_template_rejects_path_traversal() -> None:
    with pytest.raises(ValueError, match="Template path"):
        render_template("../commands/new.py", name="x", module_name="x")


# ---------------------------------------------------------------------------
# generate_jupyter_notebook
# ---------------------------------------------------------------------------


def test_generate_jupyter_notebook_valid_json() -> None:
    import json

    result = generate_jupyter_notebook("my-spark-app")
    notebook = json.loads(result)
    assert notebook["nbformat"] == 4
    assert len(notebook["cells"]) == 8
    assert notebook["cells"][0]["cell_type"] == "markdown"
    assert "my-spark-app" in notebook["cells"][0]["source"][0]


def test_generate_jupyter_notebook_contains_spark_session() -> None:
    result = generate_jupyter_notebook("my-spark-app")
    assert "SparkSession" in result
    assert "my-spark-app" in result


def test_generate_jupyter_notebook_python_version_default() -> None:
    import json

    result = generate_jupyter_notebook("my-spark-app")
    notebook = json.loads(result)
    assert notebook["metadata"]["language_info"]["version"] == f"{DEFAULT_PYTHON_VERSION}.0"


def test_generate_jupyter_notebook_python_version_custom() -> None:
    import json

    result = generate_jupyter_notebook("my-spark-app", python_version="3.13")
    notebook = json.loads(result)
    assert notebook["metadata"]["language_info"]["version"] == "3.13.0"


# ---------------------------------------------------------------------------
# scaffold_files
# ---------------------------------------------------------------------------


def _scaffold_script(tmp_path: Path, *, name: str = "my-script", python_version: str | None = None) -> Path:
    target = tmp_path / f"{name}.py"
    scaffold_files(target, name=name, module_name=name.replace("-", "_"), python_version=python_version)
    return target


def test_scaffold_files_script_writes_one_executable_file(tmp_path: Path) -> None:
    target = _scaffold_script(tmp_path)

    assert list(tmp_path.iterdir()) == [target]
    assert os.access(target, os.X_OK)
    content = target.read_text()
    assert content.startswith("#!/usr/bin/env -S uv run --script\n# /// script\n")
    assert content.endswith("\n")


def test_scaffold_files_script_metadata_declares_python_and_dependencies(tmp_path: Path) -> None:
    content = _scaffold_script(tmp_path, python_version="3.13").read_text()
    metadata = content.split("# /// script\n")[1].split("# ///\n")[0]
    parsed = tomllib.loads("".join(line[2:] for line in metadata.splitlines(keepends=True)))

    assert parsed == {"requires-python": ">=3.13", "dependencies": ["click>=8.5.1"]}


def test_scaffold_files_script_runs_its_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    module = _load_generated_module(_scaffold_script(tmp_path))

    with pytest.raises(SystemExit) as exc_info:
        module.cli(["--help"])

    assert exc_info.value.code == 0
    assert "--log-level" in capsys.readouterr().out


def test_scaffold_files_script_cli_calls_main(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    module = _load_generated_module(_scaffold_script(tmp_path))
    calls: list[str] = []
    monkeypatch.setattr(module, "main", lambda: calls.append("main"))

    module.cli([], standalone_mode=False)

    assert calls == ["main"]


def test_scaffold_files_invalid_python_version(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="MAJOR.MINOR"):
        _scaffold_script(tmp_path, python_version="3.14.1")


def test_scaffold_files_gitignore_includes_common_dev_tooling(tmp_path: Path) -> None:
    target = tmp_path / "my-project"
    target.mkdir()
    scaffold_files(target, name="my-project", module_name="my_project", archetype="fastapi")
    content = (target / ".gitignore").read_text()

    for entry in (".idea/", "*.iml", ".vscode/", ".DS_Store", ".directory", "*.swp", "*.swo", "*~", ".claude/", ".codex/", ".copilot/", ".amp/", ".opencode/"):
        assert entry in content
    for entry in (".venv/", "__pycache__/", "*.pyc", ".pytest_cache/", "htmlcov/", "dist/", "*.egg-info/", ".uv/", ".uvx/", ".ruff_cache/"):
        assert entry in content
    _assert_secret_ignores(content)


def test_scaffold_files_unknown_archetype_raises(tmp_path: Path) -> None:
    """An unrecognised archetype raises ValueError."""
    target = tmp_path / "my-project"
    target.mkdir()
    with pytest.raises(ValueError, match="Unknown archetype"):
        scaffold_files(target, name="my-project", module_name="my_project", archetype="unknown")


# ---------------------------------------------------------------------------
# run_uv_sync
# ---------------------------------------------------------------------------


def test_run_uv_sync_calls_uv(tmp_path: Path) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run") as mock_run,
    ):
        mock_run.return_value = MagicMock(returncode=0)
        run_uv_sync(tmp_path)
        mock_run.assert_called_once_with(
            ["uv", "sync"],
            cwd=tmp_path,
            check=False,
        )


def test_run_uv_sync_uv_not_found(tmp_path: Path) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value=None),
        pytest.raises(RuntimeError, match="uv not found"),
    ):
        run_uv_sync(tmp_path)


def test_run_uv_sync_nonzero_exit(tmp_path: Path) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run") as mock_run,
        pytest.raises(RuntimeError, match="uv sync failed"),
    ):
        mock_run.return_value = MagicMock(returncode=1)
        run_uv_sync(tmp_path)


# ---------------------------------------------------------------------------
# run_new
# ---------------------------------------------------------------------------


def test_run_new_success(tmp_path: Path) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run") as mock_run,
    ):
        mock_run.return_value = MagicMock(returncode=0)
        result = run_new("cool-tool", at=str(tmp_path / "cool-tool"), cwd=tmp_path, archetype="util")
    assert result == 0
    assert (tmp_path / "cool-tool" / "src" / "cool_tool" / "main.py").exists()
    mock_run.assert_called_once_with(["uv", "sync"], cwd=tmp_path / "cool-tool", check=False)


def test_run_new_invalid_name(tmp_path: Path) -> None:
    result = run_new("bad name", cwd=tmp_path)
    assert result == 1


def test_run_new_existing_dir(tmp_path: Path) -> None:
    (tmp_path / "existing").mkdir()
    result = run_new("existing", cwd=tmp_path, archetype="util")
    assert result == 1


def test_run_new_uv_not_found(tmp_path: Path) -> None:
    with patch("nuv.commands.new.shutil.which", return_value=None):
        result = run_new("my-project", cwd=tmp_path, archetype="util")
    assert result == 1
    assert not (tmp_path / "my-project").exists()


def test_run_new_uv_not_found_keep_on_failure(tmp_path: Path) -> None:
    with patch("nuv.commands.new.shutil.which", return_value=None):
        result = run_new("my-project", cwd=tmp_path, keep_on_failure=True, archetype="util")
    assert result == 1
    assert (tmp_path / "my-project").exists()


def test_run_new_script_writes_file_without_uv(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value=None),
        patch("nuv.commands.new.subprocess.run") as mock_run,
        caplog.at_level("WARNING", logger="nuv.commands.new"),
    ):
        result = run_new("check-orphans", cwd=tmp_path)

    assert result == 0
    assert (tmp_path / "check-orphans.py").is_file()
    assert not (tmp_path / "check-orphans").exists()
    assert "uv run --script" in caplog.text
    mock_run.assert_not_called()


def test_run_new_script_at_creates_parents(tmp_path: Path) -> None:
    target = tmp_path / "tools" / "check.py"

    assert run_new("check", at=str(target), cwd=tmp_path, install_mode="none") == 0
    assert target.is_file()


def test_run_new_script_keeps_existing_file(tmp_path: Path) -> None:
    target = tmp_path / "check.py"
    target.write_text("mine\n")

    assert run_new("check", cwd=tmp_path) == 1
    assert target.read_text() == "mine\n"


def test_run_new_script_refuses_dangling_symlink(tmp_path: Path) -> None:
    outside = tmp_path / "outside.py"
    (tmp_path / "check.py").symlink_to(outside)

    assert run_new("check", cwd=tmp_path) == 1
    assert not outside.exists()
    assert (tmp_path / "check.py").is_symlink()


def test_run_new_script_rejects_editable_install(tmp_path: Path) -> None:
    assert run_new("check", cwd=tmp_path, install_mode="editable") == 1
    assert not (tmp_path / "check.py").exists()


@pytest.mark.parametrize(("keep_on_failure", "remains"), [(False, False), (True, True)])
def test_run_new_script_failure_cleanup(tmp_path: Path, keep_on_failure: bool, remains: bool) -> None:
    with patch("nuv.commands.new.render_template", side_effect=OSError("boom")):
        result = run_new("check", cwd=tmp_path, keep_on_failure=keep_on_failure)

    assert result == 1
    assert (tmp_path / "check.py").exists() is remains


@pytest.mark.parametrize("name", ["logging", "click", "typing", "inspect"])
def test_run_new_script_rejects_name_that_shadows_an_import(tmp_path: Path, name: str) -> None:
    assert run_new(name, cwd=tmp_path) == 1
    assert list(tmp_path.iterdir()) == []


def test_run_new_script_checks_the_at_file_name(tmp_path: Path) -> None:
    assert run_new("check", at=str(tmp_path / "tools" / "logging.py"), cwd=tmp_path) == 1
    assert list(tmp_path.iterdir()) == []

    assert run_new("logging", at=str(tmp_path / "check-logs.py"), cwd=tmp_path) == 0


def test_run_new_script_rejects_modules_newer_than_this_python(tmp_path: Path) -> None:
    assert run_new("annotationlib", cwd=tmp_path) == 1
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("at", ["newdir/", "tools/check"])
def test_run_new_script_requires_py_suffix(tmp_path: Path, at: str) -> None:
    assert run_new("check", at=f"{tmp_path}/{at}", cwd=tmp_path) == 1
    assert list(tmp_path.iterdir()) == []


def test_run_new_script_reports_existing_directory(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    assert run_new("check", at=str(tmp_path), cwd=tmp_path) == 1
    assert "Directory already exists" in caplog.text


def test_run_new_missing_template(tmp_path: Path) -> None:
    with patch(
        "nuv.commands.new.scaffold_files",
        side_effect=FileNotFoundError("template not found"),
    ):
        result = run_new("my-project", cwd=tmp_path)
    assert result == 1


# ---------------------------------------------------------------------------
# archetype-aware default Python versions
# ---------------------------------------------------------------------------


def test_default_python_versions_script() -> None:
    assert DEFAULT_PYTHON_VERSIONS["script"] == "3.14"


def test_default_python_versions_spark() -> None:
    assert DEFAULT_PYTHON_VERSIONS["spark"] == "3.13"


def test_run_new_spark_uses_default_python_313(tmp_path: Path) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run") as mock_run,
        patch("nuv.commands.new.scaffold_files") as mock_scaffold,
    ):
        mock_run.return_value = MagicMock(returncode=0)
        result = run_new("my-spark-app", at=str(tmp_path / "my-spark-app"), cwd=tmp_path, archetype="spark")
    assert result == 0
    mock_scaffold.assert_called_once()
    call_kwargs = mock_scaffold.call_args[1]
    assert call_kwargs["python_version"] == "3.13"
    assert call_kwargs["archetype"] == "spark"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def test_cli_no_args_returns_1() -> None:
    assert cli_main([]) == 1


def test_cli_new_dispatches(tmp_path: Path) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run") as mock_run,
    ):
        mock_run.return_value = MagicMock(returncode=0)
        result = cli_main(["new", "test-proj", "--at", str(tmp_path / "test-proj"), "--archetype", "util"])
    assert result == 0
    mock_run.assert_called_once_with(["uv", "sync"], cwd=tmp_path / "test-proj", check=False)


def test_cli_new_default_install_logs_command(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run") as mock_run,
        caplog.at_level("WARNING", logger="nuv.commands.new"),
    ):
        mock_run.return_value = MagicMock(returncode=0)
        result = cli_main(["new", "test-proj", "--at", str(tmp_path / "test-proj"), "--archetype", "util"])
    assert result == 0
    assert "uv tool install --editable" in caplog.text


def test_cli_invalid_archetype_rejected() -> None:
    with pytest.raises(SystemExit) as exc_info:
        cli_main(["new", "my-app", "--archetype", "invalid"])
    assert exc_info.value.code == 2


def test_cli_invalid_python_version_rejected() -> None:
    with pytest.raises(SystemExit) as exc_info:
        cli_main(["new", "my-app", "--python-version", "3.14.1"])
    assert exc_info.value.code == 2


def test_cli_python_version_passed_through(tmp_path: Path) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run") as mock_run,
    ):
        mock_run.return_value = MagicMock(returncode=0)
        result = cli_main(["new", "test-proj", "--at", str(tmp_path / "test-proj"), "--python-version", "3.13", "--archetype", "util"])
    assert result == 0
    assert (tmp_path / "test-proj" / ".python-version").read_text().strip() == "3.13"


def test_cli_invalid_install_mode_rejected() -> None:
    with pytest.raises(SystemExit) as exc_info:
        cli_main(["new", "my-app", "--install", "bad"])
    assert exc_info.value.code == 2


def test_run_new_install_none_only_sync(tmp_path: Path) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run") as mock_run,
    ):
        mock_run.return_value = MagicMock(returncode=0)
        result = run_new("cool-tool", at=str(tmp_path / "cool-tool"), cwd=tmp_path, install_mode="none", archetype="util")
    assert result == 0
    mock_run.assert_called_once_with(["uv", "sync"], cwd=tmp_path / "cool-tool", check=False)


def test_cli_install_command_only(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run") as mock_run,
    ):
        mock_run.return_value = MagicMock(returncode=0)
        with caplog.at_level("INFO", logger="nuv.commands.new"):
            result = cli_main(["--log-level", "INFO", "new", "test-proj", "--at", str(tmp_path / "test-proj"), "--install", "command-only", "--archetype", "util"])
    assert result == 0
    mock_run.assert_called_once_with(["uv", "sync"], cwd=tmp_path / "test-proj", check=False)
    assert "uv tool install --editable" in caplog.text


def test_cli_new_keep_on_failure_flag(tmp_path: Path) -> None:
    with patch("nuv.commands.new.shutil.which", return_value=None):
        result = cli_main(["new", "my-project", "--at", str(tmp_path / "my-project"), "--keep-on-failure", "--archetype", "util"])
    assert result == 1
    assert (tmp_path / "my-project").exists()


def test_cli_new_unexpected_error_returns_1(capsys: pytest.CaptureFixture[str]) -> None:
    with (
        patch("nuv.commands.new.run_new", side_effect=Exception("boom")),
        pytest.raises(SystemExit) as exc_info,
    ):
        cli_main(["new", "my-project"])
    assert exc_info.value.code == 1
    assert "ERROR unexpected failure" in capsys.readouterr().err


# ---------------------------------------------------------------------------
# spark archetype — scaffold_files
# ---------------------------------------------------------------------------


def test_scaffold_files_spark_creates_expected_files(tmp_path: Path) -> None:
    target = tmp_path / "my-spark-app"
    target.mkdir()
    scaffold_files(target, name="my-spark-app", module_name="my_spark_app", archetype="spark", python_version="3.13")

    assert (target / ".python-version").exists()
    assert (target / ".gitignore").exists()
    assert (target / "main.py").exists()
    assert (target / "pyproject.toml").exists()
    assert (target / "README.md").exists()
    assert (target / "src" / "my_spark_app" / "__init__.py").exists()
    assert (target / "src" / "my_spark_app" / "_logging.py").exists()
    assert (target / "src" / "my_spark_app" / "config.py").exists()
    assert (target / "src" / "my_spark_app" / "session.py").exists()
    assert (target / "src" / "my_spark_app" / "jobs" / "__init__.py").exists()
    assert (target / "src" / "my_spark_app" / "jobs" / "example.py").exists()
    assert (target / "tests" / "__init__.py").exists()
    assert (target / "tests" / "conftest.py").exists()
    assert (target / "tests" / "test_example.py").exists()
    assert (target / "notebooks" / "explore.ipynb").exists()
    assert (target / "notebooks" / "explore_marimo.py").exists()


def test_scaffold_files_spark_python_version_content(tmp_path: Path) -> None:
    target = tmp_path / "my-spark-app"
    target.mkdir()
    scaffold_files(target, name="my-spark-app", module_name="my_spark_app", archetype="spark", python_version="3.13")
    assert (target / ".python-version").read_text().strip() == "3.13"


def test_scaffold_files_spark_pyproject_has_pyspark(tmp_path: Path) -> None:
    target = tmp_path / "my-spark-app"
    target.mkdir()
    scaffold_files(target, name="my-spark-app", module_name="my_spark_app", archetype="spark", python_version="3.13")
    pyproject = (target / "pyproject.toml").read_text()
    assert "pyspark>=4.3.0,<5" in pyproject
    assert "chispa>=0.12.0" in pyproject
    assert "jupyterlab>=4.7.0" in pyproject
    assert "marimo>=0.26.1" in pyproject
    assert "py313" in pyproject
    assert 'packages = ["src/my_spark_app"]' in pyproject
    assert 'build-backend = "hatchling.build"' in pyproject
    assert 'exclude = ["notebooks"]' in pyproject
    assert '"notebooks/*.py" = ["B018"]' in pyproject


def test_scaffold_files_spark_gitignore_has_spark_entries(tmp_path: Path) -> None:
    target = tmp_path / "my-spark-app"
    target.mkdir()
    scaffold_files(target, name="my-spark-app", module_name="my_spark_app", archetype="spark", python_version="3.13")
    content = (target / ".gitignore").read_text()
    assert "derby.log" in content
    assert "metastore_db/" in content
    assert "spark-warehouse/" in content
    assert ".ipynb_checkpoints/" in content


def test_scaffold_files_spark_main_imports_package(tmp_path: Path) -> None:
    target = tmp_path / "my-spark-app"
    target.mkdir()
    scaffold_files(target, name="my-spark-app", module_name="my_spark_app", archetype="spark", python_version="3.13")
    main_content = (target / "src" / "my_spark_app" / "main.py").read_text()
    assert "from my_spark_app._logging import configure" in main_content
    assert "from my_spark_app.config import resolve_params" in main_content
    assert "from my_spark_app.session import create_spark_session" in main_content
    assert "run_failed = False" in main_content


def test_scaffold_files_spark_root_main_delegates_to_package(tmp_path: Path) -> None:
    target = tmp_path / "my-spark-app"
    target.mkdir()
    scaffold_files(target, name="my-spark-app", module_name="my_spark_app", archetype="spark", python_version="3.13")

    main_content = (target / "main.py").read_text()
    assert "from my_spark_app.main import main" in main_content


def test_scaffold_files_spark_resolve_params_reads_sys_argv_when_argv_none(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    target = tmp_path / "my-spark-app"
    target.mkdir()
    scaffold_files(target, name="my-spark-app", module_name="my_spark_app", archetype="spark", python_version="3.13")
    config = _load_generated_module(target / "src" / "my_spark_app" / "config.py")

    monkeypatch.setattr(sys, "argv", ["main.py", "--env", "prod", "--job", "etl", "--log-level", "INFO"])

    assert config.resolve_params(None) == {"env": "prod", "job": "etl", "log_level": "INFO"}


def test_scaffold_files_spark_main_returns_2_for_usage_errors(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    target = tmp_path / "my-spark-app"
    target.mkdir()
    scaffold_files(target, name="my-spark-app", module_name="my_spark_app", archetype="spark", python_version="3.13")
    _install_pyspark_stubs(monkeypatch)
    monkeypatch.syspath_prepend(str(target / "src"))
    main_module = _load_generated_module(target / "main.py")

    assert main_module.main(["--bogus"]) == 2
    assert "No such option" in capsys.readouterr().err


def test_scaffold_files_spark_main_returns_0_for_help(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    target = tmp_path / "my-spark-app"
    target.mkdir()
    scaffold_files(target, name="my-spark-app", module_name="my_spark_app", archetype="spark", python_version="3.13")
    _install_pyspark_stubs(monkeypatch)
    monkeypatch.syspath_prepend(str(target / "src"))
    main_module = _load_generated_module(target / "main.py")

    assert main_module.main(["--help"]) == 0
    assert "--env" in capsys.readouterr().out


def test_scaffold_files_spark_test_uses_chispa(tmp_path: Path) -> None:
    target = tmp_path / "my-spark-app"
    target.mkdir()
    scaffold_files(target, name="my-spark-app", module_name="my_spark_app", archetype="spark", python_version="3.13")
    test_content = (target / "tests" / "test_example.py").read_text()
    assert "from chispa import assert_df_equality" in test_content
    assert "from my_spark_app.jobs.example import run, transform" in test_content
    assert "as mock_example" not in test_content


def test_scaffold_files_spark_notebook_valid_json(tmp_path: Path) -> None:
    import json as json_mod

    target = tmp_path / "my-spark-app"
    target.mkdir()
    scaffold_files(target, name="my-spark-app", module_name="my_spark_app", archetype="spark", python_version="3.13")
    notebook = json_mod.loads((target / "notebooks" / "explore.ipynb").read_text())
    assert notebook["nbformat"] == 4
    assert "SparkSession" in str(notebook["cells"])
    assert notebook["metadata"]["language_info"]["version"] == "3.13.0"


def test_scaffold_files_spark_end_with_trailing_newline(tmp_path: Path) -> None:
    target = tmp_path / "my-spark-app"
    target.mkdir()
    scaffold_files(target, name="my-spark-app", module_name="my_spark_app", archetype="spark", python_version="3.13")

    generated_files = [
        ".python-version",
        ".gitignore",
        "main.py",
        "pyproject.toml",
        "README.md",
        "src/my_spark_app/__init__.py",
        "src/my_spark_app/_logging.py",
        "src/my_spark_app/config.py",
        "src/my_spark_app/session.py",
        "src/my_spark_app/main.py",
        "src/my_spark_app/jobs/__init__.py",
        "src/my_spark_app/jobs/example.py",
        "tests/__init__.py",
        "tests/conftest.py",
        "tests/test_example.py",
        "notebooks/explore.ipynb",
        "notebooks/explore_marimo.py",
    ]

    for rel_path in generated_files:
        content = (target / rel_path).read_text()
        assert content.endswith("\n"), f"Expected trailing newline in {rel_path}"


# ---------------------------------------------------------------------------
# spark archetype — integration (run_new → scaffold_files → _scaffold_spark)
# ---------------------------------------------------------------------------


def test_run_new_spark_success(tmp_path: Path) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run") as mock_run,
    ):
        mock_run.return_value = MagicMock(returncode=0)
        result = run_new("my-spark-app", at=str(tmp_path / "my-spark-app"), cwd=tmp_path, archetype="spark")
    assert result == 0
    assert (tmp_path / "my-spark-app" / "main.py").exists()
    assert (tmp_path / "my-spark-app" / "src" / "my_spark_app" / "config.py").exists()
    assert (tmp_path / "my-spark-app" / "notebooks" / "explore.ipynb").exists()


def test_run_new_spark_cleanup_on_failure(tmp_path: Path) -> None:
    with patch("nuv.commands.new.shutil.which", return_value=None):
        result = run_new("my-spark-app", cwd=tmp_path, archetype="spark")
    assert result == 1
    assert not (tmp_path / "my-spark-app").exists()


def test_run_new_spark_keep_on_failure(tmp_path: Path) -> None:
    with patch("nuv.commands.new.shutil.which", return_value=None):
        result = run_new("my-spark-app", cwd=tmp_path, archetype="spark", keep_on_failure=True)
    assert result == 1
    assert (tmp_path / "my-spark-app").exists()


# ---------------------------------------------------------------------------
# spark archetype — CLI
# ---------------------------------------------------------------------------


def test_cli_new_spark_archetype(tmp_path: Path) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run") as mock_run,
    ):
        mock_run.return_value = MagicMock(returncode=0)
        result = cli_main(["new", "my-spark-app", "--at", str(tmp_path / "my-spark-app"), "--archetype", "spark"])
    assert result == 0
    assert (tmp_path / "my-spark-app" / "src" / "my_spark_app" / "__init__.py").exists()
    assert (tmp_path / "my-spark-app" / "notebooks" / "explore.ipynb").exists()


def test_cli_spark_default_python_version(tmp_path: Path) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run") as mock_run,
    ):
        mock_run.return_value = MagicMock(returncode=0)
        result = cli_main(["new", "my-spark-app", "--at", str(tmp_path / "my-spark-app"), "--archetype", "spark"])
    assert result == 0
    assert (tmp_path / "my-spark-app" / ".python-version").read_text().strip() == "3.13"


# ---------------------------------------------------------------------------
# fastapi archetype — scaffold_files
# ---------------------------------------------------------------------------


def test_scaffold_files_fastapi_creates_expected_files(tmp_path: Path) -> None:
    target = tmp_path / "my-api"
    target.mkdir()
    scaffold_files(target, name="my-api", module_name="my_api", archetype="fastapi")

    assert (target / ".python-version").exists()
    assert (target / ".gitignore").exists()
    assert (target / "main.py").exists()
    assert (target / "pyproject.toml").exists()
    assert (target / "README.md").exists()
    assert (target / "Dockerfile").exists()
    assert (target / ".dockerignore").exists()
    assert (target / "src" / "my_api" / "__init__.py").exists()
    assert (target / "src" / "my_api" / "app.py").exists()
    assert (target / "src" / "my_api" / "config.py").exists()
    assert (target / "src" / "my_api" / "_logging.py").exists()
    assert (target / "src" / "my_api" / "dependencies.py").exists()
    assert (target / "src" / "my_api" / "routes" / "__init__.py").exists()
    assert (target / "src" / "my_api" / "routes" / "health.py").exists()
    assert (target / "tests" / "__init__.py").exists()
    assert (target / "tests" / "conftest.py").exists()
    assert (target / "tests" / "test_health.py").exists()


def test_scaffold_files_fastapi_pyproject_has_deps(tmp_path: Path) -> None:
    target = tmp_path / "my-api"
    target.mkdir()
    scaffold_files(target, name="my-api", module_name="my_api", archetype="fastapi")
    pyproject = (target / "pyproject.toml").read_text()
    assert "fastapi>=0.168.3" in pyproject
    assert "granian>=2.8.10" in pyproject
    assert "pydantic>=2.14.4" in pyproject
    assert "pydantic-settings>=2.16.4" in pyproject
    assert "httpx>=0.29.0" in pyproject
    assert "pytest-asyncio>=1.5.0" in pyproject
    assert "py314" in pyproject
    assert 'packages = ["src/my_api"]' in pyproject
    assert 'my-api = "my_api.main:main"' in pyproject
    assert 'build-backend = "hatchling.build"' in pyproject


def test_scaffold_files_fastapi_main_imports_package(tmp_path: Path) -> None:
    target = tmp_path / "my-api"
    target.mkdir()
    scaffold_files(target, name="my-api", module_name="my_api", archetype="fastapi")
    main_content = (target / "src" / "my_api" / "main.py").read_text()
    assert "from my_api._logging import configure" in main_content
    assert "from granian import Granian" in main_content
    assert "address=host" in main_content
    assert "host=host" not in main_content
    assert "0.0.0.0 exposes all interfaces" in main_content


def test_scaffold_files_fastapi_root_main_delegates_to_package(tmp_path: Path) -> None:
    target = tmp_path / "my-api"
    target.mkdir()
    scaffold_files(target, name="my-api", module_name="my_api", archetype="fastapi")

    main_content = (target / "main.py").read_text()
    assert "from my_api.main import main" in main_content


def test_scaffold_files_fastapi_app_factory(tmp_path: Path) -> None:
    target = tmp_path / "my-api"
    target.mkdir()
    scaffold_files(target, name="my-api", module_name="my_api", archetype="fastapi")
    app_content = (target / "src" / "my_api" / "app.py").read_text()
    assert "def create_app" in app_content
    assert "lifespan" in app_content


def test_scaffold_files_fastapi_dockerfile_multi_stage(tmp_path: Path) -> None:
    target = tmp_path / "my-api"
    target.mkdir()
    scaffold_files(target, name="my-api", module_name="my_api", archetype="fastapi")
    dockerfile = (target / "Dockerfile").read_text()
    assert "AS builder" in dockerfile
    assert "python:3.14." in dockerfile and "-slim-trixie@sha256:" in dockerfile  # default python_version
    assert "USER app" in dockerfile
    assert "my_api.app:create_app" in dockerfile
    assert "COPY --from=builder /app/src /app/src" in dockerfile


def test_scaffold_files_fastapi_test_uses_httpx(tmp_path: Path) -> None:
    target = tmp_path / "my-api"
    target.mkdir()
    scaffold_files(target, name="my-api", module_name="my_api", archetype="fastapi")
    test_content = (target / "tests" / "test_health.py").read_text()
    assert "from httpx import AsyncClient" in test_content
    assert "from my_api.app import create_app" in test_content
    assert 'app.openapi()["paths"]' in test_content


def test_scaffold_files_fastapi_ignores_common_secrets(tmp_path: Path) -> None:
    target = tmp_path / "my-api"
    target.mkdir()
    scaffold_files(target, name="my-api", module_name="my_api", archetype="fastapi")

    _assert_secret_ignores((target / ".gitignore").read_text())
    _assert_secret_ignores((target / ".dockerignore").read_text())


def test_scaffold_files_fastapi_end_with_trailing_newline(tmp_path: Path) -> None:
    target = tmp_path / "my-api"
    target.mkdir()
    scaffold_files(target, name="my-api", module_name="my_api", archetype="fastapi")

    generated_files = [
        ".python-version",
        ".gitignore",
        "main.py",
        "pyproject.toml",
        "README.md",
        "Dockerfile",
        ".dockerignore",
        "src/my_api/__init__.py",
        "src/my_api/app.py",
        "src/my_api/config.py",
        "src/my_api/_logging.py",
        "src/my_api/main.py",
        "src/my_api/dependencies.py",
        "src/my_api/routes/__init__.py",
        "src/my_api/routes/health.py",
        "tests/__init__.py",
        "tests/conftest.py",
        "tests/test_health.py",
    ]

    for rel_path in generated_files:
        content = (target / rel_path).read_text()
        assert content.endswith("\n"), f"Expected trailing newline in {rel_path}"


# ---------------------------------------------------------------------------
# fastapi archetype — integration (run_new → scaffold_files → _scaffold_fastapi)
# ---------------------------------------------------------------------------


def test_run_new_fastapi_success(tmp_path: Path) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run") as mock_run,
    ):
        mock_run.return_value = MagicMock(returncode=0)
        result = run_new("my-api", at=str(tmp_path / "my-api"), cwd=tmp_path, archetype="fastapi")
    assert result == 0
    assert (tmp_path / "my-api" / "main.py").exists()
    assert (tmp_path / "my-api" / "src" / "my_api" / "app.py").exists()
    assert (tmp_path / "my-api" / "Dockerfile").exists()


def test_run_new_fastapi_cleanup_on_failure(tmp_path: Path) -> None:
    with patch("nuv.commands.new.shutil.which", return_value=None):
        result = run_new("my-api", cwd=tmp_path, archetype="fastapi")
    assert result == 1
    assert not (tmp_path / "my-api").exists()


def test_run_new_fastapi_keep_on_failure(tmp_path: Path) -> None:
    with patch("nuv.commands.new.shutil.which", return_value=None):
        result = run_new("my-api", cwd=tmp_path, archetype="fastapi", keep_on_failure=True)
    assert result == 1
    assert (tmp_path / "my-api").exists()


# ---------------------------------------------------------------------------
# fastapi archetype — CLI
# ---------------------------------------------------------------------------


def test_cli_new_fastapi_archetype(tmp_path: Path) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run") as mock_run,
    ):
        mock_run.return_value = MagicMock(returncode=0)
        result = cli_main(["new", "my-api", "--at", str(tmp_path / "my-api"), "--archetype", "fastapi"])
    assert result == 0
    assert (tmp_path / "my-api" / "src" / "my_api" / "__init__.py").exists()
    assert (tmp_path / "my-api" / "Dockerfile").exists()


def test_cli_fastapi_default_python_version(tmp_path: Path) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run") as mock_run,
    ):
        mock_run.return_value = MagicMock(returncode=0)
        result = cli_main(["new", "my-api", "--at", str(tmp_path / "my-api"), "--archetype", "fastapi"])
    assert result == 0
    assert (tmp_path / "my-api" / ".python-version").read_text().strip() == "3.14"


def test_default_python_versions_fastapi() -> None:
    assert DEFAULT_PYTHON_VERSIONS["fastapi"] == "3.14"


def test_run_new_fastapi_uses_default_python_314(tmp_path: Path) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run") as mock_run,
        patch("nuv.commands.new.scaffold_files") as mock_scaffold,
    ):
        mock_run.return_value = MagicMock(returncode=0)
        result = run_new("my-api", at=str(tmp_path / "my-api"), cwd=tmp_path, archetype="fastapi")
    assert result == 0
    mock_scaffold.assert_called_once()
    call_kwargs = mock_scaffold.call_args[1]
    assert call_kwargs["python_version"] == "3.14"
    assert call_kwargs["archetype"] == "fastapi"


# ---------------------------------------------------------------------------
# polars archetype — scaffold_files
# ---------------------------------------------------------------------------


def test_default_python_versions_polars() -> None:
    assert DEFAULT_PYTHON_VERSIONS["polars"] == "3.13"


def test_scaffold_files_polars_creates_expected_files(tmp_path: Path) -> None:
    target = tmp_path / "my-polars-app"
    target.mkdir()
    scaffold_files(target, name="my-polars-app", module_name="my_polars_app", archetype="polars")

    assert (target / ".python-version").exists()
    assert (target / ".gitignore").exists()
    assert (target / "main.py").exists()
    assert (target / "pyproject.toml").exists()
    assert (target / "README.md").exists()
    assert (target / "src" / "my_polars_app" / "__init__.py").exists()
    assert (target / "src" / "my_polars_app" / "_logging.py").exists()
    assert (target / "src" / "my_polars_app" / "_io.py").exists()
    assert (target / "src" / "my_polars_app" / "_db.py").exists()
    assert (target / "src" / "my_polars_app" / "config.py").exists()
    assert (target / "src" / "my_polars_app" / "main.py").exists()
    assert (target / "tests" / "__init__.py").exists()
    assert (target / "tests" / "conftest.py").exists()
    assert (target / "tests" / "test_io.py").exists()
    assert (target / "notebooks" / "explore.py").exists()
    assert (target / "data" / "raw").exists()
    assert (target / "data" / "features").exists()


def test_scaffold_files_polars_pyproject_has_deps(tmp_path: Path) -> None:
    target = tmp_path / "my-polars-app"
    target.mkdir()
    scaffold_files(target, name="my-polars-app", module_name="my_polars_app", archetype="polars")
    pyproject = (target / "pyproject.toml").read_text()
    assert "polars>=2.2.0" in pyproject
    assert "pyarrow>=26.0.1" in pyproject
    assert "duckdb>=2.0.1" in pyproject
    assert "deltalake>=1.7.0" in pyproject
    assert "pydantic-settings>=2.16.4" in pyproject
    assert "click>=8.5.1" in pyproject
    assert "marimo>=0.26.1" in pyproject
    assert "py313" in pyproject
    assert 'packages = ["src/my_polars_app"]' in pyproject
    assert 'build-backend = "hatchling.build"' in pyproject
    assert 'exclude = ["notebooks"]' in pyproject
    assert '"notebooks/*.py" = ["B018"]' in pyproject


def test_scaffold_files_polars_main_uses_click(tmp_path: Path) -> None:
    target = tmp_path / "my-polars-app"
    target.mkdir()
    scaffold_files(target, name="my-polars-app", module_name="my_polars_app", archetype="polars")
    main_content = (target / "main.py").read_text()
    assert "import click" in main_content
    assert "@click.command()" in main_content


def test_scaffold_files_polars_package_modules(tmp_path: Path) -> None:
    target = tmp_path / "my-polars-app"
    target.mkdir()
    scaffold_files(target, name="my-polars-app", module_name="my_polars_app", archetype="polars")
    io_content = (target / "src" / "my_polars_app" / "_io.py").read_text()
    assert "read_csv" in io_content
    assert "read_parquet" in io_content
    assert "show" in io_content
    assert "glimpse" in io_content
    assert 'Literal["error", "append", "overwrite", "ignore"]' in io_content
    db_content = (target / "src" / "my_polars_app" / "_db.py").read_text()
    assert "import duckdb" in db_content
    assert "def sql" in db_content
    config = (target / "src" / "my_polars_app" / "config.py").read_text()
    assert "pydantic_settings" in config


def test_scaffold_files_polars_end_with_trailing_newline(tmp_path: Path) -> None:
    target = tmp_path / "my-polars-app"
    target.mkdir()
    scaffold_files(target, name="my-polars-app", module_name="my_polars_app", archetype="polars")

    generated_files = [
        ".python-version",
        ".gitignore",
        "main.py",
        "pyproject.toml",
        "README.md",
        "src/my_polars_app/__init__.py",
        "src/my_polars_app/_logging.py",
        "src/my_polars_app/_io.py",
        "src/my_polars_app/_db.py",
        "src/my_polars_app/config.py",
        "src/my_polars_app/main.py",
        "tests/__init__.py",
        "tests/conftest.py",
        "tests/test_io.py",
        "notebooks/explore.py",
    ]

    for rel_path in generated_files:
        content = (target / rel_path).read_text()
        assert content.endswith("\n"), f"Expected trailing newline in {rel_path}"


# ---------------------------------------------------------------------------
# polars archetype — integration (run_new → scaffold_files → _scaffold_polars)
# ---------------------------------------------------------------------------


def test_run_new_polars_success(tmp_path: Path) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run") as mock_run,
    ):
        mock_run.return_value = MagicMock(returncode=0)
        result = run_new("my-polars-app", at=str(tmp_path / "my-polars-app"), cwd=tmp_path, archetype="polars")
    assert result == 0
    assert (tmp_path / "my-polars-app" / "main.py").exists()
    assert (tmp_path / "my-polars-app" / "src" / "my_polars_app" / "_io.py").exists()
    assert (tmp_path / "my-polars-app" / "notebooks" / "explore.py").exists()
    assert (tmp_path / "my-polars-app" / "data" / "raw").exists()


def test_run_new_polars_cleanup_on_failure(tmp_path: Path) -> None:
    with patch("nuv.commands.new.shutil.which", return_value=None):
        result = run_new("my-polars-app", cwd=tmp_path, archetype="polars")
    assert result == 1
    assert not (tmp_path / "my-polars-app").exists()


def test_run_new_polars_keep_on_failure(tmp_path: Path) -> None:
    with patch("nuv.commands.new.shutil.which", return_value=None):
        result = run_new("my-polars-app", cwd=tmp_path, archetype="polars", keep_on_failure=True)
    assert result == 1
    assert (tmp_path / "my-polars-app").exists()


# ---------------------------------------------------------------------------
# polars archetype — CLI
# ---------------------------------------------------------------------------


def test_cli_new_polars_archetype(tmp_path: Path) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run") as mock_run,
    ):
        mock_run.return_value = MagicMock(returncode=0)
        result = cli_main(["new", "my-polars-app", "--at", str(tmp_path / "my-polars-app"), "--archetype", "polars"])
    assert result == 0
    assert (tmp_path / "my-polars-app" / "src" / "my_polars_app" / "__init__.py").exists()
    assert (tmp_path / "my-polars-app" / "data" / "raw").exists()


def test_cli_polars_default_python_version(tmp_path: Path) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run") as mock_run,
    ):
        mock_run.return_value = MagicMock(returncode=0)
        result = cli_main(["new", "my-polars-app", "--at", str(tmp_path / "my-polars-app"), "--archetype", "polars"])
    assert result == 0
    assert (tmp_path / "my-polars-app" / ".python-version").read_text().strip() == "3.13"


def test_run_new_polars_uses_default_python_313(tmp_path: Path) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run") as mock_run,
        patch("nuv.commands.new.scaffold_files") as mock_scaffold,
    ):
        mock_run.return_value = MagicMock(returncode=0)
        result = run_new("my-polars-app", at=str(tmp_path / "my-polars-app"), cwd=tmp_path, archetype="polars")
    assert result == 0
    mock_scaffold.assert_called_once()
    call_kwargs = mock_scaffold.call_args[1]
    assert call_kwargs["python_version"] == "3.13"
    assert call_kwargs["archetype"] == "polars"


def test_scaffold_files_polars_ignores_common_secrets(tmp_path: Path) -> None:
    target = tmp_path / "my-polars-app"
    target.mkdir()
    scaffold_files(target, name="my-polars-app", module_name="my_polars_app", archetype="polars")

    _assert_secret_ignores((target / ".gitignore").read_text())


# ---------------------------------------------------------------------------
# ds (data science) archetype — generate_ds_notebook
# ---------------------------------------------------------------------------


def test_generate_ds_notebook_valid_json() -> None:
    import json

    result = generate_ds_notebook("my-ds-app")
    notebook = json.loads(result)
    assert notebook["nbformat"] == 4
    assert notebook["cells"][0]["cell_type"] == "markdown"
    assert "my-ds-app" in notebook["cells"][0]["source"][0]


def test_generate_ds_notebook_imports_pandas() -> None:
    result = generate_ds_notebook("my-ds-app")
    assert "import pandas as pd" in result
    assert "import numpy as np" in result


def test_generate_ds_notebook_python_version() -> None:
    import json

    result = generate_ds_notebook("my-ds-app", python_version="3.13")
    notebook = json.loads(result)
    assert notebook["metadata"]["language_info"]["version"] == "3.13.0"


# ---------------------------------------------------------------------------
# ds archetype — scaffold_files
# ---------------------------------------------------------------------------


def test_default_python_versions_ds() -> None:
    assert DEFAULT_PYTHON_VERSIONS["ds"] == "3.13"


def test_scaffold_files_ds_creates_expected_files(tmp_path: Path) -> None:
    target = tmp_path / "my-ds-app"
    target.mkdir()
    scaffold_files(target, name="my-ds-app", module_name="my_ds_app", archetype="ds", python_version="3.13")

    assert (target / ".python-version").exists()
    assert (target / ".gitignore").exists()
    assert (target / "main.py").exists()
    assert (target / "pyproject.toml").exists()
    assert (target / "README.md").exists()
    assert (target / "src" / "my_ds_app" / "__init__.py").exists()
    assert (target / "src" / "my_ds_app" / "_logging.py").exists()
    assert (target / "src" / "my_ds_app" / "config.py").exists()
    assert (target / "src" / "my_ds_app" / "data.py").exists()
    assert (target / "src" / "my_ds_app" / "main.py").exists()
    assert (target / "tests" / "__init__.py").exists()
    assert (target / "tests" / "conftest.py").exists()
    assert (target / "tests" / "test_data.py").exists()
    assert (target / "notebooks" / "explore.ipynb").exists()
    assert (target / "notebooks" / "explore_marimo.py").exists()
    assert (target / "data" / "raw" / ".gitkeep").exists()
    assert (target / "data" / "processed" / ".gitkeep").exists()
    assert (target / "models" / ".gitkeep").exists()


def test_scaffold_files_ds_pyproject_thin_core_and_catalog(tmp_path: Path) -> None:
    target = tmp_path / "my-ds-app"
    target.mkdir()
    scaffold_files(target, name="my-ds-app", module_name="my_ds_app", archetype="ds", python_version="3.13")
    pyproject = (target / "pyproject.toml").read_text()
    # thin active core
    assert "numpy>=2.4.6" in pyproject
    assert "pandas>=3.1.2" in pyproject
    assert "pyarrow>=26.0.1" in pyproject
    assert "click>=8.5.1" in pyproject
    # commented catalog — present but off by default
    assert '#   "torch>=' in pyproject
    assert '#   "transformers>=' in pyproject
    assert '#   "scikit-learn>=' in pyproject
    assert '#   "jax>=' in pyproject
    # notebooks group covers Jupyter + IPython + marimo
    assert "jupyterlab>=4.7.0" in pyproject
    assert "ipykernel>=7.4.0" in pyproject
    assert "marimo>=0.26.1" in pyproject
    assert "ty>=1.5.0" in pyproject
    assert "py313" in pyproject
    assert 'packages = ["src/my_ds_app"]' in pyproject
    assert 'build-backend = "hatchling.build"' in pyproject


def test_scaffold_files_ds_data_module(tmp_path: Path) -> None:
    target = tmp_path / "my-ds-app"
    target.mkdir()
    scaffold_files(target, name="my-ds-app", module_name="my_ds_app", archetype="ds", python_version="3.13")
    data_content = (target / "src" / "my_ds_app" / "data.py").read_text()
    assert "import pandas as pd" in data_content
    assert "read_parquet" in data_content
    assert "def summary" in data_content
    config = (target / "src" / "my_ds_app" / "config.py").read_text()
    assert "pydantic_settings" in config
    # env_prefix isolates settings so ambient env vars don't clobber defaults
    assert 'env_prefix="my_ds_app_"' in config


def test_scaffold_files_ds_gitignore_has_ml_entries(tmp_path: Path) -> None:
    target = tmp_path / "my-ds-app"
    target.mkdir()
    scaffold_files(target, name="my-ds-app", module_name="my_ds_app", archetype="ds", python_version="3.13")
    content = (target / ".gitignore").read_text()
    assert "*.safetensors" in content
    assert "mlruns/" in content
    assert "wandb/" in content
    assert ".ipynb_checkpoints/" in content
    assert "__marimo__/" in content
    assert ".cache/huggingface/" in content


def test_scaffold_files_ds_end_with_trailing_newline(tmp_path: Path) -> None:
    target = tmp_path / "my-ds-app"
    target.mkdir()
    scaffold_files(target, name="my-ds-app", module_name="my_ds_app", archetype="ds", python_version="3.13")

    generated_files = [
        ".python-version",
        ".gitignore",
        "main.py",
        "pyproject.toml",
        "README.md",
        "src/my_ds_app/__init__.py",
        "src/my_ds_app/_logging.py",
        "src/my_ds_app/config.py",
        "src/my_ds_app/data.py",
        "src/my_ds_app/main.py",
        "tests/__init__.py",
        "tests/conftest.py",
        "tests/test_data.py",
        "notebooks/explore.ipynb",
        "notebooks/explore_marimo.py",
    ]

    for rel_path in generated_files:
        content = (target / rel_path).read_text()
        assert content.endswith("\n"), f"Expected trailing newline in {rel_path}"


# ---------------------------------------------------------------------------
# ds archetype — integration & CLI
# ---------------------------------------------------------------------------


def test_run_new_ds_success(tmp_path: Path) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run") as mock_run,
    ):
        mock_run.return_value = MagicMock(returncode=0)
        result = run_new("my-ds-app", at=str(tmp_path / "my-ds-app"), cwd=tmp_path, archetype="ds")
    assert result == 0
    assert (tmp_path / "my-ds-app" / "src" / "my_ds_app" / "data.py").exists()
    assert (tmp_path / "my-ds-app" / "notebooks" / "explore.ipynb").exists()
    assert (tmp_path / "my-ds-app" / "models").exists()


def test_run_new_ds_cleanup_on_failure(tmp_path: Path) -> None:
    with patch("nuv.commands.new.shutil.which", return_value=None):
        result = run_new("my-ds-app", cwd=tmp_path, archetype="ds")
    assert result == 1
    assert not (tmp_path / "my-ds-app").exists()


def test_cli_new_ds_archetype(tmp_path: Path) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run") as mock_run,
    ):
        mock_run.return_value = MagicMock(returncode=0)
        result = cli_main(["new", "my-ds-app", "--at", str(tmp_path / "my-ds-app"), "--archetype", "ds"])
    assert result == 0
    assert (tmp_path / "my-ds-app" / "src" / "my_ds_app" / "__init__.py").exists()
    assert (tmp_path / "my-ds-app" / "notebooks" / "explore_marimo.py").exists()


def test_cli_ds_default_python_version(tmp_path: Path) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run") as mock_run,
    ):
        mock_run.return_value = MagicMock(returncode=0)
        result = cli_main(["new", "my-ds-app", "--at", str(tmp_path / "my-ds-app"), "--archetype", "ds"])
    assert result == 0
    assert (tmp_path / "my-ds-app" / ".python-version").read_text().strip() == "3.13"


def test_scaffold_files_spark_ignores_common_secrets(tmp_path: Path) -> None:
    target = tmp_path / "my-spark-app"
    target.mkdir()
    scaffold_files(target, name="my-spark-app", module_name="my_spark_app", archetype="spark", python_version="3.13")

    _assert_secret_ignores((target / ".gitignore").read_text())


# ---------------------------------------------------------------------------
# util archetype — scaffold_files
# ---------------------------------------------------------------------------


def _scaffold_util(tmp_path: Path, name: str = "my-util") -> Path:
    target = tmp_path / name
    target.mkdir()
    scaffold_files(target, name=name, module_name=name.replace("-", "_"), archetype="util")
    return target


def test_default_python_versions_util() -> None:
    assert DEFAULT_PYTHON_VERSIONS["util"] == "3.14"


def test_scaffold_files_util_creates_expected_files(tmp_path: Path) -> None:
    target = _scaffold_util(tmp_path)

    expected = {
        ".python-version",
        ".gitignore",
        "AGENTS.md",
        "CLAUDE.md",
        "pyproject.toml",
        "README.md",
        "src/my_util/__init__.py",
        "src/my_util/_logging.py",
        "src/my_util/main.py",
        "tests/__init__.py",
        "tests/test_main.py",
    }
    assert {p.relative_to(target).as_posix() for p in target.rglob("*") if p.is_file()} == expected
    assert (target / ".python-version").read_text().strip() == "3.14"


def test_scaffold_files_util_pyproject_uses_uv_build(tmp_path: Path) -> None:
    pyproject = (_scaffold_util(tmp_path) / "pyproject.toml").read_text()

    assert 'requires = ["uv_build>=0.14.0,<0.15.0"]' in pyproject
    assert 'build-backend = "uv_build"' in pyproject
    assert "hatchling" not in pyproject
    assert 'module-name = "my_util"' in pyproject
    assert 'my-util = "my_util.main:main"' in pyproject
    assert '"click>=8.5.1"' in pyproject
    assert '"ruff>=0.17.8"' in pyproject
    assert '"ty>=1.5.0"' in pyproject
    assert '"pytest>=9.2.0"' in pyproject
    assert "pytest-cov" not in pyproject
    assert 'target-version = "py314"' in pyproject


def test_scaffold_files_util_module_name_keeps_case(tmp_path: Path) -> None:
    # uv_build lowercases the module name by default, so a mixed-case name only
    # builds because module-name is pinned to the directory nuv actually creates.
    target = _scaffold_util(tmp_path, name="MyTool")

    assert (target / "src" / "MyTool" / "main.py").exists()
    assert 'module-name = "MyTool"' in (target / "pyproject.toml").read_text()


def test_scaffold_files_util_agent_instructions(tmp_path: Path) -> None:
    target = _scaffold_util(tmp_path)

    agents = (target / "AGENTS.md").read_text()
    assert "uv run my-util --help" in agents
    assert "src/my_util/main.py" in agents
    for gate in ("uv run pytest", "uv run ruff check .", "uv run ruff format --check .", "uv run ty check"):
        assert gate in agents
    assert "--dry-run" in agents
    assert (target / "CLAUDE.md").read_text() == "@AGENTS.md\n"


def test_scaffold_files_util_tests_import_package(tmp_path: Path) -> None:
    target = _scaffold_util(tmp_path)

    assert "from my_util.main import _cli, main" in (target / "tests" / "test_main.py").read_text()
    assert "from my_util._logging import configure" in (target / "src" / "my_util" / "main.py").read_text()


def test_scaffold_files_util_main_exit_codes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    target = _scaffold_util(tmp_path, name="util-exit-codes")
    monkeypatch.syspath_prepend(str(target / "src"))
    main_module = _load_generated_module(target / "src" / "util_exit_codes" / "main.py")

    assert main_module.main([]) == 0
    assert main_module.main(["--dry-run"]) == 0
    assert main_module.main(["--help"]) == 0
    assert "Usage: util-exit-codes" in capsys.readouterr().out

    assert main_module.main(["--bogus"]) == 2
    assert "No such option" in capsys.readouterr().err

    monkeypatch.setattr(main_module, "run", lambda *, dry_run: 3)
    assert main_module.main([]) == 3

    def _fail(*, dry_run: bool) -> int:
        raise click.ClickException("boom")

    monkeypatch.setattr(main_module, "run", _fail)
    assert main_module.main([]) == 1
    assert "boom" in capsys.readouterr().err


def test_scaffold_files_util_ignores_common_secrets(tmp_path: Path) -> None:
    _assert_secret_ignores((_scaffold_util(tmp_path) / ".gitignore").read_text())


def test_scaffold_files_util_end_with_trailing_newline(tmp_path: Path) -> None:
    target = _scaffold_util(tmp_path)

    for path in target.rglob("*"):
        if path.is_file():
            assert path.read_text().endswith("\n"), f"Expected trailing newline in {path.relative_to(target)}"


# ---------------------------------------------------------------------------
# util archetype — integration & CLI
# ---------------------------------------------------------------------------


def test_run_new_util_success(tmp_path: Path) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run") as mock_run,
    ):
        mock_run.return_value = MagicMock(returncode=0)
        result = run_new("my-util", at=str(tmp_path / "my-util"), cwd=tmp_path, archetype="util")
    assert result == 0
    assert (tmp_path / "my-util" / "src" / "my_util" / "main.py").exists()
    assert not (tmp_path / "my-util" / "main.py").exists()


def test_run_new_util_cleanup_on_failure(tmp_path: Path) -> None:
    with patch("nuv.commands.new.shutil.which", return_value=None):
        result = run_new("my-util", cwd=tmp_path, archetype="util")
    assert result == 1
    assert not (tmp_path / "my-util").exists()


def test_cli_new_util_archetype(tmp_path: Path) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run") as mock_run,
    ):
        mock_run.return_value = MagicMock(returncode=0)
        result = cli_main(["new", "my-util", "--at", str(tmp_path / "my-util"), "--archetype", "util"])
    assert result == 0
    assert (tmp_path / "my-util" / "AGENTS.md").exists()
    assert (tmp_path / "my-util" / ".python-version").read_text().strip() == "3.14"


# ---------------------------------------------------------------------------
# cli, mcp, lib archetypes and fastapi --db
# ---------------------------------------------------------------------------


def _scaffold(tmp_path: Path, archetype: str, *, db: bool = False) -> Path:
    target = tmp_path / "demo-app"
    target.mkdir()
    scaffold_files(target, name="demo-app", module_name="demo_app", archetype=archetype, db=db)
    return target


@pytest.mark.parametrize(
    ("archetype", "expected"),
    [
        ("cli", ["src/demo_app/cli.py", "src/demo_app/_logging.py", "src/demo_app/commands/greet.py", "tests/test_cli.py"]),
        ("mcp", ["src/demo_app/server.py", "tests/test_server.py"]),
        ("lib", ["src/demo_app/core.py", "src/demo_app/py.typed", "tests/test_core.py", ".github/workflows/publish.yml"]),
    ],
)
def test_scaffold_files_src_archetypes(tmp_path: Path, archetype: str, expected: list[str]) -> None:
    target = _scaffold(tmp_path, archetype)

    for rel_path in [*expected, "src/demo_app/__init__.py", "tests/__init__.py"]:
        assert (target / rel_path).is_file(), rel_path
    assert not (target / "main.py").exists()
    pyproject = tomllib.loads((target / "pyproject.toml").read_text())
    assert pyproject["build-system"]["build-backend"] == "uv_build"
    assert ("scripts" in pyproject["project"]) is (archetype != "lib")
    for path in target.rglob("*.py"):
        compile(path.read_text(), str(path), "exec")


def test_scaffold_files_fastapi_db(tmp_path: Path) -> None:
    target = _scaffold(tmp_path, "fastapi", db=True)

    dependencies = tomllib.loads((target / "pyproject.toml").read_text())["project"]["dependencies"]
    assert {dep.split(">=")[0] for dep in dependencies} >= {"sqlalchemy[asyncio]", "alembic", "aiosqlite", "asyncpg"}
    for rel_path in ["alembic.ini", "migrations/env.py", "migrations/versions/0001_create_items.py", "src/demo_app/routes/items.py", "tests/test_items.py"]:
        assert (target / rel_path).is_file(), rel_path
    assert "/app/migrations" in (target / "Dockerfile").read_text()
    assert "*.db\n" in (target / ".gitignore").read_text()
    assert "${up_revision}" in (target / "migrations" / "script.py.mako").read_text()
    for path in target.rglob("*.py"):
        compile(path.read_text(), str(path), "exec")


def test_scaffold_files_fastapi_without_db_has_no_database(tmp_path: Path) -> None:
    target = _scaffold(tmp_path, "fastapi")

    assert not (target / "alembic.ini").exists()
    assert "sqlalchemy" not in (target / "pyproject.toml").read_text()


def test_db_template_anchor_must_match_once(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    with (
        patch("nuv.commands.new.render_template", return_value="no anchors here"),
        patch("nuv.commands.new.subprocess.run") as mock_run,
    ):
        result = run_new("demo-app", cwd=tmp_path, archetype="fastapi", db=True)

    assert result == 1
    assert "Template anchor not found exactly once" in caplog.text
    mock_run.assert_not_called()
    assert not (tmp_path / "demo-app").exists()


def test_run_new_rejects_db_for_other_archetypes(tmp_path: Path) -> None:
    assert run_new("demo-app", cwd=tmp_path, archetype="cli", db=True) == 1
    assert list(tmp_path.iterdir()) == []


def test_cli_db_flag_passed_through(tmp_path: Path) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run", return_value=MagicMock(returncode=0)),
    ):
        result = cli_main(["new", "demo-app", "--at", str(tmp_path / "demo-app"), "--archetype", "fastapi", "--db"])

    assert result == 0
    assert (tmp_path / "demo-app" / "alembic.ini").is_file()


def test_run_new_lib_runs_sync_but_no_tool_install(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run", return_value=MagicMock(returncode=0)) as mock_run,
        caplog.at_level("WARNING", logger="nuv.commands.new"),
    ):
        result = run_new("demo-app", cwd=tmp_path, archetype="lib")

    assert result == 0
    mock_run.assert_called_once_with(["uv", "sync"], cwd=tmp_path / "demo-app", check=False)
    assert "uv add --editable" in caplog.text
    assert "uv tool install" not in caplog.text


def test_run_new_lib_rejects_editable_install(tmp_path: Path) -> None:
    assert run_new("demo-app", cwd=tmp_path, archetype="lib", install_mode="editable") == 1
    assert list(tmp_path.iterdir()) == []


def test_lib_publish_workflow_pins_actions_and_isolates_the_token(tmp_path: Path) -> None:
    workflow = (_scaffold(tmp_path, "lib") / ".github" / "workflows" / "publish.yml").read_text()

    actions = re.findall(r"uses: (\S+)", workflow)
    assert actions
    assert all(re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", action) for action in actions)
    build, publish = workflow.split("\n  publish:\n")
    assert "id-token" not in build.split("\njobs:\n")[1]
    assert "run:" not in publish


@pytest.mark.parametrize("name", ["calendar", "logging", "tests", "test", "annotationlib"])
def test_run_new_rejects_a_package_name_that_another_module_hides(tmp_path: Path, name: str) -> None:
    assert run_new(name, cwd=tmp_path, archetype="cli") == 1
    assert list(tmp_path.iterdir()) == []


def test_run_new_resolves_a_relative_at_against_cwd(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    with (
        patch("nuv.commands.new.shutil.which", return_value="/usr/bin/uv"),
        patch("nuv.commands.new.subprocess.run", return_value=MagicMock(returncode=0)) as mock_run,
        caplog.at_level("WARNING", logger="nuv.commands.new"),
    ):
        assert run_new("demo-app", at="libs/demo-app", cwd=tmp_path, archetype="lib") == 0
        assert run_new("demo-cli", at="tools/demo-cli", cwd=tmp_path, archetype="cli", install_mode="editable") == 0

    assert f"uv add --editable {tmp_path / 'libs' / 'demo-app'}" in caplog.text
    mock_run.assert_called_with(["uv", "tool", "install", "--editable", str(tmp_path / "tools" / "demo-cli")], cwd=tmp_path / "tools" / "demo-cli", check=False)


def test_scaffold_files_fastapi_db_ignores_the_local_database(tmp_path: Path) -> None:
    target = _scaffold(tmp_path, "fastapi", db=True)

    assert "*.db\n" in (target / ".dockerignore").read_text()


def test_cli_abort_exits_without_a_traceback(capsys: pytest.CaptureFixture[str]) -> None:
    with patch("nuv.commands.new.run_new", side_effect=KeyboardInterrupt):
        result = cli_main(["new", "demo-app"])

    assert result == 1
    assert "Aborted!" in capsys.readouterr().err
