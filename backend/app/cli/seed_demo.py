"""Crea la organización de demostración "Empresa Demo SAS" con 50 obligaciones ficticias.

Uso (dentro del contenedor del backend):

    python -m app.cli.seed_demo            # crea la demo si no existe (idempotente)
    python -m app.cli.seed_demo --reset    # borra SOLO la organización demo y la vuelve a crear

La contraseña de las cuentas de ejemplo se toma de DEMO_PASSWORD; si no está definida se
genera una aleatoria y se imprime una sola vez. Nunca se guarda en el repositorio.

Todo es ficticio: los correos usan el dominio reservado `.example` (RFC 2606), que no
existe, y la organización queda marcada `is_demo`, así que el motor solo crea avisos
internos y no envía correos ni invitaciones.
"""

import argparse
import os
import secrets
import sys
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.db import SessionLocal, set_tenant_context, set_user_context
from app.models import (
    Category,
    Department,
    Location,
    Obligation,
    ObligationComment,
    ObligationRenewal,
    ObligationStatusHistory,
    Plan,
    Subscription,
    Tenant,
    TenantMembership,
    TenantSettings,
    User,
)
from app.security.passwords import hash_password, password_problems
from app.services import audit_service, catalog_service
from app.services.expiry import Thresholds, compute_status, today_in
from app.services.notification_engine import process_tenant
from app.services.periodicity import MONTHS, add_months

DEMO_SLUG = "empresa-demo"
DEMO_NAME = "Empresa Demo SAS"
DEMO_DOMAIN = "empresademo.example"

USERS = [
    ("admin", "Laura Gómez", "admin"),
    ("gestion", "Andrés Rojas", "gestor"),
    ("consulta", "Camila Torres", "consulta"),
    ("auditoria", "Julián Herrera", "auditor"),
]
LOCATIONS = [
    ("Sede Bogotá", "Bogotá", "Calle 100 # 10-20 (ficticia)"),
    ("Sede Medellín", "Medellín", "Carrera 43A # 1-50 (ficticia)"),
    ("Sede Barranquilla", "Barranquilla", "Calle 72 # 50-10 (ficticia)"),
]
DEPARTMENTS = ["Administración", "Financiera", "Tecnología", "Operaciones", "Talento humano", "Jurídica"]


@dataclass(frozen=True)
class Item:
    name: str
    category: str
    days: int  # días desde hoy hasta el vencimiento
    periodicity: str = "anual"
    criticality: str = "media"
    value: int | None = None
    provider: str | None = None
    location: int | None = 0
    department: str = "Administración"
    owner: str = "gestion"


