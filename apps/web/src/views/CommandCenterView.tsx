import { useState } from "react";
import { StatusBadge } from "../../../../packages/ui/src/StatusBadge";

interface CommandCenterViewProps {
  snapshot: any | null;
  canApprove: boolean;
  onTransition: (id: string, targetState: string) => Promise<void>;
  onApprove: (targetType: string, targetId: string, decision: "approve" | "reject", reason: string) => Promise<void>;
}

export function CommandCenterView({
  snapshot,
  canApprove,
  onTransition,
  onApprove,
}: CommandCenterViewProps) {
  const [reason, setReason] = useState("Verified operational readiness and safety constraints.");

  if (!snapshot) {
    return <p className="muted">Loading Command Center telemetry...</p>;
  }

  const awaitingReview = (snapshot.emergencies || []).filter((e: any) =>
    ["CREATED", "REVIEWED", "RESOURCE_CHECKED", "AWAITING_APPROVAL", "ESCALATED"].includes(e.status)
  );

  return (
    <div>
      {snapshot.ai_status === "unavailable" && (
        <div role="alert" className="banner banner-error">
          <strong>AI Service Unavailable:</strong> {snapshot.ai_error}
        </div>
      )}

      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-label">Active Emergencies</div>
          <div className="kpi-value">{(snapshot.emergencies || []).length}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Awaiting Review / Approval</div>
          <div className="kpi-value">{awaitingReview.length}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Pending Transfers</div>
          <div className="kpi-value">{(snapshot.pending_transfers || []).length}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">AI Intelligence</div>
          <div className="kpi-value">{snapshot.ai_status === "available" ? "Online" : "Unavailable"}</div>
        </div>
      </div>

      <div className="grid-2">
        <section className="card" aria-labelledby="cc-em-title">
          <h2 id="cc-em-title">Emergency Queue &amp; Lifecycle</h2>
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>ID</th><th>Condition</th><th>State</th><th>Advance</th></tr>
              </thead>
              <tbody>
                {(snapshot.emergencies || []).map((em: any) => (
                  <tr key={em.id}>
                    <td>{em.id}</td><td>{em.condition}</td>
                    <td><StatusBadge label={em.status} variant={em.status === "COMPLETED" ? "good" : "warn"} /></td>
                    <td>
                      {canApprove && em.status === "CREATED" && (
                        <button type="button" className="btn btn-sm" onClick={() => onTransition(em.id, "REVIEWED")}>
                          Review
                        </button>
                      )}
                      {canApprove && em.status === "REVIEWED" && (
                        <button type="button" className="btn btn-sm" onClick={() => onTransition(em.id, "RESOURCE_CHECKED")}>
                          Check Resources
                        </button>
                      )}
                      {canApprove && em.status === "RESOURCE_CHECKED" && (
                        <button type="button" className="btn btn-sm" onClick={() => onTransition(em.id, "AWAITING_APPROVAL")}>
                          Request Approval
                        </button>
                      )}
                      {canApprove && em.status === "AWAITING_APPROVAL" && (
                        <button type="button" className="btn btn-sm" onClick={() => onApprove("emergency", em.id, "approve", reason)}>
                          Approve
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="card" aria-labelledby="cc-hosp-title">
          <h2 id="cc-hosp-title">Hospital Readiness &amp; Usable Stock</h2>
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Hospital</th><th>ICU / ER</th><th>Usable Insulin</th><th>Freshness</th></tr>
              </thead>
              <tbody>
                {(snapshot.hospital_readiness || []).map((h: any) => (
                  <tr key={h.hospital_id}>
                    <td>{h.hospital_name}</td>
                    <td>{h.icu_beds_available}/{h.icu_beds_total} · {h.er_beds_available}/{h.er_beds_total}</td>
                    <td>{h.usable_insulin_stock}u (res {h.reserved_insulin_units}u)</td>
                    <td>
                      <StatusBadge
                        label={h.freshness}
                        variant={h.freshness === "CONFIRMED" ? "good" : h.freshness === "REPORTED" ? "info" : "crit"}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>

      <div className="grid-2">
        <section className="card" aria-labelledby="cc-apr-title">
          <h2 id="cc-apr-title">Human Approval Center (Idempotent)</h2>
          <div className="field" style={{ marginBottom: "0.75rem" }}>
            <label htmlFor="cc-reason">Approval / Rejection Reason</label>
            <input id="cc-reason" value={reason} onChange={(e) => setReason(e.target.value)} />
          </div>
          {(snapshot.pending_transfers || []).length === 0 ? (
            <p className="muted">No pending medicine transfers awaiting approval.</p>
          ) : (
            <div className="table-wrap">
              <table>
                <thead><tr><th>ID</th><th>Route</th><th>Qty</th><th>Decision</th></tr></thead>
                <tbody>
                  {snapshot.pending_transfers.map((t: any) => (
                    <tr key={t.id}>
                      <td>{t.id}</td><td>{t.from} → {t.to}</td><td>{t.quantity}</td>
                      <td>
                        {canApprove && (
                          <div style={{ display: "flex", gap: "0.3rem" }}>
                            <button type="button" className="btn btn-sm" onClick={() => onApprove("medicine_transfer", t.id, "approve", reason)}>
                              Approve
                            </button>
                            <button type="button" className="btn btn-secondary btn-sm" onClick={() => onApprove("medicine_transfer", t.id, "reject", reason)}>
                              Reject
                            </button>
                          </div>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section className="card" aria-labelledby="cc-aud-title">
          <h2 id="cc-aud-title">Audit Timeline &amp; AI Recommendations</h2>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Time</th><th>Role</th><th>Action</th><th>Resource</th></tr></thead>
              <tbody>
                {(snapshot.audit_timeline || []).slice(0, 8).map((a: any) => (
                  <tr key={a.id}>
                    <td>{a.timestamp}</td><td>{a.actor_role}</td><td>{a.action}</td><td>{a.target_resource}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </div>
  );
}
