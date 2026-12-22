"""Example routes backed by the database."""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from {module_name}.db import get_session
from {module_name}.models import Item

router = APIRouter(prefix="/items", tags=["items"])
Session = Annotated[AsyncSession, Depends(get_session)]


class ItemIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)


class ItemOut(BaseModel):
    """A stored row. It does not repeat the input rules, so an old row cannot break a response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


@router.post("", status_code=201, response_model=ItemOut)
async def create_item(body: ItemIn, session: Session) -> Item:
    item = Item(name=body.name)
    session.add(item)
    await session.commit()
    return item


@router.get("", response_model=list[ItemOut])
async def list_items(session: Session) -> list[Item]:
    return list(await session.scalars(select(Item).order_by(Item.id)))
