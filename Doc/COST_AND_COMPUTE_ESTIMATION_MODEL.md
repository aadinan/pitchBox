# PitchBox — Cost & Compute Estimation Model

**Document Status:** Production-Ready Baseline  
**Version:** 1.2.0  
**Author:** Principal AI Systems Engineer & Cloud Solutions Architect  
**Scope:** Token Economics, Hardware Sizing, Scaled Financial Model (1k, 10k, 100k DAU)  

---

## 1. Token Economics & Per-Transaction Modeling

PitchBox implements a hybrid execution architecture where **80% of routine workflows** (slot selection, payments, confirmations) are processed deterministically via WhatsApp buttons and local Python logic, with **only 20% requiring generative/multimodal LLM inference**.

### 1.1 Inbound Transaction Distribution & Token Breakdown

```
+-------------------------------------------------------------------------------------------------------------+
|                                    PER-TRANSACTION TOKEN CONSUMPTION MATRIX                                 |
+--------------------------+-----------+--------------+---------------+-------------------+-------------------+
| Interaction Mode         | Traffic % | Input Tokens | Output Tokens | Cost per Turn ($) | Cost per Turn (₹) |
+--------------------------+-----------+--------------+---------------+-------------------+-------------------+
| Deterministic Button/List| 80.0%     | 0            | 0             | $0.00000          | **₹0.000**        |
| Text Query / Extraction  | 15.0%     | 450          | 60            | $0.00005          | **₹0.004**        |
| Voice Note (<=20s audio) | 5.0%      | 650          | 80            | $0.00006          | **₹0.005**        |
+--------------------------+-----------+--------------+---------------+-------------------+-------------------+
| **Weighted Average**     | **100%**  | **100**      | **13**        | **$0.00001**      | **₹0.001**        |
+--------------------------+-----------+--------------+---------------+-------------------+-------------------+
```

*Notes on Rates:*
- Google Gemini 1.5 Flash Pricing: **$0.075 per 1M Input Tokens** (~₹6.20/1M) and **$0.300 per 1M Output Tokens** (~₹25.00/1M).
- Assuming an average of 2.5 conversational turns per completed booking session:
  $$\text{Average AI Cost per Completed Booking} = 2.5 \times \text{₹}0.001 = \mathbf{\text{₹}0.0025\text{ per booking}}$$
- This is well beneath our hard engineering ceiling of **₹0.08 per session**, preserving over **99.98% of the platform's ₹20 take rate**.

---

## 2. Infrastructure Sizing & Hardware Resource Profile

The system leverages local PostgreSQL 16 over Unix domain sockets, in-memory PIL image generation ($<30\text{ms}$), and async I/O to maximize throughput on minimal compute instances.

### 2.1 Storage & I/O Sizing per Booking Lifecycle
Each completed booking traverses the following transactional I/O profile:
1. **Inbound Webhook Deduplication:** 1 in-memory LRU read/write (0 disk IOPS).
2. **ACID Slot Lock (`HELD`):** 1 indexed read + 1 row update via `FOR UPDATE SKIP LOCKED`.
3. **PIL Schedule Grid:** 1 in-memory cache lookup (cache miss renders in $<30\text{ms}$ on CPU).
4. **Payment Gateway Webhook (`BOOKED`):** 1 row update in `turf_slots` + 1 insert in `turf_escrow_ledger`.
5. **Check-In (`IN_PLAY`):** 1 row update.
6. **Balance Settlement (`COMPLETED`):** 1 row update in `turf_slots`.
- **Total Disk Write Volume per Booking:** $\approx 16\text{ KB}$ of sequential PostgreSQL WAL writes.
- A standard 25 GB NVMe SSD can comfortably store over **1.5 million complete booking records** with full audit logs before requiring archival.

---

## 3. Projected Monthly Financial & OpEx Model across Scale Tiers

We evaluate three operational scale tiers representing turf adoption milestones across India:

