#!/usr/bin/env bash
# PitchBox Nightly 03:00 AM IST Database Backup Runbook
# Dumps PostgreSQL 16 via local Unix domain socket and syncs to Cloudflare R2 via rclone.
set -euo pipefail

BACKUP_DIR="/var/backups/pitchbox"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
DB_NAME="pitchbox_db"
DB_USER="pitchbox_user"
R2_REMOTE="r2:pitchbox-backups/daily"

mkdir -p "$BACKUP_DIR"

echo "[$(date -u)] Starting PitchBox database backup..."
pg_dump -U "$DB_USER" -d "$DB_NAME" | gzip > "$BACKUP_DIR/pitchbox_$TIMESTAMP.sql.gz"

echo "[$(date -u)] Syncing compressed archive to Cloudflare R2 ($R2_REMOTE)..."
rclone copy "$BACKUP_DIR/pitchbox_$TIMESTAMP.sql.gz" "$R2_REMOTE/"

echo "[$(date -u)] Enforcing 14-day rolling retention..."
find "$BACKUP_DIR" -type f -name "*.sql.gz" -mtime +14 -delete
rclone delete --min-age 14d "$R2_REMOTE/"

echo "[$(date -u)] Backup and retention pruning completed successfully."
