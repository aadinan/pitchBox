# PitchBox — System Architecture Document (SAD)

**Document Status:** Production-Ready Baseline  
**Version:** 1.2.0  
**Author:** Principal AI Systems Engineer & Cloud Solutions Architect  
**Target Environment:** Single-tenant / Multi-tenant Lean VPS (₹450/mo, 1–2 GB RAM, 1 vCPU, Ubuntu 24.04 LTS), FastAPI, PostgreSQL 16 (Local Socket), React Caretaker PWA  

---

## 1. High-Level Architecture & Subsystem Decomposition

PitchBox is designed around an ultra-lean, decoupled, event-driven architecture that achieves low latency ($<1.5\text{s}$ E2E voice booking, $<30\text{ms}$ PIL matrix rendering, $<20\text{ms}$ webhook ACK) while operating strictly within a **₹450/month VPS footprint** (1 vCPU, 1–2 GB RAM, 25 GB SSD). 

```mermaid
flowchart TB
    subgraph Presentation_Clients ["1. Client & Presentation Layer"]
        UserWA["WhatsApp Player Client (Azd)"]
        CarePWA["Caretaker Mobile PWA (Ramesh)<br/>(Dual-Pill Live Switch | No Offline Holds)"]
        OwnerDash["Venue Owner Console (Vikram)"]
    end

    subgraph Ingestion_Layer ["2. Webhook & Ingestion Layer"]
        MetaGW["Meta WhatsApp Cloud API"]
        PayGW["Payment Gateway (Razorpay/Cashfree)"]
        Router["FastAPI Ingestion Gateway (:8000)<br/>(<20ms Webhook ACK SLA)"]
        HMACAuth["HMAC SHA-256 Auth & Deduplicator"]
    end

    subgraph Orchestration_Layer ["3. Orchestration & State Machine"]
        JevTriage["Jev Sub-200ms Fast Triage"]
        Dispatcher["Hybrid Execution Dispatcher"]
        SlotFSM["Atomic Slot FSM (5-Minute Hold TTL)"]
        TaskQueue["FastAPI Async Priority Tasks"]
    end

    subgraph Inference_Pipelines ["4. AI & Media Inference Engines"]
        AudioBuffer["Silent Speedster In-Memory Pipe<br/>(io.BytesIO | <=20s Guard | <=200KB)"]
        PromptContext["Zero-DB Venue Rules Prompt Context<br/>(2-3 Page Direct Prompt Injection)"]
        GeminiAudio["Gemini 1.5 Flash (Multimodal Audio)"]
        PILRenderer["PIL Matrix Generator (<30ms)<br/>(7-Day Matrix + Prime Rescue Radar)"]
        QRGen["Dynamic UPI QR Generator (₹100/hr)"]
        OutputValidator["Pydantic v2 Schema Guardrail"]
    end

    subgraph Persistence_Layer ["5. Storage, Persistence & Cloud Backup"]
        PGDB[("PostgreSQL 16 Engine (Local Socket)<br/>shared_buffers=128MB | max_conn=30<br/>FOR UPDATE SKIP LOCKED")]
        LRUCache["In-Memory PIL Image Cache (60s TTL)"]
        VoucherTable["turf_credit_vouchers (30-Day Expiry)"]
        AutoOffsetTable["owner_auto_offset_ledger (dues_balance)"]
        CronBackup["Nightly 03:00 AM IST Backup<br/>(pg_backup_r2.sh | rclone to R2)"]
        R2Storage[("Cloudflare R2 Object Storage<br/>(14-Day Rolling Retention)")]
    end

    %% Wiring
    UserWA <-->|Meta HTTPS| MetaGW
    CarePWA <-->|WebSocket / REST| Router
    OwnerDash <-->|REST API| Router
    MetaGW -->|POST /webhook/whatsapp| Router
    PayGW -->|POST /api/payments/webhook| Router
    
    Router --> HMACAuth
    HMACAuth --> JevTriage
    
    JevTriage -->|80% Deterministic Buttons & Lists| Dispatcher
    JevTriage -->|20% Audio / Unstructured| AudioBuffer
    AudioBuffer --> GeminiAudio
    PromptContext -.-> GeminiAudio
    
    GeminiAudio --> OutputValidator
    OutputValidator --> Dispatcher
    
    Dispatcher --> SlotFSM
    Dispatcher --> PILRenderer
    Dispatcher --> QRGen
    
    PILRenderer <--> LRUCache
    SlotFSM <--> PGDB
    SlotFSM <--> VoucherTable
    SlotFSM <--> AutoOffsetTable
    SlotFSM --> TaskQueue
    
    TaskQueue -->|WebSocket Broadcast <300ms| CarePWA
    TaskQueue -->|Outbound Send API (Meta)| MetaGW
    PGDB --> CronBackup
    CronBackup --> R2Storage
```

---

## 2. Self-Hosted PostgreSQL 16 Concurrency & VPS Hardening

### 2.1 Infrastructure & Low-Memory VPS Tuning
To ensure rock-solid stability on a 1–2 GB RAM host without crashing under traffic bursts, PostgreSQL 16 is tuned for memory conservation (`/etc/postgresql/16/main/postgresql.conf`):

