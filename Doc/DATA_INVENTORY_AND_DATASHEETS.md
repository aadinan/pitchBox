# PitchBox — Datasheet for Datasets & Data Inventory

**Document Status:** Production-Ready Baseline  
**Version:** 1.0.0  
**Author:** Chief Information Security Officer (CISO) & Lead AI Ethics/Compliance Officer  
**Standard:** Gebru et al. Datasheets for Datasets Specification  
**Scope:** RAG Context, Prompt Libraries, Synthetic Eval Sets, Golden Baseline Datasets  

---

## 1. System Motivation & Data Architecture Overview

PitchBox operates as a conversational booking concierge and facility management system for box cricket and football turfs. Unlike open-domain generative chat systems, PitchBox restricts model operations to **structured information extraction, deterministic intent classification, and closed-domain RAG retrieval**. 

The platform does not perform pretraining from scratch. Its data assets consist exclusively of:
1. Ground knowledge bases for local RAG retrieval.
2. Production system prompt templates and few-shot examples.
3. Automated synthetic evaluation suites.
4. An immutable golden audio/text test baseline.

```
+---------------------------------------------------------------------------------------------------+
|                                     DATASET COMPONENT TOPOLOGY                                    |
+--------------------------+----------------------------+----------------------+--------------------+
| Data Asset Category      | Storage Subsystem          | Primary Purpose      | Refresh Cadence    |
+--------------------------+----------------------------+----------------------+--------------------+
| 1. Ground Rules & FAQs   | In-Memory Prompt Registry   | System Prompt Context| Daily / On-Change  |
| 2. Production Prompts    | Git Repository (Encrypted) | Inference Execution  | Version-Controlled |
| 3. Synthetic Eval Suite  | CI/CD Pipeline Storage     | Regression Testing   | Bi-weekly / PR     |
| 4. Golden Test Dataset   | Git LFS (SHA-256 Verified) | Release Launch Gating| Semi-annual Audit  |
+--------------------------+----------------------------+----------------------+--------------------+
```

---

## 2. Comprehensive Data Inventory

### 2.1 Category 1: Ground Rules & Venue Knowledge Base (Zero-DB Prompt Context)
- **Asset Description:** Structured Markdown documents containing turf-specific operating policies:
  - Footwear rules (e.g., rubber studs permitted; metal studs strictly prohibited).
  - Inclement weather and rain cancellation terms (issuance of 30-day Match Credit vouchers).
  - Floodlight timings, parking guidelines, and canteen amenity lists.
- **Data Provenance:** Authored and verified directly by contracted turf facility owners and local management partners.
- **Licensing Validity:** 100% proprietary venue data owned by the facility operator and licensed to PitchBox under the SaaS Merchant Agreement. Zero external copyrighted material.
- **Sampling & Cleaning Techniques:** Text is normalized, stripped of non-printable characters, and partitioned into small semantic chunks ($<150$ tokens) mapped to specific query topics (`FOOTWEAR`, `RAIN_POLICY`, `AMENITIES`).
- **Data Refresh Cycle:** Real-time synchronization when modified via the Owner Console; loaded directly into memory and injected into Gemini 1.5 Flash system prompt context (<2,000 tokens). External SQL full-text search daemons (SQLite FTS5, BM25, pgvector) are deprecated.

### 2.2 Category 2: Prompt Templates & Few-Shot In-Context Libraries
- **Asset Description:** Version-controlled Jinja2 prompt templates containing:
  - System role instructions defining the PitchBox AI Concierge persona.
  - Strict Pydantic JSON output schema specifications for slot extraction.
  - 15 few-shot demonstration pairs illustrating vernacular parsing across Hinglish (*"bhai kal raat 8 se 9 7s pitch open hai kya"*), Tamil-English (*"bro naalaiku 9pm slot irukka"*), and colloquial English.
- **Data Provenance:** Handcrafted by PitchBox Conversational AI Engineers in collaboration with regional venue caretakers.
- **Licensing Validity:** Proprietary intellectual property of PitchBox.
- **Data Refresh Cycle:** Monitored weekly; modified only upon detected edge-case failures through configuration-controlled pull requests.

