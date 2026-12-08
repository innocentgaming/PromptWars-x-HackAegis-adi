# Phase 4 — AI Validation, Methodology & Limitations Report

**Project:** MediGrid AI — Intelligent Healthcare Operations & Emergency Response Network  
**Date:** 2026-12-08  
**Model Versions:** `medigrid-ml-v2.0` (Forecasting & Anomaly), `medigrid-milp-v2.0` (Optimization)

---

## 1. Data Pipeline & Leakage Prevention (`ai/forecasting/pipeline.py`)

- **Validation & Cleaning:** `validate_and_clean_series` handles `None`/`NaN`/`Inf` via causal forward-fill and clamps negative values to `0.0`, returning a `DataQualityReport` (`missing_filled`, `negatives_clamped`, `zero_demand_ratio`, `is_cold_start`).
- **Leak-Free Features:** `build_causal_features` generates strictly causal `lag_1`, `lag_2`, `lag_3`, `rolling_mean_3`, and time index `t`.
- **Chronological Split:** `chronological_split` reserves the final 5 observations strictly for holdout evaluation.
- **Datasets:** All training/validation series in this repository are **100% synthetic** (`_synthetic_history` with deterministic seeds per facility-item).

---

## 2. Demand Forecasting & Baseline Comparison (`ai/forecasting/engine.py`)

- **Models Compared:** `MA-Baseline`, `EWMA`, `Ridge`, `RandomForestRegressor`, `GradientBoostingRegressor`, and `Ensemble(Ridge+RF+GBR)` (`random_state=42`).
- **Metrics Computed:** `MAE`, `RMSE`, `WAPE` (safe when actual demand is zero), and `Bias` (`mean(predicted - actual)`).
- **Horizons & Edge Cases:** Supports `horizon_days` (`1..30`), `ZeroDemand-Guard` (returns `0.0` burn, `999.0` days remaining, omits CIs), and `EWMA-ColdStart` (`< 14` observations, omits CIs when statistically unsupported).
- **Persistence:** `POST /api/v1/ai/forecasts/generate` logs predictions to `prediction_logs` (`0003_phase4_ai_logs`).

---

## 3. Anomaly Detection (`ai/anomaly-detection/detector.py`)

- **Algorithm:** `IsolationForest(contamination=0.2, random_state=42)` combined with domain checks for `burn_to_stock_ratio`, `expired_stock_ratio`, `near_expiry_ratio`, and `max_stock_delta`.
- **Governance:** Every anomaly includes `anomaly_score`, `relevant_features`, `explanation`, `investigation_status` (`open`, `investigating`, `false_positive`, `resolved`), and the explicit disclaimer: *"Investigation signal only — an anomaly does not automatically imply misconduct."*

---

## 4. Resource Optimization (`ai/optimization/engine.py`)

- **Solver:** `scipy.optimize.milp` (HiGHS) minimizing transport cost and shortage penalty.
- **Hard Constraints (Never Silently Relaxed):** Donor safety stock `>= 115%`, FEFO post-transit shelf life `>= 7 days`, `2–8°C` cold-chain compatibility, and corridor capacity `<= 200` units.
- **Infeasibility Handling:** When shortages exist but hard constraints block all transfers (e.g., non-cold-chain facility or zero donor surplus), returns `solver_status: "infeasible"` with a clear `infeasibility_explanation`.

---

## 5. Verification Results

| Check | Result | Details |
|---|---|---|
| `.\.venv\Scripts\ruff.exe check .` | **PASS** | 0 lint errors |
| `.\.venv\Scripts\alembic.exe -c database/alembic.ini upgrade head` | **PASS** | Applied `0003_phase4_ai_logs` |
| `.\.venv\Scripts\python.exe -m pytest -v` | **PASS** | **11/11 passed** in `11.97s` (including `tests/test_phase4_ai.py` covering missing/negative data, zero-demand, cold-start, reproducibility, cold-chain infeasibility, anomaly false-positive workflow, and Model Service APIs) |

---

## 6. Known Limitations

1. **Synthetic Baseline History:** Until facilities accumulate >= 14 days of live `StockMovementModel` consumption history, forecasting uses deterministic synthetic series seeded from facility/item IDs.
2. **Static Transport Cost:** MILP corridor costs use Euclidean facility coordinates rather than live road-traffic routing.
