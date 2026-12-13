"""Importación de obligaciones desde Excel o CSV (vista previa y confirmación)."""

import uuid

from fastapi import APIRouter, Depends, File, Response, UploadFile

from app.api.deps import TenantContext, request_meta, require
from app.core.errors import AppError
from app.schemas.importing import ConfirmIn, ImportJobOut, ImportPreview
from app.security.rbac import Perm
from app.services import import_service as svc
from app.services import user_service
from app.services.context import RequestMeta
from app.services.obligation_service import Ctx

router = APIRouter(prefix="/imports", tags=["importación"])

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _ctx(tc: TenantContext, meta: RequestMeta | None = None) -> Ctx:
    return Ctx(tc.db, tc.tenant, tc.user.id, meta)


def _preview(ctx: Ctx, job) -> ImportPreview:
    sub = user_service.current_subscription(ctx.db, ctx.tenant_id)
    return ImportPreview(
        **ImportJobOut.model_validate(job).model_dump(),
        rows=job.rows,
        plan_limit=sub.plan.max_obligations,
        active_obligations=svc.active_count(ctx),
    )


@router.get("/template.xlsx", response_class=Response, summary="Plantilla de Excel con listas de la organización")
def template(tc: TenantContext = Depends(require(Perm.IMPORT))):
    return Response(
        content=svc.template(_ctx(tc)),
        media_type=XLSX,
        headers={"Content-Disposition": 'attachment; filename="plantilla-vence360.xlsx"'},
    )


@router.post("", response_model=ImportPreview, status_code=201)
async def upload(file: UploadFile = File(...), tc: TenantContext = Depends(require(Perm.IMPORT))):
    """Valida el archivo y devuelve la vista previa por fila. No crea obligaciones."""
    content = await file.read(svc.MAX_BYTES + 1)
    if len(content) > svc.MAX_BYTES:
        raise AppError("El archivo supera el máximo de 2 MB", code="file_too_large")
    ctx = _ctx(tc)
    return _preview(ctx, svc.preview(ctx, file.filename or "archivo", content))


@router.get("", response_model=list[ImportJobOut])
def history(tc: TenantContext = Depends(require(Perm.IMPORT))):
    return svc.history(_ctx(tc))


@router.get("/{job_id}", response_model=ImportPreview)
def get(job_id: uuid.UUID, tc: TenantContext = Depends(require(Perm.IMPORT))):
    ctx = _ctx(tc)
    return _preview(ctx, svc.get_job(ctx, job_id))


@router.post("/{job_id}/confirm", response_model=ImportPreview)
def confirm(
    job_id: uuid.UUID,
    data: ConfirmIn,
    tc: TenantContext = Depends(require(Perm.IMPORT)),
    meta: RequestMeta = Depends(request_meta),
):
    """Crea las filas válidas (y las duplicadas si se pide). Las filas con errores se omiten."""
    ctx = _ctx(tc, meta)
    return _preview(ctx, svc.confirm(ctx, job_id, data.include_duplicates))


@router.post("/{job_id}/cancel", response_model=ImportJobOut)
def cancel(job_id: uuid.UUID, tc: TenantContext = Depends(require(Perm.IMPORT))):
    return svc.cancel(_ctx(tc), job_id)
