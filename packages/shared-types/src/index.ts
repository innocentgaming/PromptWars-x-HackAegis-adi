export type UserRole =
  | "system_admin"
  | "hospital_admin"
  | "doctor"
  | "emergency_coordinator"
  | "inventory_manager"
  | "analyst";

export type AvailabilitySource = "verified" | "reported" | "unknown";
export type RiskLevel = "critical" | "warning" | "stable";

export interface ApiErrorDetail {
  code: string;
  message: string;
  request_id: string;
  timestamp: string;
}

export interface ApiErrorResponse {
  error: ApiErrorDetail;
}

export interface Hospital {
  id: string;
  name: string;
  city_zone: string;
  contact_phone: string;
  x: number;
  y: number;
  icu_beds_total: number;
  icu_beds_available: number;
  er_beds_total: number;
  er_beds_available: number;
  cold_chain_capable: boolean;
  availability_source: AvailabilitySource;
  last_updated_at: string;
}

export interface Patient {
  id: string;
  alias: string;
  age_group: string;
  blood_group: "A+" | "A-" | "B+" | "B-" | "O+" | "O-" | "AB+" | "AB-";
  assigned_facility_id: string;
  status: "active" | "discharged";
}

export interface EmergencyRequest {
  id: string;
  patient_alias: string;
  condition: string;
  severity: "critical" | "high" | "moderate";
  required_item_id: string;
  required_units: number;
  assigned_facility_id: string;
  facility_availability_source: AvailabilitySource;
  ambulance_id: string;
  eta_minutes: number;
  status: "dispatched" | "en_route" | "arrived" | "resolved" | "escalated";
}

export interface Ambulance {
  id: string;
  callsign: string;
  status: "idle" | "en_route" | "on_scene";
  x: number;
  y: number;
  assigned_emergency_id: string | null;
  target_facility_id: string | null;
  eta_minutes: number;
  location_source: string;
}

export interface Medicine {
  item_id: string;
  item_name: string;
  category: "medicine" | "blood" | "oxygen";
  cold_chain_required: boolean;
  unit_cost: number;
}

export interface InventoryBatch {
  batch_id: string;
  facility_id: string;
  item_id: string;
  supplier: string;
  quantity: number;
  safety_stock: number;
  expiry_days: number;
}

export interface Forecast {
  facility_id: string;
  item_id: string;
  predicted_daily_burn: number;
  days_remaining: number;
  ci_90_low: number;
  ci_90_high: number;
  risk_level: RiskLevel;
  holdout_mae: number;
  baseline_mae: number;
  holdout_wape: number;
  is_anomaly: boolean;
  model_used: string;
  model_version: string;
  generated_at: string;
}

export interface OptimizationRecommendation {
  id: string;
  from_facility_id: string;
  to_facility_id: string;
  item_id: string;
  batch_id: string;
  quantity: number;
  cold_chain_verified: boolean;
  fefo_expiry_days: number;
  assumptions: string;
  status: "recommended" | "approved" | "rejected" | "escalated";
}

export interface Approval {
  target_id: string;
  decision: "approve" | "reject" | "escalate";
  note: string;
  approved_by_role: UserRole;
  compatibility_verified_by_human: boolean;
}

export interface AuditEvent {
  id: string;
  timestamp: string;
  actor_role: string;
  actor_name: string;
  action: string;
  detail: string;
}

export type EmergencyLifecycleStatus =
  | "CREATED"
  | "REVIEWED"
  | "RESOURCE_CHECKED"
  | "AWAITING_APPROVAL"
  | "APPROVED"
  | "IN_PROGRESS"
  | "COMPLETED"
  | "REJECTED"
  | "CANCELLED"
  | "ESCALATED";

export type FreshnessStatus = "CONFIRMED" | "REPORTED" | "STALE" | "UNKNOWN";

export interface HospitalReadiness {
  hospital_id: string;
  hospital_name: string;
  city_zone: string;
  icu_beds_available: number;
  icu_beds_total: number;
  er_beds_available: number;
  er_beds_total: number;
  usable_stock_for_request: number;
  freshness: FreshnessStatus;
  data_source: string;
  last_updated_at: string;
}

export interface ApprovalRecord {
  id: string;
  target_type: "emergency" | "ambulance" | "medicine_transfer" | "blood_transfer";
  target_id: string;
  decision: "approve" | "reject";
  reason: string;
  idempotency_key: string;
  actor_role: UserRole;
  actor_name: string;
  created_at: string;
}
