# Progreso de Vence360

## Etapa 0: planificación (2026-12-13) ✔

Documentos: [PLAN_FASE1.md](PLAN_FASE1.md), [ARCHITECTURE.md](ARCHITECTURE.md), [DATA_MODEL.md](DATA_MODEL.md), [ARCHITECTURE_DECISIONS.md](ARCHITECTURE_DECISIONS.md).

## Etapas 1 y 2: infraestructura, autenticación y multi-tenant (2026-12-13) ✔

### Funcionalidades implementadas
- `docker compose up -d --build` levanta Nginx, frontend, backend, migraciones, worker, beat, PostgreSQL, Redis y Mailpit.
- `/api/v1/health`, `/api/v1/ready` (PostgreSQL y Redis), `/api/v1/metrics` (token; bloqueado en Nginx).
- Registro de organización (tenant, configuración, administrador, membresía, suscripción Free en prueba, consentimientos, correo de verificación).
- Login, refresh rotativo con detección de reutilización, logout, verificación de correo, recuperación y cambio de contraseña, invitaciones.
- Bloqueo tras 5 intentos fallidos (15 min), rate limiting en Redis y en Nginx.
- Aislamiento multi-tenant: tenant resuelto solo desde membresías activas + RLS con `FORCE` y rol `vence360_app` sin `BYPASSRLS`.
- RBAC de 5 roles; límites de usuarios por plan; protección del último administrador.
- Auditoría de solo inserción (el rol de aplicación no tiene UPDATE ni DELETE).
- Configuración por organización de umbrales del semáforo, días de alerta y horario de envío.
- Frontend: landing (sin testimonios ni cifras inventadas), registro, login, recuperación, verificación, invitación, inicio, usuarios y configuración.

### Pruebas ejecutadas y resultados reales
- Backend: `pytest` → 35 pasadas (salud, auth, recuperación, bloqueo, rate limit, aislamiento entre organizaciones a nivel API y a nivel RLS, auditoría inmutable, RBAC, límites del plan).
- Lint: `ruff check` y `ruff format --check` sin hallazgos. Frontend: `tsc` y `next build` sin errores.
- E2E: Playwright → 8 pasadas (landing, registro, logout, login, error de credenciales, redirección de rutas privadas; escritorio y móvil) contra el stack de Docker.
- Manual: correo de verificación recibido en Mailpit; tarea Celery `heartbeat` ejecutada por el worker; `backup.sh` y `restore.sh` probados (RLS y permisos intactos tras restaurar).

### Pendientes conocidos
- Menú lateral sin versión móvil (se agrega con el módulo de obligaciones).
- Formulario de contacto y solicitud de demo: el botón lleva al ejemplo visual; el formulario llega en la etapa 7.
- Datos de demostración (Empresa Demo SAS) en la etapa 7.
- Textos legales son borradores sin revisión jurídica.
- Imágenes Docker fijadas por etiqueta, no por digest.
- Refresh token en `localStorage` (ADR-006): revisar antes de producción.

### Próximos pasos
Etapa 3: catálogos (categorías, sedes, áreas) y obligaciones con historial, comentarios y exportación CSV.

## Etapa 3: catálogos y obligaciones (2026-12-13) ✔

### Funcionalidades implementadas
- Categorías (17 predeterminadas por organización, más las propias), sedes y áreas, con activación y desactivación.
- Obligaciones con todos los campos del prompt (código, categoría, subcategoría, sede, área, responsable y suplente, proveedor, fechas, periodicidad, criticidad, valor y moneda, consecuencias, observaciones, etiquetas y días de alerta propios).
- Acciones: crear, editar, duplicar, archivar, cancelar con motivo, restaurar, eliminar (lógico, solo administrador), comentarios, historial de estados y operaciones masivas (archivar, asignar responsable o categoría).
- Estado calculado al guardar con los umbrales de la organización y el "hoy" de su zona horaria (`services/expiry.py`). El recálculo diario llega en la etapa 4.
- Filtros (texto, estado, categoría, sede, área, responsable, sin responsable, criticidad, rango de fechas, etiqueta), orden y paginación.
- Exportación CSV con BOM UTF-8, separador `;` y celdas que inician con `= + - @` neutralizadas; queda auditada.
- Límite de obligaciones activas por plan; archivar libera cupo.
- Las referencias (categoría, sede, área, responsables) se validan contra la organización: las claves foráneas de PostgreSQL no aplican RLS.
- Frontend: listado con filtros, selección masiva y exportación; formulario de creación y edición; detalle con acciones, historial y comentarios; gestión de catálogos en Configuración; resumen por estado en Inicio; menú móvil.

### Pruebas ejecutadas y resultados reales
- `pytest`: 55 pasadas (20 nuevas: estados y umbrales, zona horaria, bisiesto, CRUD, validaciones, código duplicado, límites del plan, filtros, comentarios, masivas, CSV, roles y aislamiento entre organizaciones en cada endpoint).
- `ruff`, `tsc` y `next build` sin errores. Playwright: 10 pasadas (nueva: crear, buscar, comentar y archivar en escritorio y móvil).
- La migración 0002 sembró las categorías de las organizaciones existentes en la base de Docker.

