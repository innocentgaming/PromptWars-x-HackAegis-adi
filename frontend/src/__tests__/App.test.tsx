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
      x: 48,
      y: 46,
      icu_beds_total: 24,
      icu_beds_available: 5,
      er_beds_total: 32,
      er_beds_available: 11,
      cold_chain_capable: true,
      surge_multiplier: 1.15,
    },
  ],
  batches: [],
  ambulances: [],
  emergencies: [],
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
      holdout_mae: 0.5,
      holdout_wape: 7.1,
      model_used: "Ridge+GBR+EWMA",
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
      status: "recommended" as const,
    },
  ],
  audit_log: [],
  simulation_step: 0,
};

describe("AegisMed AI Frontend", () => {
  beforeEach(() => {
    vi.mocked(api.createSession).mockResolvedValue({
      token: "mock.token",
      role: "admin",
      actor_name: "Command Admin",
    });
    vi.mocked(api.fetchNetworkOverview).mockResolvedValue(mockOverview);
    vi.mocked(api.advanceSimulation).mockResolvedValue({
      step: 1,
      title: "Baseline Verified",
      description: "Telemetry synced.",
      events_triggered: [],
    });
    vi.mocked(api.fetchOrchestratorBrief).mockResolvedValue({
      generated_at: "2026-12-08T00:00:00Z",
      synthesis_mode: "deterministic-rag",
      executive_summary: "All systems operational.",
      rag_protocols: ["WHO Protocol §4.2"],
      agent_reports: [
        {
          agent_name: "1. Triage & Surge Agent",
          status: "ok",
          summary: "0 active emergencies.",
          findings: ["All clear"],
        },
      ],
      recommended_actions: ["Continue monitoring"],
    });
  });

  it("renders accessible landmarks, digital twin, and KPI cards", async () => {
    render(<App />);
    expect(screen.getByText(/Skip to main content/i)).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText(/Healthcare Regional Digital Twin/i)).toBeInTheDocument();
    });
    expect(screen.getByText("Metro Central Trauma")).toBeInTheDocument();
  });

  it("navigates across tabs and displays MILP transfer table", async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText(/Healthcare Regional Digital Twin/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("tab", { name: /ML Forecasts & MILP Transfers/i }));
    expect(screen.getByText("TRF-TEST01")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Approve" })).toBeInTheDocument();
  });

  it("generates 5-Agent AI Orchestrator brief", async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText(/Healthcare Regional Digital Twin/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("tab", { name: /5-Agent AI Orchestrator/i }));
    fireEvent.click(screen.getByRole("button", { name: /Generate 5-Agent Brief/i }));

    await waitFor(() => {
      expect(screen.getByText(/All systems operational\./i)).toBeInTheDocument();
    });
  });
});
