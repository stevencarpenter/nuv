import contextlib
import json
import keyword
import logging
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

log = logging.getLogger(__name__)

INSTALL_MODES = ("editable", "none", "command-only")


def validate_name(name: str) -> str:
    if not name:
        raise ValueError("Name cannot be empty.")
    if " " in name:
        raise ValueError("Name cannot contain spaces.")
    if name.startswith("-"):
        raise ValueError("Name cannot start with a leading hyphen.")
    if not re.fullmatch(r"[a-zA-Z0-9_\-]+", name):
        raise ValueError(f"Name contains invalid characters: {name!r}")
    if not re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9_\-]*[a-zA-Z0-9])?", name):
        raise ValueError("Name must start and end with a letter or digit.")
    module_name = name.replace("-", "_")
    if not module_name.isidentifier() or keyword.iskeyword(module_name) or keyword.issoftkeyword(module_name):
        raise ValueError(f"Name does not produce a valid Python module name: {module_name!r}")
    return name


_TEMPLATES_ROOT = Path(__file__).parent.parent / "templates"
DEFAULT_PYTHON_VERSION = "3.14"
DEFAULT_PYTHON_VERSIONS = {"script": "3.14", "spark": "3.13", "fastapi": "3.14", "polars": "3.13", "ds": "3.13", "util": "3.14", "cli": "3.14", "mcp": "3.14", "lib": "3.12"}
UV_DOCKER_IMAGES = {
    "3.13": "ghcr.io/astral-sh/uv:0.14.0-python3.13-trixie-slim@sha256:c6596cb2d83b5631eadfed47fc0e764ff04410627982464a773739d93a8a23a6",
    "3.14": "ghcr.io/astral-sh/uv:0.14.0-python3.14-trixie-slim@sha256:e77ac878fd4efce2e1def4c187ce5c96b81ad57ef7a744adb29e668650479e02",
}
PYTHON_DOCKER_IMAGES = {
    "3.13": "python:3.13.18-slim-trixie@sha256:608ead88b4be5e5f73e861b3fc7cc07076c9565a907051140a252e4d7be36534",
    "3.14": "python:3.14.11-slim-trixie@sha256:f184ac0582d6fbb935f7398493e0e2dc0a378afb0ee0ce9fe9cf42529e419f76",
}


def validate_python_version(version: str) -> str:
    if not re.fullmatch(r"\d+\.\d+", version):
        raise ValueError(f"Python version must be MAJOR.MINOR (e.g. 3.14), got: {version!r}")
    return version


def validate_install_mode(mode: str) -> str:
    if mode not in INSTALL_MODES:
        raise ValueError(f"Install mode must be one of {INSTALL_MODES}, got: {mode!r}")
    return mode


def render_template(
    tpl_name: str,
    *,
    archetype: str = "script",
    name: str,
    module_name: str,
    python_version: str = DEFAULT_PYTHON_VERSION,
) -> str:
    tpl_parts = Path(tpl_name).parts
    archetype_parts = Path(archetype).parts
    if Path(tpl_name).is_absolute() or Path(archetype).is_absolute() or ".." in tpl_parts or ".." in archetype_parts:
        raise ValueError(f"Template path must stay inside templates root: {archetype}/{tpl_name}")
    tpl_path = (_TEMPLATES_ROOT / archetype / tpl_name).resolve()
    templates_root = _TEMPLATES_ROOT.resolve()
    if not tpl_path.exists():
        # Fall back to templates shared by all archetypes.
        tpl_path = (templates_root / "shared" / tpl_name).resolve()
    if not tpl_path.is_relative_to(templates_root):
        raise ValueError(f"Template path must stay inside templates root: {archetype}/{tpl_name}")
    if not tpl_path.exists():
        raise FileNotFoundError(f"Template not found: {archetype}/{tpl_name}")
    return tpl_path.read_text(encoding="utf-8").format(
        name=name,
        module_name=module_name,
        python_version=python_version,
        python_version_nodot=python_version.replace(".", ""),
        uv_docker_image=UV_DOCKER_IMAGES.get(python_version, f"ghcr.io/astral-sh/uv:python{python_version}-trixie-slim"),
        python_docker_image=PYTHON_DOCKER_IMAGES.get(python_version, f"python:{python_version}-slim-trixie"),
    )


