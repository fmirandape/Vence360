"""Importación de obligaciones desde Excel (.xlsx) o CSV en dos pasos.

1. `preview`: lee el archivo, valida cada fila con las mismas reglas del formulario y guarda el
   resultado (válida, con errores o duplicada) en `import_jobs`. No crea nada.
2. `confirm`: crea en una sola transacción las filas válidas (y, si se pide, las duplicadas).
   Las filas con errores se omiten: es una importación parcial.

Seguridad: solo .xlsx y .csv, máximo 2 MB y 1.000 filas; openpyxl en modo solo lectura y con
defusedxml instalado (protege contra XML malicioso). Las fórmulas no se evalúan (se leen los
valores guardados) y los textos se guardan tal cual; la exportación CSV ya neutraliza fórmulas.
"""

import copy
import csv
import io
import re
import unicodedata
import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm.attributes import flag_modified

from app.core.errors import AppError, ConflictError, NotFoundError
from app.models import Category, Department, ImportJob, Location, Obligation, TenantMembership, User
from app.schemas.obligation import ObligationCreate
from app.services import audit_service
from app.services.obligation_service import Ctx, _check_plan_limit, _record_transition, _refresh_status

MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 1000
JOB_TTL = timedelta(hours=24)

# (clave, encabezado de la plantilla, obligatorio)
COLUMNS: list[tuple[str, str, bool]] = [
    ("name", "Nombre", True),
    ("category", "Categoría", True),
    ("due_date", "Fecha de vencimiento", True),
    ("code", "Código interno", False),
    ("subcategory", "Subcategoría", False),
    ("location", "Sede", False),
    ("department", "Área", False),
    ("owner", "Responsable (correo)", False),
    ("backup_owner", "Suplente (correo)", False),
    ("provider", "Proveedor", False),
    ("start_date", "Fecha de inicio", False),
    ("periodicity", "Periodicidad", False),
    ("custom_interval_days", "Cada cuántos días (personalizada)", False),
    ("criticality", "Criticidad", False),
    ("estimated_value", "Valor estimado", False),
    ("currency", "Moneda", False),
    ("tags", "Etiquetas (separadas por coma)", False),
    ("description", "Descripción", False),
    ("consequences", "Consecuencias del incumplimiento", False),
    ("notes", "Observaciones", False),
]
LABELS = {k: h for k, h, _ in COLUMNS}

PERIODICITIES = {
    "unica": "Única",
    "semanal": "Semanal",
    "mensual": "Mensual",
    "bimestral": "Bimestral",
    "trimestral": "Trimestral",
    "semestral": "Semestral",
    "anual": "Anual",
    "bienal": "Bienal",
    "personalizada": "Personalizada",
}
CRITICALITIES = {"baja": "Baja", "media": "Media", "alta": "Alta", "critica": "Crítica"}

PYDANTIC_MESSAGES = {
    "string_too_short": "es demasiado corto",
    "string_too_long": "es demasiado largo",
    "greater_than_equal": "debe ser mayor o igual a {ge}",
    "less_than_equal": "debe ser menor o igual a {le}",
    "string_pattern_mismatch": "tiene un formato inválido",
    "decimal_max_digits": "tiene demasiados dígitos",
    "decimal_max_places": "tiene demasiados decimales",
    "missing": "es obligatorio",
}


def norm(value: str) -> str:
    """Compara textos sin mayúsculas, tildes ni espacios sobrantes."""
    v = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", v).strip().casefold()


HEADER_KEYS = (
    {norm(h): k for k, h, _ in COLUMNS}
    | {norm(k): k for k, _, _ in COLUMNS}
    | {
        "responsable": "owner",
        "suplente": "backup_owner",
        "codigo": "code",
        "vencimiento": "due_date",
        "etiquetas": "tags",
        "valor": "estimated_value",
    }
)


def _header_key(h) -> str | None:
    if h is None:
        return None
    text = norm(str(h)).replace("*", "").strip()
    return HEADER_KEYS.get(text)


# --------------------------------------------------------------------------- lectura de archivos


