import type {
  EmergencyCase,
  NetworkOverview,
  OrchestratorBrief,
  SimulationStepResponse,
  TransferRecommendation,
  UserRole,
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
  return request(
    "/api/emergencies",
    { method: "POST", body: JSON.stringify(payload) },
    token
  );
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
      body: JSON.stringify({
        focus_facility_id: focusFacilityId || null,
        question,
      }),
    },
    token
  );
}

export async function advanceSimulation(token: string): Promise<SimulationStepResponse> {
  return request("/api/simulation/step", { method: "POST" }, token);
}

export async function resetSimulation(token: string): Promise<{ status: string }> {
  return request("/api/simulation/reset", { method: "POST" }, token);
}
