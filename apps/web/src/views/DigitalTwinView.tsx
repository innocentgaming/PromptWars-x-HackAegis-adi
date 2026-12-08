import { useState } from "react";
import { StatusBadge } from "../../../../packages/ui/src/StatusBadge";

interface DigitalTwinViewProps {
  hospitals: any[];
  auditLogs: any[];
  canSimulate: boolean;
  onRunSimulation: (payload: Record<string, unknown>) => Promise<any>;
  onRunAgents: (query: string) => Promise<any>;
}

export function DigitalTwinView({
  hospitals,
  auditLogs,
  canSimulate,
  onRunSimulation,
  onRunAgents,
}: DigitalTwinViewProps) {
  const [facId, setFacId] = useState(hospitals[0]?.id || "FAC-CENTRAL");
  const [surge, setSurge] = useState(2.0);
  const [delayDays, setDelayDays] = useState(2);
  const [bedDrop, setBedDrop] = useState(25);
  const [shortagePct, setShortagePct] = useState(15);
  const [workloadAdd, setWorkloadAdd] = useState(1);
  const [enableRedist, setEnableRedist] = useState(true);
  const [simResult, setSimResult] = useState<any | null>(null);

  const [agentQuery, setAgentQuery] = useState("");
  const [agentResult, setAgentResult] = useState<any | null>(null);

  const runSim = async () => {
    const res = await onRunSimulation({
      target_facility_id: facId,
      demand_surge_multiplier: Number(surge),
      supply_delay_days: Number(delayDays),
      bed_reduction_pct: Number(bedDrop),
      stock_shortage_pct: Number(shortagePct),
      enable_redistribution: enableRedist,
      emergency_workload_add: Number(workloadAdd),
    });
    setSimResult(res);
  };

  const runOrch = async () => {
    const res = await onRunAgents(agentQuery);
    setAgentResult(res);
  };

  return (
    <div>
      <section className="card" aria-labelledby="ai-assist-title">
        <h2 id="ai-assist-title">5-Agent AI Assistant &amp; Activity View</h2>
        <p className="muted" style={{ marginBottom: "0.75rem" }}>
          Tool-restricted, PHI-redacted read-only agents. Advisory only — human approval required for all actions.
        </p>
        <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", marginBottom: "0.85rem" }}>
          <input
            aria-label="Ask AI Assistant"
            placeholder="Ask about readiness, shortages, or MILP constraints..."
            value={agentQuery}
            onChange={(e) => setAgentQuery(e.target.value)}
            style={{ flex: 1, minWidth: 240, padding: "0.45rem 0.65rem", borderRadius: "0.4rem", border: "1px solid var(--border)", background: "var(--bg)", color: "var(--text)" }}
          />
          <button type="button" className="btn" onClick={runOrch}>
            Run 5-Agent Brief
          </button>
        </div>

        {agentResult && (
          <div>
            <div className="banner">
              <StatusBadge label={`Trace ${agentResult.trace_id} · ${agentResult.synthesis_mode}`} variant="info" />
              <p style={{ margin: "0.45rem 0 0.25rem" }}>{agentResult.executive_summary}</p>
              <small className="muted">{agentResult.safety_notice}</small>
            </div>
            <div className="grid-2">
              {(agentResult.agent_reports || []).map((a: any) => (
                <div key={a.agent} className="card" style={{ marginBottom: 0 }}>
                  <strong>{a.agent}</strong>{" "}
                  <StatusBadge label={a.status} variant={a.status === "ok" ? "good" : "warn"} />
                  <div className="muted" style={{ margin: "0.25rem 0" }}>Tool: <code>{a.tool_used}</code></div>
                  <div>{a.summary}</div>
                </div>
              ))}
            </div>
          </div>
        )}
      </section>

      <section className="card" aria-labelledby="dt-title">
        <h2 id="dt-title">6-Scenario Hypothetical Digital Twin Simulator</h2>
        <p className="muted" style={{ marginBottom: "0.85rem" }}>
          Runs on isolated deep-copied records. Production/operational tables are never modified.
        </p>

        <div className="form-grid">
          <div className="field">
            <label htmlFor="sim-fac">Target Hospital</label>
            <select id="sim-fac" value={facId} onChange={(e) => setFacId(e.target.value)}>
              {hospitals.map((h) => (
                <option key={h.id} value={h.id}>{h.name}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="sim-surge">Demand Surge (x)</label>
            <input id="sim-surge" type="number" step="0.5" min={1} max={5} value={surge} onChange={(e) => setSurge(Number(e.target.value))} />
          </div>
          <div className="field">
            <label htmlFor="sim-delay">Supply Delay (Days)</label>
            <input id="sim-delay" type="number" min={0} max={14} value={delayDays} onChange={(e) => setDelayDays(Number(e.target.value))} />
          </div>
          <div className="field">
            <label htmlFor="sim-bed">ICU Reduction (%)</label>
            <input id="sim-bed" type="number" min={0} max={80} value={bedDrop} onChange={(e) => setBedDrop(Number(e.target.value))} />
          </div>
          <div className="field">
            <label htmlFor="sim-short">Stock Shortage (%)</label>
            <input id="sim-short" type="number" min={0} max={90} value={shortagePct} onChange={(e) => setShortagePct(Number(e.target.value))} />
          </div>
          <div className="field">
            <label htmlFor="sim-work">Added Emergencies</label>
            <input id="sim-work" type="number" min={0} max={20} value={workloadAdd} onChange={(e) => setWorkloadAdd(Number(e.target.value))} />
          </div>
        </div>

        <label style={{ display: "inline-flex", alignItems: "center", gap: "0.4rem", marginBottom: "0.85rem", fontSize: "0.86rem" }}>
          <input type="checkbox" checked={enableRedist} onChange={(e) => setEnableRedist(e.target.checked)} />
          Enable MILP Inventory Redistribution in Scenario
        </label>
        <br />

        <button type="button" className="btn" disabled={!canSimulate} onClick={runSim}>
          Run Hypothetical Simulation
        </button>

        {simResult && (
          <div className="banner" style={{ marginTop: "1rem" }}>
            <StatusBadge label={simResult.hypothetical_label} variant="warn" />
            <div style={{ marginTop: "0.5rem" }}>
              <strong>{simResult.target_facility_name}</strong>: Projected ICU beds{" "}
              <strong>{simResult.projected_icu_beds_available}</strong> · Critical risks:{" "}
              {simResult.baseline_critical_count} → <strong>{simResult.simulated_critical_count}</strong> ·{" "}
              MILP optimizations needed: <strong>{simResult.simulated_optimizations_needed}</strong>
            </div>
          </div>
        )}
      </section>

      <section className="card" aria-labelledby="aud-title">
        <h2 id="aud-title">Audit History</h2>
        {auditLogs.length === 0 ? (
          <p className="muted">No audit events recorded or restricted for this role.</p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Timestamp</th><th>Actor</th><th>Action</th><th>Resource</th><th>Request ID</th></tr>
              </thead>
              <tbody>
                {auditLogs.slice(0, 15).map((a) => (
                  <tr key={a.id}>
                    <td>{a.timestamp}</td><td>{a.actor_role}</td><td>{a.action}</td>
                    <td>{a.target_resource}</td><td>{a.request_id}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
