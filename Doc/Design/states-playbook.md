# BoxMyPitch — 10-State UI Playbook

Every core screen across **Web CRM**, **Owner HQ**, **Consumer Web Portal**, and the **Flutter Caretaker App** must handle all 10 states below using the same design system, spacing, and components.

> **Golden Rules:**
> * Never display `"Something went wrong"`, `"Oops"`, or an unexplained blank screen.
> * Every state must answer three questions in plain language:
>   1. **What happened?**
>   2. **Am I safe?** (Was my booking, slot, or money lost?)
>   3. **What can I do next?**

---

## 1. EMPTY (First Time / Zero Data)
* **Visual:** Clean Chalk White card with a crisp line icon, short value explanation, and **1 primary Forest Green CTA**. Never a blank table.
* **CRM Bookings Example:** *"No bookings scheduled for today yet. Log a walk-in or share your WhatsApp booking link to fill slots."* → CTA: **`+ New Booking`**
* **Owner HQ Example:** *"No venues onboarded yet. Add your first turf partner to track WhatsApp bookings and ₹20/hr platform fees."* → CTA: **`+ Onboard Venue`**

## 2. LOADING (Initial Fetch)
* **Visual:** Layout-matching shimmer/skeleton cards, KPI boxes, or slot-grid rows. **No full-screen blocking spinners.**
* **Slot Grid Example:** Render placeholder `Morning / Afternoon / Floodlight` cards matching the exact row height so the page never jumps when data arrives.

## 3. ERROR (API / Payment / Server Failure)
* **Visual:** Inline bordered alert card (no raw stack traces) stating the exact reason, confirming whether money/data is safe, plus **Retry** and an **alternative action**.
* **Checkout Example:** *"Could not reach Cashfree to start payment. No money was deducted and your slot is still held for 03:40."* → CTAs: **`Retry Payment`** | **`Release Slot`**
* **CRM Example:** *"Unable to load today's bookings (server timed out). Your existing bookings are safe."* → CTAs: **`Retry`** | **`Switch to Cached View`**

## 4. OFFLINE (No Internet)
* **Visual:** Show last cached schedule/bookings, compact **`Offline`** status pill in the top bar (and subtle non-blocking banner if actions are queued), queue mutations locally, and auto-retry on reconnect.
* **Caretaker App Example:** *"You're offline. Showing last synced schedule (4:15 PM). Walk-ins logged now will sync automatically once internet returns."* → Badge: **`2 Pending Sync`**

## 5. SLOW NETWORK (> 3s / 10s Timeout)
* **Visual:** Stepped progress indicator (**`Saving → Syncing → Confirming`**) inside the action button or drawer. After **10 seconds**, show a timeout notice with a **`Retry`** or **`Keep Waiting`** option.
* **Walk-In / Checkout Example:** *"Still confirming your slot lock with the server (slow connection). Do not close this screen—no duplicate booking will be created."*

## 6. NO RESULTS (Search / Filter Miss)
* **Visual:** Echo what the user searched/filtered, suggest clearing filters or trying another date/city, and offer 1-tap reset.
* **Consumer Portal (`/turfs`) Example:** *"No 7v7 turfs found in 'Kasaragod' for Tomorrow Morning."* → CTAs: **`Clear Filters`** | **`View All Open Venues`**
* **Owner HQ Table Example:** *"No venues match 'Greenfield' with status 'Suspended'."* → CTA: **`Reset Search & Filters`**

## 7. PERMISSION DENIED (Role / Camera / Location)
* **Visual:** Explain *why* the permission is needed, what breaks without it, and provide a **manual fallback**. Never dead-end the user.
* **Caretaker QR Check-In Example:** *"Camera access is turned off, so QR scanning is unavailable. You can enable camera access in Settings or check players in manually using their Pass ID."* → CTAs: **`Enter Pass ID Manually`** | **`Open Settings`**
* **Web CRM Role Example:** *"Owner HQ analytics are restricted to BoxMyPitch Super-Admins. Switch back to your Venue Dashboard to manage daily bookings."* → CTA: **`Go to Venue Dashboard`**

## 8. SESSION EXPIRED (HTTP 401)
* **Visual:** Preserve any unsaved form/walk-in draft in local storage, clearly explain why sign-in is required, and restore the user to the exact screen after login.
* **Caretaker / CRM Rule:** Only trigger logout on explicit HTTP `401`—never on offline/timeout/DNS errors.
* **Copy Example:** *"Your session expired for security. Your unsaved booking draft for 8:00 PM is saved locally—sign in again to finish confirming."* → CTA: **`Sign In & Restore`**

## 9. VALIDATION (Forms & Inputs)
* **Visual:** Inline feedback directly **under the field** as the user types—state what is wrong + how to fix it + green check when valid. **Never dump all errors in a top banner.**
* **Phone Input Example:** *"Enter a 10-digit Indian mobile number (e.g., 9876543210)."* → Valid: `✓ Valid mobile number`
* **Split Payment Example:** *"Cash (₹600) + UPI (₹300) equals ₹900, which is ₹100 short of the ₹1,000 balance due."*

## 10. SUCCESS (Booking / Payment / Settlement / Publish)
* **Visual:** Crisp Frost Blue (`#DCFCE7`) / Forest Green (`#15803D`) confirmation showing: what happened, Pass/Booking ID, exact `₹` paid vs. due at turf, next step/timeline, and a clear primary next action.
* **Consumer Booking Example:** *"Match Pass Confirmed — `#PB-F4B2A6`. ₹200 advance paid via Cashfree; ₹1,800 due at GreenField Sports Arena before kickoff (10:00 PM – 12:00 AM IST)."* → CTAs: **`Share to WhatsApp`** | **`Get Directions`**