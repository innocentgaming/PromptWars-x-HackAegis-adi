import { FormEvent, useState } from "react";
import { StatusBadge } from "../../../../packages/ui/src/StatusBadge";

interface PatientsViewProps {
  patients: any[];
  patientsTotal: number;
  appointments: any[];
  hospitals: any[];
  canEdit: boolean;
  onSearch: (q: string) => Promise<void>;
  onCreatePatient: (payload: Record<string, unknown>) => Promise<void>;
  onCreateAppointment: (payload: Record<string, unknown>) => Promise<void>;
  onTransitionAppointment: (id: string, action: "confirm" | "cancel") => Promise<void>;
}

export function PatientsView({
  patients,
  patientsTotal,
  appointments,
  hospitals,
  canEdit,
  onSearch,
  onCreatePatient,
  onCreateAppointment,
  onTransitionAppointment,
}: PatientsViewProps) {
  const [searchQ, setSearchQ] = useState("");
  const [alias, setAlias] = useState("");
  const [bloodGroup, setBloodGroup] = useState("O-");
  const [facilityId, setFacilityId] = useState(hospitals[0]?.id || "FAC-CENTRAL");
  const [aptPatientId, setAptPatientId] = useState(patients[0]?.id || "PAT-101");
  const [dept, setDept] = useState("Cardiology");
  const [scheduledFor, setScheduledFor] = useState("2026-12-18 10:30");
  const [err, setErr] = useState("");

  const submitPatient = async (e: FormEvent) => {
    e.preventDefault();
    if (alias.trim().length < 2) {
      setErr("Patient alias must be at least 2 characters.");
      return;
    }
    setErr("");
    await onCreatePatient({
      alias: alias.trim(),
      age_group: "Adult (30-45)",
      blood_group: bloodGroup,
      assigned_facility_id: facilityId,
    });
    setAlias("");
  };

  const submitApt = async (e: FormEvent) => {
    e.preventDefault();
    await onCreateAppointment({
      patient_id: aptPatientId || patients[0]?.id,
      facility_id: facilityId,
      department: dept,
      scheduled_for: scheduledFor,
    });
  };

  return (
    <div className="grid-2">
      <section className="card" aria-labelledby="pat-reg-title">
        <h2 id="pat-reg-title">Register Synthetic Patient</h2>
        {err && <div role="alert" className="banner banner-error">{err}</div>}
        <form onSubmit={submitPatient} style={{ marginBottom: "1.25rem" }}>
          <div className="form-grid">
            <div className="field">
              <label htmlFor="pat-alias">Synthetic Alias</label>
              <input id="pat-alias" value={alias} onChange={(e) => setAlias(e.target.value)} required />
            </div>
            <div className="field">
              <label htmlFor="pat-blood">Blood Group</label>
              <select id="pat-blood" value={bloodGroup} onChange={(e) => setBloodGroup(e.target.value)}>
                {["O-", "O+", "A+", "A-", "B+", "B-", "AB+", "AB-"].map((bg) => (
                  <option key={bg} value={bg}>{bg}</option>
                ))}
              </select>
            </div>
            <div className="field">
              <label htmlFor="pat-fac">Assigned Hospital</label>
              <select id="pat-fac" value={facilityId} onChange={(e) => setFacilityId(e.target.value)}>
                {hospitals.map((h) => (
                  <option key={h.id} value={h.id}>{h.name}</option>
                ))}
              </select>
            </div>
          </div>
          <button type="submit" className="btn" disabled={!canEdit}>Register Patient</button>
        </form>

        <h3>Schedule Appointment</h3>
        <form onSubmit={submitApt}>
          <div className="form-grid">
            <div className="field">
              <label htmlFor="apt-pat">Patient</label>
              <select id="apt-pat" value={aptPatientId} onChange={(e) => setAptPatientId(e.target.value)}>
                {patients.map((p) => (
                  <option key={p.id} value={p.id}>{p.alias} ({p.id})</option>
                ))}
              </select>
            </div>
            <div className="field">
              <label htmlFor="apt-dept">Department</label>
              <input id="apt-dept" value={dept} onChange={(e) => setDept(e.target.value)} required />
            </div>
            <div className="field">
              <label htmlFor="apt-when">Date &amp; Time</label>
              <input id="apt-when" value={scheduledFor} onChange={(e) => setScheduledFor(e.target.value)} required />
            </div>
          </div>
          <button type="submit" className="btn" disabled={!canEdit || patients.length === 0}>
            Create Appointment
          </button>
        </form>
      </section>

      <section className="card" aria-labelledby="pat-list-title">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.75rem", flexWrap: "wrap", marginBottom: "0.75rem" }}>
          <h2 id="pat-list-title">Patients ({patientsTotal}) &amp; Appointments</h2>
          <div style={{ display: "flex", gap: "0.4rem" }}>
            <input
              aria-label="Search patients"
              placeholder="Search alias or ID..."
              value={searchQ}
              onChange={(e) => setSearchQ(e.target.value)}
            />
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => onSearch(searchQ)}>
              Search
            </button>
          </div>
        </div>

        <div className="table-wrap" style={{ marginBottom: "1rem" }}>
          <table>
            <thead>
              <tr><th>ID</th><th>Alias</th><th>Blood</th><th>Status</th></tr>
            </thead>
            <tbody>
              {patients.map((p) => (
                <tr key={p.id}>
                  <td>{p.id}</td><td>{p.alias}</td><td>{p.blood_group}</td>
                  <td><StatusBadge label={p.status} variant="good" /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <h3>Appointments</h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>ID</th><th>Department</th><th>Time</th><th>Status</th><th>Actions</th></tr>
            </thead>
            <tbody>
              {appointments.map((a) => (
                <tr key={a.id}>
                  <td>{a.id}</td><td>{a.department}</td><td>{a.scheduled_for}</td>
                  <td>
                    <StatusBadge
                      label={a.status}
                      variant={a.status === "cancelled" ? "crit" : a.status === "confirmed" ? "good" : "info"}
                    />
                  </td>
                  <td>
                    {canEdit && a.status === "scheduled" && (
                      <div style={{ display: "flex", gap: "0.3rem" }}>
                        <button type="button" className="btn btn-sm" onClick={() => onTransitionAppointment(a.id, "confirm")}>
                          Confirm
                        </button>
                        <button type="button" className="btn btn-secondary btn-sm" onClick={() => onTransitionAppointment(a.id, "cancel")}>
                          Cancel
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
    </div>
  );
}