def write_with_trailing_newline(path: Path, content: str) -> None:
    normalized = content if content.endswith("\n") else f"{content}\n"
    path.write_text(normalized, encoding="utf-8")


def _nb_code_cell(source: list[str]) -> dict:
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": source,
    }


def _nb_md_cell(source: list[str]) -> dict:
    return {
        "cell_type": "markdown",
        "metadata": {},
        "source": source,
    }


def _notebook_json(cells: list[dict], *, python_version: str) -> str:
    """Wrap notebook cells in the nbformat v4 envelope and serialize to JSON.

    Generated programmatically instead of via .tpl because .ipynb JSON
    braces conflict with str.format() placeholders.
    """
    notebook = {
        "cells": cells,
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {
                "name": "python",
                "version": f"{python_version}.0",
            },
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    return json.dumps(notebook, indent=1) + "\n"


def generate_jupyter_notebook(name: str, *, python_version: str = DEFAULT_PYTHON_VERSION) -> str:
    """Build a starter Jupyter notebook (PySpark) as JSON."""
    cells = [
        _nb_md_cell([f"# {name} — Exploration Notebook"]),
        _nb_code_cell(
            [
                "from pyspark.sql import SparkSession\n",
                "\n",
                f'spark = SparkSession.builder.master("local[*]").appName("{name}").getOrCreate()\n',
                "spark",
            ]
        ),
        _nb_md_cell(["## Create a sample DataFrame"]),
        _nb_code_cell(
            [
                'data = [("alice", 1), ("bob", 2), ("charlie", 3)]\n',
                'df = spark.createDataFrame(data, ["name", "value"])\n',
                "df.show()",
            ]
        ),
        _nb_md_cell(["## Filter"]),
        _nb_code_cell(
            [
                "filtered = df.filter(df.value > 1)\n",
                "filtered.show()",
            ]
        ),
        _nb_md_cell(["## Group By"]),
        _nb_code_cell(
            [
                'grouped = df.groupBy("name").sum("value")\n',
                "grouped.show()",
            ]
        ),
    ]
    return _notebook_json(cells, python_version=python_version)


def generate_ds_notebook(name: str, *, python_version: str = DEFAULT_PYTHON_VERSION) -> str:
    """Build a starter Jupyter/IPython notebook (pandas) for the ds archetype."""
    cells = [
        _nb_md_cell([f"# {name} — Exploration Notebook"]),
        _nb_code_cell(
            [
                "import numpy as np\n",
                "import pandas as pd",
            ]
        ),
        _nb_md_cell(["## Create a sample DataFrame"]),
        _nb_code_cell(
            [
                "rng = np.random.default_rng(42)\n",
                'df = pd.DataFrame({"x": [1, 2, 3], "y": ["a", "b", "c"], "z": rng.random(3)})\n',
                "df",
            ]
        ),
        _nb_md_cell(["## Summarize"]),
        _nb_code_cell(
            [
                'df.describe(include="all")',
            ]
        ),
        _nb_md_cell(
            [
                "## Plot\n",
                "\n",
                "Uncomment `matplotlib` in `pyproject.toml`, `uv sync`, then:",
            ]
        ),
        _nb_code_cell(
            [
                "# import matplotlib.pyplot as plt\n",
                "# df.plot(x='x', y='x', kind='bar')\n",
                "# plt.show()",
            ]
        ),
    ]
    return _notebook_json(cells, python_version=python_version)


ARCHETYPES = ("script", "spark", "fastapi", "polars", "ds", "util", "cli", "mcp", "lib")
# Project archetypes with no root main.py: their code lives only in the src/ package.
SRC_ONLY_ARCHETYPES = ("util", "cli", "mcp", "lib")
# Archetypes that provide no command for `uv tool install`.
NO_TOOL_ARCHETYPES = ("script", "lib")


def scaffold_files(
    target: Path,
    *,
    name: str,
    module_name: str,
    archetype: str = "script",
    python_version: str | None = None,
    db: bool = False,
) -> None:
    if archetype not in ARCHETYPES:
        raise ValueError(f"Unknown archetype: {archetype!r}")
    if python_version is None:
        python_version = DEFAULT_PYTHON_VERSIONS.get(archetype, DEFAULT_PYTHON_VERSION)
    validate_python_version(python_version)
    template_vars = {
        "name": name,
        "module_name": module_name,
        "archetype": archetype,
        "python_version": python_version,
    }

    if archetype == "script":
        # A script is one file: `target` is that file, not a directory.
        _scaffold_script(target, template_vars=template_vars)
        return

    # Shared files
    write_with_trailing_newline(target / ".python-version", python_version)
    write_with_trailing_newline(target / ".gitignore", render_template("gitignore.tpl", **template_vars))
    write_with_trailing_newline(target / "pyproject.toml", render_template("pyproject.toml.tpl", **template_vars))
    write_with_trailing_newline(target / "README.md", render_template("readme.md.tpl", **template_vars))
    if archetype not in SRC_ONLY_ARCHETYPES:
        write_with_trailing_newline(target / "main.py", render_template("main.py.tpl", **template_vars))

    tests_dir = target / "tests"
    tests_dir.mkdir()
    write_with_trailing_newline(tests_dir / "__init__.py", "")

    match archetype:
        case "spark":
            _scaffold_spark(target, template_vars=template_vars, name=name, module_name=module_name)
        case "polars":
            _scaffold_polars(target, template_vars=template_vars, module_name=module_name)
        case "ds":
            _scaffold_ds(target, template_vars=template_vars, name=name, module_name=module_name)
        case "util":
            _scaffold_util(target, template_vars=template_vars, module_name=module_name)
        case "cli":
            _scaffold_cli(target, template_vars=template_vars, module_name=module_name)
        case "mcp":
            _scaffold_mcp(target, template_vars=template_vars, module_name=module_name)
        case "lib":
            _scaffold_lib(target, template_vars=template_vars, module_name=module_name)
        case _:  # fastapi — validated by ARCHETYPES above
            _scaffold_fastapi(target, template_vars=template_vars, module_name=module_name)
            if db:
                _add_fastapi_db(target, template_vars=template_vars, module_name=module_name)


def _scaffold_script(target: Path, *, template_vars: dict[str, str]) -> None:
    write_with_trailing_newline(target, render_template("script.py.tpl", **template_vars))
    mode = target.stat().st_mode
    target.chmod(mode | ((mode & 0o444) >> 2))  # executable by whoever can read it


def _scaffold_spark(
    target: Path,
    *,
    template_vars: dict[str, str],
    name: str,
    module_name: str,
) -> None:
    # src/<module_name>/ package
    pkg_dir = target / "src" / module_name
    pkg_dir.mkdir(parents=True)
    write_with_trailing_newline(pkg_dir / "__init__.py", render_template("init.py.tpl", **template_vars))
    write_with_trailing_newline(pkg_dir / "_logging.py", render_template("_logging.py.tpl", **template_vars))
    write_with_trailing_newline(pkg_dir / "config.py", render_template("config.py.tpl", **template_vars))
    write_with_trailing_newline(pkg_dir / "session.py", render_template("session.py.tpl", **template_vars))
    write_with_trailing_newline(pkg_dir / "main.py", render_template("package_main.py.tpl", **template_vars))

    # src/<module_name>/jobs/
    jobs_dir = pkg_dir / "jobs"
    jobs_dir.mkdir()
    write_with_trailing_newline(jobs_dir / "__init__.py", render_template("jobs_init.py.tpl", **template_vars))
    write_with_trailing_newline(jobs_dir / "example.py", render_template("example_job.py.tpl", **template_vars))

    # tests/
    tests_dir = target / "tests"
    write_with_trailing_newline(tests_dir / "conftest.py", render_template("conftest.py.tpl", **template_vars))
    write_with_trailing_newline(tests_dir / "test_example.py", render_template("test_example.py.tpl", **template_vars))

    # notebooks/
    notebooks_dir = target / "notebooks"
    notebooks_dir.mkdir()
    write_with_trailing_newline(notebooks_dir / "explore.ipynb", generate_jupyter_notebook(name, python_version=template_vars["python_version"]))
    write_with_trailing_newline(notebooks_dir / "explore_marimo.py", render_template("explore_marimo.py.tpl", **template_vars))


def _scaffold_fastapi(
    target: Path,
    *,
    template_vars: dict[str, str],
    module_name: str,
) -> None:
    # src/<module_name>/ package
    pkg_dir = target / "src" / module_name
    pkg_dir.mkdir(parents=True)
    write_with_trailing_newline(pkg_dir / "__init__.py", render_template("init.py.tpl", **template_vars))
    write_with_trailing_newline(pkg_dir / "app.py", render_template("app.py.tpl", **template_vars))
    write_with_trailing_newline(pkg_dir / "config.py", render_template("config.py.tpl", **template_vars))
    write_with_trailing_newline(pkg_dir / "_logging.py", render_template("_logging.py.tpl", **template_vars))
    write_with_trailing_newline(pkg_dir / "dependencies.py", render_template("dependencies.py.tpl", **template_vars))
    write_with_trailing_newline(pkg_dir / "main.py", render_template("package_main.py.tpl", **template_vars))

    # src/<module_name>/routes/
    routes_dir = pkg_dir / "routes"
    routes_dir.mkdir()
    write_with_trailing_newline(routes_dir / "__init__.py", render_template("routes_init.py.tpl", **template_vars))
    write_with_trailing_newline(routes_dir / "health.py", render_template("health.py.tpl", **template_vars))

    # tests/
    tests_dir = target / "tests"
    write_with_trailing_newline(tests_dir / "conftest.py", render_template("conftest.py.tpl", **template_vars))
    write_with_trailing_newline(tests_dir / "test_health.py", render_template("test_health.py.tpl", **template_vars))

    # Docker
    write_with_trailing_newline(target / "Dockerfile", render_template("dockerfile.tpl", **template_vars))
    write_with_trailing_newline(target / ".dockerignore", render_template("dockerignore.tpl", **template_vars))


def _insert_after(path: Path, anchor: str, addition: str) -> None:
    """Add text after the one occurrence of `anchor` in a file that was already rendered."""
    content = path.read_text(encoding="utf-8")
    if content.count(anchor) != 1:
        raise RuntimeError(f"Template anchor not found exactly once in {path.name}: {anchor!r}")
    path.write_text(content.replace(anchor, anchor + addition), encoding="utf-8")


def _add_fastapi_db(target: Path, *, template_vars: dict[str, str], module_name: str) -> None:
    """Add SQLAlchemy and Alembic to a scaffolded fastapi project (`--db`)."""

    def render(tpl_name: str) -> str:
        return render_template(f"db/{tpl_name}", **template_vars)

    pkg_dir = target / "src" / module_name
    for rel_path, tpl_name in (
        ("config.py", "config.py.tpl"),
        ("app.py", "app.py.tpl"),
        ("db.py", "db.py.tpl"),
        ("models.py", "models.py.tpl"),
        ("routes/__init__.py", "routes_init.py.tpl"),
        ("routes/items.py", "items.py.tpl"),
    ):
        write_with_trailing_newline(pkg_dir / rel_path, render(tpl_name))

    versions = target / "migrations" / "versions"
    versions.mkdir(parents=True)
    write_with_trailing_newline(target / "alembic.ini", render("alembic.ini.tpl"))
    write_with_trailing_newline(target / "migrations" / "env.py", render("env.py.tpl"))
    write_with_trailing_newline(target / "migrations" / "script.py.mako", render("script.py.mako.tpl"))
    write_with_trailing_newline(versions / "0001_create_items.py", render("create_items.py.tpl"))
    write_with_trailing_newline(target / "tests" / "test_items.py", render("test_items.py.tpl"))

    dependencies = ("aiosqlite>=0.22.1", "alembic>=1.20.1", "asyncpg>=0.32.0", "sqlalchemy[asyncio]>=2.1.10")
    _insert_after(target / "pyproject.toml", "dependencies = [\n", "".join(f'    "{dependency}",\n' for dependency in dependencies))
    _insert_after(
        target / "Dockerfile",
        "COPY --from=builder /app/src /app/src\n",
        "COPY --from=builder /app/alembic.ini /app/alembic.ini\nCOPY --from=builder /app/migrations /app/migrations\n",
    )
    readme = target / "README.md"
    write_with_trailing_newline(readme, readme.read_text(encoding="utf-8") + render("readme.md.tpl"))
    for ignore_file in (target / ".gitignore", target / ".dockerignore"):
        write_with_trailing_newline(ignore_file, ignore_file.read_text(encoding="utf-8") + "*.db\n")


def _scaffold_polars(
    target: Path,
    *,
    template_vars: dict[str, str],
    module_name: str,
) -> None:
    pkg_dir = target / "src" / module_name
    pkg_dir.mkdir(parents=True)
    write_with_trailing_newline(pkg_dir / "__init__.py", render_template("init.py.tpl", **template_vars))
    write_with_trailing_newline(pkg_dir / "_logging.py", render_template("_logging.py.tpl", **template_vars))
    write_with_trailing_newline(pkg_dir / "_io.py", render_template("_io.py.tpl", **template_vars))
    write_with_trailing_newline(pkg_dir / "_db.py", render_template("_db.py.tpl", **template_vars))
    write_with_trailing_newline(pkg_dir / "config.py", render_template("config.py.tpl", **template_vars))
    write_with_trailing_newline(pkg_dir / "main.py", render_template("main.py.tpl", **template_vars))

    tests_dir = target / "tests"
    write_with_trailing_newline(tests_dir / "conftest.py", render_template("conftest.py.tpl", **template_vars))
    write_with_trailing_newline(tests_dir / "test_io.py", render_template("test_io.py.tpl", **template_vars))

    notebooks_dir = target / "notebooks"
    notebooks_dir.mkdir()
    write_with_trailing_newline(notebooks_dir / "explore.py", render_template("notebooks/explore.py.tpl", **template_vars))

    (target / "data" / "raw").mkdir(parents=True)
    (target / "data" / "features").mkdir(parents=True)


def _scaffold_ds(
    target: Path,
    *,
    template_vars: dict[str, str],
    name: str,
    module_name: str,
) -> None:
    pkg_dir = target / "src" / module_name
    pkg_dir.mkdir(parents=True)
    write_with_trailing_newline(pkg_dir / "__init__.py", render_template("init.py.tpl", **template_vars))
    write_with_trailing_newline(pkg_dir / "_logging.py", render_template("_logging.py.tpl", **template_vars))
    write_with_trailing_newline(pkg_dir / "config.py", render_template("config.py.tpl", **template_vars))
    write_with_trailing_newline(pkg_dir / "data.py", render_template("data.py.tpl", **template_vars))
    write_with_trailing_newline(pkg_dir / "main.py", render_template("main.py.tpl", **template_vars))

    tests_dir = target / "tests"
    write_with_trailing_newline(tests_dir / "conftest.py", render_template("conftest.py.tpl", **template_vars))
    write_with_trailing_newline(tests_dir / "test_data.py", render_template("test_data.py.tpl", **template_vars))

    # notebooks/ — Jupyter/IPython (.ipynb) and marimo (.py) side by side
    notebooks_dir = target / "notebooks"
    notebooks_dir.mkdir()
    write_with_trailing_newline(notebooks_dir / "explore.ipynb", generate_ds_notebook(name, python_version=template_vars["python_version"]))
    write_with_trailing_newline(notebooks_dir / "explore_marimo.py", render_template("notebooks/explore_marimo.py.tpl", **template_vars))

    # Scratch dirs with .gitkeep so the tree survives a fresh clone while the
    # .gitignore keeps their contents out of version control.
    for rel in ("data/raw", "data/processed", "models"):
        keep_dir = target / rel
        keep_dir.mkdir(parents=True)
        (keep_dir / ".gitkeep").write_text("", encoding="utf-8")


def _scaffold_util(
    target: Path,
    *,
    template_vars: dict[str, str],
    module_name: str,
) -> None:
    pkg_dir = target / "src" / module_name
    pkg_dir.mkdir(parents=True)
    write_with_trailing_newline(pkg_dir / "__init__.py", render_template("init.py.tpl", **template_vars))
    write_with_trailing_newline(pkg_dir / "_logging.py", render_template("_logging.py.tpl", **template_vars))
    write_with_trailing_newline(pkg_dir / "main.py", render_template("main.py.tpl", **template_vars))

    tests_dir = target / "tests"
    write_with_trailing_newline(tests_dir / "test_main.py", render_template("test_main.py.tpl", **template_vars))

    # Agent instructions: AGENTS.md for every coding agent, CLAUDE.md imports it so
    # Claude Code still loads it when the util is nested under a repo with its own CLAUDE.md.
    write_with_trailing_newline(target / "AGENTS.md", render_template("agents.md.tpl", **template_vars))
    write_with_trailing_newline(target / "CLAUDE.md", render_template("claude.md.tpl", **template_vars))


def _scaffold_package(target: Path, *, template_vars: dict[str, str], module_name: str, files: dict[str, str]) -> None:
    """Write templates into src/<module_name>/. `files` maps a path in the package to its template."""
    pkg_dir = target / "src" / module_name
    pkg_dir.mkdir(parents=True)
    for rel_path, tpl_name in files.items():
        path = pkg_dir / rel_path
        if path.parent != pkg_dir:
            path.parent.mkdir(exist_ok=True)
        write_with_trailing_newline(path, render_template(tpl_name, **template_vars))


def _scaffold_cli(target: Path, *, template_vars: dict[str, str], module_name: str) -> None:
    files = {
        "__init__.py": "init.py.tpl",
        "_logging.py": "_logging.py.tpl",
        "cli.py": "cli.py.tpl",
        "commands/__init__.py": "commands_init.py.tpl",
        "commands/greet.py": "greet.py.tpl",
    }
    _scaffold_package(target, template_vars=template_vars, module_name=module_name, files=files)
    write_with_trailing_newline(target / "tests" / "test_cli.py", render_template("test_cli.py.tpl", **template_vars))


def _scaffold_mcp(target: Path, *, template_vars: dict[str, str], module_name: str) -> None:
    files = {"__init__.py": "init.py.tpl", "server.py": "server.py.tpl"}
    _scaffold_package(target, template_vars=template_vars, module_name=module_name, files=files)
    write_with_trailing_newline(target / "tests" / "test_server.py", render_template("test_server.py.tpl", **template_vars))


def _scaffold_lib(target: Path, *, template_vars: dict[str, str], module_name: str) -> None:
    files = {"__init__.py": "init.py.tpl", "core.py": "core.py.tpl", "py.typed": "py.typed.tpl"}
    _scaffold_package(target, template_vars=template_vars, module_name=module_name, files=files)
    write_with_trailing_newline(target / "tests" / "test_core.py", render_template("test_core.py.tpl", **template_vars))
    workflows = target / ".github" / "workflows"
    workflows.mkdir(parents=True)
    write_with_trailing_newline(workflows / "publish.yml", render_template("publish.yml.tpl", **template_vars))


def run_uv_sync(target: Path) -> None:
    if shutil.which("uv") is None:
        raise RuntimeError("uv not found in PATH. Install uv: https://docs.astral.sh/uv/")
    result = subprocess.run(["uv", "sync"], cwd=target, check=False)
    if result.returncode != 0:
        raise RuntimeError(f"uv sync failed (exit {result.returncode})")


def build_tool_install_command(target: Path) -> list[str]:
    return ["uv", "tool", "install", "--editable", str(target)]


def run_tool_install(target: Path, *, mode: str) -> None:
    validated_mode = validate_install_mode(mode)
    if validated_mode == "none":
        return

    command = build_tool_install_command(target)
    if validated_mode == "command-only":
        log.warning("Run this to install the generated tool:")
        log.warning("%s", " ".join(command))
        return

    if shutil.which("uv") is None:
        raise RuntimeError("uv not found in PATH. Install uv: https://docs.astral.sh/uv/")
    result = subprocess.run(command, cwd=target, check=False)
    if result.returncode != 0:
        raise RuntimeError(f"uv tool install failed (exit {result.returncode})")
    log.info("installed tool in editable mode at %s", target)


def resolve_target(name: str, *, at: str | None, cwd: Path, archetype: str = "script") -> Path:
    is_script = archetype == "script"
    # Absolute, because uv runs inside the target and the printed commands run from elsewhere.
    target = cwd / (at or (f"{name}.py" if is_script else name))
    if target.exists():
        raise ValueError(f"{'Directory' if target.is_dir() or not is_script else 'File'} already exists: {target}")
    return target


# Standard library modules that are newer than nuv's oldest Python. sys.stdlib_module_names
# describes the Python that runs nuv, not the Python that runs the script.
NEWER_STDLIB_MODULES = frozenset({"annotationlib", "compression", "profiling"})


def validate_script_filename(target: Path) -> None:
    """Refuse a script path without `.py`, or a name that hides a module the script imports.

    Python searches the script's own directory first, so `logging.py` or `click.py`
    replaces the real module, including for the modules that import it.
    """
    if target.suffix != ".py":
        raise ValueError(f"Script path must end in .py: {target}")
    if target.stem == "click" or target.stem in sys.stdlib_module_names | NEWER_STDLIB_MODULES:
        raise ValueError(f"Script file name hides the Python module {target.stem!r}: {target.name}. Choose another name.")


def validate_package_name(module_name: str) -> None:
    """Refuse a package name that another module hides: the standard library, or the project's tests."""
    if module_name in sys.stdlib_module_names | NEWER_STDLIB_MODULES | {"test", "tests"}:
        raise ValueError(f"Name hides or is hidden by the Python module {module_name!r}. Choose another name.")


def run_new(
    name: str,
    *,
    at: str | None = None,
    cwd: Path | None = None,
    archetype: str = "script",
    python_version: str | None = None,
    install_mode: str = "command-only",
    keep_on_failure: bool = False,
    db: bool = False,
) -> int:
    if python_version is None:
        python_version = DEFAULT_PYTHON_VERSIONS.get(archetype, DEFAULT_PYTHON_VERSION)
    if cwd is None:
        cwd = Path.cwd()
    target: Path | None = None
    created_target = False
    is_script = archetype == "script"
    try:
        validated = validate_name(name)
        if db and archetype != "fastapi":
            raise ValueError("--db is only for the fastapi archetype.")
        if archetype in NO_TOOL_ARCHETYPES and validate_install_mode(install_mode) == "editable":
            raise ValueError(f"--install editable needs a command to install. The {archetype} archetype has none.")
        target = resolve_target(validated, at=at, cwd=cwd, archetype=archetype)
        module_name = validated.replace("-", "_")
        if not is_script:
            validate_package_name(module_name)
        if is_script:
            validate_script_filename(target)
            target.parent.mkdir(parents=True, exist_ok=True)
            # Exclusive create: it refuses a dangling symlink, which a plain write would follow.
            target.touch(exist_ok=False)
        else:
            target.mkdir(parents=True)
        created_target = True
        scaffold_files(
            target,
            name=validated,
            module_name=module_name,
            archetype=archetype,
            python_version=python_version,
            db=db,
        )
        if not is_script:
            run_uv_sync(target)
        if archetype not in NO_TOOL_ARCHETYPES:
            run_tool_install(target, mode=install_mode)
        elif validate_install_mode(install_mode) == "command-only":
            if is_script:
                log.warning("Run the script with:")
                log.warning("%s", shlex.join(["uv", "run", "--script", str(target)]))
            else:
                log.warning("Add the library to another project with:")
                log.warning("%s", shlex.join(["uv", "add", "--editable", str(target)]))
    except (ValueError, RuntimeError, OSError) as exc:
        if created_target and target is not None and not keep_on_failure:
            if is_script:
                with contextlib.suppress(OSError):
                    target.unlink()
            else:
                shutil.rmtree(target, ignore_errors=True)
        log.error("%s", exc)
        return 1
    log.info("created %s%s", target, "" if is_script else "/")
    return 0
