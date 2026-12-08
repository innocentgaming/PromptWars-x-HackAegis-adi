export type UserRole =
  | "system_admin"
  | "hospital_admin"
  | "doctor"
  | "emergency_coordinator"
  | "inventory_manager"
  | "analyst";

export interface Facility {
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
  surge_multiplier: number;
  availability_source: "verified" | "reported" | "unknown";
  last_updated_at: string;
}

export interface MedicineBatch {
  batch_id: string;
  facility_id: string;
  item_id: string;
  item_name: string;
  category: "medicine" | "blood" | "oxygen";
  supplier: string;
  quantity: number;
  safety_stock: number;
  daily_burn_base: number;
  expiry_days: number;
  cold_chain_required: boolean;
  unit_cost: number;
}

export interface AmbulanceUnit {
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

export interface EmergencyCase {
  id: string;
  patient_alias: string;
  condition: string;
  severity: "critical" | "high" | "moderate";
  required_item_id: string;
  required_units: number;
  origin_x: number;
  origin_y: number;
  assigned_facility_id: string;
  assigned_facility_name: string;
  facility_availability_source: "verified" | "reported" | "unknown";
  ambulance_id: string;
  eta_minutes: number;
  match_score: number;
  match_reason: string;
  status: string;
  created_at: string;
}

export interface PatientRecord {
  id: string;
  alias: string;
  age_group: string;
  blood_group: string;
  assigned_facility_id: string;
  status: "active" | "discharged";
  created_at: string;
}

export interface AppointmentRecord {
  id: string;
  patient_id: string;
  patient_alias: string;
  facility_id: string;
  department: string;
  scheduled_for: string;
  status: "scheduled" | "completed" | "cancelled";
  created_at: string;
}

export interface BloodRequestRecord {
  id: string;
  facility_id: string;
  facility_name: string;
  blood_group: string;
  units: number;
  clinical_note: string;
  compatibility_verified_by_human: boolean;
  status: "pending_verification" | "approved" | "rejected";
  created_at: string;
}

export interface ForecastResult {
  facility_id: string;
  facility_name: string;
  item_id: string;
  item_name: string;
  current_stock: number;
  safety_stock: number;
  predicted_daily_burn: number;
  surge_uplift_pct: number;
  days_remaining: number;
  ci_90_low: number;
  ci_90_high: number;
  risk_level: "critical" | "warning" | "stable";
  is_anomaly: boolean;
  anomaly_score: number;
  anomaly_note: string;
  holdout_mae: number;
  baseline_mae: number;
  holdout_wape: number;
  model_used: string;
  model_version: string;
  generated_at: string;
}

export interface TransferRecommendation {
  id: string;
  from_facility_id: string;
  from_facility_name: string;
  to_facility_id: string;
  to_facility_name: string;
  item_id: string;
  item_name: string;
  batch_id: string;
  quantity: number;
  estimated_cost: number;
  cold_chain_verified: boolean;
  fefo_expiry_days: number;
  urgency_reason: string;
  assumptions: string;
  status: "recommended" | "approved" | "rejected" | "escalated";
}

export interface AuditEntry {
  id: string;
  timestamp: string;
  actor_role: string;
  actor_name: string;
  action: string;
  detail: string;
}

export interface NetworkOverview {
  facilities: Facility[];
  batches: MedicineBatch[];
  ambulances: AmbulanceUnit[];
  emergencies: EmergencyCase[];
  patients: PatientRecord[];
  appointments: AppointmentRecord[];
  blood_requests: BloodRequestRecord[];
  forecasts: ForecastResult[];
  transfers: TransferRecommendation[];
  audit_log: AuditEntry[];
}

export interface AgentReport {
  agent_name: string;
  status: "ok" | "degraded";
  summary: string;
  findings: string[];
}

export interface OrchestratorBrief {
  generated_at: string;
  synthesis_mode: "gemini-flash" | "deterministic-rag";
  executive_summary: string;
  rag_protocols: string[];
  agent_reports: AgentReport[];
  recommended_actions: string[];
  safety_notice: string;
}

export interface WhatIfSimulationResponse {
  hypothetical_label: string;
  target_facility_name: string;
  baseline_critical_count: number;
  simulated_critical_count: number;
  simulated_milp_transfers_needed: number;
  projected_icu_beds_available: number;
  simulated_forecasts: ForecastResult[];
  simulated_transfers: TransferRecommendation[];
}
