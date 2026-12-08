# Phase 7 — Issue & Remediation Register

| ID | Severity | Module | Root Cause | Fix Implemented | Verification Evidence |
|---|---|---|---|---|---|
| **ISS-01** | **High** | `services/ai-service/service.py` | `run_forecasts` re-trained RF+GBR on every request (`11.48s`) and `run_optimizations` recomputed forecasts a second time. | Added 15s state-keyed `_FORECAST_CACHE` and passed pre-computed `forecasts` into `run_optimizations`. | `forecasts_cached`: `28.57 ms`, `optimizations`: `57.15 ms` (`test_cached_forecast_and_command_center_latency`). |
| **ISS-02** | **Medium** | `services/command-center/service.py` | `get_command_center_snapshot` executed `compute_usable_stock` per hospital (N+1 query). | Replaced per-hospital loop query with single batch `InventoryBatchModel` query. | `command_center_cached`: `84.45 ms`. |
| **ISS-03** | **Medium** | `apps/api-gateway/app/security.py` | `Permissions-Policy` HTTP header was omitted from `GatewayHardeningMiddleware`. | Added `Permissions-Policy: geolocation=(), microphone=(), camera=()`. | Verified in `test_security_headers_sqli_and_xss_defenses`. |
| **ISS-04** | **Low** | `apps/api-gateway/app/main.py` | Route handlers are consolidated in a single `main.py` module. | Documented for post-MVP router split; all routes tested and typed. | `ruff check .` 0 errors; 18/18 pytest passed. |
