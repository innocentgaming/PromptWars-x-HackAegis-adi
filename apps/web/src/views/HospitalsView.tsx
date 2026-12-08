import { FormEvent, useState } from "react";
import { StatusBadge } from "../../../../packages/ui/src/StatusBadge";

interface HospitalsViewProps {
  hospitals: any[];
  canManage: boolean;
  onCreateHospital: (payload: Record<string, unknown>) => Promise<void>;
  onUpdateCapacity: (id: string, icu: number, er: number) => Promise<void>;
}

export function HospitalsView({
  hospitals,
  canManage,
  onCreateHospital,
  onUpdateCapacity,
}: HospitalsViewProps) {
  const [zoneFilter, setZoneFilter] = useState("");
  const [name, setName] = useState("");
  const [cityZone, setCityZone] = useState("Central Hub");
  const [icuTotal, setIcuTotal] = useState(12);
  const [icuAvail, setIcuAvail] = useState(6);
  const [erTotal, setErTotal] = useState(20);
  const [erAvail, setErAvail] = useState(10);
  const [formErr, setFormErr] = useState("");

  const filtered = hospitals.filter(
    (h) => !zoneFilter.trim() || h.city_zone.toLowerCase().includes(zoneFilter.toLowerCase()) || h.name.toLowerCase().includes(zoneFilter.toLowerCase())
  );

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (name.trim().length < 3) {
      setFormErr("Hospital name must be at least 3 characters.");
      return;
    }
    if (icuAvail > icuTotal || erAvail > erTotal) {
      setFormErr("Available beds cannot exceed total beds.");
      return;
    }
    setFormErr("");
    await onCreateHospital({
      name: name.trim(),
      city_zone: cityZone.trim(),
      icu_beds_total: Number(icuTotal),
      icu_beds_available: Number(icuAvail),
      er_beds_total: Number(erTotal),
      er_beds_available: Number(erAvail),
    });
    setName("");
  };

  return (
    <div className="grid-2">
      <section className="card" aria-labelledby="hosp-list-title">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.75rem", flexWrap: "wrap", marginBottom: "0.75rem" }}>
          <h2 id="hosp-list-title">Hospital Network</h2>
          <div className="field">
            <label htmlFor="hosp-filter">Filter by name or zone</label>
            <input
              id="hosp-filter"
              placeholder="Search hospitals..."
              value={zoneFilter}
              onChange={(e) => setZoneFilter(e.target.value)}
            />
          </div>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Hospital</th>
                <th>Zone</th>
                <th>ICU / ER</th>
                <th>Freshness</th>
                <th>Quick Update</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((h) => (
                <tr key={h.id}>
                  <td>
                    <strong>{h.name}</strong>
                    <div className="muted">{h.id}</div>
                  </td>
                  <td>{h.city_zone}</td>
                  <td>
                    ICU {h.icu_beds_available}/{h.icu_beds_total} · ER {h.er_beds_available}/{h.er_beds_total}
                  </td>
                  <td>
                    <StatusBadge
                      label={h.availability_source}
                      variant={h.availability_source === "verified" ? "good" : "warn"}
                    />
                  </td>
                  <td>
                    {canManage ? (
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => onUpdateCapacity(h.id, Math.max(0, h.icu_beds_available + 1), h.er_beds_available)}
                      >
                        +1 ICU
                      </button>
                    ) : (
                      <span className="muted">Read-only</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="card" aria-labelledby="hosp-create-title">
        <h2 id="hosp-create-title">Register New Hospital</h2>
        {formErr && (
          <div role="alert" className="banner banner-error">
            {formErr}
          </div>
        )}
        <form onSubmit={submit}>
          <div className="form-grid">
            <div className="field">
              <label htmlFor="hosp-name">Hospital Name</label>
              <input id="hosp-name" value={name} onChange={(e) => setName(e.target.value)} required />
            </div>
            <div className="field">
              <label htmlFor="hosp-zone">City Zone</label>
              <input id="hosp-zone" value={cityZone} onChange={(e) => setCityZone(e.target.value)} required />
            </div>
            <div className="field">
              <label htmlFor="icu-total">Total ICU</label>
              <input id="icu-total" type="number" min={0} value={icuTotal} onChange={(e) => setIcuTotal(Number(e.target.value))} />
            </div>
            <div className="field">
              <label htmlFor="icu-avail">Available ICU</label>
              <input id="icu-avail" type="number" min={0} value={icuAvail} onChange={(e) => setIcuAvail(Number(e.target.value))} />
            </div>
            <div className="field">
              <label htmlFor="er-total">Total ER</label>
              <input id="er-total" type="number" min={0} value={erTotal} onChange={(e) => setErTotal(Number(e.target.value))} />
            </div>
            <div className="field">
              <label htmlFor="er-avail">Available ER</label>
              <input id="er-avail" type="number" min={0} value={erAvail} onChange={(e) => setErAvail(Number(e.target.value))} />
            </div>
          </div>
          <button type="submit" className="btn" disabled={!canManage}>
            Create Hospital
          </button>
        </form>
      </section>
    </div>
  );
}