# 50 obligaciones ficticias; proveedores genéricos inventados (no son marcas reales).
# fmt: off
ITEMS: list[Item] = [
    Item("Renovación de matrícula mercantil", "Obligaciones regulatorias", -12, "anual", "critica", 1_200_000, "Cámara de comercio", 0, "Jurídica", "admin"),
    Item("Póliza de responsabilidad civil", "Pólizas", -5, "anual", "alta", 4_800_000, "Aseguradora Andina (ficticia)", 0, "Financiera"),
    Item("Extintores sede Barranquilla", "Mantenimientos", -18, "anual", "alta", 650_000, "Seguridad Industrial Caribe (ficticia)", 2, "Operaciones"),
    Item("Certificado SSL portal clientes", "Certificados SSL", 2, "anual", "critica", 380_000, "Certificadora Web (ficticia)", None, "Tecnología", "admin"),
    Item("Declaración de retención en la fuente", "Impuestos", 4, "mensual", "critica", None, None, 0, "Financiera"),
    Item("SOAT camioneta de reparto 1", "Documentación vehicular", 6, "anual", "alta", 1_100_000, "Aseguradora Andina (ficticia)", 1, "Operaciones"),
    Item("Licencia antivirus corporativo", "Licencias de software", 7, "anual", "media", 2_400_000, "Software Seguro (ficticio)", None, "Tecnología"),
    Item("Revisión técnico-mecánica camioneta 2", "Documentación vehicular", 10, "anual", "alta", 260_000, "CDA Norte (ficticio)", 0, "Operaciones"),
    Item("Contrato de vigilancia sede Medellín", "Contratos", 12, "anual", "alta", 36_000_000, "Vigilancia Integral (ficticia)", 1, "Administración"),
    Item("Mantenimiento aires acondicionados", "Mantenimientos", 13, "trimestral", "media", 900_000, "Clima Total (ficticio)", 2, "Operaciones"),
    Item("Pago de seguridad social", "Obligaciones laborales", 15, "mensual", "critica", None, None, 0, "Talento humano"),
    Item("Dominio empresademo.example", "Dominios web", 18, "anual", "alta", 90_000, "Registrador Web (ficticio)", None, "Tecnología", "admin"),
    Item("Arrendamiento bodega Medellín", "Arrendamientos", 20, "mensual", "alta", 7_500_000, "Inmobiliaria del Valle (ficticia)", 1, "Administración"),
    Item("Suscripción software contable", "Suscripciones", 22, "mensual", "alta", 350_000, "Contable en Línea (ficticio)", None, "Financiera"),
    Item("Declaración de IVA bimestral", "Impuestos", 25, "bimestral", "critica", None, None, 0, "Financiera"),
    Item("Certificado de bomberos sede Bogotá", "Permisos", 27, "anual", "alta", 300_000, "Bomberos Bogotá", 0, "Operaciones"),
    Item("Póliza de cumplimiento contrato marco", "Pólizas", 29, "unica", "alta", 2_100_000, "Aseguradora Andina (ficticia)", 0, "Jurídica"),
    Item("Servicio de internet dedicado", "Servicios públicos", 30, "mensual", "media", 1_450_000, "Conecta Fibra (ficticio)", 0, "Tecnología"),
    Item("Licencias de ofimática", "Licencias de software", 34, "anual", "media", 5_600_000, "Software Seguro (ficticio)", None, "Tecnología"),
    Item("Calibración de básculas", "Mantenimientos", 40, "semestral", "media", 480_000, "Metrología Andina (ficticia)", 2, "Operaciones"),
    Item("Examen médico ocupacional periódico", "Obligaciones laborales", 45, "anual", "media", 1_800_000, "IPS Salud Laboral (ficticia)", 0, "Talento humano"),
    Item("Contrato de aseo y cafetería", "Contratos", 52, "anual", "media", 28_000_000, "Servicios Limpios (ficticio)", 0, "Administración"),
    Item("Póliza todo riesgo equipos", "Pólizas", 58, "anual", "alta", 3_200_000, "Aseguradora Andina (ficticia)", None, "Financiera"),
    Item("Mantenimiento planta eléctrica", "Mantenimientos", 63, "semestral", "alta", 1_300_000, "Energía Continua (ficticia)", 0, "Operaciones"),
    Item("Certificación ISO 9001 (auditoría de seguimiento)", "Certificaciones", 70, "anual", "alta", 9_000_000, "Ente Certificador (ficticio)", None, "Administración", "admin"),
    Item("Registro sanitario producto A", "Permisos", 78, "bienal", "critica", 5_400_000, "Autoridad sanitaria", 1, "Jurídica"),
    Item("Arrendamiento oficina Bogotá", "Arrendamientos", 85, "anual", "alta", 12_000_000, "Inmobiliaria Capital (ficticia)", 0, "Administración"),
    Item("Seguro de vida grupo", "Seguros", 92, "anual", "media", 6_700_000, "Aseguradora Andina (ficticia)", None, "Talento humano"),
    Item("Revisión de ascensores", "Mantenimientos", 98, "semestral", "alta", 1_100_000, "Elevar Servicios (ficticio)", 0, "Operaciones"),
    Item("Licencia de software de diseño", "Licencias de software", 105, "anual", "baja", 2_900_000, "Creativa Soft (ficticia)", None, "Tecnología"),
    Item("Contrato de soporte de TI", "Contratos", 112, "anual", "media", 18_000_000, "Soporte Total (ficticio)", None, "Tecnología"),
    Item("Certificado SSL intranet", "Certificados SSL", 120, "anual", "media", 250_000, "Certificadora Web (ficticia)", None, "Tecnología"),
    Item("SOAT motocicleta mensajería", "Documentación vehicular", 128, "anual", "media", 450_000, "Aseguradora Andina (ficticia)", 0, "Operaciones"),
    Item("Fumigación sede Barranquilla", "Mantenimientos", 135, "semestral", "baja", 350_000, "Control de Plagas Costa (ficticio)", 2, "Operaciones"),
    Item("Dominio tienda en línea", "Dominios web", 150, "anual", "media", 90_000, "Registrador Web (ficticio)", None, "Tecnología"),
    Item("Renovación certificado de firma digital", "Certificaciones", 160, "anual", "alta", 400_000, "Certificadora Digital (ficticia)", None, "Financiera"),
    Item("Póliza de vehículos", "Seguros", 175, "anual", "alta", 5_900_000, "Aseguradora Andina (ficticia)", 1, "Operaciones"),
    Item("Contrato de mensajería", "Contratos", 190, "anual", "baja", 6_000_000, "Envíos Rápidos (ficticio)", 0, "Administración"),
    Item("Mantenimiento de red eléctrica", "Mantenimientos", 205, "anual", "media", 2_200_000, "Energía Continua (ficticia)", 1, "Operaciones"),
    Item("Licencia ERP", "Licencias de software", 220, "anual", "critica", 24_000_000, "ERP Andino (ficticio)", None, "Tecnología", "admin"),
    Item("Permiso de publicidad exterior", "Permisos", 240, "anual", "baja", 700_000, "Secretaría de ambiente", 0, "Jurídica"),
    Item("Arrendamiento local Barranquilla", "Arrendamientos", 255, "anual", "alta", 9_600_000, "Inmobiliaria Caribe (ficticia)", 2, "Administración"),
    Item("Copias de seguridad en la nube", "Suscripciones", 270, "anual", "alta", 3_100_000, "Nube Segura (ficticia)", None, "Tecnología"),
    Item("Certificación de trabajo en alturas", "Certificaciones", 290, "anual", "alta", 1_500_000, "Centro de Formación (ficticio)", 2, "Talento humano"),
    Item("Declaración de renta persona jurídica", "Impuestos", 300, "anual", "critica", None, None, 0, "Financiera", "admin"),
    Item("Contrato de transporte de carga", "Contratos", 320, "anual", "media", 42_000_000, "Transportes del Norte (ficticio)", 1, "Operaciones"),
    Item("Revisión del sistema contra incendios", "Mantenimientos", 340, "anual", "alta", 1_900_000, "Seguridad Industrial Caribe (ficticia)", 0, "Operaciones"),
    Item("Garantía extendida de servidores", "Contratos", 360, "unica", "media", 7_800_000, "Hardware Pro (ficticio)", None, "Tecnología"),
    Item("Registro de marca", "Obligaciones regulatorias", 385, "unica", "alta", 1_600_000, "Oficina de propiedad industrial", None, "Jurídica", "admin"),
    Item("Renovación de habilitación de transporte", "Permisos", 400, "unica", "critica", 2_500_000, "Ministerio de transporte", 1, "Operaciones"),
]
# fmt: on

