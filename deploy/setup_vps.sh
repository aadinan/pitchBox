#!/usr/bin/env bash
# ==============================================================================
# BoxMyPitch — Idempotent Production VPS Provisioning Script
# Target OS: Ubuntu 24.04 LTS / Debian 12
# ==============================================================================
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
    echo "ERROR: This script must be run as root (use sudo)." >&2
    exit 1
fi

APP_USER="pitchbox"
APP_DIR="/opt/pitchbox"
VENV_DIR="${APP_DIR}/.venv"
DB_NAME="pitchbox_db"
DB_USER="pitchbox_user"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

get_env_value() {
    local key="$1"
    local env_file="$2"
    if [[ ! -f "${env_file}" ]]; then
        return 0
    fi
    grep -E "^${key}=" "${env_file}" | tail -n 1 | cut -d'=' -f2- | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//' -e 's/^"//' -e 's/"$//' -e "s/^'//" -e "s/'$//" || true
}

echo "==> [1/8] Updating apt repositories and installing core system dependencies..."
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y \
    curl \
    git \
    build-essential \
    ufw \
    nginx \
    certbot \
    python3-certbot-nginx \
    postgresql-16 \
    postgresql-contrib \
    rclone \
    jq \
    ca-certificates \
    gnupg \
    python3.12 \
    python3.12-venv \
    python3.12-dev

echo "==> [2/8] Installing Node.js 20 LTS via NodeSource..."
if ! command -v node >/dev/null 2>&1 || [[ "$(node -v)" != v20* ]]; then
    mkdir -p /etc/apt/keyrings
    curl -fsSL https://deb.nodesource.com/gpgkey/nodesource-repo.gpg.key | gpg --dearmor -o /etc/apt/keyrings/nodesource.gpg --yes
    echo "deb [signed-by=/etc/apt/keyrings/nodesource.gpg] https://deb.nodesource.com/node_20.x nodistro main" > /etc/apt/sources.list.d/nodesource.list
    apt-get update -y
    apt-get install -y nodejs
fi

echo "==> [3/8] Configuring UFW Firewall (Closing external PostgreSQL port 5432)..."
ufw default deny incoming
ufw default allow outgoing
ufw allow 22/tcp comment 'SSH'
ufw allow 80/tcp comment 'HTTP'
ufw allow 443/tcp comment 'HTTPS'
ufw deny 5432/tcp comment 'Block External PostgreSQL TCP'
ufw --force enable

echo "==> [4/8] Creating system user and directory structure..."
if ! id -u "${APP_USER}" >/dev/null 2>&1; then
    useradd --system --create-home --home-dir "${APP_DIR}" --shell /bin/bash "${APP_USER}"
fi
usermod -aG postgres "${APP_USER}"

mkdir -p "${APP_DIR}" "${APP_DIR}/data" "${APP_DIR}/backups" /var/www/certbot
if [[ "${REPO_ROOT}" != "${APP_DIR}" ]]; then
    cp -a "${REPO_ROOT}/." "${APP_DIR}/"
fi

echo "==> [5/8] Configuring PostgreSQL 16 (Unix Socket Only & VPS Tuning)..."
PG_CONF_DIR="/etc/postgresql/16/main"
if [[ -d "${PG_CONF_DIR}" ]]; then
    mkdir -p "${PG_CONF_DIR}/conf.d"
    cp "${APP_DIR}/deploy/postgresql-vps.conf" "${PG_CONF_DIR}/conf.d/99-pitchbox-vps.conf"
    chown postgres:postgres "${PG_CONF_DIR}/conf.d/99-pitchbox-vps.conf"
    chmod 0640 "${PG_CONF_DIR}/conf.d/99-pitchbox-vps.conf"

    # Configure local scram-sha-256 access on Unix socket for pitchbox_user
    PG_HBA="${PG_CONF_DIR}/pg_hba.conf"
    if ! grep -q "${DB_USER}" "${PG_HBA}"; then
        sed -i "/^# TYPE/a local   ${DB_NAME}      ${DB_USER}                                scram-sha-256" "${PG_HBA}"
    fi
fi

systemctl enable postgresql
systemctl restart postgresql

# Ensure /var/run/postgresql permissions allow pitchbox group access
mkdir -p /var/run/postgresql
chown postgres:postgres /var/run/postgresql
chmod 0770 /var/run/postgresql

