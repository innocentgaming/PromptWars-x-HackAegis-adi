# Phase 5 — Connected Command Center Architecture

**Project:** MediGrid AI

```mermaid
flowchart LR
    UI["/emergency/command-center (React 19 + TS)"] --> GW["API Gateway (RBAC, Idempotency, Safety Guard)"]
    GW --> CC["Command Center Service (services/command-center/service.py)"]
    CC --> HC["Healthcare Ops (10-State Lifecycle, Freshness, Ambulances, Blood)"]
    CC --> INV["Inventory Service (FEFO, Reservations: valid - reserved)"]
    CC -.->|"try/except graceful fallback"| AI["AI Service (Forecasting + MILP)"]
    CC --> APR["ApprovalRecordModel (Idempotent Human Decisions)"]
    CC --> AUD["AuditEventModel"]
```

- **Freshness Classification:** `CONFIRMED` (`verified` & `<=15m`), `REPORTED` (`reported` & `<=15m`), `STALE` (`>15m`), `UNKNOWN`.
- **Usable Stock:** `valid_non_expired_stock - reserved_units` computed atomically under `_RESERVE_LOCK`.
- **Resilience:** If AI forecasting or optimization raises an exception, core emergency workflows continue and return `ai_status: "unavailable"`.
