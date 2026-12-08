# Phase 9 — Final Remediation Plan (Path to 100/100)

No unresolved **Critical** or **High-severity** defects remain. To close the remaining gap from **94.67/100** to **100/100**:

| Priority | Category | Action Item |
|---|---|---|
| 1 | Accessibility | Run automated `axe-core` in a headless browser, verify WCAG AA contrast ratios, and capture UI screenshots for `README.md`. |
| 2 | Security | Add `pip-audit` to `.github/workflows/ci.yml` and back rate limiting with Redis for multi-replica deployments. |
| 3 | Efficiency | Move cold-start ML model training to a scheduled background task so first-hit `/api/v1/ai/forecasts` is always `< 100 ms`. |
| 4 | Code Quality | Split `apps/api-gateway/app/main.py` into domain router modules and replace `any` return types in `apps/web/src/api/client.ts`. |
| 5 | Testing | Raise `services/inventory-service` (`68%`) and `services/command-center` (`76%`) branch coverage above `85%` and add Playwright E2E tests. |
