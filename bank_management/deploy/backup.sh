#!/usr/bin/env bash
# Backs up the database and the uploaded documents.
# Usage (from the bank_management folder, with the .env values loaded):
#   set -a; . ./.env; set +a; ./deploy/backup.sh
# Optional: BACKUP_DIR (default ~/bank_backups), KEEP_DAYS (default 14).
set -euo pipefail

: "${DATABASE_URL:?DATABASE_URL is not set}"
BACKUP_DIR="${BACKUP_DIR:-$HOME/bank_backups}"
KEEP_DAYS="${KEEP_DAYS:-14}"
STAMP="$(date +%Y%m%d_%H%M%S)"

umask 077   # backups contain customer documents: owner-only files
mkdir -p "$BACKUP_DIR"

pg_dump --format=custom --no-owner --file "$BACKUP_DIR/db_$STAMP.dump" "$DATABASE_URL"

if [ -n "${DJANGO_MEDIA_ROOT:-}" ] && [ -d "$DJANGO_MEDIA_ROOT" ]; then
  tar -czf "$BACKUP_DIR/media_$STAMP.tar.gz" -C "$DJANGO_MEDIA_ROOT" .
fi

find "$BACKUP_DIR" -type f \( -name 'db_*.dump' -o -name 'media_*.tar.gz' \) -mtime +"$KEEP_DAYS" -delete
echo "Backup written to $BACKUP_DIR ($STAMP)"