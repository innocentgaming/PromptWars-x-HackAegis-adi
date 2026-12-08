import { FormEvent, useState } from "react";
import { StatusBadge } from "../../../../packages/ui/src/StatusBadge";

interface InventoryViewProps {
  medicines: any[];
  batches: any[];
  transfers: any[];
  movements: any[];
  hospitals: any[];
  canManage: boolean;
  onCreateBatch: (payload: Record<string, unknown>) => Promise<void>;
  onConsumeFefo: (payload: Record<string, unknown>) => Promise<void>;
  onDecideTransfer: (id: string, decision: "approve" | "reject") => Promise<void>;
}

export function InventoryView({
  medicines,
  batches,
  transfers,
  movements,
  hospitals,
  canManage,
  onCreateBatch,
  onConsumeFefo,
  onDecideTransfer,
}: InventoryViewProps) {
  const [batchId, setBatchId] = useState("");
  const [facId, setFacId] = useState(hospitals[0]?.id || "FAC-CENTRAL");
  const [itemId, setItemId] = useState(medicines[0]?.item_id || "INSULIN");
  const [qty, setQty] = useState(25);
  const [expiryDate, setExpiryDate] = useState("2027-06-30");

  const submitBatch = async (e: FormEvent) => {
    e.preventDefault();
    await onCreateBatch({
      batch_id: batchId.trim(),
      facility_id: facId,
      item_id: itemId,
      quantity: Number(qty),
      expiry_date: expiryDate,
    });
    setBatchId("");
  };

  return (
    <div>
      <div className="grid-2">
        <section className="card" aria-labelledby="batch-add-title">
          <h2 id="batch-add-title">Add Medicine Batch (FEFO Tracked)</h2>
          <form onSubmit={submitBatch}>
            <div className="form-grid">
              <div className="field">
                <label htmlFor="b-id">Batch Number</label>
                <input id="b-id" value={batchId} onChange={(e) => setBatchId(e.target.value)} placeholder="INS-2027A" required />
              </div>
              <div className="field">
                <label htmlFor="b-fac">Hospital</label>
                <select id="b-fac" value={facId} onChange={(e) => setFacId(e.target.value)}>
                  {hospitals.map((h) => (
                    <option key={h.id} value={h.id}>{h.name}</option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label htmlFor="b-med">Medicine</label>
                <select id="b-med" value={itemId} onChange={(e) => setItemId(e.target.value)}>
                  {medicines.map((m) => (
                    <option key={m.item_id} value={m.item_id}>{m.item_name}</option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label htmlFor="b-qty">Quantity</label>
                <input id="b-qty" type="number" min={1} value={qty} onChange={(e) => setQty(Number(e.target.value))} />
              </div>
              <div className="field">
                <label htmlFor="b-exp">Expiry Date</label>
                <input id="b-exp" value={expiryDate} onChange={(e) => setExpiryDate(e.target.value)} required />
              </div>
            </div>
            <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
              <button type="submit" className="btn" disabled={!canManage}>Create Batch</button>
              <button
                type="button"
                className="btn btn-secondary"
                disabled={!canManage}
                onClick={() => onConsumeFefo({ facility_id: facId, item_id: itemId, units: 5 })}
              >
                Consume 5 Units (FEFO)
              </button>
            </div>
          </form>
        </section>

        <section className="card" aria-labelledby="trf-title">
          <h2 id="trf-title">Transfer Requests &amp; Approvals</h2>
          {transfers.length === 0 ? (
            <p className="muted">No transfer requests pending.</p>
          ) : (
            <div className="table-wrap">
              <table>
                <thead><tr><th>ID</th><th>Route</th><th>Qty</th><th>Status</th><th>Action</th></tr></thead>
                <tbody>
                  {transfers.map((t) => (
                    <tr key={t.id}>
                      <td>{t.id}</td><td>{t.from_facility_id} → {t.to_facility_id}</td><td>{t.quantity}</td>
                      <td><StatusBadge label={t.status} variant={t.status === "approved" ? "good" : "warn"} /></td>
                      <td>
                        {canManage && t.status === "pending" && (
                          <div style={{ display: "flex", gap: "0.3rem" }}>
                            <button type="button" className="btn btn-sm" onClick={() => onDecideTransfer(t.id, "approve")}>Approve</button>
                            <button type="button" className="btn btn-secondary btn-sm" onClick={() => onDecideTransfer(t.id, "reject")}>Reject</button>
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
      </div>

      <section className="card" aria-labelledby="batch-tbl-title">
        <h2 id="batch-tbl-title">FEFO Inventory Batches (Earliest Expiry First)</h2>
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>Batch</th><th>Facility</th><th>Item</th><th>Qty</th><th>Expiry</th><th>FEFO Status</th></tr>
            </thead>
            <tbody>
              {batches.map((b, idx) => (
                <tr key={b.batch_id}>
                  <td>{b.batch_id}</td><td>{b.facility_id}</td><td>{b.item_id}</td><td>{b.quantity}</td><td>{b.expiry_date}</td>
                  <td>
                    <StatusBadge
                      label={idx === 0 ? "FEFO Priority #1" : b.quantity <= 15 ? "Low Stock" : "In Stock"}
                      variant={idx === 0 ? "warn" : b.quantity <= 15 ? "crit" : "good"}
                    />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="card" aria-labelledby="mov-title">
        <h2 id="mov-title">Stock Movement History</h2>
        <div className="table-wrap">
          <table>
            <thead><tr><th>ID</th><th>Facility</th><th>Batch</th><th>Type</th><th>Delta</th></tr></thead>
            <tbody>
              {movements.slice(0, 10).map((m) => (
                <tr key={m.id}>
                  <td>{m.id}</td><td>{m.facility_id}</td><td>{m.batch_id}</td><td>{m.movement_type}</td><td>{m.quantity_delta}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
