# MediGrid AI — Integration Matrix

Classification definitions:
- **REUSE:** Preserve logic/patterns with minimal adaptation.
- **REFACTOR:** Improve security, typing, or persistence before integrating.
- **REBUILD:** Create a clean, unified implementation.
- **CONNECT:** Integrate across service/API boundaries via events or REST.
- **DEFER:** Move to post-MVP release.
- **REMOVE:** Exclude if unsafe or redundant.

| Capability / Feature | Classification | Source Repository & Files | Rationale |
|---|---|---|---|
| **Unified Request State Machine** | **REFACTOR** | Repo A: `backend/src/engine/requestEngine.js` | Strong lifecycle transitions & terminal state guards; refactor from JSON store to transactional DB & align with 6 PRD roles. |
| **Administrative Safety Guard** | **REUSE** | Repo A: `backend/src/middleware/safety.js` | Essential guardrail preventing autonomous clinical diagnosis/prescription; enforce at API Gateway & AI Orchestrator. |
| **Hospital Bed & Blood Bank Ops** | **REFACTOR** | Repo A: `backend/src/routes/hospitals.js`, `requests.js` | Preserve atomic bed/blood unit updates; add explicit `verified`/`reported`/`unknown` freshness & human cross-match flag. |
| **Patient & Appointment Management** | **REFACTOR** | Repo A: `backend/src/routes/patients.js`, `appointments.js` | Preserve synthetic-data-only & search/cancel flows; migrate to relational schema with RBAC. |
| **Ambulance Tracking & Dispatch** | **REFACTOR** | Repo A: `backend/src/routes/ambulances.js`, `socket/index.js` | Preserve trip lifecycle & simulated GPS telemetry; **CONNECT** to Inventory Intelligence so ambulances route to hospitals with verified stock. |
| **ML Demand Forecasting** | **REUSE** | Repo B: `backend/app/services/forecasting.py` | Solid `Ridge`, `RandomForest`, `GradientBoosting`, `EWMA` + 14-day backtest; **CONNECT** with live emergency surge multipliers. |
| **Anomaly Detection** | **REUSE** | Repo B: `backend/app/services/anomaly.py` | `IsolationForest` consumption anomaly detection; label outputs explicitly as investigation signals, not proof of misconduct. |
| **MILP Redistribution Optimizer** | **REFACTOR** | Repo B: `backend/app/services/optimizer.py` | Strong SciPy HiGHS MILP solver with FEFO & cold-chain constraints; add `scipy` to `requirements.txt` and enforce human approval. |
| **FEFO & Expiry Intelligence** | **REUSE** | Repo B: `backend/app/services/expiry.py` | Accurate First-Expiry-First-Out batch ranking and expiry windowing. |
| **5-Agent AI & RAG Orchestrator** | **REFACTOR** | Repo B: `backend/app/services/agents.py`, `llm.py` | Align 5 agent names/scopes to PRD, enforce read-only/advisory boundaries and deterministic fallback when Gemini is unconfigured. |
| **What-If Digital Twin Simulator** | **REFACTOR** | Repo B: `backend/app/services/digital_twin.py`, `simulation.py` | Guarantee non-mutating execution on isolated state copies; label all outputs `HYPOTHETICAL SIMULATION`. |
| **Auth & 6-Role RBAC** | **REBUILD** | Repo A: `middleware/auth.js`, `rbac.js`; Repo B: `app/auth.py` | Unify conflicting 5-role and 3-role models into 6 PRD roles with `scrypt`/`PBKDF2` hashing, strict JWT/HMAC validation, and no hardcoded prod secrets. |
| **Persistence Layer** | **REBUILD** | Repo A: `db/data.json`; Repo B: `app/models.py`, `alembic/` | Unify Hospital & Facility entities into one PostgreSQL/SQLAlchemy schema with Alembic migrations. |
| **Unified Frontend UI** | **REBUILD** | Repo A: `frontend/src/views/*`; Repo B: `frontend/src/pages/*` | Consolidate React 18 JS and React 19 TS into one WCAG 2.2 AA TypeScript + Vite + React 19 application. |
| **CORS `*` + Credentials Config** | **REMOVE** | Repo A: `backend/src/server.js` | Unsafe CORS configuration; replace with explicit allowlist. |
| **External SMS / Twilio / Prod Push** | **DEFER** | N/A | Defer external telecom integrations to post-MVP; use in-app notifications & audit logs for MVP. |