### 2.3 Category 3: Automated Synthetic Evaluation Suites
- **Asset Description:** A collection of 1,000 synthetic test cases parameterized across:
  - 400 Hinglish dialogues (mix of Hindi vocabulary written in Roman script).
  - 200 Tamil-English (Tanglish) dialogues.
  - 200 Malayalam-English dialogues.
  - 200 Typo-laden and high-shorthand text queries.
- **Data Provenance:** Synthesized programmatically using high-capacity LLMs (Gemini 1.5 Pro) with strict parameter templates, verified for semantic validity by bilingual human annotators.
- **Sampling Technique:** Stratified random sampling across geographic turf clusters (Bengaluru, Chennai, Mumbai, Delhi-NCR, Kochi).
- **Licensing Validity:** Fully generated synthetic data under Google Cloud Enterprise Commercial Terms; no third-party copyright restrictions.
- **Data Refresh Cycle:** Re-seeded every two weeks to introduce linguistic drift protection and new seasonal slang.

### 2.4 Category 4: Immutable Golden Test Dataset (`golden_dataset_v1.0.jsonl`)
- **Asset Description:** 1,000 real-world, human-annotated test cases:
  - **500 Acoustic Voice Recordings:** WhatsApp `.ogg`/Opus audio notes recorded in real turf environments under varying background conditions (referee whistles, echoing stadium walls, traffic noise, mobile speakerphones).
  - **500 Adversarial & Boundary Text Queries:** Deliberate prompt injection attempts, discount bargaining, multi-intent cancellations, and cross-midnight scheduling edge cases.
- **Data Provenance:** Collected during closed pilot trials across 12 partner venues in Bengaluru and Chennai with explicit, signed participant consent.
- **Privacy Sanitization:** All PII (real phone numbers, captain names, UPI VPAs) has been scrubbed or replaced with standardized synthetic testing vectors (e.g., `+919876543210`, `Captain Azd`).
- **Licensing & Rights:** Signed data donation and evaluation release forms on file; licensed exclusively for internal testing, benchmarking, and model gating.
- **Integrity & Refresh:** Cryptographically hashed (SHA-256: `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`) and stored in Git LFS. Changes require formal sign-off from both the CISO and Lead Systems Architect.

---

## 3. Data Lineage, Governance & Supply Chain Integrity

```mermaid
flowchart TD
    subgraph Data_Collection ["1. Acquisition & Sourcing"]
        PilotAudio["Pilot WhatsApp Audio<br/>(Consented Field Data)"]
        OwnerManuals["Turf Policy Docs<br/>(Verified Owner Input)"]
        SyntheticGen["Synthetic Generation<br/>(Gemini 1.5 Pro Generator)"]
    end

    subgraph Data_Sanitization ["2. Scrubbing & Transformation"]
        PIIRedaction["PII Scrubbing & Tokenization<br/>(Phone/Name Redaction)"]
        AcousticNorm["Audio Normalization<br/>(ITU-R BS.1770 -23 LUFS)"]
        RuleStructuring["Markdown Rule Formatting<br/>(2-3 Page Venue Policy)"]
    end

    subgraph Validation_Storage ["3. Immutable Storage & Prompt Injection"]
        GoldenLFS["Git LFS: golden_dataset_v1.0.jsonl<br/>(SHA-256 Hashed)"]
        PromptContext["In-Memory Prompt Context Registry<br/>(Direct Injection into Gemini)"]
        PromptRepo["Encrypted Git Prompt Registry<br/>(Version-Controlled)"]
    end

    PilotAudio --> PIIRedaction --> AcousticNorm --> GoldenLFS
    OwnerManuals --> RuleStructuring --> PromptContext
    SyntheticGen --> PIIRedaction --> PromptRepo
```

### 3.1 Provenance Verification & Audit Trails
- **Zero Scraped Web Data:** PitchBox strictly prohibits scraping third-party platforms (e.g., Google Maps reviews, competitor booking sites) to populate rules or datasets.
- **Lineage Metadata:** Every record in the evaluation suite contains strict provenance metadata:
  ```json
  {
    "test_case_id": "TC_AUDIO_HINGLISH_0482",
    "source_type": "consented_pilot_recording",
    "collection_timestamp": "2026-08-15T18:42:00Z",
    "language_dialect": "hinglish_mumbai",
    "snr_db": 14.2,
    "pii_scrubbed": true,
    "verified_by_sme": "auditor_ops_04",
    "sha256": "4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c1d2e3f4a5b"
  }
  ```
