import re
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.common import ORMModel

COMPANY_SIZES = ["1-10", "11-50", "51-200", "201+"]


class ContactRequestIn(BaseModel):
    kind: Literal["demo", "contacto"] = "demo"
    name: str = Field(min_length=2, max_length=160)
    company: str = Field(min_length=2, max_length=200)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=40)
    sector: str | None = Field(default=None, max_length=80)
    company_size: Literal["1-10", "11-50", "51-200", "201+"] | None = None
    message: str | None = Field(default=None, max_length=2000)
    accept_privacy: bool
    # Trampa para bots: los humanos no ven este campo y lo dejan vacío
    website: str | None = Field(default=None, max_length=200)

    @field_validator("name", "company")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 2:
            raise ValueError("Debe tener al menos 2 caracteres")
        return v

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        if not re.fullmatch(r"\+?[0-9 ()\-]{7,20}", v.strip()):
            raise ValueError("Teléfono inválido")
        return v.strip()

    @field_validator("message", "sector")
    @classmethod
    def _empty(cls, v: str | None) -> str | None:
        return v.strip() or None if v is not None else None

    @field_validator("accept_privacy")
    @classmethod
    def _privacy(cls, v: bool) -> bool:
        if not v:
            raise ValueError("Debes aceptar la política de tratamiento de datos")
        return v


class ContactRequestOut(ORMModel):
    id: uuid.UUID
    kind: str
    name: str
    company: str
    email: str
    phone: str | None
    sector: str | None
    company_size: str | None
    message: str | None
    status: str
    privacy_version: str
    created_at: datetime


class ContactStatusIn(BaseModel):
    status: Literal["nuevo", "contactado", "descartado"]