# Create PostgreSQL role and database idempotently
DB_PASS="${DB_PASSWORD:-$(openssl rand -hex 16)}"
su - postgres -c "psql -tc \"SELECT 1 FROM pg_roles WHERE rolname = '${DB_USER}'\" | grep -q 1 || psql -c \"CREATE ROLE ${DB_USER} WITH LOGIN PASSWORD '${DB_PASS}';\""
su - postgres -c "psql -tc \"SELECT 1 FROM pg_database WHERE datname = '${DB_NAME}'\" | grep -q 1 || psql -c \"CREATE DATABASE ${DB_NAME} OWNER ${DB_USER};\""
su - postgres -c "psql -c \"GRANT ALL PRIVILEGES ON DATABASE ${DB_NAME} TO ${DB_USER};\""

echo "==> [6/8] Configuring .env, Python 3.12 Virtualenv, Frontend PWA & Marketing Site..."
ENV_FILE="${APP_DIR}/.env"
PGPASS_FILE="${APP_DIR}/.pgpass"

if [[ ! -f "${ENV_FILE}" ]] && [[ -f "${APP_DIR}/.env.production.example" ]]; then
    cp "${APP_DIR}/.env.production.example" "${ENV_FILE}"
    sed -i "s|^DATABASE_URL=.*|DATABASE_URL=\"postgresql+asyncpg://${DB_USER}:${DB_PASS}@/${DB_NAME}?host=/var/run/postgresql\"|" "${ENV_FILE}"
    sed -i "s|^PGPASSWORD=.*|PGPASSWORD=\"${DB_PASS}\"|" "${ENV_FILE}"
    chmod 0600 "${ENV_FILE}"
    chown "${APP_USER}:${APP_USER}" "${ENV_FILE}"

    cat <<EOF > "${PGPASS_FILE}"
*:*:${DB_NAME}:${DB_USER}:${DB_PASS}
EOF
    chmod 0600 "${PGPASS_FILE}"
    chown "${APP_USER}:${APP_USER}" "${PGPASS_FILE}"
elif [[ ! -f "${PGPASS_FILE}" ]] && [[ -f "${ENV_FILE}" ]]; then
    EXISTING_PGPASS="$(get_env_value "PGPASSWORD" "${ENV_FILE}")"
    if [[ -n "${EXISTING_PGPASS}" ]] && [[ "${EXISTING_PGPASS}" != *"replace_with_"* ]]; then
        cat <<EOF > "${PGPASS_FILE}"
*:*:${DB_NAME}:${DB_USER}:${EXISTING_PGPASS}
EOF
        chmod 0600 "${PGPASS_FILE}"
        chown "${APP_USER}:${APP_USER}" "${PGPASS_FILE}"
    fi
fi

python3.12 -m venv "${VENV_DIR}"
"${VENV_DIR}/bin/pip" install --upgrade pip wheel
if [[ -f "${APP_DIR}/backend/requirements.txt" ]]; then
    "${VENV_DIR}/bin/pip" install -r "${APP_DIR}/backend/requirements.txt"
elif [[ -f "${APP_DIR}/requirements.txt" ]]; then
    "${VENV_DIR}/bin/pip" install -r "${APP_DIR}/requirements.txt"
fi

# Build Frontend PWA
if [[ -d "${APP_DIR}/frontend" ]] && [[ -f "${APP_DIR}/frontend/package.json" ]]; then
    VITE_WHATSAPP_VAL="$(get_env_value "VITE_WHATSAPP_NUMBER" "${ENV_FILE}")"
    pushd "${APP_DIR}/frontend" >/dev/null
    npm ci
    if [[ -n "${VITE_WHATSAPP_VAL}" ]]; then
        VITE_WHATSAPP_NUMBER="${VITE_WHATSAPP_VAL}" npm run build
    else
        npm run build
    fi
    popd >/dev/null
fi

# Build Marketing Site
if [[ -d "${APP_DIR}/marketing" ]] && [[ -f "${APP_DIR}/marketing/package.json" ]]; then
    pushd "${APP_DIR}/marketing" >/dev/null
    npm ci
    npm run build
    popd >/dev/null
fi

chmod +x "${APP_DIR}/backend/app/scripts/pg_backup_r2.sh"
chown -R "${APP_USER}:${APP_USER}" "${APP_DIR}"
if [[ -f "${ENV_FILE}" ]]; then
    chmod 0600 "${ENV_FILE}"
fi
if [[ -f "${PGPASS_FILE}" ]]; then
    chmod 0600 "${PGPASS_FILE}"
fi

# Run Alembic database migrations if DATABASE_URL is valid
DB_URL_VAL="$(get_env_value "DATABASE_URL" "${ENV_FILE}")"
if [[ -n "${DB_URL_VAL}" ]] && [[ "${DB_URL_VAL}" != *"replace_with_"* ]] && [[ -x "${VENV_DIR}/bin/alembic" ]]; then
    echo "==> Running Alembic database migrations..."
    su -s /bin/bash "${APP_USER}" -c "cd '${APP_DIR}' && '${VENV_DIR}/bin/alembic' upgrade head"
