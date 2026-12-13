from fastapi import APIRouter

from app.api.v1 import (
    admin,
    audit,
    auth,
    catalogs,
    dashboard,
    health,
    imports,
    notifications,
    obligations,
    public,
    tenants,
    users,
)

api_router = APIRouter()
for module in (health, public, auth, tenants, users, audit, admin, obligations, notifications, dashboard, imports):
    api_router.include_router(module.router)
for catalog_router in (catalogs.categories, catalogs.locations, catalogs.departments):
    api_router.include_router(catalog_router)