def _read_rows(filename: str, content: bytes) -> list[tuple[int, dict]]:
    if len(content) > MAX_BYTES:
        raise AppError("El archivo supera el máximo de 2 MB", code="file_too_large")
    name = filename.lower()
    if name.endswith(".xlsx"):
        try:
            wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        except Exception as exc:
            raise AppError("No pudimos leer el archivo de Excel. Usa la plantilla .xlsx.", code="invalid_file") from exc
        ws = wb["Obligaciones"] if "Obligaciones" in wb.sheetnames else wb.worksheets[0]
        raw = ws.iter_rows(values_only=True, max_row=MAX_ROWS + 2)
    elif name.endswith(".csv"):
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = content.decode("latin-1")
        delimiter = ";" if text.split("\n", 1)[0].count(";") >= text.split("\n", 1)[0].count(",") else ","
        raw = csv.reader(io.StringIO(text), delimiter=delimiter)
    else:
        raise AppError("Formato no permitido. Sube un archivo .xlsx o .csv", code="invalid_file")

    rows = iter(raw)
    header = next(rows, None)
    if not header:
        raise AppError("El archivo está vacío", code="empty_file")
    keys = [_header_key(h) for h in header]
    missing = [LABELS[k] for k, _, req in COLUMNS if req and k not in keys]
    if missing:
        raise AppError(
            f"Faltan columnas obligatorias: {', '.join(missing)}. Descarga la plantilla para ver el formato.",
            code="missing_columns",
        )
    out: list[tuple[int, dict]] = []
    for idx, values in enumerate(rows, start=2):
        data = {k: v for k, v in zip(keys, values, strict=False) if k}
        if all(v is None or (isinstance(v, str) and not v.strip()) for v in data.values()):
            continue
        if len(out) >= MAX_ROWS:
            raise AppError(f"El archivo supera el máximo de {MAX_ROWS} filas", code="too_many_rows")
        out.append((idx, data))
    if not out:
        raise AppError("El archivo no tiene filas con datos", code="empty_file")
    return out


# --------------------------------------------------------------------------- conversión de valores


def _text(v) -> str | None:
    if v is None:
        return None
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    s = str(v).strip()
    return s or None


def _date(v) -> date:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = _text(v)
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(s, fmt).date()
        except (TypeError, ValueError):
            continue
    raise ValueError("no es una fecha válida (usa dd/mm/aaaa)")


def _decimal(v) -> Decimal:
    if isinstance(v, int | float | Decimal):
        return Decimal(str(v))
    s = re.sub(r"[\s$]|COP", "", _text(v) or "")
    # Formato colombiano: 1.500.000,50; también se acepta 1500000.50
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    elif s.count(".") > 1 or re.fullmatch(r"\d{1,3}(\.\d{3})+", s):
        s = s.replace(".", "")
    try:
        return Decimal(s)
    except InvalidOperation as exc:
        raise ValueError("no es un número válido") from exc


def _choice(v, options: dict[str, str]) -> str:
    s = norm(_text(v) or "")
    for code, label in options.items():
        if s in (code, norm(label)):
            return code
    raise ValueError(f"debe ser uno de: {', '.join(options.values())}")


class _Lookups:
    def __init__(self, ctx: Ctx):
        db, tid = ctx.db, ctx.tenant_id

        def by_name(model):
            return {
                norm(n): i
                for i, n in db.execute(
                    select(model.id, model.name).where(model.tenant_id == tid, model.is_active.is_(True))
                ).all()
            }

        self.categories = by_name(Category)
        self.locations = by_name(Location)
        self.departments = by_name(Department)
        self.members = {
            e.casefold(): uid
            for uid, e in db.execute(
                select(User.id, User.email)
                .join(TenantMembership, TenantMembership.user_id == User.id)
                .where(TenantMembership.tenant_id == tid, TenantMembership.status == "active")
            ).all()
        }
        self.codes = {
            norm(c)
            for c in db.scalars(
                select(Obligation.code).where(
                    Obligation.tenant_id == tid, Obligation.code.is_not(None), Obligation.deleted_at.is_(None)
                )
            )
        }
        self.existing = {
            (norm(n), d)
            for n, d in db.execute(
                select(Obligation.name, Obligation.due_date).where(
                    Obligation.tenant_id == tid, Obligation.lifecycle == "activa", Obligation.deleted_at.is_(None)
                )
            ).all()
        }


