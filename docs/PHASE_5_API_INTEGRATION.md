# Phase 5 — API Integration Specification

| Method | Path | Purpose | Auth / RBAC |
|---|---|---|---|
| `GET` | `/api/v1/emergency/command-center` | Aggregated readiness, usable stock, emergencies, AI forecasts/MILP, approvals, audit | Authenticated |
| `POST` | `/api/v1/emergencies/{id}/transition` | Enforce 10-state lifecycle (`CREATED`..`COMPLETED`, `REJECTED`, `CANCELLED`, `ESCALATED`) | `system_admin`, `hospital_admin`, `doctor`, `emergency_coordinator` |
| `POST` | `/api/v1/inventory/reserve-fefo` | Atomically reserve non-expired FEFO stock | `system_admin`, `hospital_admin`, `inventory_manager`, `emergency_coordinator` |
| `POST` | `/api/v1/approvals` | Idempotent human approval (`emergency`, `ambulance`, `medicine_transfer`, `blood_transfer`) | Role-specific server-side RBAC |
