"""Route registration."""

from fastapi import FastAPI

from {module_name}.routes.health import router as health_router
from {module_name}.routes.items import router as items_router


def register_routes(app: FastAPI) -> None:
    app.include_router(health_router)
    app.include_router(items_router)
