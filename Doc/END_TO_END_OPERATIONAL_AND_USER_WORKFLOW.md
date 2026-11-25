# PitchBox — End-to-End Operational & User Workflow

**Document Status:** Production-Ready Baseline  
**Version:** 1.2.0  
**Author:** Principal AI Product Manager & Systems Architect  
**Scope:** Complete Transaction Trajectory, Mermaid Sequence Diagrams, Edge Degradations, Escalation Runbooks  

---

## 1. Architectural System Overview

PitchBox orchestrates real-time communication between players, generative models, local transactional storage, and ground staff hardware:

```
+-------------------+       +--------------------+       +-------------------------+
| Player (WhatsApp) | <---> | Meta Cloud API     | <---> | FastAPI Ingestion Layer |
+-------------------+       +--------------------+       +-------------------------+
                                                                     │
                                             ┌───────────────────────┴──────────────────────┐
                                             ▼                                              ▼
                                 +-----------------------+                      +-----------------------+
                                 | Jev Sub-200ms Triage  |                      | Payment Gateway (UPI) |
                                 +-----------------------+                      +-----------------------+
                                             │                                              │
                      ┌──────────────────────┴──────────────────────┐                       │
                      ▼                                             ▼                       │
          +-----------------------+                     +-----------------------+           │
          | Gemini 1.5 Flash      |                     | PIL Grid Renderer     |           │
          | (In-Memory Audio Pipe)|                     | (800x600 PNG <30ms)   |           │
          +-----------------------+                     +-----------------------+           │
                      │                                             │                       │
                      └──────────────────────┬──────────────────────┘                       │
                                             ▼                                              │
                                 +-----------------------+                                  │
                                 | PostgreSQL 16 (Socket)| <────────────────────────────────┘
                                 | (FOR UPDATE SKIP LK)  |
                                 +-----------------------+
                                             │
                                             ▼ (WebSocket Broadcast < 300ms)
                                 +-----------------------+
                                 | Caretaker Mobile PWA  |
                                 +-----------------------+
```

---

## 2. End-to-End Sequence Diagram (Mermaid.js)

The following sequence diagram maps the complete lifecycle of a booking from the initial inbound WhatsApp voice note to the final post-match Soundbox settlement.