```ini
# PostgreSQL 16 Low-Memory VPS Hardening
listen_addresses = ''                  # Disable TCP network listening; use local sockets only (port 5432 closed)
shared_buffers = 128MB                 # Conserves RAM for FastAPI, PIL image gen, and audio buffers
work_mem = 4MB                         # Limits per-query sort memory bloat
maintenance_work_mem = 32MB            # Optimized for lightweight vacuuming
effective_cache_size = 512MB           # Kernel buffer cache estimate
max_connections = 30                   # Strictly managed via connection pool
```

- **Unix Domain Socket:** Connected exclusively via `/var/run/postgresql` to eliminate loopback overhead and external port exposure.
- **Python Driver:** `asyncpg` combined with SQLAlchemy 2.0 async engine:
  ```python
  engine = create_async_engine(
      "postgresql+asyncpg://pitchbox_user@/pitchbox_db?host=/var/run/postgresql",
      pool_size=10,
      max_overflow=5,
      pool_timeout=30.0,
      pool_recycle=1800,
  )
  ```

### 2.2 Atomic Slot-Reservation Pattern (`FOR UPDATE SKIP LOCKED`)
To eliminate double-bookings and race conditions during simultaneous WhatsApp webhook arrivals without Redis:

1. **Holding State Pattern:** Status is locked to `HELD` with an atomic 5-minute reservation window:
   $$\text{hold\_expires\_at} = \text{NOW}() + \text{INTERVAL '5 minutes'}$$
2. **Atomic Row-Level Locking:**
   ```sql
   BEGIN;
   SELECT slot_id, status, hold_expires_at 
   FROM turf_slots 
   WHERE turf_id = :turf_id 
     AND court_id = :court_id 
     AND start_time = :start_time 
     AND (status = 'AVAILABLE' OR (status = 'HELD' AND hold_expires_at < NOW()))
   FOR UPDATE SKIP LOCKED;

   -- If a row is returned:
   UPDATE turf_slots 
   SET status = 'HELD', 
       locked_by_user_id = :user_id, 
       hold_expires_at = NOW() + INTERVAL '5 minutes',
       updated_at = NOW()
   WHERE slot_id = :selected_slot_id;
   COMMIT;
   ```
- `FOR UPDATE SKIP LOCKED` guarantees that concurrent requests for the same slot do not deadlock; the first transaction locks and acquires the row, while competing transactions skip it and detect that the slot is held immediately.

### 2.3 Automated Offsite Backup Runbook (Cloudflare R2 Sync)
- **Litestream Deprecation:** Litestream is completely retired across all specifications.
- **Frequency:** Nightly at 03:00 AM IST via system cron (`crontab -e`):
  ```cron
  0 3 * * * /opt/pitchbox/scripts/pg_backup_r2.sh >/dev/null 2>&1
  ```
- **Script Logic (`/opt/pitchbox/scripts/pg_backup_r2.sh`):**
  ```bash
  #!/usr/bin/env bash
  set -euo pipefail
  BACKUP_DIR="/var/backups/pitchbox"
  TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
  mkdir -p "$BACKUP_DIR"

  # Dump PostgreSQL database via local Unix domain socket
  pg_dump -U pitchbox_user -d pitchbox_db | gzip > "$BACKUP_DIR/pitchbox_$TIMESTAMP.sql.gz"

  # Sync compressed dump to Cloudflare R2 bucket
  rclone copy "$BACKUP_DIR/pitchbox_$TIMESTAMP.sql.gz" r2:pitchbox-backups/daily/

  # Enforce 14-day rolling retention locally and in Cloudflare R2
  find "$BACKUP_DIR" -type f -name "*.sql.gz" -mtime +14 -delete
  rclone delete --min-age 14d r2:pitchbox-backups/daily/
  ```

---

## 3. High-Performance PIL Visual Matrix Anchor & Interactive UI Caps

### 3.1 Visual Matrix Ergonomics & Day-Part Filtering
The server uses a background utility with Pillow (PIL) to generate lightweight, high-contrast JPEG/PNG matrices rendered in $<30\text{ ms}$:
- **Visual Syntax:** 🟢 Open | 🔴 Booked | 🟡 Locked (Payment in Progress).
- **Day-Part Interactive List Filtering (Meta 10-Item Cap):**
  WhatsApp list menus cannot display 24 hourly rows. PitchBox provides 3 primary category filter rows:
  1. 🌅 Morning (6:00 AM – 12:00 PM)
  2. ☀️ Afternoon (12:00 PM – 6:00 PM)
  3. ⚡ Prime Evening (6:00 PM – 3:00 AM)
  Selecting a category renders a secondary list of strictly vacant slots (4–8 items, $<10$ items limit).

### 3.2 Dual-Payment + Smart Pivot 3-Button Deck
To adhere strictly to Meta's 3-button message limit:
- **Button 1:** `[💳 Pay ₹100 Advance]` (or dynamic ₹200 for 2-hour matches via Razorpay Route).
- **Button 2:** `[💰 Pay Full Fee]` (Direct to owner PhonePe/Paytm merchant QR at 0% MDR).
- **Button 3:** `[🔄 Change / Cancel]` (Triggers smart pivot prompt: `[Pick New Time]` or `[Cancel Hold]`). NLP handles instant time adjustments (*"make it 10pm"*).

