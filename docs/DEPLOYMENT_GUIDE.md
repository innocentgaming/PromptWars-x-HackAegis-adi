# MediGrid AI — Deployment Guide

**Version:** 1.0.0  
**Supported Providers:** Render / Railway / Fly.io (Backend & PostgreSQL), Vercel / Netlify / Nginx (Frontend), Docker Compose (Self-Hosted)

---

## 1. Environment Variables

Copy `.env.example` to `.env` (never commit `.env`):
- `APP_ENV`: `development` or `production`
- `AUTH_SECRET`: **Required >=32 chars in production** (validated by `scripts/validate_env.py`)
- `DATABASE_URL`: PostgreSQL URI in production (`postgresql+psycopg://...`), SQLite default in local dev
- `CORS_ORIGINS`: Explicit comma-separated frontend origins (wildcard `*` rejected in production)
- `GEMINI_API_KEY`: Optional Gemini API key for LLM synthesis (deterministic fallback works without it)
- `VITE_API_BASE_URL`: Public URL of the API Gateway for `apps/web`

---

## 2. Database Setup & Migrations

```bash
alembic -c database/alembic.ini upgrade head
python -m database.seeds.seed_data   # Idempotent synthetic demo data
```

---

## 3. Deploying with Docker Compose

```bash
docker compose up --build -d
```
Services started: `postgres:16-alpine` (healthy check), `redis:7-alpine`, `api-gateway` (`:8000`), and `web` (`:5173` -> Nginx `:80`).

---

## 4. Cloud Deployment (Render + Vercel)

- **Backend (Render Web Service):**
  - Build: `pip install -r requirements.txt && alembic -c database/alembic.ini upgrade head`
  - Start: `uvicorn apps.api-gateway.app.main:app --host 0.0.0.0 --port $PORT`
  - Health Check Path: `/health/db`
- **Frontend (Vercel):**
  - Root Directory: `apps/web`
  - Build Command: `npm run build`
  - Output Directory: `dist`
  - Env Var: `VITE_API_BASE_URL=https://<your-render-service>.onrender.com`

---

## 5. Health Checks, Logging, Troubleshooting & Rollback

- **Health Checks:** `GET /health` (liveness) and `GET /health/db` (DB readiness).
- **Logging:** Structured stdout logs with `X-Request-ID` correlation on every request; zero passwords/tokens logged.
- **Rollback:**
  - Code rollback: `git revert <commit>` or redeploy previous Docker image tag.
  - DB rollback: `alembic -c database/alembic.ini downgrade -1`.
