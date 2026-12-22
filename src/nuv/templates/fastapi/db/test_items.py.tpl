from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from httpx import ASGITransport, AsyncClient

from {module_name}.app import create_app
from {module_name}.config import Settings

ROOT = Path(__file__).parent.parent


@pytest.fixture
def database_url(tmp_path: Path) -> str:
    """A fresh database, built by the migrations."""
    url = f"sqlite+aiosqlite:///{{tmp_path / 'test.db'}}"
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    # Fails when a model changed and no revision was added.
    command.check(config)
    return url


async def test_create_and_list_items(database_url: str) -> None:
    app = create_app(Settings(database_url=database_url))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        created = await client.post("/items", json={{"name": "first"}})
        listed = await client.get("/items")
    await app.state.engine.dispose()

    assert created.status_code == 201
    assert listed.json() == [{{"id": created.json()["id"], "name": "first"}}]
