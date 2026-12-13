"""Importación desde Excel/CSV y consulta de auditoría."""

import csv
import io
from datetime import date

from conftest import auth, register, token_from_outbox
from openpyxl import Workbook, load_workbook
from sqlalchemy import text


def _upgrade(owner_engine, code="profesional"):
    with owner_engine.begin() as conn:
        conn.execute(text("UPDATE subscriptions SET plan_id = (SELECT id FROM plans WHERE code = :c)"), {"c": code})


def _invite(client, admin, email, role):
    r = client.post(
        "/api/v1/users/invite", json={"email": email, "full_name": "Gina Gestora", "role": role}, headers=auth(admin)
    )
    assert r.status_code == 201, r.text
    r = client.post(
        "/api/v1/auth/accept-invite", json={"token": token_from_outbox("invite"), "password": "ClaveInvitada123"}
    )
    return r.json()


def _xlsx(rows: list[list], headers=None) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Obligaciones"
    ws.append(
        headers
        or [
            "Nombre *",
            "Categoría *",
            "Fecha de vencimiento *",
            "Código interno",
            "Responsable (correo)",
            "Periodicidad",
            "Criticidad",
            "Valor estimado",
            "Etiquetas (separadas por coma)",
        ]
    )
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _upload(client, tokens, content: bytes, name="obligaciones.xlsx"):
    return client.post("/api/v1/imports", files={"file": (name, content)}, headers=auth(tokens))


def test_template_has_lists_and_dropdowns(client):
    admin = register(client)
    r = client.get("/api/v1/imports/template.xlsx", headers=auth(admin))
    assert r.status_code == 200
    wb = load_workbook(io.BytesIO(r.content))
    assert wb.sheetnames == ["Obligaciones", "Listas", "Instrucciones"]
    ws = wb["Obligaciones"]
    assert ws["A1"].value == "Nombre *" and ws["C1"].value == "Fecha de vencimiento *"
    cats = [c.value for c in wb["Listas"]["A"][1:] if c.value]
    assert len(cats) == 17 and "Pólizas" in cats
    assert len(ws.data_validations.dataValidation) >= 3


