# **BoxMyPitch — Step-by-Step Guide: Adding a New Venue (Customer Onboarding)**

**Document Purpose:** End-to-end operational and technical checklist for onboarding a new sports turf or box cricket venue (tenant/customer) onto the BoxMyPitch platform (boxmypitch.in, app.boxmypitch.in, and api.boxmypitch.in).

Target Audience: BoxMyPitch Operations, Onboarding Admins, and Technical Founders.

**Core Stack Reference:** FastAPI backend (`pitchbox-api`), PostgreSQL 16 (pitchbox\_db), Staff Auth Store (`/opt/pitchbox/data/staff_users.json`), Meta WhatsApp Business Cloud API, Cashfree Payment Links, and Cloudflare R2 automated backups.

# **Phase 1: Pre-Onboarding Intake Checklist (Collect from Venue Owner)**

Before touching the server or Meta Business Manager, collect and verify the following information from the new venue owner.

| Category | Required Information | Example / Format | Why It Matters |
| :---- | :---- | :---- | :---- |
| **Venue Identity** | Venue Brand Name, City/Locality, Google Maps Pin URL | "GreenField Sports Arena", Kasaragod, `https://maps.google.com/?q=...` | Displayed in WhatsApp bot greetings, booking tickets, and CRM header. |
| **Owner Contact** | Owner Full Name & 10-digit Mobile Number | `6282069552` | Primary Owner login ID on `app.boxmypitch.in` and recipient of midnight shift-close summaries. |
| **Ground Staff / Caretakers** | Caretaker Names & 10-digit Mobile Numbers | Caretaker Name, `9876543210` | Restricted Caretaker logins for walk-in bookings and on-site balance collection. |
| **Dedicated WhatsApp Number** | Fresh SIM/phone number NOT on personal/Business WhatsApp | `919000011111` | Required for Meta WhatsApp Cloud API registration for the automated booking bot. |
| **Pitch / Court Inventory** | Pitch count, sport types, and pitch display names | 2 Pitches: Pitch A \- 7s Football, Pitch B \- Box Cricket | Defines bookable inventory and prevents concurrent slot collisions. |
| **Operating Hours & Slot Rules** | Opening/closing times, slot duration, reschedule window | 6:00 AM – 11:00 PM, 60-min slots, 4-hour cancellation window | Controls available bot slots and self-service player reschedule rules. |
| **Pricing & Advance Structure** | Hourly base/peak rates, online advance, venue balance | ₹1,200/hr base, ₹100 online advance, balance payable at venue | Used to generate exact Cashfree payment links and ticket balance reminders. |
| **Payout & Settlement Details** | Owner Bank Account / UPI VPA, Soundbox QR confirmation | `ownername@okicici`, Soundbox QR Active | Ensures zero-leakage balance settlement and direct advance payouts. |
| **Onboarding Mode** | Operational Flag: Demo (`is_demo = true`) vs Production | Demo Mode (`is_demo = true`) initially | Routes test bookings to Cashfree Sandbox during setup before going live. |

# **Phase 2: Meta WhatsApp Business Cloud API Setup**

Connect the venue's dedicated phone number to the BoxMyPitch Meta Business Cloud infrastructure using the following sequence:

1. **Verify Number Readiness:** Confirm the venue's dedicated phone number is active, can receive SMS or voice OTP, and has been completely deleted from any existing personal WhatsApp or WhatsApp Business mobile app.  
2. **Add Number in Meta WhatsApp Manager:** Log in to Meta Business Suite / WhatsApp Manager under the BoxMyPitch Meta App / WABA. Click **Add Phone Number**, enter the venue's official display name (matching the turf branding), select category **Sports & Recreation**, and complete the 6-digit OTP verification.  
3. **Copy Required Identifiers:** Record the newly generated **Phone Number ID** (e.g., `1367695476429114`) and **WhatsApp Business Account (WABA) ID**. The Phone Number ID serves as the primary routing key BoxMyPitch uses to identify incoming messages.  
4. **Assign System User & Permanent Token Access:** Confirm that the BoxMyPitch System User has full control permissions on the WABA and phone number so the permanent access token can send interactive buttons, list pickers, and payment links.  
5. **Verify Webhook Subscription:** Confirm the Meta App webhook points to `https://api.boxmypitch.in/...` with the `messages` field subscribed and active.  
6. **Register Phone Number PIN:** Complete the two-step verification PIN registration in WhatsApp Manager so the number transitions to the **Connected** status.

