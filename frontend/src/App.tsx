import { FormEvent, useCallback, useEffect, useState } from "react";
import { ShieldAlert, Activity, Truck, BrainCircuit, Play, RotateCcw } from "lucide-react";
import {
  advanceSimulation,
  createSession,
  decideTransfer,
  dispatchEmergency,
  fetchNetworkOverview,
  fetchOrchestratorBrief,
  resetSimulation,
} from "./api";
import { DigitalTwinMap } from "./components/DigitalTwinMap";
import type { NetworkOverview, OrchestratorBrief, UserRole } from "./types";

type TabId = "twin" | "emergencies" | "supply" | "orchestrator";

const ROLE_LABELS: Record<UserRole, string> = {
  admin: "Command Admin",
  doctor: "Escalation Doctor",
  hospital: "Hospital Ops",
  ambulance: "Ambulance Unit",
  patient: "Patient / SOS",
};

export function App() {
  const [role, setRole] = useState<UserRole>("admin");
  const [token, setToken] = useState<string>("");
  const [overview, setOverview] = useState<NetworkOverview | null>(null);
  const [brief, setBrief] = useState<OrchestratorBrief | null>(null);
  const [activeTab, setActiveTab] = useState<TabId>("twin");
  const [selectedFacilityId, setSelectedFacilityId] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string>("Initializing AegisMed AI...");
  const [errorMessage, setErrorMessage] = useState<string>("");
  const [busy, setBusy] = useState<boolean>(false);

  // SOS Form state
  const [patientAlias, setPatientAlias] = useState("Citizen-SOS-101");
  const [condition, setCondition] = useState("Acute Trauma / Hemorrhage");
  const [severity, setSeverity] = useState<"critical" | "high" | "moderate">("critical");
  const [requiredItemId, setRequiredItemId] = useState("BLOOD-ON");
  const [requiredUnits, setRequiredUnits] = useState(3);
  const [question, setQuestion] = useState("");

  const loadAll = useCallback(async (activeToken: string) => {
    const data = await fetchNetworkOverview(activeToken);
    setOverview(data);
    return data;
  }, []);

  useEffect(() => {
    let cancelled = false;
    async function init() {
      try {
        setErrorMessage("");
        const session = await createSession(role, ROLE_LABELS[role]);
        if (cancelled) return;
        setToken(session.token);
        await loadAll(session.token);
        if (!cancelled) {
          setStatusMessage(`Signed in as ${ROLE_LABELS[role]} (synthetic demo mode).`);
        }
      } catch (err) {
        if (!cancelled) {
          setErrorMessage(err instanceof Error ? err.message : "Failed to connect to backend.");
        }
      }
    }
    void init();
    return () => {
      cancelled = true;
    };
  }, [role, loadAll]);

  const handleStepSimulation = async () => {
    if (!token) return;
    setBusy(true);
    setErrorMessage("");
    try {
      const res = await advanceSimulation(token);
      await loadAll(token);
      setStatusMessage(`Step ${res.step}/9 — ${res.title}: ${res.description}`);
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Simulation step failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleReset = async () => {
    if (!token) return;
    setBusy(true);
    setErrorMessage("");
    try {
      await resetSimulation(token);
      await loadAll(token);
      setBrief(null);
      setStatusMessage("Demo network reset to baseline telemetry.");
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Reset failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleDispatch = async (e: FormEvent) => {
    e.preventDefault();
    if (!token) return;
    setBusy(true);
    setErrorMessage("");
    try {
      const created = await dispatchEmergency(token, {
        patient_alias: patientAlias,
        condition,
        severity,
        required_item_id: requiredItemId,
        required_units: Number(requiredUnits),
        origin_x: 72,
        origin_y: 38,
      });
      await loadAll(token);
      setStatusMessage(
        `Dispatched ${created.ambulance_id} -> ${created.assigned_facility_name} (ETA ${created.eta_minutes}m).`
      );
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Dispatch failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleDecision = async (
    transferId: string,
    decision: "approve" | "reject" | "escalate"
  ) => {
    if (!token) return;
    setBusy(true);
    setErrorMessage("");
    try {
      const updated = await decideTransfer(token, transferId, decision);
      await loadAll(token);
      setStatusMessage(`Transfer ${updated.id} marked ${updated.status.toUpperCase()}.`);
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Transfer decision failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleRunOrchestrator = async () => {
    if (!token) return;
    setBusy(true);
    setErrorMessage("");
    try {
      const res = await fetchOrchestratorBrief(
        token,
        selectedFacilityId || undefined,
        question
      );
      setBrief(res);
      setStatusMessage(`5-Agent Orchestrator brief generated (${res.synthesis_mode}).`);
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Orchestrator failed.");
    } finally {
      setBusy(false);
    }
  };

  const criticalCount =
    overview?.forecasts.filter((f) => f.risk_level === "critical").length ?? 0;
  const activeEmergencies =
    overview?.emergencies.filter((e) => e.status !== "resolved").length ?? 0;
  const pendingTransfers =
    overview?.transfers.filter((t) => t.status === "recommended").length ?? 0;
  const totalIcuFree =
    overview?.facilities.reduce((acc, f) => acc + f.icu_beds_available, 0) ?? 0;

  return (
    <div>
      <a className="skip-link" href="#main-content">
        Skip to main content
      </a>

      <header className="app-header">
        <div className="brand">
          <ShieldAlert size={28} color="#38bdf8" aria-hidden="true" />
          <div>
            <h1>AegisMed AI</h1>
            <p>Unified Emergency Coordination &amp; Predictive Supply-Chain Shield</p>
          </div>
        </div>

        <div className="controls-bar">
          <div className="field">
            <label htmlFor="role-select">Active Role</label>
            <select
              id="role-select"
              value={role}
              onChange={(e) => setRole(e.target.value as UserRole)}
            >
              {(Object.keys(ROLE_LABELS) as UserRole[]).map((r) => (
                <option key={r} value={r}>
                  {ROLE_LABELS[r]}
                </option>
              ))}
            </select>
          </div>

          <button
            type="button"
            className="btn"
            disabled={busy || (role !== "admin" && role !== "doctor")}
            onClick={handleStepSimulation}
          >
            <Play size={14} style={{ marginRight: 6, verticalAlign: "middle" }} aria-hidden="true" />
            Sim Step ({overview?.simulation_step ?? 0}/9)
          </button>

          <button
            type="button"
            className="btn btn-secondary"
            disabled={busy || role !== "admin"}
            onClick={handleReset}
          >
            <RotateCcw size={14} style={{ marginRight: 6, verticalAlign: "middle" }} aria-hidden="true" />
            Reset Demo
          </button>
        </div>
      </header>

      <main id="main-content" className="container">
        <div role="status" aria-live="polite" className="status-banner">
          {statusMessage}
        </div>

        {errorMessage && (
          <div role="alert" className="error-banner">
            {errorMessage}
          </div>
        )}

        <div className="kpi-grid" aria-label="Key operational metrics">
          <div className="kpi-card">
            <div className="kpi-label">Available ICU Beds</div>
            <div className="kpi-value">{totalIcuFree}</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Active SOS Dispatches</div>
            <div className="kpi-value">{activeEmergencies}</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Critical Stock Alerts</div>
            <div className="kpi-value" style={{ color: criticalCount > 0 ? "#fca5a5" : "#6ee7b7" }}>
              {criticalCount}
            </div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">MILP Transfers Ready</div>
            <div className="kpi-value">{pendingTransfers}</div>
          </div>
        </div>

        <nav className="nav-tabs" role="tablist" aria-label="Workspace sections">
          <button
            type="button"
            role="tab"
            className="tab-btn"
            aria-selected={activeTab === "twin"}
            onClick={() => setActiveTab("twin")}
          >
            <Activity size={15} style={{ marginRight: 6, verticalAlign: "middle" }} aria-hidden="true" />
            Digital Twin &amp; Telemetry
          </button>
          <button
            type="button"
            role="tab"
            className="tab-btn"
            aria-selected={activeTab === "emergencies"}
            onClick={() => setActiveTab("emergencies")}
          >
            <Truck size={15} style={{ marginRight: 6, verticalAlign: "middle" }} aria-hidden="true" />
            Emergency SOS &amp; Routing
          </button>
          <button
            type="button"
            role="tab"
            className="tab-btn"
            aria-selected={activeTab === "supply"}
            onClick={() => setActiveTab("supply")}
          >
            ML Forecasts &amp; MILP Transfers
          </button>
          <button
            type="button"
            role="tab"
            className="tab-btn"
            aria-selected={activeTab === "orchestrator"}
            onClick={() => setActiveTab("orchestrator")}
          >
            <BrainCircuit size={15} style={{ marginRight: 6, verticalAlign: "middle" }} aria-hidden="true" />
            5-Agent AI Orchestrator
          </button>
        </nav>

        {activeTab === "twin" && overview && (
          <>
            <DigitalTwinMap
              facilities={overview.facilities}
              ambulances={overview.ambulances}
              forecasts={overview.forecasts}
              transfers={overview.transfers}
              selectedFacilityId={selectedFacilityId}
              onSelectFacility={setSelectedFacilityId}
            />

            <div className="grid-2">
              <section className="card" aria-labelledby="fac-heading">
                <h2 id="fac-heading">Hospital Capacity &amp; Surge Status</h2>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Facility</th>
                        <th>ICU</th>
                        <th>ER</th>
                        <th>Surge</th>
                      </tr>
                    </thead>
                    <tbody>
                      {overview.facilities.map((f) => (
                        <tr key={f.id}>
                          <td>{f.name}</td>
                          <td>
                            {f.icu_beds_available}/{f.icu_beds_total}
                          </td>
                          <td>
                            {f.er_beds_available}/{f.er_beds_total}
                          </td>
                          <td>{f.surge_multiplier.toFixed(2)}x</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>

              <section className="card" aria-labelledby="audit-heading">
                <h2 id="audit-heading">Live Audit Trail</h2>
                <div className="list-stack">
                  {overview.audit_log.slice(0, 5).map((a) => (
                    <div key={a.id} className="list-item">
                      <strong>{a.action}</strong>{" "}
                      <span className="muted">({a.actor_role})</span>
                      <div>{a.detail}</div>
                    </div>
                  ))}
                </div>
              </section>
            </div>
          </>
        )}

        {activeTab === "emergencies" && overview && (
          <div className="grid-2">
            <section className="card" aria-labelledby="sos-heading">
              <h2 id="sos-heading">Trigger Surge-Aware Emergency SOS</h2>
              <p className="muted" style={{ marginBottom: "1rem" }}>
                Matches the nearest hospital with BOTH open beds AND verified medicine/blood stock.
              </p>
              <form onSubmit={handleDispatch}>
                <div className="form-grid">
                  <div className="field">
                    <label htmlFor="patient-alias">Patient Alias</label>
                    <input
                      id="patient-alias"
                      value={patientAlias}
                      onChange={(e) => setPatientAlias(e.target.value)}
                      required
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="condition-input">Condition</label>
                    <input
                      id="condition-input"
                      value={condition}
                      onChange={(e) => setCondition(e.target.value)}
                      required
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="severity-select">Severity</label>
                    <select
                      id="severity-select"
                      value={severity}
                      onChange={(e) =>
                        setSeverity(e.target.value as "critical" | "high" | "moderate")
                      }
                    >
                      <option value="critical">Critical (ICU)</option>
                      <option value="high">High (ER)</option>
                      <option value="moderate">Moderate</option>
                    </select>
                  </div>
                  <div className="field">
                    <label htmlFor="item-select">Required Supply</label>
                    <select
                      id="item-select"
                      value={requiredItemId}
                      onChange={(e) => setRequiredItemId(e.target.value)}
                    >
                      <option value="BLOOD-ON">O-Negative Blood</option>
                      <option value="INSULIN">Insulin Glargine</option>
                      <option value="EPINEPHRINE">Epinephrine</option>
                      <option value="OXYGEN">Medical Oxygen</option>
                    </select>
                  </div>
                  <div className="field">
                    <label htmlFor="units-input">Required Units</label>
                    <input
                      id="units-input"
                      type="number"
                      min={1}
                      max={20}
                      value={requiredUnits}
                      onChange={(e) => setRequiredUnits(Number(e.target.value))}
                    />
                  </div>
                </div>
                <button
                  type="submit"
                  className="btn"
                  disabled={busy || role === "hospital"}
                >
                  Dispatch Surge-Aware Ambulance
                </button>
              </form>
            </section>

            <section className="card" aria-labelledby="active-em-heading">
              <h2 id="active-em-heading">Active Emergency Dispatches</h2>
              {overview.emergencies.length === 0 ? (
                <p className="muted">No emergencies dispatched yet. Trigger an SOS or run Sim Step.</p>
              ) : (
                <div className="list-stack">
                  {overview.emergencies.map((em) => (
                    <div key={em.id} className="list-item">
                      <strong>
                        {em.id} — {em.condition}
                      </strong>{" "}
                      <span className={`badge ${em.severity === "critical" ? "critical" : "warning"}`}>
                        {em.severity}
                      </span>
                      <div>
                        Assigned: <strong>{em.assigned_facility_name}</strong> · {em.ambulance_id} (ETA{" "}
                        {em.eta_minutes}m)
                      </div>
                      <div className="muted">{em.match_reason}</div>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>
        )}

        {activeTab === "supply" && overview && (
          <>
            <section className="card" aria-labelledby="milp-heading">
              <h2 id="milp-heading">SciPy HiGHS MILP Redistribution Plans</h2>
              <p className="muted" style={{ marginBottom: "0.75rem" }}>
                Cold-chain (2–8°C) and FEFO batch-verified transfers preserving donor safety stock.
              </p>
              {overview.transfers.length === 0 ? (
                <p className="muted">No transfers needed right now.</p>
              ) : (
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>ID</th>
                        <th>Route</th>
                        <th>Item &amp; Batch</th>
                        <th>Qty</th>
                        <th>FEFO / Cold</th>
                        <th>Status</th>
                        <th>Action</th>
                      </tr>
                    </thead>
                    <tbody>
                      {overview.transfers.map((t) => (
                        <tr key={t.id}>
                          <td>{t.id}</td>
                          <td>
                            {t.from_facility_name} → {t.to_facility_name}
                          </td>
                          <td>
                            {t.item_name} ({t.batch_id})
                          </td>
                          <td>{t.quantity}</td>
                          <td>
                            {t.fefo_expiry_days}d · {t.cold_chain_verified ? "2–8°C OK" : "Ambient"}
                          </td>
                          <td>
                            <span className={`badge ${t.status}`}>{t.status}</span>
                          </td>
                          <td>
                            {t.status === "recommended" && (role === "admin" || role === "doctor") ? (
                              <div style={{ display: "flex", gap: "0.4rem" }}>
                                <button
                                  type="button"
                                  className="btn btn-good btn-sm"
                                  onClick={() => handleDecision(t.id, "approve")}
                                >
                                  Approve
                                </button>
                                <button
                                  type="button"
                                  className="btn btn-danger btn-sm"
                                  onClick={() => handleDecision(t.id, "reject")}
                                >
                                  Reject
                                </button>
                              </div>
                            ) : (
                              <span className="muted">—</span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            <section className="card" aria-labelledby="forecast-heading">
              <h2 id="forecast-heading">ML Stockout &amp; Anomaly Forecasts (Ridge + GBR + IsolationForest)</h2>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Facility</th>
                      <th>Item</th>
                      <th>Stock / Safety</th>
                      <th>Burn / Day</th>
                      <th>Runway (90% CI)</th>
                      <th>Risk</th>
                    </tr>
                  </thead>
                  <tbody>
                    {overview.forecasts.map((fc) => (
                      <tr key={`${fc.facility_id}-${fc.item_id}`}>
                        <td>{fc.facility_name}</td>
                        <td>{fc.item_name}</td>
                        <td>
                          {fc.current_stock} / {fc.safety_stock}
                        </td>
                        <td>
                          {fc.predicted_daily_burn} (+{fc.surge_uplift_pct}%)
                        </td>
                        <td>
                          {fc.days_remaining}d ({fc.ci_90_low}–{fc.ci_90_high}d)
                        </td>
                        <td>
                          <span className={`badge ${fc.risk_level}`}>{fc.risk_level}</span>{" "}
                          {fc.is_anomaly && <span className="badge warning">Anomaly</span>}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </>
        )}

        {activeTab === "orchestrator" && (
          <section className="card" aria-labelledby="orch-heading">
            <h2 id="orch-heading">5-Agent Central Orchestrator &amp; Clinical RAG</h2>
            <p className="muted" style={{ marginBottom: "1rem" }}>
              Runs 5 failure-isolated agents with deterministic clinical protocols (plus optional Gemini Flash).
            </p>
            <div className="form-grid">
              <div className="field">
                <label htmlFor="orch-question">Command Query (Optional)</label>
                <input
                  id="orch-question"
                  placeholder="e.g., Which cold-chain transfer is highest priority?"
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                />
              </div>
            </div>
            <button type="button" className="btn" disabled={busy} onClick={handleRunOrchestrator}>
              Generate 5-Agent Brief
            </button>

            {brief && (
              <div style={{ marginTop: "1.25rem" }}>
                <div className="list-item" style={{ marginBottom: "1rem" }}>
                  <strong>Executive Summary ({brief.synthesis_mode})</strong>
                  <p style={{ margin: "0.4rem 0 0" }}>{brief.executive_summary}</p>
                </div>

                <div className="grid-2">
                  {brief.agent_reports.map((ag) => (
                    <div key={ag.agent_name} className="list-item">
                      <strong>{ag.agent_name}</strong>
                      <p className="muted" style={{ margin: "0.25rem 0 0.5rem" }}>
                        {ag.summary}
                      </p>
                      <ul style={{ margin: 0, paddingLeft: "1.2rem" }}>
                        {ag.findings.map((f, idx) => (
                          <li key={idx}>{f}</li>
                        ))}
                      </ul>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </section>
        )}
      </main>
    </div>
  );
}

export default App;
