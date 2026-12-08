# Phase 6 — Multi-Agent AI Orchestration

**Project:** MediGrid AI (`ai/agents/orchestrator.py`)

## 1. Five Specialized Agents

1. **Emergency Operations Agent (`read_emergency_summary`):** Summarizes active emergencies, missing hospital assignments, and low ICU warnings.
2. **Inventory Intelligence Agent (`read_inventory_summary`):** Summarizes FEFO batch ordering, low-stock warnings, and earliest-expiry items.
3. **Forecasting Agent (`read_forecast_summary`):** Explains predicted demand, holdout MAE vs. MA baseline, and stockout risks.
4. **Optimization Agent (`read_optimization_summary`):** Explains MILP redistribution recommendations, objective value, constraints, and infeasibility explanations.
5. **Reporting Agent (`read_audit_summary`):** Compiles authorized operational summaries and reinforces human-in-the-loop governance.

## 2. Controlled Orchestrator Execution

- **Endpoints:** `POST /api/v1/ai/agents/run`, `GET /api/v1/ai/agents/history`.
- **Execution Tracing:** Assigns `trace_id` (`TRC-*`), measures `duration_ms`, and persists `AgentExecutionLogModel` + `AuditEventModel`.
- **Timeout & Failure Isolation:** Each agent runs under `asyncio.wait_for(..., timeout=2.0)`; single-agent failures/timeouts degrade only that agent without blocking others.
