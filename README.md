# AegisMed AI

> **Unified Healthcare Emergency Coordination & Predictive Supply-Chain Shield**  
> Built for **PromptWars x HackAegis** by combining the real-time emergency & hospital coordination of **MediLink CARE** with the ML stockout intelligence, SciPy HiGHS MILP redistribution, and 5-agent orchestrator of **MediStock AI**.

*Synthetic Data Notice: All facility, inventory, batch, ambulance, and patient records in this repository are 100% synthetic for demonstration purposes.*

---

## Key Capabilities

1. **Surge-Aware Ambulance & Hospital Routing (`MediLink` + `MediStock` Bridge)**
   - Routes emergency SOS dispatches only to hospitals with **both** available ICU/ER beds **and** verified stock of the required medicine or blood group.
2. **ML Stockout Forecasting & Anomaly Detection (`scikit-learn`)**
   - Combines `Ridge`, `GradientBoostingRegressor`, and `EWMA` with live emergency surge uplift and pooled `IsolationForest` anomaly detection, reporting 90% confidence intervals and holdout `MAE` / `WAPE`.
3. **Constraint-Based Redistribution (`SciPy HiGHS MILP`)**
   - Computes optimal inter-facility transfers enforcing donor safety stock, **FEFO** batch expiry (`>7` days), and **cold-chain (`2–8°C`)** compatibility.
4. **5-Agent Central Orchestrator + Clinical RAG (+ Optional Gemini Flash)**
   - Runs 5 failure-isolated agents (*Triage, Forecaster, MILP Logistics, Cold-Chain Safety, Command Escalation*) with deterministic clinical protocols and optional Gemini Flash synthesis.
5. **Interactive Regional Digital Twin & 9-Step Live Crisis Simulation**
   - Visualizes hospitals, bed occupancy, ambulance vectors, and MILP corridors with 1-click 9-step crisis simulation and human-in-the-loop transfer approvals.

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
Open `http://localhost:5173`.

### 3. Run Tests & Checks
```bash
# Backend tests & linter
backend/.venv/Scripts/python.exe -m pytest backend/tests -v --cov=backend/app
backend/.venv/Scripts/ruff.exe check backend

# Frontend tests, type-check & production build
cd frontend && npm test && npm run lint && npm run build
```
