export type UserRole = "patient" | "ambulance" | "hospital" | "doctor" | "admin";

export interface Facility {
  id: string;
  name: string;
  city_zone: string;
  x: number;
  y: number;
  icu_beds_total: number;
  icu_beds_available: number;
  er_beds_total: number;
  er_beds_available: number;
  cold_chain_capable: boolean;
  surge_multiplier: number;
}

export interface MedicineBatch {
  batch_id: string;
  facility_id: string;
  item_id: string;
  item_name: string;
  category: "medicine" | "blood" | "oxygen";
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
  ambulance_id: string;
  eta_minutes: number;
  match_score: number;
  match_reason: string;
  status: string;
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
  holdout_mae: number;
  holdout_wape: number;
  model_used: string;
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
  forecasts: ForecastResult[];
  transfers: TransferRecommendation[];
  audit_log: AuditEntry[];
  simulation_step: number;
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
}

export interface SimulationStepResponse {
  step: number;
  title: string;
  description: string;
  events_triggered: string[];
}
