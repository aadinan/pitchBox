# PitchBox — Data Flow & Interface Contracts (APIs)

**Document Status:** Production-Ready Baseline  
**Version:** 1.2.0  
**Author:** Principal AI Systems Engineer & Cloud Solutions Architect  
**Scope:** OpenAPI 3.1 Schemas, WhatsApp Interactive UI Caps, Ledger & Voucher SQL Models, WebSocket Protocol  

---

## 1. Core API & Webhook Specifications (OpenAPI 3.1)

All endpoints adhere strictly to OpenAPI 3.1.0 specifications with typed request/response contracts and RFC 7807 error envelopes.

### 1.1 Meta WhatsApp Inbound Webhook (`/webhook/whatsapp`)
Handles inbound webhook event notifications dispatched by Meta WhatsApp Cloud API with a **$<20\text{ms}$ immediate HTTP 200 acknowledgment SLA**.

```yaml
openapi: 3.1.0
info:
  title: PitchBox Meta WhatsApp Cloud Webhook
  version: 1.2.0
paths:
  /webhook/whatsapp:
    get:
      summary: Meta Webhook Handshake Verification
      description: Endpoint invoked by Meta to verify server ownership during setup.
      parameters:
        - name: hub.mode
          in: query
          required: true
          schema:
            type: string
            enum: [subscribe]
        - name: hub.verify_token
          in: query
          required: true
          schema:
            type: string
        - name: hub.challenge
          in: query
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Returns the raw challenge string to complete handshake.
          content:
            text/plain:
              schema:
                type: string
        '403':
          description: Verification token mismatch.
    post:
      summary: Inbound Message & Event Ingestion
      description: Ingests inbound text messages, audio notes (<=20s, <=200KB), and interactive button/list selections.
      parameters:
        - name: X-Hub-Signature-256
          in: header
          required: true
          schema:
            type: string
            example: sha256=d3b07384d113edec49eaa6238ad5ff00
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [object, entry]
              properties:
                object:
                  type: string
                  enum: [whatsapp_business_account]
                entry:
                  type: array
                  items:
                    type: object
                    required: [id, changes]
                    properties:
                      id:
                        type: string
                      changes:
                        type: array
                        items:
                          type: object
                          required: [field, value]
                          properties:
                            field:
                              type: string
                              enum: [messages]
                            value:
                              type: object
                              required: [messaging_product, metadata, contacts, messages]
                              properties:
                                messaging_product:
                                  type: string
                                  enum: [whatsapp]
                                metadata:
                                  type: object
                                  properties:
                                    display_phone_number:
                                      type: string
                                    phone_number_id:
                                      type: string
                                contacts:
                                  type: array
                                  items:
                                    type: object
                                    properties:
                                      profile:
                                        type: object
                                        properties:
                                          name:
                                            type: string
                                      wa_id:
                                        type: string
                                messages:
                                  type: array
                                  items:
                                    type: object
                                    required: [id, from, timestamp, type]
                                    properties:
                                      id:
                                        type: string
                                        example: wamid.HBgLOTE5ODc2NTQzMjEwFQIAEhgWM0VCMDM0MEJFRjEyM0E0QjU2
                                      from:
                                        type: string
                                        example: "919876543210"
                                      timestamp:
                                        type: string
                                        example: "1710000000"
                                      type:
                                        type: string
                                        enum: [text, audio, interactive, button]
                                      text:
                                        type: object
                                        properties:
                                          body:
                                            type: string
                                      audio:
                                        type: object
                                        properties:
                                          id:
                                            type: string
                                          mime_type:
                                            type: string
                                            example: audio/ogg; codecs=opus
                                      interactive:
                                        type: object
                                        properties:
                                          type:
                                            type: string
                                            enum: [button_reply, list_reply]
                                          button_reply:
                                            type: object
                                            properties:
                                              id:
                                                type: string
                                              title:
                                                type: string
                                          list_reply:
                                            type: object
                                            properties:
                                              id:
                                                type: string
                                              title:
                                                type: string
                                              description:
                                                type: string
      responses:
        '200':
          description: Event successfully acknowledged (<20ms SLA).
```

---

### 1.2 WhatsApp Interactive UI Schema Constraints (Meta API Limits)

PitchBox strictly adheres to Meta Cloud API UI limits to prevent payload rejection errors:

#### A. Dual-Payment + Smart Pivot 3-Button Deck (Strict Meta Limit: 3 Buttons)
Adheres strictly to the 3-button limit, offering advance payment, full upfront clearance, and a smart pivot:
```json
{
  "messaging_product": "whatsapp",
  "recipient_type": "individual",
  "to": "+919876543210",
  "type": "interactive",
  "interactive": {
    "type": "button",
    "body": {
      "text": "⚽ Pitch A (7s Football) • Friday, Oct 10 • 8:00 PM – 9:00 PM\n• Ground Fee: ₹1,200\n• Advance Online: ₹100\n• Balance at Turf: ₹1,100"
    },
    "action": {
      "buttons": [
        {
          "type": "reply",
          "reply": {
            "id": "btn_pay_advance_slot89",
            "title": "💳 Pay ₹100 Advance"
          }
        },
        {
          "type": "reply",
          "reply": {
            "id": "btn_pay_full_fee_slot89",
            "title": "💰 Pay Full Fee"
          }
        },
        {
          "type": "reply",
          "reply": {
            "id": "btn_change_cancel_slot89",
            "title": "🔄 Change / Cancel"
          }
        }
      ]
    }
  }
}
```

