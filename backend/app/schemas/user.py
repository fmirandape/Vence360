import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from app.security.rbac import Role


class MemberOut(BaseModel):
    membership_id: uuid.UUID
    user_id: uuid.UUID
    email: str
    full_name: str
    role: str
    status: str
    last_login_at: datetime | None
    created_at: datetime


class InviteRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=160)
    role: Role


class MemberUpdate(BaseModel):
    role: Role | None = None
    status: str | None = Field(default=None, pattern="^(active|disabled)$")
