# PitchBox — Model Observability & Monitoring Plan

**Document Status:** Production-Ready Baseline  
**Version:** 2.0.0  
**Author:** Lead MLOps / Platform Reliability Engineer  
**Scope:** Operational Telemetry, Append-Only `booking_events` Traceability, Funnel Analytics, PII Masking  
**Target Environment:** FastAPI (`ObservabilityMiddleware`), PostgreSQL 16 (Local Socket), Prometheus `/metrics`, PitchBox HQ Trace & Funnel Tab  

---

## 1. Observability Architecture Overview

PitchBox monitors production AI and transactional workflows across three telemetry planes:
1. **Operational Telemetry:** `ObservabilityMiddleware` (`backend/app/core/logging.py`) injects `X-Correlation-ID` on every request, emits structured JSON logs via `PIIMaskingFormatter` (redacting phone numbers and UPI VPAs), and exposes Prometheus metrics at `/metrics`.
2. **Booking Event Traceability (`booking_events`):** Rollback-safe append-only `BookingEvent` records (`backend/app/services/event_logger.py`) track every booking lifecycle transition, WhatsApp webhook, Cashfree payment link/webhook, and error with sanitized payloads ($\le 1\text{ KB}$).
3. **HQ Funnel & Error Analytics:** PitchBox HQ (`SUPER_ADMIN`) queries `/api/v1/hq/events/trace/{booking_ref}`, `/api/v1/hq/events/funnel`, and `/api/v1/hq/events/errors` in real time.

```mermaid
flowchart TD
    subgraph Data_Collection ["1. Telemetry Ingestion"]
        API["FastAPI Webhook & Ingestion Layer<br/>(ObservabilityMiddleware + PIIMaskingFormatter)"]
        Gemini["Gemini 1.5 Flash Parser"]
        DB["PostgreSQL 16 (Local Socket)"]
        EventSvc["Rollback-Safe EventLogger"]
    end

    subgraph Metrics_Pipeline ["2. Metrics & Trace Storage"]
        Prometheus["Prometheus Endpoint (/metrics)"]
        BookingEvents[("booking_events Table<br/>(Append-Only Trace)")]
    end

    subgraph Visualization_Alerts ["3. Dashboards & HQ Console"]
        HQConsole["PitchBox HQ View<br/>(Trace & Funnel Tab)"]
        ErrorFeed["Error Feed (/api/v1/hq/events/errors)"]
    end

    API -->|prometheus_client| Prometheus
    API --> EventSvc
    Gemini -->|Inference Latency & Confidence| EventSvc
    DB -->|Slot & Payment Transitions| EventSvc
    EventSvc --> BookingEvents
    BookingEvents --> HQConsole
    BookingEvents --> ErrorFeed
```

---

## 2. Operational Telemetry & Infrastructure Metrics

Operational metrics are exposed via a `/metrics` Prometheus endpoint mounted on the FastAPI backend using `prometheus_fastapi_instrumentator`.

### 2.1 Latency SLIs & Distribution Tracking
- **`pitchbox_webhook_latency_seconds` (Histogram):** Elapsed time from receipt of Meta webhook to HTTP 200 acknowledgment.
  - *Target:* p50 $<20\text{ms}$, p95 $<40\text{ms}$, p99 $<80\text{ms}$.
- **`pitchbox_jev_triage_latency_seconds` (Histogram):** Time taken by the Jev classifier to categorize inbound text.
  - *Target:* p50 $<45\text{ms}$, p95 $<110\text{ms}$, p99 $<180\text{ms}$.
- **`pitchbox_gemini_inference_latency_seconds` (Histogram):** Time taken to stream audio to Gemini 1.5 Flash and receive structured JSON.
  - *Target:* p50 $<1,100\text{ms}$, p95 $<1,650\text{ms}$, p99 $<2,200\text{ms}$.
- **`pitchbox_pil_grid_render_latency_seconds` (Histogram):** Time to generate an $800 \times 600$ PNG schedule card.
  - *Target:* p50 $<18\text{ms}$, p95 $<28\text{ms}$, p99 $<45\text{ms}$.
