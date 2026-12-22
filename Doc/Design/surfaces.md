# BoxMyPitch — Surface-Specific Design & Functional Rules

All surfaces share the tokens in `tokens.json`, `Inter` typography, `Asia/Kolkata` (IST) timestamps, dynamic per-tenant `advance_per_hour` (default `₹100/hr`), and the universal `₹20 + GST` per booked hour platform fee.

---

## 1. Web CRM & Owner HQ (`frontend/` → `app.boxmypitch.in`)

* **Theme:** Clean light SaaS theme (`#F8F7F4` canvas, `#FFFFFF` cards, `#E5E7EB` borders, `#111827` text, `#15803D` / `#004D40` primary actions).
* **Login (`LoginView.tsx`):** Production-only (no demo profile buttons, no internal security badges). Displays `boxmypitch-wordmark.png` and footer `© 2026 BoxMyPitch • Secure Venue Operations`.
* **`+ New Booking` Drawer (`NewBookingPanel.tsx`):** Viewport-bounded scroll (`xl:h-[calc(100vh-64px)] overflow-y-auto`), compact spacing so `Create Booking` fits above the fold, interactive Pitch selector that auto-updates hourly tariff.
* **Settings:** 12-hour AM/PM time pickers + `"24 Hours Open"` toggle in Ground Settings; no Meta WhatsApp API credentials exposed in System Settings.
* **Owner HQ Super-Admin (`OwnerDashboardView.tsx`):**
  * Strictly gated to Super-Admin role.
  * Date-range presets (`Today`, `Last 7 Days`, `This Month`, `Last 30 Days`, `Custom`).
  * Global KPI bar showing Active Venues, Total Bookings/Hours split by **WhatsApp Bot** vs. **Consumer Web Portal** vs. **Walk-In / POS / CRM**, GMV (`₹`), Cashfree Advances (`₹`), and total Platform Fee (`₹20/hr + GST`).
  * Searchable, sortable per-venue table with WhatsApp Adoption % bar, CSV export, and slide-over Venue Drill-Down Drawer (suspend/activate, adjust `advance_per_hour`, monthly billing CSV).

---

## 2. Marketing Site & Consumer Web Portal (`marketing/` → `boxmypitch.in`)

* **Public Pages:** Landing page, Terms (`/terms`), Privacy (`/privacy`), and 3-tier Refund & Reschedule Policy (`/refund-policy`):
  * `> 24 hours`: 100% Store Credit Voucher (90-day validity).
  * `12–24 hours`: Up to 2 reschedules permitted (no refund).
  * `< 12 hours`: Forfeited (no refund or reschedule).
* **Consumer Web Portal (4-Screen Flow):**
  1. **Discovery (`/turfs`):** City/area search, Sport chips (`5v5`, `7v7`, `Box Cricket`), Date (`Today`, `Tomorrow`), Time Window (`Morning`, `Evening Floodlight`, `Late Night`), venue cards with starting `₹/hr` and `View Slots` CTA.
  2. **Slot Matrix (`/turfs/:slug`):** 7-day horizontal date strip, Pitch switcher tabs, IST hourly grid (`Available`, `Locked 5m`, `Booked`, `Peak` surge badge), auto-polling every **15 seconds**.
  3. **Checkout Drawer:** Browse without login; collect Player Name + 10-digit mobile right before locking. Payment toggle (**Advance Token `₹{advance_per_hour}/hr`** vs. **100% Full Online**), Coupon / Store Credit input, live **5:00 countdown timer** synced to `expires_at`, Cashfree checkout only. Releases lock via `DELETE /api/v1/slots/lock/{lock_id}` on Back/Cancel.
  4. **Confirmation Pass (`/bookings/:id`):** Ticket-style Match Pass with QR code, `#PB-...` ID, paid vs. balance due breakdown, **Google Maps Directions**, and **Share to WhatsApp** button.

---

## 3. Flutter Caretaker App (`caretaker_app/`)

* **Branding:** `boxmypitch-icon.png` launcher icon, `boxmypitch-wordmark.png` on login, `Inter` font, `tokens.json` colors.
* **Auth:** `"Trust this device (Stay signed in)"` checked by default (90-day JWT); clickable **BoxMyPitch HQ** WhatsApp support link.
* **Home Screen:** Compact `Online / Offline` status pill directly left of Refresh in the AppBar (no full-width banner); 3-option date switcher (`Today` / `Tomorrow` / `Select Date`).
* **Walk-In & Settlement:** 4 payment modes (`Cash`, `Soundbox UPI`, `Split Cash + UPI`, `Pay Later`); distinct `"Change Date / Time"`, `"Release Slot (Cancel)"`, and `"Mark No-Show"` flows.

---

## 4. WhatsApp Bot & PIL Graphics (`backend/app/services/`)

* **WhatsApp Copy:**
  * Single venue name in welcome message (`👋 Welcome to 🏟️ {turf_name}!`), dynamic `₹{advance_per_hour}/hr`, no duplicate voice-note tips.
  * Cashfree payment links **only** (never direct `upi://pay` deep-links).
  * Clean legal footer linking `/terms`, `/privacy`, and `/refund-policy`.
* **PIL Schedule Card (`render_day_timeline_card`):** Dark stadium-green theme (`#0B221B` / `#112D24`), meta pills (`Date`, `Base ₹/hr`, `Advance ₹/hr`), 2-column grid (`Morning` + `Afternoon` left, `Floodlight` right), color-coded `OPEN` / `HELD` / `BOOKED` pills.
* **PIL Match Pass (`generate_match_pass_image`):** Ticket-style white card on dark slate frame, `boxmypitch-wordmark.png` top header, green hero banner, 2×2 Match Particulars, 3-box Payment Breakdown, perforated notch divider, high-contrast QR code, and 3-step Digital Check-In Protocol.
* **Timezone & Caching Rule (Critical):** Always convert `start_time` / `end_time` to `ZoneInfo("Asia/Kolkata")` before rendering, mark **all** covered hours for multi-hour bookings, return `Cache-Control: no-store, no-cache, must-revalidate, max-age=0`, and append `&ts={unix_timestamp}` to WhatsApp schedule image URLs.