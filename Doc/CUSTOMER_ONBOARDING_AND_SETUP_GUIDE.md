# PitchBox — Customer Onboarding & Technical Setup Guide

**Document Status:** Production Setup SOP  
**Version:** 2.0.0  
**Audience:** Platform Operators, DevOps Engineers, Onboarding Specialists  

---

## 1. Customer (Turf Venue) Onboarding Checklist

Before configuring a new turf facility on PitchBox, collect the following details from the venue owner:

| Category | Required Information |
| :--- | :--- |
| **Venue Profile** | Venue Name, City/Address, Google Maps Pin URL, Contact Phone |
| **Grounds / Pitches** | Ground names & types (e.g., `Box Cricket`, `5s Turf`, `7s Turf`), operating hours (e.g., `06:00` to `03:00` cross-midnight), Standard hourly rate, Prime hours & Prime hourly rate |
| **Staff Accounts** | Owner Name & Mobile; Manager(s) Name & Mobile; Caretaker(s) Name, Mobile & Assigned Grounds |
| **Payments** | Venue UPI VPA (`upi_vpa`), Payee Name, Bank Account / KYC for **Cashfree Easy Split** (`easy_split_vendor_id`) |
| **WhatsApp (Meta)** | Dedicated WhatsApp Business phone number (or Meta WABA `phone_number_id` + System User Token) |

---

## 2. Server & Environment Setup (Single / Multi-Tenant VPS)

### 2.1 Infrastructure Prerequisites
- **OS:** Ubuntu 24.04 LTS (1–2 GB RAM, 1 vCPU, 25 GB SSD)
- **Runtime:** Python 3.12+, Node.js 20 LTS (for building frontend static assets)
- **Database:** PostgreSQL 16 listening exclusively on Unix domain socket `/var/run/postgresql` (TCP port 5432 closed)
- **Reverse Proxy:** Nginx (`deploy/nginx-pitchbox.conf`) with SSL (Certbot / Cloudflare)

### 2.2 Quick VPS Provisioning
Run the automated provisioning script from the repository root:
```bash
sudo bash deploy/setup_vps.sh
```
This configures:
- PostgreSQL 16 low-memory tuning (`deploy/postgresql-vps.conf`: `shared_buffers=128MB`, `max_connections=30`, socket-only).
- Systemd service (`deploy/pitchbox-api.service`) running Uvicorn/FastAPI on `127.0.0.1:8000`.
- Nginx reverse proxy (`deploy/nginx-pitchbox.conf`) routing `/api/`, `/webhook/`, and `/ws/` to FastAPI and serving the built React PWA from `frontend/dist/`.

### 2.3 Environment Variables (`.env`)
Copy `.env.example` to `.env` and populate all production values (startup validator rejects weak defaults when `ENVIRONMENT=production`):

```env
# --- Core Server ---
ENVIRONMENT=production
BASE_URL=https://app.yourdomain.com
CORS_ORIGINS=https://app.yourdomain.com
SECRET_KEY=<random-64-char-hex>

# --- JWT Authentication & Bootstrap Super Admin ---
JWT_SECRET=<random-64-char-hex-at-least-32-chars>
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=480
SUPER_ADMIN_MOBILE=9999999999
SUPER_ADMIN_PASSWORD=<strong-super-admin-password>

# --- Database (PostgreSQL 16 Unix Socket) ---
DATABASE_URL=postgresql+asyncpg://pitchbox_user@/pitchbox_db?host=/var/run/postgresql

# --- Slot Hold & Pricing ---
HOLD_DURATION_MINUTES=10
CANONICAL_HOLD_SECONDS=600
ADVANCE_TOKEN_PAISE=10000
PLATFORM_FEE_PAISE=2000
OWNER_SHARE_PAISE=8000

# --- Gemini AI (Audio & NLP) ---
GEMINI_API_KEY=<your-google-gemini-api-key>
VOICE_MAX_SECONDS=20
VOICE_MAX_BYTES=204800

# --- Meta WhatsApp Cloud API ---
META_APP_SECRET=<meta-app-secret-for-hmac>
META_WEBHOOK_VERIFY_TOKEN=<your-custom-verify-token>
META_WHATSAPP_TOKEN=<permanent-system-user-token>
META_PHONE_ID=<default-waba-phone-number-id>
WABA_ENCRYPTION_KEY=<32-byte-encryption-key-for-tenant-tokens>

# --- Cashfree Payments ---
CASHFREE_ENV=production
CASHFREE_API_VERSION=2025-01-01
CASHFREE_LIVE_APP_ID=<cashfree-prod-app-id>
CASHFREE_LIVE_SECRET_KEY=<cashfree-prod-secret-key>
PAYMENT_GATEWAY_WEBHOOK_SECRET=<strong-webhook-secret>

# --- Cloudflare R2 Nightly Backup ---
R2_BUCKET_NAME=pitchbox-backups
R2_ENDPOINT_URL=https://<account-id>.r2.cloudflarestorage.com
```

