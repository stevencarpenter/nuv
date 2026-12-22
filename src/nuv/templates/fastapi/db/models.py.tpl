"""Database models. Add an Alembic revision after you change one."""

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from {module_name}.db import Base


class Item(Base):
    __tablename__ = "items"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