### Próximos pasos
Etapa 4: motor de vencimientos diario (Celery Beat), periodicidades y alertas por correo con idempotencia, reintentos y escalamiento.

## Etapa 4: motor de vencimientos y alertas (2026-12-13) ✔

### Funcionalidades implementadas
- Motor de vencimientos (`services/notification_engine.py`) en Celery Beat cada hora: recalcula el estado de cada obligación en la zona horaria de su organización y deja el cambio en el historial ("Motor diario").
- Avisos anticipados, el día del vencimiento y recordatorios de vencidas, con idempotencia, escalamiento al suplente y destinatario de respaldo (administradores) cuando no hay responsable. Ver ADR-012.
- Entrega cada minuto: correo dentro del horario permitido, reintentos exponenciales, estado fallido tras 5 intentos, avisos omitidos si la obligación cambió y registro de cada intento.
- Correo con el formato del prompt (empresa, obligación, fecha, días restantes, responsable, estado y enlace).
- Notificaciones dentro de la app: campana con contador de no leídas en el encabezado, bandeja, marcar como leída y marcar todas.
- Preferencias por persona (correo y app) y, para administradores, historial de envíos con filtros, estado de la última ejecución del motor y botón "Revisar vencimientos ahora" (solo su organización, auditado).
- Cálculo de periodicidades (`services/periodicity.py`) con fin de mes y bisiestos; se usa en las renovaciones de la etapa 5.
- Migración 0003: `notification_queue`, `notification_logs` (solo inserción), `notification_preferences` con RLS FORCE y `system_settings`.

### Pruebas ejecutadas y resultados reales
- `pytest`: 93 pasadas (38 nuevas: periodicidades, hitos, horario de envío, idempotencia al repetir el motor, recálculo de estado, vencidas, escalamiento, correo diferido fuera de horario, reintentos hasta fallido, omisión por cambio, preferencias, aislamiento por API y por RLS, permisos de administrador).
- `ruff`, `tsc` y `next build` sin errores. Playwright: 12 pasadas (nueva: revisar vencimientos, campana, bandeja y preferencias en escritorio y móvil).
- Docker: el worker ejecutó `vence360.run_expiry_engine` (11 organizaciones, 8 avisos) y `vence360.dispatch_notifications` envió 4 correos que llegaron a Mailpit con el asunto esperado.

### Pendientes conocidos
- Plantillas de correo editables y reglas por categoría: fuera del MVP (ADR-012).
- WhatsApp y SMS: Fase 2, solo con integraciones oficiales.
- El proveedor SMTP real se configura por variables de entorno; en desarrollo se usa Mailpit.

### Próximos pasos
Etapa 5: renovaciones (con la siguiente fecha según periodicidad), dashboard con indicadores y calendario.

## Etapa 5: renovaciones, dashboard y calendario (2026-12-13) ✔

### Funcionalidades implementadas
- Renovaciones (ADR-013): registro con nueva fecha sugerida por periodicidad (respeta fin de mes y el día original), fecha de renovación, costo real, referencia, proveedor y observaciones. Conserva el vencimiento anterior, recalcula estado y alertas, queda en el historial y en la auditoría. Solo administrador y gestor.
- Pantalla de Renovaciones: obligaciones por renovar (próximas, en alerta, críticas y vencidas) e historial con filtro por fechas y costo total.
- Tablero en Inicio: activas, vencen en 30 días, vencidas, en riesgo a tu cargo, sin responsable, valor estimado que vence en 90 días, renovaciones y su costo en 30 días; estado de las obligaciones, vencimientos por mes (12 meses, Recharts), próximos vencimientos, vencidas sin renovar y conteo por categoría.
- Calendario mensual (lunes primero) y vista de lista, con filtro "Solo las mías"; en móvil abre en lista.
- Ajuste de límites de solicitudes para que recargar páginas no cierre la sesión (ADR-014).

### Pruebas ejecutadas y resultados reales
- `pytest`: 103 pasadas (10 nuevas: renovación con sugerencia, ancla de fin de mes, validaciones, permisos, aislamiento, solo inserción a nivel de base de datos, omisión de avisos de la fecha anterior, indicadores del tablero, aislamiento del tablero y del calendario, rango y filtros del calendario, límite propio del refresh).
- `ruff`, `tsc` y `next build` sin errores. Playwright: 14 pasadas (nueva: tablero, calendario y renovación de una obligación anual, en escritorio y móvil), en dos corridas seguidas.
- Docker: migración 0004 aplicada; capturas del tablero y del calendario con la Empresa Demo.

### Pendientes conocidos
- El límite de registros por IP (20 por minuto) hace fallar las pruebas E2E si se corren varias veces seguidas en menos de un minuto; en CI corren una sola vez.
- Exportar el calendario a iCal y reportes descargables quedan para después del MVP.

### Próximos pasos
Etapa 6: importación desde Excel con validación previa y pantalla de auditoría.

## Etapa 6: importación desde Excel y auditoría (2026-12-13) ✔

