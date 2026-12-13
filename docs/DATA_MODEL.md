# Modelo de datos de Vence360

## 5. Modelo entidad-relación

Convenciones: claves primarias UUID, `created_at` y `updated_at` en UTC (`timestamptz`), fechas de vencimiento como `date` (sin hora, interpretadas en la zona horaria del tenant), `tenant_id` en toda tabla operativa con RLS, eliminación lógica con `deleted_at` o `archived_at` donde aplica, y montos como `numeric(14,2)` con moneda ISO 4217.

### Diagrama del MVP (Fase 1)

```mermaid
erDiagram
    TENANTS ||--o{ TENANT_MEMBERSHIPS : tiene
    USERS ||--o{ TENANT_MEMBERSHIPS : pertenece
    USERS ||--o{ AUTH_TOKENS : posee
    PLANS ||--o{ SUBSCRIPTIONS : define
    TENANTS ||--o{ SUBSCRIPTIONS : contrata
    TENANTS ||--|| TENANT_SETTINGS : configura
    TENANTS ||--o{ DEPARTMENTS : tiene
    TENANTS ||--o{ LOCATIONS : tiene
    TENANTS ||--o{ CATEGORIES : tiene
    TENANTS ||--o{ OBLIGATIONS : registra
    CATEGORIES ||--o{ OBLIGATIONS : clasifica
    DEPARTMENTS ||--o{ OBLIGATIONS : responde
    LOCATIONS ||--o{ OBLIGATIONS : ubica
    USERS ||--o{ OBLIGATIONS : "responsable / suplente"
    OBLIGATIONS ||--o{ OBLIGATION_RENEWALS : renueva
    OBLIGATIONS ||--o{ OBLIGATION_COMMENTS : comenta
    OBLIGATIONS ||--o{ OBLIGATION_STATUS_HISTORY : cambia
    TENANTS ||--o{ NOTIFICATION_RULES : define
    OBLIGATIONS ||--o{ NOTIFICATION_QUEUE : genera
    NOTIFICATION_QUEUE ||--o{ NOTIFICATION_LOGS : registra
    USERS ||--o{ NOTIFICATION_PREFERENCES : prefiere
    TENANTS ||--o{ IMPORT_JOBS : importa
    TENANTS ||--o{ AUDIT_LOGS : audita
    USERS ||--o{ CONSENTS : otorga

    TENANTS {
        uuid id PK
        string name
        string slug UK
        string tax_id "NIT, opcional"
        string sector
        string country "CO"
        string timezone "America/Bogota"
        string currency "COP"
        string status "active|suspended|deleted"
        timestamptz created_at
    }
    USERS {
        uuid id PK
        citext email UK
        string full_name
        string phone
        string password_hash
        bool is_superadmin
        bool is_active
        timestamptz email_verified_at
        int failed_login_attempts
        timestamptz locked_until
        timestamptz last_login_at
    }
    TENANT_MEMBERSHIPS {
        uuid id PK
        uuid tenant_id FK
        uuid user_id FK
        string role "admin|gestor|consulta|auditor"
        string status "active|invited|disabled"
    }
    AUTH_TOKENS {
        uuid id PK
        uuid user_id FK
        string kind "refresh|email_verify|password_reset|invite"
        string token_hash UK
        timestamptz expires_at
        timestamptz used_at
    }
    PLANS {
        uuid id PK
        string code UK
        string name
        numeric price_monthly
        numeric price_yearly
        int max_obligations
        int max_users
        jsonb features
        bool is_active
    }
    SUBSCRIPTIONS {
        uuid id PK
        uuid tenant_id FK
        uuid plan_id FK
        string status "trialing|active|past_due|canceled"
        string billing_cycle
        timestamptz trial_ends_at
        timestamptz current_period_end
    }
    TENANT_SETTINGS {
        uuid tenant_id PK
        int threshold_upcoming "30"
        int threshold_alert "15"
        int threshold_critical "7"
        int_array alert_offsets "90,60,30,15,7,3,1,0"
        time send_window_start
        time send_window_end
    }
    OBLIGATIONS {
        uuid id PK
        uuid tenant_id FK
        string code
        string name
        text description
        uuid category_id FK
        string subcategory
        uuid location_id FK
        uuid department_id FK
        uuid owner_id FK
        uuid backup_owner_id FK
        string provider
        date start_date
        date due_date
        date renewal_date
        string periodicity
        int custom_interval_days
        string criticality "baja|media|alta|critica"
        string lifecycle "activa|renovada|archivada|cancelada"
        string status "vigente|proximo|alerta|critico|vencido"
        numeric estimated_value
        string currency
        text consequences
        text notes
        string_array tags
        uuid created_by FK
        timestamptz archived_at
    }
    OBLIGATION_RENEWALS {
        uuid id PK
        uuid tenant_id FK
        uuid obligation_id FK
        date previous_due_date
        date new_due_date
        date renewed_on
        numeric actual_cost
        text notes
        uuid renewed_by FK
    }
    OBLIGATION_STATUS_HISTORY {
        uuid id PK
        uuid tenant_id FK
        uuid obligation_id FK
        string from_status
        string to_status
        string reason
        timestamptz changed_at
    }
    NOTIFICATION_QUEUE {
        uuid id PK
        uuid tenant_id FK
        uuid obligation_id FK
        string channel "email|in_app"
        string idempotency_key UK
        string status "pending|sent|failed"
        int attempts
        timestamptz scheduled_for
    }
    AUDIT_LOGS {
        uuid id PK
        uuid tenant_id FK "nullable: plataforma"
        uuid user_id FK
        string action
        string entity_type
        string entity_id
        jsonb before
        jsonb after
        string result "success|failure"
        string ip
        string correlation_id
        timestamptz created_at
    }
```

