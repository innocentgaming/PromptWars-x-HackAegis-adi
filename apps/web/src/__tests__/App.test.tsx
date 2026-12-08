import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { api } from "../api/client";

vi.mock("../api/client", () => ({
  api: {
    login: vi.fn(),
    logout: vi.fn(),
    listHospitals: vi.fn(),
    createHospital: vi.fn(),
    updateHospital: vi.fn(),
    listPatients: vi.fn(),
    createPatient: vi.fn(),
    listAppointments: vi.fn(),
    createAppointment: vi.fn(),
    transitionAppointment: vi.fn(),
    listEmergencies: vi.fn(),
    createEmergency: vi.fn(),
    actionEmergency: vi.fn(),
    listAmbulances: vi.fn(),
    requestAmbulance: vi.fn(),
    approveAmbulance: vi.fn(),
    listBloodInventory: vi.fn(),
    listMedicines: vi.fn(),
    listBatches: vi.fn(),
    createBatch: vi.fn(),
    consumeFefo: vi.fn(),
    listTransfers: vi.fn(),
    createTransfer: vi.fn(),
    decideTransfer: vi.fn(),
    listMovements: vi.fn(),
    listForecasts: vi.fn(),
    listOptimizations: vi.fn(),
    runSimulation: vi.fn(),
    listAuditLogs: vi.fn(),
    getCommandCenter: vi.fn(),
    transitionEmergency: vi.fn(),
    submitApproval: vi.fn(),
    runAgents: vi.fn(),
    listAgentHistory: vi.fn(),
    listSimHistory: vi.fn(),
  },
}));

describe("MediGrid AI Phase 3 Unified Frontend", () => {
  beforeEach(() => {
    vi.mocked(api.login).mockResolvedValue({
      token: "tok.123",
      user: {
        id: "USR-SYSADMIN",
        username: "sysadmin",
        full_name: "System Administrator",
        role: "system_admin",
        organization_id: "ORG-ALL",
      },
    });
    vi.mocked(api.listHospitals).mockResolvedValue([
      {
        id: "FAC-CENTRAL",
        name: "Metro Central Trauma",
        city_zone: "Central Hub",
        icu_beds_available: 5,
        icu_beds_total: 24,
        er_beds_available: 11,
        er_beds_total: 32,
        availability_source: "verified",
      },
    ]);
    vi.mocked(api.listPatients).mockResolvedValue({
      items: [{ id: "PAT-101", alias: "Synthetic-Patient-A", blood_group: "O-", status: "active" }],
      total: 1,
      page: 1,
      page_size: 10,
    });
    vi.mocked(api.listAppointments).mockResolvedValue([]);
    vi.mocked(api.listEmergencies).mockResolvedValue([]);
    vi.mocked(api.listAmbulances).mockResolvedValue([
      { id: "AMB-01", callsign: "MediGrid-Alpha", status: "idle", trip_status: "standby" },
    ]);
    vi.mocked(api.listBloodInventory).mockResolvedValue([]);
    vi.mocked(api.listMedicines).mockResolvedValue([
      { item_id: "INSULIN", item_name: "Insulin Glargine", category: "medicine", cold_chain_required: true },
    ]);
    vi.mocked(api.listBatches).mockResolvedValue([
      { batch_id: "INS-N01", facility_id: "FAC-NORTH", item_id: "INSULIN", quantity: 20, expiry_date: "2026-12-23" },
    ]);
    vi.mocked(api.listTransfers).mockResolvedValue([]);
    vi.mocked(api.listMovements).mockResolvedValue([]);
    vi.mocked(api.listForecasts).mockResolvedValue([
      {
        facility_id: "FAC-NORTH",
        facility_name: "Northside General",
        item_id: "INSULIN",
        item_name: "Insulin Glargine",
        predicted_daily_burn: 4.5,
        days_remaining: 4.4,
        ci_90_low: 3.8,
        ci_90_high: 5.1,
        risk_level: "warning",
        holdout_mae: 0.4,
        baseline_mae: 0.8,
        is_anomaly: false,
        anomaly_score: 0,
        model_version: "medigrid-ml-v1.0",
      },
    ]);
    vi.mocked(api.listOptimizations).mockResolvedValue([]);
    vi.mocked(api.listAuditLogs).mockResolvedValue([
      {
        id: "AUD-1",
        timestamp: "2026-12-08T00:00:00Z",
        actor_role: "system_admin",
        action: "AUTH_LOGIN",
        target_resource: "user:USR-SYSADMIN",
        request_id: "req_123",
      },
    ]);
    vi.mocked(api.runSimulation).mockResolvedValue({
      hypothetical_label: "HYPOTHETICAL SIMULATION — OPERATIONAL DATA UNMODIFIED",
      target_facility_name: "Metro Central Trauma",
      projected_icu_beds_available: 4,
      baseline_critical_count: 0,
      simulated_critical_count: 1,
      simulated_optimizations_needed: 1,
    });
    vi.mocked(api.getCommandCenter).mockResolvedValue({
      ai_status: "available",
      emergencies: [],
      hospital_readiness: [
        {
          hospital_id: "FAC-CENTRAL",
          hospital_name: "Metro Central Trauma",
          icu_beds_available: 5,
          icu_beds_total: 24,
          er_beds_available: 11,
          er_beds_total: 32,
          usable_insulin_stock: 18,
          reserved_insulin_units: 0,
          freshness: "CONFIRMED",
        },
      ],
      pending_transfers: [],
      audit_timeline: [],
    });
    vi.mocked(api.runAgents).mockResolvedValue({
      trace_id: "TRC-MOCK01",
      synthesis_mode: "deterministic",
      executive_summary: "5-Agent brief ready.",
      agent_reports: [
        { agent: "1. Emergency Operations Agent", tool_used: "read_emergency_summary", status: "ok", summary: "OK" },
      ],
      safety_notice: "Advisory only: AI recommends; authorized humans decide.",
    });
  });

  it("validates login form and transitions to backend-connected dashboard", async () => {
    render(<App />);
    expect(screen.getByText("MediGrid AI Sign In")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Sign In" }));
    await waitFor(() => {
      expect(screen.getByText("Registered Hospitals")).toBeInTheDocument();
    });
    expect(screen.getByText("Skip to main content")).toBeInTheDocument();
  });

  it("navigates across all primary modules and executes hypothetical simulation", async () => {
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: "Sign In" }));
    await waitFor(() => {
      expect(screen.getByText("Registered Hospitals")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Command Center/i }));
    expect(screen.getByText(/Hospital Readiness & Usable Stock/i)).toBeInTheDocument();
    expect(screen.getByText("CONFIRMED")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Hospitals/i }));
    expect(screen.getByText("Metro Central Trauma")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Inventory & FEFO/i }));
    expect(screen.getByText("FEFO Priority #1")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /AI Forecasts & MILP/i }));
    expect(screen.getByText(/Model Accuracy: ML Ensemble MAE/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Digital Twin & Audit/i }));
    fireEvent.click(screen.getByRole("button", { name: /Run Hypothetical Simulation/i }));
    await waitFor(() => {
      expect(screen.getByText(/HYPOTHETICAL SIMULATION — OPERATIONAL DATA UNMODIFIED/i)).toBeInTheDocument();
    });
    expect(screen.getByText("AUTH_LOGIN")).toBeInTheDocument();
  });
});
