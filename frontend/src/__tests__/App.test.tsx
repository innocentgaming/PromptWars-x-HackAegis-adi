import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import * as api from "../api";

vi.mock("../api");

const mockOverview = {
  facilities: [
    {
      id: "FAC-CENTRAL",
      name: "Metro Central Trauma",
      city_zone: "Central",
      contact_phone: "+91-11-4000-0101",
      x: 48,
      y: 46,
      icu_beds_total: 24,
      icu_beds_available: 5,
      er_beds_total: 32,
      er_beds_available: 11,
      cold_chain_capable: true,
      surge_multiplier: 1.15,
      availability_source: "verified" as const,
      last_updated_at: "2026-12-08T00:00:00Z",
    },
  ],
  batches: [
    {
      batch_id: "INS-C01",
      facility_id: "FAC-CENTRAL",
      item_id: "INSULIN",
      item_name: "Insulin Glargine",
      category: "medicine" as const,
      supplier: "BioCold Pharma",
      quantity: 18,
      safety_stock: 16,
      daily_burn_base: 6.2,
      expiry_days: 11,
      cold_chain_required: true,
      unit_cost: 14.0,
    },
  ],
  ambulances: [],
  emergencies: [],
  patients: [
    {
      id: "PAT-101",
      alias: "Synthetic-Patient-A",
      age_group: "Adult (30-45)",
      blood_group: "O-",
      assigned_facility_id: "FAC-CENTRAL",
      status: "active" as const,
      created_at: "2026-12-08T00:00:00Z",
    },
  ],
  appointments: [],
  blood_requests: [],
  forecasts: [
    {
      facility_id: "FAC-CENTRAL",
      facility_name: "Metro Central Trauma",
      item_id: "INSULIN",
      item_name: "Insulin Glargine",
      current_stock: 18,
      safety_stock: 16,
      predicted_daily_burn: 7.2,
      surge_uplift_pct: 16.0,
      days_remaining: 2.5,
      ci_90_low: 2.1,
      ci_90_high: 2.9,
      risk_level: "warning" as const,
      is_anomaly: false,
      anomaly_score: 0.1,
      anomaly_note: "Consumption within expected historical variance.",
      holdout_mae: 0.5,
      baseline_mae: 0.9,
      holdout_wape: 7.1,
      model_used: "Ridge+RF+GBR+EWMA",
      model_version: "medigrid-ml-v1.0",
      generated_at: "2026-12-08T00:00:00Z",
    },
  ],
  transfers: [
    {
      id: "TRF-TEST01",
      from_facility_id: "FAC-NORTH",
      from_facility_name: "Northside General",
      to_facility_id: "FAC-CENTRAL",
      to_facility_name: "Metro Central Trauma",
      item_id: "INSULIN",
      item_name: "Insulin Glargine",
      batch_id: "INS-N02",
      quantity: 12,
      estimated_cost: 42.0,
      cold_chain_verified: true,
      fefo_expiry_days: 42,
      urgency_reason: "2.5d runway",
      assumptions: "Donor retains >=115% safety stock.",
      status: "recommended" as const,
    },
  ],
  audit_log: [],
};

describe("MediGrid AI Frontend", () => {
  beforeEach(() => {
    vi.mocked(api.createSession).mockResolvedValue({
      token: "mock.token",
      role: "system_admin",
      actor_name: "System Administrator",
    });
    vi.mocked(api.fetchNetworkOverview).mockResolvedValue(mockOverview);
    vi.mocked(api.runWhatIfSimulation).mockResolvedValue({
      hypothetical_label: "HYPOTHETICAL SIMULATION — PRODUCTION DATA UNMODIFIED",
      target_facility_name: "Metro Central Trauma",
      baseline_critical_count: 0,
      simulated_critical_count: 2,
      simulated_milp_transfers_needed: 1,
      projected_icu_beds_available: 3,
      simulated_forecasts: [],
      simulated_transfers: [],
    });
    vi.mocked(api.fetchOrchestratorBrief).mockResolvedValue({
      generated_at: "2026-12-08T00:00:00Z",
      synthesis_mode: "deterministic-rag",
      executive_summary: "All systems operational.",
      rag_protocols: ["WHO Protocol §4.2"],
      agent_reports: [
        {
          agent_name: "1. Emergency Operations Agent",
          status: "ok",
          summary: "0 active emergencies.",
          findings: ["All clear"],
        },
      ],
      recommended_actions: ["Continue monitoring"],
      safety_notice: "Advisory only: AI recommends; authorized humans decide.",
    });
  });

  it("renders MediGrid AI accessible landmarks, digital twin, and freshness badges", async () => {
    render(<App />);
    expect(screen.getByText(/Skip to main content/i)).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText(/Healthcare Regional Digital Twin/i)).toBeInTheDocument();
    });
    expect(screen.getByText("Metro Central Trauma")).toBeInTheDocument();
    expect(screen.getByText("verified")).toBeInTheDocument();
  });

  it("navigates to Inventory, ML & MILP tab and shows approval controls", async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText(/Healthcare Regional Digital Twin/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("tab", { name: /Inventory, ML & MILP/i }));
    expect(screen.getByText("TRF-TEST01")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Approve" })).toBeInTheDocument();
  });

  it("runs hypothetical What-If simulation and 5-Agent AI brief", async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText(/Healthcare Regional Digital Twin/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("tab", { name: /What-If Simulator & 5-Agent AI/i }));
    fireEvent.click(screen.getByRole("button", { name: /Run Hypothetical Simulation/i }));
    await waitFor(() => {
      expect(screen.getByText(/HYPOTHETICAL SIMULATION — PRODUCTION DATA UNMODIFIED/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Generate 5-Agent Brief/i }));
    await waitFor(() => {
      expect(screen.getByText(/All systems operational\./i)).toBeInTheDocument();
    });
  });
});
