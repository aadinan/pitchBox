# PitchBox — Agent Workspace Guidelines & System Specification (`AGENTS.md`)

Welcome to the **PitchBox** repository. All autonomous AI agents, coding assistants, and subagents operating within this workspace **must** adhere strictly to the invariants, architectural patterns, state machines, and operational guidelines detailed below.

---

## 1. System Overview & Core Philosophy

**PitchBox** is a hybrid Sports Facility Operations Suite designed for box cricket and football turfs (5s, 7s, 11s, etc.). It unites:
1. **Player-Facing WhatsApp AI Concierge:** Natural language, multimodal audio notes ($\le 20\text{s}$, $\le 200\text{ KB}$), and interactive conversational booking via Meta WhatsApp Cloud API.
2. **Ground Caretaker Mobile Web CRM (PWA):** Ultra-responsive, low-bandwidth real-time slot calendar, "Dual-Pill Live Switch" Drawer, and match check-in dashboard.
3. **Owner Financial & Audit Engine:** Anti-leakage cash and UPI reconciliation, auto-offset ledger, and weekly Monday 9:00 AM audit reporting.

### Fundamental Operating Principles
- **Anti-Leakage & Transparency:** Prevent ground caretaker pocketing by tying every match check-in to automated digital ledgers and linear ₹100/hr micro-advance payment tokens.
- **Linear Micro-Advance Structure:** Customers lock slots with a low-friction **linear ₹100/hr micro-advance** (or full upfront payment) via dynamic UPI QR code. The remaining balance ($\text{Hourly Rate} \times \text{Hours} - \text{Advance Paid}$) is settled peer-to-peer (Soundbox UPI / cash) directly at the venue before/after game time.
- **Zero Race Conditions:** The booking engine must enforce strict ACID slot locks via PostgreSQL 16 row-level transactions (`SELECT ... FOR UPDATE SKIP LOCKED` over `/var/run/postgresql` Unix socket) to guarantee that no slot can ever be double-booked.
- **Resilient Webhook Ingestion:** Meta WhatsApp Cloud API webhooks and payment gateway callbacks must be processed idempotently using unique event IDs and HMAC-SHA256 signature verification within a $<20\text{ms}$ ACK SLA.

---

## 2. Core Architectural Pillars

All implementations must uphold and leverage these three performance pillars:

### Pillar 1: Multimodal Voice-Note Booking Parser (Gemini 1.5 Flash)
- **What It Does:** Bypasses complex, latency-heavy third-party speech-to-text (STT) APIs by streaming raw incoming WhatsApp `.ogg`/Opus voice notes directly into Gemini 1.5 Flash via in-memory `io.BytesIO`. Enforces a strict $\le 20\text{s}$ ($\le 200\text{ KB}$) duration guard.
- **Why It’s Powerful:** Natively decodes regional accents and vernacular mixtures (Hindi, Tamil, Malayalam, Hinglish) and returns a clean, structured JSON schema (`sport`, `pitch_type`, `date`, `start_time`, `duration_minutes`) to immediately trigger confirmation buttons and slot holds directly in chat.

### Pillar 2: High-Performance 7-Day Slot Availability Grid (Python PIL / Pillow)
- **What It Does:** Dynamically renders a clean, compact $800 \times 600$ pixel status image directly on the host VPS using Python’s Pillow library in $<30\text{ ms}$.
- **Why It’s Powerful:** Gives players an instant cinema-style visual overview of the week’s schedule with color-coded slots (🟢 Available, 🔴 Booked, 🟡 Held) without hitting WhatsApp's 10-item list menu limit or overwhelming players with massive walls of unreadable text. Paired with Day-Part 3-stage interactive list filtering.

### Pillar 3: Jev Sub-200ms Fast Triage & Security Guardrail
- **What It Does:** Intercepts incoming unstructured text messages before they hit generative LLMs, using TypeSafe AI's Jev engine for deterministic classification into typed Enums (`NEW_BOOKING`, `SLOT_QUERY`, `CANCEL_REQUEST`, `FAQ_RULES`, `DISCOUNT_ATTEMPT`, `AGENT_HANDOFF`).
- **Why It’s Powerful:** Cuts AI operating costs to less than ₹5 per month, keeps triage response latency strictly under $200\text{ ms}$, and completely neutralizes prompt injections or discount bargaining attempts without burning generative LLM tokens.

