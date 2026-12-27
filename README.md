# Dellivery AI Delivery Recovery Agent

An AI-powered COD non-delivery (NDR) recovery platform for Dellivery. It connects to the documented Dellivery mock TMS API, communicates in **English, Hindi, Hinglish, and Tamil** via a simulated pilot chat channel, validates actions with backend-enforced safety and business rules, writes outcomes idempotently back to the TMS, and gives operations teams a full dashboard with human takeover, HITL approvals, RTO risk prioritization, and audit logs.

## Architecture

```mermaid
flowchart LR
    TMS["Mock TMS API<br/>(30 req/min, Idempotency-Key)"] <-->|"Sync & Reconcile"| BE["FastAPI Backend<br/>(engine.py + ledger.py)"]
    BE <--> DB[("SQLite / PostgreSQL")]
    BE -->|"PII-Masked Prompt"| AI["Gemini 3.8 Flash<br/>(auto fallback → rules-v1)"]
    BE <--> FE["React + TypeScript<br/>Operations Dashboard"]
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for the detailed sequence diagram and module map.

## Key Features

- **Idempotent TMS Client & Write Ledger:** Paginated NDR polling, 30 req/min sliding-window limiter, exponential backoff + jitter on `429`/`5xx`, persisted UUID `Idempotency-Key`, and `GET /v1/shipments/{awb}` ambiguity reconciliation on timeouts.
- **Multilingual AI Recovery Agent:** Supports `en`, `hi`, `hinglish`, `ta` across 8+ intents (`slot`, `address`, `available_yes`, `refuse`, `not_ordered`, `cancel_order`, `contact_later`, `opt_out`, `prepaid`, `discount`, `abusive`, `off_topic`). Uses Gemini (`gemini-3.8-flash`) with deterministic fallback, confidence scoring, and low-confidence auto-escalation.
- **Backend-Enforced Safety:** Phone/email/ID/address/PIN redaction (`pii.py`) before logs & LLM prompts, structured JSON logging, immediate `STOP` opt-out blocking reminders, abuse polite-close, hard ban on discount/refund promises, IST delivery window (today to +3 days, no Sundays), and confirmation before every TMS write.
- **Operations Dashboard & Differentiators:**
  - **Overview:** DB-backed KPIs, breakdowns, TMS ledger status, Smart RTO Risk Priority, AI Confidence summary, and interactive **Freight Savings Calculator** (₹150–₹200 × verified rescued shipments).
  - **Shipments Queue:** Search + 5 filters, masked phones, RTO risk badges, and AI confidence column.
  - **Simulated Pilot Chat:** WhatsApp-style chat (clearly labelled simulated pilot channel), quick replies, 1-reminder cap, **Human Takeover / Release**, manual ops reply, and **HITL Approve / Reject** buttons.
  - **Simulator & Evaluation Lab:** Dry-run multilingual tester with PII-masked prompt preview + live 100/300-sample evaluation runner.
  - **Audit & Safety Logs** + **Write Ledger** + **Brand Configuration** (global safety rules locked).
- **Mandatory Evaluation Endpoints (`ENABLE_EVAL_API=true`):**
  - `POST /api/eval/conversations` `{awb, tms_api_key}` → `{conversation_id, messages: [{text}]}`
  - `POST /api/eval/conversations/{id}/messages` `{text}` → `{messages: [{text}]}`
  - Disabled (`404`) by default when `ENABLE_EVAL_API=false`.

## Verified Metrics

- **Backend pytest suite (`backend/tests/`):** **54 tests passed** in `8.66s` covering TMS pagination/rate-limit/retry/idempotency, lost-response reconciliation, all recovery workflows (`en`, `hi`, `hinglish`, `ta`), **local address extraction before PII redaction**, **immediate AI escalation on unclear/risky turns**, **missing confidence preserved as `None` and `language_confident` defaulting to `False`**, **production fail-closed operator auth (`ENVIRONMENT=production`)**, **independent entity extraction accuracy**, **mocked Gemini SDK tests**, **18+ unseen multilingual NLU cases**, **separated recovery vs verified delivery metrics**, **simulator AI-vs-rules comparison**, **audit logs**, and both `/api/eval/*` contracts.
- **300-sample evaluation harness (`app.eval.harness`, deterministic `rules-v1`):**
  - Outcome accuracy: **300 / 300 (100.0%)**
  - Completion rate: **300 / 300 (100.0%)**
  - Language & script match: **272 / 272 (100.0%)**
  - Invalid action attempts: **0**
  - Rescued / booked in eval: **183** (`₹0.0235` labelled Gemini Flash-style estimate/action; ₹0.00 actual cost for deterministic provider)
- **Frontend (`frontend/`):** `npm test` (**2 passed**) and `npm run build` succeeds cleanly with operator `X-Operator-Key` auth input, **AI vs Deterministic** Simulator comparison, and separated **Recovery Actions Booked vs Verified Delivered** savings metrics.

## Quick Start

### 1. Backend
```bash
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1   # Windows (or source .venv/bin/activate)
pip install -r requirements.txt
copy ..\.env.example .env      # Fill in TMS_API_KEY and optional GEMINI_API_KEY
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend
```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Click **Load Pilot Demo Data** (offline pack) or **Sync TMS Sandbox** (live tenant NDRs).

## Deployment

- **Backend:** Use [backend/Dockerfile](backend/Dockerfile) or [render.yaml](render.yaml) (Render Blueprint with managed PostgreSQL). Set `ENABLE_EVAL_API=true` **only** on your evaluation deployment.
- **Frontend:** Deploy `frontend/` on Vercel ([frontend/vercel.json](frontend/vercel.json) included for SPA rewrites) with `VITE_API_BASE_URL=https://your-backend-url`.
- Full guide: [docs/deployment.md](docs/deployment.md).

## 20-Minute Walkthrough Script (Demo Guide)

1. **0:00–2:00 — Problem & Discovery:** Explain 18% COD NDRs, ₹150–₹200 RTO cost, 35% manual reach, and show [docs/discovery.md](docs/discovery.md).
2. **2:00–5:00 — Architecture & Safety:** Walk through the Mermaid diagram in [ARCHITECTURE.md](ARCHITECTURE.md) — emphasize *"AI proposes JSON, backend enforces rules & ledger."*
3. **5:00–10:00 — Live Dashboard & Chat Demo:** Load data on **Overview**, filter **Shipments** by high RTO risk, open **Pilot Chat**, test Hinglish reschedule + confirmation, invalid 5-digit PIN vs unserviceable PIN (`999999`), `STOP` opt-out, discount block, and **Take Over → Release**.
4. **10:00–13:00 — Differentiators:** Open **Simulator & Eval** to live-test Hindi/Tamil/PII redaction preview (zero TMS writes) and run the 300-sample **Evaluation Lab**.
5. **13:00–16:00 — Reliability & Idempotency:** Show **Write Ledger** (UUID `Idempotency-Key`), **Audit & Safety Logs**, and explain lost-response reconciliation in `ledger.py`.
6. **16:00–20:00 — Eval API, Deployment & Q&A:** Show `GET /api/health`, `/api/eval/*` contract gated by `ENABLE_EVAL_API`, pytest results, and deployment setup.

## Documentation

- [docs/discovery.md](docs/discovery.md) — Business problem, data audit, KPIs, scope, and rollout plan.
- [ARCHITECTURE.md](ARCHITECTURE.md) — System & sequence diagrams and active module map.
- [docs/deployment.md](docs/deployment.md) — Local & production deployment and security checklist.
- [.env.example](.env.example) — Safe environment variable template (never commit real keys).
