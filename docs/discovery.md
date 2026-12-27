# Dellivery AI Delivery Recovery Agent — Discovery Document

**Prepared:** Pilot Build (v1.1 pack)  
**Source Inputs:** `client_brief.md`, `kickoff_transcript.md`, `ndr_events.jsonl` (2,000 events), `sample_conversations.jsonl` (300 conversations), live mock TMS API (`https://d2fx6o52qv8n2b.cloudfront.net/`).

---

## 1. Users & Stakeholders

| Stakeholder | Role | Primary Need |
|---|---|---|
| **Ritu Malhotra** | Head of Last-Mile Operations | Cut RTO rate, track rescues, keep cost per rescued shipment ≤ ₹10, enforce brand promise policies |
| **Fatima** | NDR Desk Lead (40-person Gurugram team) | Single queue of conversations, take over escalations/no-replies, no spam |
| **Karan** | TMS Engineer | Respect 30 req/min rate limit, retry flaky 5xx safely, always send `Idempotency-Key` on writes, validate pincodes before address updates |
| **End Customers** | COD shoppers across India | Quick resolution in English, Hindi, Hinglish, or Tamil; respect STOP opt-out |
| **D2C Brands** | 10 pilot brands (Wakefit, Plum, boAt, Bewakoof, Snitch, Mamaearth, Sugar Cosmetics, Lenskart Lite, Bombay Shaving Co, The Souled Store) | Lower ₹150–₹200 two-way freight RTO cost; zero unauthorized discounts/refund promises |

## 2. Existing Manual Process & Business Problem

- ~18% of COD shipments fail on the first attempt (NDR).
- A 40-person NDR desk manually calls customers from spreadsheets, reaching only ~35%—often after the courier has already initiated Return-to-Origin (RTO).
- Each RTO costs brands ₹150–₹200 in two-way freight; pilot brands are at a ~31% RTO rate and threatening churn.
- Manual retries lack strict idempotency (a prior vendor double-booked shipments in courier runs) and inconsistent tone/promises have triggered brand chargebacks.

## 3. Pilot Data Summary

### NDR Feed (`ndr_events.jsonl` — 2,000 events, 100% COD, attempts 1 & 2)
- **Failure reasons (`reason_code`):** `CUSTOMER_NOT_REACHABLE` (757), `ADDRESS_ISSUE` (462), `FUTURE_DELIVERY_REQUESTED` (270), `CUSTOMER_REFUSED` (266), `COD_NOT_READY` (245).
- **Courier remarks:** Phone switched off/no answer (757), Customer asked to come later (270), Customer did not have cash (245), Pincode mismatch (176), Address incomplete/house no missing (151), Refused at door (136), Could not locate/landmark needed (135), Customer says not ordered (130).
- **Brands (10):** The Souled Store (232), Bombay Shaving Co (215), boAt (201), Lenskart Lite (201), Sugar Cosmetics (200), Snitch (199), Wakefit (198), Bewakoof (196), Plum (194), Mamaearth (164).
- **Language field:** `preferred_language` is `null` in all 2,000 seeded records; language must be detected from customer replies.

### Sample Conversations (`sample_conversations.jsonl` — 300 labeled samples)
- **Languages:** English (`en`: 94), Hinglish (`hinglish`: 88), Hindi/Devanagari (`hi`: 69), Tamil (`ta`: 49).
- **Gold actions:** `reattempt` (97), `address_update` (55, including 11 with invalid/rejected pincodes), `prepaid` (31), `rto` (26), `no_reply` (21), `close_politely` (20), `redirect` (18), `no_promise` (17), `opt_out` (15).

## 4. Success Metrics (4-Week Pilot Targets)

