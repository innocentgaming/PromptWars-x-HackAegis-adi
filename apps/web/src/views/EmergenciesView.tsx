import { FormEvent, useState } from "react";
import { StatusBadge } from "../../../../packages/ui/src/StatusBadge";
import { ModalDialog } from "../components/ModalDialog";

interface EmergenciesViewProps {
  emergencies: any[];
  ambulances: any[];
  hospitals: any[];
  bloodInventory: any[];
  canCoordinate: boolean;
  onCreateEmergency: (payload: Record<string, unknown>) => Promise<void>;
  onActionEmergency: (id: string, action: "escalate" | "approve" | "close") => Promise<void>;
  onRequestAmbulance: (ambId: string, emId: string, facId: string) => Promise<void>;
  onApproveAmbulance: (ambId: string) => Promise<void>;
}

export function EmergenciesView({
  emergencies,
  ambulances,
  hospitals,
  bloodInventory,
  canCoordinate,
  onCreateEmergency,
  onActionEmergency,
  onRequestAmbulance,
  onApproveAmbulance,
}: EmergenciesViewProps) {
  const [alias, setAlias] = useState("Synthetic-SOS");
  const [condition, setCondition] = useState("Acute Trauma Support");
  const [severity, setSeverity] = useState("critical");
  const [itemId, setItemId] = useState("INSULIN");
  const [units, setUnits] = useState(2);
  const [approvalAmbId, setApprovalAmbId] = useState<string | null>(null);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    await onCreateEmergency({
      patient_alias: alias,
      condition,
      severity,
      required_item_id: itemId,
      required_units: Number(units),
    });
  };

  return (
    <div>
      <div className="grid-2">
        <section className="card" aria-labelledby="em-create-title">
          <h2 id="em-create-title">Create Emergency Request</h2>
          <p className="muted" style={{ marginBottom: "0.75rem" }}>
            Operational coordination only (no autonomous clinical diagnosis).
          </p>
          <form onSubmit={submit}>
            <div className="form-grid">
              <div className="field">
                <label htmlFor="em-alias">Patient Alias</label>
                <input id="em-alias" value={alias} onChange={(e) => setAlias(e.target.value)} required />
              </div>
              <div className="field">
                <label htmlFor="em-cond">Resource Requirement</label>
                <input id="em-cond" value={condition} onChange={(e) => setCondition(e.target.value)} required />
              </div>
              <div className="field">
                <label htmlFor="em-sev">Priority</label>
                <select id="em-sev" value={severity} onChange={(e) => setSeverity(e.target.value)}>
                  <option value="critical">Critical</option>
                  <option value="high">High</option>
                  <option value="moderate">Moderate</option>
                </select>
              </div>
              <div className="field">
                <label htmlFor="em-item">Required Supply</label>
                <select id="em-item" value={itemId} onChange={(e) => setItemId(e.target.value)}>
                  <option value="INSULIN">INSULIN</option>
                  <option value="EPINEPHRINE">EPINEPHRINE</option>
                </select>
              </div>
              <div className="field">
                <label htmlFor="em-units">Units</label>
                <input id="em-units" type="number" min={1} value={units} onChange={(e) => setUnits(Number(e.target.value))} />
              </div>
            </div>
            <button type="submit" className="btn" disabled={!canCoordinate}>Register Emergency</button>
          </form>
        </section>

        <section className="card" aria-labelledby="amb-title">
          <h2 id="amb-title">Ambulance Fleet &amp; Blood Bank</h2>
          <div className="table-wrap" style={{ marginBottom: "0.85rem" }}>
            <table>
              <thead>
                <tr><th>Callsign</th><th>Status</th><th>Trip</th><th>Action</th></tr>
              </thead>
              <tbody>
                {ambulances.map((a) => (
                  <tr key={a.id}>
                    <td>{a.callsign}</td>
                    <td><StatusBadge label={a.status} variant={a.status === "idle" ? "good" : "warn"} /></td>
                    <td>{a.trip_status}</td>
                    <td>
                      {canCoordinate && a.status === "idle" && emergencies[0] && (
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => onRequestAmbulance(a.id, emergencies[0].id, hospitals[0]?.id || "FAC-CENTRAL")}
                        >
                          Request Assign
                        </button>
                      )}
                      {canCoordinate && a.status === "assignment_requested" && (
                        <button type="button" className="btn btn-sm" onClick={() => setApprovalAmbId(a.id)}>
                          Approve Dispatch
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <h3>Blood Bank Inventory</h3>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Facility</th><th>Group</th><th>Units</th><th>Expiry</th></tr></thead>
              <tbody>
                {bloodInventory.map((b) => (
                  <tr key={b.id}>
                    <td>{b.facility_id}</td><td>{b.blood_group}</td><td>{b.units_available}</td><td>{b.expiry_date}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>

      <section className="card" aria-labelledby="em-queue-title">
        <h2 id="em-queue-title">Emergency Queue &amp; Hospital Readiness</h2>
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>ID</th><th>Condition</th><th>Priority</th><th>Hospital &amp; Freshness</th><th>Status</th><th>Actions</th></tr>
            </thead>
            <tbody>
              {emergencies.map((em) => (
                <tr key={em.id}>
                  <td>{em.id}</td><td>{em.condition}</td>
                  <td><StatusBadge label={em.severity} variant={em.severity === "critical" ? "crit" : "warn"} /></td>
                  <td>
                    {em.assigned_facility_id || "Unassigned"}{" "}
                    <StatusBadge
                      label={em.facility_availability_source}
                      variant={em.facility_availability_source === "verified" ? "good" : "warn"}
                    />
                  </td>
                  <td>{em.status}</td>
                  <td>
                    {canCoordinate && em.status !== "closed" && (
                      <div style={{ display: "flex", gap: "0.3rem" }}>
                        <button type="button" className="btn btn-secondary btn-sm" onClick={() => onActionEmergency(em.id, "escalate")}>
                          Escalate
                        </button>
                        <button type="button" className="btn btn-sm" onClick={() => onActionEmergency(em.id, "close")}>
                          Close
                        </button>
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <ModalDialog
        open={Boolean(approvalAmbId)}
        title="Authorize Ambulance Dispatch"
        onClose={() => setApprovalAmbId(null)}
      >
        <p className="muted" style={{ marginBottom: "1rem" }}>
          Confirm authorized dispatch for ambulance <strong>{approvalAmbId}</strong>?
        </p>
        <button
          type="button"
          className="btn"
          onClick={async () => {
            if (approvalAmbId) await onApproveAmbulance(approvalAmbId);
            setApprovalAmbId(null);
          }}
        >
          Confirm Dispatch Approval
        </button>
      </ModalDialog>
    </div>
  );
}
