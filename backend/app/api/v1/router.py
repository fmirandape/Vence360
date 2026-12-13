from fastapi import APIRouter

from app.api.v1 import admin, audit, auth, health, public, tenants, users

api_router = APIRouter()
for module in (health, public, auth, tenants, users, audit, admin):
    api_router.include_router(module.router)
