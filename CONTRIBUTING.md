# Contributing to MediGrid AI

1. **Single Branch Workflow:** All changes are committed to `main` (per hackathon repository rules).
2. **Repository Hygiene:** Never commit `node_modules/`, `.venv/`, `__pycache__/`, `dist/`, `.env`, `.db` files, or model binaries. Keep the Git repository under 10 MB.
3. **Code Quality:**
   - Python: `ruff check .` must pass with 0 errors; `pytest` must pass.
   - TypeScript: `tsc --noEmit` (strict mode) and `vitest run` must pass.
4. **Safety & Privacy:** Never commit real patient data (PHI) or secrets. Preserve the `administrativeSafetyGuard` and human-in-the-loop approval gates.
