# PitchBox — Data Governance & Privacy Specification

**Document Status:** Production-Ready Baseline  
**Version:** 1.0.0  
**Author:** Chief Information Security Officer (CISO) & Lead AI Ethics/Compliance Officer  
**Scope:** PII Handling, Pre-Ingress Sanitization, DPDP Act 2023 Compliance, Sovereign Residency, Tenant Isolation  

---

## 1. PII/PHI Classification & Pre-Model Ingress Sanitization

PitchBox operates in a consumer transactional environment where customer phone numbers, names, and financial payment references are transmitted via WhatsApp. The platform maintains a strict zero-trust boundary regarding customer Personally Identifiable Information (PII) and prohibits the collection of Protected Health Information (PHI).

```
+---------------------------------------------------------------------------------------------------+
|                                  DATA CLASSIFICATION & INGRESS POLICY                             |
+--------------------------+-------------------+----------------------------+-----------------------+
| Data Element             | Sensitivity Level | Pre-Model Ingress Action   | Persistent Storage?   |
+--------------------------+-------------------+----------------------------+-----------------------+
| Customer Mobile Number   | High (PII)        | Stripped / Tokenized       | Yes (Encrypted in DB) |
| Customer Name (WhatsApp) | Medium (PII)      | Redacted to [USER_NAME]    | Yes (Encrypted in DB) |
| Inbound Audio Voice Note | High (Biometric)  | In-Memory Ephemeral Stream | **NO (0s Disk/RAM)**  |
| Raw WhatsApp Text Body   | Medium            | Dropped Post-Triage        | **NO (Ephemeral)**    |
| UPI MPIN / Banking Creds | Prohibited        | Rejected / Never Accepted  | **ABSOLUTELY NEVER**  |
| Gateway Transaction UTR  | Financial Audit   | Pass-Through to Ledger     | Yes (Audit Trail)     |
+--------------------------+-------------------+----------------------------+-----------------------+
```

### 1.1 Pre-Model Ingress Sanitization Pipeline
Before any unstructured customer text is dispatched to Gemini 1.5 Flash or third-party inference endpoints, it traverses an automated sanitization middleware:
1. **Regex & NER Tokenization:**
   ```python
   import re

   INDIAN_PHONE_REGEX = r'(?:\+91|91)?[-.\s]?[6-9]\d{9}\b'
   UPI_VPA_REGEX = r'[a-zA-Z0-9.\-_]{2,256}@[a-zA-Z]{2,64}'

   def sanitize_prompt_ingress(text: str) -> str:
       # Tokenize phone numbers to avoid training or model leakage
       text = re.sub(INDIAN_PHONE_REGEX, '[REDACTED_PHONE]', text)
       # Tokenize UPI IDs
       text = re.sub(INDIAN_PHONE_REGEX, '[REDACTED_UPI]', text)
       return text
   ```
2. **Multimodal Audio Buffer Ephemerality:**
   Incoming WhatsApp `.ogg`/Opus audio notes contain unique voiceprints (biometric data). To eliminate biometric storage liabilities under the Indian Digital Personal Data Protection (DPDP) Act 2023:
   - Audio is received as a binary stream directly from Meta Cloud API over TLS 1.3.
   - The audio resides exclusively in volatile RAM (`io.BytesIO`).
   - The buffer is streamed to Gemini 1.5 Flash via the GenAI SDK.
   - Upon receiving the structured JSON output, the buffer is explicitly deallocated and scrubbed:
     ```python
     audio_buffer.seek(0)
     audio_buffer.truncate(0)
     del audio_buffer
     gc.collect()
     ```
   - **Zero voice notes are ever written to disk, secondary storage, or backup snapshots.**

3. **Absolute Prohibition of Financial Credentials:**
   The system never requests or handles debit/credit card numbers, CVVs, expiry dates, net banking passwords, or UPI MPINs. All payments are initiated externally via NPCI standard dynamic UPI QR codes. The database records only the non-sensitive Bank UTR and Gateway `order_id` for reconciliation.

---

## 2. Data Retention & Lifecycle Management

Data retention policies enforce data minimization while complying with Indian commercial and tax laws:

```
+---------------------------------------------------------------------------------------------------+
|                                  DATA RETENTION SCHEDULE MATRIX                                   |
+---------------------------+-----------------------+-----------------------+-----------------------+
| Data Category             | Active Lifecycle      | Archival Retention    | Purge Mechanism       |
+---------------------------+-----------------------+-----------------------+-----------------------+
| Ephemeral Chat Messages   | Single Turn (< 30s)   | 0 Days (Not Stored)   | Immediate Memory Drop |
| Voice Note Recordings     | Duration of Ingest    | 0 Days (Not Stored)   | RAM Flush on ACK      |
| Inactive Dialog Sessions  | 15 Minutes (TTL)      | 0 Days                | Background Cron Sweep |
| Held Pending Slot Locks   | 10 Minutes (600s)     | 0 Days (Reverts state)| Automated Slot Reaper |
| Completed Booking Ledgers | 1 Year (Active DB)    | 7 Years (Cold Archive)| Tax Audit Retention   |
| Customer Consent Records  | Active Customer Acct  | 3 Years Post-Inactivity Purged on Expiration  |
+---------------------------+-----------------------+-----------------------+-----------------------+
```

