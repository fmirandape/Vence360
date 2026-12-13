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
