"""Thread-safe synthetic healthcare network state and non-mutating What-If simulation."""

from __future__ import annotations

import copy
import threading
import uuid
from datetime import UTC, datetime

from .engines.forecasting import compute_forecasts
from .engines.optimizer import run_milp_optimizer
from .engines.routing import match_best_hospital_and_ambulance
from .models import (
    AmbulanceUnit,
    AppointmentCreate,
    AppointmentRecord,
    AuditEntry,
    AvailabilityFreshness,
    BatchConsume,
    BatchCreate,
    BloodRequestCreate,
    BloodRequestRecord,
    EmergencyCase,
    EmergencyRequestCreate,
    EmergencySeverity,
    EmergencyStatus,
    Facility,
    FacilityCapacityUpdate,
    FacilityCreate,
    ForecastResult,
    MedicineBatch,
    PatientCreate,
    PatientRecord,
    RiskLevel,
    TransferRecommendation,
    TransferStatus,
    WhatIfSimulationRequest,
    WhatIfSimulationResponse,
)


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _series(base: float, trend: float = 0.0) -> list[float]:
    return [round(max(1.0, base + trend * (i - 15) * 0.05 + ((i % 5) - 2) * 0.35), 2) for i in range(30)]


class NetworkStore:
    """In-memory synthetic state for MediGrid AI unified operations."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.facilities: dict[str, Facility] = {}
        self.batches: list[MedicineBatch] = []
        self.ambulances: list[AmbulanceUnit] = []
        self.emergencies: list[EmergencyCase] = []
        self.transfers: list[TransferRecommendation] = []
        self.patients: list[PatientRecord] = []
        self.appointments: list[AppointmentRecord] = []
        self.blood_requests: list[BloodRequestRecord] = []
        self.audit_log: list[AuditEntry] = []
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
        if len(self.audit_log) > 80:
            self.audit_log = self.audit_log[:80]

    def reset_demo(self) -> None:
        with self._lock:
            now = _now_iso()
            self.facilities = {
                "FAC-CENTRAL": Facility(
                    id="FAC-CENTRAL",
                    name="Metro Central Trauma",
                    city_zone="Central Hub",
                    contact_phone="+91-11-4000-0101",
                    x=48.0,
                    y=46.0,
                    icu_beds_total=24,
                    icu_beds_available=5,
                    er_beds_total=32,
                    er_beds_available=11,
                    cold_chain_capable=True,
                    surge_multiplier=1.15,
                    availability_source=AvailabilityFreshness.VERIFIED,
                    last_updated_at=now,
                ),
                "FAC-NORTH": Facility(
                    id="FAC-NORTH",
                    name="Northside General Hospital",
                    city_zone="North District",
                    contact_phone="+91-11-4000-0102",
                    x=28.0,
                    y=22.0,
                    icu_beds_total=18,
                    icu_beds_available=9,
                    er_beds_total=26,
                    er_beds_available=15,
                    cold_chain_capable=True,
                    surge_multiplier=1.0,
                    availability_source=AvailabilityFreshness.VERIFIED,
                    last_updated_at=now,
                ),
                "FAC-EAST": Facility(
                    id="FAC-EAST",
                    name="Eastvale Community Clinic",
                    city_zone="East Corridor",
                    contact_phone="+91-11-4000-0103",
                    x=78.0,
                    y=34.0,
                    icu_beds_total=12,
                    icu_beds_available=2,
                    er_beds_total=18,
                    er_beds_available=4,
                    cold_chain_capable=True,
                    surge_multiplier=1.35,
                    availability_source=AvailabilityFreshness.REPORTED,
                    last_updated_at=now,
                ),
                "FAC-SOUTH": Facility(
                    id="FAC-SOUTH",
                    name="Southport Medical Center",
                    city_zone="South Bay",
                    contact_phone="+91-11-4000-0104",
                    x=64.0,
                    y=76.0,
                    icu_beds_total=20,
                    icu_beds_available=10,
                    er_beds_total=28,
                    er_beds_available=16,
                    cold_chain_capable=True,
                    surge_multiplier=1.0,
                    availability_source=AvailabilityFreshness.VERIFIED,
                    last_updated_at=now,
                ),
                "FAC-WEST": Facility(
                    id="FAC-WEST",
                    name="Westgate Rural Depot",
                    city_zone="West Perimeter",
                    contact_phone="+91-11-4000-0105",
                    x=18.0,
                    y=68.0,
                    icu_beds_total=10,
                    icu_beds_available=6,
                    er_beds_total=14,
                    er_beds_available=9,
                    cold_chain_capable=True,
                    surge_multiplier=1.0,
                    availability_source=AvailabilityFreshness.REPORTED,
                    last_updated_at=now,
                ),
            }

            self.batches = [
                MedicineBatch(
                    batch_id="INS-C01",
                    facility_id="FAC-CENTRAL",
                    item_id="INSULIN",
                    item_name="Insulin Glargine (100U/mL)",
                    category="medicine",
                    supplier="BioCold Pharma",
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
                    supplier="BioCold Pharma",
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
                    supplier="BioCold Pharma",
                    quantity=9,
                    safety_stock=12,
                    daily_burn_base=4.5,
                    expiry_days=11,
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
                    supplier="BioCold Pharma",
                    quantity=64,
                    safety_stock=15,
                    daily_burn_base=4.0,
                    expiry_days=35,
                    cold_chain_required=True,
                    unit_cost=14.0,
                    history_30d=_series(4.0, 0.0),
                ),
                MedicineBatch(
                    batch_id="BLD-C01",
                    facility_id="FAC-CENTRAL",
                    item_id="BLOOD-ON",
                    item_name="O-Negative Whole Blood",
                    category="blood",
                    supplier="Regional Blood Bank",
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
                    supplier="Regional Blood Bank",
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
                    supplier="Regional Blood Bank",
                    quantity=6,
                    safety_stock=8,
                    daily_burn_base=2.8,
                    expiry_days=14,
                    cold_chain_required=True,
                    unit_cost=85.0,
                    history_30d=_series(2.8, 0.7),
                ),
                MedicineBatch(
                    batch_id="EPI-C01",
                    facility_id="FAC-CENTRAL",
                    item_id="EPINEPHRINE",
                    item_name="Epinephrine 1mg/mL Ampoules",
                    category="medicine",
                    supplier="CareMed Labs",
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
                    supplier="CareMed Labs",
                    quantity=82,
                    safety_stock=12,
                    daily_burn_base=3.2,
                    expiry_days=65,
                    cold_chain_required=False,
                    unit_cost=6.5,
                    history_30d=_series(3.2, 0.0),
                ),
                MedicineBatch(
                    batch_id="OXY-N01",
                    facility_id="FAC-NORTH",
                    item_id="OXYGEN",
                    item_name="Medical Oxygen Cylinders (Type-D)",
                    category="oxygen",
                    supplier="AeroMed Gases",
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
                    supplier="AeroMed Gases",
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
                AmbulanceUnit(id="AMB-01", callsign="MediGrid-Alpha", status="idle", x=44.0, y=50.0),
                AmbulanceUnit(id="AMB-02", callsign="MediGrid-Bravo", status="idle", x=72.0, y=38.0),
                AmbulanceUnit(id="AMB-03", callsign="MediGrid-Charlie", status="idle", x=30.0, y=28.0),
                AmbulanceUnit(id="AMB-04", callsign="MediGrid-Delta", status="idle", x=60.0, y=70.0),
            ]

            self.patients = [
                PatientRecord(
                    id="PAT-101",
                    alias="Synthetic-Patient-A",
                    age_group="Adult (30-45)",
                    blood_group="O-",
                    assigned_facility_id="FAC-CENTRAL",
                    status="active",
                    created_at=now,
                ),
                PatientRecord(
                    id="PAT-102",
                    alias="Synthetic-Patient-B",
                    age_group="Senior (60+)",
                    blood_group="A+",
                    assigned_facility_id="FAC-NORTH",
                    status="active",
                    created_at=now,
                ),
            ]

            self.appointments = [
                AppointmentRecord(
                    id="APT-201",
                    patient_id="PAT-101",
                    patient_alias="Synthetic-Patient-A",
                    facility_id="FAC-CENTRAL",
                    department="Endocrinology",
                    scheduled_for="2026-12-09 10:30",
                    status="scheduled",
                    created_at=now,
                )
            ]

            self.blood_requests = [
                BloodRequestRecord(
                    id="BLR-301",
                    facility_id="FAC-EAST",
                    facility_name="Eastvale Community Clinic",
                    blood_group="O-",
                    units=4,
                    clinical_note="Awaiting medical staff cross-match verification.",
                    compatibility_verified_by_human=False,
                    status="pending_verification",
                    created_at=now,
                )
            ]

            self.emergencies = []
            self.transfers = []
            self.audit_log = []
            self._log(
                "system",
                "MediGrid Boot",
                "DEMO_RESET",
                "Initialized MediGrid AI 5-hospital network with synthetic operational records.",
            )
            self.refresh_intelligence()

    def get_forecasts(self) -> list[ForecastResult]:
        with self._lock:
            return compute_forecasts(self.facilities, self.batches, self.emergencies)

    def refresh_intelligence(self) -> tuple[list[ForecastResult], list[TransferRecommendation]]:
        with self._lock:
            forecasts = compute_forecasts(self.facilities, self.batches, self.emergencies)
            decided = [t for t in self.transfers if t.status != TransferStatus.RECOMMENDED]
            fresh = run_milp_optimizer(self.facilities, self.batches, forecasts)
            self.transfers = decided + fresh
            return forecasts, self.transfers

    def create_facility(self, req: FacilityCreate, actor_role: str, actor_name: str) -> Facility:
        with self._lock:
            fac_id = f"FAC-{uuid.uuid4().hex[:5].upper()}"
            fac = Facility(
                id=fac_id,
                name=req.name,
                city_zone=req.city_zone,
                contact_phone=req.contact_phone,
                x=req.x,
                y=req.y,
                icu_beds_total=req.icu_beds_total,
                icu_beds_available=min(req.icu_beds_available, req.icu_beds_total),
                er_beds_total=req.er_beds_total,
                er_beds_available=min(req.er_beds_available, req.er_beds_total),
                cold_chain_capable=req.cold_chain_capable,
                availability_source=AvailabilityFreshness.VERIFIED,
                last_updated_at=_now_iso(),
            )
            self.facilities[fac_id] = fac
            self._log(actor_role, actor_name, "HOSPITAL_REGISTERED", f"Registered {fac.name} ({fac_id}).")
            return fac

    def update_facility_capacity(
        self, fac_id: str, req: FacilityCapacityUpdate, actor_role: str, actor_name: str
    ) -> Facility | None:
        with self._lock:
            fac = self.facilities.get(fac_id)
            if fac is None:
                return None
            fac.icu_beds_available = min(req.icu_beds_available, fac.icu_beds_total)
            fac.er_beds_available = min(req.er_beds_available, fac.er_beds_total)
            fac.availability_source = req.availability_source
            fac.last_updated_at = _now_iso()
            self._log(
                actor_role,
                actor_name,
                "CAPACITY_UPDATED",
                f"{fac.name}: ICU {fac.icu_beds_available}/{fac.icu_beds_total}, ER {fac.er_beds_available}/{fac.er_beds_total} ({fac.availability_source.value}).",
            )
            return fac

    def create_patient(self, req: PatientCreate, actor_role: str, actor_name: str) -> PatientRecord | None:
        with self._lock:
            if req.assigned_facility_id not in self.facilities:
                return None
            pat = PatientRecord(
                id=f"PAT-{uuid.uuid4().hex[:5].upper()}",
                alias=req.alias,
                age_group=req.age_group,
                blood_group=req.blood_group,
                assigned_facility_id=req.assigned_facility_id,
                created_at=_now_iso(),
            )
            self.patients.insert(0, pat)
            self._log(actor_role, actor_name, "PATIENT_CREATED", f"Registered synthetic patient {pat.id}.")
            return pat

    def create_appointment(
        self, req: AppointmentCreate, actor_role: str, actor_name: str
    ) -> AppointmentRecord | None:
        with self._lock:
            pat = next((p for p in self.patients if p.id == req.patient_id), None)
            if pat is None or req.facility_id not in self.facilities:
                return None
            apt = AppointmentRecord(
                id=f"APT-{uuid.uuid4().hex[:5].upper()}",
                patient_id=pat.id,
                patient_alias=pat.alias,
                facility_id=req.facility_id,
                department=req.department,
                scheduled_for=req.scheduled_for,
                created_at=_now_iso(),
            )
            self.appointments.insert(0, apt)
            self._log(actor_role, actor_name, "APPOINTMENT_CREATED", f"Scheduled {apt.id} for {pat.id} ({req.department}).")
            return apt

    def cancel_appointment(
        self, apt_id: str, actor_role: str, actor_name: str
    ) -> AppointmentRecord | None:
        with self._lock:
            apt = next((a for a in self.appointments if a.id == apt_id), None)
            if apt is None:
                return None
            apt.status = "cancelled"
            self._log(actor_role, actor_name, "APPOINTMENT_CANCELLED", f"Cancelled appointment {apt_id}.")
            return apt

    def create_blood_request(
        self, req: BloodRequestCreate, actor_role: str, actor_name: str
    ) -> BloodRequestRecord | None:
        with self._lock:
            fac = self.facilities.get(req.facility_id)
            if fac is None:
                return None
            rec = BloodRequestRecord(
                id=f"BLR-{uuid.uuid4().hex[:5].upper()}",
                facility_id=fac.id,
                facility_name=fac.name,
                blood_group=req.blood_group,
                units=req.units,
                clinical_note=req.clinical_note,
                compatibility_verified_by_human=False,
                status="pending_verification",
                created_at=_now_iso(),
            )
            self.blood_requests.insert(0, rec)
            self._log(
                actor_role,
                actor_name,
                "BLOOD_REQUEST_CREATED",
                f"{rec.id}: {rec.units}u {rec.blood_group} for {fac.name} (pending human cross-match).",
            )
            return rec

    def approve_blood_request(
        self, req_id: str, actor_role: str, actor_name: str
    ) -> BloodRequestRecord | None:
        with self._lock:
            rec = next((r for r in self.blood_requests if r.id == req_id), None)
            if rec is None:
                return None
            rec.compatibility_verified_by_human = True
            rec.status = "approved"
            self._log(
                actor_role,
                actor_name,
                "BLOOD_REQUEST_APPROVED",
                f"{rec.id} human-verified & approved for {rec.units}u {rec.blood_group}.",
            )
            return rec

    def add_batch(self, req: BatchCreate, actor_role: str, actor_name: str) -> MedicineBatch | None:
        with self._lock:
            if req.facility_id not in self.facilities:
                return None
            batch = MedicineBatch(
                batch_id=req.batch_id,
                facility_id=req.facility_id,
                item_id=req.item_id,
                item_name=req.item_name,
                category=req.category,
                supplier=req.supplier,
                quantity=req.quantity,
                safety_stock=req.safety_stock,
                daily_burn_base=req.daily_burn_base,
                expiry_days=req.expiry_days,
                cold_chain_required=req.cold_chain_required,
                unit_cost=req.unit_cost,
                history_30d=_series(req.daily_burn_base, 0.0),
            )
            self.batches.append(batch)
            self._log(actor_role, actor_name, "BATCH_ADDED", f"Added batch {batch.batch_id} ({batch.quantity}u {batch.item_id}).")
            self.refresh_intelligence()
            return batch

    def consume_batch(self, req: BatchConsume, actor_role: str, actor_name: str) -> MedicineBatch | None:
        with self._lock:
            batch = next(
                (b for b in self.batches if b.batch_id == req.batch_id and b.facility_id == req.facility_id),
                None,
            )
            if batch is None:
                return None
            batch.quantity = max(0, batch.quantity - req.units)
            self._log(actor_role, actor_name, "BATCH_CONSUMED", f"Consumed {req.units}u from {batch.batch_id}.")
            self.refresh_intelligence()
            return batch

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
                facility_availability_source=fac.availability_source,
                ambulance_id=amb.id,
                eta_minutes=eta,
                match_score=score,
                match_reason=reason,
                status=EmergencyStatus.EN_ROUTE,
                created_at=_now_iso(),
            )
            self.emergencies.insert(0, case)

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
                f"{em_id} ({req.condition}) -> {fac.name} [{fac.availability_source.value}] via {amb.callsign}.",
            )
            self.refresh_intelligence()
            return case

    def close_emergency(self, em_id: str, actor_role: str, actor_name: str) -> EmergencyCase | None:
        with self._lock:
            em = next((e for e in self.emergencies if e.id == em_id), None)
            if em is None:
                return None
            em.status = EmergencyStatus.RESOLVED
            amb = next((a for a in self.ambulances if a.id == em.ambulance_id), None)
            if amb:
                amb.status = "idle"
                amb.assigned_emergency_id = None
                amb.target_facility_id = None
                amb.eta_minutes = 0
            self._log(actor_role, actor_name, "EMERGENCY_CLOSED", f"Closed emergency {em_id}.")
            self.refresh_intelligence()
            return em

    def decide_transfer(
        self, transfer_id: str, decision: str, note: str, actor_role: str, actor_name: str
    ) -> TransferRecommendation | None:
        with self._lock:
            target = next((t for t in self.transfers if t.id == transfer_id), None)
            if target is None:
                return None

            if decision == "approve":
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
                                supplier=donor_batch.supplier,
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

    def run_what_if_simulation(
        self, req: WhatIfSimulationRequest, actor_role: str, actor_name: str
    ) -> WhatIfSimulationResponse | None:
        """Execute a strictly non-mutating What-If simulation on deep-copied state."""
        with self._lock:
            if req.target_facility_id not in self.facilities:
                return None

            baseline_forecasts = compute_forecasts(self.facilities, self.batches, self.emergencies)
            baseline_crit = len([f for f in baseline_forecasts if f.risk_level == RiskLevel.CRITICAL])

            sim_facilities = copy.deepcopy(self.facilities)
            sim_batches = copy.deepcopy(self.batches)
            sim_emergencies = copy.deepcopy(self.emergencies)

            target_fac = sim_facilities[req.target_facility_id]
            target_fac.surge_multiplier = round(
                min(5.0, target_fac.surge_multiplier * req.demand_surge_multiplier), 2
            )
            target_fac.icu_beds_available = max(
                0, round(target_fac.icu_beds_available * (1.0 - req.bed_reduction_pct / 100.0))
            )

            # Simulate supply delay reducing effective available stock at target facility
            if req.supply_delay_days > 0:
                for b in sim_batches:
                    if b.facility_id == req.target_facility_id:
                        b.quantity = max(0, b.quantity - round(b.daily_burn_base * req.supply_delay_days * 0.5))

            sim_forecasts = compute_forecasts(sim_facilities, sim_batches, sim_emergencies)
            sim_transfers = run_milp_optimizer(sim_facilities, sim_batches, sim_forecasts)
            sim_crit = len([f for f in sim_forecasts if f.risk_level == RiskLevel.CRITICAL])

            self._log(
                actor_role,
                actor_name,
                "WHAT_IF_SIMULATION",
                f"Hypothetical simulation on {target_fac.name} (surge {req.demand_surge_multiplier}x, delay {req.supply_delay_days}d). Production untouched.",
            )

            return WhatIfSimulationResponse(
                target_facility_name=target_fac.name,
                baseline_critical_count=baseline_crit,
                simulated_critical_count=sim_crit,
                simulated_milp_transfers_needed=len(sim_transfers),
                projected_icu_beds_available=target_fac.icu_beds_available,
                simulated_forecasts=sim_forecasts,
                simulated_transfers=sim_transfers,
            )


store = NetworkStore()