*Note on Smart Pivot:* Tapping `[🔄 Change / Cancel]` triggers a follow-up 2-button prompt: `[Pick New Time]` or `[Cancel Hold]`. Natural language text adjustments (*"make it 10pm"*) are handled directly via NLP.

#### B. Day-Part Interactive List Messages (Meta Limit: 10 Rows)
Used for all multi-slot selections to eliminate token waste and scrolling confusion:
```json
{
  "messaging_product": "whatsapp",
  "recipient_type": "individual",
  "to": "+919876543210",
  "type": "interactive",
  "interactive": {
    "type": "list",
    "header": {
      "type": "text",
      "text": "Filter Kickoff Hours"
    },
    "body": {
      "text": "Select your preferred day-part to view open slots on Pitch A:"
    },
    "action": {
      "button": "View Day-Parts",
      "sections": [
        {
          "title": "📅 Day-Part Filtering",
          "rows": [
            {
              "id": "filter_morning",
              "title": "🌅 Morning Hours",
              "description": "06:00 AM – 12:00 PM (Standard ₹800/hr)"
            },
            {
              "id": "filter_afternoon",
              "title": "☀️ Afternoon Hours",
              "description": "12:00 PM – 06:00 PM (Standard ₹800/hr)"
            },
            {
              "id": "filter_prime",
              "title": "⚡ Prime Evening",
              "description": "06:00 PM – 03:00 AM (Prime ₹1,200/hr)"
            }
          ]
        }
      ]
    }
  }
}
```
*Filtered Slot Response:* Tapping a day-part renders a secondary dynamic list containing only the 4–8 vacant slots for that window, safely under the 10-item cap.

---

### 1.3 Dynamic Linear Advance Order (`/api/v1/payments/create-order`)

```yaml
  /api/v1/payments/create-order:
    post:
      summary: Create Dynamic UPI Linear Advance Order
      description: Scales advance dynamically based on hours (Advance = ₹100 * Hours).
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [slot_id, customer_phone, turf_id, duration_hours]
              properties:
                slot_id:
                  type: string
                  format: uuid
                customer_phone:
                  type: string
                  example: "+919876543210"
                turf_id:
                  type: string
                  format: uuid
                duration_hours:
                  type: integer
                  minimum: 1
                  default: 1
                  example: 2
                amount_paise:
                  type: integer
                  description: "Calculated as duration_hours * 10000 (e.g., 20000 paise for 2 hrs = ₹200)"
      responses:
        '201':
          description: Order created with 5-minute hold expiry and UPI intent payload.
          content:
            application/json:
              schema:
                type: object
                properties:
                  order_id:
                    type: string
                    example: "ORD_HLD849_171000"
                  slot_id:
                    type: string
                  amount_paise:
                    type: integer
                    example: 20000
                  upi_intent_string:
                    type: string
                    example: "upi://pay?pa=pitchbox.venue@icici&pn=PitchBox+Turf&am=200.00&tr=HLD849&cu=INR"
                  qr_code_image_url:
                    type: string
                    format: uri
                  hold_expires_at:
                    type: string
                    format: date-time
                    description: Strictly NOW() + 5 minutes
```

---

### 1.4 Offline Caretaker Settlement Reconciliation (`/api/v1/crm/settle-offline`)

```yaml
  /api/v1/crm/settle-offline:
    post:
      summary: Drain Offline Caretaker Settlement Queue
      description: Reconciles post-match balance collections buffered in IndexedDB when internet dropped. Caretakers cannot create new bookings offline.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [turf_id, settlements]
              properties:
                turf_id:
                  type: string
                  format: uuid
                settlements:
                  type: array
                  items:
                    type: object
                    required: [booking_id, payment_mode, settled_amount, local_timestamp, swipe_token]
                    properties:
                      booking_id:
                        type: string
                        format: uuid
                      payment_mode:
                        type: string
                        enum: [UPI_SOUNDBOX, CASH, SPLIT]
                      settled_amount:
                        type: number
                        example: 1100.00
                      cash_component:
                        type: number
                        default: 0.00
                      upi_component:
                        type: number
                        default: 0.00
                      local_timestamp:
                        type: string
                        format: date-time
                      swipe_token:
                        type: string
                        description: Signed tamper-proof token emitted by the Swipe-to-Confirm slider
      responses:
        '200':
          description: Offline queue drained and reconciled successfully.
```

---

## 2. Financial, Voucher & Auto-Offset Models (PostgreSQL 16)

