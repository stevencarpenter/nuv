
## Database

The default is a local SQLite file. Set `DATABASE_URL` for Postgres: `postgresql+asyncpg://user:password@host/dbname`.
The container user cannot write SQLite files in `/app`, so set `DATABASE_URL` when you run the Docker image.

```bash
uv run alembic upgrade head                           # apply migrations
uv run alembic revision --autogenerate -m "message"   # after you change models.py
uv run ruff check --fix . && uv run ruff format .     # clean up the generated revision
```
