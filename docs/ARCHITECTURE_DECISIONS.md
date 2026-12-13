# Registro de decisiones de arquitectura (ADR)

Formato: contexto, decisión, consecuencias. Estado: Aceptada salvo que se indique.

## ADR-001: Monolito modular

* **Contexto:** MVP con equipo pequeño y necesidad de validar mercado rápido.
* **Decisión:** un backend FastAPI con módulos internos y un frontend Next.js; tareas asíncronas en Celery dentro del mismo código.
* **Consecuencias:** despliegue y depuración simples. Los módulos se comunican por servicios para poder separarlos más adelante si la carga lo justifica.

## ADR-002: Multi-tenant con esquema compartido y Row Level Security

* **Contexto:** se requieren 1.000 organizaciones iniciales con costo bajo y aislamiento fuerte.
* **Decisión:** una base de datos y un esquema compartidos con `tenant_id`. Doble barrera: filtro obligatorio en servicios y RLS con `FORCE` usando `SET LOCAL app.current_tenant_id`. La aplicación se conecta con un rol sin privilegios de dueño (`vence360_app`); Alembic usa el rol dueño.
* **Alternativas descartadas:** base de datos por tenant (costosa de operar) y esquema por tenant (migraciones lentas con cientos de esquemas).
* **Consecuencias:** cada transacción debe fijar el tenant; las pruebas de aislamiento se ejecutan con el rol de aplicación para que RLS se ejerza de verdad.

## ADR-003: Fechas de vencimiento como `date` en la zona horaria del tenant

* **Contexto:** un vencimiento es un día calendario, no un instante.
* **Decisión:** `due_date` es `date`. "Hoy" se calcula en la zona horaria del tenant (`America/Bogota` por defecto). Las periodicidades usan aritmética de meses con ajuste al último día del mes (31 ene + 1 mes = 28 o 29 feb). No se mueven fechas por fines de semana o festivos salvo regla explícita.

## ADR-004: Autenticación propia en el MVP, preparada para OIDC

* **Contexto:** el prompt pide un proveedor compatible con OAuth 2.0 y OIDC. Un servidor Keycloak añade cerca de 1 GB de RAM, operación y curva de aprendizaje al MVP.
* **Decisión:** autenticación propia con Argon2id, JWT de acceso de 15 minutos firmado con HS256 y refresh tokens opacos rotativos guardados como hash. Los tokens llevan claims estándar (`sub`, `iat`, `exp`, `jti`, `type`). La capa `security/` aísla la emisión y validación para sustituirla por un proveedor OIDC (Keycloak, Authentik, Auth0, Entra ID) en Fase 2 sin cambiar los endpoints de negocio.
* **Consecuencias:** MFA y SSO quedan para Fase 2.

## ADR-005: RBAC con roles de sistema y permisos en código

* **Contexto:** el prompt lista tablas `roles`, `permissions`, `user_roles`, `role_permissions` y `tenant_memberships`, que se solapan.
* **Decisión:** el MVP usa cinco roles fijos. `is_superadmin` vive en `users`; los roles de empresa (`admin`, `gestor`, `consulta`, `auditor`) viven en `tenant_memberships.role`. La matriz rol → permisos está en `app/security/rbac.py` y se prueba. Las tablas de roles personalizados se añaden en Fase 2 si los clientes lo piden.
* **Consecuencias:** menos tablas y consultas; un usuario puede pertenecer a varias organizaciones con distinto rol.

## ADR-006: Tokens Bearer en el frontend

* **Decisión:** el frontend guarda el token de acceso en memoria y el refresh token en `localStorage` durante el MVP, con CSP estricta en Nginx. Se evaluará migrar a cookie `HttpOnly` + `SameSite=Strict` con token CSRF antes de producción.
* **Consecuencias:** sin CSRF clásico; el riesgo XSS se mitiga con React, CSP y sanitización. Revisión pendiente en el checklist de producción.

## ADR-007: Correo detrás de un adaptador; Mailpit en desarrollo

