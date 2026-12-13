# Changelog

## [0.7.0] - 2026-12-13

### Añadido
- Formulario de solicitud de demostración y contacto en la landing, con consentimiento, campo trampa contra bots y límite por IP y correo; acuse al solicitante y aviso opcional al buzón comercial.
- Bandeja de solicitudes para el superadministrador, con cambio de estado auditado.
- Comando `python -m app.cli.seed_demo` con "Empresa Demo SAS": 50 obligaciones ficticias, sedes, áreas, cuatro roles, renovaciones y comentarios.
- Organizaciones de demostración (`is_demo`): sin correos ni invitaciones y con aviso visible en la app.
- `docs/PRODUCTION_CHECKLIST.md`.

## [0.6.0] - 2026-12-13

### Añadido
- Importación de obligaciones desde Excel o CSV con plantilla, vista previa por fila, duplicados e importación parcial.
- Pantalla de auditoría con filtros, detalle antes/después y exportación CSV.

## [0.5.0] - 2026-12-13

### Añadido
- Renovaciones con fecha sugerida por periodicidad, costo real y referencia; historial por obligación y general.
- Tablero con indicadores, vencimientos por mes, próximos vencimientos, vencidas y conteo por categoría.
- Calendario mensual y vista de lista.

### Cambiado
- Límites de solicitudes: `/auth/me`, `/auth/refresh` y `/auth/logout` usan el límite general; el frontend no cierra la sesión ante un límite temporal.

## [0.4.0] - 2026-12-13

### Añadido
- Motor de vencimientos en Celery Beat (cada hora): recálculo de estados por zona horaria y avisos idempotentes por hitos (anticipados, día del vencimiento y vencidas).
- Entrega de correos con horario permitido, reintentos exponenciales, escalamiento al suplente y registro de intentos.
- Notificaciones dentro de la app: campana, bandeja, preferencias e historial de envíos para administradores.
- Cálculo de periodicidades con fin de mes y años bisiestos.

## [0.3.0] - 2026-12-13

### Añadido
- Catálogos por organización: 17 categorías predeterminadas y propias, sedes y áreas.
- Módulo de obligaciones: CRUD, duplicar, archivar, cancelar, restaurar, eliminación lógica, comentarios, historial de estados, operaciones masivas, filtros, paginación y exportación CSV protegida contra inyección de fórmulas.
- Cálculo de estado (vigente, próximo, en alerta, crítico, vencido) con umbrales por organización y zona horaria.
- Límite de obligaciones activas por plan.
- Pantallas de obligaciones, gestión de catálogos, resumen por estado y menú móvil.

## [0.2.0] - 2026-12-13

### Añadido
- Documentación de planificación de la Fase 1: plan del MVP, arquitectura, modelo de datos (ER en Mermaid), backlog, cronograma, costos, riesgos y ADR.
- Docker Compose con Nginx, frontend, backend, migraciones, worker y beat de Celery, PostgreSQL 16, Redis y Mailpit.
- API FastAPI `/api/v1` con salud, disponibilidad y métricas Prometheus protegidas; logs JSON con identificador de correlación; errores estandarizados.
- Registro de organizaciones con plan Free en prueba de 14 días, consentimiento de términos y tratamiento de datos.
- Autenticación con Argon2id, JWT de acceso y refresh token rotativo con detección de reutilización, bloqueo por intentos fallidos, rate limiting, verificación de correo, recuperación y cambio de contraseña.
- Multi-tenant con filtro en backend y Row Level Security en PostgreSQL; rol de aplicación sin privilegios de dueño.
- RBAC con roles administrador, gestor, consulta y auditor; invitación de usuarios con límite por plan.
- Auditoría de solo inserción con valores antes y después.
- Planes comerciales parametrizables en base de datos.
- Frontend: landing, registro, inicio de sesión, recuperación, verificación, invitación, inicio, usuarios y configuración de alertas.
- Pruebas: 35 de backend (Pytest) y 8 E2E (Playwright, escritorio y móvil). CI en GitHub Actions.
- Scripts de backup y restauración.
