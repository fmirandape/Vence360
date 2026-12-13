import uuid

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import TenantContext, request_meta, require
from app.schemas.catalog import CatalogIn, CatalogOut, CatalogUpdate
from app.security.rbac import Perm
from app.services import catalog_service
from app.services.context import RequestMeta


def build_router(kind: str, tag: str) -> APIRouter:
    model, label = catalog_service.KINDS[kind]
    router = APIRouter(prefix=f"/{kind}", tags=[tag])

    @router.get("", response_model=list[CatalogOut], name=f"list_{kind}")
    def list_items(
        include_inactive: bool = Query(default=False), ctx: TenantContext = Depends(require(Perm.OBLIGATIONS_READ))
    ):
        return catalog_service.list_items(ctx.db, ctx.tenant_id, model, include_inactive)

    @router.post("", response_model=CatalogOut, status_code=status.HTTP_201_CREATED, name=f"create_{kind}")
    def create_item(
        data: CatalogIn,
        ctx: TenantContext = Depends(require(Perm.CATALOG_MANAGE)),
        meta: RequestMeta = Depends(request_meta),
    ):
        return catalog_service.create_item(ctx.db, ctx.tenant_id, ctx.user.id, model, label, data, meta)

    @router.patch("/{item_id}", response_model=CatalogOut, name=f"update_{kind}")
    def update_item(
        item_id: uuid.UUID,
        data: CatalogUpdate,
        ctx: TenantContext = Depends(require(Perm.CATALOG_MANAGE)),
        meta: RequestMeta = Depends(request_meta),
    ):
        return catalog_service.update_item(ctx.db, ctx.tenant_id, ctx.user.id, model, label, item_id, data, meta)

    return router


categories = build_router("categories", "categorías")
locations = build_router("locations", "sedes")
departments = build_router("departments", "áreas")
