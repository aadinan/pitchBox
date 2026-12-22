# BoxMyPitch — Design System & UI Contract (`/DESIGN.md`)

> **Single Source of Truth** for all UI, branding, WhatsApp copy, and PIL image generation tasks.
> **Deep References:** [tokens.md (JSON schema, referenced as `tokens.json`)](Doc/design/tokens.md) · [states-playbook.md](Doc/design/states-playbook.md) · [surfaces.md](Doc/design/surfaces.md) · [brand-book.md](Doc/design/brand-book.md) · [a11y-and-qa-checklist.md](Doc/design/a11y-and-qa-checklist.md)

---

## 1. Brand Book, Tokens & Accessibility

### Official Color Palette (Pomelli Brand Book)
| Color Name | Hex | RGB | Primary Role |
| :--- | :--- | :--- | :--- |
| **Brunswick Green** | `#004D40` | `0, 77, 64` | Primary dark brand green, header banners, primary hover (`#004D40`), soft text |
| **Forest Green** | `#15803D` | `21, 128, 61` | Primary CTA buttons (`action.primary`), active tabs, `mypitch` wordmark |
| **Frost Blue** | `#DCFCE7` | `220, 252, 231` | Soft mint highlights (`action.primarySoftBg`), `OPEN` badge fill, active chips |
| **Chalk White** | `#F8F7F4` | `248, 247, 244` | Light SaaS page canvas (`surface.canvas`), light text on dark (`text.onDark`) |
| **Obsidian Black** | `#111827` | `17, 24, 39` | Primary headings & body (`text.primary`), dark stadium PIL base, `box` wordmark |

* **Surfaces:**
  * Light: Canvas `#F8F7F4` (`surface.canvas`), Card `#FFFFFF` (`surface.card`), Muted `#F3F4F6` (`surface.cardMuted`), Border `#E5E7EB` (`surface.border`).
  * Dark (PIL): Stadium `#0B221B` (`surface.darkStadium`), Card `#112D24` (`surface.darkCard`), Border `#1E4639` (`surface.borderDark`).
* **Text & Actions:**
  * Text: Primary `#111827`, Secondary `#4B5563`, Muted `#6B7280`, On Dark `#F8F7F4`, On Brand `#FFFFFF`.
  * Actions: Primary `#15803D`, Hover `#004D40`, Soft Bg `#DCFCE7`, Soft Text `#004D40`, Danger `#DC2626` (Soft Bg `#FEE2E2`).
* **Status Pills (`bg` / `text` / `dot`):**
  * `OPEN`: `#DCFCE7` / `#15803D` / `#22C55E`
  * `HELD`: `#FEF3C7` / `#B45309` / `#F59E0B`
  * `BOOKED`: `#FEE2E2` / `#B91C1C` / `#EF4444`
  * `OFFLINE`: `#FEF3C7` / `#92400E` / `#D97706`
* **Spacing & Radii:**
  * Spacing: `xs: 4px`, `sm: 8px`, `md: 16px`, `lg: 24px`, `xl: 32px`, `2xl: 48px`.
  * Radii: `sm: 6px`, `md: 10px`, `lg: 14px`, `xl: 18px`, `pill: 9999px`.

### Typography (`Inter`)
* **Sans Stack:** `Inter, system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif` (bundled `.ttf` for Flutter & Pillow PIL).
* **Mono Stack:** `'JetBrains Mono', ui-monospace, SFMono-Regular, monospace`.
* **Type Scale:** `xs: 12px`, `sm: 14px`, `base: 16px`, `lg: 18px`, `xl: 20px`, `2xl: 24px`, `3xl: 30px`.
* **Weights:**
  * `400` Regular — body copy, table cells, helper text
  * `500` Medium — labels, navigation items, status pills
  * `600` SemiBold — card titles, buttons, section headers
  * `700` Bold — page titles, KPI figures, Match Pass headings
* **Numeric Alignment:** Always apply `tabular-nums` (`font-variant-numeric: tabular-nums`) to currency (`₹`), countdown timers (`04:59`), slot times (`10:00 PM`), and report columns.

### Logo Rules (`Doc/design/assets/`)
* **App Icon (`boxmypitch-icon.png`):** `1024×1024` dark blueprint with Frost Blue (`#DCFCE7`) lowercase `b` and emerald center dot. Keep full-bleed for Android adaptive masks.
  * *Use for:* Caretaker launcher (`mipmap-*`), favicons, PWA manifest icons, WhatsApp Business profile, and any placement `< 152px` wide.
* **Horizontal Wordmark (`boxmypitch-wordmark.png`):** `box` (`#111827`, football `o`) + `mypitch` (`#15803D`) + green underline arc.
  * *Full lockup* (with *"MULTI-SPORTS BOOKING PLATFORM"* subtitle): Hero banners, legal docs (Kerala e-Stamp DOCX), pitch decks, large headers.
  * *Compact lockup* (wordmark only, no subtitle): CRM sidebar headers, mobile top bars, PIL Match Pass headers.
