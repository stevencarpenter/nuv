"""{name}: an MCP server that runs over stdio.

stdout carries the protocol. Send diagnostics to stderr, with `logging`, and never `print()`.
"""

from importlib.metadata import version
from typing import Annotated

from mcp.server import MCPServer
from mcp.types import ToolAnnotations
from pydantic import Field

mcp = MCPServer("{name}", version=version("{name}"), log_level="WARNING")


@mcp.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
def greet(who: Annotated[str, Field(min_length=1, description="Who to greet.")] = "world") -> str:
    """Greet someone. Replace this with your first real tool."""
    return f"hello, {{who}}"


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
