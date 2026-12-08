# Phase 0 — Complete Source Repository Audit

**Target New Project:** MediGrid AI — Intelligent Healthcare Operations & Emergency Response Network  
**Audit Date:** 2026-12-08  
**Source Repository A:** `https://github.com/innocentgaming/FIT-FEST_2026_HACKATHON_medi` (**MediLink CARE**)  
**Source Repository B:** `https://github.com/innocentgaming/PromptWars-x-Technical-Community-University-Adi` (**MediStock AI**)

---

## 1. Repository A Inspection — MediLink CARE

- **Stack:** Node.js (CommonJS Express `4.21.2`, Socket.IO `4.8.1`, `bcryptjs`, `jsonwebtoken`), React `18.3.1` + Vite `6.1.0` + `leaflet` `1.9.4`.
- **Backend Architecture (`backend/src/`):**
  - Entry: `server.js` mounting 9 route modules (`auth`, `hospitals`, `appointments`, `ambulances`, `requests`, `admin`, `doctor`, `patients`, `notifications`).
  - Core Engine: `engine/requestEngine.js` (unified state machine for `PATIENT_ADMISSION`, `HOSPITAL_TRANSFER`, `BLOOD_REQUEST`, `EQUIPMENT_REQUEST`, `AMBULANCE_REQUEST`).
  - Persistence: File-backed JSON store (`db/store.js`, `db/data.json`) — single-process, no relational ACID transactions or migrations.
  - Auth & RBAC: JWT + `bcryptjs`; 5 roles (`PATIENT`, `HOSPITAL`, `AMBULANCE`, `ADMIN`, `SYSTEM_DOCTOR`).
  - Safety Guard: `middleware/safety.js` (`administrativeSafetyGuard`) blocks diagnostic/prescriptive terms (`diagnose`, `prescribe`, `prognosis`, `dosage recommendation`) and enforces administrative-coordination-only scope.
- **Frontend Architecture (`frontend/src/`):**
  - 5 role portals (`PatientDashboard`, `HospitalDashboard`, `AmbulanceDashboard`, `AdminDashboard`, `DoctorDashboard`), contexts (`AuthContext`, `EmergencyContext`, `SocketContext`, `ThemeContext`), `LiveMap.jsx` (Leaflet).
- **Verified Execution Results (Scratch Clone):**
  - `npm install` in `backend/` succeeded.
  - Executed all 10 `backend/test/*.test.js` files directly with `node`:
    - `ambulance-tracking.test.js`: **22 Passed, 0 Failed**
    - `api.test.js`: **9 Passed, 2 Failed** (`TypeError: Cannot read properties of undefined (reading 'id')` at `api.test.js:123:44`)
    - `appointments.test.js`: **14 Passed, 0 Failed**
    - `auth-rbac.test.js`: **24 Passed, 0 Failed**
    - `emergency-mode.test.js`: **16 Passed, 0 Failed**
    - `escalation.test.js`: **43 Passed, 0 Failed**
    - `hospital-resources-blood.test.js`: **22 Passed, 0 Failed**
    - `qa-e2e-audit.test.js`: **53 Passed, 0 Failed**
    - `security-hardening.test.js`: **19 Passed, 2 Failed**
    - `unified-request-engine.test.js`: **46 Passed, 0 Failed**
    - **Observed Total:** **268 Passed, 4 Failed** (differs from README badge claiming `279 passed`).
- **Known Limitations:**
  - CORS in `server.js` defaults `ALLOWED_ORIGINS` to `'*'` while setting `credentials: true` (invalid/unsafe CORS combination).
  - JSON file persistence (`data.json`) does not scale across workers or support concurrent SQL transactions.
  - No medicine batch/FEFO inventory, demand forecasting, or supply optimization.

---

## 2. Repository B Inspection — MediStock AI

