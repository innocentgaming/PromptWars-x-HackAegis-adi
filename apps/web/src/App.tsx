import { useEffect, useState } from "react";
import type { UserRole } from "../../../packages/shared-types/src/index";
import { StatusBadge } from "../../../packages/ui/src/StatusBadge";

const API_BASE =
  (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, "") ||
  "http://localhost:8000";

interface HospitalSummary {
  id: string;
  name: string;
  city_zone: string;
  icu_beds_available: number;
  icu_beds_total: number;
  availability_source: string;
}

const ROLES: { value: UserRole; label: string }[] = [
  { value: "system_admin", label: "System Administrator" },
  { value: "hospital_admin", label: "Hospital Administrator" },
  { value: "doctor", label: "Doctor / Medical Staff" },
  { value: "emergency_coordinator", label: "Emergency Coordinator" },
  { value: "inventory_manager", label: "Inventory Manager" },
  { value: "analyst", label: "Analyst" },
];

export function App() {
  const [role, setRole] = useState<UserRole>("system_admin");
  const [hospitals, setHospitals] = useState<HospitalSummary[]>([]);
  const [healthStatus, setHealthStatus] = useState<string>("checking");
  const [error, setError] = useState<string>("");

  useEffect(() => {
    let cancelled = false;
    async function bootstrap() {
      try {
        setError("");
        const hResp = await fetch(`${API_BASE}/health`);
        if (hResp.ok && !cancelled) {
          const hData = (await hResp.json()) as { status: string };
          setHealthStatus(hData.status);
        }
        const sResp = await fetch(`${API_BASE}/api/v1/auth/session`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ role, actor_name: role }),
        });
        if (!sResp.ok) throw new Error("Session creation failed");
        const { token } = (await sResp.json()) as { token: string };
        const facResp = await fetch(`${API_BASE}/api/v1/hospitals`, {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (facResp.ok && !cancelled) {
          setHospitals((await facResp.json()) as HospitalSummary[]);
        }
      } catch (err) {
        if (!cancelled) {
          setHealthStatus("offline");
          setError(err instanceof Error ? err.message : "Backend unavailable");
        }
      }
    }
    void bootstrap();
    return () => {
      cancelled = true;
    };
  }, [role]);

  return (
    <div style={{ maxWidth: 1120, margin: "0 auto", padding: "1.5rem" }}>
      <header
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: "1rem",
          borderBottom: "1px solid #334155",
          paddingBottom: "1rem",
          marginBottom: "1.25rem",
        }}
      >
        <div>
          <h1 style={{ margin: 0, fontSize: "1.4rem" }}>MediGrid AI</h1>
          <p style={{ margin: 0, color: "#94a3b8", fontSize: "0.9rem" }}>
            Intelligent Healthcare Operations. Connected Emergency Response.
          </p>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
          <StatusBadge
            label={`Gateway: ${healthStatus}`}
            variant={healthStatus === "healthy" ? "good" : "warn"}
          />
          <label htmlFor="role-select" style={{ fontSize: "0.85rem" }}>
            Role:
          </label>
          <select
            id="role-select"
            value={role}
            onChange={(e) => setRole(e.target.value as UserRole)}
            style={{
              background: "#0f172a",
              color: "#f8fafc",
              border: "1px solid #334155",
              padding: "0.4rem 0.6rem",
              borderRadius: "0.4rem",
            }}
          >
            {ROLES.map((r) => (
              <option key={r.value} value={r.value}>
                {r.label}
              </option>
            ))}
          </select>
        </div>
      </header>

      <main>
        {error && (
          <div role="alert" style={{ color: "#fca5a5", marginBottom: "1rem" }}>
            {error}
          </div>
        )}

        <section aria-labelledby="hospitals-heading">
          <h2 id="hospitals-heading">Registered Hospital Network</h2>
          {hospitals.length === 0 ? (
            <p style={{ color: "#94a3b8" }}>No hospital records loaded yet.</p>
          ) : (
            <ul>
              {hospitals.map((h) => (
                <li key={h.id}>
                  <strong>{h.name}</strong> ({h.city_zone}) — ICU {h.icu_beds_available}/
                  {h.icu_beds_total}{" "}
                  <StatusBadge
                    label={h.availability_source}
                    variant={h.availability_source === "verified" ? "good" : "warn"}
                  />
                </li>
              ))}
            </ul>
          )}
        </section>
      </main>
    </div>
  );
}

export default App;
