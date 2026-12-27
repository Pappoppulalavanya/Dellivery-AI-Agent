# Architecture — Dellivery AI Delivery Recovery Agent

Single modular monolith: **React/TypeScript/Vite/Tailwind SPA** + **FastAPI backend** + **SQLite (local) / PostgreSQL (production)** + **async HTTPX TMS client** + **isolated AI NLU interface (Gemini `gemini-3.8-flash` with automatic deterministic fallback)**.

```mermaid
flowchart LR
    subgraph UI["Frontend (React + TypeScript + Tailwind)"]
        O["Overview & Savings"]
        S["Shipments Queue + Risk"]
        C["Simulated Pilot Chat + HITL"]
        L["Simulator & Evaluation Lab"]
        A["Audit Logs & Write Ledger"]
    end

    subgraph API["FastAPI Backend (Single Active Codepath)"]
        R["api/routes.py"]
        E["services/engine.py (State Machine)"]
        K["services/risk.py (RTO Risk Score)"]
        M["services/ledger.py (Idempotent Write Ledger)"]
        T["services/timeline.py (Audit Trail)"]
    end

    subgraph AI["AI Layer (Proposes JSON Only)"]
        G["agent/gemini.py (GeminiNlu + FallbackNlu)"]
        D["agent/nlu.py (EN/HI/Hinglish/TA Rules)"]
        P["pii.py (Phone/Email/ID/Address Redaction)"]
    end

    subgraph EXT["External Systems"]
        DB[("SQLite / PostgreSQL")]
        TMS["Dellivery Mock TMS API (30 req/min)"]
        LLM["Google Gemini API"]
    end

    UI <-->|"REST/JSON"| R
    R --> E
    R --> K
    R --> T
    E --> P --> G
    G -->|"JSON Understanding"| LLM
    G -.->|"Auto Fallback"| D
    E --> M
    M <-->|"Bearer + Idempotency-Key"| TMS
    E <--> DB
    M <--> DB
    T <--> DB
```

## Conversation & Idempotent Write Sequence

```mermaid
sequenceDiagram
    participant Cust as Customer / Eval Harness
    participant API as FastAPI (routes.py)
    participant NLU as Gemini / Fallback NLU
    participant Eng as RecoveryService (engine.py)
    participant Led as Write Ledger (ledger.py)
    participant TMS as Mock TMS API

    Cust->>API: POST /api/eval/conversations/{id}/messages
    API->>Eng: handle(db, conv_id, text)
    Eng->>NLU: understand(redacted_text, context)
    NLU-->>Eng: {language, intent, confidence, entities}
    Eng->>Eng: Safety overrides (STOP / abuse / discount) + rules (PIN / Sunday)
    alt Needs Confirmation
        Eng-->>Cust: Confirmation prompt (zero TMS writes)
    else Confirmed Action
        Eng->>Led: run(db, shipment, action, payload)
        Led->>TMS: POST /v1/shipments/{awb}/... (Idempotency-Key: op.id)
        opt Ambiguous timeout / 5xx
            Led->>TMS: GET /v1/shipments/{awb}
            Led->>Led: Reconcile before retrying with SAME key
        end
        TMS-->>Led: Confirmed status
        Led-->>Eng: Operation(succeeded)
        Eng-->>Cust: Customer-facing confirmation
    end
```

## Final Security & AI Flow

1. **No Plaintext Credential Storage:** `Conversation.eval_api_key` was removed from the database schema. Caller-supplied `tms_api_key` values on `POST /api/eval/conversations` live strictly in process memory (`app.state.eval_keys`), never persisted to SQLite/PostgreSQL, logged, or returned in responses.
2. **Constant-Time Operator Auth:** All mutating ops endpoints (`takeover`, `release`, `decision`, `messages?author=human`, `PATCH /brands/{id}`, `POST /sync`, `POST /demo/seed`, `POST /reminders/*`, `POST /eval/run`) enforce `X-Operator-Key` via `hmac.compare_digest` when `OPERATOR_API_KEY` is configured.
3. **Evaluation Endpoint Gating:** `/api/eval/conversations` and `/api/eval/conversations/{id}/messages` return `404` unless `ENABLE_EVAL_API=true`.
4. **Strict Structured AI Boundary:** `Understanding` uses `ConfigDict(extra="forbid")`, bounded `day_offset` (`0..3`), bounded `confidence` (`0..1`), digit-normalized `pincode` (`mode="before"`), and string length caps. The model can **never** call the TMS directly; `engine.py` enforces safety overrides (`opt_out`, `abusive`, `discount`), `needs_escalation` handoff to human ops, PIN/Sunday rules, and customer confirmation.
5. **Separated Impact Metrics & Residual Risk:** `metrics.py` separates **recovery actions booked** (`reattempt`, `address_update`, `prepaid`) from **verified delivered** (`tms_status == "DELIVERED"`). `risk.py` keeps realistic residual pending risk on booked actions (`18–60`) and adds aging (`24h+`/`48h+`) and escalation weights on open NDRs.
6. **PII Redaction & Structured JSON Logs:** `pii.py` redacts phones, emails, Aadhaar/PAN IDs, street addresses, and 6-digit PINs before Gemini prompts and inside `JsonFormatter` logs.

## Single Active Codepath (Duplicates Removed)

Obsolete earlier modules (`agent/service.py`, `agent/templates.py`, `services/brands.py`, `services/sync.py`, `tms/reconcile.py`, `schemas.py`, `eval_harness.py`) were removed so every route, test, and eval run executes the exact same production code:

- `backend/app/main.py` — app factory, CORS, DB init, `/health`
- `backend/app/api/routes.py` — REST API, simulator, audit log, eval lab, `/api/eval/*`, optional `X-Operator-Key` auth
- `backend/app/services/engine.py` — stateful workflow, safety overrides, low-confidence escalation, HITL approve/reject
- `backend/app/services/ledger.py` — persisted UUID `Idempotency-Key` write ledger + ambiguity reconciliation
- `backend/app/services/catalog.py` — brand seeding and shipment upsert
- `backend/app/services/risk.py` — deterministic Smart RTO Risk Score (0–100)
- `backend/app/services/timeline.py` & `metrics.py` — persistent event trail and DB-backed KPIs
- `backend/app/agent/` — `gemini.py`, `nlu.py`, `prompts.py`, `replies.py`, `schemas.py`
- `backend/app/tms/` — `client.py`, `limiter.py`, `errors.py`, `memory.py`
- `backend/app/eval/harness.py` — 300-sample evaluation harness
- `backend/app/pii.py` & `logging_utils.py` — structured JSON logging with phone/email/ID/address/PIN redaction