---

## 3. Technical Stack & Architecture

```
                  [ Customer (WhatsApp) ]
                             │ (Meta WhatsApp Cloud API Webhooks)
                             ▼
              [ Fast Triage: Jev Guardrail ] (Sub-200ms Classification)
                 │                │
(Generative /    ▼                ▼ (Direct Enum Execution)
 Voice Notes) [ Gemini 1.5 Flash ] [ PIL 7-Day Grid Renderer <30ms ]
                 │                │
                 ▼                ▼
              [ Backend Engine: FastAPI (Python 3.12+) ]
                                  │ (FOR UPDATE SKIP LOCKED)
                                  ▼
              [ Local PostgreSQL 16 (/var/run/postgresql socket) ]
                                  ▲
                                  │ (Realtime WS / <300ms)
                                  ▼
                     [ Caretaker Mobile Web PWA ]
```

- **Backend Runtime:** Python 3.12+ (FastAPI / Pydantic v2 / AsyncIO / asyncpg / SQLAlchemy 2.0).
- **Database Layer:** Self-Hosted PostgreSQL 16 connected via Unix domain socket (`/var/run/postgresql`), port 5432 closed to external traffic.
- **Disaster Recovery:** Nightly 3:00 AM IST `pg_dump | gzip` sync to Cloudflare R2 (10 GB free tier) via `rclone` with 14-day rolling retention. Litestream is fully deprecated.
- **Image Generation:** Python Pillow (PIL) for sub-$30\text{ ms}$ dynamic $800 \times 600$ schedule image cards.
- **Realtime Synchronization:** Native FastAPI WebSockets (`/ws/caretaker`) pushing slot state changes to caretaker devices in $<300\text{ ms}$.
- **WhatsApp Channel:** Meta WhatsApp Cloud API directly with strict 3-Button Dual-Payment Deck (`[Pay ₹100]`, `[Pay Full]`, `[Change/Cancel]`) and Day-Part List filtering.
- **Payment & QR:** Dynamic UPI QR code generation with unique reference IDs and automated webhook verification.

---

## 4. Slot State Machine & Invariants

All booking modifications must follow the official slot transition table:

| Current State | Trigger / Event | Next State | Required System Action |
| :--- | :--- | :--- | :--- |
| `AVAILABLE` | User requests slot via WhatsApp | `HELD` | Start 5-minute (300s) atomic hold; issue dynamic UPI payment deck. |
| `HELD` | Payment webhook confirmed | `BOOKED` | Lock slot; emit WebSocket event to turn CRM grid **Green**; issue Match Ticket. |
| `HELD` | 5 minutes expire without payment | `AVAILABLE` | Release slot lock atomically via PostgreSQL `FOR UPDATE SKIP LOCKED`. |
| `BOOKED` | Customer cancels $> 24$ hrs before start | `CANCELLED_CREDITED` | Release slot to `AVAILABLE`; issue 30-day net Match Credit voucher (₹80/hr). |
| `BOOKED` | Customer cancels $12\text{ to }24$ hrs before start | `CANCELLED_PARTIAL` | Release slot to `AVAILABLE`; issue 50% net voucher (₹40/hr); ₹40 to owner balance. |
| `BOOKED` | Customer cancels $< 12$ hrs before start | `FORFEITED` | Forfeit advance to owner balance; trigger 1-tap `[Flash Fill]` broadcast. |
| `BOOKED` | Game time arrives ($T_0$); Caretaker taps Check-in | `IN_PLAY` | Slot turns **Blue** on CRM; start overtime timer. |
| `BOOKED` | Kick-off $+ 5$ mins without check-in | `LATE_OVERDUE` | Display emergency SOS card on caretaker CRM with `[📞 Call Captain]` button. |
| `LATE_OVERDUE` | Kick-off $+ 10$ mins; unanswered 2 calls | `NO_SHOW_RELEASED` | Forfeit ₹100 advance to owner; auto-release slot for waiting squads. |
| `IN_PLAY` | Caretaker collects balance & confirms mode | `COMPLETED` | Log settlement in audit ledger; dispatch digital tax invoice & review invite. |

---

