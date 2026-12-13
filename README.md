# Vence360

> Controla tus vencimientos. Protege tu negocio.

SaaS B2B multiempresa para registrar, controlar y notificar con anticipación los vencimientos de una organización: contratos, licencias, pólizas, certificaciones, permisos, mantenimientos, obligaciones tributarias, dominios y certificados SSL. Mercado inicial: Colombia (COP, `America/Bogota`).

**Estado:** Fase 1 (MVP) en construcción. Etapas 1 a 3 terminadas: infraestructura, autenticación, multi-tenant con Row Level Security, RBAC, registro, usuarios, auditoría base, landing, catálogos y obligaciones. Ver [docs/PROGRESS.md](docs/PROGRESS.md).

## Arranque rápido

Requisitos: Docker y Docker Compose v2.

```bash
cp .env.example .env
# Edita .env y cambia SECRET_KEY, POSTGRES_PASSWORD, POSTGRES_APP_PASSWORD y METRICS_TOKEN
docker compose up -d --build
```

| Servicio | URL |
|----------|-----|
| Aplicación (landing y app) | http://localhost |
| Documentación de la API (Swagger) | http://localhost/api/v1/docs |
| Bandeja de correo de desarrollo (Mailpit) | http://localhost:8025 |
| Salud / disponibilidad | http://localhost/api/v1/health · http://localhost/api/v1/ready |

Crea una cuenta en http://localhost/registro. El correo de verificación llega a Mailpit; en desarrollo ningún correo sale a internet.

## Arquitectura

Monolito modular: Next.js (frontend) + FastAPI (API `/api/v1`) + PostgreSQL 16 con RLS + Celery/Redis + Nginx. Detalles en [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), modelo de datos en [docs/DATA_MODEL.md](docs/DATA_MODEL.md) y decisiones en [docs/ARCHITECTURE_DECISIONS.md](docs/ARCHITECTURE_DECISIONS.md). El plan del MVP, backlog, cronograma, costos y riesgos están en [docs/PLAN_FASE1.md](docs/PLAN_FASE1.md).

```
frontend/         Next.js 16, React 19, TypeScript, Tailwind 4
backend/          FastAPI, SQLAlchemy 2, Alembic, Celery
infrastructure/   Nginx y script de inicialización de PostgreSQL
scripts/          backup.sh y restore.sh
docs/             Documentación del producto y técnica
```

## Desarrollo y pruebas

### Backend

```bash
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
# Base de datos de pruebas con el rol de aplicación (ver .github/workflows/ci.yml)
export TEST_DATABASE_URL=postgresql+psycopg://vence360_app:vence360_app@localhost:5432/vence360_test
export TEST_DATABASE_MIGRATION_URL=postgresql+psycopg://vence360:vence360@localhost:5432/vence360_test
pytest
ruff check . && ruff format --check .
```

Las pruebas corren contra PostgreSQL real con el rol sin privilegios, de modo que las políticas RLS se verifican de verdad.

### Frontend

```bash
cd frontend
npm ci
npm run dev          # http://localhost:3000, redirige /api al backend en :8000
npm run build
npx playwright test  # E2E contra http://localhost (stack de Docker levantado)
```

## Backups

```bash
./scripts/backup.sh            # crea backups/vence360-<fecha>.dump
./scripts/restore.sh <archivo> # pide confirmación escribiendo RESTAURAR
```

## Seguridad

* Nunca subas `.env` ni credenciales reales. Usa `.env.example` como plantilla.
* La aplicación se conecta con un rol de PostgreSQL sin privilegios de dueño; las migraciones usan el rol dueño.
* En producción la API se niega a arrancar si `SECRET_KEY` o `METRICS_TOKEN` no están configurados correctamente.