def test_preview_validates_each_row_then_partial_import(client, owner_engine):
    admin = register(client)
    _upgrade(owner_engine)
    content = _xlsx(
        [
            [
                "Póliza todo riesgo",
                "Pólizas",
                date(2027, 3, 15),
                "POL-1",
                "ana@empresauno.co",
                "Anual",
                "Alta",
                1500000,
                "seguros, sede",
            ],
            [
                "Licencia contable",
                "licencias de software",
                "30/06/2027",
                None,
                None,
                "mensual",
                "media",
                "1.200.000",
                None,
            ],
            ["Sin categoría", "Inventada", "31/12/2027", None, None, None, None, None, None],
            ["Fecha mala", "Contratos", "31/02/2027", None, None, None, None, None, None],
            ["Responsable ajeno", "Contratos", "01/08/2027", None, "otro@externo.co", None, None, None, None],
            ["Código repetido", "Contratos", "01/09/2027", "POL-1", None, None, None, None, None],
            [None, "Contratos", "01/09/2027", None, None, "Quincenal", None, "abc", None],
            [None, None, None, None, None, None, None, None, None],  # vacía: se ignora
            [
                "Póliza todo riesgo",
                "Pólizas",
                "15/03/2027",
                None,
                None,
                None,
                None,
                None,
                None,
            ],  # duplicada en el archivo
        ]
    )
    r = _upload(client, admin, content)
    assert r.status_code == 201, r.text
    p = r.json()
    assert (p["total_rows"], p["valid_rows"], p["error_rows"], p["duplicate_rows"]) == (8, 2, 5, 1)
    by_row = {x["row"]: x for x in p["rows"]}
    assert by_row[2]["status"] == "valid" and by_row[3]["status"] == "valid"
    assert "no existe la categoría «Inventada»" in by_row[4]["errors"][0]
    assert "fecha válida" in by_row[5]["errors"][0]
    assert "no es un usuario activo" in by_row[6]["errors"][0]
    assert "ya existe" in by_row[7]["errors"][0]
    errs = " | ".join(by_row[8]["errors"])
    assert "Nombre: es obligatorio" in errs and "Periodicidad" in errs and "Valor estimado" in errs
    assert by_row[10]["status"] == "duplicate"
    # Nada se crea en la vista previa
    assert client.get("/api/v1/obligations", headers=auth(admin)).json()["total"] == 0

    r = client.post(f"/api/v1/imports/{p['id']}/confirm", json={}, headers=auth(admin))
    assert r.status_code == 200, r.text
    assert r.json()["imported_rows"] == 2 and r.json()["status"] == "completed"
    items = {o["name"]: o for o in client.get("/api/v1/obligations", headers=auth(admin)).json()["items"]}
    assert set(items) == {"Póliza todo riesgo", "Licencia contable"}
    pol = items["Póliza todo riesgo"]
    assert pol["code"] == "POL-1" and pol["periodicity"] == "anual" and pol["criticality"] == "alta"
    assert pol["estimated_value"] == "1500000.00" and pol["tags"] == ["seguros", "sede"]
    assert pol["owner"]["email"] == "ana@empresauno.co"
    assert items["Licencia contable"]["estimated_value"] == "1200000.00"
    hist = client.get(f"/api/v1/obligations/{pol['id']}/history", headers=auth(admin)).json()
    assert hist[0]["reason"] == "Importación"
    audit = client.get("/api/v1/audit?action=obligations.imported", headers=auth(admin)).json()
    assert audit["total"] == 1 and audit["items"][0]["after"]["imported"] == 2

    # No se puede confirmar dos veces
    assert client.post(f"/api/v1/imports/{p['id']}/confirm", json={}, headers=auth(admin)).status_code == 409


def test_duplicates_can_be_included(client, owner_engine):
    admin = register(client)
    _upgrade(owner_engine)
    content = _xlsx(
        [["Dominio web", "Dominios web", "01/05/2027"], ["Dominio web", "Dominios web", "01/05/2027"]],
        headers=["Nombre", "Categoría", "Fecha de vencimiento"],
    )
    p = _upload(client, admin, content).json()
    assert (p["valid_rows"], p["duplicate_rows"]) == (1, 1)
    r = client.post(f"/api/v1/imports/{p['id']}/confirm", json={"include_duplicates": True}, headers=auth(admin))
    assert r.json()["imported_rows"] == 2


def test_csv_semicolon_and_plan_limit(client):
    admin = register(client)  # plan Free: 5 obligaciones activas
    lines = ["Nombre;Categoría;Fecha de vencimiento"] + [f"Obligación {i};Otros;0{i}/10/2027" for i in range(1, 7)]
    p = _upload(client, admin, "\n".join(lines).encode("utf-8-sig"), "datos.csv").json()
    assert p["valid_rows"] == 6 and p["plan_limit"] == 5
    r = client.post(f"/api/v1/imports/{p['id']}/confirm", json={}, headers=auth(admin))
    assert r.status_code == 402
    assert client.get("/api/v1/obligations", headers=auth(admin)).json()["total"] == 0


def test_file_checks(client):
    admin = register(client)
    assert _upload(client, admin, b"MZ...", "virus.exe").status_code == 400
    assert _upload(client, admin, b"no es excel", "datos.xlsx").json()["error"]["code"] == "invalid_file"
    r = _upload(client, admin, _xlsx([["x", "y"]], headers=["Nombre", "Otra"]))
    assert r.json()["error"]["code"] == "missing_columns" and "Categoría" in r.json()["error"]["message"]
    assert (
        _upload(client, admin, b"x" * (2 * 1024 * 1024 + 10), "grande.csv").json()["error"]["code"] == "file_too_large"
    )
    big = "Nombre;Categoría;Fecha de vencimiento\n" + "\n".join(f"O{i};Otros;01/10/2027" for i in range(1001))
    assert _upload(client, admin, big.encode(), "muchas.csv").json()["error"]["code"] == "too_many_rows"


