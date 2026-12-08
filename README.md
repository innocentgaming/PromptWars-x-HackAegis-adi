# MediGrid AI

### Intelligent Healthcare Operations & Emergency Response Network

> *"AI recommends. Authorized humans decide."*  
> Combining the real-time hospital, patient, ambulance, and blood-bank coordination of **MediLink CARE** with the ML forecasting, anomaly detection, SciPy HiGHS MILP optimization, and digital-twin intelligence of **MediStock AI**.

> **Synthetic Data Notice:** All hospitals, patients, appointments, ambulances, blood units, and medicine batches in this repository are **100% synthetic** for demonstration and testing purposes. No real patient health information (PHI) or clinical records are used.

---

## 1. Problem Statement & Proposed Solution

Healthcare networks frequently operate with disconnected systems for emergency dispatch, hospital bed capacity, and medicine/blood inventory—leading to blind admissions, late stockout detection, preventable expiry wastage, and manual coordination delays.

**MediGrid AI** unifies these workflows into a single, RBAC-governed platform where:
- Emergency requests immediately surface **hospital readiness freshness** (`CONFIRMED`, `REPORTED`, `STALE`, `UNKNOWN`) and **usable FEFO stock** (`valid_stock - reserved_units`).
- **ML Forecasting** (`Ridge`, `RandomForest`, `GradientBoosting`, `EWMA`, `MA-Baseline`) and **`IsolationForest`** anomaly signals predict stockouts before surges hit.
- **SciPy HiGHS MILP** computes constraint-verified inter-hospital transfers (`>=115%` donor safety stock, `>=7d` FEFO shelf life, `2–8°C` cold-chain compatibility) that **always require human approval**.

---

## 2. Core Features

- **6-Role RBAC & Security:** `system_admin`, `hospital_admin`, `doctor`, `emergency_coordinator`, `inventory_manager`, and `analyst` with PBKDF2-HMAC-SHA256 password hashing, token revocation on logout, organization isolation, and `GatewayHardeningMiddleware`.
- **Connected Emergency Command Center (`/emergency/command-center`):** 10-state backend-enforced lifecycle (`CREATED` → `COMPLETED`, `REJECTED`, `CANCELLED`, `ESCALATED`), FEFO stock reservations, and idempotent human approvals.
- **Healthcare Operations:** Hospitals, synthetic patients (paginated search), appointments, ambulances, and blood bank requests (requiring explicit human cross-match verification).
- **Inventory Intelligence & FEFO:** Multi-batch FEFO consumption, expiry alerts, transfer approvals, and immutable stock movement ledger.
- **5-Agent AI Orchestrator & 6-Scenario Digital Twin:** Tool-restricted, PHI-redacted agents with prompt-injection defense + strictly non-mutating What-If simulations (`HYPOTHETICAL SIMULATION`).

---

## 3. Architecture

```mermaid
flowchart TB
    User["Authorized Healthcare Staff (6 PRD Roles)"] --> Web["Unified Frontend (apps/web: React 19 + TS + Vite)"]
    Web --> GW["API Gateway (apps/api-gateway: FastAPI, PBKDF2/HMAC, RBAC, Safety Guard)"]
    GW --> CC["Command Center (services/command-center)"]
    CC --> HC["Healthcare Ops (services/healthcare-service)"]
    CC --> INV["Inventory & FEFO (services/inventory-service)"]
    CC --> AI["AI Service (services/ai-service -> ai/)"]
    HC --> DB[("SQLAlchemy 2.0 + Alembic (SQLite / PostgreSQL)")]
    INV --> DB
    AI --> DB
```

---

## 4. Technology Stack

- **Frontend:** React 19, TypeScript (strict mode), Vite 6, Vitest, Testing Library, Lucide Icons
- **Backend & Gateway:** Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, Uvicorn
- **AI & Optimization:** Scikit-learn (`Ridge`, `RandomForest`, `GradientBoosting`, `IsolationForest`), SciPy (`milp` HiGHS), NumPy, optional Gemini Flash (`GEMINI_API_KEY`)
- **Infrastructure & CI:** Docker, Docker Compose (PostgreSQL 16 + Redis 7 + Nginx), GitHub Actions, Ruff

---

## 5. Quick Start & Demo Instructions

### Local Development
```bash
# 1. Python environment & database migrations
python -m venv .venv
.venv/Scripts/activate          # Windows (or: source .venv/bin/activate)
pip install -r requirements.txt
alembic -c database/alembic.ini upgrade head

# 2. Start API Gateway (auto-seeds synthetic demo data)
uvicorn apps.api-gateway.app.main:app --reload --port 8000

# 3. Start Frontend (in a second terminal)
cd apps/web
npm install
npm run dev
```
Open `http://localhost:5173` and sign in with any synthetic demo role (e.g., `sysadmin`, `doctor`, `coordinator`, `inventory`, `analyst` — password: `medigrid-demo`).

### Docker Compose
```bash
docker compose up --build
```

---

## 6. Testing & Verification

```bash
# Backend lint, migrations, and full test suite (18 tests)
ruff check .
alembic -c database/alembic.ini upgrade head
pytest -v --cov=apps --cov=services --cov=ai --cov=database

# Frontend tests, strict TypeScript check, and production build
cd apps/web && npm test && npm run lint && npm run build
```

---

## 7. Security, Limitations & Attribution

- **Security & Privacy:** Never commit `.env` or real PHI. See [SECURITY.md](SECURITY.md) and [docs/SECURITY_AUDIT.md](docs/SECURITY_AUDIT.md).
- **Limitations:** Operational prototype (not a certified clinical system); default local mode uses SQLite + synthetic 30-day consumption history. See [docs/PHASE_4_AI_VALIDATION.md](docs/PHASE_4_AI_VALIDATION.md) and [docs/ISSUE_REGISTER.md](docs/ISSUE_REGISTER.md).
- **Credits & Attribution:** Consolidates and rebuilds capabilities from the author's prior repositories **MediLink CARE** (`FIT-FEST_2026_HACKATHON_medi`) and **MediStock AI** (`PromptWars-x-Technical-Community-University-Adi`) under the [MIT License](LICENSE).