### Funcionalidades implementadas
- Plantilla Excel con listas desplegables de categorías, sedes, áreas, periodicidad y criticidad de la organización, fila de ejemplo e instrucciones.
- Importación desde .xlsx o .csv (separador `;` o `,`) en dos pasos (ADR-015): vista previa con estado y errores en español por fila, detección de duplicados, importación parcial de las filas válidas, opción de incluir duplicados y control del límite del plan. Historial de importaciones.
- Auditoría consultable para administradores y auditores: filtros por acción, usuario, rango de fechas y texto en los valores; nombre del usuario; detalle de valores antes y después; exportación CSV protegida contra fórmulas (queda auditada). Nuevo ítem "Auditoría" en el menú solo para quien tiene el permiso.

### Pruebas ejecutadas y resultados reales
- `pytest`: 111 pasadas (8 nuevas: plantilla, validación por fila con 8 casos de error, importación parcial, duplicados incluidos, CSV con `;`, límite del plan, controles de archivo (formato, tamaño, columnas, filas), permisos y aislamiento, filtros y exportación de auditoría, aislamiento de auditoría).
- `ruff`, `tsc` y `next build` sin errores. Playwright: 16 pasadas (nueva: descargar plantilla, importar CSV con una fila errada, revisar y exportar la auditoría, en escritorio y móvil), en tres corridas.
- Docker: migración 0005 aplicada; vista previa probada con la Empresa Demo (mostró correctamente el aviso del límite del plan Free).

### Pendientes conocidos
- Las vistas previas sin confirmar no se borran solas (quedan como "Sin confirmar"); limpieza programada después del MVP.
- La exportación de auditoría tiene un tope de 10.000 filas por archivo.

### Próximos pasos
Etapa 7: formulario de contacto y solicitud de demo en la landing, datos de demostración de Empresa Demo SAS y checklist de producción.

## Etapa 7: landing de contacto, datos de demostración y checklist de producción (2026-12-13) ✔

### Funcionalidades implementadas
- Sección "Solicita una demostración" en la landing (el botón del inicio y el menú llevan a ella): demo o pregunta, nombre, empresa, correo, teléfono, sector, tamaño, mensaje y autorización de tratamiento de datos con enlace a la política. Guarda la solicitud con la versión de la política, envía un acuse al solicitante y, si `SALES_EMAIL` está definido, un aviso al buzón comercial. Campo trampa contra bots y límites por IP y por correo.
- Bandeja "Solicitudes" para el superadministrador, con filtro por estado y cambio de estado auditado.
- Comando `python -m app.cli.seed_demo [--reset]`: "Empresa Demo SAS" en el plan Profesional, 4 cuentas (administrador, gestor, consulta, auditor) en el dominio reservado `empresademo.example`, 3 sedes, 6 áreas, 50 obligaciones ficticias entre -18 y +400 días (3 vencidas, 4 críticas, 4 en alerta, 7 próximas, 32 vigentes el día de la carga), 8 renovaciones previas y 6 comentarios. Idempotente; la contraseña sale de `DEMO_PASSWORD` o se genera.
- Organizaciones demo (ADR-016): sin correos (motor y despacho), sin invitaciones, sin correo de recuperación y con aviso "Entorno de demostración" en la app.
- `docs/PRODUCTION_CHECKLIST.md` con lo resuelto y lo pendiente antes de producción.

### Pruebas ejecutadas y resultados reales
- `pytest`: 124 pasadas (13 nuevas: solicitud guardada con acuse y aviso comercial, solo acuse sin buzón comercial, validaciones y consentimiento, campo trampa, límite por IP, bandeja solo para superadministrador con cambio de estado auditado, la app no puede borrar solicitudes, carga demo idempotente con estados variados y roles, la demo nunca envía correos aunque haya uno pendiente, invitaciones y recuperación bloqueadas en la demo, aislamiento de la demo, `--reset` borra solo la demo, política de contraseña de la demo).
- `ruff`, `tsc` y `next build` sin errores. Playwright: 20 pasadas (nuevas: formulario de demostración con y sin consentimiento, e ingreso a la organización demo con su aviso y 50 obligaciones, en escritorio y móvil).
- Docker: migración 0006 aplicada; `seed_demo` creó la demo, una segunda ejecución no cambió nada y `--reset` la recreó. El motor y el despacho no generaron ningún correo para la demo (34 avisos internos, 0 correos en Mailpit para `empresademo.example`). Una solicitud enviada por Nginx produjo el acuse y el aviso a `ventas@vence360.local` en Mailpit.

### Pendientes conocidos
- Todo lo marcado ⬜ en `docs/PRODUCTION_CHECKLIST.md` (TLS, SMTP real, respaldos programados, revisión legal de términos y privacidad, monitoreo).
- El primer superadministrador se crea con un `UPDATE` directo en la base; no hay pantalla para eso.

### Próximos pasos
Con esto queda completo el alcance de la Fase 1. Antes de la Fase 2 conviene recorrer la checklist de producción y validar el MVP con usuarios reales.
