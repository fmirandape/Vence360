import uuid

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class CatalogIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    icon: str | None = Field(default=None, max_length=40)
    address: str | None = Field(default=None, max_length=250)
    city: str | None = Field(default=None, max_length=80)


class CatalogUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    icon: str | None = Field(default=None, max_length=40)
    address: str | None = Field(default=None, max_length=250)
    city: str | None = Field(default=None, max_length=80)
    is_active: bool | None = None


class CatalogOut(ORMModel):
    id: uuid.UUID
    name: str
    is_active: bool
    icon: str | None = None
    is_default: bool | None = None
    address: str | None = None
    city: str | None = None
