# Phase 6 — Digital Twin Simulation Architecture

**Engine:** `ai/digital-twin/simulator.py`  
**Endpoints:** `POST /api/v1/ai/simulate`, `GET /api/v1/ai/simulations/history`

## Supported Scenarios (All 6 PRD Scenarios)
1. **Medicine Demand Increase** (`demand_surge_multiplier`)
2. **Supplier Delivery Delay** (`supply_delay_days`)
3. **Hospital Capacity Decrease** (`bed_reduction_pct`)
4. **Medicine Shortages** (`stock_shortage_pct`)
5. **Inventory Redistribution** (`enable_redistribution` via SciPy HiGHS MILP)
6. **Emergency Workload Increase** (`emergency_workload_add`)

## Isolation & Reproducibility Guarantees
- Executes exclusively on `copy.deepcopy(...)` of hospital, batch, and emergency records—never alters production DB tables.
- Every response includes `is_live_availability: false`, `hypothetical_label: "HYPOTHETICAL SIMULATION — OPERATIONAL DATA UNMODIFIED"`, `assumptions`, and `scenario_seed`.
- Scenario metadata is persisted in `simulation_runs` (`0005_phase6_agents_and_twin`) for reproducible execution history.
