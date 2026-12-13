from html import escape

from app.core.config import get_settings
from app.integrations.email import OutgoingEmail


def _wrap(title: str, body_html: str) -> str:
    return f"""<!doctype html><html lang="es"><body style="font-family:Inter,Arial,sans-serif;background:#f5f7fb;padding:24px">
<div style="max-width:560px;margin:auto;background:#fff;border-radius:10px;padding:28px;border:1px solid #e5e7eb">
<p style="color:#0b2545;font-weight:700;font-size:18px;margin:0 0 16px">Vence360</p>
<h1 style="font-size:20px;color:#111827">{escape(title)}</h1>{body_html}
<p style="color:#6b7280;font-size:12px;margin-top:28px">Controla tus vencimientos. Protege tu negocio.</p></div></body></html>"""


def _button(url: str, label: str) -> str:
    return (
        f'<p><a href="{escape(url)}" style="background:#1d4ed8;color:#fff;padding:10px 18px;'
        f'border-radius:8px;text-decoration:none;display:inline-block">{escape(label)}</a></p>'
    )


def verify_email(to: str, name: str, token: str) -> OutgoingEmail:
    url = f"{get_settings().frontend_url}/verificar-correo?token={token}"
    text = f"Hola {name},\n\nConfirma tu correo para activar todas las funciones de Vence360:\n{url}\n\nEl enlace vence en 24 horas."
    html = _wrap(
        "Confirma tu correo",
        f"<p>Hola {escape(name)},</p><p>Confirma tu correo para activar Vence360.</p>{_button(url, 'Confirmar correo')}<p>El enlace vence en 24 horas.</p>",
    )
    return OutgoingEmail([to], "Confirma tu correo en Vence360", text, html, {"kind": "verify_email"})


def reset_password(to: str, name: str, token: str) -> OutgoingEmail:
    url = f"{get_settings().frontend_url}/restablecer?token={token}"
    text = f"Hola {name},\n\nRecibimos una solicitud para restablecer tu contraseña:\n{url}\n\nEl enlace vence en 60 minutos. Si no fuiste tú, ignora este mensaje."
    html = _wrap(
        "Restablece tu contraseña",
        f"<p>Hola {escape(name)},</p><p>Recibimos una solicitud para restablecer tu contraseña.</p>{_button(url, 'Restablecer contraseña')}<p>El enlace vence en 60 minutos. Si no fuiste tú, ignora este mensaje.</p>",
    )
    return OutgoingEmail([to], "Restablece tu contraseña de Vence360", text, html, {"kind": "reset_password"})


def invite(to: str, name: str, company: str, inviter: str, token: str) -> OutgoingEmail:
    url = f"{get_settings().frontend_url}/invitacion?token={token}"
    text = f"Hola {name},\n\n{inviter} te invitó a {company} en Vence360:\n{url}\n\nLa invitación vence en 7 días."
    html = _wrap(
        "Te invitaron a Vence360",
        f"<p>Hola {escape(name)},</p><p>{escape(inviter)} te invitó a <strong>{escape(company)}</strong> en Vence360.</p>{_button(url, 'Aceptar invitación')}<p>La invitación vence en 7 días.</p>",
    )
    return OutgoingEmail([to], f"Invitación a {company} en Vence360", text, html, {"kind": "invite"})


def contact_ack(to: str, name: str, kind: str) -> OutgoingEmail:
    what = "tu solicitud de demostración" if kind == "demo" else "tu mensaje"
    text = (
        f"Hola {name},\n\nRecibimos {what}. Una persona del equipo de Vence360 te escribirá a este correo "
        "para coordinar los siguientes pasos.\n\nSi no hiciste esta solicitud, puedes ignorar este mensaje."
    )
    html = _wrap(
        "Recibimos tu solicitud",
        f"<p>Hola {escape(name)},</p><p>Recibimos {what}. Una persona del equipo de Vence360 te escribirá a este "
        "correo para coordinar los siguientes pasos.</p><p>Si no hiciste esta solicitud, puedes ignorar este mensaje.</p>",
    )
    return OutgoingEmail([to], "Recibimos tu solicitud en Vence360", text, html, {"kind": "contact_ack"})


def contact_sales(to: str, req) -> OutgoingEmail:  # req: ContactRequest
    label = "Solicitud de demostración" if req.kind == "demo" else "Mensaje de contacto"
    fields = [
        ("Nombre", req.name),
        ("Empresa", req.company),
        ("Correo", req.email),
        ("Teléfono", req.phone or "-"),
        ("Sector", req.sector or "-"),
        ("Tamaño", req.company_size or "-"),
        ("Mensaje", req.message or "-"),
    ]
    text = f"{label} recibida en la landing.\n\n" + "\n".join(f"{k}: {v}" for k, v in fields)
    rows = "".join(
        f"<tr><td style='padding:4px 8px;color:#6b7280'>{escape(k)}</td><td style='padding:4px 8px'>{escape(str(v))}</td></tr>"
        for k, v in fields
    )
    url = f"{get_settings().frontend_url}/app/admin/solicitudes"
    html = _wrap(label, f"<table>{rows}</table>{_button(url, 'Ver solicitudes')}")
    return OutgoingEmail([to], f"{label}: {req.company}", text, html, {"kind": "contact_sales"})
