# MediGrid AI Architecture

MediGrid AI separates presentation, gateway security, domain services, AI engines, and relational persistence:

- **`apps/web`**: Unified React 19 + TypeScript + Vite frontend consuming `@medigrid/shared-types` and `@medigrid/ui`.
- **`apps/api-gateway`**: FastAPI gateway enforcing PBKDF2/HMAC authentication, 6-role RBAC, `administrativeSafetyGuard`, rate limiting, security headers, and canonical error envelopes.
- **`services/healthcare-service` & `services/inventory-service`**: Domain services backed by `database/` (SQLAlchemy 2.0 + Alembic).
- **`services/ai-service` & `ai/`**: Isolated modules for forecasting, anomaly detection, SciPy HiGHS MILP optimization, 5-agent RAG, and non-mutating digital twin simulation.

For detailed diagrams and Phase 0 decisions, see [docs/ARCHITECTURE_PROPOSAL.md](docs/ARCHITECTURE_PROPOSAL.md).
