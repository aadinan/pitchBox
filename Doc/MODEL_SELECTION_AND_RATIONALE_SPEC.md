# PitchBox — Model Selection & Rationale Specification

**Document Status:** Production-Ready Baseline  
**Version:** 1.0.0  
**Author:** Principal AI Systems Engineer & Cloud Solutions Architect  
**Scope:** Model Evaluation, Multimodal Audio Benchmarks, Routing Decision Tree, Fine-Tuning Roadmap  

---

## 1. Candidate Model Evaluation Matrix

To satisfy the requirements of Indian box cricket and football turf operations—specifically, decoding regional vernacular voice notes (Hinglish, Tamil-English, Malayalam) and enforcing strict JSON output under a **₹450/month VPS footprint**—we evaluated four model architectures:

```
+-----------------------------------------------------------------------------------------------------------------------------------------+
|                                                   MODEL CANDIDATE EVALUATION MATRIX                                                     |
+------------------------------+----------------------------+-----------------------------+-----------------------+-----------------------+
| Architectural Dimension      | Candidate A (Selected)     | Candidate B                 | Candidate C           | Candidate D           |
|                              | Gemini 1.5 Flash           | Self-Hosted Whisper + Llama | Deepgram + GPT-4o-mini| Fine-Tuned Local Stack|
+------------------------------+----------------------------+-----------------------------+-----------------------+-----------------------+
| **Model Category**           | Proprietary Multimodal LLM | Open-Weights Self-Hosted    | Commercial Two-Stage  | Domain-Specific LoRA  |
| **Components**               | Single-stage Gemini Flash  | Whisper-Large-v3 + Llama3.1 | Deepgram Nova-2 + Mini| Whisper-Small + Mistral|
| **Native Audio Ingestion**   | Yes (.ogg/Opus direct)     | No (Cascaded STT -> LLM)    | No (Cascaded STT->LLM)| No (Cascaded STT->LLM)|
| **End-to-End Audio Latency** | **1,100 ms – 1,650 ms**    | 2,400 ms – 3,800 ms         | 1,900 ms – 2,800 ms   | 2,100 ms – 3,200 ms   |
| **Vernacular Accents**       | High (Native Hinglish/Tamil)| Moderate (Whisper halluc.)  | Moderate-High         | High (on trained set) |
| **Context Window**           | **1,000,000 Tokens**       | 128,000 Tokens              | 128,000 Tokens        | 32,000 Tokens         |
| **Structured Output (JSON)** | Native JSON Mode (Pydantic)| Grammar Guided (Ollama/vLLM)| Strict JSON Schema    | Regex/Instructor      |
| **Cost per 1M Input Tokens** | **$0.075 (~₹6.20)**        | $0.00 (Self-hosted compute) | $0.150 (Deepgram + LLM| $0.00 (Compute bound) |
| **Cost per 1M Output Tokens**| **$0.300 (~₹25.00)**       | $0.00 (Self-hosted compute) | $0.600 (~₹50.00)      | $0.00 (Compute bound) |
| **Compute / Hosting Cost**   | **₹0.00 / mo (Serverless)**| ₹12,000/mo (Cloud A10G GPU) | ₹0.00 / mo (API fee)  | ₹8,500/mo (T4 GPU)    |
| **Licensing / Commercial**   | Commercial API             | Llama 3.1 Community License | Commercial API        | Apache 2.0            |
| **Memory Footprint on VPS**  | **< 10 MB (HTTP Client)**  | > 16 GB VRAM Required       | < 10 MB (HTTP Client) | > 10 GB VRAM Required |
+------------------------------+----------------------------+-----------------------------+-----------------------+-----------------------+
```

---

## 2. In-Depth Engineering Rationale

### 2.1 Why Candidate A (Gemini 1.5 Flash) is the Selected Production Engine
1. **Single-Stage Multimodal Audio Pipeline:**
   Traditional systems employ a cascaded pipeline: $\text{Audio} \xrightarrow{\text{STT (Whisper)}} \text{Transcript} \xrightarrow{\text{LLM (Llama)}} \text{JSON}$. This approach suffers from:
   - **Cascading Errors:** If the STT transcribes *"7s football slot"* as *"seven football slot"* or misinterprets regional slang (e.g., *"khali hai kya"* as *"kali hai kya"*), the downstream LLM fails to extract the proper slot entity.
   - **Compounding Latency:** STT execution takes $800\text{ms} - 1,400\text{ms}$, and LLM token decoding takes $700\text{ms} - 1,200\text{ms}$, pushing total latency well past $2.5\text{s}$.
   - **Direct Audio Streaming:** Gemini 1.5 Flash consumes raw `.ogg` audio bytes directly via the Google GenAI SDK. It perceives intonation, emphasis, and mixed linguistic cadence in a single autoregressive step, completing the extraction in $<1.5\text{s}$.
2. **Economic Viability on a ₹20 Platform Take Rate:**
   At ₹20 platform revenue per booking, server infrastructure and AI costs must remain strictly below ₹1.00 per transaction to sustain healthy gross margins ($>90\%$).
   - A typical audio note consumes ~800 tokens of input (audio spectrogram tokens) and emits ~80 tokens of JSON.
   - Cost per parse:
     $$\text{Cost} = (0.0008 \times \text{₹}6.20) + (0.00008 \times \text{₹}25.00) \approx \text{₹}0.005 + \text{₹}0.002 = \mathbf{\text{₹}0.007\text{ per booking attempt}}$$
   - Even with 3 conversational turns, the total inference cost is less than **₹0.025**, which is $<0.15\%$ of the platform's ₹20 take rate.
