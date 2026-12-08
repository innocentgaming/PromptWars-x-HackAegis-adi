"""Phase 4 Deterministic AI, Edge-Case, MILP Constraint & Reproducibility Tests."""

from __future__ import annotations

import importlib
import importlib.util
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from database.models import HospitalModel, InventoryBatchModel, MedicineModel


def _load_app():
    root = Path(__file__).resolve().parents[1]
    gw_dir = str(root / "apps" / "api-gateway")
    if gw_dir not in sys.path:
        sys.path.insert(0, gw_dir)
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    spec = importlib.util.spec_from_file_location("gw_main_p4", root / "apps" / "api-gateway" / "app" / "main.py")
    assert spec and spec.loader
    from app.main import app  # type: ignore[import-not-found]

    return app


@pytest.fixture(scope="module")
def client():
    app = _load_app()
    with TestClient(app) as c:
        yield c


def _login(client: TestClient, username: str) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"username": username, "password": "medigrid-demo"})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['token']}"}


def test_pipeline_zero_demand_cold_start_and_reproducibility() -> None:
    root = Path(__file__).resolve().parents[1]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    pipe = importlib.import_module("ai.forecasting.pipeline")
    eng = importlib.import_module("ai.forecasting.engine")

    # Missing & negative data cleaning
    cleaned, qr = pipe.validate_and_clean_series([4.0, None, -2.0, float("nan"), 6.0])
    assert qr.missing_filled == 2
    assert qr.negatives_clamped == 1
    assert list(cleaned) == [4.0, 4.0, 0.0, 0.0, 6.0]

    # Zero-demand edge case
    zero_res = eng.forecast_single_series([0.0] * 20, current_stock=30, safety_stock=10, horizon_days=14)
    assert zero_res["model_used"] == "ZeroDemand-Guard"
    assert zero_res["predicted_daily_burn"] == 0.0
    assert zero_res["ci_90_low"] is None

    # Cold-start (< 14 observations)
    cold_res = eng.forecast_single_series([3.0, 4.0, 5.0, 4.0], current_stock=20, safety_stock=10, horizon_days=7)
    assert cold_res["model_used"] == "EWMA-ColdStart"
    assert cold_res["ci_90_low"] is None

    # Reproducibility & 5-model baseline comparison
    series = [5.0 + (i % 4) * 0.5 for i in range(30)]
    r1 = eng.forecast_single_series(series, current_stock=40, safety_stock=10, horizon_days=7)
    r2 = eng.forecast_single_series(series, current_stock=40, safety_stock=10, horizon_days=7)
    assert r1["predicted_daily_burn"] == r2["predicted_daily_burn"]
    assert r1["model_comparison"] == r2["model_comparison"]
    for model_name in ("MA-Baseline", "EWMA", "Ridge", "RandomForest", "GradientBoosting"):
        assert model_name in r1["model_comparison"]


def test_milp_hard_constraints_cold_chain_and_infeasibility() -> None:
    root = Path(__file__).resolve().parents[1]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    opt = importlib.import_module("ai.optimization.engine")

    h_cold = HospitalModel(
        id="H1", organization_id="O1", name="ColdHub", city_zone="Z1",
        x=10, y=10, icu_beds_total=10, icu_beds_available=5, er_beds_total=10, er_beds_available=5,
        cold_chain_capable=True, availability_source="verified", last_updated_at="2026-12-08T00:00:00Z",
    )
    h_nocold = HospitalModel(
        id="H2", organization_id="O1", name="AmbientClinic", city_zone="Z2",
        x=20, y=20, icu_beds_total=10, icu_beds_available=5, er_beds_total=10, er_beds_available=5,
        cold_chain_capable=False, availability_source="verified", last_updated_at="2026-12-08T00:00:00Z",
    )
    med = MedicineModel(
        item_id="INSULIN", item_name="Insulin", category="medicine", unit="vials",
        supplier="S", storage_requirement="2-8C", cold_chain_required=True, unit_cost=10.0,
    )
    # H1 has shortage (qty=4, safety=20), H2 is non-cold-chain -> infeasible!
    batches = [
        InventoryBatchModel(batch_id="B1", facility_id="H1", item_id="INSULIN", quantity=4, safety_stock=20, expiry_date="2027-06-01"),
        InventoryBatchModel(batch_id="B2", facility_id="H2", item_id="INSULIN", quantity=80, safety_stock=10, expiry_date="2027-06-01"),
    ]
    forecasts = [{"facility_id": "H1", "item_id": "INSULIN", "risk_level": "critical", "days_remaining": 1.0}]

    res = opt.compute_milp_recommendations([h_cold, h_nocold], [med], batches, forecasts, reference_date="2026-12-08")
    assert res["solver_status"] == "infeasible"
    assert res["recommendations"] == []
    assert "cold-chain" in res["infeasibility_explanation"]


def test_model_service_apis_history_anomalies_and_evaluation(client: TestClient) -> None:
    headers = _login(client, "analyst")

    assert client.get("/api/v1/ai/health", headers=headers).json()["status"] == "healthy"

    # Generate & persist forecasts, then check history
    gen = client.post("/api/v1/ai/forecasts/generate?horizon_days=14", headers=headers)
    assert gen.status_code == 200
    assert len(gen.json()) >= 1
    assert gen.json()[0]["horizon_days"] == 14
    assert len(client.get("/api/v1/ai/forecasts/history", headers=headers).json()) >= 1

    # Model evaluation comparison
    ev = client.get("/api/v1/ai/models/evaluate", headers=headers)
    assert ev.status_code == 200
    assert ev.json()["model_version"] == "medigrid-ml-v2.0"

    # Anomaly detection & false-positive investigation workflow
    anm = client.post("/api/v1/ai/anomalies/detect", headers=headers)
    assert anm.status_code == 200
    if anm.json():
        aid = anm.json()[0]["id"]
        inv = client.patch(
            f"/api/v1/ai/anomalies/{aid}/investigate",
            headers=headers,
            json={"investigation_status": "false_positive", "note": "Verified scheduled campaign."},
        )
        assert inv.status_code == 200
        assert inv.json()["investigation_status"] == "false_positive"

    # Optimization run returns solver status & constraints
    opt_run = client.post("/api/v1/ai/optimizations/run", headers=headers)
    assert opt_run.status_code == 200
    assert opt_run.json()["solver_status"] in {"optimal", "no_transfer_needed", "infeasible"}
    assert len(opt_run.json()["constraint_summary"]) >= 3

    # Invalid requests & safe failure handling
    assert client.post("/api/v1/ai/forecasts/generate?horizon_days=0", headers=headers).status_code == 422
    assert client.post("/api/v1/ai/forecasts/generate?horizon_days=90", headers=headers).status_code == 422
    assert (
        client.patch(
            "/api/v1/ai/anomalies/ANM-DOES-NOT-EXIST/investigate",
            headers=headers,
            json={"investigation_status": "resolved", "note": "N/A"},
        ).status_code
        == 404
    )
    assert (
        client.patch(
            "/api/v1/ai/anomalies/ANM-DOES-NOT-EXIST/investigate",
            headers=headers,
            json={"investigation_status": "invalid_status"},
        ).status_code
        == 422
    )