def _convert(raw: dict, lk: _Lookups) -> tuple[dict, list[str]]:
    """Convierte una fila del archivo a los campos de ObligationCreate."""
    errors: list[str] = []
    out: dict = {}

    def run(key: str, fn):
        v = raw.get(key)
        if v is None or (isinstance(v, str) and not v.strip()):
            return
        try:
            result = fn(v)
            if result is not None:
                out.update(result if isinstance(result, dict) else {key: result})
        except ValueError as exc:
            errors.append(f"{LABELS[key]}: {exc}")

    def ref(table: dict, field: str, what: str):
        def _f(v):
            found = table.get(norm(_text(v)))
            if found is None:
                raise ValueError(f"no existe {what} «{_text(v)}» en tu organización")
            return {field: str(found)}

        return _f

    def person(field: str):
        def _f(v):
            uid = lk.members.get((_text(v) or "").casefold())
            if uid is None:
                raise ValueError(f"«{_text(v)}» no es un usuario activo de tu organización")
            return {field: str(uid)}

        return _f

    for key in ("name", "code", "subcategory", "provider", "description", "consequences", "notes"):
        run(key, _text)
    run("category", ref(lk.categories, "category_id", "la categoría"))
    run("location", ref(lk.locations, "location_id", "la sede"))
    run("department", ref(lk.departments, "department_id", "el área"))
    run("owner", person("owner_id"))
    run("backup_owner", person("backup_owner_id"))
    run("due_date", lambda v: _date(v).isoformat())
    run("start_date", lambda v: _date(v).isoformat())
    run("periodicity", lambda v: _choice(v, PERIODICITIES))
    run("criticality", lambda v: _choice(v, CRITICALITIES))
    run("custom_interval_days", lambda v: int(_decimal(v)))
    run("estimated_value", lambda v: str(_decimal(v)))
    run("currency", lambda v: (_text(v) or "").upper())
    run("tags", lambda v: [t.strip() for t in str(v).split(",") if t.strip()])

    for key, _, required in COLUMNS:
        if required and key not in raw or (required and _text(raw.get(key)) is None):
            msg = f"{LABELS[key]}: es obligatorio"
            if msg not in errors:
                errors.append(msg)
    return out, errors


def _schema_errors(exc: ValidationError) -> list[str]:
    field_labels = {
        "name": "Nombre",
        "code": "Código interno",
        "tags": "Etiquetas",
        "estimated_value": "Valor estimado",
        "currency": "Moneda",
        "custom_interval_days": "Cada cuántos días (personalizada)",
        "description": "Descripción",
        "notes": "Observaciones",
        "provider": "Proveedor",
        "subcategory": "Subcategoría",
        "consequences": "Consecuencias del incumplimiento",
    }
    out = []
    for e in exc.errors():
        field = e["loc"][0] if e["loc"] else None
        label = field_labels.get(field, "Fila")
        template = PYDANTIC_MESSAGES.get(e["type"])
        if template:
            msg = template.format(**(e.get("ctx") or {}))
        else:
            msg = str(e["msg"]).removeprefix("Value error, ")
        out.append(f"{label}: {msg}" if field else msg)
    return out


# --------------------------------------------------------------------------- flujo


def preview(ctx: Ctx, filename: str, content: bytes) -> ImportJob:
    rows = _read_rows(filename, content)
    lk = _Lookups(ctx)
    seen_codes: set[str] = set()
    seen_keys: set[tuple[str, date]] = set()
    result = []
    for row_number, raw in rows:
        data, errors = _convert(raw, lk)
        if not errors:
            try:
                ObligationCreate(**data)
            except ValidationError as exc:
                errors.extend(_schema_errors(exc))
        status = "error" if errors else "valid"
        if not errors:
            code = norm(data["code"]) if data.get("code") else None
            if code and (code in lk.codes or code in seen_codes):
                errors.append(f"Código interno: «{data['code']}» ya existe")
                status = "error"
            key = (norm(data["name"]), date.fromisoformat(data["due_date"]))
            if status == "valid" and (key in lk.existing or key in seen_keys):
                status = "duplicate"
                errors.append("Ya existe una obligación activa con el mismo nombre y vencimiento")
            if code:
                seen_codes.add(code)
            seen_keys.add(key)
        result.append(
            {
                "row": row_number,
                "status": status,
                "errors": errors,
                "name": _text(raw.get("name")),
                "due_date": data.get("due_date"),
                "category": _text(raw.get("category")),
                "data": data if status != "error" else None,
            }
        )

    job = ImportJob(
        tenant_id=ctx.tenant_id,
        created_by=ctx.user_id,
        filename=filename[-200:],
        status="preview",
        total_rows=len(result),
        valid_rows=sum(r["status"] == "valid" for r in result),
        error_rows=sum(r["status"] == "error" for r in result),
        duplicate_rows=sum(r["status"] == "duplicate" for r in result),
        rows=result,
    )
    ctx.db.add(job)
    ctx.db.commit()
    return job


