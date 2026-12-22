[project]
name = "{name}"
version = "0.1.0"
description = ""
readme = "README.md"
requires-python = ">={python_version}"
dependencies = [
    "mcp>=2.4.0,<3",
    "pydantic>=2.14.0",
]

[project.scripts]
{name} = "{module_name}.server:main"

[dependency-groups]
dev = [
    "pytest>=9.1.1",
    "pytest-cov>=7.1.0",
    "ruff>=0.17.3",
    "ty>=0.0.92",
]

[tool.uv]
managed = true

[tool.uv.build-backend]
module-name = "{module_name}"

[tool.pytest.ini_options]
addopts = "--cov={module_name} --cov-report=term-missing --cov-fail-under=90"

[tool.ruff]
target-version = "py{python_version_nodot}"
line-length = 180

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B", "SIM"]

[tool.coverage.run]
branch = true

[tool.coverage.report]
exclude_lines = ["if __name__ == .__main__.:"]

[build-system]
requires = ["uv_build>=0.14.0,<0.15.0"]
build-backend = "uv_build"