- **Stack:** Python (`FastAPI`, `SQLAlchemy 2.0`, `Alembic`, `Pydantic v2`, `PyJWT`, `scikit-learn`, `pandas`, `numpy`, `scipy`, `redis`), React `19.3.1` + TypeScript `~7.0.2` + Vite `8.4.0` + Tailwind CSS `4.3.5` + `recharts` + `framer-motion`.
- **Backend Architecture (`backend/app/`):**
  - Entry: `backend/main.py` mounting 11 routers (`auth`, `dashboard`, `facilities`, `inventory`, `expiry`, `forecasts`, `redistribution`, `procurement`, `alerts_reports_settings`, `ai`, `advanced`).
  - Database: SQLAlchemy models (`HealthcareFacility`, `Supplier`, `Medicine`, `Inventory`, `MedicineBatch`, `ConsumptionHistory`, `PurchaseOrder`, `RedistributionProposal`, `TransferRecord`, `Alert`, `Forecast`, `User`, `AuditLog`) with Alembic migrations (`alembic/versions/bd584e1228cd_initial_schema.py`).
  - Auth & RBAC: `scrypt` password hashing + `PyJWT` (`HS256`) with 3 roles (`Admin`, `FacilityManager`, `Viewer`).
  - AI & Optimization Services (`backend/app/services/`):
    - `forecasting.py`: Backtests `Ridge`, `RandomForestRegressor`, `GradientBoostingRegressor`, `EWMA`, and Moving Average over 14-day holdout windows.
    - `anomaly.py`: `IsolationForest` consumption anomaly detection.
    - `optimizer.py`: `scipy.optimize.milp` (HiGHS) multi-facility redistribution minimizing shortage/cost while enforcing donor safety stock, FEFO (`expiry.py`), and cold-chain constraints.
    - `agents.py` & `decision_ai.py`: 5-agent orchestrator + deterministic RAG + optional Gemini Flash (`llm.py`).
    - `digital_twin.py` & `simulation.py`: Network digital twin & scenario simulation.
- **Verified Execution Results (Scratch Clone):**
  - **Dependency Gap Discovered:** `backend/app/services/optimizer.py` imports `scipy.optimize` (`Bounds`, `LinearConstraint`, `milp`), **but `scipy` is omitted from `backend/requirements.txt`**.
  - `sqlalchemy`, `pandas`, `pyjwt`, and `pydantic-settings` were not installed in the audit environment, so Repo B's `pytest` and `vitest` suites were **not executed** during Phase 0 and remain unverified beyond static inspection.
- **Known Limitations:**
  - `config.py` ships a hardcoded fallback `JWT_SECRET_KEY = "dev-only-change-in-production-medistock-secret-key-2026"`.
  - No patient records, appointments, ambulance GPS tracking, blood bank workflows, or emergency surge coupling.

---

## 3. Cross-Repository Integration Conflicts

1. **Language & Runtime Split:** Node.js/Express (Repo A) vs. Python/FastAPI (Repo B).
2. **Persistence Mismatch:** JSON file store (`data.json`) vs. SQLAlchemy + Alembic (SQLite/PostgreSQL).
3. **Role Taxonomy Conflict:** Repo A has 5 roles (`PATIENT`, `HOSPITAL`, `AMBULANCE`, `ADMIN`, `SYSTEM_DOCTOR`); Repo B has 3 roles (`Admin`, `FacilityManager`, `Viewer`); MediGrid PRD requires **6 roles** (`system_admin`, `hospital_admin`, `doctor`, `emergency_coordinator`, `inventory_manager`, `analyst`).
4. **Facility Entity Conflict:** Repo A `Hospital` tracks beds/blood bank/ambulances; Repo B `HealthcareFacility` tracks supply-chain coordinates, cold-chain capacity, and medicine inventory.
5. **Frontend Stack Split:** React 18 JS + Leaflet (Repo A) vs. React 19 TS + Tailwind + Recharts (Repo B).
6. **Simulation Mutation Risk:** Simulations must never mutate live operational tables; must execute on isolated copies or read-only projections.
