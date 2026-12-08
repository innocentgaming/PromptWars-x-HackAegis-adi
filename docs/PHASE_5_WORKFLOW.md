# Phase 5 — End-to-End Emergency-to-Inventory Workflow

1. Authorized coordinator creates emergency (`CREATED`) via `POST /api/v1/emergencies`.
2. Coordinator transitions request through `REVIEWED` → `RESOURCE_CHECKED` → `AWAITING_APPROVAL`.
3. Inventory/Coordinator reserves FEFO stock (`POST /api/v1/inventory/reserve-fefo`), reducing `usable_stock` while preserving physical batch integrity.
4. Command Center (`GET /api/v1/emergency/command-center`) surfaces hospital freshness (`CONFIRMED`/`REPORTED`/`STALE`/`UNKNOWN`), usable stock, and AI shortage/MILP recommendations.
5. Authorized Doctor/Admin submits idempotent approval (`POST /api/v1/approvals` with `reason` and `idempotency_key`), advancing emergency to `APPROVED` → `IN_PROGRESS` → `COMPLETED` and writing `ApprovalRecordModel` + `AuditEventModel`.