def get_job(ctx: Ctx, job_id: uuid.UUID) -> ImportJob:
    job = ctx.db.scalar(select(ImportJob).where(ImportJob.id == job_id, ImportJob.tenant_id == ctx.tenant_id))
    if job is None:
        raise NotFoundError("No encontramos la importación")
    return job


def confirm(ctx: Ctx, job_id: uuid.UUID, include_duplicates: bool) -> ImportJob:
    job = get_job(ctx, job_id)
    if job.status != "preview":
        raise ConflictError("Esta importación ya fue procesada", code="already_processed")
    if datetime.now(UTC) - job.created_at > JOB_TTL:
        raise ConflictError("La vista previa venció. Sube el archivo de nuevo.", code="preview_expired")
    accepted = {"valid", "duplicate"} if include_duplicates else {"valid"}
    selected = [r for r in job.rows if r["status"] in accepted and r.get("data")]
    if not selected:
        raise AppError("No hay filas válidas para importar", code="nothing_to_import")
    _check_plan_limit(ctx, adding=len(selected))

    # Revalida referencias por si los catálogos o los usuarios cambiaron desde la vista previa
    lk = _Lookups(ctx)
    valid_ids = {
        "category_id": {str(i) for i in lk.categories.values()},
        "location_id": {str(i) for i in lk.locations.values()},
        "department_id": {str(i) for i in lk.departments.values()},
        "owner_id": {str(i) for i in lk.members.values()},
        "backup_owner_id": {str(i) for i in lk.members.values()},
    }
    rows = copy.deepcopy(job.rows)
    wanted = {r["row"] for r in selected}
    created = 0
    for r in rows:
        if r["row"] not in wanted:
            continue
        data = r["data"]
        stale = [
            LABELS.get(f.removesuffix("_id"), f) for f, ids in valid_ids.items() if data.get(f) and data[f] not in ids
        ]
        code = norm(data["code"]) if data.get("code") else None
        if stale or (code and code in lk.codes):
            r["status"] = "error"
            r["errors"] = [f"Cambió desde la vista previa: {', '.join(stale) or 'Código interno'}"]
            continue
        values = ObligationCreate(**data).model_dump()
        o = Obligation(
            tenant_id=ctx.tenant_id, created_by=ctx.user_id, updated_by=ctx.user_id, lifecycle="activa", **values
        )
        _refresh_status(ctx, o)
        ctx.db.add(o)
        ctx.db.flush()
        _record_transition(ctx, o, None, None, "Importación")
        if code:
            lk.codes.add(code)
        r["status"], r["obligation_id"] = "imported", str(o.id)
        created += 1

    job.rows = rows
    flag_modified(job, "rows")
    job.status = "completed"
    job.imported_rows = created
    job.completed_at = datetime.now(UTC)
    audit_service.record(
        ctx.db,
        "obligations.imported",
        tenant_id=ctx.tenant_id,
        user_id=ctx.user_id,
        entity_type="import_job",
        entity_id=job.id,
        after={
            "filename": job.filename,
            "imported": created,
            "errors": job.error_rows,
            "duplicates": job.duplicate_rows,
            "duplicates_included": include_duplicates,
        },
        meta=ctx.meta,
    )
    ctx.db.commit()
    return job


def cancel(ctx: Ctx, job_id: uuid.UUID) -> ImportJob:
    job = get_job(ctx, job_id)
    if job.status != "preview":
        raise ConflictError("Esta importación ya fue procesada", code="already_processed")
    job.status = "canceled"
    ctx.db.commit()
    return job