def test_import_permissions_and_isolation(client, owner_engine):
    admin = register(client)
    _upgrade(owner_engine)
    consulta = _invite(client, admin, "carlos@empresauno.co", "consulta")
    content = _xlsx(
        [["Dominio web", "Dominios web", "01/05/2027"]], headers=["Nombre", "Categoría", "Fecha de vencimiento"]
    )
    assert _upload(client, consulta, content).status_code == 403
    assert client.get("/api/v1/imports/template.xlsx", headers=auth(consulta)).status_code == 403
    p = _upload(client, admin, content).json()
    other = register(client, company_name="Empresa Dos SAS", tax_id="900999888-1", email="bruno@empresados.co")
    assert client.get(f"/api/v1/imports/{p['id']}", headers=auth(other)).status_code == 404
    assert client.post(f"/api/v1/imports/{p['id']}/confirm", json={}, headers=auth(other)).status_code == 404
    assert client.get("/api/v1/imports", headers=auth(other)).json() == []
    # La categoría "Dominios" de la otra empresa no sirve para importar en la mía (se busca por organización)
    assert client.post(f"/api/v1/imports/{p['id']}/cancel", headers=auth(admin)).json()["status"] == "canceled"


# --------------------------------------------------------------------------- auditoría


def test_audit_filters_names_and_export(client, owner_engine):
    admin = register(client)
    _upgrade(owner_engine)
    auditor = _invite(client, admin, "aura@empresauno.co", "auditor")
    cat = next(c["id"] for c in client.get("/api/v1/categories", headers=auth(admin)).json() if c["name"] == "Otros")
    client.post(
        "/api/v1/obligations",
        json={"name": '=HYPERLINK("x")', "category_id": cat, "due_date": "2027-01-01"},
        headers=auth(admin),
    )

    page = client.get("/api/v1/audit?action=obligation.", headers=auth(auditor)).json()
    assert page["total"] == 1 and page["items"][0]["user_name"] == "Ana Admin"
    assert client.get("/api/v1/audit?q=HYPERLINK", headers=auth(auditor)).json()["total"] == 1
    assert "obligation.created" in client.get("/api/v1/audit/actions", headers=auth(auditor)).json()

    r = client.get("/api/v1/audit/export.csv?action=obligation.", headers=auth(auditor))
    assert r.status_code == 200 and r.text.startswith("﻿Fecha (UTC);Acción")
    rows = list(csv.reader(io.StringIO(r.text.lstrip("\ufeff")), delimiter=";"))
    assert len(rows) == 2 and rows[1][1] == "obligation.created" and rows[1][3] == "Ana Admin"
    assert "=HYPERLINK" in rows[1][8]  # dentro del JSON, que empieza con "{" y no se interpreta como fórmula
    assert client.get("/api/v1/audit?action=audit.exported", headers=auth(admin)).json()["total"] == 1

    gestor = _invite(client, admin, "gina@empresauno.co", "gestor")
    assert client.get("/api/v1/audit", headers=auth(gestor)).status_code == 403


def test_audit_is_isolated(client):
    a = register(client)
    b = register(client, company_name="Empresa Dos SAS", tax_id="900999888-1", email="bruno@empresados.co")
    ta = client.get("/api/v1/audit", headers=auth(a)).json()
    tb = client.get("/api/v1/audit", headers=auth(b)).json()
    ids_a = {i["id"] for i in ta["items"]}
    assert ta["total"] >= 1 and not ids_a & {i["id"] for i in tb["items"]}
    assert all(i["tenant_id"] == tb["items"][0]["tenant_id"] for i in tb["items"])