# **Phase 3: Provision the Venue (Tenant) in BoxMyPitch**

Register the venue as a new tenant in the platform infrastructure.

## **Step 3.1: Create Tenant Record (via HQ Dashboard or PostgreSQL)**

1. Log in to the BoxMyPitch HQ Admin panel at `https://app.boxmypitch.in` (or connect to `pitchbox_db` on the server via `psql` if provisioning via CLI).  
2. Create the new customer/venue record and capture the generated **Tenant / Customer ID** (format: `cust_<unique_hex>`, e.g., `cust_88dc44a73f04`).  
3. Populate the core venue metadata:  
   * Venue display name, city, and Google Maps link  
   * **WhatsApp Phone Number ID** copied from Phase 2  
   * Owner mobile number and payout UPI VPA  
   * Set **`is_demo = true`** initially so all test bookings route to Cashfree Sandbox instead of charging real money.

## **Step 3.2: Configure Pitches, Operating Hours & Pricing**

1. Add each pitch/court under the new tenant ID (e.g., `Pitch A (5s/Box Cricket)`, `Pitch B (7s Football)`).  
2. Set opening and closing hours, slot duration (default 60 minutes), and temporary hold lock duration (e.g., 10–15 minutes during checkout to prevent double-bookings).  
3. Configure weekday, weekend, and floodlight/peak-hour pricing tiers, along with the online booking advance amount (e.g., ₹100 micro-advance) and cancellation/credit reschedule cutoff window.

# **Phase 4: Create Owner & Caretaker Login Accounts**

Grant the venue owner and ground staff access to `app.boxmypitch.in`:

1. **Create Owner Credentials:** Add the owner's 10-digit mobile number, role (`owner`), associated tenant ID (`cust_<id>`), and bcrypt/securely hashed temporary password (`hashed_password`) to `/opt/pitchbox/data/staff_users.json` (or via the HQ Admin User Management screen).  
2. **Create Caretaker Accounts (Optional):** Add ground caretaker mobile numbers with the `caretaker` / `staff` role scoped strictly to the new tenant ID so they can manage live slots, walk-ins, and balance collection without accessing owner-level financial settings.  
3. **Verify File Ownership & Service State:** If `/opt/pitchbox/data/staff_users.json` was updated manually on the VM server, verify ownership remains `pitchbox:pitchbox` and restart the backend service:  
   `sudo systemctl restart pitchbox-api`  
4. **Test Dashboard Login:** Open `https://app.boxmypitch.in`, log in with the new owner's mobile number and temporary password, and confirm the dashboard loads the correct venue name and empty live slot grid.

# **Phase 5: Cashfree Payment Gateway & Production Switchover**

## **Step 5.1: Sandbox Validation (`is_demo = true`)**

1. Keep `is_demo = true` for the new tenant during initial testing.  
2. Confirm that booking a slot via WhatsApp generates a **Cashfree Sandbox** payment link.  
3. Complete a test payment and verify that the asynchronous webhook triggers back to `api.boxmypitch.in` to confirm the slot.

## **Step 5.2: Go-Live Production Switchover (`is_demo = false`)**

1. Once Sandbox UAT passes, verify Cashfree Production credentials and webhook secrets are active in `/opt/pitchbox/.env`.  
2. Update the venue's tenant record in `pitchbox_db` (or HQ Dashboard) to set **`is_demo = false`**.  
3. Run one real ₹1 or standard advance test booking via UPI to confirm:  
   * Live Cashfree payment link opens cleanly on mobile UPI apps.  
   * Payment webhook immediately marks the booking as **Confirmed** in PostgreSQL and sends the WhatsApp Match Ticket.  
   * Owner payout UPI VPA is recorded accurately for automated advance settlement.  