* **Decisión:** interfaz `EmailSender` con implementación SMTP. En desarrollo apunta a Mailpit (bandeja web en `http://localhost:8025`), así nunca se envían correos reales desde local o demo.

## ADR-008: Componentes UI al estilo shadcn sin CLI

* **Contexto:** el CLI de shadcn descarga componentes desde su registro en tiempo de instalación.
* **Decisión:** los componentes base (Button, Input, Card, Label, Badge) se escriben en `frontend/src/components/ui` siguiendo la convención de shadcn/ui (Tailwind + `cva`), de modo que más adelante se puedan añadir componentes con el CLI sin conflicto.

## ADR-009: Imágenes de Docker oficiales

* **Decisión:** `postgres:16-alpine`, `redis:7-alpine`, `python:3.12-slim`, `node:22-alpine`, `nginx:1.27-alpine` y `axllent/mailpit`. Versiones fijadas por etiqueta mayor; se fijarán por digest antes de producción.

## ADR-010: Validar referencias entre tablas contra la organización

* **Contexto:** las comprobaciones de claves foráneas de PostgreSQL no aplican RLS, así que una obligación podría apuntar al UUID de una categoría o una sede de otra organización.
* **Decisión:** el servicio valida cada referencia (categoría, sede, área, responsable y suplente) con una consulta filtrada por tenant antes de guardar, y responde 422 si no pertenece a la organización o está inactiva. Hay pruebas para este caso.

## ADR-011: Estado persistido y recalculado

* **Decisión:** `obligations.status` se guarda para filtrar e indexar rápido. Se recalcula al crear o editar y, desde la etapa 4, cada día con Celery Beat en la zona horaria de cada organización. `lifecycle` (activa, archivada, cancelada) es independiente del estado de vencimiento; una obligación no activa queda como "inactivo".

## ADR-012: Motor de vencimientos por hitos e idempotente

* **Contexto:** el motor no puede duplicar avisos ni perderlos si un día no corre.
* **Decisión:** el motor corre cada hora (Celery Beat, minuto 5) y no una vez al día. Por cada obligación activa calcula el *hito vigente*: el menor día de aviso ya alcanzado (90, 60, 30, 15, 7, 3, 1, 0 por defecto, o los propios de la obligación); si está vencida, un recordatorio cada `overdue_reminder_every_days` días (7 por defecto). Cada aviso tiene la clave única `obligación:vencimiento:hito:canal:destinatario` y se inserta con `ON CONFLICT DO NOTHING`, así que repetir el motor no duplica y un día perdido se recupera en la siguiente ejecución con el hito pendiente.
* **Destinatarios:** el responsable si es miembro activo; si no hay, los administradores. Desde el umbral crítico se escala también al suplente (asunto con `[Escalamiento]`).
* **Canales:** la notificación interna queda disponible al instante; el correo pasa por la cola, se envía dentro del horario de la organización (zona horaria propia) y se reintenta con espera exponencial (2, 4, 8, 16 minutos) hasta 5 intentos; luego queda como fallido. Cada intento queda en `notification_logs` (solo inserción). Si la obligación cambió antes del envío (renovada, archivada, eliminada o con nueva fecha), el aviso se omite.
* **Consecuencias:** las reglas y plantillas configurables (`notification_rules`, `notification_templates` del modelo de datos) se simplifican en el MVP a los días de aviso por organización y obligación y a una plantilla fija en código. WhatsApp y SMS quedan para la Fase 2 con integraciones oficiales.

## ADR-013: Renovación sobre la misma obligación

* **Decisión:** renovar no crea una obligación nueva: se inserta un registro en `obligation_renewals` (fecha anterior, nueva, fecha de renovación, costo real, referencia, proveedor y observaciones) y la obligación pasa a la nueva fecha. El historial de estados registra "Renovación: fecha anterior → nueva". La nueva fecha se sugiere con la periodicidad sobre el día original (31-ene → 28-feb → 31-mar); las obligaciones de única vez exigen la fecha a mano.
* **Consecuencias:** los avisos pendientes de la fecha anterior se omiten en la entrega y el motor genera los hitos de la nueva fecha. `obligation_renewals` es de solo inserción para la aplicación (REVOKE explícito, porque los privilegios por defecto del esquema conceden UPDATE y DELETE). El estado "renovada" del modelo de datos no se usa: la obligación sigue activa con su nuevo vencimiento.

