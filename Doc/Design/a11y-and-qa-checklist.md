# BoxMyPitch — Accessibility & Pre-Deploy QA Checklist

Run this checklist before shipping any UI, WhatsApp bot, or PIL update to `boxmypitch-stage1-vm`.

---

## 1. Visual & Brand Consistency
- [ ] Primary font is **`Inter`** across Web CRM, Marketing/Consumer Portal, Flutter App, and PIL cards.
- [ ] Brand colors strictly match `Doc/design/tokens.json` (`#004D40`, `#15803D`, `#DCFCE7`, `#F8F7F4`, `#111827`).
- [ ] Wordmark width is at least **`152 px`** with clean padding and no corner watermarks.
- [ ] All currency figures (`₹`), slot times, and countdown timers use `tabular-nums`.

## 2. Accessibility (a11y)
- [ ] Text contrast meets **WCAG AA** (`>= 4.5:1` for body text, `>= 3:1` for large headings and interactive icons).
- [ ] Never rely on color alone for slot status—always pair green/amber/red dots with explicit text (`OPEN`, `HELD`, `BOOKED`).
- [ ] Mobile touch targets (slot chips, date pills, buttons in Flutter & Consumer Portal) are at least **`44×44 px`**.
- [ ] All form inputs have visible labels and inline error messages tied to the field (no color-only red borders).

## 3. 10-State UI Audit
- [ ] Zero occurrences of `"Something went wrong"`, `"Oops"`, or unexplained blank screens.
- [ ] Initial loads use layout-matching skeletons (no full-screen blocking spinners).
- [ ] Offline mode on Caretaker App preserves cached slots and queues walk-ins without logging the user out.
- [ ] Session expiry (`401`) preserves unsaved drafts and restores context after re-login.

## 4. Business Logic, Timezone & Caching Gates
- [ ] **IST Conversion:** Multi-hour bookings (e.g., `10:00 PM – 12:00 AM IST`) mark **every** covered hour as `BOOKED` on the PIL schedule image and print IST (never UTC) on the Match Pass PNG.
- [ ] **No Stale Schedule Images:** `schedule.py` returns `Cache-Control: no-store, no-cache, must-revalidate, max-age=0` and WhatsApp image URLs include `&ts=<timestamp>`.
- [ ] **Dynamic Advance:** Changing a tenant's `advance_per_hour` updates WhatsApp messages, Cashfree amount, Consumer Portal checkout, Schedule PNG, and Match Pass PNG.
- [ ] **Cashfree-Only:** No `upi://pay` deep-links appear in WhatsApp or web checkout.
- [ ] **3-Tier Refund/Reschedule:** Verified `>24h` (100% voucher), `12–24h` (max 2 reschedules, no refund), and `<12h` (forfeited).
- [ ] **Universal Platform Fee:** `₹20/hr + GST` calculated consistently across WhatsApp, Consumer Portal, Walk-In, POS, CRM, and Owner HQ reports.

## 5. Build & Verification Commands
- [ ] **Backend:** `pytest` passes (including `test_pil_grid.py`, `test_cancellation.py`, `hq.py`, and `public_portal.py`).
- [ ] **Frontend CRM:** `cd frontend && npm run build` succeeds with 0 TypeScript/Vite errors.
- [ ] **Marketing & Consumer Portal:** `cd marketing && npm run build` succeeds with 0 errors.
- [ ] **Flutter Caretaker App:** `cd caretaker_app && flutter analyze && flutter test` passes with 0 issues.