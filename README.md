# MediGrid AI

> **Intelligent Healthcare Operations. Connected Emergency Response.**  
> Built for **PromptWars x HackAegis** by combining the real-time healthcare coordination of **MediLink CARE** with the AI supply-chain intelligence of **MediStock AI**.

*Core Principle: AI recommends. Authorized humans decide. All facility, patient, inventory, and ambulance records in this repository are 100% synthetic for demonstration purposes.*

---

## Implemented Modules (PRD v1.0)

1. **Authentication & 6-Role RBAC:** PBKDF2-HMAC-SHA256 password hashing, HMAC-SHA256 signed tokens, and backend-enforced permissions for `system_admin`, `hospital_admin`, `doctor`, `emergency_coordinator`, `inventory_manager`, and `analyst`.
2. **Unified Dashboard & Regional Digital Twin:** Live KPIs computed from application data, interactive SVG hospital/ambulance/MILP map, and tamper-evident audit trail.
3. **Hospital Network & Freshness:** Hospital registration, bed capacity updates, and explicit `verified` / `reported` / `unknown` availability freshness indicators.
4. **Synthetic Patient & Appointment Management:** Patient registration, search/filter, appointment scheduling, and cancellation.
5. **Emergency, Ambulance & Blood Bank Coordination:** Surge-aware hospital matching (open beds + verified critical stock) and blood requests requiring explicit human cross-match verification.
6. **Medicine Inventory, ML Forecasting & Anomaly Detection:** FEFO batch tracking, `Ridge + RandomForest + GradientBoosting + EWMA` forecasting with naive baseline `MAE` comparison, and `IsolationForest` investigation signals.
7. **SciPy HiGHS MILP Optimization & Non-Mutating What-If Simulator:** Cold-chain (`2–8°C`) and FEFO-constrained transfers with human approval, plus isolated What-If simulations that never modify production data.
8. **5-Agent Operational AI Assistant:** Failure-isolated 5-agent orchestrator with deterministic RAG protocols and optional Gemini Flash synthesis (`GEMINI_API_KEY`).

---

## Quick Start

### 1. Backend (FastAPI + SciPy + Scikit-Learn)
```bash
cd backend
python -m venv .venv
.venv/Scripts/activate   # Windows (or source .venv/bin/activate on Linux/Mac)
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend (React + TypeScript + Vite)
```bash
cd frontend
npm install
npm run dev
```

### 3. Run Tests & Checks
```bash
backend/.venv/Scripts/python.exe -m pytest backend/tests -v --cov=backend/app
backend/.venv/Scripts/ruff.exe check backend
cd frontend && npm test && npm run lint && npm run build
```