```mermaid
sequenceDiagram
    autonumber
    actor Player as Team Captain (Azd)
    participant Meta as Meta WhatsApp Cloud API
    participant API as FastAPI Ingestion Router
    participant Jev as Jev Fast Triage
    participant Gemini as Gemini 1.5 Flash (Audio Parser)
    participant PIL as PIL 7-Day Grid Renderer
    participant DB as PostgreSQL 16 (Local Socket)
    participant PG as UPI Payment Gateway (Cashfree/Razorpay)
    participant PWA as Caretaker Mobile PWA (Ramesh)
    actor Caretaker as Ground Caretaker (Ramesh)

    %% Step 1: User Trigger
    Player->>Meta: Inbound WhatsApp Voice Note (<=20s, <=200KB) ("Friday 8 PM 7s pitch open ah?")
    Meta->>API: POST /webhook/whatsapp (Payload + X-Hub-Signature-256)
    
    %% Step 2: Verification & Triage
    API->>API: Validate HMAC SHA-256 Signature
    API-->>Meta: HTTP 200 OK (<20ms Ingestion ACK)
    API->>Jev: Classify Intent (<200ms)
    Jev-->>API: Intent: NEW_BOOKING (Route to Audio Parser)
    
    %% Step 3: Multimodal Extraction & Grid Rendering
    par Multimodal Parsing & Grid Check
        API->>Gemini: Stream raw .ogg bytes via in-memory io.BytesIO
        Gemini-->>API: JSON: {sport: "football", pitch_type: "7s", date: "2026-10-09", time: "20:00", duration: 60}
    and Render PIL Grid (<30ms)
        API->>PIL: Fetch or Generate 800x600 Schedule PNG
        PIL-->>API: Return schedule_20261009.png
    end

    %% Step 4: ACID Verification & 10-Minute Hold
    API->>DB: BEGIN; SELECT ... FOR UPDATE SKIP LOCKED;
    alt Slot is Available
        DB->>DB: UPDATE turf_slots SET status = 'HELD', hold_expires_at = NOW() + INTERVAL '10 minutes'
        DB-->>API: Slot Reserved (10-Minute Hold ID: #HLD849)
        API->>DB: COMMIT;
    else Slot Already Occupied
        DB-->>API: Slot Conflict (Already Booked/Held)
        API->>DB: ROLLBACK;
        API->>Meta: Send "Slot Unavailable" + PIL 7-Day Matrix + Day-Part Filter List
        Meta->>Player: Display Alternatives
    end

    %% Step 5: Dual-Payment Deck & Cashfree Link Dispatch
    API->>PG: Create Cashfree Payment Link (₹100/hr, Easy Split Vendor, Ref: #HLD849)
    PG-->>API: Payment Link URL + Dynamic UPI QR
    API->>Meta: Send PIL Schedule Card + Dual-Payment 3-Button Deck
    Meta->>Player: Display 3 Buttons: [💳 Pay ₹100] [💰 Pay Full] [🔄 Change/Cancel]

    %% Step 6: Payment Realization (Webhook + Poller Fallback)
    Player->>PG: Pays ₹100/hr Advance via Cashfree UPI Link / QR
    PG->>API: POST /api/v1/payments/webhook/cashfree (x-webhook-signature + ms-timestamp)
    API->>API: Validate HMAC-SHA256 Signature & 300s Replay Window
    API-->>PG: HTTP 200 OK
    
    %% Step 7: Booking Lock, Match Pass & Real-Time Sync
    API->>DB: UPDATE turf_slots SET status = 'BOOKED' + Log booking_events
    DB-->>API: Status = BOOKED (Ticket ID: #AZD92)
    
    par Dispatch HMAC-Signed Match Pass & Real-Time Sync
        API->>Meta: Send Branded Match Pass PNG (/api/v1/schedule/match-pass) + Balance Due
        Meta->>Player: Deliver Branded Match Slip
    and PWA WebSocket Push (<300ms)
        API->>PWA: WS Broadcast (/api/v1/ws/{turf_id}): {event: "SLOT_BOOKED", status: "GREEN"}
        PWA->>Caretaker: Screen flashes Green, vibrates: "Pitch 1 reserved by Azd"
    end

    %% Step 8: Match Day & 4-Stage Check-In Protocol
    Note over Player, Caretaker: Match Day: Friday 7:50 PM (T - 10 Minutes)
    API->>Meta: Trigger Automated Match Nudge (Arrival alert, ₹1,100 balance notice)
    Meta->>Player: Deliver Pre-Match Reminder

    Note over Player, Caretaker: Friday 8:00 PM (Kickoff T0)
    alt Captain on Ground at T0
        Caretaker->>PWA: Taps [⚽ On Ground]
        PWA->>API: POST /api/caretaker/checkin (booking_id: "#AZD92")
        API->>DB: UPDATE turf_slots SET status = 'IN_PLAY'
        API->>PWA: Slot turns Blue (In-Play), Overtime timer starts
    else Unchecked at T + 5 Minutes
        API->>PWA: WS Broadcast: {event: "OVERDUE_LADDER_STAGE_1", overdue: 5}
        PWA->>Caretaker: Vibrate & Display SOS Card: [📞 Call Captain Azd]
        Caretaker->>Player: Calls Captain -> Learns Azd is 2m away -> Taps [Mark In-Transit]
    else Still Unchecked at T + 10 Minutes
        API->>PWA: WS Broadcast: {event: "OVERDUE_LADDER_STAGE_2", overdue: 10}
        PWA->>Caretaker: Mandatory Prompt: [📞 Second Call Attempt]
        opt If Unanswered at both T+5m and T+10m
            PWA->>API: Auto-Release Triggered
            API->>DB: UPDATE turf_slots SET status = 'AVAILABLE' (Advance Forfeited to Owner)
            API->>Meta: Broadcast WhatsApp Flash-Fill to local squads
        end
    end

    %% Step 9: End-Whistle Soundbox Settlement
    Note over Player, Caretaker: Friday 8:50 PM (Match Whistle)
    PWA->>Caretaker: Display Amber Card: "Pitch 1 • Match Complete • ₹1,100 Balance Due"
    Player->>Caretaker: Scans Counter QR for ₹1,100
    Note over Caretaker: Paytm / PhonePe Soundbox chirps: "Paytm par ₹1,100 prapt hue"
    Caretaker->>PWA: Opens Dual-Pill Drawer -> Confirms [🟢 UPI / Soundbox]
    PWA->>API: POST /api/caretaker/settle (booking_id: "#AZD92", mode: "UPI_SOUNDBOX")
    API->>DB: UPDATE turf_slots SET status = 'COMPLETED', balance_collected = 110000
    API->>Meta: Dispatch Digital Tax Invoice & Turf Rating Invite
```

