# MediGrid AI — Implementation Roadmap & Repository Governance

## 1. Phased Delivery Plan

| Phase | Scope | Exit Criteria |
|---|---|---|
| **Phase 0 (Complete)** | Audit Repo A & B, verify tests, define contracts, architecture, and risk register. | All 6 `docs/*.md` deliverables reviewed and approved. |
| **Phase 1 — Foundation** | Unified 6-role RBAC, password hashing (`scrypt`/`PBKDF2`), security headers, rate limiting, SQLAlchemy/Alembic schema. | Auth & RBAC unit tests pass; 0 hardcoded secrets. |
| **Phase 2 — Healthcare Ops** | Hospital registry + freshness (`verified`/`reported`/`unknown`), synthetic Patients & Appointments, Emergency/Ambulance dispatch, Blood Bank human-verified requests. | End-to-end API tests pass for all operational workflows. |
| **Phase 3 — AI & Inventory** | FEFO batch ledger, `Ridge+RF+GBR+EWMA` forecasting vs. naive baseline, `IsolationForest` anomaly signals, SciPy HiGHS MILP optimizer, 5-Agent RAG orchestrator, non-mutating What-If simulator. | Reproducible ML/MILP tests pass; safety stock & cold-chain constraints verified. |
| **Phase 4 — Frontend & A11y** | Unified React 19 + TypeScript + Vite UI, SVG Digital Twin, keyboard & screen-reader WCAG 2.2 AA compliance. | `vitest`, `tsc --noEmit`, `vite build`, and accessibility checks pass. |
| **Phase 5 — Final Audit** | Security scan, coverage report, clean-environment deployment check, push to public single-branch (`main`) GitHub repo `< 10 MB`. | All acceptance criteria verified. |

---

## 2. Repository Constraints & Attribution

- **Single Branch Policy:** All commits on `main` only (no feature/extra branches).
- **Size Limit:** Repository must remain **< 10 MB**; `.gitignore` excludes `node_modules/`, `.venv/`, `dist/`, `__pycache__/`, `.env`, and model binaries.
- **Attribution & Licensing:** Reused architectural patterns and algorithms originate from the author's prior repositories (`MediLink CARE` and `MediStock AI`) and are consolidated under a clean unified license in the new repository.
