# Vence360: plan de la Fase 1 (MVP comercial)

> Controla tus vencimientos. Protege tu negocio.

Este documento responde a la sección 25 del prompt maestro: resumen ejecutivo, alcance del MVP, estructura del repositorio, backlog, cronograma, costos y riesgos. La arquitectura y los diagramas están en [ARCHITECTURE.md](ARCHITECTURE.md), el modelo de datos en [DATA_MODEL.md](DATA_MODEL.md) y las decisiones en [ARCHITECTURE_DECISIONS.md](ARCHITECTURE_DECISIONS.md).

## 1. Resumen ejecutivo

Vence360 es un SaaS B2B multiempresa para registrar, controlar y notificar con anticipación los vencimientos de una organización: contratos, licencias, pólizas, certificaciones, permisos, mantenimientos, obligaciones tributarias, dominios y certificados SSL, entre otros. Reemplaza el control en Excel, agendas y WhatsApp.

* **Mercado inicial:** Colombia (COP, `America/Bogota`, español), mipymes, firmas contables, consultorios, transporte, propiedad horizontal, tecnología, abogados, servicios y profesionales independientes.
* **Propuesta de valor:** evitar multas, pérdidas económicas e interrupciones operativas por vencimientos olvidados, con alertas por correo, un tablero claro y trazabilidad de renovaciones.
* **Modelo de negocio:** suscripción mensual o anual con planes Free, Básico (29.900 COP), Profesional (69.900 COP) y Empresarial (149.900 COP). Precios y límites son hipótesis parametrizables, no compromisos.
* **Estrategia:** lanzar un MVP pequeño y sólido que permita validar si los clientes pagan, antes de construir monetización avanzada (Fase 2) o integraciones e IA (Fase 3).

## 2. Alcance definitivo del MVP (Fase 1)

### Incluido

| # | Módulo | Alcance en el MVP |
|---|--------|-------------------|
| 1 | Infraestructura | Docker Compose con Nginx, frontend, backend, worker, beat, PostgreSQL, Redis y Mailpit (correo de desarrollo). Arranca con `docker compose up -d --build`. |
| 2 | Autenticación | Registro, login con correo y contraseña (Argon2id), JWT de acceso corto + refresh token rotativo y revocable, verificación de correo, recuperación de contraseña, bloqueo por intentos fallidos, rate limiting. |
| 3 | Multi-tenant | `tenant_id` en todas las tablas operativas, validación en backend y PostgreSQL Row Level Security como segunda barrera. |
| 4 | RBAC | Roles de sistema: superadmin SaaS, administrador de empresa, gestor, consulta y auditor. Permisos definidos en código. |
| 5 | Registro y onboarding | Registro de la organización (empresa, NIT opcional, sector, administrador, correo, teléfono, país, zona horaria, aceptación de términos y tratamiento de datos), creación automática del tenant, plan Free con prueba de 14 días configurable y datos de demostración opcionales. |
| 6 | Usuarios | Invitar, listar, cambiar rol y desactivar usuarios de la organización, respetando el límite del plan. |
| 7 | Catálogos | Categorías predeterminadas (17) y propias, sedes y áreas. |
| 8 | Obligaciones | CRUD, duplicar, archivar, cancelar, comentarios, historial de estados, responsables principal y suplente, filtros, paginación, exportación CSV protegida contra inyección de fórmulas. |
| 9 | Motor de vencimientos | Cálculo de estado con umbrales configurables por organización, periodicidades (única a bienal y personalizada), bisiestos, fin de mes y zona horaria. Tarea diaria con Celery Beat. |
| 10 | Alertas por correo | Reglas por defecto (90, 60, 30, 15, 7, 3, 1, 0 días y después del vencimiento), plantilla, idempotencia, reintentos, registro de entregas y errores, escalamiento al suplente. Notificaciones internas en la app. |
| 11 | Renovaciones | Registro de renovación con nueva fecha, costo real, observaciones, conservación del vencimiento anterior y recálculo de alertas. |
| 12 | Dashboard | Indicadores principales, distribución por estado y categoría, vencimientos por mes, próximos compromisos y actividad reciente, con semáforo con etiqueta textual. |
| 13 | Calendario | Vista mensual, semanal y agenda, filtros y exportación ICS. |
| 14 | Importación | Plantilla Excel/CSV, validación previa, errores por fila, detección de duplicados e importación parcial. |
| 15 | Auditoría básica | Eventos de sesión, intentos fallidos, cambios de obligaciones, renovaciones, permisos, exportaciones y configuración, con valores antes y después y `correlation_id`. |
| 16 | Landing | Página pública con propuesta de valor, beneficios, sectores, planes, preguntas frecuentes, contacto o demo, términos y política de privacidad (borradores para revisión legal). |
| 17 | Observabilidad mínima | `/health`, `/ready`, `/metrics` protegido, logs JSON con correlación. |
| 18 | Calidad | Pytest (incluye aislamiento entre organizaciones), Playwright para flujos clave y GitHub Actions. |

### Fuera del MVP (Fase 2 o posterior)

