# Environment Configuration

Copy `.env.example` to `.env` for local overrides (never commit `.env`).

| Variable | Default | Description |
|---|---|---|
| `APP_NAME` | `MediGrid AI` | Application display name |
| `APP_ENV` | `development` | `development` or `production` |
| `LOG_LEVEL` | `INFO` | Logging verbosity |
| `DATABASE_URL` | `sqlite:///./medigrid_dev.db` | SQLAlchemy connection URI (SQLite or PostgreSQL) |
| `AUTH_SECRET` | *(ephemeral in dev)* | Signing secret; **required** in production |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated allowed origins |
| `RATE_LIMIT_PER_MINUTE` | `120` | Per-IP gateway rate limit |
| `GEMINI_API_KEY` | *(empty)* | Optional Gemini API key for AI synthesis |
| `VITE_API_BASE_URL` | `http://localhost:8000` | Gateway URL used by `apps/web` |