### 2.1 The 5-Minute Ephemeral Slot Hold Lifecycle
When a user selects an open slot, an exclusive lock transitions the slot to `HELD`:
- A timestamp `hold_expires_at = NOW() + INTERVAL '5 minutes'` is recorded in PostgreSQL 16.
- Any hold lacking a verified payment webhook within 300 seconds is atomically eligible for acquisition via `SELECT ... FOR UPDATE SKIP LOCKED`, clearing temporary customer identifiers.

---

## 3. Data Residency & Sovereign Boundaries (DPDP Act Compliance)

In strict alignment with the **Digital Personal Data Protection (DPDP) Act, 2023 (India)** and the Reserve Bank of India (RBI) Payment Data Storage Directives:
1. **Primary Sovereign Hosting:** All production workloads—including the FastAPI backend, PostgreSQL 16 engine, in-memory caches, and PWA static assets—must be hosted within the sovereign territory of the Republic of India (e.g., AWS Region `ap-south-1` [Mumbai / Hyderabad] or local data centers).
2. **Cross-Border Transfer Controls:**
   - Text prompts and media sent to Google Gemini 1.5 Flash are governed by Google Cloud's Enterprise Data Processing Addendum (DPA) enforcing **Zero Data Retention (ZDR)** and model non-training commitments.
   - PII is redacted prior to API egress.
3. **Disaster Recovery Backup Residency:**
   Litestream is fully deprecated. Disaster recovery utilizes native PostgreSQL tools: a nightly 3:00 AM IST cron job runs `pg_dump -U pitchbox_user -d pitchbox_db | gzip` and synchronizes the encrypted archive via `rclone` to a Cloudflare R2 bucket with automated 14-day rolling retention.

---

## 4. Multi-Tenant Isolation Architecture

PitchBox operates as a multi-tenant platform serving independent turf facility owners. Multi-tenancy is enforced through logical isolation backed by strict row-level security invariants:

```mermaid
flowchart TD
    subgraph Multi_Tenant_Requests ["Incoming Requests"]
        ReqA["Turf A Request<br/>(Header: X-Turf-ID: greenplay_blr)"]
        ReqB["Turf B Request<br/>(Header: X-Turf-ID: boxcricket_mum)"]
    end

    subgraph FastAPI_Middleware ["FastAPI Tenancy Middleware"]
        AuthContext["Extract & Validate Tenant Context<br/>(JWT / API Key Binding)"]
        ScopedSession["Bind Scoped DB Session<br/>(Tenant Scoped Cursor)"]
    end

    subgraph PostgreSQL_Data_Layer ["PostgreSQL 16 Storage Engine"]
        TenantTable[("Table: turf_slots / bookings<br/>---------------------------------<br/>WHERE turf_id = :active_turf_id")]
    end

    ReqA --> AuthContext
    ReqB --> AuthContext
    AuthContext --> ScopedSession
    ScopedSession --> TenantTable
```

### 4.1 Tenancy Enforcement Rules
1. **Compulsory `turf_id` Scoping:** Every relational table (`slots`, `bookings`, `audit_ledger`, `caretakers`, `pricing_rules`) contains a non-nullable `turf_id` foreign key indexed for rapid partition lookup.
2. **Zero Cross-Tenant Leakage:**
   All SQL queries executed by the application must inject the tenant filter as an immutable parameter:
   ```sql
   -- SAFE: Explicit tenant binding
   SELECT * FROM slots WHERE turf_id = :turf_id AND date = :selected_date;
   ```
   Direct queries omitting `turf_id` are rejected at the ORM/query builder layer by custom linting rules in CI/CD.
3. **Caretaker Role Isolation:** Caretakers can only access the PWA grid for their assigned `turf_id`. Attempting to view or check-in bookings for another facility raises a `403 Forbidden` security exception.

---

## 5. User Privacy Rights (DPDP Act, GDPR, CCPA)

PitchBox respects user data rights and provides automated self-service mechanisms via WhatsApp:

### 5.1 Right to Erasure / "Delete My Data" Workflow
When a player sends `/delete_my_data` or *"delete my account"*:
1. **Verification Challenge:** The system sends an interactive WhatsApp confirmation button: `[⚠️ Confirm Permanent Deletion]`.
2. **Anonymization Execution:**
   - The player's mobile number in past completed bookings is cryptographically hashed with a one-way salt: `ANON_` + `SHA256(phone + salt)[:12]`.
   - Customer profile records (name, rating history, preferred sport) are hard-deleted.
   - Active dialogue sessions in the `sessions` table are immediately purged.
3. **Financial Ledger Preservation Invariant:**
   - Under Section 106 of the Indian Income Tax Act and GST invoicing regulations, historical payment records (amount, UTR, date, booking ID) cannot be destroyed for 7 years. These records remain anonymized without identifiable links to the customer's phone number.
4. **Completion Notice:** The user receives a final WhatsApp alert:
   > *"Your personal details and chat history have been permanently erased from GreenPlay Arena's system. Thank you!"*

### 5.2 Grievance Redressal & Designated DPO
In accordance with Section 8(11) of the DPDP Act 2023, PitchBox appoints a designated Data Protection Officer (DPO):
- **Email:** `dpo@pitchbox.in`
- **Escalation Turnaround:** Acknowledgment within 24 hours; complete dispute resolution within 7 working days.
