#!/bin/sh
# Restaura un backup creado con backup.sh. REEMPLAZA los datos actuales.
# Uso: ./scripts/restore.sh backups/vence360-AAAAMMDDTHHMMSSZ.dump
set -eu
FILE="${1:?Indica el archivo .dump}"
printf "Esto reemplazará la base de datos actual. Escribe RESTAURAR para continuar: "
read -r CONFIRM
[ "$CONFIRM" = "RESTAURAR" ] || { echo "Cancelado"; exit 1; }
docker compose stop backend worker beat
docker compose exec -T postgres sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner' < "$FILE"
docker compose start backend worker beat
echo "Restauración completada desde $FILE"