## ADR-014: Límites de solicitudes por tipo de endpoint

* **Contexto:** cada recarga de página usa `/auth/refresh` y `/auth/me`. Con el límite estricto de autenticación, una oficina que comparte IP podía quedar sin sesión (lo detectaron las pruebas E2E en paralelo).
* **Decisión:** en Nginx, `/auth/me`, `/auth/refresh` y `/auth/logout` usan el límite general de la API (30 r/s, ráfaga 80); el resto de `/auth/` (login, registro, recuperación, invitaciones) conserva el estricto (5 r/s, ráfaga 10). Nginx responde 429. En el backend, el refresh tiene su propio límite (120 por minuto e IP; el token es opaco de 256 bits) y el resto de autenticación sigue en 20. El frontend reintenta el refresh ante un 429 y solo cierra la sesión si el servidor rechaza el token.

## ADR-015: Importación en dos pasos con vista previa persistida

* **Decisión:** subir el archivo solo valida y guarda el resultado por fila en `import_jobs` (válida, con errores o posible duplicado); nada se crea hasta confirmar. La confirmación crea en una sola transacción las filas válidas (y los duplicados si se pide), revalida categorías, sedes, áreas, usuarios y códigos por si cambiaron, y respeta el límite del plan (si no caben todas, no importa ninguna y lo explica). La vista previa vence a las 24 horas.
* **Reglas:** se usan las mismas validaciones del formulario (`ObligationCreate`). Categoría, sede y área deben existir (no se crean solas); responsables por correo de un usuario activo; fechas dd/mm/aaaa o celdas de fecha de Excel; valores en formato colombiano (1.500.000,50). Duplicado = mismo nombre y vencimiento que una obligación activa o que otra fila del archivo; un código interno repetido es error.
* **Seguridad:** solo .xlsx y .csv, máximo 2 MB (Nginx 3 MB) y 1.000 filas; openpyxl en modo solo lectura con defusedxml; no se evalúan fórmulas. Permiso `data:import` (administrador y gestor). La importación queda en la auditoría.

## ADR-016: Solicitudes de contacto como dato de plataforma y organizaciones de demostración

* **Contacto:** `contact_requests` no tiene `tenant_id` ni RLS: son datos de la plataforma que solo consulta el superadministrador (`/admin/contact-requests`). La aplicación puede insertar y cambiar el estado, pero no borrar (REVOKE DELETE). Se guardan la versión de la política aceptada, la IP y el agente de usuario como evidencia del consentimiento (Ley 1581); la IP no se expone en la API. Contra abuso: campo trampa (`website`) que responde igual sin guardar nada, límite de 5 solicitudes por hora e IP (configurable) y 3 por hora por correo. El correo al buzón comercial (`SALES_EMAIL`) es opcional.
* **Demo:** `tenants.is_demo` marca una organización con datos ficticios. Para cumplir "no enviar notificaciones reales desde el entorno de demostración", el bloqueo está en el servidor y no solo en la interfaz: el motor no encola correos para esas organizaciones, el despacho omite cualquier correo pendiente que exista, no se permiten invitaciones y la recuperación de contraseña no envía correo a cuentas que solo pertenecen a organizaciones demo. Las cuentas usan el dominio reservado `empresademo.example` (RFC 2606), que no puede recibir correo.
* **Datos de demo:** se cargan con un comando explícito (`app.cli.seed_demo`), nunca en las migraciones, para que producción no los tenga por accidente. La contraseña viene de `DEMO_PASSWORD` o se genera; nunca está en el repositorio. `--reset` borra solo la organización demo y las cuentas que no pertenecen a otra organización.