- **`pitchbox_sqlite_lock_duration_seconds` (Histogram):** Duration of exclusive ACID slot reservation transactions.
  - *Target:* p50 $<2\text{ms}$, p95 $<5\text{ms}$, p99 $<12\text{ms}$.

### 2.2 Token Expenditure & Throughput Telemetry
- **`pitchbox_tokens_consumed_total` (Counter):** Total tokens categorized by `model="gemini-1.5-flash"` and `type="input"|"output"`.
- **`pitchbox_ai_cost_inr_cumulative` (Gauge):** Daily running cost calculated in Indian Rupees:
  $$\text{Cost}_{INR} = (\text{Tokens}_{in} \times 0.0000062) + (\text{Tokens}_{out} \times 0.0000250)$$
- **`pitchbox_requests_per_minute` (Gauge):** Traffic volume split across `deterministic_button` (80%), `text_query` (15%), and `audio_note` (5%).

### 2.3 System Health & Cache Efficiency
- **`pitchbox_pil_cache_hit_ratio` (Gauge):** Ratio of in-memory image cache hits to total schedule requests:
  $$\text{Hit Ratio} = \frac{\text{Hits}}{\text{Hits} + \text{Misses}} \ge 0.85$$
- **`pitchbox_sqlite_busy_errors_total` (Counter):** Number of times SQLite raised `sqlite3.OperationalError: database is locked`. Must remain 0 under normal concurrency.
- **`pitchbox_meta_api_errors_total` (Counter):** Downstream HTTP 4xx/5xx responses from the Meta Cloud Graph API.

---

## 3. Semantic & Quality Telemetry

Semantic telemetry detects hallucinations, prompt degradation, and model drift before they impact operations.

```
+---------------------------------------------------------------------------------------------------+
|                                  SEMANTIC & QUALITY TELEMETRY MATRIX                              |
+--------------------------+--------------------+------------------+--------------------------------+
| Metric Name              | Collection Source  | Target Threshold | Alerting Condition             |
+--------------------------+--------------------+------------------+--------------------------------+
| Extraction Error Rate    | Pydantic Validator | < 1.0%           | > 2.5% over 15-minute window   |
| Low-Confidence Rate      | Gemini Output      | < 3.0%           | > 6.0% (indicates audio noise) |
| Slot Collision Rate      | PostgreSQL 16 FSM  | < 0.2%           | > 1.0% (indicates lock slip)   |
| Prompt Bloat (Tokens)    | Session Context    | < 600 Tokens     | > 1,200 Tokens (Runaway loop)  |
| Semantic Topic Drift     | Unclassified Log   | Stable           | Emergence of unhandled clusters|
| Customer Frustration Rate| Sentiment Filter   | < 1.5%           | > 4.0% (Triggers Ops Review)   |
+--------------------------+--------------------+------------------+--------------------------------+
```

### 3.1 Hallucination Detection & Invariant Verification
- **Availability Invariant Check:** Every slot confirmed by the AI is cross-checked against PostgreSQL 16 inventory via `SELECT ... FOR UPDATE SKIP LOCKED` before the payment QR is dispatched.
  - If Gemini extracts a slot that is marked `BOOKED` or `HELD`, the backend increments `pitchbox_hallucination_intercept_total`.
  - An alert fires immediately if this counter increments $>0$ times in an hour.
- **Pricing Invariant Check:** The advance payment amount is hardcoded in Python (`amount = 10000`). If any model output attempts to set a custom advance amount, the parser raises an `InvariantViolationError` and halts the transaction.

### 3.2 Semantic Drift & Vocabulary Emergence
- **Query Clustering:** Every 24 hours, an async cron extracts the top 50 unclassified text queries (categorized by Jev as `UNKNOWN_AUDIO` or `SLOT_QUERY`).
- **Cluster Centroid Analysis:** Identifies emerging regional slang or seasonal events (e.g., *"monsoon turf offer"*, *"floodlight match"*, *"cricket tournament"*), alerting the Product Manager to update prompt few-shot examples.

---