3. **Zero GPU Infrastructure Overhead:**
   Hosting Whisper Large-v3 alongside Llama 3.1 8B requires an NVIDIA A10G or L4 GPU (costing ₹12,000 to ₹18,000/month on AWS/GCP). This violates the core design constraint of running on a **₹450/month VPS**. Gemini 1.5 Flash runs completely serverless via HTTPS calls, consuming $<10\text{MB}$ of host RAM.

### 2.2 Rejection Analysis of Alternative Candidates
- **Candidate B (Self-Hosted Whisper + Llama 3.1):** Completely rejected due to prohibitive GPU hosting costs. Running local inference on CPU instances leads to catastrophic latency spikes ($>12\text{ seconds}$ per audio note).
- **Candidate C (Deepgram Nova-2 + GPT-4o-mini):** Effective at English transcription, but Deepgram’s Indian English and regional vernacular models struggle with colloquial Hinglish and Tamil-English code-switching without custom acoustic training. Cost is also $2.5\times$ higher than Gemini Flash due to separate STT billing ($0.0043/minute).
- **Candidate D (Fine-Tuned Whisper-Small + Mistral):** High upfront engineering cost, ongoing model maintenance, and still requires local GPU instances exceeding our hardware budget.

---

## 3. Dynamic Model Routing & Fallback Architecture

PitchBox implements an automated, multi-tiered routing topology to maximize availability, minimize cost, and ensure deterministic operational outcomes:

```mermaid
flowchart TD
    InboundMsg["Inbound Customer Message (WhatsApp)"] --> InputCheck{"Input Format?"}
    
    InputCheck -->|Button Click / List ID| DeterministicPath["Tier 0: Deterministic Router<br/>(Local Python Logic | 0ms | ₹0.00)"]
    InputCheck -->|Plain Text| JevGuard["Tier 1: Jev Fast Triage<br/>(<200ms | Guardrail Active)"]
    InputCheck -->|Voice Note (.ogg)| AudioStream["Tier 2: Gemini 1.5 Flash Audio Parser<br/>(<1,500ms | Structured JSON)"]
    
    JevGuard --> JevCheck{"Triage Classification"}
    JevCheck -->|DISCOUNT_ATTEMPT| DiscountReject["Static Rejection Template<br/>(No AI Tokens Used)"]
    JevCheck -->|FAQ_RULES| DirectPromptContext["Zero-DB Prompt Context<br/>(Direct Rules in Gemini Context)"]
    JevCheck -->|NEW_BOOKING / COMPLEX| GeminiText["Tier 2: Gemini 1.5 Flash (Text Mode)"]
    
    AudioStream --> AudioSuccess{"Parse Successful &<br/>Confidence >= 0.70?"}
    GeminiText --> TextSuccess{"Parse Successful?"}
    
    AudioSuccess -->|Yes| OutputValidator["Pydantic v2 Schema Validation"]
    TextSuccess -->|Yes| OutputValidator
    
    AudioSuccess -->|No / API 429 / Timeout| FallbackTier["Tier 3: Graceful Degradation Fallback"]
    TextSuccess -->|No / Error| FallbackTier
    
    FallbackTier --> FallbackAction["Send PIL 7-Day Grid +<br/>3 Interactive Selection Buttons<br/>([Today] [Tomorrow] [Pick Date])"]
    OutputValidator --> StateMachine["Execute PostgreSQL 16 Slot Hold"]
```

### 3.1 Routing Tier Definitions
- **Tier 0 (Deterministic Router - 80% Traffic):** Intercepts raw button postbacks (e.g., `btn_pay_slot_14`). Executes instantaneous SQL transitions. Zero AI token consumption.
- **Tier 1 (Jev Fast Triage):** Intercepts inbound text. Evaluates prompt injection, discount bargaining, or malicious commands in $<150\text{ms}$. If a discount attempt is identified, dispatches a standard polite refusal template.
- **Tier 2 (Gemini 1.5 Flash Primary Inference):** Direct multimodal parser extracting `sport`, `pitch_type`, `date`, `start_time`, and `duration_minutes`.
- **Tier 3 (Graceful Interactive Fallback):** If Gemini encounters rate limits (HTTP 429), timeouts ($>3,000\text{ms}$), or returns `confidence_score < 0.70`, the system automatically falls back to deterministic UI:
  - Generates the PIL 7-Day availability grid image.
  - Sends three interactive WhatsApp buttons (`[📅 Today]`, `[📅 Tomorrow]`, `[🗓️ Other Dates]`).
  - No user request is ever dropped or stalled due to upstream AI outages.

---

## 4. Fine-Tuning & Distillation Roadmap (Post-v1 Scale)

As transaction volume scales beyond 50,000 monthly bookings across 300+ turf venues, PitchBox will transition from zero-shot proprietary APIs to domain-distilled edge models:

1. **Dataset Accumulation & Curation (Phase 1):**
   - Automatically curate anonymized audio snippets where Gemini extraction matched user-confirmed booking parameters.
   - Assemble a domain-specific dataset of 25,000 paired vernacular audio clips featuring stadium acoustics, referee whistles, and localized turf terminology.
2. **Quantized Edge Model Distillation (Phase 2):**
   - Distill the structured extraction capability into a fine-tuned lightweight model (e.g., Gemma 2 2B or Whisper-Small + LoRA adapter).
   - Target deployment: Run quantized 4-bit edge inference directly on CPU via ONNX Runtime / `llama.cpp` on low-cost compute nodes, reducing LLM API dependencies to zero.