# Obligaciones que ya tuvieron renovaciones en el pasado (por índice en ITEMS)
RENEWED = [1, 4, 10, 13, 17, 23, 26, 39]
COMMENTS = {
    0: "Solicitamos los documentos a contabilidad; falta el certificado de existencia.",
    1: "La aseguradora envió la cotización de renovación. Pendiente aprobación de gerencia.",
    3: "El proveedor confirma que la renovación se hace en línea en menos de una hora.",
    8: "Evaluar otra cotización antes de renovar.",
    15: "Programar la visita con anticipación; suelen tardar dos semanas.",
    24: "Auditoría externa agendada de forma tentativa.",
}


def demo_password() -> tuple[str, bool]:
    pw = os.environ.get("DEMO_PASSWORD", "").strip()
    if pw:
        problems = password_problems(pw)
        if problems:
            raise SystemExit(f"DEMO_PASSWORD no cumple la política: {'; '.join(problems)}")
        return pw, False
    return f"Demo-{secrets.token_urlsafe(9)}7", True


def _email(local: str) -> str:
    return f"{local}@{DEMO_DOMAIN}"


def reset_demo(db: Session) -> bool:
    """Borra la organización demo (cascada) y las cuentas que solo pertenecían a ella."""
    tenant = db.scalar(select(Tenant).where(Tenant.slug == DEMO_SLUG))
    if tenant is None:
        return False
    set_tenant_context(db, tenant.id)
    member_ids = db.scalars(select(TenantMembership.user_id).where(TenantMembership.tenant_id == tenant.id)).all()
    db.execute(delete(Tenant).where(Tenant.id == tenant.id))
    db.flush()
    for uid in member_ids:
        set_user_context(db, uid)
        others = db.scalar(select(func.count()).select_from(TenantMembership).where(TenantMembership.user_id == uid))
        if not others:
            db.execute(delete(User).where(User.id == uid))
    db.commit()
    return True


