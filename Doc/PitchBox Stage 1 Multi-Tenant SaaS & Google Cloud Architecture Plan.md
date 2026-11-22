# **PitchBox Stage 1 Multi-Tenant SaaS & Google Cloud Architecture Plan**

# **1\. Executive Summary & Architectural Assessment**

## **Three-Tier Data Hierarchy**

To build a scalable, multi-tenant B2B2C sports venue management platform, the system establishes a strict three-tier structural hierarchy:

* **Customer / Organization (`customer_id`):** Top-level legal entity, billing account, and multi-branch ownership boundary. Represents the business entity owning one or more sports facilities.  
* **Venue / Turf (`turf_id`):** Physical facility location. Controls geographical attributes, localized operating hours, dedicated WhatsApp Business API (WABA) integrations, and venue-level staff access.  
* **Bookable Surface / Pitch (`pitch_id`):** Individual playing surfaces (e.g., 5s Pitch A, 5s Pitch B, Full 7s, Box Cricket). Manages pricing matrices, physical overlap rules, and scheduling constraints.

Decoupling the tenancy/billing boundary (`customer_id`) from physical locations (`turf_id`) and inventory (`pitch_id`) ensures seamless support for multi-venue operators, clean cash flow routing via Cashfree Easy Split, and tenant data isolation across 1 to 3 venues in Stage 1 and 20+ venues in the future.

## **Permanent Zero-Risk Demo Sandbox**

---

# **2\. Multi-Tenant Data Hierarchy & Isolation Strategy**

## **Database Schema Hierarchy**

The application standardizes on a relational PostgreSQL database schema. All domain entities explicitly enforce foreign key constraints rooted in customer\_id and turf\_id.

| Entity | Primary Key | Foreign Keys | Key Multi-Tenant Columns & Configuration |
| :---- | :---- | :---- | :---- |
| Customer | customer\_id | None | name, subscription\_status, cashfree\_vendor\_id, owner\_user\_id, is\_demo |
| Turf | turf\_id | customer\_id | venue\_name, city, operating\_hours\_json, whatsapp\_phone\_number\_id, waba\_access\_token\_enc |
| Pitch | pitch\_id | customer\_id, turf\_id | name (5s Pitch A, Full 7s, Box Cricket), surface\_type, base\_hourly\_rate, linked\_overlap\_pitch\_ids |
| StaffUser | user\_id | customer\_id, default\_turf\_id | email, password\_hash, role (SUPER\_ADMIN, OWNER, MANAGER, CARETAKER), assigned\_grounds |
| Booking | booking\_id | customer\_id, turf\_id, pitch\_id | customer\_phone, start\_time, end\_time, payment\_status, total\_amount, metadata\_json |
| Payment | payment\_id | customer\_id, turf\_id, booking\_id | cf\_payment\_id, amount, status, vendor\_split\_amount, hq\_split\_amount, raw\_webhook\_payload |
| Expense | expense\_id | customer\_id, turf\_id | category, amount, logged\_by\_user\_id, timestamp, receipt\_url |
| Handover | handover\_id | customer\_id, turf\_id | outgoing\_user\_id, incoming\_user\_id, cash\_collected, discrepancy\_amount, notes |
| Partner | partner\_id | customer\_id, turf\_id | partner\_name, contact\_phone, profit\_share\_percentage, payout\_ledger\_id |
| TurfEscrowLedger | ledger\_id | customer\_id, turf\_id | current\_month\_accumulated\_fee, total\_gmv\_processed, billing\_cycle\_start |

## **JWT Claims & RBAC Enforcement Matrix**

Authentication relies on PyJWT issuing signed HS256 tokens. Tokens contain the following payload structure:

```json
{
  "sub": "usr_987654321",
  "customer_id": "cust_live_001",
  "turf_id": "turf_88888888-4444-4444-4444-1234567890ab",
  "role": "OWNER",
  "is_demo": false,
  "assigned_grounds": ["pitch_001", "pitch_002"],
  "exp": 1711977600
}
```

FastAPI dependencies enforce scope isolation across API routes:

* SUPER\_ADMIN: Cross-tenant access. Granted access to /api/v1/hq/\* endpoints to view global platform status and perform onboarding actions.  
1. Execute indexed query: `SELECT customer_id, turf_id, waba_access_token_enc FROM turfs WHERE whatsapp_phone_number_id = :phone_number_id`.  
2. Load venue grounds, localized pricing matrices, operating hours, and decrypted WABA System User access token into request context.  
3. Dispatch message processing to localized automated conversation pipeline.

## **6-Step Onboarding Checklist for Turf Owner WhatsApp Numbers**

4. **1\. Meta Business Portfolio Verification:** Confirm and verify the turf owner\&apos;s legal entity inside Meta Business Manager.  
5. **2\. Dedicated SIM / Number Line Verification:** Verify the target mobile number is active to receive SMS/Voice OTPs, and confirm it is unlinked from consumer WhatsApp apps.  
6. **3\. Central App Registration:** Add phone number to the PitchBox Meta Developer Application WABA container.  
7. **4\. System User Token Generation:** Generate a non-expiring Meta System User Access Token with `whatsapp_business_messaging` and `whatsapp_business_management` permissions.  
8. **5\. Encrypted Database Storage:** Store `whatsapp_phone_number_id` and encrypted access token into PostgreSQL table `turfs`.  
9. **6\. Demo Isolation Check:** Verify Meta Test Numbers remain mapped exclusively to Demo Tenant (`turf_id = "11111111-2222-3333-4444-555555555555"`).  
* Seed the dedicated Demo Sandbox Tenant (customer\_id \= "cust\_demo\_001", turf\_id \= "11111111-2222-3333-4444-555555555555").

## **Phase 1B: WhatsApp Router, Cashfree Easy Split & HQ Dashboard**

* Implement single webhook routing based on incoming Meta phone\_number\_id lookup.

```
{
Configure Cashfree environment switching (Sandbox vs. Production) and automated order_splits parameters.
Build the React PitchBox HQ Super Admin Dashboard interface at /hq.
Phase 1C: GCP Deployment & Pilot Onboarding
Provision GCE e2-medium VM in asia-south1 Mumbai running Ubuntu 24.04, Nginx, PostgreSQL 16, and Let&apos;s Encrypt SSL certificates.
Execute full end-to-end verification of Demo Sandbox Tenant workflows.
Onboard Live Customer #1 via HQ Dashboard onboarding wizard.
```

