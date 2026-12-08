# MediGrid AI — Architecture Proposal

## 1. Architectural Overview

MediGrid AI unifies **Healthcare Operations** (MediLink CARE) and **Inventory & AI Intelligence** (MediStock AI) behind explicit service boundaries and a single TypeScript React frontend.

```mermaid
flowchart TB
    User["Authorized Healthcare Staff (6 PRD Roles)"] --> UI["Unified Frontend (React 19 + TypeScript + Vite)"]
    UI --> GW["API Gateway (Auth, 6-Role RBAC, Safety Guard, Rate Limit, Audit)"]
    GW --> OPS["Healthcare Operations Service (Hospitals, Patients, Appointments, Emergencies, Ambulances, Blood Bank)"]
    GW --> INV["Inventory Intelligence Service (Medicines, FEFO Batches, Suppliers, Stock Movements)"]
    GW --> AI["AI & Optimization Engine (ML Forecasting, IsolationForest, SciPy HiGHS MILP, 5-Agent RAG, Digital Twin)"]
    OPS --> DB[("PostgreSQL + Alembic Migrations")]
    INV --> DB
    AI --> DB
    AI --> CACHE[("Redis Cache (Optional)")]
```

---

## 2. Explicit Service Boundaries

1. **Unified Frontend (`frontend/`):**
   - React 19 + TypeScript + Vite + WCAG 2.2 AA accessible components.
   - Role-aware views for all 6 PRD roles (`system_admin`, `hospital_admin`, `doctor`, `emergency_coordinator`, `inventory_manager`, `analyst`).
2. **API Gateway:**
   - Centralizes JWT/HMAC authentication, RBAC enforcement, `administrativeSafetyGuard` (blocking diagnostic/prescriptive requests), CORS allowlisting, security headers, and sliding-window rate limiting.
3. **Healthcare Operations Service:**
   - Owns `Hospital` capacity (with `verified`/`reported`/`unknown` freshness), `Patient` (synthetic), `Appointment`, `EmergencyRequest`, `Ambulance`, and `BloodBankRequest` (requiring human cross-match).
4. **Inventory Intelligence Service:**
   - Owns `Medicine`, `InventoryBatch` (FEFO expiry tracking), `Supplier`, and atomic `StockMovement` ledger entries.
5. **AI Engine:**
   - **Forecasting:** `Ridge`, `RandomForestRegressor`, `GradientBoostingRegressor`, `EWMA` with 14-day holdout validation vs. naive baseline.
   - **Anomaly Detection:** `IsolationForest` investigation signals.
   - **Optimization:** SciPy HiGHS MILP solver enforcing donor safety stock, FEFO, and `2–8°C` cold-chain constraints.
   - **Multi-Agent Assistant:** 5 scoped agents (`Emergency Operations`, `Inventory Intelligence`, `Demand Forecasting`, `Resource Optimization`, `Reporting & Insights`) + RAG + optional Gemini Flash.
   - **What-If Simulator:** Executes strictly on deep-copied/isolated state; never mutates production records.
6. **Event Communication & Audit:**
   - Domain events (`EMERGENCY_DISPATCHED`, `CAPACITY_UPDATED`, `STOCK_CONSUMED`, `TRANSFER_APPROVED`) trigger forecast/MILP recalculation and append immutable entries to `AuditLog`.
7. **Deployment & Repo Constraints:**
   - Docker & Docker Compose ready; single `main` branch; `.gitignore` excludes `node_modules`, `.venv`, `dist`, and model binaries to stay well under **10 MB**.