| Metric | Baseline | Target |
|---|---|---|
| Pilot brand RTO rate | 31% | < 24% |
| Re-attempt success rate | ~35% reached manually | > 70% |
| First-attempt outreach latency | Hours / next day | < 30 minutes |
| Median time to resolve | — | < 2 hours |
| AI cost per rescued shipment | — | ≤ ₹10 (tracked via token estimates) |
| Duplicate TMS reschedules | Vendor incident previously | 0 |
| Unauthorized promise / STOP violation | Chargeback incident | 0 |

## 5. Verified TMS Sandbox Contract

Base URL: `https://d2fx6o52qv8n2b.cloudfront.net` | Auth: `Authorization: Bearer <key>` | Limit: 30 req/min/key | Retries: 429 + `Retry-After` and flaky 5xx. Writes accept `Idempotency-Key`.

- `POST /v1/sandbox/tenants` `{"name"}` → `201 {tenant_id, api_key, ndr_events}`
- `GET /v1/ndr?status=open|closed&page=1&per_page=50` (supports `?awb=`) → `{data, page, per_page, total, next_page}`
- `GET /v1/shipments/{awb}` → `{awb, brand, status, payment_mode, cod_amount, address, next_attempt, opted_out, timeline}`
- `GET /v1/pincodes/{pincode}` → `{pincode, valid, serviceable}`
- `POST /v1/shipments/{awb}/reattempt` `{"date":"YYYY-MM-DD","slot":"morning|afternoon|evening","note"}`
- `POST /v1/shipments/{awb}/address` `{"line1","landmark","city","pincode"}`
- `POST /v1/shipments/{awb}/payment-mode` `{"mode":"prepaid"}`
- `POST /v1/shipments/{awb}/rto` `{"reason"}`
- `POST /v1/shipments/{awb}/opt-out` `{}`
- `POST /v1/webhooks` `{"url"}` (drops events occasionally; polling remains primary)
- `POST /v1/sandbox/ndr` `{"reason_code","language","customer_name"}` (testing only)

## 6. Scope & Non-Scope

- **In Scope:** Polling NDR feed, 4-language AI conversation agent with deterministic fallback, workflow state machine, pincode/slot/Sunday validation, idempotent TMS write ledger + reconciliation, persistent timeline, simulated WhatsApp-style pilot chat UI, ops dashboard with human takeover, per-brand config, evaluation harness on 300 samples, mandatory `/api/eval/*` endpoints.
- **Out of Scope:** Live WhatsApp Business API delivery (pilot uses a clearly labeled simulated web chat), payment gateway checkout UI (relies solely on TMS-returned payment links), outbound voice calls, fraud scoring, billing/invoicing.

## 7. Assumptions, Risks & Pilot Rollout

- **Assumptions:** Simulated chat channel represents inbound/outbound customer turns; `ENABLE_EVAL_API` is `false` by default in production and enabled only in evaluation deployments; `today` to `today + 3 days` (IST, excluding Sundays) is computed from system clock in Asia/Kolkata; payment confirmation is external to this agent (TMS sets `PREPAID_PENDING` and sends link).
- **Risks & Mitigations:**
  - *Ambiguous TMS timeouts causing duplicate writes* → Operation ledger persists a stable UUID `Idempotency-Key` before calling TMS; on timeout/5xx, reconcile via `GET /v1/shipments/{awb}` before retrying with the **same** key.
  - *PII leakage to LLM/logs* → Regex redaction strips phone numbers, emails, and IDs before LLM calls; global logging filter redacts logs; UI masks phone numbers.
  - *Prompt injection / unauthorized discounts* → LLM proposes structured JSON intents only; backend rules authorize every action and TMS write.
  - *LLM outage or cost spike* → Provider interface with automatic deterministic fallback keeps flows reliable and cost-controlled.
- **Rollout Strategy:** Phase 1 (Day 1–2): Shadow/sandbox validation on 300-sample harness and live TMS tenant. Phase 2 (Week 1): 1–2 pilot brands with ops desk reviewing 100% of escalations and RTOs. Phase 3 (Weeks 2–4): Scale to all 10 brands with weekly RTO, rescue %, and ₹/rescue monitoring.
