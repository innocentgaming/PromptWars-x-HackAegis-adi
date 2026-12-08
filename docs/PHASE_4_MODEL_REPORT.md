# Phase 4 — Model Evaluation & Benchmarking Report

**Project:** MediGrid AI  
**Model Version:** `medigrid-ml-v2.0` (Forecasting & Anomaly), `medigrid-milp-v2.0` (Optimization)  
**Evaluation Date:** 2026-12-08

---

## 1. Chronological Holdout Benchmark (Synthetic 30-Day Series, Seed=42)

Evaluated on the final 5-day chronological holdout window (`_synthetic_history(base_burn=3.5, seed_val=42)`):

| Model | MAE | RMSE | MAPE (%) | WAPE (%) | Bias |
|---|---:|---:|---:|---:|---:|
| **Ridge** | **0.091** | **0.120** | **2.30** | **2.22** | **+0.007** |
| **MA-Baseline** | 0.192 | 0.219 | 4.69 | 4.71 | -0.145 |
| **EWMA** | 0.204 | 0.227 | 5.01 | 5.01 | -0.142 |
| **Ensemble(Ridge+RF+GBR)** | 0.239 | 0.264 | 5.76 | 5.86 | -0.230 |
| **RandomForest** | 0.315 | 0.341 | 7.60 | 7.71 | -0.315 |
| **GradientBoosting** | 0.395 | 0.420 | 9.57 | 9.70 | -0.395 |

### Key Observations
- On linear/smooth synthetic trends, `Ridge` achieves the lowest error (`MAE = 0.091`, `WAPE = 2.22%`, `Bias = +0.007`).
- Tree-based models (`RandomForest`, `GradientBoosting`) exhibit slight negative bias (`-0.315`, `-0.395`) on upward trends because tree leaves cannot extrapolate beyond training range—motivating the blended `Ensemble(Ridge+RF+GBR)` and explicit `ZeroDemand-Guard` / `EWMA-ColdStart` fallbacks.
- `MAPE` is automatically set to `null` whenever any actual holdout value is `0.0`, falling back to `WAPE` to prevent division by zero.

---

## 2. Anomaly Detection & MILP Solver Summary

- **Anomaly Detection (`IsolationForest`):** Flags consumption-to-stock outliers, expired stock (`expiry_date < today`), near-expiry share (`>= 40%` within 14 days), and large stock deltas (`>= 25` units), with explicit `false_positive` investigation workflow.
- **MILP Optimization (`scipy.optimize.milp`):** Solves integer transfers with hard constraints (`>= 115%` donor safety stock, `>= 7d` FEFO shelf life, `2–8°C` cold-chain compatibility, corridor cap `<= 200`). Infeasible scenarios return `solver_status: "infeasible"` with a human-readable `infeasibility_explanation`.