---

## 3. Edge Cases & Graceful Degradations

```
+---------------------------------------------------------------------------------------------------+
|                                  EDGE CASE HANDLING MATRIX                                        |
+------------------------------+----------------------------------+---------------------------------+
| Failure Vector               | Immediate System Behavior        | Degradation / Recovery Path     |
+------------------------------+----------------------------------+---------------------------------+
| 1. Simultaneous Slot Contest | PostgreSQL `FOR UPDATE SKIP LK`  | 1st user acquires hold; 2nd user|
|    (Race Condition)          | skips row without deadlock       | receives alternative slot matrix|
| 2. Inaudible / Noisy Voice   | Gemini confidence < 0.70 or      | Bot presents 3-row day-part     |
|    Note (Acoustic Failure)   | schema parsing error             | list: [Morning] [Afternoon]...  |
| 3. 5-Minute Hold Expiry      | hold_expires_at < NOW()          | Slot atomically becomes open;   |
|    (Unpaid Slot)             | detected on next query           | WhatsApp user notified to rebook|
| 4. Late Payment Gateway Web- | Payment arrives at T+305s; slot  | If taken: autonomous ₹80 net    |
|    hook (After 5m Expiry)    | was acquired by another team     | 30-day Match Pass issued        |
| 5. Meta WhatsApp Outage      | Webhook delivery fails or 503    | Caretaker PWA operates online;  |
|    (External API Down)       | returned by Meta Graph API       | players call venue directly     |
| 6. Caretaker Connectivity    | Spotty mobile internet at turf   | Offline holds strictly denied;  |
|    Drop (No Offline Holds)   | counter                          | settlement buffered in outbox   |
| 7. Direct Full Payment       | Player taps [Pay Full Fee]       | 100% funds go to owner; ₹20 fee |
|    (0% Gateway MDR)          | directly to owner QR             | logged in auto-offset ledger    |
+------------------------------+----------------------------------+---------------------------------+
```

### 3.1 Race Condition: Simultaneous Slot Collision
- **Scenario:** Two captains (Azd and Rohan) request Friday 8:00 PM on Pitch 1 at the exact same millisecond.
- **Resolution:**
  1. Both requests hit `/webhook/whatsapp` and parse valid JSON.
  2. Both execute PostgreSQL 16 transaction: `SELECT ... FOR UPDATE SKIP LOCKED`.
  3. Azd’s transaction locks and acquires the row first, updating status to `HELD` with a 300-second TTL.
  4. Rohan’s transaction skips the locked row and receives zero rows returned.
  5. The backend catches this, rolls back Rohan’s transaction, generates an updated PIL 7-Day Matrix image, and sends Rohan an interactive Day-Part alternative list:
     > *"Pitch 1 at 8:00 PM was just held by another captain! However, Pitch 1 is open at 9:00 PM, or Pitch 2 is open at 8:00 PM. Tap below to grab an alternative:"*

### 3.2 Inaudible or High-Noise Voice Notes
- **Scenario:** A user sends a voice note recorded from inside a moving auto-rickshaw with engine roar and horn honking.
- **Resolution:**
  1. Gemini 1.5 Flash attempts audio parsing but extracts `confidence_score = 0.42` and `start_time = null`.
  2. The system bypasses conversational guessing and dispatches a zero-token interactive fallback message:
     > *"Couldn't quite catch the kickoff time through the background noise! Please pick your preferred format and time below:"*
     > Accompanied by the PIL 7-Day Matrix image and Day-Part List menu.

