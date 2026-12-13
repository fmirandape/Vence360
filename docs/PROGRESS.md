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