## 5. Antigravity 2.0 Canonical Grounding Documents (in [Doc/](file:///c:/Users/moosa/ProjectDev/pitchBox/Doc))

- **Master PRD:** [AI_PRODUCT_REQUIREMENTS_DOCUMENT.md](file:///c:/Users/moosa/ProjectDev/pitchBox/Doc/AI_PRODUCT_REQUIREMENTS_DOCUMENT.md)
- **Master SAD:** [SYSTEM_ARCHITECTURE_DOCUMENT.md](file:///c:/Users/moosa/ProjectDev/pitchBox/Doc/SYSTEM_ARCHITECTURE_DOCUMENT.md)
- **API & Interface Contracts:** [DATA_FLOW_AND_INTERFACE_CONTRACTS.md](file:///c:/Users/moosa/ProjectDev/pitchBox/Doc/DATA_FLOW_AND_INTERFACE_CONTRACTS.md)
- **Security & Threat Model:** [AI_RISK_ASSESSMENT_AND_THREAT_MODEL.md](file:///c:/Users/moosa/ProjectDev/pitchBox/Doc/AI_RISK_ASSESSMENT_AND_THREAT_MODEL.md)
- **E2E Operational Workflows:** [END_TO_END_OPERATIONAL_AND_USER_WORKFLOW.md](file:///c:/Users/moosa/ProjectDev/pitchBox/Doc/END_TO_END_OPERATIONAL_AND_USER_WORKFLOW.md)
- **Cost & Compute Model:** [COST_AND_COMPUTE_ESTIMATION_MODEL.md](file:///c:/Users/moosa/ProjectDev/pitchBox/Doc/COST_AND_COMPUTE_ESTIMATION_MODEL.md)

---

## 6. Security, Secrets & Verification Standards

### A. Security Guardrails
- **Jev Pre-LLM Guardrail:** All unstructured text must pass through Jev triage to block prompt injections and discount manipulations before reaching LLM endpoints.
- **Never Hardcode Secrets:** Never commit Meta Graph API tokens, App Secret, Webhook Verify Tokens, UPI merchant keys, or database connection strings. Keep credentials in `.env` (listed in `.gitignore`).
- **Signature Verification:** Always validate incoming Meta webhooks using `X-Hub-Signature-256` matching `META_APP_SECRET`.
- **Caretaker Network Guardrail:** Caretakers **cannot** book or hold slots offline. All new holds mandate real-time network connectivity and a live availability ping.

### B. Definition of Done
Before concluding any implementation milestone:
1. **Concurrency & State Verification:** Ensure slot reservations pass double-booking stress tests under simultaneous requests.
2. **Webhook Integrity:** Verify all incoming payloads handle malformed JSON and unexpected WhatsApp message types gracefully.
3. **No Regressions:** Run unit and integration test suites via `pytest`.
4. **Secret Scan:** Pre-stage check confirming zero private keys, API secrets, or credentials in modified files.

---

## 7. Gemini API CLI (`gemini-api`) & Model Routing Protocol

You have shell access to the stateless `gemini-api` binary. Retire `scripts/ask_argon.py` and delegate heavy generation, multimodal checks, and deep audits directly via `gemini-api` using task-based model selection:

1. **Model Routing Rules:**
   - **Default Full-Stack Coding & Tests:** `--model gemini-4-neon`
   - **Critical Security, Concurrency & Ledger Audits:** `--model gemini-4-carbon`
   - **Large Multi-File Backend Architecture:** `--model gemini-4-argon`
   - **Rapid UI / CSS Tweaks:** `--model gemini-4-hydrogen`
   - **Multimodal Image (`pil_grid`) & Audio (`.ogg`) Checks:** `--model gemini-flash-latest`
   - **Docs, Configs & Boilerplate:** `--model gemini-3.5-flash-lite`
2. **CLI Execution Rules:**
   - Inspect `--usage` or `<command> --schema` before building `--body` JSON payloads.
   - Preview unfamiliar or heavy calls offline first with `--dry-run --output-format json`.
   - For structured/parseable responses, always pass `--stream=false --output-format json`.
   - Pass files directly with `-i <path>` (e.g., `-i backend/app/api/v1/whatsapp.py` or `-i tmp/schedule.png`) instead of pasting large blobs into prompts.