Pagos y Wompi, cupones, panel SaaS completo con MRR/ARR/churn, gestión documental en S3 (se deja la interfaz preparada), WhatsApp, webhooks, Teams, Telegram, reportes PDF avanzados, campos personalizados, MFA, SSO/OIDC externo, PWA e IA. En el MVP los planes existen y se aplican límites, pero el cambio de plan lo hace el superadmin manualmente.

### Supuestos e inconsistencias detectadas

1. **Estados vs. colores del semáforo.** El motor define 5 estados (vigente, próximo, en alerta, crítico, vencido) y el semáforo 6 colores. Se asigna: vigente = verde, próximo = amarillo, en alerta = naranja, crítico = naranja oscuro con etiqueta "Crítico", vencido = rojo, cancelado/archivado = gris, azul = informativo (renovada o sin fecha). Siempre con texto, no solo color.
2. **Proveedor OIDC.** El prompt pide un proveedor OAuth 2.0/OIDC, pero desplegar Keycloak en el MVP añade costo y complejidad. Se implementa autenticación propia segura y se deja una interfaz para OIDC en Fase 2 (ADR-004).
3. **Tablas de roles.** Las tablas `roles`, `permissions`, `user_roles`, `role_permissions` y `tenant_memberships` se solapan. En el MVP el rol vive en `tenant_memberships` y los permisos en código; las tablas de roles personalizados llegan con la necesidad real (ADR-005).
4. **Planes en Fase 1.** La monetización es Fase 2, pero el registro asigna un plan inicial. Se crean `plans` y `subscriptions` desde el MVP, sin pasarela de pago.
5. **Fechas legales.** Las categorías tributarias y regulatorias no traen calendarios legales precargados: el usuario registra sus fechas.
6. **Documentos.** La gestión documental es Fase 2; la evidencia de renovación queda como texto u opcional hasta entonces.
7. **Textos legales.** Términos y política de privacidad son borradores y requieren revisión de un abogado antes de producción (Ley 1581 de 2012).

## 6. Estructura del repositorio

```
vence360/
├── frontend/                 Next.js (App Router), TypeScript, Tailwind
├── backend/
│   ├── app/
│   │   ├── api/              Routers FastAPI (/api/v1/...)
│   │   ├── core/             Configuración, BD, logging, errores, middleware
│   │   ├── models/           Modelos SQLAlchemy
│   │   ├── schemas/          Esquemas Pydantic
│   │   ├── services/         Lógica de negocio
│   │   ├── repositories/     Acceso a datos reutilizable
│   │   ├── security/         Contraseñas, tokens, RBAC, rate limiting
│   │   ├── workers/          Celery (motor de vencimientos, alertas)
│   │   └── integrations/     Adaptadores externos (correo, S3, WhatsApp)
│   ├── migrations/           Alembic
│   └── tests/                Pytest
├── infrastructure/
│   ├── nginx/                Proxy inverso
│   ├── monitoring/           Prometheus/Grafana (Fase 2)
│   └── docker/postgres/      Script de inicialización (rol de aplicación)
├── scripts/                  Backup, restauración, utilidades
├── docs/
├── .github/workflows/        CI
├── docker-compose.yml
├── .env.example
└── README.md / CHANGELOG.md
```

## 7. Backlog priorizado (historias de usuario)

Prioridad: P0 = imprescindible para el MVP, P1 = deseable en el MVP. Cada historia se considera terminada solo con pruebas.

| ID | Etapa | Historia | Criterio de aceptación | Prio |
|----|-------|----------|------------------------|------|
| HU-01 | 1 | Como desarrollador quiero levantar todo con `docker compose up -d --build` | Todos los servicios quedan sanos y `/api/v1/health` responde 200 | P0 |
| HU-02 | 2 | Como dueño de empresa quiero registrar mi organización | Se crea tenant, usuario admin, membresía y suscripción Free en prueba; se envía correo de verificación | P0 |
| HU-03 | 2 | Como usuario quiero iniciar sesión y cerrarla | Login devuelve tokens; logout revoca el refresh; 5 fallos bloquean temporalmente | P0 |
| HU-04 | 2 | Como usuario quiero recuperar mi contraseña | Enlace de un solo uso con expiración; revoca sesiones | P0 |
| HU-05 | 2 | Como plataforma quiero aislar los datos de cada organización | Un usuario de A recibe 404 al pedir recursos de B; RLS bloquea aunque falte un filtro | P0 |
| HU-06 | 2 | Como admin quiero invitar usuarios y asignar roles | Respeta límite del plan; consulta y auditor no modifican | P0 |
| HU-07 | 3 | Como gestor quiero crear, editar, duplicar, archivar y cancelar obligaciones | Validaciones, historial de estado y auditoría | P0 |
| HU-08 | 3 | Como admin quiero categorías, sedes y áreas | 17 categorías por defecto, propias por tenant | P0 |
| HU-09 | 4 | Como empresa quiero que el estado se calcule solo | Umbrales configurables; pruebas de bisiesto, fin de mes, zona horaria | P0 |
| HU-10 | 4 | Como responsable quiero recibir alertas por correo | Sin duplicados (idempotencia), reintentos, registro, escalamiento | P0 |
| HU-11 | 5 | Como gestor quiero registrar una renovación | Conserva vencimiento anterior, recalcula estado y alertas | P0 |
| HU-12 | 5 | Como admin quiero ver un tablero ejecutivo | Indicadores y gráficos filtrables | P0 |
| HU-13 | 5 | Como usuario quiero un calendario y exportar ICS | Vistas mes/semana/agenda; ICS válido | P1 |
| HU-14 | 6 | Como admin quiero importar desde Excel | Vista previa, errores por fila, duplicados, importación parcial | P0 |
| HU-15 | 6 | Como auditor quiero consultar la trazabilidad | Lista filtrable de auditoría, solo lectura, exportable | P1 |
| HU-16 | 7 | Como visitante quiero conocer Vence360 y registrarme | Landing con planes, FAQ, contacto, legales | P0 |
| HU-17 | 7 | Como prospecto quiero ver datos de demostración | Empresa Demo SAS con 50 obligaciones ficticias | P1 |
| HU-18 | 7 | Como operador quiero CI y backups | GitHub Actions verde; script de backup y restauración probado | P0 |