def history(ctx: Ctx, limit: int = 20) -> list[ImportJob]:
    return list(
        ctx.db.scalars(
            select(ImportJob)
            .where(ImportJob.tenant_id == ctx.tenant_id)
            .order_by(ImportJob.created_at.desc())
            .limit(limit)
        )
    )


def active_count(ctx: Ctx) -> int:
    return ctx.db.scalar(
        select(func.count())
        .select_from(Obligation)
        .where(Obligation.tenant_id == ctx.tenant_id, Obligation.lifecycle == "activa", Obligation.deleted_at.is_(None))
    )


# --------------------------------------------------------------------------- plantilla


def template(ctx: Ctx) -> bytes:
    lk = _Lookups(ctx)
    db, tid = ctx.db, ctx.tenant_id

    def names(model) -> list[str]:
        return list(
            db.scalars(select(model.name).where(model.tenant_id == tid, model.is_active.is_(True)).order_by(model.name))
        )

    wb = Workbook()
    ws = wb.active
    ws.title = "Obligaciones"
    headers = [f"{h} *" if req else h for _, h, req in COLUMNS]
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="0B2545")
    example = {
        "name": "Póliza todo riesgo sede principal (ejemplo, bórrala)",
        "category": "Pólizas" if "polizas" in lk.categories else (names(Category) or [""])[0],
        "due_date": "31/12/2027",
        "code": "EJEMPLO-001",
        "periodicity": "Anual",
        "criticality": "Alta",
        "estimated_value": 1500000,
        "currency": "COP",
        "tags": "seguros, sede",
    }
    ws.append([example.get(k) for k, _, _ in COLUMNS])
    for i, (_, h, _) in enumerate(COLUMNS, start=1):
        ws.column_dimensions[ws.cell(1, i).column_letter].width = max(14, min(len(h) + 4, 38))
    ws.freeze_panes = "A2"

    lists = wb.create_sheet("Listas")
    columns = {
        "Categorías": names(Category),
        "Sedes": names(Location),
        "Áreas": names(Department),
        "Periodicidad": list(PERIODICITIES.values()),
        "Criticidad": list(CRITICALITIES.values()),
    }
    for col, (title, values) in enumerate(columns.items(), start=1):
        lists.cell(1, col, title).font = Font(bold=True)
        for r, v in enumerate(values, start=2):
            lists.cell(r, col, v)
        lists.column_dimensions[lists.cell(1, col).column_letter].width = 28

    def dropdown(key: str, list_col: str, count: int):
        if not count:
            return
        idx = [k for k, _, _ in COLUMNS].index(key) + 1
        letter = ws.cell(1, idx).column_letter
        dv = DataValidation(type="list", formula1=f"=Listas!${list_col}$2:${list_col}${count + 1}", allow_blank=True)
        dv.error = "Elige un valor de la lista"
        ws.add_data_validation(dv)
        dv.add(f"{letter}2:{letter}{MAX_ROWS + 1}")

    dropdown("category", "A", len(columns["Categorías"]))
    dropdown("location", "B", len(columns["Sedes"]))
    dropdown("department", "C", len(columns["Áreas"]))
    dropdown("periodicity", "D", len(PERIODICITIES))
    dropdown("criticality", "E", len(CRITICALITIES))

    help_ws = wb.create_sheet("Instrucciones")
    for line in [
        "Cómo usar esta plantilla",
        "1. Llena una fila por obligación en la hoja «Obligaciones». Las columnas con * son obligatorias.",
        "2. Fechas en formato dd/mm/aaaa. Valores en pesos sin símbolos (ej. 1500000).",
        "3. Categoría, sede y área deben existir en Vence360 (ver hoja «Listas»).",
        "4. Responsable y suplente: correo de un usuario activo de tu organización.",
        "5. Antes de importar verás una vista previa con los errores de cada fila; nada se crea hasta que confirmes.",
        "6. Borra la fila de ejemplo antes de subir el archivo.",
    ]:
        help_ws.append([line])
    help_ws["A1"].font = Font(bold=True, size=13)
    help_ws.column_dimensions["A"].width = 110

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
