import { useState } from "react";
import { StatusBadge } from "../../../../packages/ui/src/StatusBadge";

interface DigitalTwinViewProps {
  hospitals: any[];
  auditLogs: any[];
  canSimulate: boolean;
  onRunSimulation: (payload: Record<string, unknown>) => Promise<any>;
}

export function DigitalTwinView({
  hospitals,
  auditLogs,
  canSimulate,
  onRunSimulation,
}: DigitalTwinViewProps) {
  const [facId, setFacId] = useState(hospitals[0]?.id || "FAC-CENTRAL");
  const [surge, setSurge] = useState(2.0);
  const [delayDays, setDelayDays] = useState(2);
  const [bedDrop, setBedDrop] = useState(25);
  const [simResult, setSimResult] = useState<any | null>(null);

  const runSim = async () => {
    const res = await onRunSimulation({
      target_facility_id: facId,
      demand_surge_multiplier: Number(surge),
      supply_delay_days: Number(delayDays),
      bed_reduction_pct: Number(bedDrop),
    });
    setSimResult(res);
  };

  return (
    <div>
      <section className="card" aria-labelledby="dt-title">
        <h2 id="dt-title">Hypothetical What-If Digital Twin Simulator</h2>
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
        </div>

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
