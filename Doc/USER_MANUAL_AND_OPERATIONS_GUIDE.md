# PitchBox — System User Manual & Operations Guide

**Document Status:** Production Guide  
**Version:** 2.0.0  
**Audience:** Players (Team Captains), Ground Caretakers, Venue Managers, Turf Owners, PitchBox HQ Admins  

---

## 1. Quick Role Overview

| Role | Primary Interface | Core Responsibilities |
| :--- | :--- | :--- |
| **Player / Captain** | WhatsApp AI Concierge & Public Web Portal | Check live availability, lock slots with ₹100/hr advance, receive Match Pass, settle balance at venue. |
| **Ground Caretaker** | Mobile Web PWA (`Caretaker Desk`) | Walk-in bookings (live ping required), match check-in, 4-stage overdue SOS calls, counter balance settlement, shift close & cash handover. |
| **Venue Manager** | Command Center (`Manager Console`) | Multi-ground calendar, bulk slot blocking, coupon/voucher management, 1-tap Flash Fill broadcasts, offline payment approval. |
| **Turf Owner** | Command Center (`Owner HQ`) | Financial dashboard, expense tracking, partner profit splits, date-range reports & CSV export, ground & staff management, WhatsApp hub. |
| **Platform Admin** | `PitchBox HQ` (`SUPER_ADMIN`) | Multi-tenant venue onboarding, WABA routing, Cashfree Easy Split setup, live Booking Event Trace & Conversion Funnel monitoring. |

---

## 2. How Players Book a Slot (Customer Guide)

Players can book through **two zero-app channels**:

### Option A: WhatsApp AI Concierge
1. **Send a Message or Voice Note (≤ 20s):**
   - Text example: *"Tomorrow 8 PM 7s football for 2 hours"* or *"Show slots for Friday"*.
   - Voice note example (Hindi, Hinglish, Tamil, Malayalam, or English): *"Bhai kal raat 9 baje box cricket khali hai kya?"*
2. **Browse Live Availability:**
   - PitchBox replies with an **800×600 7-Day Visual Schedule Grid** (🟢 Open, 🟡 Held, 🔴 Booked, ⚫ Closed) and a **Day-Part Interactive List** (🌅 Morning 6 AM–12 PM, ☀️ Afternoon 12 PM–6 PM, ⚡ Prime 6 PM–3 AM).
3. **Select Slot & Lock 10-Minute Hold:**
   - Selecting a slot places an atomic **10-minute (600s) hold** (`HELD`) and presents the **3-Button Dual-Payment Deck**:
     - `[💳 Pay ₹100/hr Advance]` — Opens a Cashfree UPI Payment Link / dynamic QR.
     - `[💰 Pay Full Fee]` — Settles the entire match fee upfront.
     - `[🔄 Change / Cancel]` — Pivot to another time or release the hold.
4. **Receive Match Pass:**
   - Immediately upon payment confirmation, WhatsApp delivers a **Branded Match Pass PNG** containing the Booking ID (e.g., `#AZD92`), ground name, match time, advance paid, and remaining balance due at the counter.
5. **Redeeming Store Credit Vouchers:**
   - If you cancelled a previous match $>24\text{h}$ in advance, your **30-day Match Credit Voucher** is automatically detected on your phone number and offered as a 1-tap `[🎟️ Redeem Pass & Lock]` button.

### Option B: Public Web Booking Portal
1. Open the venue's public booking URL (accessible from the **Public Portal** view or shared venue link).
2. Choose your **Ground / Pitch**, **Date**, and **Duration** (1h, 2h, 3h+).
3. Select an available slot from the live grid, enter Captain Name & Mobile Number, and complete the ₹100/hr advance payment via Cashfree checkout.

---

## 3. Ground Caretaker Guide (`Caretaker Desk` PWA)

> **Important Guardrail:** Caretakers **cannot** create new bookings or holds while offline. A live network ping (`POST /api/v1/live-ping`) is mandatory before locking any slot.

### 3.1 Logging In
1. Open the PitchBox PWA URL on your mobile browser and tap **"Add to Home Screen"** for app-like access.
2. Enter your **10-digit Mobile Number** and **Password** (JWT session lasts 8 hours per shift).
3. You will only see grounds assigned to your account (`assigned_grounds`).

### 3.2 Handling Walk-In Squads
1. Tap **New Booking** (or an available slot on the calendar).
2. Select the **Ground**, **Start Time**, and **Duration**.
3. Enter the Captain's Name & Phone Number.
4. Tap **Confirm & Collect** using the **Dual-Pill Live Switch Drawer**:
   - `[🔊 UPI / Soundbox]` — Wait for your counter Soundbox audio confirmation, then confirm.
   - `[💵 Cash]` — Collect cash and record immediately in the digital register.

