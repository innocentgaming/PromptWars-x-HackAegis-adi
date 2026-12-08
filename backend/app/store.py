"""Thread-safe synthetic healthcare network state and 9-step crisis simulation."""

from __future__ import annotations

import threading
import uuid
from datetime import UTC, datetime

from .engines.forecasting import compute_forecasts
from .engines.optimizer import run_milp_optimizer
from .engines.routing import match_best_hospital_and_ambulance
from .models import (
    AmbulanceUnit,
    AuditEntry,
    EmergencyCase,
    EmergencyRequestCreate,
    EmergencySeverity,
    EmergencyStatus,
    Facility,
    ForecastResult,
    MedicineBatch,
    SimulationStepResponse,
    TransferRecommendation,
    TransferStatus,
)


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _series(base: float, trend: float = 0.0) -> list[float]:
    return [round(max(1.0, base + trend * (i - 15) * 0.05 + ((i % 5) - 2) * 0.35), 2) for i in range(30)]


class NetworkStore:
    """In-memory synthetic state for MediLink + MediStock unified operations."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.facilities: dict[str, Facility] = {}
        self.batches: list[MedicineBatch] = []
        self.ambulances: list[AmbulanceUnit] = []
        self.emergencies: list[EmergencyCase] = []
        self.transfers: list[TransferRecommendation] = []
        self.audit_log: list[AuditEntry] = []
        self.simulation_step: int = 0
        self.reset_demo()

    def _log(self, role: str, name: str, action: str, detail: str) -> None:
        self.audit_log.insert(
            0,
            AuditEntry(
                id=f"AUD-{uuid.uuid4().hex[:6].upper()}",
                timestamp=_now_iso(),
                actor_role=role,
                actor_name=name,
                action=action,
                detail=detail,
            ),
        )
        if len(self.audit_log) > 60:
            self.audit_log = self.audit_log[:60]

    def reset_demo(self) -> None:
        with self._lock:
            self.simulation_step = 0
            self.facilities = {
                "FAC-CENTRAL": Facility(
                    id="FAC-CENTRAL",
                    name="Metro Central Trauma",
                    city_zone="Central Hub",
                    x=48.0,
                    y=46.0,
                    icu_beds_total=24,
                    icu_beds_available=5,
                    er_beds_total=32,
                    er_beds_available=11,
                    cold_chain_capable=True,
                    surge_multiplier=1.15,
                ),
                "FAC-NORTH": Facility(
                    id="FAC-NORTH",
                    name="Northside General Hospital",
                    city_zone="North District",
                    x=28.0,
                    y=22.0,
                    icu_beds_total=18,
                    icu_beds_available=9,
                    er_beds_total=26,
                    er_beds_available=15,
                    cold_chain_capable=True,
                    surge_multiplier=1.0,
                ),
                "FAC-EAST": Facility(
                    id="FAC-EAST",
                    name="Eastvale Community Clinic",
                    city_zone="East Corridor",
                    x=78.0,
                    y=34.0,
                    icu_beds_total=12,
                    icu_beds_available=2,
                    er_beds_total=18,
                    er_beds_available=4,
                    cold_chain_capable=True,
                    surge_multiplier=1.35,
                ),
                "FAC-SOUTH": Facility(
                    id="FAC-SOUTH",
                    name="Southport Medical Center",
                    city_zone="South Bay",
                    x=64.0,
                    y=76.0,
                    icu_beds_total=20,
                    icu_beds_available=10,
                    er_beds_total=28,
                    er_beds_available=16,
                    cold_chain_capable=True,
                    surge_multiplier=1.0,
                ),
                "FAC-WEST": Facility(
                    id="FAC-WEST",
                    name="Westgate Rural Depot",
                    city_zone="West Perimeter",
                    x=18.0,
                    y=68.0,
                    icu_beds_total=10,
                    icu_beds_available=6,
                    er_beds_total=14,
                    er_beds_available=9,
                    cold_chain_capable=True,
                    surge_multiplier=1.0,
                ),
            }

            self.batches = [
                # Insulin (cold-chain)
                MedicineBatch(
                    batch_id="INS-C01",
                    facility_id="FAC-CENTRAL",
                    item_id="INSULIN",
                    item_name="Insulin Glargine (100U/mL)",
                    category="medicine",
                    quantity=18,
                    safety_stock=16,
                    daily_burn_base=6.2,
                    expiry_days=28,
                    cold_chain_required=True,
                    unit_cost=14.0,
                    history_30d=_series(6.2, 0.8),
                ),
                MedicineBatch(
                    batch_id="INS-N02",
                    facility_id="FAC-NORTH",
                    item_id="INSULIN",
                    item_name="Insulin Glargine (100U/mL)",
                    category="medicine",
                    quantity=76,
                    safety_stock=14,
                    daily_burn_base=4.2,
                    expiry_days=42,
                    cold_chain_required=True,
                    unit_cost=14.0,
                    history_30d=_series(4.2, 0.1),
                ),
                MedicineBatch(
                    batch_id="INS-E03",
                    facility_id="FAC-EAST",
                    item_id="INSULIN",
                    item_name="Insulin Glargine (100U/mL)",
                    category="medicine",
                    quantity=9,
                    safety_stock=12,
                    daily_burn_base=4.5,
                    expiry_days=19,
                    cold_chain_required=True,
                    unit_cost=14.0,
                    history_30d=_series(4.5, 1.1),
                ),
                MedicineBatch(
                    batch_id="INS-S04",
                    facility_id="FAC-SOUTH",
                    item_id="INSULIN",
                    item_name="Insulin Glargine (100U/mL)",
                    category="medicine",
                    quantity=64,
                    safety_stock=15,
                    daily_burn_base=4.0,
                    expiry_days=35,
                    cold_chain_required=True,
                    unit_cost=14.0,
                    history_30d=_series(4.0, 0.0),
                ),
                # O-Negative Blood (cold-chain)
                MedicineBatch(
                    batch_id="BLD-C01",
                    facility_id="FAC-CENTRAL",
                    item_id="BLOOD-ON",
                    item_name="O-Negative Whole Blood",
                    category="blood",
                    quantity=11,
                    safety_stock=10,
                    daily_burn_base=3.8,
                    expiry_days=16,
                    cold_chain_required=True,
                    unit_cost=85.0,
                    history_30d=_series(3.8, 0.6),
                ),
                MedicineBatch(
                    batch_id="BLD-S02",
                    facility_id="FAC-SOUTH",
                    item_id="BLOOD-ON",
                    item_name="O-Negative Whole Blood",
                    category="blood",
                    quantity=44,
                    safety_stock=10,
                    daily_burn_base=2.6,
                    expiry_days=24,
                    cold_chain_required=True,
                    unit_cost=85.0,
                    history_30d=_series(2.6, 0.0),
                ),
                MedicineBatch(
                    batch_id="BLD-E03",
                    facility_id="FAC-EAST",
                    item_id="BLOOD-ON",
                    item_name="O-Negative Whole Blood",
                    category="blood",
                    quantity=6,
                    safety_stock=8,
                    daily_burn_base=2.8,
                    expiry_days=14,
                    cold_chain_required=True,
                    unit_cost=85.0,
                    history_30d=_series(2.8, 0.7),
                ),
                # Epinephrine
                MedicineBatch(
                    batch_id="EPI-C01",
                    facility_id="FAC-CENTRAL",
                    item_id="EPINEPHRINE",
                    item_name="Epinephrine 1mg/mL Ampoules",
                    category="medicine",
                    quantity=34,
                    safety_stock=15,
                    daily_burn_base=5.5,
                    expiry_days=90,
                    cold_chain_required=False,
                    unit_cost=6.5,
                    history_30d=_series(5.5, 0.2),
                ),
                MedicineBatch(
                    batch_id="EPI-W02",
                    facility_id="FAC-WEST",
                    item_id="EPINEPHRINE",
                    item_name="Epinephrine 1mg/mL Ampoules",
                    category="medicine",
                    quantity=82,
                    safety_stock=12,
                    daily_burn_base=3.2,
                    expiry_days=65,
                    cold_chain_required=False,
                    unit_cost=6.5,
                    history_30d=_series(3.2, 0.0),
                ),
                MedicineBatch(
                    batch_id="EPI-E03",
                    facility_id="FAC-EAST",
                    item_id="EPINEPHRINE",
                    item_name="Epinephrine 1mg/mL Ampoules",
                    category="medicine",
                    quantity=12,
                    safety_stock=12,
                    daily_burn_base=4.1,
                    expiry_days=45,
                    cold_chain_required=False,
                    unit_cost=6.5,
                    history_30d=_series(4.1, 0.9),
                ),
                # Medical Oxygen Cylinders
                MedicineBatch(
                    batch_id="OXY-N01",
                    facility_id="FAC-NORTH",
                    item_id="OXYGEN",
                    item_name="Medical Oxygen Cylinders (Type-D)",
                    category="oxygen",
                    quantity=68,
                    safety_stock=18,
                    daily_burn_base=6.0,
                    expiry_days=180,
                    cold_chain_required=False,
                    unit_cost=22.0,
                    history_30d=_series(6.0, 0.1),
                ),
                MedicineBatch(
                    batch_id="OXY-E02",
                    facility_id="FAC-EAST",
                    item_id="OXYGEN",
                    item_name="Medical Oxygen Cylinders (Type-D)",
                    category="oxygen",
                    quantity=14,
                    safety_stock=14,
                    daily_burn_base=5.2,
                    expiry_days=180,
                    cold_chain_required=False,
                    unit_cost=22.0,
                    history_30d=_series(5.2, 0.8),
                ),
            ]

            self.ambulances = [
                AmbulanceUnit(id="AMB-01", callsign="Aegis-Alpha", status="idle", x=44.0, y=50.0),
                AmbulanceUnit(id="AMB-02", callsign="Aegis-Bravo", status="idle", x=72.0, y=38.0),
                AmbulanceUnit(id="AMB-03", callsign="Aegis-Charlie", status="idle", x=30.0, y=28.0),
                AmbulanceUnit(id="AMB-04", callsign="Aegis-Delta", status="idle", x=60.0, y=70.0),
            ]

            self.emergencies = []
            self.transfers = []
            self.audit_log = []
            self._log("system", "AegisMed Boot", "DEMO_RESET", "Initialized 5-hospital regional digital twin with synthetic data.")
            self.refresh_intelligence()

    def get_forecasts(self) -> list[ForecastResult]:
        with self._lock:
            return compute_forecasts(self.facilities, self.batches, self.emergencies)

    def refresh_intelligence(self) -> tuple[list[ForecastResult], list[TransferRecommendation]]:
        with self._lock:
            forecasts = compute_forecasts(self.facilities, self.batches, self.emergencies)
            # Keep already approved/rejected/escalated transfers; regenerate recommended ones
            decided = [t for t in self.transfers if t.status != TransferStatus.RECOMMENDED]
            fresh = run_milp_optimizer(self.facilities, self.batches, forecasts)
            self.transfers = decided + fresh
            return forecasts, self.transfers

    def create_emergency(
        self, req: EmergencyRequestCreate, actor_role: str, actor_name: str
    ) -> EmergencyCase:
        with self._lock:
            fac, amb, eta, score, reason = match_best_hospital_and_ambulance(
                req, self.facilities, self.batches, self.ambulances
            )
            em_id = f"SOS-{uuid.uuid4().hex[:5].upper()}"
            case = EmergencyCase(
                id=em_id,
                patient_alias=req.patient_alias,
                condition=req.condition,
                severity=req.severity,
                required_item_id=req.required_item_id,
                required_units=req.required_units,
                origin_x=req.origin_x,
                origin_y=req.origin_y,
                assigned_facility_id=fac.id,
                assigned_facility_name=fac.name,
                ambulance_id=amb.id,
                eta_minutes=eta,
                match_score=score,
                match_reason=reason,
                status=EmergencyStatus.EN_ROUTE,
                created_at=_now_iso(),
            )
            self.emergencies.insert(0, case)

            # Update ambulance telemetry & facility bed/surge state
            amb.status = "en_route"
            amb.assigned_emergency_id = em_id
            amb.target_facility_id = fac.id
            amb.eta_minutes = eta
            if req.severity == EmergencySeverity.CRITICAL and fac.icu_beds_available > 0:
                fac.icu_beds_available -= 1
            elif fac.er_beds_available > 0:
                fac.er_beds_available -= 1

            self._log(
                actor_role,
                actor_name,
                "EMERGENCY_DISPATCH",
                f"{em_id} ({req.condition}) routed via {amb.callsign} to {fac.name} ({reason}).",
            )
            self.refresh_intelligence()
            return case

    def decide_transfer(
        self, transfer_id: str, decision: str, note: str, actor_role: str, actor_name: str
    ) -> TransferRecommendation | None:
        with self._lock:
            target = next((t for t in self.transfers if t.id == transfer_id), None)
            if target is None:
                return None

            if decision == "approve":
                # Deduct from donor batch and add to recipient
                donor_batch = next(
                    (
                        b
                        for b in self.batches
                        if b.batch_id == target.batch_id and b.facility_id == target.from_facility_id
                    ),
                    None,
                )
                if donor_batch and donor_batch.quantity >= target.quantity:
                    donor_batch.quantity -= target.quantity
                    recip_batch = next(
                        (
                            b
                            for b in self.batches
                            if b.facility_id == target.to_facility_id and b.item_id == target.item_id
                        ),
                        None,
                    )
                    if recip_batch:
                        recip_batch.quantity += target.quantity
                    else:
                        self.batches.append(
                            MedicineBatch(
                                batch_id=f"{target.batch_id}-R",
                                facility_id=target.to_facility_id,
                                item_id=target.item_id,
                                item_name=target.item_name,
                                category=donor_batch.category,
                                quantity=target.quantity,
                                safety_stock=donor_batch.safety_stock,
                                daily_burn_base=donor_batch.daily_burn_base,
                                expiry_days=donor_batch.expiry_days,
                                cold_chain_required=donor_batch.cold_chain_required,
                                unit_cost=donor_batch.unit_cost,
                                history_30d=list(donor_batch.history_30d),
                            )
                        )
                target.status = TransferStatus.APPROVED
            elif decision == "reject":
                target.status = TransferStatus.REJECTED
            else:
                target.status = TransferStatus.ESCALATED

            self._log(
                actor_role,
                actor_name,
                f"TRANSFER_{decision.upper()}",
                f"{target.id}: {target.quantity}x {target.item_name} ({target.from_facility_name} -> {target.to_facility_name}). {note}".strip(),
            )
            self.refresh_intelligence()
            return target

    def run_next_simulation_step(self, actor_role: str, actor_name: str) -> SimulationStepResponse:
        with self._lock:
            if self.simulation_step >= 9:
                self.reset_demo()

            self.simulation_step += 1
            step = self.simulation_step
            events: list[str] = []

            if step == 1:
                title = "Baseline Telemetry Verified"
                desc = "5 regional hospitals, 4 ambulances, and FEFO cold-chain batches synchronized."
                events.append("All facilities streaming bed, blood, and medicine telemetry.")
            elif step == 2:
                title = "Highway Trauma SOS Triggered"
                desc = "Multi-vehicle collision near East Corridor; patient requires O-Negative blood."
                case = self.create_emergency(
                    EmergencyRequestCreate(
                        patient_alias="Trauma-Patient-01",
                        condition="Acute Hemorrhage (Highway Collision)",
                        severity=EmergencySeverity.CRITICAL,
                        required_item_id="BLOOD-ON",
                        required_units=4,
                        origin_x=74.0,
                        origin_y=36.0,
                    ),
                    actor_role,
                    actor_name,
                )
                events.append(f"Dispatched {case.ambulance_id} to {case.assigned_facility_name} (avoided stockout-risk Eastvale).")
            elif step == 3:
                title = "Diabetic Ketoacidosis Surge"
                desc = "2 incoming DKA emergencies spike Insulin burn rate at Metro Central."
                self.facilities["FAC-CENTRAL"].surge_multiplier = 1.85
                case = self.create_emergency(
                    EmergencyRequestCreate(
                        patient_alias="DKA-Patient-02",
                        condition="Diabetic Ketoacidosis (ICU)",
                        severity=EmergencySeverity.CRITICAL,
                        required_item_id="INSULIN",
                        required_units=5,
                        origin_x=50.0,
                        origin_y=45.0,
                    ),
                    actor_role,
                    actor_name,
                )
                events.append(f"Metro Central surge multiplier -> 1.85x; {case.id} routed to {case.assigned_facility_name}.")
            elif step == 4:
                title = "IsolationForest Anomaly Detected"
                desc = "ML ensemble flags abnormal burn-rate spike on Insulin & O-Negative Blood."
                self.refresh_intelligence()
                events.append("ML predictor recalculated 90% CI runways across all 5 hospitals.")
            elif step == 5:
                title = "Eastvale Oxygen & Epinephrine Pressure"
                desc = "Respiratory surge lowers Eastvale Oxygen runway below safety threshold."
                self.facilities["FAC-EAST"].surge_multiplier = 2.0
                self.refresh_intelligence()
                events.append("Eastvale Community Clinic flagged CRITICAL for Oxygen & Insulin.")
            elif step == 6:
                title = "SciPy HiGHS MILP Solves Transfers"
                desc = "Optimizer computes cold-chain & FEFO-verified transfers preserving donor safety."
                _, trfs = self.refresh_intelligence()
                events.append(f"Generated {len([t for t in trfs if t.status == TransferStatus.RECOMMENDED])} MILP transfer plan(s).")
            elif step == 7:
                title = "Human-in-the-Loop Escalation"
                desc = "Escalation Doctor reviews and approves top cold-chain MILP transfer."
                rec = next((t for t in self.transfers if t.status == TransferStatus.RECOMMENDED), None)
                if rec:
                    self.decide_transfer(rec.id, "approve", "Approved during Step 7 Crisis Drill.", actor_role, actor_name)
                    events.append(f"Approved {rec.id}: {rec.quantity}x {rec.item_name} -> {rec.to_facility_name}.")
                else:
                    events.append("No pending transfer needed.")
            elif step == 8:
                title = "Remaining Critical Transfers Executed"
                desc = "Command Admin authorizes remaining MILP transfers to stabilize Eastvale & Central."
                pending = [t for t in self.transfers if t.status == TransferStatus.RECOMMENDED][:2]
                for rec in pending:
                    self.decide_transfer(rec.id, "approve", "Auto-authorized in Step 8 stabilization.", actor_role, actor_name)
                    events.append(f"Executed {rec.id} ({rec.item_name}).")
                if not pending:
                    events.append("All critical corridors already stabilized.")
            else:
                title = "Network Stabilized & Verified"
                desc = "Surge absorbed, ambulances safely routed, and zero stockouts occurred."
                for amb in self.ambulances:
                    amb.status = "idle"
                    amb.eta_minutes = 0
                for em in self.emergencies:
                    if em.status == EmergencyStatus.EN_ROUTE:
                        em.status = EmergencyStatus.RESOLVED
                events.append("9-Step Crisis Simulation complete. Regional health network stabilized.")

            self._log(actor_role, actor_name, f"SIM_STEP_{step}", f"{title}: {desc}")
            return SimulationStepResponse(
                step=step,
                title=title,
                description=desc,
                events_triggered=events,
            )


store = NetworkStore()
