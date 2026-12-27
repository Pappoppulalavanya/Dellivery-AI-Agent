# Deployment Guide — Dellivery AI Delivery Recovery Agent

## Local Development

### 1. Backend
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
copy ..\.env.example .env   # Windows (or cp on macOS/Linux)
# Fill in TMS_API_KEY (create one via POST /v1/sandbox/tenants) and optional GEMINI_API_KEY
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend
```bash
cd frontend
npm install
npm run dev
# Opens http://localhost:5173 (proxies /api and /health to http://localhost:8000)
```

---

## Production Deployment

### Backend (Render / Railway / Fly.io / Cloud Run)
- **Root directory:** `backend`
- **Build command:** `pip install -r requirements.txt`
- **Start command:** `uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}`
- **Health check path:** `/health`
- **Persistent Database:** Attach a managed PostgreSQL database and set `DATABASE_URL=postgresql+psycopg://USER:PASS@HOST:5432/DBNAME`. Tables are auto-created on startup via SQLAlchemy `Base.metadata.create_all`; for controlled schema evolution, Alembic is included in `requirements.txt`.
- **Required Environment Variables:**
  - `DATABASE_URL` — PostgreSQL connection string (do **not** rely on ephemeral container SQLite in production).
  - `TMS_BASE_URL` — `https://d2fx6o52qv8n2b.cloudfront.net`
  - `TMS_API_KEY` — Your sandbox tenant bearer key (never commit to Git).
  - `ENABLE_EVAL_API` — **`false`** by default in production; set **`true`** **only** on the evaluation deployment so `/api/eval/conversations` and `/api/eval/conversations/{id}/messages` are enabled.
  - `LLM_PROVIDER` — `auto` (uses Gemini when `GEMINI_API_KEY` is provided, with deterministic fallback).
  - `GEMINI_API_KEY` — Optional Google Gemini API key.
  - `GEMINI_MODEL` — e.g. `gemini-2.0-flash`.
  - `CORS_ORIGINS` — Comma-separated deployed frontend origin(s), e.g. `https://your-app.vercel.app`.
  - `LOG_LEVEL` — `INFO`.

### Frontend (Vercel / Netlify / Cloudflare Pages)
- **Root directory:** `frontend`
- **Build command:** `npm run build`
- **Output directory:** `dist`
- **Environment variable:** `VITE_API_BASE_URL=https://your-backend-host` (no trailing slash). Never place `TMS_API_KEY` or `GEMINI_API_KEY` in frontend env vars.

---

## Database Migrations

For local SQLite development, `init_database()` runs `Base.metadata.create_all()` automatically on startup. For production PostgreSQL migrations:

```bash
cd backend
alembic init alembic  # (if adding incremental migrations beyond initial schema)
alembic revision --autogenerate -m "description"
alembic upgrade head
```

## Production Logging & Security Checklist

- Root logger attaches `RedactFilter` (`app/logging_utils.py`) to strip phone numbers, emails, and Aadhaar-like IDs.
- `httpx`/`httpcore` loggers are raised to `WARNING` so Authorization headers and request bodies are never emitted.
- `ENABLE_EVAL_API=false` returns `404` for `/api/eval/*` on non-evaluation deployments.
- Verify `GET /health` returns `{"status": "ok", ...}` after every deploy.
- Test the live evaluation endpoints only with a dedicated sandbox tenant key.