* **Size & Clear Space:** Minimum wordmark width **`152px`** (`minWidthPx: 152`; switch to app icon below `152px`). Clear space: **`140px`** (`clearSpacePx: 140`) on marketing layouts, or **`>= 0.5×` logo height** in compact headers. Never crowd with text, borders, or badges.

### Brand Voice & Accessibility
* **Values & Aesthetic:** Automation, Transparency, Reliability, Efficiency · Modernist Functionalism, Structured Geometry, Athletic-Tech Polish, Streamlined Symmetry, Monolithic Restraint.
* **Tone of Voice:** Professional, Direct, Clear, Solution-oriented crisp Indian English (`₹`, `IST`, `UPI`, `Soundbox`, `Turf`, `Pitch`); zero filler or slang.
* **a11y Gates:**
  * WCAG AA contrast: `>= 4.5:1` body text, `>= 3:1` large headings and interactive icons.
  * Never rely on color alone for slot status—always pair colored dots with explicit `OPEN`, `HELD`, or `BOOKED` labels.
  * Minimum **`44×44 px`** mobile touch targets on slot chips, date pills, and action buttons.
  * Visible form labels and inline error messages tied directly to each field.

---

## 2. Surface Map

### Web CRM & Owner HQ (`frontend/` → `app.boxmypitch.in`)
* **Theme:** Light SaaS (`#F8F7F4` canvas, `#FFFFFF` cards, `#E5E7EB` borders, `#111827` text, `#15803D` / `#004D40` actions).
* **Login (`LoginView.tsx`):** Production-only (no demo buttons or internal security badges); displays `boxmypitch-wordmark.png` and footer `© 2026 BoxMyPitch • Secure Venue Operations`.
* **`+ New Booking` Drawer (`NewBookingPanel.tsx`):** Viewport-bounded (`xl:h-[calc(100vh-64px)] overflow-y-auto`), compact above-the-fold `Create Booking`, interactive Pitch selector auto-updating hourly tariff.
* **Settings:** 12h AM/PM time pickers + `"24 Hours Open"` toggle in Ground Settings; never expose Meta WhatsApp API credentials in System Settings.
* **Owner HQ (`OwnerDashboardView.tsx`):** Super-Admin gated; date presets (`Today`, `Last 7 Days`, `This Month`, `Last 30 Days`, `Custom`); KPI split (**WhatsApp Bot** vs **Consumer Web Portal** vs **Walk-In / POS / CRM**), GMV (`₹`), Cashfree advances, `₹20/hr + GST` fee; sortable table with WhatsApp Adoption %, CSV export, and Venue Drill-Down Drawer.

### Consumer Portal & Marketing (`marketing/` → `boxmypitch.in`)
* **Public & Legal:** Landing page, `/terms`, `/privacy`, and `/refund-policy` (3-tier cancellation/reschedule policy).
* **1. Discovery (`/turfs`):** City/area search, Sport chips (`5v5`, `7v7`, `Box Cricket`), Date (`Today`, `Tomorrow`), Time Window (`Morning`, `Evening Floodlight`, `Late Night`), `View Slots` CTA.
* **2. Slot Matrix (`/turfs/:slug`):** 7-day horizontal date strip, Pitch switcher tabs, IST hourly grid (`Available`, `Locked 5m`, `Booked`, `Peak`), **15-second** auto-polling.
* **3. Checkout Drawer:** Browse without login; Player Name + 10-digit mobile before lock; toggle **Advance Token (`₹{advance_per_hour}/hr`)** vs **100% Full Online**; Coupon/Store Credit; live **5:00** timer synced to `expires_at`; Cashfree-only; `DELETE /api/v1/slots/lock/{lock_id}` on Back/Cancel.
* **4. Confirmation Pass (`/bookings/:id`):** Ticket-style Match Pass with QR, `#PB-...` ID, paid vs due breakdown, Google Maps Directions, Share to WhatsApp.

### Flutter Caretaker App (`caretaker_app/`)
* **Branding & Auth:** `boxmypitch-icon.png` launcher, `boxmypitch-wordmark.png` login, `Inter` + `tokens.md` colors; `"Trust this device (Stay signed in)"` checked by default (90-day JWT) + BoxMyPitch HQ WhatsApp link.
* **Home & Settlement:** Compact `Online / Offline` pill directly left of Refresh in AppBar (no full-width banner); 3-option date switcher (`Today` / `Tomorrow` / `Select Date`); 4 payment modes (`Cash`, `Soundbox UPI`, `Split Cash + UPI`, `Pay Later`); distinct `"Change Date / Time"`, `"Release Slot (Cancel)"`, `"Mark No-Show"` flows.