**Auto-Offset Ledger Rule:**
Direct full payments deposit funds straight to the venue owner's account at 0% gateway MDR. PitchBox increments the owner's liability ledger:
$$\text{dues\_balance} += 20.00$$
This is recovered by deducting ₹20 from the owner's ₹80 cut on future online advance bookings until $\text{dues\_balance} == 0$. Reconciled via an automated audit sent every Monday at 9:00 AM IST.

### 3.3 Dynamic Balance Due & WhatsApp Ticket Slip
Pricing calculation:
$$\text{Balance Due} = (\text{Hourly Rate} \times \text{Hours}) - \text{Advance Paid}$$
The WhatsApp confirmation slip provides an itemized breakdown:
> *⚽ Match Confirmed: Pitch A (7s Football)*  
> *📅 Friday, Oct 10 • 8:00 PM – 9:00 PM*  
> *• Total Ground Fee: ₹1,200*  
> *• Advance Paid Online: ₹100*  
> *• Balance Due at Ground: ₹1,100 (Cash / Counter UPI)*

---

## 4. Caretaker PWA Interface & Safety Mechanics

### 4.1 "Dual-Pill Live Switch" Drawer & Online Mandate
- **Strict Online Mandate:** Caretakers **cannot** book or hold slots while offline. All reservation modifications mandate real-time network connectivity.
- **Drawer Workflow:** The bottom sheet displays match summaries with dimmed locked pills:
  - `[🔊 UPI / Soundbox]`
  - `[💵 Cash]`
- **Live Ping:** Tapping either pill triggers an immediate sub-100ms availability check against PostgreSQL 16. If vacant, the pill illuminates green/amber, auto-blocks the slot, and prompts: *"Confirm ₹X received?"*.

### 4.2 4-Stage Overdue Check-In Timers
1. **$T_0$ (Kickoff):** Caretaker taps `[⚽ On Ground]` $\to$ disarms timer, transitions slot to `IN_PLAY`.
2. **$T+5\text{m}$:** If kickoff arrives without check-in $\to$ PWA vibrates with emergency SOS card: `[📞 Call Captain]`. If captain confirms arrival, caretaker taps `[Mark In-Transit]`. If unanswered, status remains Pending Contact.
3. **$T+10\text{m}$:** Mandatory prompt displays: `[📞 Second Call Attempt]`. If no answer at both $T+5\text{m}$ and $T+10\text{m}$ $\to$ **Instant Auto-Release & Flash Broadcast** to nearby squads; advance forfeited to owner.
4. **$T+15\text{m}$:** Squads marked In-Transit get final prompt: `[📞 Final Call & Confirm]`. Caretaker either marks `[On Ground]` or releases the court.

---

## 5. Technology Selection Matrix (PostgreSQL 16 Engine)

```
+---------------------------------------------------------------------------------------------------+
|                                  TECHNOLOGY SELECTION MATRIX                                      |
+-------------------+----------------------------+-----------------------------+--------------------+
| Architectural Tier| Selected Technology        | Evaluated Alternative       | Primary Rationale  |
+-------------------+----------------------------+-----------------------------+--------------------+
| Relational DB     | PostgreSQL 16 (Local Unix) | SQLite 3 (WAL) / RDS Cloud  | Robust row locking |
|                   | shared_buffers=128MB       |                             | FOR UPDATE SKIP LK,|
|                   | max_connections=30         |                             | zero cloud egress  |
+-------------------+----------------------------+-----------------------------+--------------------+
| Semantic Extr.    | Zero-DB Prompt Context     | SQLite FTS5 / BM25 / Vector | Rules injected into|
|                   | (Gemini 1.5 Flash Prompt)  |                             | Gemini prompt (<2k)|
+-------------------+----------------------------+-----------------------------+--------------------+
| Schedule Display  | Python Pillow (PIL) Image  | WhatsApp Native Flows       | 100% device reach, |
|                   | Rendered in < 30ms         |                             | no UI drop-off,    |
|                   |                            |                             | Day-Part filtering |
+-------------------+----------------------------+-----------------------------+--------------------+
| Audio Pipe        | In-Memory io.BytesIO Pipe  | Disk Temporary .ogg Storage | Zero disk I/O,     |
|                   | <=20s Duration Guard       |                             | <=200KB byte cap   |
+-------------------+----------------------------+-----------------------------+--------------------+
| Realtime Sync     | FastAPI Native WebSockets  | Pusher / Firebase Realtime  | Direct local push, |
|                   |                            |                             | <300ms Caretaker   |
|                   |                            |                             | UI sync, zero fee  |
+-------------------+----------------------------+-----------------------------+--------------------+
| Backup & Recovery | pg_dump Gzip + rclone      | Litestream / RDS Snapshots  | 14-day rolling R2  |
|                   | to Cloudflare R2           |                             | offsite retention  |
+-------------------+----------------------------+-----------------------------+--------------------+
```