4. Refund or cancel the internal live test slot so the venue's live calendar starts clean.

# **Phase 6: End-to-End Go-Live Verification (UAT Checklist)**

Execute the following sign-off checklist prior to handing over the venue:

| Check \# | Test Scenario | Expected Result | Status (Pass/Fail) |
| :---- | :---- | :---- | :---- |
| **UAT-01** | **WhatsApp Inbound Greeting** | Send "Hi" to the venue's number. Bot responds within 2–3 seconds with venue branding and main menu. | \[ \] Pass / \[ \] Fail |
| **UAT-02** | **Slot Discovery & Hold Lock** | Select date/pitch/time. Slot turns Yellow (Held) on `app.boxmypitch.in` and blocks double-booking. | \[ \] Pass / \[ \] Fail |
| **UAT-03** | **Payment Link & Webhook** | Complete payment via link. Slot turns Green (Booked); WhatsApp ticket sent with Booking ID & pin. | \[ \] Pass / \[ \] Fail |
| **UAT-04** | **Owner Dashboard & Walk-In** | Log in as owner. Booking appears on grid. Owner can log a manual 5-second walk-in entry. | \[ \] Pass / \[ \] Fail |
| **UAT-05** | **Cancellation / Reschedule** | Trigger test cancellation before cutoff. Slot releases to White (Open); credit voucher updates. | \[ \] Pass / \[ \] Fail |
| **UAT-06** | **Offsite Backup Verification** | Execute `pg_backup_r2.sh`. Verify `pitchbox_db` and `staff_users.json` upload to Cloudflare R2. | \[ \] Pass / \[ \] Fail |

# **Phase 7: Venue Handover & Quick Troubleshooting Reference**

## **Handover Package for Venue Owner**

* **CRM Login URL:** `https://app.boxmypitch.in`  
* **Owner Login Credentials:** Mobile Number \+ Temporary Password (instruct owner to change upon first login).  
* **Customer WhatsApp Booking Link:** `https://wa.me/91<VENUE_NUMBER>?text=Hi` (Provide for Instagram bio, Google Business Profile, and counter QR standee).  
* **5-Minute Caretaker Training:** Review slot grid status colors:  
  * **Green:** Booked (Online/Advance Paid)  
  * **Blue:** In-Play / Current Session  
  * **Yellow:** Temporary Hold (Checkout in progress)  
  * **White:** Open / Available Slot  
  * **Red:** No-Show / Cancelled  
  * Demonstrate instant manual Walk-In booking entry and Soundbox UPI balance collection at end-whistle.

## **Quick Troubleshooting Reference**

| Symptom | Most Likely Cause | Resolution Procedure |
| :---- | :---- | :---- |
| **Bot does not reply to "Hi" on new number** | Meta Phone Number ID unmapped in DB, or `messages` webhook unsubscribed. | Verify `phone_number_id` in `pitchbox_db` matches Meta WhatsApp Manager. Confirm webhook `messages` subscription is active. |
| **Payment link opens Cashfree Sandbox for live venue** | `is_demo` flag is still set to `true` on the tenant record. | Update tenant record in `pitchbox_db` or HQ panel to `is_demo = false` and re-test checkout. |
| **Owner receives "Invalid Credentials" at login** | Mobile number format mismatch (e.g., `+91` prefix included) or bad hash. | Ensure 10-digit format without prefix in `/opt/pitchbox/data/staff_users.json`. Regenerate bcrypt hash if needed. |
| **Payment succeeds on UPI but slot remains "Held"** | Webhook URL mismatch, invalid webhook signature, or backend error. | Inspect API logs using `sudo journalctl -u pitchbox-api -n 100` to check for signature failures or unhandled exceptions. |

