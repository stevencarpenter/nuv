import {module_name}


def test_greet() -> None:
    assert {module_name}.greet("nuv") == "hello, nuv"


def test_public_api() -> None:
    assert {module_name}.__all__ == ["greet"]
