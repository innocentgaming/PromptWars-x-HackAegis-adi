# MediGrid AI — Security Risk Register

| ID | Risk / Finding | Source Evidence | Severity | Mitigation |
|---|---|---|---|---|
| **SEC-01** | **Unsafe CORS Wildcard with Credentials** | Repo A `backend/src/server.js`: `ALLOWED_ORIGINS` defaults to `'*'` with `credentials: true`. | High | Remove wildcard; enforce explicit origin allowlist via `CORS_ORIGINS` env var. |
| **SEC-02** | **Hardcoded Dev JWT Secret Fallback** | Repo B `backend/app/config.py`: `JWT_SECRET_KEY = "dev-only-change-in-production-..."`. | High | Fail closed in production if `AUTH_SECRET` is unset; generate ephemeral cryptographic secret only in local dev. |
| **SEC-03** | **Missing `scipy` Dependency in Manifest** | Repo B `optimizer.py` imports `scipy.optimize.milp`, omitted from `requirements.txt`. | Medium | Pin `scipy>=1.14.0` explicitly in `requirements.txt` and verify in CI. |
| **SEC-04** | **Role Taxonomy Mismatch & Privilege Escalation** | Repo A (5 roles) vs. Repo B (3 roles) vs. PRD (6 roles). | High | Rebuild unified 6-role RBAC (`system_admin`, `hospital_admin`, `doctor`, `emergency_coordinator`, `inventory_manager`, `analyst`) enforced server-side. |
| **SEC-05** | **Autonomous Clinical / Blood Compatibility Risk** | AI/automation must never diagnose, prescribe, or auto-approve blood compatibility. | Critical | Enforce `administrativeSafetyGuard`, `compatibility_verified_by_human` gate on blood requests, and human approval on all transfers. |
| **SEC-06** | **Simulation Mutating Production State** | Running stress simulations on live DB tables risks corrupting operational data. | High | Execute What-If simulations strictly on deep-copied/isolated state; label outputs `HYPOTHETICAL SIMULATION`. |
| **SEC-07** | **PHI / Real Patient Data Exposure** | Public demo repository must never contain real patient records or secrets. | Critical | Use 100% synthetic aliases, redact sensitive fields from logs, and exclude `.env` via `.gitignore`. |
| **SEC-08** | **Failing Tests in Repo A** | `api.test.js` (2 failed) and `security-hardening.test.js` (2 failed) in Repo A. | Medium | Do not blindly copy failing tests; rebuild clean integration tests targeting unified contracts. |
