import uuid
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import TenantContext, request_meta, require
from app.schemas.common import Page
from app.schemas.obligation import (
    BulkAction,
    BulkResult,
    CommentIn,
    CommentOut,
    HistoryOut,
    LifecycleAction,
    ObligationCreate,
    ObligationOut,
    ObligationSummary,
    ObligationUpdate,
)
from app.schemas.renewal import RenewalIn, RenewalOut, RenewalSuggestion
from app.security.rbac import Perm
from app.services import audit_service, renewal_service
from app.services import obligation_service as svc
from app.services.context import RequestMeta

router = APIRouter(prefix="/obligations", tags=["obligaciones"])

Status = Literal["vigente", "proximo", "alerta", "critico", "vencido", "inactivo"]


def _ctx(tc: TenantContext, meta: RequestMeta | None = None) -> svc.Ctx:
    return svc.Ctx(tc.db, tc.tenant, tc.user.id, meta)


class Filters:
    def __init__(
        self,
        q: str | None = Query(
            default=None, max_length=100, description="Busca en nombre, código, proveedor y etiquetas"
        ),
        status_: list[Status] | None = Query(default=None, alias="status"),
        lifecycle: Literal["activa", "archivada", "cancelada", "todas"] = "activa",
        category_id: uuid.UUID | None = None,
        location_id: uuid.UUID | None = None,
        department_id: uuid.UUID | None = None,
        owner_id: uuid.UUID | None = None,
        unassigned: bool = False,
        criticality: Literal["baja", "media", "alta", "critica"] | None = None,
        due_from: date | None = None,
        due_to: date | None = None,
        tag: str | None = Query(default=None, max_length=40),
    ):
        self.kwargs = dict(
            q=q,
            statuses=status_,
            lifecycle=None if lifecycle == "todas" else lifecycle,
            category_id=category_id,
            location_id=location_id,
            department_id=department_id,
            owner_id=owner_id,
            unassigned=unassigned,
            criticality=criticality,
            due_from=due_from,
            due_to=due_to,
            tag=tag,
        )


@router.get("", response_model=Page[ObligationOut])
def list_obligations(
    f: Filters = Depends(),
    sort: Literal["due_date", "name", "created_at", "criticality", "status"] = "due_date",
    order: Literal["asc", "desc"] = "asc",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    tc: TenantContext = Depends(require(Perm.OBLIGATIONS_READ)),
):
    ctx = _ctx(tc)
    rows, total = svc.paginate(ctx, svc.build_query(ctx, **f.kwargs), sort, order, page, page_size)
    today = ctx.today
    return Page(items=[svc.to_out(o, today) for o in rows], total=total, page=page, page_size=page_size)


@router.get("/summary", response_model=ObligationSummary)
def summary(tc: TenantContext = Depends(require(Perm.OBLIGATIONS_READ))):
    by_status = svc.status_summary(_ctx(tc))
    return ObligationSummary(total=sum(by_status.values()), by_status=by_status)