```
+---------------------------------------------------------------------------------------------------+
|                                 SCALE TIERS BENCHMARK DEFINITIONS                                 |
+------------------------------------+----------------------------+---------------------------------+
| Tier 1: Launch / Pilot             | Tier 2: Metro Growth       | Tier 3: National Scale          |
| • 1,000 DAU                        | • 10,000 DAU               | • 100,000 DAU                   |
| • 10 Active Turf Venues            | • 75 Active Turf Venues    | • 650 Active Turf Venues        |
| • 1,500 Bookings / Month           | • 15,000 Bookings / Month  | • 150,000 Bookings / Month      |
+------------------------------------+----------------------------+---------------------------------+
```

### 3.1 Detailed Itemized Monthly OpEx Comparison

| Cost Component | Pricing Basis | Tier 1 (1k DAU) | Tier 2 (10k DAU) | Tier 3 (100k DAU) |
| :--- | :--- | :--- | :--- | :--- |
| **Compute / VPS Hosting** | Hetzner / AWS Lightsail | ₹450 (1 vCPU, 1–2GB)| ₹1,200 (2 vCPU, 4GB)| ₹9,500 (Cluster / DB) |
| **Database Storage / R2** | Cloudflare R2 Backups (14d) | ₹0 (Free Tier) | ₹50 | ₹350 |
| **Gemini 1.5 Flash AI Tokens**| ₹0.0025 per booking | ₹4 | ₹38 | ₹375 |
| **Meta WhatsApp Cloud API** | First 1k free; then ₹0.125 | ₹65 | ₹1,750 | ₹18,500 |
| **Payment Gateway Webhook** | Included in gateway setup | ₹0 | ₹0 | ₹0 |
| **Domain, SSL & DNS** | Cloudflare Free / Registrar | ₹100 | ₹100 | ₹300 |
| **Sentry Monitoring / Logs** | Developer Tier | ₹0 | ₹0 | ₹2,200 |
| **Total Monthly Platform OpEx**| | **₹619 / month** | **₹3,138 / month**| **₹31,225 / month** |

---

## 4. Platform Revenue vs. OpEx Analysis (Unit Economics)

PitchBox operates on a **pure ₹20 commission per booked hour**.
- **Turf Owner Guarantee:** Venue owners receive a guaranteed **clean ₹80 net per ₹100 advance deposited**.
- **MDR Absorption:** PitchBox absorbs the payment gateway MDR (~₹2.36) out of its ₹20 fee (netting ~₹17.64).
- **Marketing Cap:** The ₹2,999 monthly cap is not applied by default; it is an exclusive onboarding/promotional perk for select facilities.

```
+---------------------------------------------------------------------------------------------------+
|                                  PLATFORM UNIT ECONOMICS SUMMARY                                  |
+-------------------------------+--------------------+-----------------------+----------------------+
| Metric                        | Tier 1 (1k DAU)    | Tier 2 (10k DAU)      | Tier 3 (100k DAU)    |
+-------------------------------+--------------------+-----------------------+----------------------+
| Active Venues                 | 10 Venues          | 75 Venues             | 650 Venues           |
| Monthly Completed Bookings    | 1,500              | 15,000                | 150,000              |
| Gross Platform Revenue (₹)    | **₹30,000**        | **₹300,000**          | **₹3,000,000**       |
| Total Platform OpEx (₹)       | **₹619**           | **₹3,138**            | **₹31,225**          |
+-------------------------------+--------------------+-----------------------+----------------------+
| **Net Platform Contribution** | **₹29,381**        | **₹296,862**          | **₹2,968,775**       |
| **Gross Operating Margin**    | **97.9%**          | **98.9%**             | **98.9%**            |
+-------------------------------+--------------------+-----------------------+----------------------+
```

### 4.1 Breakeven & Profitability Highlights
1. **Breakeven Point:** At Tier 1, the entire platform infrastructure costs ₹619/month. A single venue processing **31 bookings** completely covers total platform hosting, backup, and AI inference costs.
2. **Predictable SaaS Economics:** With pure ₹20/hr commission, net gross margin exceeds 98% across all tiers while providing turf owners with zero-risk revenue growth.
3. **Resilience to Traffic Surges:** Because 80% of interactions bypass generative LLMs and the PIL schedule renderer runs locally on the CPU in $<30\text{ms}$, viral traffic surges do not trigger cloud auto-scaling costs or bill shock.