### 2.1 Pre-KYC Escrow Ledger (`turf_escrow_ledger`)
Manages multi-phase payout splitting. Phase A operates an internal ledger; Phase B executes automated transfers via Razorpay Direct Route:

```sql
CREATE TABLE turf_escrow_ledger (
    ledger_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    turf_id UUID REFERENCES turfs(id) ON DELETE RESTRICT,
    booking_id UUID REFERENCES bookings(id) ON DELETE RESTRICT,
    total_collected NUMERIC(10, 2) NOT NULL,    -- e.g., 100.00 or 200.00
    platform_fee NUMERIC(10, 2) NOT NULL,       -- ₹20.00 per hour booked (absorbs ~₹2.36 MDR)
    turf_owner_share NUMERIC(10, 2) NOT NULL,   -- Guaranteed ₹80.00 per hour booked net
    settlement_status VARCHAR(20) DEFAULT 'PENDING_KYC' 
        CHECK(settlement_status IN ('PENDING_KYC', 'DISBURSED', 'RETAINED_FORFEIT')),
    disbursement_ref VARCHAR(100),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    settled_at TIMESTAMPTZ
);
CREATE INDEX idx_escrow_turf_status ON turf_escrow_ledger(turf_id, settlement_status);
```

#### Razorpay Route Payout Math:
- Total Customer Advance: $\text{Advance} = ₹100 \times \text{Duration (Hours)}$
- PitchBox Platform Fee: $\text{Fee} = ₹20 \times \text{Hours}$ (absorbs gateway MDR ~₹2.36)
- Linked Turf Owner Account Receives: $\text{Owner Net} = ₹80 \times \text{Hours}$

---

### 2.2 Owner Auto-Offset Liability Ledger (`owner_auto_offset_ledger`)
Tracks platform fees accrued when a player selects `[💰 Pay Full Fee]` directly to the venue owner's merchant QR:

```sql
CREATE TABLE owner_auto_offset_ledger (
    offset_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    turf_id UUID REFERENCES turfs(id) ON DELETE RESTRICT,
    booking_id UUID REFERENCES bookings(id) ON DELETE RESTRICT,
    platform_fee_due NUMERIC(10, 2) NOT NULL DEFAULT 20.00,
    offset_status VARCHAR(20) DEFAULT 'OUTSTANDING'
        CHECK(offset_status IN ('OUTSTANDING', 'RECOVERED')),
    recovered_from_booking_id UUID REFERENCES bookings(id),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    recovered_at TIMESTAMPTZ
);
CREATE INDEX idx_auto_offset_turf_status ON owner_auto_offset_ledger(turf_id, offset_status);
```

**Offset Ledger Execution Logic:**
1. Direct full payment adds ₹20 to `dues_balance`.
2. On subsequent online advance bookings where the owner is owed ₹80, the engine automatically deducts ₹20 to settle the oldest `OUTSTANDING` offset record, disbursing ₹60 net to the owner.
3. Every Monday at 9:00 AM IST, an itemized reconciliation report is pushed to the owner's WhatsApp.

---

### 2.3 Single-Venue Store Credit Vouchers (`turf_credit_vouchers`)
Stores 30-day Match Passes issued from Tier 1 cancellations and Golden Match Pass late-webhook conflict resolutions:

```sql
CREATE TABLE turf_credit_vouchers (
    voucher_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    turf_id UUID REFERENCES turfs(id) ON DELETE CASCADE,
    customer_phone VARCHAR(20) NOT NULL,
    amount NUMERIC(10, 2) NOT NULL DEFAULT 80.00, -- Net advance (PitchBox retains ₹20 fee)
    status VARCHAR(20) DEFAULT 'ACTIVE' 
        CHECK(status IN ('ACTIVE', 'REDEEMED', 'EXPIRED')),
    expires_at TIMESTAMPTZ NOT NULL DEFAULT (NOW() + INTERVAL '30 days'),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    redeemed_at TIMESTAMPTZ,
    redeemed_booking_id UUID REFERENCES bookings(id)
);
CREATE INDEX idx_vouchers_phone_turf ON turf_credit_vouchers(customer_phone, turf_id, status);
```

#### Autonomous WhatsApp Redemption Protocol:
1. **Detection:** When a user with `customer_phone` queries a slot at `turf_id`, the system queries `turf_credit_vouchers` where `status = 'ACTIVE'` and `expires_at > NOW()`.
2. **Bypass QR:** If active voucher exists, system skips UPI QR generation.
3. **Interactive Prompt:**
   > *"You have an active ₹80 Match Pass for this turf! 🎟️"*  
   > Buttons: `[🎟️ Redeem Pass & Lock]` | `[Save for Later]`
4. **Atomic Redemption:** Tapping `[Redeem]` executes an atomic PostgreSQL transaction:
   ```sql
   UPDATE turf_credit_vouchers 
   SET status = 'REDEEMED', redeemed_at = NOW(), redeemed_booking_id = :booking_id 
   WHERE voucher_id = :voucher_id AND status = 'ACTIVE';
   ```
   Locks the slot to `BOOKED` immediately without payment gateway invocation.
