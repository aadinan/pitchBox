# PitchBox Documentation Index (`Doc/`)

Welcome to the **PitchBox** documentation hub. Use the index below to find the right guide for your role or task.

---

## 1. User & Customer Setup Guides
| Document | Audience | Purpose |
| :--- | :--- | :--- |
| **[USER_MANUAL_AND_OPERATIONS_GUIDE.md](file:///c:/Users/moosa/ProjectDev/pitchBox/Doc/USER_MANUAL_AND_OPERATIONS_GUIDE.md)** | Players, Caretakers, Managers, Owners, HQ Admins | Complete step-by-step manual for using WhatsApp booking, Public Web Portal, Caretaker Desk PWA, Manager Console, Owner HQ, and PitchBox HQ. |
| **[CUSTOMER_ONBOARDING_AND_SETUP_GUIDE.md](file:///c:/Users/moosa/ProjectDev/pitchBox/Doc/CUSTOMER_ONBOARDING_AND_SETUP_GUIDE.md)** | Operators, DevOps, Onboarding Specialists | Venue onboarding checklist, VPS provisioning (`deploy/setup_vps.sh`), `.env` configuration, Meta WABA routing, Cashfree Easy Split, and R2 backups. |
| **[meta_cloud_api_registration_guide.md](file:///c:/Users/moosa/ProjectDev/pitchBox/Doc/meta_cloud_api_registration_guide.md)** | Operators, Developers | Step-by-step Meta Developer Portal & WhatsApp Cloud API registration guide. |

---

## 2. Core Architecture & Product Specs (v2.0.0)
| Document | Scope |
| :--- | :--- |
| **[SYSTEM_ARCHITECTURE_DOCUMENT.md](file:///c:/Users/moosa/ProjectDev/pitchBox/Doc/SYSTEM_ARCHITECTURE_DOCUMENT.md)** | Multi-tenant SaaS architecture, PostgreSQL 16 local socket concurrency (`FOR UPDATE SKIP LOCKED`), JWT RBAC, and PIL/Gemini/Jev pillars. |
| **[AI_PRODUCT_REQUIREMENTS_DOCUMENT.md](file:///c:/Users/moosa/ProjectDev/pitchBox/Doc/AI_PRODUCT_REQUIREMENTS_DOCUMENT.md)** | Product requirements, personas, ₹100/hr micro-advance & ₹20/hr platform fee model, and functional/non-functional specs. |
| **[DATA_FLOW_AND_INTERFACE_CONTRACTS.md](file:///c:/Users/moosa/ProjectDev/pitchBox/Doc/DATA_FLOW_AND_INTERFACE_CONTRACTS.md)** | OpenAPI 3.1 webhook schemas, SQL ledger/voucher models, and complete v2.0.0 Production API Endpoint Inventory. |
| **[END_TO_END_OPERATIONAL_AND_USER_WORKFLOW.md](file:///c:/Users/moosa/ProjectDev/pitchBox/Doc/END_TO_END_OPERATIONAL_AND_USER_WORKFLOW.md)** | End-to-end transaction sequence diagrams (WhatsApp/Web -> 10m Hold -> Cashfree Webhook -> Match Pass -> WebSocket sync). |

---

## 3. Operations, Security, CI/CD & Cost Models
| Document | Scope |
| :--- | :--- |
| **[CICD_AND_CONTINUOUS_EVALUATION_RUNBOOK.md](file:///c:/Users/moosa/ProjectDev/pitchBox/Doc/CICD_AND_CONTINUOUS_EVALUATION_RUNBOOK.md)** | Live 3-stage GitHub Actions pipeline (Ruff + Secret Scan, Backend Pytest, Frontend Vitest + Vite Build). |
| **[MODEL_OBSERVABILITY_AND_MONITORING_PLAN.md](file:///c:/Users/moosa/ProjectDev/pitchBox/Doc/MODEL_OBSERVABILITY_AND_MONITORING_PLAN.md)** | `ObservabilityMiddleware`, `/metrics`, PII masking, and append-only `booking_events` Trace & Funnel analytics. |
| **[AI_RISK_ASSESSMENT_AND_THREAT_MODEL.md](file:///c:/Users/moosa/ProjectDev/pitchBox/Doc/AI_RISK_ASSESSMENT_AND_THREAT_MODEL.md)** | STRIDE + OWASP LLM threat model and technical mitigations. |
| **[COST_AND_COMPUTE_ESTIMATION_MODEL.md](file:///c:/Users/moosa/ProjectDev/pitchBox/Doc/COST_AND_COMPUTE_ESTIMATION_MODEL.md)** | Token economics and VPS hardware sizing. |
| **[DYNAMIC_COST_AND_SCALING_MODEL.md](file:///c:/Users/moosa/ProjectDev/pitchBox/Doc/DYNAMIC_COST_AND_SCALING_MODEL.md)** | Dynamic scaling & cost projections (with interactive calculator `DYNAMIC_COST_AND_SCALING_CALCULATOR.html`). |
| **[DATA_GOVERNANCE_AND_PRIVACY_SPEC.md](file:///c:/Users/moosa/ProjectDev/pitchBox/Doc/DATA_GOVERNANCE_AND_PRIVACY_SPEC.md)** | Data privacy, retention, and compliance specifications. |
| **[DATA_INVENTORY_AND_DATASHEETS.md](file:///c:/Users/moosa/ProjectDev/pitchBox/Doc/DATA_INVENTORY_AND_DATASHEETS.md)** | Dataset inventory and model datasheets. |
| **[MODEL_SELECTION_AND_RATIONALE_SPEC.md](file:///c:/Users/moosa/ProjectDev/pitchBox/Doc/MODEL_SELECTION_AND_RATIONALE_SPEC.md)** | Model selection rationale (Gemini 1.5 Flash + Jev Triage). |
| **[RESPONSIBLE_AI_BIAS_AND_REGULATORY_READINESS.md](file:///c:/Users/moosa/ProjectDev/pitchBox/Doc/RESPONSIBLE_AI_BIAS_AND_REGULATORY_READINESS.md)** | Responsible AI and regulatory readiness. |
| **[SUCCESS_METRICS_AND_EVALUATION_FRAMEWORK.md](file:///c:/Users/moosa/ProjectDev/pitchBox/Doc/SUCCESS_METRICS_AND_EVALUATION_FRAMEWORK.md)** | KPIs and evaluation framework. |
| **[interactive_buttons_vs_whatsapp_flows_architecture.md](file:///c:/Users/moosa/ProjectDev/pitchBox/Doc/interactive_buttons_vs_whatsapp_flows_architecture.md)** | Trade-off analysis: WhatsApp Interactive Buttons/Lists vs Native Flows. |
| **[PitchBox Stage 1 Multi-Tenant SaaS & Google Cloud Architecture Plan.md](file:///c:/Users/moosa/ProjectDev/pitchBox/Doc/PitchBox%20Stage%201%20Multi-Tenant%20SaaS%20%26%20Google%20Cloud%20Architecture%20Plan.md)** | Multi-tenant SaaS & Google Cloud architecture plan. |
| **[TURFBOX_CRAWL_SPEC.md](file:///c:/Users/moosa/ProjectDev/pitchBox/Doc/TURFBOX_CRAWL_SPEC.md)** | TurfBox SaaS UI crawl & module specification. |
| **[PHASE_0_INITIALIZATION.md](file:///c:/Users/moosa/ProjectDev/pitchBox/Doc/PHASE_0_INITIALIZATION.md)** | Phase 0 initialization notes. |