### Tablas por fase

| Fase | Tablas |
|------|--------|
| 1 (MVP) | tenants, tenant_settings, users, tenant_memberships, auth_tokens, consents, plans, subscriptions, departments, locations, categories, obligations, obligation_renewals, obligation_comments, obligation_status_history, notification_rules, notification_templates, notification_queue, notification_logs, notification_preferences, import_jobs, audit_logs, system_settings |
| 2 | plan_features, payments, payment_events, coupons, documents, document_versions, usage_metrics, custom_fields, custom_field_values, roles, permissions, role_permissions (roles personalizados) |
| 3 | webhook_endpoints, webhook_deliveries |

### Índices clave

* `obligations (tenant_id, due_date)`, `(tenant_id, status)`, `(tenant_id, owner_id)`, `(tenant_id, category_id)` y único parcial `(tenant_id, code) WHERE code IS NOT NULL`.
* `tenant_memberships` único `(tenant_id, user_id)`.
* `notification_queue` único `idempotency_key` = `obligation_id:regla:fecha_objetivo:canal:destinatario`.
* `audit_logs (tenant_id, created_at DESC)`.
* `users` único `lower(email)`.

### Row Level Security

Todas las tablas con `tenant_id` tienen:

```sql
ALTER TABLE <t> ENABLE ROW LEVEL SECURITY;
ALTER TABLE <t> FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON <t>
  USING (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid)
  WITH CHECK (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid);
```

`tenant_memberships` permite además ver las filas propias (`user_id = app.current_user_id`) para que el login pueda listar las organizaciones del usuario. `audit_logs` admite filas con `tenant_id` nulo para eventos de plataforma (por ejemplo, intento fallido con un correo inexistente). Las tablas globales (`users`, `plans`, `auth_tokens`, `tenants`) no llevan RLS y solo se acceden desde servicios controlados; `tenants` no expone listados a usuarios no superadmin.

## Etapa 7: contacto y demo (migración 0006)

- `tenants.is_demo` (boolean, por defecto `false`): organización con datos ficticios; no envía correos ni invitaciones (ADR-016).
- `contact_requests`: solicitudes de demo o contacto desde la landing. Campos: `kind` (demo|contacto), `name`, `company`, `email`, `phone`, `sector`, `company_size`, `message`, `accept_privacy`, `privacy_version`, `status` (nuevo|contactado|descartado), `ip`, `user_agent`, `created_at`, `updated_at`. Sin `tenant_id` ni RLS (dato de plataforma, solo superadministrador); la aplicación no puede borrar filas.