def seed(db: Session, password: str, now: datetime | None = None) -> dict:
    now = now or datetime.now(UTC)
    existing = db.scalar(select(Tenant).where(Tenant.slug == DEMO_SLUG))
    if existing is not None:
        if not existing.is_demo:
            existing.is_demo = True
            db.commit()
        set_tenant_context(db, existing.id)
        count = db.scalar(select(func.count()).select_from(Obligation).where(Obligation.tenant_id == existing.id))
        return {"created": False, "tenant_id": existing.id, "obligations": count}

    for local, _, _ in USERS:
        if db.scalar(select(User).where(func.lower(User.email) == _email(local))):
            raise SystemExit(f"Ya existe una cuenta {_email(local)} fuera de la demo; usa --reset o revísala.")

    plan = db.scalar(select(Plan).where(Plan.code == "profesional"))
    if plan is None:
        raise SystemExit("No existe el plan Profesional; ejecuta las migraciones primero.")

    tenant = Tenant(
        name=DEMO_NAME,
        slug=DEMO_SLUG,
        tax_id="900000000-0",
        sector="Servicios",
        country="CO",
        timezone="America/Bogota",
        currency="COP",
        is_demo=True,
    )
    db.add(tenant)
    db.flush()
    set_tenant_context(db, tenant.id)
    today = today_in(tenant.timezone, now)
    pw_hash = hash_password(password)

    users: dict[str, User] = {}
    for local, name, role in USERS:
        u = User(
            email=_email(local),
            full_name=name,
            password_hash=pw_hash,
            password_changed_at=now - timedelta(minutes=1),
            email_verified_at=now,
        )
        db.add(u)
        db.flush()
        db.add(TenantMembership(tenant_id=tenant.id, user_id=u.id, role=role, status="active"))
        users[local] = u
    db.add_all(
        [
            TenantSettings(tenant_id=tenant.id),
            Subscription(
                tenant_id=tenant.id, plan_id=plan.id, status="active", current_period_end=now + timedelta(days=365)
            ),
        ]
    )
    catalog_service.seed_default_categories(db, tenant.id)
    db.flush()

    cats = {c.name: c for c in db.scalars(select(Category).where(Category.tenant_id == tenant.id))}
    locs = []
    for name, city, address in LOCATIONS:
        loc = Location(tenant_id=tenant.id, name=name, city=city, address=address)
        db.add(loc)
        locs.append(loc)
    deps = {}
    for name in DEPARTMENTS:
        deps[name] = Department(tenant_id=tenant.id, name=name)
        db.add(deps[name])
    db.flush()

    thresholds = Thresholds()
    backups = {"gestion": "admin", "admin": "gestion"}
    obligations: list[Obligation] = []
    for i, it in enumerate(ITEMS, start=1):
        due = today + timedelta(days=it.days)
        status = compute_status(due, today, "activa", thresholds)
        o = Obligation(
            tenant_id=tenant.id,
            code=f"DEMO-{i:03d}",
            name=it.name,
            description="Registro ficticio de la organización de demostración.",
            category_id=cats[it.category].id,
            location_id=locs[it.location].id if it.location is not None else None,
            department_id=deps[it.department].id,
            owner_id=users[it.owner].id,
            backup_owner_id=users[backups[it.owner]].id,
            provider=it.provider,
            due_date=due,
            periodicity=it.periodicity,
            criticality=it.criticality,
            status=status,
            estimated_value=Decimal(it.value) if it.value is not None else None,
            currency="COP",
            tags=["demo"],
            created_by=users["admin"].id,
            updated_by=users["admin"].id,
        )
        db.add(o)
        obligations.append(o)
    db.flush()
    for o in obligations:
        db.add(
            ObligationStatusHistory(
                tenant_id=tenant.id,
                obligation_id=o.id,
                from_status=None,
                to_status=o.status,
                from_lifecycle=None,
                to_lifecycle="activa",
                reason="Datos de demostración",
                changed_by=users["admin"].id,
            )
        )

    renewals = 0
    for idx in RENEWED:
        o = obligations[idx]
        months = MONTHS.get(o.periodicity)
        if not months:
            continue
        previous = add_months(o.due_date, -months)
        db.add(
            ObligationRenewal(
                tenant_id=tenant.id,
                obligation_id=o.id,
                previous_due_date=previous,
                new_due_date=o.due_date,
                renewed_on=min(previous, today) - timedelta(days=3),
                actual_cost=o.estimated_value,
                currency="COP",
                provider=o.provider,
                reference=f"REF-DEMO-{idx + 1:03d}",
                notes="Renovación registrada en los datos de demostración.",
                renewed_by=users["gestion"].id,
            )
        )
        renewals += 1
    for idx, body in COMMENTS.items():
        db.add(
            ObligationComment(
                tenant_id=tenant.id, obligation_id=obligations[idx].id, author_id=users["gestion"].id, body=body
            )
        )

    audit_service.record(
        db,
        "demo.seeded",
        tenant_id=tenant.id,
        user_id=None,
        entity_type="tenant",
        entity_id=tenant.id,
        after={"obligations": len(obligations), "renewals": renewals},
    )
    db.commit()
    # Avisos internos iniciales (la organización es demo: no se encolan correos)
    process_tenant(db, tenant, now)
    return {"created": True, "tenant_id": tenant.id, "obligations": len(obligations), "renewals": renewals}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Datos de demostración de Vence360 (Empresa Demo SAS)")
    parser.add_argument("--reset", action="store_true", help="Borra solo la organización demo y la vuelve a crear")
    args = parser.parse_args(argv)
    password, generated = demo_password()
    with SessionLocal() as db:
        if args.reset and reset_demo(db):
            print("Organización demo anterior eliminada.")
        result = seed(db, password)
    if not result["created"]:
        print(
            f"La organización demo ya existe ({result['obligations']} obligaciones). "
            "No se modificó nada; usa --reset para recrearla."
        )
        return 0
    print(f"Organización '{DEMO_NAME}' creada con {result['obligations']} obligaciones ficticias.")
    print("Cuentas de ejemplo (todas con la misma contraseña):")
    for local, name, role in USERS:
        print(f"  {role:9} {_email(local)}  ({name})")
    if generated:
        print(f"Contraseña generada (guárdala, no se vuelve a mostrar): {password}")
    else:
        print("Contraseña: la definida en DEMO_PASSWORD.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
