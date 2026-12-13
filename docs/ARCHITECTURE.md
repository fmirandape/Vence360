# Arquitectura de Vence360

## 3. Arquitectura tecnológica

Monolito modular desplegado con Docker Compose, portable a cualquier VPS o nube (AWS, OCI, GCP, Azure).

| Capa | Tecnología | Versión objetivo (dic. 2026) |
|------|------------|------------------------------|
| Frontend | Next.js (App Router), React, TypeScript | Next 16, React 19 |
| Estilos y UI | Tailwind CSS, componentes al estilo shadcn/ui, Lucide, Recharts, tipografía Inter | Tailwind 4 |
| Backend | Python, FastAPI, Pydantic v2 | Python 3.12, FastAPI 0.16x |
| ORM y migraciones | SQLAlchemy 2, Alembic, psycopg 3 | |
| Base de datos | PostgreSQL con Row Level Security | 16 |
| Tareas | Celery (worker y beat) sobre Redis | Celery 5.x, Redis 7 |
| Correo | SMTP (Mailpit en desarrollo; SES, Brevo u otro en producción) | |
| Documentos | Almacenamiento compatible con S3 (MinIO o S3) en Fase 2 | |
| Proxy | Nginx (TLS en producción, cabeceras de seguridad) | 1.27 |
| CI/CD | GitHub Actions | |
| Pruebas | Pytest, Playwright | |

### Módulos del backend

`auth`, `tenants`, `users`, `catalog` (categorías, sedes, áreas), `obligations`, `renewals`, `expiry_engine`, `notifications`, `dashboard`, `calendar`, `imports`, `audit`, `admin`, `health`. Cada módulo tiene router, esquemas y servicio; se comunican por servicios, no por llamadas HTTP internas.

## 4. Diagrama de componentes

```mermaid
flowchart LR
    U[Usuario web / móvil] -->|HTTPS| N[Nginx<br/>TLS, cabeceras, rate limit]
    N -->|/| F[Frontend Next.js]
    N -->|/api/v1| B[Backend FastAPI]
    F -->|fetch /api/v1| N
    B --> P[(PostgreSQL 16<br/>RLS por tenant)]
    B --> R[(Redis)]
    B -.->|encola| R
    W[Celery worker<br/>alertas, importaciones] --> R
    W --> P
    S[Celery beat<br/>motor diario] --> R
    W --> M[Adaptador de correo<br/>SMTP / Mailpit]
    W -.->|Fase 2| WA[WhatsApp Business API]
    W -.->|Fase 2| WH[Webhooks]
    B -.->|Fase 2| S3[(Almacenamiento S3)]
    B --> O[/health /ready /metrics/]
```

### Flujo de una petición autenticada

```mermaid
sequenceDiagram
    participant C as Cliente
    participant A as FastAPI
    participant DB as PostgreSQL
    C->>A: GET /api/v1/obligations (Bearer JWT, X-Tenant-ID opcional)
    A->>A: Valida JWT (firma, expiración, tipo)
    A->>DB: SET LOCAL app.current_user_id
    A->>DB: Busca membresía activa del usuario en el tenant
    A->>A: Verifica permiso RBAC (obligations:read)
    A->>DB: SET LOCAL app.current_tenant_id
    A->>DB: SELECT ... WHERE tenant_id = :t (RLS lo vuelve a filtrar)
    A-->>C: 200 + X-Correlation-ID
```

## Modelo multi-tenant

* Base de datos compartida y esquema compartido, con columna `tenant_id` (UUID) en cada tabla operativa e índices compuestos que empiezan por `tenant_id`.
* **Primera barrera (aplicación):** cada endpoint obtiene el tenant de la membresía validada del usuario, nunca de un parámetro sin verificar. Los servicios filtran siempre por `tenant_id`.
* **Segunda barrera (base de datos):** PostgreSQL Row Level Security con `FORCE ROW LEVEL SECURITY`. La aplicación se conecta con el rol `vence360_app`, que no es dueño de las tablas ni tiene `BYPASSRLS`. Las políticas comparan `tenant_id` con `current_setting('app.current_tenant_id')`, fijado con `SET LOCAL` en cada transacción. Si un desarrollador olvida un filtro, la base de datos devuelve cero filas.
* Las migraciones se ejecutan con el rol dueño (`vence360`), separado del rol de ejecución.
* El superadministrador no ve datos de clientes por defecto. El acceso excepcional (Fase 2) exigirá motivo y quedará auditado.

## Modelo de seguridad

| Control | Implementación |
|---------|----------------|
| Contraseñas | Argon2id, mínimo 10 caracteres con letras y números; nunca se registran en logs |
| Sesiones | JWT de acceso (15 min) + refresh token opaco (30 días) guardado como hash SHA-256, rotativo y revocable; logout y cambio de contraseña revocan |
| Fuerza bruta | Bloqueo de la cuenta 15 min tras 5 intentos fallidos; rate limiting por IP en endpoints de autenticación |
| Verificación y recuperación | Tokens aleatorios de un solo uso guardados como hash, con expiración (24 h y 1 h) |
| RBAC | Permisos por rol definidos en código y verificados en cada endpoint |
| Aislamiento | Filtro en backend + RLS + pruebas automáticas |
| Entrada | Validación Pydantic, ORM parametrizado (sin SQL concatenado) |
| XSS | React escapa por defecto; CSP y cabeceras en Nginx |
| CSRF | La API usa tokens Bearer, no cookies de sesión, por lo que no aplica CSRF clásico; si se adoptan cookies se agregará token CSRF |
| CORS | Lista explícita de orígenes desde configuración |
| Cabeceras | `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, HSTS en producción |
| Secretos | Variables de entorno; `.env.example` sin valores reales; la app rechaza arrancar en producción con secretos por defecto |
| Auditoría | Tabla `audit_logs` con evento, tenant, usuario, acción, entidad, valores antes y después, resultado, IP y `correlation_id`; sin contraseñas ni tokens |
| Dependencias | Escaneo con `pip-audit` y `npm audit` en CI |
| Exportaciones CSV | Prefijo `'` en celdas que comienzan con `=`, `+`, `-`, `@`, tabulación o retorno |

Referencias: OWASP Top 10 y OWASP ASVS nivel 2 como objetivo.

## Observabilidad

* `GET /api/v1/health`: proceso vivo.
* `GET /api/v1/ready`: verifica PostgreSQL y Redis.
* `GET /api/v1/metrics`: métricas en formato Prometheus, protegidas por token (`METRICS_TOKEN`).
* Logs JSON en stdout con `correlation_id`, tenant y usuario cuando existen.
* Fase 2: Prometheus, Grafana, OpenTelemetry y Sentry (o GlitchTip autoalojado).
