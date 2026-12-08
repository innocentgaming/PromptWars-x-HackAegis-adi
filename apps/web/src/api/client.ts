import type { UserRole } from "../../../../packages/shared-types/src/index";

const API_BASE =
  (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, "") ||
  "http://localhost:8000";

async function apiFetch<T>(path: string, options: RequestInit = {}, token?: string): Promise<T> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  const resp = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: { ...headers, ...(options.headers as Record<string, string> | undefined) },
  });
  if (!resp.ok) {
    const errBody = await resp.json().catch(() => null);
    const msg = errBody?.error?.message || errBody?.detail || `HTTP ${resp.status}`;
    throw new Error(msg);
  }
  return resp.json() as Promise<T>;
}

export interface AuthSession {
  token: string;
  user: { id: string; username: string; full_name: string; role: UserRole; organization_id: string };
}

export const api = {
  health: () => apiFetch<{ status: string }>("/health"),
  login: (username: string, password: string) =>
    apiFetch<AuthSession>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),
  logout: (token: string) => apiFetch<{ status: string }>("/api/v1/auth/logout", { method: "POST" }, token),

  listHospitals: (token: string, zone = "") =>
    apiFetch<any[]>(`/api/v1/hospitals${zone ? `?city_zone=${encodeURIComponent(zone)}` : ""}`, {}, token),
  createHospital: (token: string, body: Record<string, unknown>) =>
    apiFetch<any>("/api/v1/hospitals", { method: "POST", body: JSON.stringify(body) }, token),
  updateHospital: (token: string, id: string, body: Record<string, unknown>) =>
    apiFetch<any>(`/api/v1/hospitals/${id}`, { method: "PATCH", body: JSON.stringify(body) }, token),

  listPatients: (token: string, q = "", page = 1) =>
    apiFetch<{ items: any[]; total: number; page: number; page_size: number }>(
      `/api/v1/patients?q=${encodeURIComponent(q)}&page=${page}&page_size=10`,
      {},
      token
    ),
  createPatient: (token: string, body: Record<string, unknown>) =>
    apiFetch<any>("/api/v1/patients", { method: "POST", body: JSON.stringify(body) }, token),

  listAppointments: (token: string) => apiFetch<any[]>("/api/v1/appointments", {}, token),
  createAppointment: (token: string, body: Record<string, unknown>) =>
    apiFetch<any>("/api/v1/appointments", { method: "POST", body: JSON.stringify(body) }, token),
  transitionAppointment: (token: string, id: string, action: "confirm" | "cancel") =>
    apiFetch<any>(`/api/v1/appointments/${id}/${action}`, { method: "POST" }, token),

  listEmergencies: (token: string) => apiFetch<any[]>("/api/v1/emergencies", {}, token),
  createEmergency: (token: string, body: Record<string, unknown>) =>
    apiFetch<any>("/api/v1/emergencies", { method: "POST", body: JSON.stringify(body) }, token),
  actionEmergency: (token: string, id: string, action: "escalate" | "approve" | "close", note = "") =>
    apiFetch<any>(`/api/v1/emergencies/${id}/${action}`, { method: "POST", body: JSON.stringify({ note }) }, token),

  listAmbulances: (token: string) => apiFetch<any[]>("/api/v1/ambulances", {}, token),
  requestAmbulance: (token: string, id: string, emergency_id: string, target_facility_id: string) =>
    apiFetch<any>(
      `/api/v1/ambulances/${id}/request-assignment`,
      { method: "POST", body: JSON.stringify({ emergency_id, target_facility_id }) },
      token
    ),
  approveAmbulance: (token: string, id: string) =>
    apiFetch<any>(`/api/v1/ambulances/${id}/approve-assignment`, { method: "POST" }, token),

  listBloodInventory: (token: string) => apiFetch<any[]>("/api/v1/blood-bank/inventory", {}, token),

  listMedicines: (token: string) => apiFetch<any[]>("/api/v1/medicines", {}, token),
  listBatches: (token: string) => apiFetch<any[]>("/api/v1/inventory/batches", {}, token),
  createBatch: (token: string, body: Record<string, unknown>) =>
    apiFetch<any>("/api/v1/inventory/batches", { method: "POST", body: JSON.stringify(body) }, token),
  consumeFefo: (token: string, body: Record<string, unknown>) =>
    apiFetch<any>("/api/v1/inventory/consume-fefo", { method: "POST", body: JSON.stringify(body) }, token),
  listTransfers: (token: string) => apiFetch<any[]>("/api/v1/inventory/transfers", {}, token),
  createTransfer: (token: string, body: Record<string, unknown>) =>
    apiFetch<any>("/api/v1/inventory/transfers", { method: "POST", body: JSON.stringify(body) }, token),
  decideTransfer: (token: string, id: string, decision: "approve" | "reject") =>
    apiFetch<any>(`/api/v1/inventory/transfers/${id}/decide`, { method: "POST", body: JSON.stringify({ decision }) }, token),
  listMovements: (token: string) => apiFetch<any[]>("/api/v1/inventory/movements", {}, token),

  listForecasts: (token: string) => apiFetch<any[]>("/api/v1/ai/forecasts", {}, token),
  listOptimizations: (token: string) => apiFetch<any[]>("/api/v1/ai/optimizations", {}, token),
  runSimulation: (token: string, body: Record<string, unknown>) =>
    apiFetch<any>("/api/v1/ai/simulate", { method: "POST", body: JSON.stringify(body) }, token),
  listAuditLogs: (token: string) => apiFetch<any[]>("/api/v1/audit-logs", {}, token),

  getCommandCenter: (token: string) => apiFetch<any>("/api/v1/emergency/command-center", {}, token),
  transitionEmergency: (token: string, id: string, target_state: string, note = "") =>
    apiFetch<any>(`/api/v1/emergencies/${id}/transition`, { method: "POST", body: JSON.stringify({ target_state, note }) }, token),
  submitApproval: (token: string, body: Record<string, unknown>) =>
    apiFetch<any>("/api/v1/approvals", { method: "POST", body: JSON.stringify(body) }, token),
  runAgents: (token: string, query: string) =>
    apiFetch<any>("/api/v1/ai/agents/run", { method: "POST", body: JSON.stringify({ query }) }, token),
  listAgentHistory: (token: string) => apiFetch<any[]>("/api/v1/ai/agents/history", {}, token),
  listSimHistory: (token: string) => apiFetch<any[]>("/api/v1/ai/simulations/history", {}, token),
};
