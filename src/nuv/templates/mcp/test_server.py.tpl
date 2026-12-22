import sys

import pytest
from mcp import StdioServerParameters
from mcp.client import Client

from {module_name} import server


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
async def test_greet_tool() -> None:
    async with Client(server.mcp) as client:
        result = await client.call_tool("greet", {{"who": "nuv"}})

    assert not result.is_error
    assert result.structured_content == {{"result": "hello, nuv"}}


@pytest.mark.anyio
async def test_greet_rejects_an_empty_name() -> None:
    async with Client(server.mcp) as client:
        result = await client.call_tool("greet", {{"who": ""}})

    assert result.is_error


@pytest.mark.anyio
async def test_server_starts_over_stdio() -> None:
    params = StdioServerParameters(command=sys.executable, args=["-m", "{module_name}.server"])
    async with Client(params) as client:
        tools = await client.list_tools()

    assert [tool.name for tool in tools.tools] == ["greet"]


def test_main_runs_the_server(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[bool] = []
    monkeypatch.setattr(server.mcp, "run", lambda: calls.append(True))

    server.main()

    assert calls == [True]
