
## Database

The default is a local SQLite file. Set `DATABASE_URL` for Postgres: `postgresql+asyncpg://user:password@host/dbname`.
The container user cannot write SQLite files in `/app`, so set `DATABASE_URL` when you run the Docker image:

```bash
docker run --rm -e DATABASE_URL=postgresql+asyncpg://... {name} alembic upgrade head
docker run -p 8000:8000 -e DATABASE_URL=postgresql+asyncpg://... {name}
```

The migration test compares models with migrations. Alembic does not compare `CHECK` constraints, so add those revisions by hand.

```bash
uv run alembic upgrade head                           # apply migrations
uv run alembic revision --autogenerate -m "message"   # after you change models.py
uv run ruff check --fix . && uv run ruff format .     # clean up the generated revision
```