### 2.4 Database Migrations & Frontend Build
```bash
# 1. Apply PostgreSQL migrations
.venv/bin/alembic upgrade head

# 2. Build Frontend PWA
cd frontend
npm ci
npm run build
cd ..

# 3. Start / Restart API Service
sudo systemctl restart pitchbox-api
sudo systemctl status pitchbox-api
```

---

## 3. Meta WhatsApp Cloud API Setup

For full step-by-step Meta Developer Portal instructions, see [meta_cloud_api_registration_guide.md](file:///c:/Users/moosa/ProjectDev/pitchBox/Doc/meta_cloud_api_registration_guide.md).

1. **Configure Webhook URL in Meta App Dashboard:**
   - **Callback URL:** `https://app.yourdomain.com/webhook/whatsapp` (or `/api/v1/whatsapp`)
   - **Verify Token:** Exact match of `META_WEBHOOK_VERIFY_TOKEN` in `.env`.
   - **Subscribed Fields:** `messages`
2. **Multi-Tenant WABA Routing:**
   - Each onboarded turf venue can have its own WhatsApp Business phone number (`phone_number_id`) and encrypted access token stored on its `Turf` record.
   - Inbound webhooks inspect `entry[0].changes[0].value.metadata.phone_number_id` and automatically route the conversation to the matching `turf_id`.

---

## 4. Cashfree Payment Gateway & Easy Split Setup

1. **Create Cashfree Merchant Account** and obtain **App ID** and **Secret Key** (test in `CASHFREE_ENV=sandbox` before switching to `production`).
2. **Configure Webhook in Cashfree Dashboard:**
   - **Endpoint URL:** `https://app.yourdomain.com/api/v1/payments/webhook/cashfree`
   - **API Version:** `2025-01-01` (or `2026-01-01`)
   - **Events:** `PAYMENT_LINK_EVENT` / `PAYMENT_SUCCESS_WEBHOOK`
   - PitchBox automatically verifies the `x-webhook-signature` (Base64 HMAC-SHA256 of `timestamp + raw_body`) and enforces a 300-second replay window.
3. **Onboarding a Venue for Easy Split:**
   - Register the turf owner as a Vendor in Cashfree Easy Split and record their `vendor_id`.
   - Set `easy_split_vendor_id` on the tenant in **PitchBox HQ** (`PATCH /api/v1/hq/tenants/{turf_id}`).
   - On every ₹100/hr online advance, Cashfree automatically routes ₹80/hr to the owner's vendor account and ₹20/hr to PitchBox.

---

## 5. Onboarding a New Customer Venue via PitchBox HQ

1. Log into PitchBox using your **`SUPER_ADMIN`** credentials (`SUPER_ADMIN_MOBILE` / `SUPER_ADMIN_PASSWORD`).
2. Open the **PitchBox HQ** view and click **+ Onboard New Venue**.
3. Enter:
   - Venue Name, Owner Name & Mobile, Initial Password.
   - Default Ground(s) & Hourly Rates.
   - Optional: Dedicated WABA `phone_number_id` and Cashfree `easy_split_vendor_id`.
4. Share the login URL (`https://app.yourdomain.com`) and initial credentials with the **Owner**.
5. Have the Owner log in and:
   - Verify **Ground Settings** (operating hours, prime timing, rates).
   - Create **Manager** and **Caretaker** accounts under **Users** and assign grounds.
   - Send a test WhatsApp message (*"Hi"*) to confirm the 7-day grid and booking flow end-to-end.

---

## 6. Nightly Disaster Recovery (Cloudflare R2)
Ensure `rclone` is configured with your Cloudflare R2 remote and scheduled via cron at **03:00 AM IST**:
```bash
0 21 * * * /usr/bin/pg_dump -U pitchbox_user pitchbox_db | gzip > /backups/pitchbox_$(date +\%F).sql.gz && rclone copy /backups/ r2:pitchbox-backups/ --max-age 14d
```
*(03:00 AM IST = 21:30 UTC).*
