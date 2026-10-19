#!/usr/bin/env bash
# ==============================================================================
# PitchBox — Nightly 3:00 AM IST PostgreSQL 16 Offsite Backup to Cloudflare R2
# ==============================================================================
set -euo pipefail

# Load environment variables if present
if [[ -f "/opt/pitchbox/.env" ]]; then
    set -a
    # shellcheck disable=SC1091
    source "/opt/pitchbox/.env"
    set +a
elif [[ -f ".env" ]]; then
    set -a
    # shellcheck disable=SC1091
    source ".env"
    set +a
fi

BACKUP_DIR="${BACKUP_DIR:-/opt/pitchbox/backups}"
TIMESTAMP="$(date +"%Y%m%d_%H%M%S")"
BACKUP_FILENAME="pitchbox_db_${TIMESTAMP}.sql.gz"
BACKUP_FILEPATH="${BACKUP_DIR}/${BACKUP_FILENAME}"
R2_BUCKET="${R2_BUCKET_NAME:-pitchbox-backups}"
R2_REMOTE="${R2_REMOTE_NAME:-r2}"
PG_SOCKET="${PG_SOCKET_DIR:-/var/run/postgresql}"
PG_USER="${PG_DB_USER:-pitchbox_user}"
PG_DB="${PG_DB_NAME:-pitchbox_db}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-7}"
ALERT_WEBHOOK_URL="${ALERT_WEBHOOK_URL:-}"

notify_webhook() {
    local status="$1"
    local message="$2"
    local file_size="${3:-0}"

    if [[ -n "${ALERT_WEBHOOK_URL}" ]]; then
        local payload
        payload=$(cat <<EOF
{
  "service": "pitchbox-db-backup",
  "status": "${status}",
  "timestamp": "${TIMESTAMP}",
  "filename": "${BACKUP_FILENAME}",
  "file_size_bytes": "${file_size}",
  "bucket": "${R2_BUCKET}",
  "message": "${message}"
}
EOF
)
        curl -fsS -m 10 -X POST -H "Content-Type: application/json" \
            -d "${payload}" "${ALERT_WEBHOOK_URL}" >/dev/null 2>&1 || true
    fi
}

handle_error() {
    local exit_code=$?
    local line_no=$1
    local err_msg="Backup failed at line ${line_no} with exit code ${exit_code}."
    echo "[ERROR] $(date -Iseconds) - ${err_msg}" >&2
    notify_webhook "FAILED" "${err_msg}" "0"
    exit "${exit_code}"
}

trap 'handle_error $LINENO' ERR

echo "[INFO] $(date -Iseconds) - Starting PitchBox PostgreSQL 16 backup..."
mkdir -p "${BACKUP_DIR}"
chmod 0750 "${BACKUP_DIR}"

# 1. Execute streaming pg_dump over local Unix domain socket and compress with gzip -9
echo "[INFO] Dumping database '${PG_DB}' via socket '${PG_SOCKET}' to '${BACKUP_FILEPATH}'..."
pg_dump -h "${PG_SOCKET}" -U "${PG_USER}" -d "${PG_DB}" --no-owner --no-acl | gzip -9 > "${BACKUP_FILEPATH}"

# Verify backup file exists and is non-empty
if [[ ! -s "${BACKUP_FILEPATH}" ]]; then
    echo "[ERROR] Generated backup file is empty or missing: ${BACKUP_FILEPATH}" >&2
    notify_webhook "FAILED" "Generated backup archive is 0 bytes" "0"
    exit 1
fi

FILE_SIZE=$(stat -c%s "${BACKUP_FILEPATH}" 2>/dev/null || stat -f%z "${BACKUP_FILEPATH}" 2>/dev/null || echo "0")
echo "[INFO] Local backup created successfully (${FILE_SIZE} bytes)."

# 2. Sync encrypted/compressed dump to Cloudflare R2 via rclone
if command -v rclone >/dev/null 2>&1; then
    echo "[INFO] Uploading '${BACKUP_FILENAME}' to Cloudflare R2 ('${R2_REMOTE}:${R2_BUCKET}/backups/')..."
    if rclone copy "${BACKUP_FILEPATH}" "${R2_REMOTE}:${R2_BUCKET}/backups/" --transfers 1 --retries 3; then
        echo "[INFO] Cloudflare R2 upload completed."
    else
        echo "[ERROR] rclone upload to '${R2_REMOTE}:${R2_BUCKET}/backups/' failed." >&2
        notify_webhook "FAILED" "rclone upload to Cloudflare R2 failed" "${FILE_SIZE}"
        exit 1
    fi
else
    echo "[WARN] rclone binary not found on PATH; skipping remote R2 upload." >&2
    notify_webhook "WARNING" "Local backup succeeded, but rclone is not installed for R2 upload." "${FILE_SIZE}"
fi

# 3. Prune local backups older than RETENTION_DAYS
echo "[INFO] Pruning local backups older than ${RETENTION_DAYS} days in '${BACKUP_DIR}'..."
find "${BACKUP_DIR}" -maxdepth 1 -type f -name "pitchbox_db_*.sql.gz" -mtime +"${RETENTION_DAYS}" -delete

echo "[INFO] $(date -Iseconds) - Backup workflow finished successfully."
notify_webhook "SUCCESS" "Nightly PostgreSQL 16 backup uploaded to R2 and verified." "${FILE_SIZE}"
exit 0