else
    echo "[WARN] Skipping Alembic migrations because DATABASE_URL is missing or still contains placeholders."
fi

echo "==> [7/8] Configuring Systemd Service and Nginx Reverse Proxy..."
cp "${APP_DIR}/deploy/pitchbox-api.service" /etc/systemd/system/pitchbox-api.service
systemctl daemon-reload
systemctl enable pitchbox-api.service

# Validate .env secrets before starting pitchbox-api.service
ENV_VALID=true
if [[ ! -f "${ENV_FILE}" ]]; then
    ENV_VALID=false
else
    if grep -q "replace_with_" "${ENV_FILE}"; then
        ENV_VALID=false
    fi
    JWT_SECRET_VAL="$(get_env_value "JWT_SECRET" "${ENV_FILE}")"
    META_APP_SECRET_VAL="$(get_env_value "META_APP_SECRET" "${ENV_FILE}")"
    PAY_WEBHOOK_SECRET_VAL="$(get_env_value "PAYMENT_GATEWAY_WEBHOOK_SECRET" "${ENV_FILE}")"

    if [[ -z "${JWT_SECRET_VAL}" ]] || [[ -z "${META_APP_SECRET_VAL}" ]] || [[ -z "${PAY_WEBHOOK_SECRET_VAL}" ]]; then
        ENV_VALID=false
    fi
fi

if [[ "${ENV_VALID}" == "true" ]]; then
    systemctl restart pitchbox-api.service
else
    echo "=============================================================================="
    echo "[WARNING] ${ENV_FILE} still contains 'replace_with_' placeholders or empty"
    echo "          required secrets (JWT_SECRET / META_APP_SECRET / PAYMENT_GATEWAY_WEBHOOK_SECRET)."
    echo "          pitchbox-api.service was NOT started."
    echo ""
    echo "Next steps:"
    echo "  1. Edit ${ENV_FILE} and fill in all production credentials."
    echo "  2. Run: sudo -u ${APP_USER} bash -c 'cd ${APP_DIR} && ${VENV_DIR}/bin/alembic upgrade head'"
    echo "  3. Run: sudo systemctl restart pitchbox-api"
    echo "=============================================================================="
fi

# Generate fallback self-signed certs for each domain if Let's Encrypt certs don't exist yet
for DOMAIN in boxmypitch.in app.boxmypitch.in api.boxmypitch.in; do
    LE_LIVE_DIR="/etc/letsencrypt/live/${DOMAIN}"
    if [[ ! -f "${LE_LIVE_DIR}/fullchain.pem" ]] || [[ ! -f "${LE_LIVE_DIR}/privkey.pem" ]]; then
        mkdir -p "${LE_LIVE_DIR}"
        openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
            -keyout "${LE_LIVE_DIR}/privkey.pem" \
            -out "${LE_LIVE_DIR}/fullchain.pem" \
            -subj "/CN=${DOMAIN}"
    fi
done

cp "${APP_DIR}/deploy/nginx-pitchbox.conf" /etc/nginx/sites-available/pitchbox
ln -sf /etc/nginx/sites-available/pitchbox /etc/nginx/sites-enabled/pitchbox
rm -f /etc/nginx/sites-enabled/default
nginx -t
systemctl enable nginx
if systemctl is-active --quiet nginx; then
    systemctl reload nginx
else
    systemctl start nginx
fi

echo "==> [8/8] Installing Nightly 3:00 AM IST Offsite Backup Cron Job..."
CRON_FILE="/etc/cron.d/pitchbox-backup"
cat <<EOF > "${CRON_FILE}"
SHELL=/bin/bash
PATH=/usr/local/sbin:/usr/local/bin:/sbin:/bin:/usr/sbin:/usr/bin
CRON_TZ=Asia/Kolkata
0 3 * * * ${APP_USER} ${APP_DIR}/backend/app/scripts/pg_backup_r2.sh >> /var/log/pitchbox-backup.log 2>&1
EOF
chmod 0644 "${CRON_FILE}"
touch /var/log/pitchbox-backup.log
chown "${APP_USER}:${APP_USER}" /var/log/pitchbox-backup.log

echo "=============================================================================="
echo "BoxMyPitch VPS Setup Complete!"
echo "PostgreSQL 16 listening strictly on /var/run/postgresql (Port 5432 closed)."
echo "Service status: systemctl status pitchbox-api"
echo "=============================================================================="