@router.get("/export.csv", response_class=Response, summary="Exporta a CSV (protegido contra inyección de fórmulas)")
def export(
    f: Filters = Depends(),
    tc: TenantContext = Depends(require(Perm.EXPORT)),
    meta: RequestMeta = Depends(request_meta),
):
    ctx = _ctx(tc, meta)
    rows, total = svc.paginate(ctx, svc.build_query(ctx, **f.kwargs), "due_date", "asc", 1, 5000)
    body = svc.export_csv(ctx, rows)
    audit_service.record(
        tc.db,
        "obligation.exported",
        tenant_id=tc.tenant_id,
        user_id=tc.user.id,
        entity_type="obligation",
        after={"rows": len(rows), "format": "csv"},
        meta=meta,
    )
    tc.db.commit()
    filename = f"vence360-obligaciones-{ctx.today.isoformat()}.csv"
    return Response(
        body,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("", response_model=ObligationOut, status_code=status.HTTP_201_CREATED)
def create(
    data: ObligationCreate,
    tc: TenantContext = Depends(require(Perm.OBLIGATIONS_WRITE)),
    meta: RequestMeta = Depends(request_meta),
):
    ctx = _ctx(tc, meta)
    return svc.to_out(svc.create(ctx, data), ctx.today)


@router.post(
    "/bulk", response_model=BulkResult, summary="Operaciones masivas: archivar, asignar responsable o categoría"
)
def bulk(
    data: BulkAction,
    tc: TenantContext = Depends(require(Perm.OBLIGATIONS_WRITE)),
    meta: RequestMeta = Depends(request_meta),
):
    return BulkResult(updated=svc.bulk(_ctx(tc, meta), data))


@router.get("/{obligation_id}", response_model=ObligationOut)
def detail(obligation_id: uuid.UUID, tc: TenantContext = Depends(require(Perm.OBLIGATIONS_READ))):
    ctx = _ctx(tc)
    return svc.to_out(svc.get(ctx, obligation_id), ctx.today)


@router.patch("/{obligation_id}", response_model=ObligationOut)
def update(
    obligation_id: uuid.UUID,
    data: ObligationUpdate,
    tc: TenantContext = Depends(require(Perm.OBLIGATIONS_WRITE)),
    meta: RequestMeta = Depends(request_meta),
):
    ctx = _ctx(tc, meta)
    return svc.to_out(svc.update(ctx, obligation_id, data), ctx.today)


@router.delete("/{obligation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete(
    obligation_id: uuid.UUID,
    tc: TenantContext = Depends(require(Perm.OBLIGATIONS_DELETE)),
    meta: RequestMeta = Depends(request_meta),
):
    svc.delete(_ctx(tc, meta), obligation_id)


@router.post("/{obligation_id}/duplicate", response_model=ObligationOut, status_code=status.HTTP_201_CREATED)
def duplicate(
    obligation_id: uuid.UUID,
    tc: TenantContext = Depends(require(Perm.OBLIGATIONS_WRITE)),
    meta: RequestMeta = Depends(request_meta),
):
    ctx = _ctx(tc, meta)
    return svc.to_out(svc.duplicate(ctx, obligation_id), ctx.today)


def _lifecycle_endpoint(path: str, target: str, summary: str):
    @router.post(f"/{{obligation_id}}/{path}", response_model=ObligationOut, summary=summary, name=path)
    def _endpoint(
        obligation_id: uuid.UUID,
        data: LifecycleAction | None = None,
        tc: TenantContext = Depends(require(Perm.OBLIGATIONS_WRITE)),
        meta: RequestMeta = Depends(request_meta),
    ):
        ctx = _ctx(tc, meta)
        return svc.to_out(svc.change_lifecycle(ctx, obligation_id, target, data.reason if data else None), ctx.today)


_lifecycle_endpoint("archive", "archivada", "Archivar")
_lifecycle_endpoint("cancel", "cancelada", "Cancelar")
_lifecycle_endpoint("restore", "activa", "Restaurar a activa")


@router.get("/{obligation_id}/history", response_model=list[HistoryOut])
def history(obligation_id: uuid.UUID, tc: TenantContext = Depends(require(Perm.OBLIGATIONS_READ))):
    return svc.history(_ctx(tc), obligation_id)


@router.get("/{obligation_id}/comments", response_model=list[CommentOut])
def list_comments(obligation_id: uuid.UUID, tc: TenantContext = Depends(require(Perm.OBLIGATIONS_READ))):
    return svc.comments(_ctx(tc), obligation_id)


@router.post("/{obligation_id}/comments", response_model=CommentOut, status_code=status.HTTP_201_CREATED)
def add_comment(
    obligation_id: uuid.UUID,
    data: CommentIn,
    tc: TenantContext = Depends(require(Perm.OBLIGATIONS_WRITE)),
    meta: RequestMeta = Depends(request_meta),
):
    return svc.add_comment(_ctx(tc, meta), obligation_id, data.body)


@router.get("/{obligation_id}/renewals", response_model=list[RenewalOut])
def list_renewals(obligation_id: uuid.UUID, tc: TenantContext = Depends(require(Perm.OBLIGATIONS_READ))):
    return renewal_service.for_obligation(_ctx(tc), obligation_id)


@router.get("/{obligation_id}/renewal-suggestion", response_model=RenewalSuggestion)
def renewal_suggestion(obligation_id: uuid.UUID, tc: TenantContext = Depends(require(Perm.OBLIGATIONS_READ))):
    """Siguiente vencimiento según la periodicidad (no aplica a obligaciones de única vez)."""
    return renewal_service.suggestion(_ctx(tc), obligation_id)


@router.post("/{obligation_id}/renew", response_model=ObligationOut)
def renew(
    obligation_id: uuid.UUID,
    data: RenewalIn,
    tc: TenantContext = Depends(require(Perm.RENEWALS_WRITE)),
    meta: RequestMeta = Depends(request_meta),
):
    """Registra la renovación: conserva el vencimiento anterior y recalcula estado y alertas."""
    ctx = _ctx(tc, meta)
    renewal_service.renew(ctx, obligation_id, data)
    return svc.to_out(svc.get(ctx, obligation_id), ctx.today)
