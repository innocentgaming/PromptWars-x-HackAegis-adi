# MediGrid AI

> **Intelligent Healthcare Operations & Emergency Response Network**  
> Combining the healthcare & emergency coordination of **MediLink CARE** with the supply-chain ML, MILP optimization, and digital-twin capabilities of **MediStock AI** in a clean modular monorepo.

*Core Principle: AI recommends. Authorized humans decide. All demonstration data is 100% synthetic.*

---

## Monorepo Structure

```
medigrid-ai/
  apps/
    web/                 # React 19 + TypeScript + Vite frontend
    api-gateway/         # FastAPI gateway (Auth, 6-role RBAC, safety guard, errors)
  services/
    healthcare-service/  # Hospitals, patients, emergencies, ambulances, blood bank
    inventory-service/   # Medicines, FEFO batches, suppliers
    ai-service/          # AI orchestration bridge
  packages/
    shared-types/        # Canonical TypeScript interfaces
    api-contracts/       # Canonical Pydantic v2 schemas & error envelopes
    ui/                  # Reusable accessible UI components
  ai/                    # Forecasting, anomaly detection, MILP, agents, digital twin
  database/              # SQLAlchemy 2.0 connection, models, Alembic migrations & seeds
  docs/                  # Phase 0 audit, architecture, API contracts & Phase 1 report
  tests/                 # Foundation & integration tests
```

## Quick Start

1. **Backend:**
   ```bash
   python -m venv .venv
   .venv/Scripts/activate
   pip install -r requirements.txt
   uvicorn apps.api-gateway.app.main:app --reload --port 8000
   ```
2. **Frontend:**
   ```bash
   cd apps/web
   npm install
   npm run dev
   ```

See [DEVELOPMENT.md](DEVELOPMENT.md), [ENVIRONMENT.md](ENVIRONMENT.md), and [API_OVERVIEW.md](API_OVERVIEW.md).