## 8. Cronograma estimado

Estimación para un desarrollador full stack asistido por IA, con revisión semanal del dueño del producto. Son semanas de calendario aproximadas.

| Etapa | Contenido | Duración |
|-------|-----------|----------|
| 0 | Planificación y documentación (este documento) | 1 día |
| 1 | Infraestructura Docker, PostgreSQL, backend base, observabilidad mínima | 2 a 3 días |
| 2 | Autenticación, multi-tenant con RLS, RBAC, registro, usuarios, auditoría base | 1 semana |
| 3 | Obligaciones, catálogos, comentarios, historial, exportación | 1 semana |
| 4 | Motor de vencimientos y alertas por correo (Celery) | 1 semana |
| 5 | Renovaciones, dashboard y calendario | 1 a 1,5 semanas |
| 6 | Importación Excel/CSV y auditoría consultable | 1 semana |
| 7 | Landing, onboarding, datos demo, Playwright, CI, backups, checklist de producción | 1 semana |
| | **Total MVP** | **6 a 8 semanas** |

## 9. Costos estimados de infraestructura (mensuales)

Valores aproximados a diciembre de 2026, sin IVA; deben verificarse con cada proveedor antes de contratar. No se ha contratado ningún servicio.

| Escenario | Componentes | Costo aproximado |
|-----------|-------------|------------------|
| Piloto (0 a 50 organizaciones) | 1 VPS de 2 vCPU y 4 GB (Hetzner, DigitalOcean, Lightsail o capa gratuita de OCI), todo en Docker Compose; correo transaccional (Amazon SES ~0,10 USD por 1.000 correos o capa gratuita de Brevo); backups en almacenamiento S3 compatible; dominio | 10 a 30 USD |
| Crecimiento (50 a 500) | VPS de 4 vCPU y 8 GB, PostgreSQL gestionado pequeño, almacenamiento S3 para documentos, monitoreo con Grafana Cloud capa gratuita | 60 a 150 USD |
| Escala (500 a 1.000+) | 2 nodos de aplicación con balanceador, PostgreSQL gestionado con réplica, Redis gestionado | 250 a 500 USD |

Referencia de margen: con 30 clientes en plan Básico el ingreso es cercano a 900.000 COP al mes, suficiente para cubrir el escenario piloto con margen amplio. WhatsApp Business API cobra por conversación y se controlará con cuotas por plan (Fase 2).

## 10. Riesgos y decisiones técnicas

| Riesgo | Impacto | Mitigación |
|--------|---------|------------|
| Fuga de datos entre organizaciones | Crítico | Filtro por tenant en backend + RLS en PostgreSQL con un rol de aplicación sin `BYPASSRLS` + pruebas automáticas de aislamiento |
| Alertas duplicadas o no enviadas | Alto | Clave de idempotencia única por obligación, regla y fecha; reintentos con backoff; registro de errores; métrica de última ejecución |
| Errores de fechas (bisiestos, fin de mes, zona horaria) | Alto | Fechas de vencimiento como `date`, cálculo en la zona horaria del tenant, pruebas unitarias dedicadas |
| Correos en spam | Medio | SPF, DKIM y DMARC en el dominio de envío; proveedor transaccional reputado |
| Baja disposición a pagar | Alto | MVP pequeño, plan Free limitado, medir conversión antes de invertir en Fase 2 |
| Cumplimiento Ley 1581 | Alto | Registro de consentimientos, política de tratamiento, solicitudes de titulares; revisión legal antes de producción |
| Dependencia de proveedor | Medio | Solo componentes abiertos y Docker; S3 y SMTP detrás de adaptadores |
| Complejidad excesiva | Medio | Monolito modular, sin microservicios ni Kubernetes en el MVP |
| Pérdida de datos | Alto | Backups diarios con `pg_dump` cifrado fuera del servidor (RPO 24 h), procedimiento de restauración probado (RTO 4 h) |

Las decisiones detalladas están en [ARCHITECTURE_DECISIONS.md](ARCHITECTURE_DECISIONS.md).
