# Phase 0: Initialization & File Structure

**Role**: Architect  
**Skills Applied**: `backend-patterns`, `api-design`  
**Status**: Canonical Production Truth (Updated per System Specification v1.2)  

---

## 1. Absolute Source of Truth: Repository File Tree

To maintain a flat, modular micro-architecture tailored for the ₹450/month VPS footprint (1 vCPU, 1–2 GB RAM), PitchBox adopts a FastAPI backend structure paired with a local PostgreSQL 16 engine listening on the local Unix domain socket (`/var/run/postgresql`) and a decoupled Caretaker Mobile PWA.

```tree
pitchBox/
├── .env.example                     # Environment manifesto template
├── pyproject.toml                   # Python dependencies & build config
├── README.md                        # Project overview
├── AGENTS.md                        # Antigravity 2.0 Agent workspace guidelines
├── Doc/                             # Canonical grounding documents
│   ├── AI_PRODUCT_REQUIREMENTS_DOCUMENT.md
│   ├── SYSTEM_ARCHITECTURE_DOCUMENT.md
│   ├── DATA_FLOW_AND_INTERFACE_CONTRACTS.md
│   ├── AI_RISK_ASSESSMENT_AND_THREAT_MODEL.md
│   ├── END_TO_END_OPERATIONAL_AND_USER_WORKFLOW.md
│   ├── COST_AND_COMPUTE_ESTIMATION_MODEL.md
│   ├── DATA_GOVERNANCE_AND_PRIVACY_SPEC.md
│   ├── DATA_INVENTORY_AND_DATASHEETS.md
│   ├── MODEL_OBSERVABILITY_AND_MONITORING_PLAN.md
│   ├── MODEL_SELECTION_AND_RATIONALE_SPEC.md
│   ├── SUCCESS_METRICS_AND_EVALUATION_FRAMEWORK.md
│   ├── CICD_AND_CONTINUOUS_EVALUATION_RUNBOOK.md
│   └── RESPONSIBLE_AI_BIAS_AND_REGULATORY_READINESS.md
├── pwa/                             # Caretaker Mobile Web PWA (React/Tailwind)
│   ├── index.html
│   ├── package.json
│   ├── vite.config.ts
│   └── src/                         # Dual-Pill Drawer, Matrix, and WS hooks
└── server/                          # FastAPI Backend
    ├── main.py                      # Application entrypoint & Webhook Router
    ├── core/
    │   ├── config.py                # Pydantic BaseSettings for env vars
    │   ├── security.py              # HMAC SHA-256 validation for webhooks
    │   └── dependencies.py          # FastAPI DI (DB sessions, auth)
    ├── db/
    │   ├── session.py               # PostgreSQL asyncpg connection pool
    │   ├── models.py                # SQLAlchemy 2.0 declarative models
    │   ├── state_machine.py         # 5-minute atomic slot locks & state transitions
    │   └── migrations/              # Idempotent raw SQL DDL migrations
    ├── routers/
    │   ├── webhook_whatsapp.py      # /webhook/whatsapp ingestion (<20ms ACK)
    │   ├── payments.py              # /api/v1/payments/* endpoints & webhook
    │   └── caretaker.py             # /api/v1/crm/* endpoints & live-ping
    ├── services/
    │   ├── jev_triage.py            # Sub-200ms Jev Enum classification & guardrail
    │   ├── gemini_parser.py         # Voice note (<=20s) in-memory parser
    │   ├── pil_grid.py              # Python PIL 7-Day Matrix generator (<30ms)
    │   ├── whatsapp_deck.py         # Meta 3-button dual-payment deck & day-part lists
    │   ├── websocket_manager.py     # Native FastAPI WebSockets (/ws/caretaker)
    │   └── overdue_ladder.py        # 4-stage overdue check-in timer monitor
    └── scripts/
        ├── monday_audit.py          # Weekly Auto-Offset Ledger reconciliation
        └── pg_backup_r2.sh          # Nightly pg_dump gzip sync to Cloudflare R2
```

---

## 2. Environment Manifesto

The following environment variables represent the configuration surface area. Never commit actual secrets; keep credentials in `.env` (listed in `.gitignore`).

```dotenv
# .env.example

# ==========================================================
# 1. SERVER & DATABASE CONFIGURATION
# ==========================================================
ENVIRONMENT=production
PORT=8000
HOST=0.0.0.0
# PostgreSQL 16 on local Unix domain socket (zero TCP loopback latency)
DATABASE_URL=postgresql+asyncpg://pitchbox_user@/pitchbox_db?host=/var/run/postgresql
DB_POOL_SIZE=10
DB_MAX_OVERFLOW=5

# ==========================================================
# 2. META WHATSAPP CLOUD API
# ==========================================================
# Token for sending messages & generating dynamic UI
META_WHATSAPP_TOKEN=your_permanent_access_token_here
# Business Phone Number ID
META_PHONE_ID=your_phone_number_id_here
# Secret for X-Hub-Signature-256 verification (Anti-Spoofing)
META_APP_SECRET=your_meta_app_secret_here
# Token expected from Meta during initial webhook verification
META_WEBHOOK_VERIFY_TOKEN=your_custom_verify_token_here

# ==========================================================
# 3. PAYMENT GATEWAY (UPI Linear Advances & Full Upfront)
# ==========================================================
PAYMENT_GATEWAY_KEY=your_pg_key_here
PAYMENT_GATEWAY_SECRET=your_pg_secret_here
PAYMENT_WEBHOOK_SECRET=your_pg_webhook_secret_here
PLATFORM_FEE_PAISE=2000              # ₹20.00 platform fee per hour
ADVANCE_TOKEN_PAISE=10000            # ₹100.00 linear advance per hour

# ==========================================================
# 4. LLM / AI PARSING ENGINES
# ==========================================================
# Gemini API Key for Multimodal Voice-Note Parsing (1.5 Flash)
GEMINI_API_KEY=your_gemini_api_key_here
VOICE_MAX_SECONDS=20
VOICE_MAX_BYTES=204800

# ==========================================================
# 5. DISASTER RECOVERY & OFFSITE BACKUP
# ==========================================================
R2_BUCKET_NAME=pitchbox-backups
R2_ENDPOINT_URL=https://<account_id>.r2.cloudflarestorage.com
```