### 3.3 Late Payment Gateway Webhook (The Golden Match Pass)
- **Scenario:** A user completes payment at minute 05:01 ($T+301\text{s}$). By that time, the 5-minute hold expired and another team locked the slot.
- **Resolution:**
  1. The webhook `/api/payments/webhook/gateway` arrives with a verified signature.
  2. The backend opens a transaction and checks the current slot state:
     - **Path A (Slot is still available):** The system locks the slot, sets status to `BOOKED`, and issues the Match Ticket Pass to the user as normal.
     - **Path B (Slot was booked by someone else):** The system flags `RESOLVED_AS_CREDIT`. PitchBox retains its ₹20 platform fee, and the system inserts a net ₹80 credit voucher (valid for **30 calendar days**) into `turf_credit_vouchers`, notifying the user via WhatsApp:
       > *"We received your ₹100 advance, but Pitch 1 was grabbed when the 5-minute hold expired. Your net advance (₹80) is completely safe in your 30-Day Match Pass! Tap below to apply it to any open slot:"*
       > `[🎟️ Rebook With Credit]`

---

## 4. Manual Human Escalation Paths & Runbooks

```
                                  [ ESCALATION HIERARCHY ]
                                             │
                       ┌─────────────────────┴─────────────────────┐
                       ▼                                           ▼
             [ Level 1: Caretaker ]                      [ Level 2: Ops Desk ]
             • On-ground physical check-in               • WhatsApp Live-Chat Takeover
             • 4-Stage overdue phone calls               • Rescheduling within policy window
             • Dual-pill settlement selection            • Match credit voucher re-issuance
                       │                                           │
                       └─────────────────────┬─────────────────────┘
                                             ▼
                                   [ Level 3: Turf Owner ]
                                   • Bank refund approvals
                                   • Monday 9 AM auto-offset audits
                                   • Caretaker shift discrepancy audits
```

### 4.1 Level 1 Escalation Runbook: Ground Caretaker
- **Trigger:** Late Arrival Overdue Ladder ($T+5\text{m}$ and $T+10\text{m}$).
- **Runbook:**
  1. Caretaker taps `[📞 Call Captain]` on the PWA SOS card.
  2. **If captain answers and is en route:** Caretaker taps `[Mark In-Transit]`. The slot remains protected until $T+15\text{m}$.
  3. **If captain is unreachable after 2 attempts:** Caretaker triggers `[Auto-Release & Flash Fill]`. The net advance is forfeited to the owner, and an automated WhatsApp broadcast alerts local squads of an open prime slot.

### 4.2 Level 2 Escalation Runbook: Operations Support Desk
- **Trigger:** Customer types *"talk to human"*, disputes a cancellation cutoff, or encounters a payment gateway failure.
- **Runbook:**
  1. Jev classifies intent as `AGENT_HANDOFF`.
  2. The system pauses the automated WhatsApp bot for that user session for **60 minutes**.
  3. The conversation thread appears in the operations dashboard (`support.pitchbox.in`).
  4. An operations agent takes over the chat directly, reviews the PostgreSQL booking audit log, and has the authority to:
     - Issue a manual 30-day Match Credit voucher.
     - Move the booking to an alternate court or date.
     - Resume the automated bot via `[Release to AI]`.

### 4.3 Level 3 Escalation Runbook: Venue Owner / Financial Audit
- **Trigger:** End-of-shift cash discrepancy $> \text{₹}200$ or weekly Auto-Offset Ledger audit review.
- **Runbook:**
  1. When Caretaker Ramesh taps `[Close Shift]`, the PWA flags an automated warning if physical cash does not match recorded cash walk-ins.
  2. An automated WhatsApp alert is dispatched to Venue Owner Vikram with an itemized breakdown.
  3. Vikram reviews the timestamped check-in logs and security camera footage.
  4. Vikram enters his 4-digit PIN on the Owner App to acknowledge the float adjustment and reset the ground cash ledger for the next shift.
