"""Alembic environment. The URL comes from DATABASE_URL unless the caller sets one."""

import asyncio

from alembic import context
from sqlalchemy import Connection
from sqlalchemy.ext.asyncio import create_async_engine

# Both imports register tables on Base.metadata. `app` reaches every model that a route imports.
from {module_name} import app, models  # noqa: F401
from {module_name}.config import Settings
from {module_name}.db import Base

url = context.config.get_main_option("sqlalchemy.url") or Settings().database_url


def run_migrations(connection: Connection) -> None:
    # SQLite cannot alter a table in place, so batch mode rebuilds it.
    context.configure(connection=connection, target_metadata=Base.metadata, render_as_batch=True, compare_server_default=True)
    with context.begin_transaction():
        context.run_migrations()


async def run_online() -> None:
    engine = create_async_engine(url)
    async with engine.connect() as connection:
        await connection.run_sync(run_migrations)
    await engine.dispose()


if context.is_offline_mode():
    context.configure(url=url, target_metadata=Base.metadata, literal_binds=True, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    asyncio.run(run_online())