## 4. Closed-Loop Feedback Ingestion & Monitoring Dashboards

PitchBox fuses explicit player ratings with implicit operational signals to evaluate platform satisfaction.

```mermaid
flowchart LR
    subgraph Feedback_Sources ["Customer & Ground Signals"]
        ExplicitRating["Explicit WhatsApp Rating<br/>('Rate Pitch & Booking: ⭐⭐⭐⭐⭐')"]
        HoldDrop["Implicit Funnel Drop<br/>(10m Hold Expires without Payment)"]
        CaretakerAction["Caretaker Override<br/>(Manual Slot Modification)"]
    end

    subgraph Feedback_Aggregator ["FastAPI Feedback Collector"]
        ScoreEngine["Satisfaction Scoring Engine<br/>(CSAT & Task Success Rate)"]
        DiscrepancyLog["Caretaker Discrepancy Index"]
    end

    subgraph Observability_Display ["SRE & Operations Dashboard"]
        GrafanaDash["Grafana Real-Time Panel<br/>• Real-Time CSAT: 4.85 / 5.0<br/>• Hold-to-Pay: 86.4%<br/>• Leakage Rate: 0.12%"]
    end

    ExplicitRating --> ScoreEngine
    HoldDrop --> ScoreEngine
    CaretakerAction --> DiscrepancyLog
    ScoreEngine --> GrafanaDash
    DiscrepancyLog --> GrafanaDash
```

### 4.1 Explicit Feedback Ingestion
- At the conclusion of each match (immediately following the Caretaker's ₹900 Soundbox settlement), the WhatsApp bot sends a feedback request:
  > *"Hope you had a great game at GreenPlay Arena! How was your booking experience today?"*  
  > `[⭐ 5 Stars]` `[⭐ 4 Stars]` `[⭐ 3 Stars or Below]`
- Tapping `[⭐ 3 Stars or Below]` prompts a follow-up list (`[Slow AI Response]`, `[Pitch Condition]`, `[Staff Issue]`). Ratings are recorded in the `feedback` table and displayed on the Owner Console.

### 4.2 Implicit Feedback Signals
- **Hold Abandonment Velocity:** If a captain abandons a hold at the dynamic QR screen, the system tracks the drop-off step. A sudden spike in drop-offs flags a payment gateway gateway outage or UPI bank switch failure.
- **Caretaker Override Tracking:** If a caretaker overrides a slot booked by Azd (e.g., changing pitch assignment), the action is logged as `CARETAKER_OVERRIDE` to detect physical ground conflicts.

---

## 5. Prometheus Alerting Rules Configuration

The following rules are configured in `alertmanager.yml`:

```yaml
groups:
  - name: pitchbox_production_alerts
    rules:
      - alert: HighGeminiInferenceLatency
        expr: histogram_quantile(0.95, rate(pitchbox_gemini_inference_latency_seconds_bucket[5m])) > 2.5
        for: 3m
        labels:
          severity: warning
        annotations:
          summary: "Gemini 1.5 Flash p95 latency exceeds 2.5 seconds"
          description: "Current p95 is {{ $value }}s. Investigate Google GenAI API health or network degradation."

      - alert: SQLiteLockContention
        expr: rate(pitchbox_sqlite_busy_errors_total[1m]) > 0
        for: 30s
        labels:
          severity: critical
        annotations:
          summary: "SQLite WAL lock contention detected"
          description: "Database is raising busy errors. Concurrency limit or long-running transaction active."

      - alert: HallucinatedSlotIntercept
        expr: increase(pitchbox_hallucination_intercept_total[1h]) > 0
        labels:
          severity: critical
        annotations:
          summary: "Model attempted to confirm an occupied slot"
          description: "Pydantic validator intercepted an occupied slot hold attempt. Verify inventory query logic."

      - alert: HighExtractionErrorRate
        expr: rate(pitchbox_extraction_errors_total[5m]) / rate(pitchbox_requests_total[5m]) > 0.05
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Extraction failure rate exceeds 5%"
          description: "Over 5% of incoming user messages are failing schema parsing. Trigger fallback circuit breaker."
```
