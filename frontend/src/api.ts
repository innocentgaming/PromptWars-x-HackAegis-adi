import type {
  AppointmentRecord,
  BloodRequestRecord,
  EmergencyCase,
  NetworkOverview,
  OrchestratorBrief,
  PatientRecord,
  TransferRecommendation,
  UserRole,
  WhatIfSimulationResponse,
} from "./types";

const API_BASE =
  (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, "") ||
  "http://localhost:8000";

async function request<T>(
  path: string,
  options: RequestInit = {},
  token?: string
): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  const resp = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: { ...headers, ...(options.headers as Record<string, string> | undefined) },
  });
  if (!resp.ok) {
    const payload = await resp.json().catch(() => ({ detail: resp.statusText }));
    throw new Error(payload.detail || `Request failed (${resp.status})`);
  }
  return resp.json() as Promise<T>;
}

export async function createSession(
  role: UserRole,
  actorName: string
): Promise<{ token: string; role: UserRole; actor_name: string }> {
  return request("/api/auth/session", {
    method: "POST",
    body: JSON.stringify({ role, actor_name: actorName }),
  });
}

export async function fetchNetworkOverview(token: string): Promise<NetworkOverview> {
  return request("/api/network/overview", {}, token);
}

export async function dispatchEmergency(
  token: string,
  payload: {
    patient_alias: string;
    condition: string;
    severity: "critical" | "high" | "moderate";
    required_item_id: string;
    required_units: number;
    origin_x: number;
    origin_y: number;
  }
): Promise<EmergencyCase> {
  return request("/api/emergencies", { method: "POST", body: JSON.stringify(payload) }, token);
}

export async function closeEmergency(token: string, emergencyId: string): Promise<EmergencyCase> {
  return request(`/api/emergencies/${encodeURIComponent(emergencyId)}/close`, { method: "POST" }, token);
}

export async function createPatient(
  token: string,
  payload: { alias: string; age_group: string; blood_group: string; assigned_facility_id: string }
): Promise<PatientRecord> {
  return request("/api/patients", { method: "POST", body: JSON.stringify(payload) }, token);
}

export async function createAppointment(
  token: string,
  payload: { patient_id: string; facility_id: string; department: string; scheduled_for: string }
): Promise<AppointmentRecord> {
  return request("/api/appointments", { method: "POST", body: JSON.stringify(payload) }, token);
}

export async function cancelAppointment(token: string, appointmentId: string): Promise<AppointmentRecord> {
  return request(`/api/appointments/${encodeURIComponent(appointmentId)}/cancel`, { method: "POST" }, token);
}

export async function createBloodRequest(
  token: string,
  payload: { facility_id: string; blood_group: string; units: number; clinical_note: string }
): Promise<BloodRequestRecord> {
  return request("/api/blood-bank/requests", { method: "POST", body: JSON.stringify(payload) }, token);
}

export async function approveBloodRequest(token: string, requestId: string): Promise<BloodRequestRecord> {
  return request(`/api/blood-bank/requests/${encodeURIComponent(requestId)}/approve`, { method: "POST" }, token);
}

export async function decideTransfer(
  token: string,
  transferId: string,
  decision: "approve" | "reject" | "escalate",
  note = ""
): Promise<TransferRecommendation> {
  return request(
    `/api/transfers/${encodeURIComponent(transferId)}/decide`,
    { method: "POST", body: JSON.stringify({ decision, note }) },
    token
  );
}

export async function fetchOrchestratorBrief(
  token: string,
  focusFacilityId?: string,
  question = ""
): Promise<OrchestratorBrief> {
  return request(
    "/api/orchestrator/brief",
    {
      method: "POST",
      body: JSON.stringify({ focus_facility_id: focusFacilityId || null, question }),
    },
    token
  );
}

export async function runWhatIfSimulation(
  token: string,
  payload: {
    target_facility_id: string;
    demand_surge_multiplier: number;
    supply_delay_days: number;
    bed_reduction_pct: number;
  }
): Promise<WhatIfSimulationResponse> {
  return request("/api/simulations/what-if", { method: "POST", body: JSON.stringify(payload) }, token);
}

export async function resetDemo(token: string): Promise<{ status: string }> {
  return request("/api/demo/reset", { method: "POST" }, token);
}
