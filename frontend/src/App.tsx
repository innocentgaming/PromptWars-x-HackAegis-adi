import { FormEvent, useCallback, useEffect, useState } from "react";
import { Activity, BrainCircuit, Droplets, RotateCcw, ShieldAlert, Truck, Users } from "lucide-react";
import {
  approveBloodRequest,
  cancelAppointment,
  closeEmergency,
  createAppointment,
  createBloodRequest,
  createPatient,
  createSession,
  decideTransfer,
  dispatchEmergency,
  fetchNetworkOverview,
  fetchOrchestratorBrief,
  resetDemo,
  runWhatIfSimulation,
} from "./api";
import { DigitalTwinMap } from "./components/DigitalTwinMap";
import type { NetworkOverview, OrchestratorBrief, UserRole, WhatIfSimulationResponse } from "./types";

type TabId = "twin" | "emergencies" | "patients" | "supply" | "simulator";

const ROLE_LABELS: Record<UserRole, string> = {
  system_admin: "System Administrator",
  hospital_admin: "Hospital Administrator",
  doctor: "Doctor / Medical Staff",
  emergency_coordinator: "Emergency Coordinator",
  inventory_manager: "Inventory Manager",
  analyst: "Analyst",
};

export function App() {
  const [role, setRole] = useState<UserRole>("system_admin");
  const [token, setToken] = useState<string>("");
  const [overview, setOverview] = useState<NetworkOverview | null>(null);
  const [brief, setBrief] = useState<OrchestratorBrief | null>(null);
  const [whatIf, setWhatIf] = useState<WhatIfSimulationResponse | null>(null);
  const [activeTab, setActiveTab] = useState<TabId>("twin");
  const [selectedFacilityId, setSelectedFacilityId] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string>("Initializing MediGrid AI...");
  const [errorMessage, setErrorMessage] = useState<string>("");
  const [busy, setBusy] = useState<boolean>(false);

  // Emergency SOS form
  const [patientAlias, setPatientAlias] = useState("Synthetic-SOS-101");
  const [condition, setCondition] = useState("Acute Hemorrhage");
  const [severity, setSeverity] = useState<"critical" | "high" | "moderate">("critical");
  const [requiredItemId, setRequiredItemId] = useState("BLOOD-ON");
  const [requiredUnits, setRequiredUnits] = useState(3);

  // Patient & Appointment form
  const [newPatientAlias, setNewPatientAlias] = useState("Synthetic-Patient-C");
  const [newPatientBlood, setNewPatientBlood] = useState("O-");
  const [patientFilter, setPatientFilter] = useState("");
  const [aptDept, setAptDept] = useState("Cardiology");

  // Blood request form
  const [bloodFacilityId, setBloodFacilityId] = useState("FAC-EAST");
  const [bloodGroup, setBloodGroup] = useState("O-");
  const [bloodUnits, setBloodUnits] = useState(2);

  // What-If Simulation form
  const [simFacilityId, setSimFacilityId] = useState("FAC-EAST");
  const [simSurge, setSimSurge] = useState(2.0);
  const [simDelay, setSimDelay] = useState(2);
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
          setStatusMessage(`Signed in as ${ROLE_LABELS[role]}. AI recommends; authorized humans decide.`);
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

  const handleReset = async () => {
    if (!token) return;
    setBusy(true);
    setErrorMessage("");
    try {
      await resetDemo(token);
      await loadAll(token);
      setBrief(null);
      setWhatIf(null);
      setStatusMessage("Synthetic demo records reset to baseline.");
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
        `Emergency ${created.id} coordinated -> ${created.assigned_facility_name} (${created.facility_availability_source}) via ${created.ambulance_id}.`
      );
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Dispatch failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleCloseEmergency = async (id: string) => {
    if (!token) return;
    setBusy(true);
    try {
      await closeEmergency(token, id);
      await loadAll(token);
      setStatusMessage(`Emergency ${id} closed.`);
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Close failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleCreatePatient = async (e: FormEvent) => {
    e.preventDefault();
    if (!token) return;
    setBusy(true);
    setErrorMessage("");
    try {
      const pat = await createPatient(token, {
        alias: newPatientAlias,
        age_group: "Adult (30-45)",
        blood_group: newPatientBlood,
        assigned_facility_id: "FAC-CENTRAL",
      });
      await createAppointment(token, {
        patient_id: pat.id,
        facility_id: "FAC-CENTRAL",
        department: aptDept,
        scheduled_for: "2026-12-10 11:00",
      });
      await loadAll(token);
      setStatusMessage(`Registered ${pat.alias} (${pat.id}) and scheduled ${aptDept} appointment.`);
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Patient creation failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleCancelAppointment = async (aptId: string) => {
    if (!token) return;
    setBusy(true);
    try {
      await cancelAppointment(token, aptId);
      await loadAll(token);
      setStatusMessage(`Appointment ${aptId} cancelled.`);
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Cancellation failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleBloodRequest = async (e: FormEvent) => {
    e.preventDefault();
    if (!token) return;
    setBusy(true);
    setErrorMessage("");
    try {
      const rec = await createBloodRequest(token, {
        facility_id: bloodFacilityId,
        blood_group: bloodGroup,
        units: Number(bloodUnits),
        clinical_note: "Pending medical staff cross-match verification.",
      });
      await loadAll(token);
      setStatusMessage(`Blood request ${rec.id} created (awaiting human compatibility verification).`);
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Blood request failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleApproveBlood = async (reqId: string) => {
    if (!token) return;
    setBusy(true);
    try {
      await approveBloodRequest(token, reqId);
      await loadAll(token);
      setStatusMessage(`Blood request ${reqId} verified and approved by authorized staff.`);
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Approval failed.");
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

  const handleRunWhatIf = async () => {
    if (!token) return;
    setBusy(true);
    setErrorMessage("");
    try {
      const res = await runWhatIfSimulation(token, {
        target_facility_id: simFacilityId,
        demand_surge_multiplier: Number(simSurge),
        supply_delay_days: Number(simDelay),
        bed_reduction_pct: 25,
      });
      setWhatIf(res);
      setStatusMessage("Hypothetical What-If simulation complete. Production records unmodified.");
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Simulation failed.");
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
      setStatusMessage(`5-Agent Operational Brief generated (${res.synthesis_mode}).`);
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
  const expiryAlertCount =
    overview?.batches.filter((b) => b.expiry_days <= 15).length ?? 0;
  const totalIcuFree =
    overview?.facilities.reduce((acc, f) => acc + f.icu_beds_available, 0) ?? 0;

  const canApproveTransfers =
    role === "system_admin" ||
    role === "hospital_admin" ||
    role === "inventory_manager" ||
    role === "doctor";

  const canDispatchEmergency =
    role === "system_admin" ||
    role === "hospital_admin" ||
    role === "doctor" ||
    role === "emergency_coordinator";

  const filteredPatients =
    overview?.patients.filter(
      (p) =>
        !patientFilter.trim() ||
        p.alias.toLowerCase().includes(patientFilter.toLowerCase()) ||
        p.id.toLowerCase().includes(patientFilter.toLowerCase())
    ) ?? [];

  return (
    <div>
      <a className="skip-link" href="#main-content">
        Skip to main content
      </a>

      <header className="app-header">
        <div className="brand">
          <ShieldAlert size={28} color="#38bdf8" aria-hidden="true" />
          <div>
            <h1>MediGrid AI</h1>
            <p>Intelligent Healthcare Operations. Connected Emergency Response.</p>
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
            className="btn btn-secondary"
            disabled={busy || role !== "system_admin"}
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

        <div className="kpi-grid" aria-label="Live operational metrics">
          <div className="kpi-card">
            <div className="kpi-label">Available ICU Beds</div>
            <div className="kpi-value">{totalIcuFree}</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Active Emergencies</div>
            <div className="kpi-value">{activeEmergencies}</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Critical Stock Forecasts</div>
            <div className="kpi-value" style={{ color: criticalCount > 0 ? "#fca5a5" : "#6ee7b7" }}>
              {criticalCount}
            </div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">FEFO Expiry Alerts (&le;15d)</div>
            <div className="kpi-value" style={{ color: expiryAlertCount > 0 ? "#fcd34d" : "#6ee7b7" }}>
              {expiryAlertCount}
            </div>
          </div>
        </div>

        <nav className="nav-tabs" role="tablist" aria-label="MediGrid AI modules">
          <button
            type="button"
            role="tab"
            className="tab-btn"
            aria-selected={activeTab === "twin"}
            onClick={() => setActiveTab("twin")}
          >
            <Activity size={15} style={{ marginRight: 6, verticalAlign: "middle" }} aria-hidden="true" />
            Unified Dashboard &amp; Digital Twin
          </button>
          <button
            type="button"
            role="tab"
            className="tab-btn"
            aria-selected={activeTab === "emergencies"}
            onClick={() => setActiveTab("emergencies")}
          >
            <Truck size={15} style={{ marginRight: 6, verticalAlign: "middle" }} aria-hidden="true" />
            Emergency &amp; Blood Bank
          </button>
          <button
            type="button"
            role="tab"
            className="tab-btn"
            aria-selected={activeTab === "patients"}
            onClick={() => setActiveTab("patients")}
          >
            <Users size={15} style={{ marginRight: 6, verticalAlign: "middle" }} aria-hidden="true" />
            Patients &amp; Appointments
          </button>
          <button
            type="button"
            role="tab"
            className="tab-btn"
            aria-selected={activeTab === "supply"}
            onClick={() => setActiveTab("supply")}
          >
            Inventory, ML &amp; MILP
          </button>
          <button
            type="button"
            role="tab"
            className="tab-btn"
            aria-selected={activeTab === "simulator"}
            onClick={() => setActiveTab("simulator")}
          >
            <BrainCircuit size={15} style={{ marginRight: 6, verticalAlign: "middle" }} aria-hidden="true" />
            What-If Simulator &amp; 5-Agent AI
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
                <h2 id="fac-heading">Hospital Network Readiness &amp; Freshness</h2>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Facility</th>
                        <th>ICU</th>
                        <th>ER</th>
                        <th>Data Source</th>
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
                          <td>
                            <span className={`badge ${f.availability_source === "verified" ? "stable" : "warning"}`}>
                              {f.availability_source}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>

              <section className="card" aria-labelledby="audit-heading">
                <h2 id="audit-heading">Tamper-Evident Audit Trail</h2>
                <div className="list-stack">
                  {overview.audit_log.slice(0, 5).map((a) => (
                    <div key={a.id} className="list-item">
                      <strong>{a.action}</strong> <span className="muted">({a.actor_role})</span>
                      <div>{a.detail}</div>
                    </div>
                  ))}
                </div>
              </section>
            </div>
          </>
        )}

        {activeTab === "emergencies" && overview && (
          <>
            <div className="grid-2">
              <section className="card" aria-labelledby="sos-heading">
                <h2 id="sos-heading">Register Emergency Request</h2>
                <p className="muted" style={{ marginBottom: "1rem" }}>
                  No autonomous clinical triage: recommends hospitals with open beds, verified stock, and availability source.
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
                      <label htmlFor="condition-input">Requirement / Condition</label>
                      <input
                        id="condition-input"
                        value={condition}
                        onChange={(e) => setCondition(e.target.value)}
                        required
                      />
                    </div>
                    <div className="field">
                      <label htmlFor="severity-select">Urgency</label>
                      <select
                        id="severity-select"
                        value={severity}
                        onChange={(e) => setSeverity(e.target.value as "critical" | "high" | "moderate")}
                      >
                        <option value="critical">Critical (ICU)</option>
                        <option value="high">High (ER)</option>
                        <option value="moderate">Moderate</option>
                      </select>
                    </div>
                    <div className="field">
                      <label htmlFor="item-select">Required Resource</label>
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
                      <label htmlFor="units-input">Units</label>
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
                  <button type="submit" className="btn" disabled={busy || !canDispatchEmergency}>
                    Coordinate Emergency &amp; Ambulance
                  </button>
                </form>
              </section>

              <section className="card" aria-labelledby="active-em-heading">
                <h2 id="active-em-heading">Emergency &amp; Ambulance Status</h2>
                {overview.emergencies.length === 0 ? (
                  <p className="muted">No active emergency requests.</p>
                ) : (
                  <div className="list-stack">
                    {overview.emergencies.map((em) => (
                      <div key={em.id} className="list-item">
                        <strong>
                          {em.id} — {em.condition}
                        </strong>{" "}
                        <span className={`badge ${em.status === "resolved" ? "stable" : "critical"}`}>
                          {em.status}
                        </span>
                        <div>
                          {em.assigned_facility_name} ({em.facility_availability_source}) · {em.ambulance_id} (ETA {em.eta_minutes}m)
                        </div>
                        {em.status !== "resolved" && canDispatchEmergency && (
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            style={{ marginTop: "0.4rem" }}
                            onClick={() => handleCloseEmergency(em.id)}
                          >
                            Close Emergency
                          </button>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </section>
            </div>

            <section className="card" aria-labelledby="blood-heading">
              <h2 id="blood-heading">
                <Droplets size={18} style={{ marginRight: 6, verticalAlign: "middle" }} aria-hidden="true" />
                Blood Bank Management (Human Cross-Match Required)
              </h2>
              <form onSubmit={handleBloodRequest} style={{ marginBottom: "1rem" }}>
                <div className="form-grid">
                  <div className="field">
                    <label htmlFor="blood-fac">Hospital</label>
                    <select id="blood-fac" value={bloodFacilityId} onChange={(e) => setBloodFacilityId(e.target.value)}>
                      {overview.facilities.map((f) => (
                        <option key={f.id} value={f.id}>
                          {f.name}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="field">
                    <label htmlFor="blood-grp">Blood Group</label>
                    <select id="blood-grp" value={bloodGroup} onChange={(e) => setBloodGroup(e.target.value)}>
                      <option value="O-">O-</option>
                      <option value="O+">O+</option>
                      <option value="A+">A+</option>
                      <option value="B+">B+</option>
                    </select>
                  </div>
                  <div className="field">
                    <label htmlFor="blood-units">Units</label>
                    <input
                      id="blood-units"
                      type="number"
                      min={1}
                      max={20}
                      value={bloodUnits}
                      onChange={(e) => setBloodUnits(Number(e.target.value))}
                    />
                  </div>
                </div>
                <button type="submit" className="btn" disabled={busy || !canDispatchEmergency}>
                  Request Blood Units
                </button>
              </form>

              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>Hospital</th>
                      <th>Group &amp; Units</th>
                      <th>Human Verified</th>
                      <th>Status</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {overview.blood_requests.map((br) => (
                      <tr key={br.id}>
                        <td>{br.id}</td>
                        <td>{br.facility_name}</td>
                        <td>
                          {br.blood_group} · {br.units}u
                        </td>
                        <td>{br.compatibility_verified_by_human ? "Yes" : "Pending"}</td>
                        <td>
                          <span className={`badge ${br.status === "approved" ? "approved" : "warning"}`}>
                            {br.status}
                          </span>
                        </td>
                        <td>
                          {br.status === "pending_verification" &&
                          (role === "doctor" || role === "hospital_admin" || role === "system_admin") ? (
                            <button
                              type="button"
                              className="btn btn-good btn-sm"
                              onClick={() => handleApproveBlood(br.id)}
                            >
                              Verify &amp; Approve
                            </button>
                          ) : (
                            <span className="muted">—</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </>
        )}

        {activeTab === "patients" && overview && (
          <div className="grid-2">
            <section className="card" aria-labelledby="pat-form-heading">
              <h2 id="pat-form-heading">Synthetic Patient &amp; Appointment Registration</h2>
              <form onSubmit={handleCreatePatient}>
                <div className="form-grid">
                  <div className="field">
                    <label htmlFor="new-pat-alias">Synthetic Patient Alias</label>
                    <input
                      id="new-pat-alias"
                      value={newPatientAlias}
                      onChange={(e) => setNewPatientAlias(e.target.value)}
                      required
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="new-pat-blood">Blood Group</label>
                    <select
                      id="new-pat-blood"
                      value={newPatientBlood}
                      onChange={(e) => setNewPatientBlood(e.target.value)}
                    >
                      <option value="O-">O-</option>
                      <option value="O+">O+</option>
                      <option value="A+">A+</option>
                      <option value="B+">B+</option>
                    </select>
                  </div>
                  <div className="field">
                    <label htmlFor="apt-dept">Appointment Department</label>
                    <input
                      id="apt-dept"
                      value={aptDept}
                      onChange={(e) => setAptDept(e.target.value)}
                      required
                    />
                  </div>
                </div>
                <button
                  type="submit"
                  className="btn"
                  disabled={busy || (role !== "system_admin" && role !== "hospital_admin" && role !== "doctor")}
                >
                  Register Patient &amp; Schedule
                </button>
              </form>
            </section>

            <section className="card" aria-labelledby="pat-list-heading">
              <h2 id="pat-list-heading">Patients &amp; Appointments</h2>
              <div className="field" style={{ marginBottom: "0.75rem" }}>
                <label htmlFor="pat-search">Search Patients</label>
                <input
                  id="pat-search"
                  placeholder="Filter by alias or ID..."
                  value={patientFilter}
                  onChange={(e) => setPatientFilter(e.target.value)}
                />
              </div>
              <div className="list-stack" style={{ marginBottom: "1rem" }}>
                {filteredPatients.map((p) => (
                  <div key={p.id} className="list-item">
                    <strong>{p.alias}</strong> ({p.id}) · Blood: {p.blood_group}
                  </div>
                ))}
              </div>
              <h3>Appointments</h3>
              <div className="list-stack">
                {overview.appointments.map((a) => (
                  <div key={a.id} className="list-item">
                    <strong>
                      {a.id} — {a.department}
                    </strong>{" "}
                    <span className={`badge ${a.status === "cancelled" ? "rejected" : "stable"}`}>
                      {a.status}
                    </span>
                    <div>
                      {a.patient_alias} · {a.scheduled_for}
                    </div>
                    {a.status === "scheduled" &&
                      (role === "system_admin" || role === "hospital_admin" || role === "doctor") && (
                        <button
                          type="button"
                          className="btn btn-danger btn-sm"
                          style={{ marginTop: "0.4rem" }}
                          onClick={() => handleCancelAppointment(a.id)}
                        >
                          Cancel Appointment
                        </button>
                      )}
                  </div>
                ))}
              </div>
            </section>
          </div>
        )}

        {activeTab === "supply" && overview && (
          <>
            <section className="card" aria-labelledby="milp-heading">
              <h2 id="milp-heading">SciPy HiGHS MILP Redistribution Recommendations</h2>
              <p className="muted" style={{ marginBottom: "0.75rem" }}>
                Constrained by donor safety stock, FEFO expiry (&ge;7d), and 2–8°C cold-chain. Human approval required.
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
                            {t.status === "recommended" && canApproveTransfers ? (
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
              <h2 id="forecast-heading">ML Forecasts &amp; Anomaly Signals (Ridge + RF + GBR + EWMA)</h2>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Facility</th>
                      <th>Item</th>
                      <th>Stock / Safety</th>
                      <th>MAE vs Baseline</th>
                      <th>Runway (90% CI)</th>
                      <th>Risk &amp; Signal</th>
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
                          {fc.holdout_mae} vs {fc.baseline_mae}
                        </td>
                        <td>
                          {fc.days_remaining}d ({fc.ci_90_low}–{fc.ci_90_high}d)
                        </td>
                        <td>
                          <span className={`badge ${fc.risk_level}`}>{fc.risk_level}</span>{" "}
                          {fc.is_anomaly && (
                            <span className="badge warning" title={fc.anomaly_note}>
                              Investigation Signal
                            </span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </>
        )}

        {activeTab === "simulator" && overview && (
          <div className="grid-2">
            <section className="card" aria-labelledby="sim-heading">
              <h2 id="sim-heading">Non-Mutating What-If Digital Twin Simulator</h2>
              <p className="muted" style={{ marginBottom: "1rem" }}>
                Runs on an isolated copy of network state. Production records are never modified.
              </p>
              <div className="form-grid">
                <div className="field">
                  <label htmlFor="sim-fac">Target Facility</label>
                  <select id="sim-fac" value={simFacilityId} onChange={(e) => setSimFacilityId(e.target.value)}>
                    {overview.facilities.map((f) => (
                      <option key={f.id} value={f.id}>
                        {f.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="field">
                  <label htmlFor="sim-surge">Demand Surge (x)</label>
                  <input
                    id="sim-surge"
                    type="number"
                    step="0.2"
                    min={1}
                    max={4}
                    value={simSurge}
                    onChange={(e) => setSimSurge(Number(e.target.value))}
                  />
                </div>
                <div className="field">
                  <label htmlFor="sim-delay">Supply Delay (Days)</label>
                  <input
                    id="sim-delay"
                    type="number"
                    min={0}
                    max={14}
                    value={simDelay}
                    onChange={(e) => setSimDelay(Number(e.target.value))}
                  />
                </div>
              </div>
              <button
                type="button"
                className="btn"
                disabled={
                  busy || (role !== "analyst" && role !== "hospital_admin" && role !== "system_admin")
                }
                onClick={handleRunWhatIf}
              >
                Run Hypothetical Simulation
              </button>

              {whatIf && (
                <div className="list-item" style={{ marginTop: "1rem" }}>
                  <span className="badge warning">{whatIf.hypothetical_label}</span>
                  <div style={{ marginTop: "0.5rem" }}>
                    <strong>{whatIf.target_facility_name}</strong>: Critical alerts{" "}
                    {whatIf.baseline_critical_count} → <strong>{whatIf.simulated_critical_count}</strong> ·
                    MILP transfers needed: <strong>{whatIf.simulated_milp_transfers_needed}</strong>
                  </div>
                </div>
              )}
            </section>

            <section className="card" aria-labelledby="orch-heading">
              <h2 id="orch-heading">5-Agent Operational AI Assistant</h2>
              <p className="muted" style={{ marginBottom: "1rem" }}>
                Advisory only: structured outputs from 5 isolated agents + RAG clinical protocols.
              </p>
              <div className="field" style={{ marginBottom: "1rem" }}>
                <label htmlFor="orch-question">Operational Query (Optional)</label>
                <input
                  id="orch-question"
                  placeholder="e.g., Which cold-chain transfer is highest priority?"
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                />
              </div>
              <button type="button" className="btn" disabled={busy} onClick={handleRunOrchestrator}>
                Generate 5-Agent Brief
              </button>

              {brief && (
                <div style={{ marginTop: "1rem" }}>
                  <div className="list-item" style={{ marginBottom: "0.75rem" }}>
                    <strong>Executive Summary ({brief.synthesis_mode})</strong>
                    <p style={{ margin: "0.35rem 0" }}>{brief.executive_summary}</p>
                    <small className="muted">{brief.safety_notice}</small>
                  </div>
                  <div className="list-stack">
                    {brief.agent_reports.map((ag) => (
                      <div key={ag.agent_name} className="list-item">
                        <strong>{ag.agent_name}</strong>
                        <div className="muted">{ag.summary}</div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </section>
          </div>
        )}
      </main>
    </div>
  );
}

export default App;
