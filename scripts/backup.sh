#!/bin/sh
# Copia de seguridad de PostgreSQL (formato custom, comprimido).
# Uso: ./scripts/backup.sh [directorio]   (por defecto ./backups)
# En producción: programar a diario con cron y copiar el archivo fuera del servidor (S3 compatible, cifrado).
set -eu
DIR="${1:-./backups}"
mkdir -p "$DIR"
FILE="$DIR/vence360-$(date -u +%Y%m%dT%H%M%SZ).dump"
docker compose exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$FILE"
echo "Backup creado: $FILE ($(du -h "$FILE" | cut -f1))"