### 3.3 Match Check-In & 4-Stage Overdue Protocol
| Stage | Timing | Action Required |
| :--- | :--- | :--- |
| **1. On-Time Check-In** | $T_0$ (Kick-off) | Tap **`[⚽ On Ground]`** when the squad arrives. Slot turns **Blue (`IN_PLAY`)**. |
| **2. First SOS Alert** | $T+5\text{ mins}$ | If not checked in, an SOS card appears with **`[📞 Call Captain]`**. Call and tap `[Mark In-Transit]` if they are on the way. |
| **3. Second Call Attempt** | $T+10\text{ mins}$ | If still absent, make the second call attempt via the SOS card. |
| **4. No-Show Auto-Release** | $T+10\text{m}+$ (unanswered) | Tap **`[Release No-Show]`** — ₹100/hr advance is forfeited to the owner and the slot is freed for walk-ins / Flash Fill. |

### 3.4 End-of-Match Balance Settlement & Shift Close
1. When the match ends, locate the `IN_PLAY` booking and tap **Settle Balance**.
2. Collect the remaining balance (`Total Fee - Advance Paid`) via **Soundbox UPI** or **Cash** and confirm. The slot transitions to **`COMPLETED`**.
3. At the end of your shift, go to **Cash Handover**, enter the physical cash count, and tap **Submit Handover / Close Shift**. Any variance against system cash records is automatically flagged for the Owner.

---

## 4. Venue Manager Guide (`Manager Console` & Operations)

Managers have access to daily operations, slot control, and reconciliation (scoped to their venue `turf_id`):
- **Multi-Ground Calendar:** View all pitches side-by-side, including **cross-midnight slots** (e.g., 11:00 PM – 3:00 AM) and **multi-hour bookings** split cleanly into 1-hour blocks.
- **Booking List:** Search bookings by ID, phone, date, or status; process tiered cancellations:
  - **$>24\text{h}$ before kickoff:** Releases slot + issues 30-day net credit voucher (₹80/hr).
  - **$12\text{–}24\text{h}$ before kickoff:** Releases slot + issues 50% net credit (₹40/hr).
  - **$<12\text{h}$ before kickoff:** Forfeits advance + enables 1-tap **Flash Fill**.
- **Bulk Slot Blocker:** Block specific dates/hours across one or multiple grounds for tournaments, rain, or turf maintenance.
- **Coupons & Vouchers:** Issue promotional or compensation vouchers and track redemptions.
- **Flash Fill Broadcast:** Send an instant discounted WhatsApp broadcast to recent captains when a prime-time slot becomes vacant last-minute.
- **Offline Payments & Daily Register:** Review and approve/reject offline counter payments logged by caretakers.

---

## 5. Turf Owner Guide (`Owner HQ` & Settings)

Owners have full financial, staff, and configuration authority for their venue:
- **Financial Dashboard:** Real-time breakdown of Gross Revenue, Online Advances (Cashfree), On-Site UPI/Cash Collections, Platform Fees (₹20/hr), and Net Owner Payouts.
- **Expenses & Partner Profit Sharing:**
  - Log recurring or one-time facility expenses (floodlight electricity, turf cleaning, staff salaries).
  - Configure partner equity splits in **Partner Settings** and view net distributable profit per partner in **Partner Profit**.
- **Reports & CSV Export:** Generate custom date-range financial and occupancy reports and export to CSV for accounting.
- **Ground Settings:** Add/edit grounds (5s, 7s, 11s, Box Cricket), configure **Standard vs Prime hours**, hourly rates, and operating windows.
- **Users & Staff:** Create `MANAGER` and `CARETAKER` accounts, reset passwords, and assign specific grounds to caretakers.
- **WhatsApp Hub & System Settings:** Monitor WhatsApp bot status, preview Jev triage responses, and update venue rules/UPI VPA.

---

## 6. PitchBox HQ (`SUPER_ADMIN`) Guide

The `PitchBox HQ` console manages the multi-tenant SaaS platform:
- **Tenants Tab:** Onboard new turf venues, assign dedicated Meta WhatsApp `phone_number_id`s, configure Cashfree `easy_split_vendor_id`s, and activate/suspend venues.
- **Revenue Summary:** Track cross-tenant GMV and PitchBox platform fee earnings (₹20/hr).
- **Trace & Funnel Tab:**
  - **Conversion Funnel:** Monitor drop-offs across `Inbound Message` → `Slot Held` → `Payment Link Created` → `Booking Confirmed` → `Checked-In` → `Completed`.
  - **Booking Event Trace:** Search any `booking_ref` (e.g., `AZD92`) to inspect its exact chronological `booking_events` audit trail.
  - **Live Error Feed:** Inspect sanitized system/webhook errors in real time without SSH access.
