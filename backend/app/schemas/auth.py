import re
import uuid
from datetime import datetime
from zoneinfo import available_timezones

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.common import ORMModel
from app.security.passwords import password_problems

SECTORS = [
    "Microempresa",
    "Pyme",
    "Firma contable",
    "Salud / consultorio",
    "Transporte",
    "Propiedad horizontal",
    "Tecnología",
    "Firma de abogados",
    "Servicios",
    "Mantenimiento",
    "Profesional independiente",
    "Otro",
]


def _check_password(v: str) -> str:
    problems = password_problems(v)
    if problems:
        raise ValueError("; ".join(problems))
    return v


class RegisterRequest(BaseModel):
    company_name: str = Field(min_length=2, max_length=200)
    tax_id: str | None = Field(default=None, max_length=30, description="NIT u otra identificación tributaria")
    sector: str = Field(max_length=80)
    admin_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=30)
    password: str
    country: str = Field(default="CO", min_length=2, max_length=2)
    timezone: str = "America/Bogota"
    accept_terms: bool
    accept_privacy: bool

    @field_validator("password")
    @classmethod
    def _pw(cls, v: str) -> str:
        return _check_password(v)

    @field_validator("timezone")
    @classmethod
    def _tz(cls, v: str) -> str:
        if v not in available_timezones():
            raise ValueError("Zona horaria inválida")
        return v

    @field_validator("tax_id")
    @classmethod
    def _nit(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        v = v.strip()
        if not re.fullmatch(r"[0-9A-Za-z.\- ]{3,30}", v):
            raise ValueError("Identificación tributaria inválida")
        return v

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        if not re.fullmatch(r"\+?[0-9 ()\-]{7,20}", v.strip()):
            raise ValueError("Teléfono inválido")
        return v.strip()

    @field_validator("country")
    @classmethod
    def _country(cls, v: str) -> str:
        return v.upper()


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=10, max_length=200)


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class EmailRequest(BaseModel):
    email: EmailStr


class TokenRequest(BaseModel):
    token: str = Field(min_length=10, max_length=200)


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    new_password: str

    @field_validator("new_password")
    @classmethod
    def _pw(cls, v: str) -> str:
        return _check_password(v)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(max_length=128)
    new_password: str

    @field_validator("new_password")
    @classmethod
    def _pw(cls, v: str) -> str:
        return _check_password(v)


class AcceptInviteRequest(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    password: str | None = None
    accept_privacy: bool = True

    @field_validator("password")
    @classmethod
    def _pw(cls, v: str | None) -> str | None:
        return None if v is None else _check_password(v)


class MembershipOut(BaseModel):
    tenant_id: uuid.UUID
    tenant_name: str
    is_demo: bool = False
    role: str
    permissions: list[str]


class MeOut(ORMModel):
    id: uuid.UUID
    email: str
    full_name: str
    phone: str | None
    is_superadmin: bool
    email_verified: bool
    last_login_at: datetime | None
    memberships: list[MembershipOut]
