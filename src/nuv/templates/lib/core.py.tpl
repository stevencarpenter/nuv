"""Library code. Export the public names from `__init__.py`."""


def greet(who: str = "world") -> str:
    """Return a greeting for ``who``."""
    return f"hello, {{who}}"
