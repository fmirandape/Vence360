# Checklist de paso a producción

Esta lista es lo que falta (o hay que verificar) antes de abrir Vence360 a clientes reales. El MVP corre completo con `docker compose up -d --build`, pero esa configuración es de **desarrollo**: usa Mailpit, HTTP sin TLS y contraseñas de ejemplo.

Marca cada ítem solo cuando esté hecho y verificado en el entorno real. Nada de esta lista implica contratar servicios: cada decisión de proveedor y costo requiere aprobación del dueño del producto.

Leyenda: ✅ ya resuelto en el código del MVP · ⬜ pendiente de hacer o decidir.

## 1. Secretos y configuración
- ✅ La API no arranca en `ENVIRONMENT=production` si `SECRET_KEY` tiene menos de 32 caracteres o `METRICS_TOKEN` está vacío.
- ⬜ Generar `SECRET_KEY`, `POSTGRES_PASSWORD`, `POSTGRES_APP_PASSWORD` y `METRICS_TOKEN` aleatorios y guardarlos en un gestor de secretos (no en el repositorio ni en chats).
- ⬜ `ENVIRONMENT=production`, `FRONTEND_URL` y `CORS_ORIGINS` con el dominio definitivo.
- ⬜ `DEMO_PASSWORD` vacío o propio del entorno de demo; no cargar `seed_demo` en la base de producción salvo que se decida tener una demo pública (en ese caso, en una organización aparte, ver sección 7).
- ⬜ Rotar cualquier secreto que haya circulado durante el desarrollo.

## 2. Dominio, TLS y Nginx
- ⬜ Dominio propio y certificado TLS (por ejemplo Let's Encrypt). Hoy Nginx solo escucha en el puerto 80.
- ⬜ Redirección de HTTP a HTTPS y activar `Strict-Transport-Security` (la línea está comentada en `infrastructure/nginx/nginx.conf`).
- ✅ Cabeceras `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` y `Permissions-Policy`.
- ✅ Límites de solicitudes por zona (ADR-014) y tamaño máximo de archivos de importación (3 MB).
- ⬜ Revisar una `Content-Security-Policy` para el frontend.
- ⬜ Quitar del `docker-compose` de producción el servicio `mailpit` y su puerto 8025.

## 3. Correo
- ⬜ Elegir proveedor SMTP transaccional y configurar `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_USE_TLS=true` y `EMAIL_FROM` con un dominio propio.
- ⬜ Registros SPF, DKIM y DMARC del dominio remitente.
- ⬜ `SALES_EMAIL` con el buzón comercial que atiende las solicitudes de demo.
- ✅ El motor reintenta con espera exponencial y registra cada intento; la organización demo nunca envía correos.
- ⬜ Probar en producción: verificación de correo, recuperación de contraseña, invitación, aviso de vencimiento y acuse del formulario de contacto.

## 4. Base de datos y respaldos
- ✅ La aplicación usa el rol `vence360_app` sin `BYPASSRLS`; las migraciones usan el rol dueño. RLS con `FORCE` en las tablas por organización.
- ⬜ PostgreSQL gestionado o servidor con discos cifrados y acceso solo desde la red privada.
- ⬜ Programar `scripts/backup.sh` (diario como mínimo), copiar los respaldos fuera del servidor y cifrarlos.
- ⬜ Hacer una restauración de prueba con `scripts/restore.sh` y documentar el tiempo que tomó.
- ⬜ Definir retención de respaldos y de registros (auditoría, notificaciones, solicitudes de contacto).

## 5. Seguridad de la aplicación
- ✅ Argon2id, JWT de 15 minutos, refresh opaco rotativo con detección de reutilización, bloqueo por intentos fallidos.
- ✅ Aislamiento entre organizaciones con RLS y validación explícita de referencias; pruebas automáticas de aislamiento.
- ✅ Auditoría de acciones sensibles sin guardar contraseñas ni tokens.
- ✅ Formulario público con consentimiento obligatorio, campo trampa contra bots y límite por IP y por correo.
- ⬜ Revisión de seguridad externa o pentest antes de recibir datos reales de clientes.
- ⬜ Ejecutar `npm audit` y `pip-audit` (o equivalente) en cada despliegue y definir quién atiende las alertas.
- ⬜ Crear el primer superadministrador directamente en la base (`UPDATE users SET is_superadmin = true ...`) y protegerlo con una contraseña larga; la autenticación de dos factores queda para la Fase 2.

## 6. Legal y datos personales (Colombia)
- ⬜ Revisión profesional de los textos de `/terminos` y `/privacidad` (Ley 1581 de 2012 y decretos reglamentarios). Los textos actuales son una base y **no** constituyen una certificación de cumplimiento.
- ⬜ Definir responsable y encargado del tratamiento, canal de atención de consultas y reclamos, y evaluar la inscripción en el Registro Nacional de Bases de Datos.
- ⬜ Política de retención y borrado de datos (incluidas las solicitudes de contacto) y procedimiento para atender solicitudes de los titulares.
- ⬜ Actualizar `TERMS_VERSION` y `PRIVACY_VERSION` en el backend cuando cambien los textos.

## 7. Entorno de demostración
- ✅ `python -m app.cli.seed_demo` crea "Empresa Demo SAS" con 50 obligaciones ficticias, correos en el dominio reservado `.example` y la marca `is_demo` (no envía correos ni invitaciones, y la app muestra un aviso).
- ⬜ Decidir si habrá una demo pública. Si la hay: instancia o base separada de producción, contraseña propia del entorno y reinicio periódico con `--reset`.

## 8. Operación y monitoreo
- ✅ `/api/v1/health`, `/api/v1/ready` y `/api/v1/metrics` (protegido con token); logs JSON con id de correlación.
- ⬜ Monitoreo externo de disponibilidad y alertas (caída de la API, del worker o de Celery Beat, cola de correos con fallos).
- ⬜ Centralizar logs con retención definida.
- ⬜ Verificar que Celery Beat corre una sola instancia (si hay varios servidores).
- ⬜ Plan de despliegue con migraciones (`alembic upgrade head`) y de reversión.

## 9. Pagos y planes
- ✅ Planes y límites parametrizados en la base (precios en COP).
- ⬜ Integración de pagos (por ejemplo Wompi) en Fase 2, con credenciales de pruebas primero. Hoy no hay cobros: las suscripciones se gestionan a mano.

## 10. Verificación final
- ⬜ CI en verde (backend, frontend y E2E) sobre el commit que se despliega.
- ⬜ Prueba de humo en producción: registro, verificación de correo, crear una obligación, recibir su aviso, renovar, importar un Excel pequeño y consultar la auditoría.
- ⬜ Registrar en `docs/PROGRESS.md` la fecha y versión desplegada.
