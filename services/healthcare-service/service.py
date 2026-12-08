"""Healthcare Operations Service — Auth, Hospitals, Patients, Appointments, Emergencies, Ambulances, Blood Bank."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from database.models import (
    AmbulanceModel,
    AppointmentModel,
    BloodInventoryModel,
    BloodRequestModel,
    EmergencyRequestModel,
    HospitalModel,
    PatientModel,
    RevokedTokenModel,
    UserModel,
)


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _enforce_org_access(actor_org: str, actor_role: str, resource_org: str) -> None:
    if actor_role == "system_admin" or actor_org == "ORG-ALL":
        return
    if actor_org != resource_org:
        raise PermissionError(f"Organization '{actor_org}' cannot access resource in '{resource_org}'.")


# --- Auth & Users ---
def revoke_token(db: Session, jti: str) -> None:
    if db.get(RevokedTokenModel, jti) is None:
        db.add(RevokedTokenModel(jti=jti, revoked_at=_now()))
        db.commit()


def is_token_revoked(db: Session, jti: str) -> bool:
    return db.get(RevokedTokenModel, jti) is not None


def get_user_by_username(db: Session, username: str) -> UserModel | None:
    return db.query(UserModel).filter(UserModel.username == username.strip().lower()).first()


def list_users(db: Session, organization_id: str, actor_role: str) -> list[UserModel]:
    q = db.query(UserModel)
    if actor_role != "system_admin" and organization_id != "ORG-ALL":
        q = q.filter(UserModel.organization_id == organization_id)
    return list(q.order_by(UserModel.username.asc()).all())


def create_user(
    db: Session,
    *,
    username: str,
    full_name: str,
    password_hash: str,
    role: str,
    organization_id: str,
) -> UserModel:
    if get_user_by_username(db, username) is not None:
        raise ValueError(f"Username '{username}' already exists.")
    user = UserModel(
        id=f"USR-{uuid.uuid4().hex[:6].upper()}",
        username=username.strip().lower(),
        full_name=full_name,
        password_hash=password_hash,
        role=role,
        organization_id=organization_id,
        is_active=True,
        created_at=_now(),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def update_user_role(db: Session, user_id: str, role: str, is_active: bool) -> UserModel | None:
    user = db.get(UserModel, user_id)
    if user is None:
        return None
    user.role = role
    user.is_active = is_active
    db.commit()
    db.refresh(user)
    return user


# --- Hospitals ---
def create_hospital(db: Session, data: dict[str, object]) -> HospitalModel:
    if db.query(HospitalModel).filter(HospitalModel.name == data["name"]).first() is not None:
        raise ValueError(f"Hospital '{data['name']}' already exists.")
    hosp = HospitalModel(
        id=f"FAC-{uuid.uuid4().hex[:5].upper()}",
        organization_id=str(data.get("organization_id", "ORG-METRO")),
        name=str(data["name"]),
        city_zone=str(data["city_zone"]),
        contact_phone=str(data.get("contact_phone", "+91-11-4000-0100")),
        x=float(data.get("x", 50.0)),  # type: ignore[arg-type]
        y=float(data.get("y", 50.0)),  # type: ignore[arg-type]
        icu_beds_total=int(data["icu_beds_total"]),  # type: ignore[arg-type]
        icu_beds_available=int(data["icu_beds_available"]),  # type: ignore[arg-type]
        er_beds_total=int(data["er_beds_total"]),  # type: ignore[arg-type]
        er_beds_available=int(data["er_beds_available"]),  # type: ignore[arg-type]
        cold_chain_capable=bool(data.get("cold_chain_capable", True)),
        availability_source=str(data.get("availability_source", "verified")),
        last_updated_at=_now(),
    )
    db.add(hosp)
    db.commit()
    db.refresh(hosp)
    return hosp


def get_hospital(db: Session, hospital_id: str) -> HospitalModel | None:
    return db.get(HospitalModel, hospital_id)


def list_hospitals(
    db: Session, *, city_zone: str = "", availability_source: str = ""
) -> list[HospitalModel]:
    q = db.query(HospitalModel)
    if city_zone:
        q = q.filter(HospitalModel.city_zone.ilike(f"%{city_zone}%"))
    if availability_source:
        q = q.filter(HospitalModel.availability_source == availability_source)
    return list(q.order_by(HospitalModel.name.asc()).all())


def update_hospital(
    db: Session, hospital_id: str, data: dict[str, object], actor_org: str, actor_role: str
) -> HospitalModel | None:
    hosp = db.get(HospitalModel, hospital_id)
    if hosp is None:
        return None
    _enforce_org_access(actor_org, actor_role, hosp.organization_id)
    for field in ("name", "city_zone", "contact_phone", "cold_chain_capable", "availability_source"):
        if field in data and data[field] is not None:
            setattr(hosp, field, data[field])
    if "icu_beds_available" in data and data["icu_beds_available"] is not None:
        hosp.icu_beds_available = min(int(data["icu_beds_available"]), hosp.icu_beds_total)  # type: ignore[arg-type]
    if "er_beds_available" in data and data["er_beds_available"] is not None:
        hosp.er_beds_available = min(int(data["er_beds_available"]), hosp.er_beds_total)  # type: ignore[arg-type]
    hosp.last_updated_at = _now()
    db.commit()
    db.refresh(hosp)
    return hosp


# --- Patients ---
def register_patient(
    db: Session,
    *,
    alias: str,
    age_group: str,
    blood_group: str,
    assigned_facility_id: str,
    organization_id: str,
) -> PatientModel:
    if db.get(HospitalModel, assigned_facility_id) is None:
        raise LookupError("Assigned hospital not found.")
    now = _now()
    pat = PatientModel(
        id=f"PAT-{uuid.uuid4().hex[:5].upper()}",
        organization_id=organization_id,
        alias=alias,
        age_group=age_group,
        blood_group=blood_group,
        assigned_facility_id=assigned_facility_id,
        status="active",
        created_at=now,
        updated_at=now,
    )
    db.add(pat)
    db.commit()
    db.refresh(pat)
    return pat


def get_patient(db: Session, patient_id: str, actor_org: str, actor_role: str) -> PatientModel | None:
    pat = db.get(PatientModel, patient_id)
    if pat is None:
        return None
    _enforce_org_access(actor_org, actor_role, pat.organization_id)
    return pat


def update_patient(
    db: Session, patient_id: str, data: dict[str, object], actor_org: str, actor_role: str
) -> PatientModel | None:
    pat = db.get(PatientModel, patient_id)
    if pat is None:
        return None
    _enforce_org_access(actor_org, actor_role, pat.organization_id)
    for field in ("alias", "age_group", "status"):
        if field in data and data[field] is not None:
            setattr(pat, field, data[field])
    pat.updated_at = _now()
    db.commit()
    db.refresh(pat)
    return pat


def search_patients(
    db: Session,
    *,
    q_text: str = "",
    page: int = 1,
    page_size: int = 20,
    actor_org: str,
    actor_role: str,
) -> tuple[list[PatientModel], int]:
    q = db.query(PatientModel)
    if actor_role != "system_admin" and actor_org != "ORG-ALL":
        q = q.filter(PatientModel.organization_id == actor_org)
    if q_text.strip():
        term = f"%{q_text.strip()}%"
        q = q.filter(PatientModel.alias.ilike(term) | PatientModel.id.ilike(term))
    total = q.count()
    items = list(
        q.order_by(PatientModel.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return items, total


# --- Appointments ---
def create_appointment(
    db: Session,
    *,
    patient_id: str,
    facility_id: str,
    department: str,
    scheduled_for: str,
    organization_id: str,
) -> AppointmentModel:
    if db.get(PatientModel, patient_id) is None or db.get(HospitalModel, facility_id) is None:
        raise LookupError("Patient or hospital not found.")
    now = _now()
    history = [{"event": "scheduled", "at": now, "scheduled_for": scheduled_for}]
    apt = AppointmentModel(
        id=f"APT-{uuid.uuid4().hex[:5].upper()}",
        organization_id=organization_id,
        patient_id=patient_id,
        facility_id=facility_id,
        department=department,
        scheduled_for=scheduled_for,
        status="scheduled",
        history_json=json.dumps(history),
        created_at=now,
        updated_at=now,
    )
    db.add(apt)
    db.commit()
    db.refresh(apt)
    return apt


def transition_appointment(
    db: Session,
    *,
    appointment_id: str,
    new_status: str,
    scheduled_for: str | None,
    actor_org: str,
    actor_role: str,
) -> AppointmentModel | None:
    apt = db.get(AppointmentModel, appointment_id)
    if apt is None:
        return None
    _enforce_org_access(actor_org, actor_role, apt.organization_id)
    now = _now()
    history = json.loads(apt.history_json or "[]")
    if scheduled_for:
        apt.scheduled_for = scheduled_for
    apt.status = new_status
    apt.updated_at = now
    history.append({"event": new_status, "at": now, "scheduled_for": apt.scheduled_for})
    apt.history_json = json.dumps(history)
    db.commit()
    db.refresh(apt)
    return apt


def list_appointments(db: Session, actor_org: str, actor_role: str) -> list[AppointmentModel]:
    q = db.query(AppointmentModel)
    if actor_role != "system_admin" and actor_org != "ORG-ALL":
        q = q.filter(AppointmentModel.organization_id == actor_org)
    return list(q.order_by(AppointmentModel.created_at.desc()).all())


def list_emergencies(db: Session) -> list[EmergencyRequestModel]:
    return list(db.query(EmergencyRequestModel).order_by(EmergencyRequestModel.created_at.desc()).all())


def list_ambulances(db: Session) -> list[AmbulanceModel]:
    return list(db.query(AmbulanceModel).order_by(AmbulanceModel.callsign.asc()).all())


# --- Emergency Operations (10-State Lifecycle) ---
ALLOWED_EMERGENCY_TRANSITIONS: dict[str, set[str]] = {
    "CREATED": {"REVIEWED", "ESCALATED", "CANCELLED", "REJECTED"},
    "REVIEWED": {"RESOURCE_CHECKED", "ESCALATED", "CANCELLED", "REJECTED"},
    "RESOURCE_CHECKED": {"AWAITING_APPROVAL", "ESCALATED", "CANCELLED", "REJECTED"},
    "AWAITING_APPROVAL": {"APPROVED", "REJECTED", "ESCALATED", "CANCELLED"},
    "APPROVED": {"IN_PROGRESS", "ESCALATED", "CANCELLED"},
    "IN_PROGRESS": {"COMPLETED", "ESCALATED"},
    "ESCALATED": {"REVIEWED", "AWAITING_APPROVAL", "APPROVED", "COMPLETED", "REJECTED", "CANCELLED"},
    "COMPLETED": set(),
    "REJECTED": set(),
    "CANCELLED": set(),
}


def create_emergency(
    db: Session,
    *,
    patient_alias: str,
    condition: str,
    severity: str,
    required_item_id: str,
    required_units: int,
    organization_id: str,
) -> EmergencyRequestModel:
    now = _now()
    hosp = (
        db.query(HospitalModel)
        .filter(HospitalModel.icu_beds_available > 0)
        .order_by(HospitalModel.icu_beds_available.desc())
        .first()
    )
    timeline = [{"state": "CREATED", "at": now, "note": "Emergency operational request created"}]
    em = EmergencyRequestModel(
        id=f"SOS-{uuid.uuid4().hex[:5].upper()}",
        organization_id=organization_id,
        patient_alias=patient_alias,
        condition=condition,
        severity=severity,
        required_item_id=required_item_id,
        required_units=required_units,
        assigned_facility_id=hosp.id if hosp else None,
        facility_availability_source=hosp.availability_source if hosp else "unknown",
        status="CREATED",
        timeline_json=json.dumps(timeline),
        created_at=now,
        updated_at=now,
    )
    db.add(em)
    db.commit()
    db.refresh(em)
    return em


def transition_emergency_state(
    db: Session,
    *,
    emergency_id: str,
    target_state: str,
    actor_name: str,
    escalated_to: str | None = None,
    note: str = "",
) -> EmergencyRequestModel | None:
    em = db.get(EmergencyRequestModel, emergency_id)
    if em is None:
        return None
    allowed = ALLOWED_EMERGENCY_TRANSITIONS.get(em.status, set())
    if target_state not in allowed:
        raise ValueError(f"Invalid lifecycle transition: {em.status} -> {target_state}.")
    now = _now()
    timeline = json.loads(em.timeline_json or "[]")
    em.status = target_state
    if target_state == "ESCALATED":
        em.escalated_to = escalated_to or "On-Call Medical Staff"
    if note:
        em.approval_note = note[:240]
    em.updated_at = now
    timeline.append({"state": target_state, "at": now, "by": actor_name, "note": note})
    em.timeline_json = json.dumps(timeline)
    db.commit()
    db.refresh(em)
    return em


def update_emergency_workflow(
    db: Session,
    *,
    emergency_id: str,
    action: str,
    escalated_to: str | None = None,
    note: str = "",
) -> EmergencyRequestModel | None:
    action_to_state = {
        "review": "REVIEWED",
        "check": "RESOURCE_CHECKED",
        "await": "AWAITING_APPROVAL",
        "escalate": "ESCALATED",
        "approve": "APPROVED",
        "start": "IN_PROGRESS",
        "close": "COMPLETED",
        "complete": "COMPLETED",
        "reject": "REJECTED",
        "cancel": "CANCELLED",
    }
    target = action_to_state.get(action.lower())
    if target is None:
        raise ValueError(f"Unsupported emergency action '{action}'.")
    em = db.get(EmergencyRequestModel, emergency_id)
    if em is None:
        return None
    # Allow direct legacy shortcut close/approve from CREATED/ESCALATED via explicit workflow
    if target == "COMPLETED" and em.status in {"CREATED", "REVIEWED", "RESOURCE_CHECKED", "AWAITING_APPROVAL", "APPROVED"}:
        em.status = "IN_PROGRESS"
        db.flush()
    elif target == "APPROVED" and em.status in {"CREATED", "REVIEWED", "RESOURCE_CHECKED"}:
        em.status = "AWAITING_APPROVAL"
        db.flush()
    return transition_emergency_state(
        db,
        emergency_id=emergency_id,
        target_state=target,
        actor_name="Authorized Operator",
        escalated_to=escalated_to,
        note=note,
    )


# --- Ambulances ---
def register_ambulance(
    db: Session, *, callsign: str, organization_id: str, x: float = 50.0, y: float = 50.0
) -> AmbulanceModel:
    if db.query(AmbulanceModel).filter(AmbulanceModel.callsign == callsign).first() is not None:
        raise ValueError(f"Ambulance callsign '{callsign}' already exists.")
    amb = AmbulanceModel(
        id=f"AMB-{uuid.uuid4().hex[:5].upper()}",
        organization_id=organization_id,
        callsign=callsign,
        status="idle",
        x=x,
        y=y,
        trip_status="standby",
        history_json="[]",
    )
    db.add(amb)
    db.commit()
    db.refresh(amb)
    return amb


def ambulance_assignment_step(
    db: Session,
    *,
    ambulance_id: str,
    step: str,
    emergency_id: str | None = None,
    target_facility_id: str | None = None,
    trip_status: str | None = None,
) -> AmbulanceModel | None:
    amb = db.get(AmbulanceModel, ambulance_id)
    if amb is None:
        return None
    now = _now()
    history = json.loads(amb.history_json or "[]")
    if step == "request":
        amb.status = "assignment_requested"
        amb.assigned_emergency_id = emergency_id
        amb.target_facility_id = target_facility_id
        amb.trip_status = "awaiting_approval"
    elif step == "approve":
        amb.status = "en_route"
        amb.trip_status = "dispatched"
        if amb.assigned_emergency_id:
            em = db.get(EmergencyRequestModel, amb.assigned_emergency_id)
            if em:
                em.ambulance_id = amb.id
                em.status = "IN_PROGRESS"
                em.updated_at = now
    elif step == "track":
        amb.trip_status = trip_status or amb.trip_status
        if trip_status == "arrived":
            amb.status = "on_scene"
        elif trip_status == "completed":
            amb.status = "idle"
            amb.assigned_emergency_id = None
    history.append({"step": step, "status": amb.status, "trip_status": amb.trip_status, "at": now})
    amb.history_json = json.dumps(history)
    db.commit()
    db.refresh(amb)
    return amb


# --- Blood Bank ---
def list_blood_inventory(db: Session, facility_id: str = "") -> list[BloodInventoryModel]:
    q = db.query(BloodInventoryModel)
    if facility_id:
        q = q.filter(BloodInventoryModel.facility_id == facility_id)
    return list(q.order_by(BloodInventoryModel.expiry_date.asc()).all())


def create_blood_request(
    db: Session,
    *,
    facility_id: str,
    blood_group: str,
    units: int,
    clinical_note: str,
    organization_id: str,
) -> BloodRequestModel:
    if db.get(HospitalModel, facility_id) is None:
        raise LookupError("Hospital not found.")
    rec = BloodRequestModel(
        id=f"BLR-{uuid.uuid4().hex[:5].upper()}",
        organization_id=organization_id,
        facility_id=facility_id,
        blood_group=blood_group,
        units=units,
        clinical_note=clinical_note,
        compatibility_verified_by_human=False,
        status="pending_verification",
        created_at=_now(),
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


def approve_blood_request(
    db: Session, *, request_id: str, approved_by: str, compatibility_verified: bool
) -> BloodRequestModel | None:
    if not compatibility_verified:
        raise ValueError("Explicit human compatibility verification is required before blood approval.")
    rec = db.get(BloodRequestModel, request_id)
    if rec is None:
        return None
    rec.compatibility_verified_by_human = True
    rec.status = "approved"
    rec.approved_by = approved_by
    db.commit()
    db.refresh(rec)
    return rec
