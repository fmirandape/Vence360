# Changelog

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
