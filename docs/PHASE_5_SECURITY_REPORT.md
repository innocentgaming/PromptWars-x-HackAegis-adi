# Phase 5 — Security & Safety Report

- **No Autonomous Clinical or Dispatch Decisions:** `GatewayHardeningMiddleware` blocks diagnostic/prescriptive terms. Ambulances, medicine transfers, and blood transfers require explicit human approval via `POST /api/v1/approvals` with mandatory `reason`.
- **Role-Specific Approval Enforcement:** `emergency_coordinator` is blocked (`403 Forbidden`) from approving `blood_transfer` or `medicine_transfer`; only authorized clinical/inventory/admin roles can approve them.
- **Duplicate Execution Protection:** `ApprovalRecordModel.idempotency_key` has a unique constraint; replayed requests return `idempotent_replay: true` without re-executing stock or state mutations.
- **Stale Data Protection:** Hospital readiness older than 15 minutes is explicitly tagged `STALE` and never represented as `CONFIRMED` live availability.
