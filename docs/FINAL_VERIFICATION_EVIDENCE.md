# Phase 9 — Final Verification Evidence

**Evaluation Date:** 2026-12-08  
**Git Branch:** `main` (single branch)  
**Git Object Size (`git count-objects -vH`):** `count: 381`, `size: 441.38 KiB` (`< 10 MB`)

## Reproducible Commands & Observed Results

1. **Ruff Lint (`.\.venv\Scripts\ruff.exe check .`):** `All checks passed!` (exit `0`).
2. **Alembic Migrations (`.\.venv\Scripts\alembic.exe -c database/alembic.ini upgrade head`):** Applied `0001` through `0005` cleanly (exit `0`).
3. **Pytest + Coverage (`.\.venv\Scripts\python.exe -m pytest -v --cov=apps --cov=services --cov=ai --cov=database`):** **18 passed, 0 failed, 0 skipped** in `103.25s`; **87% total coverage** (`2,142` statements, `278` missed).
4. **Shared Types (`apps/web/node_modules/.bin/tsc -p packages/shared-types/tsconfig.json --noEmit`):** Exit `0` (0 errors).
5. **Frontend Tests, Type-Check, Build & Audit (`cd apps/web; npm test; npm run lint; npm run build; npm audit --omit=dev`):**
   - `vitest run`: **2 passed, 0 failed**
   - `tsc --noEmit`: **0 errors**
   - `vite build`: `dist/assets/index-CrhytNHw.js` `283.80 kB` (`83.62 kB` gzipped)
   - `npm audit --omit=dev`: `found 0 vulnerabilities`
6. **Environment Validator (`.\.venv\Scripts\python.exe scripts/validate_env.py`):** `Environment validated cleanly (APP_ENV=development, DB=sqlite).`
