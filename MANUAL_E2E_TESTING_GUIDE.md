# MANUAL_E2E_TESTING_GUIDE.md
# PitchBox — Real-World Manual End-to-End (E2E) Testing Handbook

**Role:** Senior QA Engineer, Manual Testing Specialist, Full-Stack Auditor & Production Readiness Reviewer  
**Platform:** PitchBox (Box Cricket & Football Turf Operations Suite)  
**Target Environment:** Localhost (PC) + Physical Mobile Phone (LAN / Webhook Tunnel)  
**Last Verified:** October 2026 (FastAPI 1.2.0 + React 18.3 + PostgreSQL 16)  

---

## Table of Contents
1. [Project Inspection Findings](#1-project-inspection-findings)
2. [Prerequisites and Local Setup](#2-prerequisites-and-local-setup)
3. [Network and Mobile Access Setup](#3-network-and-mobile-access-setup)
4. [Account and Test-Data Preparation](#4-account-and-test-data-preparation)
5. [Owner Setup (Computer Browser A)](#5-owner-setup-computer-browser-a)
6. [Customer Registration and Booking (Real Mobile Phone)](#6-customer-registration-and-booking-real-mobile-phone)
7. [Caretaker Assignment and Task Execution (Browser B / Second Device)](#7-caretaker-assignment-and-task-execution-browser-b--second-device)
8. [WhatsApp Notification Verification](#8-whatsapp-notification-verification)
9. [Booking Synchronization](#9-booking-synchronization)
10. [Payment Initiation and Caretaker Confirmation](#10-payment-initiation-and-caretaker-confirmation)
11. [Failure, Concurrency, and Authorization Tests](#11-failure-concurrency-and-authorization-tests)
12. [Cleanup and Data Reset](#12-cleanup-and-data-reset)
13. [Evidence Templates and Bug Reporting](#13-evidence-templates-and-bug-reporting)
14. [Final Production-Readiness Checklist](#14-final-production-readiness-checklist)

---

## 1. Project Inspection Findings

An architectural inspection of the repository codebase (`backend/`, `frontend/`, `scripts/`, `tests/`) reveals the following verified implementation reality:

### 1.1 Architecture & Component Inventory

| Component | Codebase Implementation | Status | Inspection Details |
|---|---|---|---|
| **Backend Runtime** | FastAPI (Python 3.12+), SQLAlchemy 2.0 Async, asyncpg | `IMPLEMENTED` | Located in `backend/app/main.py`. Runs on port `8000`. |
| **Frontend Runtime** | Vite 5, React 18, Tailwind CSS, Lucide Icons | `IMPLEMENTED` | Located in `frontend/`. Runs on port `5173`. Proxies `/api` and `/ws` to port `8000`. |
| **Database** | PostgreSQL 16 (local instance on port 5432) | `IMPLEMENTED` | Connection via asyncpg URL in `.env`. 9 core relational tables created via Alembic. |
| **Authentication** | Session-less Token / Role-Switcher | `PARTIALLY IMPLEMENTED` | Frontend employs a 3-role command suite pill switch (`Caretaker POS`, `Manager Console`, `Owner HQ`). Mobile authentication relies on customer phone numbers in payloads. |
| **Slot State Machine** | 10-state life-cycle in PostgreSQL | `IMPLEMENTED` | `AVAILABLE`, `HELD`, `BOOKED`, `IN_PLAY`, `COMPLETED`, `CANCELLED_CREDITED`, `CANCELLED_PARTIAL`, `FORFEITED`, `LATE_OVERDUE`, `NO_SHOW_RELEASED`. |
| **Realtime Sync** | Native FastAPI WebSockets (`/api/v1/crm/ws/{turf_id}`) | `IMPLEMENTED` | Implemented in `backend/app/services/websocket_manager.py` and `useSlotWebSocket.ts`. Pushes updates in $<300\text{ms}$. |
| **Fast Triage Guardrail**| TypeSafe AI Jev Engine | `IMPLEMENTED` | `backend/app/services/jev_triage.py`. Sub-200ms deterministic classification into typed Enums. |
| **Voice-Note Parser** | Gemini 1.5 Flash (In-Memory Audio Stream) | `IMPLEMENTED` | Ingests `.ogg`/Opus audio notes ($\le 20\text{s}$, $\le 200\text{KB}$) without disk writes. |
| **7-Day Grid Renderer**| Python Pillow (PIL) | `IMPLEMENTED` | Dynamic $800 \times 600$ pixel status image generator in `backend/app/services/pil_grid.py` ($<30\text{ms}$). |
| **WhatsApp Channel** | Meta WhatsApp Cloud API Webhooks | `IMPLEMENTED` | Webhook receiver in `backend/app/api/v1/whatsapp.py` with HMAC-SHA256 signature checks. Requires public HTTPS tunnel for local receipt. |
| **Payment Model** | Linear ₹100/hr advance + Venue Settlement | `IMPLEMENTED` | Dynamic UPI QR generation in `backend/app/services/upi_qr.py`. Dual-Pill Soundbox vs Cash settlement in `SoundboxModal.tsx`. |

### 1.2 Feature Gaps & Testing Realities
1. **SMS OTP Gateway:** The application does not use Twilio/SMS OTP. Player identification is directly bound to their WhatsApp sender ID (`from` phone number) and transaction reference tokens.
2. **Local WhatsApp Delivery:** Because Meta Cloud API webhooks require a public HTTPS endpoint, testing real WhatsApp messages locally requires starting a Cloudflare Tunnel or ngrok tunnel pointing to port `8000`.

---

## 2. Prerequisites and Local Setup

Follow these exact steps to start the complete platform on your computer.

### Step 2.1: Verify Prerequisites
Ensure the following tools are installed:
- Python 3.12+ (or 3.14) with virtual environment at `.venv`
- Node.js 18+ and npm
- PostgreSQL 16 running on port 5432 with database `pitchbox_test`

### Step 2.2: Database Preparation & Seeding
Open PowerShell in the project root:
```powershell
# Set Python path and seed demo data for GreenPlay Arena (DEFAULT_TURF_ID: 11111111-2222-3333-4444-555555555555)
$env:PYTHONPATH="."
.\.venv\Scripts\python.exe scripts/seed_demo.py
```
- [ ] **Expected Output:**
  ```text
  Successfully seeded DEFAULT_TURF_ID into database!
  ```
- [ ] Confirm with a quick check:
  ```powershell
  (Invoke-RestMethod -Uri "http://localhost:8000/api/v1/crm/slots/11111111-2222-3333-4444-555555555555").Count
  ```
  Expected output: `48`

### Step 2.3: Start Backend API Server
Open a dedicated PowerShell terminal (Terminal 1):
```powershell
$env:PYTHONPATH="."
.\.venv\Scripts\uvicorn.exe backend.app.main:app --host 0.0.0.0 --port 8000 --reload
```
- [ ] **Expected Output:**
  ```text
  INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
  INFO:     Application startup complete.
  ```
- [ ] Open `http://localhost:8000/health` in your browser. Expected: `{"status":"healthy","database":"connected"}`.

### Step 2.4: Start Frontend Development Server
Open a second PowerShell terminal (Terminal 2):
```powershell
cd frontend
npm run dev -- --host 0.0.0.0
```
- [ ] **Expected Output:**
  ```text
  VITE v5.4.10  ready in 320 ms
  ➜  Local:   http://localhost:5173/
  ➜  Network: http://<YOUR_LOCAL_IP>:5173/
  ```
- [ ] Open `http://localhost:5173/` in your computer browser. Confirm the top bar shows **`WS LIVE`** 🟢.

---

## 3. Network and Mobile Access Setup

> [!IMPORTANT]
> `localhost` on your mobile phone refers to the phone itself, **not** your computer. You must connect your phone to your computer's local Wi-Fi IP.

```
┌────────────────────────────────────────────────────────┐
│                      LOCAL WI-FI                       │
│                                                        │
│   [ Computer: 192.168.x.x ] ◄──────► [ Mobile Phone ]  │
│     - FastAPI Backend :8000            - Safari/Chrome │
│     - Frontend Vite :5173              - Caretaker PWA │
│     - Owner Browser A                                  │
└────────────────────────────────────────────────────────┘
                           ▲
                           │ HTTPS Tunnel (Cloudflare / ngrok)
                           ▼
              [ Meta WhatsApp Cloud API ]
```

### 3.1 Step-by-Step LAN Access for Mobile Phone
1. **Find your computer's local IP address:**
   ```powershell
   ipconfig
   ```
   Locate your Wi-Fi adapter's **IPv4 Address** (e.g. `192.168.1.45`).
2. **Allow inbound connections through Windows Firewall:**
   ```powershell
   New-NetFirewallRule -DisplayName "PitchBox Dev Ports" -Direction Inbound -LocalPort 5173,8000 -Protocol TCP -Action Allow
   ```
3. **Connect phone to the same Wi-Fi network:**
   - Open mobile browser (Safari on iOS or Chrome on Android).
   - Navigate to: `http://192.168.1.45:5173/`
   - [ ] Confirm the PitchBox Command Suite loads and displays `WS LIVE` 🟢.

### 3.2 Secure HTTPS Tunnel for Meta WhatsApp Cloud API
Because WhatsApp servers must deliver webhook events to your computer over public HTTPS:

1. **Start Cloudflare Tunnel (no account required):**
   ```powershell
   cloudflared tunnel --url http://localhost:8000
   ```
   Or using ngrok:
   ```powershell
   ngrok http 8000
   ```
2. Note the generated HTTPS URL (e.g. `https://pitchbox-test.trycloudflare.com`).
3. Set your Meta App Webhook Callback URL:
   - **URL:** `https://pitchbox-test.trycloudflare.com/webhook/whatsapp`
   - **Verify Token:** Matches `META_VERIFY_TOKEN` in `.env` (`pitchbox_verify_token_secure`).

---

## 4. Account and Test-Data Preparation

We will execute all tests across three strictly isolated sessions:

| Role | Device / Session | Identifier | Purpose |
|---|---|---|---|
| **Property Owner** | Computer — Desktop Chrome (Profile 1) | `Owner Admin` | High-level ledger audit, shift closure, fee cap review |
| **Customer / Guest** | Physical Mobile Phone (WhatsApp / Safari) | `+919876543210` (`Azd Player`) | Voice notes, slot availability, UPI advance payment |
| **Ground Caretaker** | Computer — Chrome Incognito or Second Browser | `Ramesh Caretaker` | Match check-in ($T_0$), Dual-Pill settlement, walk-in locks |
| **Customer B** | Computer — Firefox Incognito | `+919900011122` (`Vikram`) | Concurrency collisions and double-booking stress tests |

### Baseline Test Data Sheet
- **Turf ID:** `11111111-2222-3333-4444-555555555555` (**GreenPlay Arena Koramangala**)
- **Pitches:**
  - `Pitch A`: 7s Football (Prime Rate: ₹1,200/hr, Standard: ₹800/hr)
  - `Court B`: Box Cricket (Standard: ₹1,000/hr)
- **Timezone:** Asia/Kolkata (IST, UTC+05:30)
- **Standard Micro-Advance:** ₹100 / hour linear lock

---

## 5. Owner Setup (Computer Browser A)

### Test Case TC-OWN-01: Review Financial Ledger & ₹2,999 Fee Cap
- **Role:** Property Owner
- **Device:** Computer — Browser A (Standard Chrome)
- **Precondition:** Backend & Frontend running; demo data seeded.
- **Manual Steps:**
  1. Open `http://localhost:5173/`.
  2. In the top navigation "Role Switcher", click **`👑 OWNER HQ`**.
  3. Inspect the KPI cards:
     - **Today's Total Revenue:** Shows digital escrow + counter cash.
     - **UPI Soundbox vs Cash:** Displays verified counter collections.
     - **Escrow Token Advances:** Displays ₹80/hr net owner share (₹20 platform fee deducted).
     - **Monthly Fee Cap Progress:** Displays progress bar towards ₹2,999 maximum platform cap.
- [ ] **Expected Result:** Financial figures render accurately without NaN or null errors.
- [ ] **API Verification:**
  ```powershell
  Invoke-RestMethod -Uri "http://localhost:8000/api/v1/admin/ledger-summary?turf_id=11111111-2222-3333-4444-555555555555" | ConvertTo-Json
  ```
  Returns `is_cap_reached: false`, `monthly_fee_cap: 2999.0`.

### Test Case TC-OWN-02: Caretaker Shift Handover & Variance Audit
- **Role:** Property Owner
- **Device:** Computer — Browser A
- **Manual Steps:**
  1. In **OWNER HQ**, scroll down to **Caretaker Shift Handover & Drawer Audit**.
  2. Verify input fields:
     - `Caretaker on Duty`: defaults to `Ramesh`.
     - `Expected Cash (₹)`: displays expected counter cash.
     - `Actual Counted Cash (₹)`: change value to test variance indicator:
       - Enter equal value: Indicator shows **`DRAWER BALANCED (+₹0)`** in green.
       - Enter value less than expected: Indicator flags **`CASH SHORTFALL DETECTED (-₹200)`** in red.
  3. Add note: *"Shift handover completed cleanly."*
  4. Click **`LOG SHIFT HANDOVER & LOCK DRAWER`**.
- [ ] **Expected Result:** Green banner confirms shift closure. Record logged to database.

---

## 6. Customer Registration and Booking (Real Mobile Phone)

### Test Case TC-CUS-01: Natural Language Availability Query (WhatsApp)
- **Role:** Customer / Squad Captain
- **Device:** Physical Mobile Phone — WhatsApp
- **Precondition:** Cloudflare tunnel active; webhook connected.
- **Manual Steps:**
  1. Open WhatsApp on your phone and message the registered PitchBox business number.
  2. Send text: *"Is 7s football available tonight around 8 PM?"*
- [ ] **Expected Result:**
  - Jev Fast Triage classifies intent as `SLOT_QUERY` in $<200\text{ms}$.
  - WhatsApp replies with interactive day-part buttons or a 7-day schedule grid image.
  - Server logs confirm: `INFO: Jev triage: SLOT_QUERY (latency < 5ms)`.

### Test Case TC-CUS-02: Multimodal Voice-Note Booking Parsing
- **Role:** Customer / Squad Captain
- **Device:** Physical Mobile Phone — WhatsApp
- **Manual Steps:**
  1. Record an audio voice note ($\le 15\text{s}$) in Hindi or English:
     *"Bhai kal raat ko 8 se 10 baje 7s football slot book kar do."*
  2. Send the voice note.
- [ ] **Expected Result:**
  - Gemini 1.5 Flash parses the audio stream without temporary disk storage.
  - Bot replies with booking summary card:
    - **Venue:** GreenPlay Arena (7s Football)
    - **Slot:** Tomorrow, 08:00 PM – 10:00 PM (2 hrs)
    - **Micro-Advance:** ₹200 (₹100/hr)
    - **Balance Due at Venue:** ₹2,200
  - Interactive Dual-Payment deck appears:
    `[Pay ₹200 Advance]` | `[Pay Full ₹2,400]` | `[Change / Cancel]`

### Test Case TC-CUS-03: Slot Lock Invariant (5-Minute Atomic Hold)
- **Role:** Customer
- **Manual Steps:**
  1. Tap `[Pay ₹200 Advance]`.
- [ ] **Expected Result:**
  - Customer receives dynamic UPI QR code with unique transaction reference.
  - Database row for the requested slot immediately transitions from `AVAILABLE` $\rightarrow$ `HELD`.
  - Caretaker CRM slot turns **Yellow (`HELD`)** in real-time ($<300\text{ms}$).

---

## 7. Caretaker Assignment and Task Execution (Browser B / Second Device)

### Test Case TC-CAR-01: Realtime CRM Reception Calendar
- **Role:** Ground Caretaker
- **Device:** Computer (Chrome Incognito) or Mobile Phone via LAN (`http://192.168.1.x:5173`)
- **Manual Steps:**
  1. Open the Caretaker CRM view.
  2. Confirm top bar displays **`WS LIVE`** 🟢.
  3. Verify color-coded slot grid:
     - 🟢 **AVAILABLE**: Empty slot with 1-Tap Walk-In pills (`[UPI]` / `[CASH]`).
     - 🟡 **HELD**: Slot held by online customer awaiting UPI payment.
     - 🔵 **IN_PLAY**: Active match currently on ground.
     - 🟠 **LATE_OVERDUE**: SOS Alert for squads late past kickoff.

### Test Case TC-CAR-02: Match Check-In ($T_0$) Transition
- **Role:** Ground Caretaker
- **Manual Steps:**
  1. Locate a booking in `BOOKED` status (e.g. Ref `#PB-803` - Vikram Strikers).
  2. Click **`⚽ ON GROUND (CHECK-IN)`** (or press hotkey `[C]`).
- [ ] **Expected Result:**
  - Slot status transitions atomically to `IN_PLAY` (Blue).
  - Toast banner: *"Match #PB-803 checked in • Slot is IN PLAY."*
  - Overtime stopwatch begins counting.

### Test Case TC-CAR-03: Overdue SOS Ladder & No-Show Auto-Release
- **Role:** Ground Caretaker
- **Manual Steps:**
  1. Inspect the top **Late Arrival SOS Alerts** drawer.
  2. Locate overdue booking `#PB-801` (Azd Squad).
  3. Observe call attempt counter (`Call Attempts: 1/2`).
  4. Click `📞 CALL CAPTAIN (+919876543210)`: Phone initiates call or launches dialer.
  5. Click **`MARK IN-TRANSIT`**: Toast confirms T+15m grace period granted.
  6. Click **`RELEASE SLOT TO WALK-IN`**:
- [ ] **Expected Result:**
  - Status updates to `NO_SHOW_RELEASED`.
  - ₹100 advance forfeited to owner balance.
  - Slot reverts to `AVAILABLE` for waiting walk-in squads.

---

## 8. WhatsApp Notification Verification

Verify real WhatsApp notifications delivered to your phone:

| Event | Recipient | Expected Content | Verification Check |
|---|---|---|---|
| **Hold Initiated** | Customer | UPI QR link, ₹100/hr amount, 5-minute countdown | Real message on phone |
| **Payment Confirmed** | Customer | **Match Ticket**: QR Code for entry, Captain Name, Balance Due at venue | Real message on phone |
| **Match Checked-In** | Customer | *"Your squad is checked in on Pitch A. Have a great game!"* | Real message on phone |
| **Match Completed** | Customer | Digital Tax Invoice PDF download + venue review invitation | Real message on phone |
| **Cancellation Voucher** | Customer | Net Match Credit voucher code (30-day validity, ₹80/hr net value) | Real message on phone |

- [ ] Confirm no duplicated messages appear upon page reload.
- [ ] Confirm all amounts match the booked pitch hourly rate.

---

## 9. Booking Synchronization

### Test Case TC-SYNC-01: Multi-Device Real-Time Push (<300ms SLA)
Arrange two screens side-by-side:
- **Left Screen:** Owner Dashboard (`👑 OWNER HQ`)
- **Right Screen:** Caretaker Desk (`🎮 CARETAKER POS`)

1. **Trigger Action on Right Screen:**
   - On an available slot, click **`💵 CASH WALK-IN`** (or press `[N]`).
2. **Observe Left Screen without refreshing:**
   - [ ] Slot turns **Yellow (`HELD`)** within $<300\text{ms}$.
3. **Trigger Action on Right Screen:**
   - Click `⚽ ON GROUND (CHECK-IN)`.
4. **Observe Left Screen without refreshing:**
   - [ ] Slot turns **Blue (`IN_PLAY`)** instantaneously.
5. **Simulate Network Drop:**
   - Toggle Wi-Fi off on Caretaker device for 10 seconds, then reconnect.
   - [ ] Caretaker CRM automatically reconnects to WebSocket (`WS LIVE`).
   - [ ] Current slot states are re-synchronized without lost updates.

---

## 10. Payment Initiation and Caretaker Confirmation

### Test Case TC-PAY-01: Dual-Pill Balance Settlement Drawer
- **Role:** Ground Caretaker
- **Device:** Computer / Mobile Browser
- **Precondition:** Match is in `IN_PLAY` status.
- **Manual Steps:**
  1. Click **`COLLECT BALANCE ₹1100 & SETTLE`** (or press hotkey `[S]`).
  2. The **Anti-Leakage Dual-Pill Drawer** modal opens:
     - Header: *"Confirm ₹1100 Received? • Ref: #PB-802 • Ramesh XI"*
     - Advance Paid: ₹100 | Total: ₹1,200 | Balance Due: ₹1,100
  3. Select settlement pill:
     - Tap **`🔊 UPI SOUNDBOX`** (if player paid via Soundbox QR).
     - Tap **`💵 CASH FULL`** (if player handed physical cash).
  4. Test swipe threshold protection:
     - Drag the swipe slider to 50% and release $\rightarrow$ Slider snaps back to 0%. (Must reach $\ge 85\%$).
     - Drag slider past 85% to 100% $\rightarrow$ Confirmation triggers.
- [ ] **Expected Result:**
  - Modal closes.
  - Toast: *"Settled ₹1100 via CASH."*
  - Slot updates to `COMPLETED`.
  - In Owner HQ, Caretaker Cash liability increments by ₹1,100.

### Test Case TC-PAY-02: Offline Settlement Buffer & IndexedDB Sync
- **Role:** Ground Caretaker
- **Manual Steps:**
  1. Open DevTools $\rightarrow$ Network tab $\rightarrow$ select **Offline**.
  2. Settle an active match using the Dual-Pill Drawer.
- [ ] **Expected Result:**
  - UI captures settlement locally with a secure swipe token (`SWIPE_VERIFIED_...`).
  - Top bar displays **`QUEUE: 1`** badge.
  3. Re-enable network in DevTools (Online).
  4. Click the **`QUEUE: 1`** badge.
- [ ] **Expected Result:**
  - Offline settlement is drained to `/api/v1/crm/settle-offline`.
  - Badge clears (`QUEUE: 0`).
  - Ledger reconciles the offline transaction.

---

## 11. Failure, Concurrency, and Authorization Tests

### Test Case TC-CONC-01: ACID Row Lock & Double-Booking Collision
- **Role:** Customer A (Phone) & Customer B (Firefox Incognito)
- **Objective:** Verify PostgreSQL `SELECT ... FOR UPDATE SKIP LOCKED` guarantees zero double-bookings.
- **Manual Steps:**
  1. Have Customer A and Customer B both open the exact same slot (e.g. 09:00 PM – 10:00 PM).
  2. Both tap `[Hold Slot]` simultaneously.
- [ ] **Expected Result:**
  - Exactly **one** customer succeeds and receives the 5-minute hold and UPI QR code.
  - The other customer receives an immediate conflict notice: *"This slot is currently held by another player. Please select another slot."*
  - Database verification: Only 1 row exists with `status = 'HELD'`.

### Test Case TC-CONC-02: Automatic Hold Expiration (300s TTL)
- **Role:** Customer A
- **Manual Steps:**
  1. Hold an available slot to generate the UPI QR code.
  2. Do not complete payment. Wait 5 minutes (300 seconds).
- [ ] **Expected Result:**
  - Background task releases the slot atomically.
  - Slot status reverts from `HELD` $\rightarrow$ `AVAILABLE`.
  - Any subsequent payment callback triggers `HOLD_EXPIRED_REFUND_TRIGGERED`.

### Test Case TC-SEC-01: Caretaker Boundary & Privilege Escalation
- **Role:** Caretaker
- **Manual Steps:**
  1. Attempt to call owner financial endpoints directly:
     ```powershell
     Invoke-RestMethod -Method Post -Uri "http://localhost:8000/api/v1/admin/shift-close" -ContentType "application/json" -Body '{"turf_id":"11111111-2222-3333-4444-555555555555","caretaker_name":"Fake","shift_start":"2026-10-23T00:00:00Z","shift_end":"2026-10-23T08:00:00Z","expected_cash":-500,"actual_cash_counted":0}'
     ```
- [ ] **Expected Result:** Backend validation blocks invalid inputs (`HTTP 422: expected_cash must be >= 0`).

---

## 12. Cleanup and Data Reset

To reset your local database to a clean, known testing state:

```powershell
$env:PYTHONPATH="."
.\.venv\Scripts\python.exe -c "
import asyncio
from backend.app.core.database import async_session_factory
from sqlalchemy import text

async def reset():
    async with async_session_factory() as session:
        await session.execute(text('DELETE FROM turf_escrow_ledger;'))
        await session.execute(text('DELETE FROM owner_auto_offset_ledger;'))
        await session.execute(text('DELETE FROM turf_credit_vouchers;'))
        await session.execute(text('DELETE FROM payments;'))
        await session.execute(text('DELETE FROM bookings;'))
        await session.execute(text('DELETE FROM turf_slots;'))
        await session.execute(text('DELETE FROM pitches;'))
        await session.execute(text('DELETE FROM turf_balances;'))
        await session.execute(text('DELETE FROM turfs;'))
        await session.commit()
        print('Database wiped clean.')

asyncio.run(reset())
"

# Re-seed baseline test data
.\.venv\Scripts\python.exe scripts/seed_demo.py
```

---

## 13. Evidence Templates and Bug Reporting

Use this template when logging issues discovered during manual testing:

```markdown
### [DEFECT-ID] Title of Issue

- **Severity:** [P0 - Critical / P1 - High / P2 - Medium / P3 - Low]
- **Role & Device:** [Owner / Customer / Caretaker] on [Desktop Chrome / iPhone Safari / WhatsApp]
- **Test Case Reference:** [e.g. TC-PAY-01]
- **Timestamp:** YYYY-MM-DD HH:MM:SS IST

#### Steps to Reproduce
1. Log in as Caretaker on mobile browser.
2. Open match check-in drawer for Booking #PB-802.
3. Swipe settlement slider past 85%.

#### Expected Result
Slot completes and cash ledger updates by ₹1,100.

#### Actual Result
Status code 422 returned in DevTools console.

#### Captured Evidence
- Screenshot: [Attach redacted screenshot]
- Server Log: `ERROR: ...`
- Request Payload: `{"booking_id": "...", ...}`
```

---

## 14. Final Production-Readiness Checklist

Mark each item only after executing the manual test and verifying observable evidence:

### Core Booking & State Machine
- [ ] **TC-CONC-01:** ACID row locking verified (zero double-bookings under simultaneous requests).
- [ ] **TC-CONC-02:** 300-second TTL automatically expires unconfirmed slot holds.
- [ ] **TC-CUS-02:** Voice-note parsing extracts date, pitch, and duration from $\le 20\text{s}$ audio.
- [ ] **TC-CUS-01:** Jev fast triage classifies intent in $<200\text{ms}$.

### Caretaker CRM & Real-Time Sync
- [ ] **TC-CAR-01:** WebSocket connects with `WS LIVE` indicator in $<300\text{ms}$.
- [ ] **TC-CAR-02:** Check-in transitions slot from `BOOKED` to `IN_PLAY` with live overtime timer.
- [ ] **TC-CAR-03:** Late overdue SOS alert displays `[📞 Call Captain]` button.
- [ ] **TC-PAY-02:** Offline settlements buffer locally and drain successfully upon reconnection.

### Financial Reconciliation & Anti-Leakage
- [ ] **TC-PAY-01:** Dual-Pill Drawer distinguishes UPI Soundbox vs Cash collections.
- [ ] **TC-OWN-01:** Owner HQ accurately tracks ₹2,999 monthly platform fee cap.
- [ ] **TC-OWN-02:** Shift handover drawer detects physical cash shortfalls and surpluses.

### Final Verdict
- [ ] **READY FOR PRODUCTION**
- [ ] **CONDITIONALLY READY**
- [ ] **NOT READY**
