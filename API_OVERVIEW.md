# API Overview

Base URL: `http://localhost:8000`

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/health` | Public | Gateway liveness probe |
| `GET` | `/health/db` | Public | Database connectivity readiness probe |
| `POST` | `/api/v1/auth/session` | Public | Issue signed token for a PRD role |
| `GET` | `/api/v1/hospitals` | Bearer | List registered hospitals & bed readiness |
| `GET` | `/api/v1/patients` | RBAC | List synthetic patients |
| `GET` | `/api/v1/inventory/batches` | Bearer | List FEFO-sorted inventory batches |
| `GET` | `/api/v1/ai/status` | Bearer | Check AI module readiness |

All errors return `{ "error": { "code", "message", "request_id", "timestamp" } }`. See [docs/API_CONTRACTS_DRAFT.md](docs/API_CONTRACTS_DRAFT.md).