### WhatsApp Bot & PIL Cards (`backend/app/services/`)
* **WhatsApp (`whatsapp_deck.py`):** Single `{turf_name}` welcome (`👋 Welcome to 🏟️ {turf_name}!`), dynamic `₹{advance_per_hour}/hr`, no duplicate voice-note tips, Cashfree payment links **only** (never `upi://pay`), `/terms`, `/privacy`, `/refund-policy` footer.
* **PIL Schedule Card (`pil_grid.py` → `render_day_timeline_card`):** Dark stadium-green (`#0B221B` / `#112D24`), meta pills (`Date`, `Base ₹/hr`, `Advance ₹/hr`), 2-column grid (`Morning` + `Afternoon` left, `Floodlight` right), `OPEN`/`HELD`/`BOOKED` pills.
* **PIL Match Pass (`generate_match_pass_image`):** White ticket card on dark slate frame, `boxmypitch-wordmark.png` header, green hero banner, 2×2 Match Particulars, 3-box Payment Breakdown, perforated notch divider, high-contrast QR, 3-step Digital Check-In Protocol.
* **IST & Cache-Busting (Critical):** Always convert `start_time` / `end_time` to `ZoneInfo("Asia/Kolkata")` before rendering; mark **all** covered hours for multi-hour bookings; print IST (never UTC); `schedule.py` must return `Cache-Control: no-store, no-cache, must-revalidate, max-age=0`; append `&ts={unix_timestamp}` to WhatsApp schedule image URLs.

---

## 3. 10 Mandatory UI States Contract

Every core screen must handle all 10 states. **BANNED:** `"Something went wrong"`, `"Oops"`, raw stack traces, and unexplained blank screens. Every state must answer: **(1) What happened? (2) Am I safe? (3) What can I do next?** (Full copy: [Doc/design/states-playbook.md](Doc/design/states-playbook.md))

- [ ] **1. EMPTY:** Chalk White card + line icon + short value explanation + 1 Forest Green primary CTA (never a blank table).
- [ ] **2. LOADING:** Layout-matching shimmer/skeleton cards & rows preserving exact heights (no full-screen blocking spinners).
- [ ] **3. ERROR:** Inline bordered alert stating exact reason + money/booking safety guarantee + `Retry` + alternative action.
- [ ] **4. OFFLINE:** Last cached schedule/bookings + compact `Offline` top-bar pill + queued mutations badge (`2 Pending Sync`) + auto-retry.
- [ ] **5. SLOW NETWORK:** Stepped progress (`Saving → Syncing → Confirming`); after `10s`, show timeout notice with `Retry` / `Keep Waiting`.
- [ ] **6. NO RESULTS:** Echo active search/filter criteria + suggest alternatives + 1-tap `Clear Filters` / `Reset` CTA.
- [ ] **7. PERMISSION DENIED:** Explain *why* permission is needed, what breaks without it, and provide a manual fallback (e.g., `Enter Pass ID Manually` / `Open Settings`).
- [ ] **8. SESSION EXPIRED:** Logout **only** on explicit HTTP `401` (never offline/timeout/DNS); preserve unsaved draft locally + `Sign In & Restore`.
- [ ] **9. VALIDATION:** Inline feedback directly **under each field** as user types + fix hint + green check (never dump errors in a top banner).
- [ ] **10. SUCCESS:** Frost Blue (`#DCFCE7`) / Forest Green (`#15803D`) card showing what happened, `#PB-...` ID, exact `₹` paid vs due at turf, IST time, and primary next CTA.

---

## 4. Business Rules & Pre-Deploy QA Snapshot

* **Universal Platform Fee:** `₹20/hr + GST` calculated identically across WhatsApp, Consumer Portal, Walk-In, POS, CRM, and Owner HQ reports.
* **Cashfree-Only Checkout:** All online checkouts use Cashfree payment links/SDK; direct `upi://pay` deep-links are banned.
* **Dynamic `advance_per_hour`:** Tenant-configurable (default `₹100/hr`); updates must propagate across WhatsApp copy, Cashfree amount, Consumer Portal checkout, Schedule PNG, and Match Pass PNG.
* **3-Tier Cancellation & Reschedule Policy (`/refund-policy`):**
  * **`> 24 hours`:** 100% Store Credit Voucher (90-day validity).
  * **`12–24 hours`:** Up to 2 reschedules permitted (no refund).
  * **`< 12 hours`:** Forfeited (no refund or reschedule).
* **Pre-Deploy Build Gates:**
  * Backend: `pytest` (`test_pil_grid.py`, `test_cancellation.py`, `hq.py`, `public_portal.py`)
  * Web CRM: `cd frontend && npm run build` (0 TypeScript/Vite errors)
  * Consumer Portal & Marketing: `cd marketing && npm run build` (0 errors)
  * Caretaker App: `cd caretaker_app && flutter analyze && flutter test` (0 issues)
