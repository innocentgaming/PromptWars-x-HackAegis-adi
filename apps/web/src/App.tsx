import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  Bell,
  Boxes,
  BrainCircuit,
  Building2,
  Cpu,
  LogOut,
  Menu,
  Moon,
  Search,
  Sun,
  Truck,
  Users,
} from "lucide-react";
import { StatusBadge } from "../../../packages/ui/src/StatusBadge";
import { api, type AuthSession } from "./api/client";
import { CommandCenterView } from "./views/CommandCenterView";
import { DashboardView } from "./views/DashboardView";
import { DigitalTwinView } from "./views/DigitalTwinView";
import { EmergenciesView } from "./views/EmergenciesView";
import { HospitalsView } from "./views/HospitalsView";
import { IntelligenceView } from "./views/IntelligenceView";
import { InventoryView } from "./views/InventoryView";
import { LoginView } from "./views/LoginView";
import { PatientsView } from "./views/PatientsView";

type PageId = "dashboard" | "command-center" | "hospitals" | "patients" | "emergencies" | "inventory" | "intelligence" | "twin";

const NAV_ITEMS: { id: PageId; label: string; icon: typeof Activity }[] = [
  { id: "dashboard", label: "Dashboard", icon: Activity },
  { id: "command-center", label: "Command Center", icon: Truck },
  { id: "hospitals", label: "Hospitals", icon: Building2 },
  { id: "patients", label: "Patients & Appointments", icon: Users },
  { id: "emergencies", label: "Emergencies & Blood", icon: Truck },
  { id: "inventory", label: "Inventory & FEFO", icon: Boxes },
  { id: "intelligence", label: "AI Forecasts & MILP", icon: BrainCircuit },
  { id: "twin", label: "Digital Twin & Audit", icon: Cpu },
];

export function App() {
  const [session, setSession] = useState<AuthSession | null>(null);
  const [page, setPage] = useState<PageId>(
    typeof window !== "undefined" && window.location.pathname === "/emergency/command-center"
      ? "command-center"
      : "dashboard"
  );
  const [theme, setTheme] = useState<"light" | "dark">("light");
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [globalSearch, setGlobalSearch] = useState("");
  const [loading, setLoading] = useState(false);
  const [statusMsg, setStatusMsg] = useState("");
  const [errorMsg, setErrorMsg] = useState("");

  // Live backend state
  const [hospitals, setHospitals] = useState<any[]>([]);
  const [patients, setPatients] = useState<any[]>([]);
  const [patientsTotal, setPatientsTotal] = useState(0);
  const [appointments, setAppointments] = useState<any[]>([]);
  const [emergencies, setEmergencies] = useState<any[]>([]);
  const [ambulances, setAmbulances] = useState<any[]>([]);
  const [bloodInventory, setBloodInventory] = useState<any[]>([]);
  const [medicines, setMedicines] = useState<any[]>([]);
  const [batches, setBatches] = useState<any[]>([]);
  const [transfers, setTransfers] = useState<any[]>([]);
  const [movements, setMovements] = useState<any[]>([]);
  const [forecasts, setForecasts] = useState<any[]>([]);
  const [optimizations, setOptimizations] = useState<any[]>([]);
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [commandCenter, setCommandCenter] = useState<any | null>(null);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
  }, [theme]);

  const refreshAll = useCallback(async (tok: string, role: string) => {
    setLoading(true);
    try {
      const canSeePatients = ["system_admin", "hospital_admin", "doctor", "emergency_coordinator"].includes(role);
      const canSeeAudit = ["system_admin", "hospital_admin", "analyst"].includes(role);

      const [h, em, amb, bl, med, bat, trf, mov, fc, opt, cc] = await Promise.all([
        api.listHospitals(tok),
        api.listEmergencies(tok),
        api.listAmbulances(tok),
        api.listBloodInventory(tok),
        api.listMedicines(tok),
        api.listBatches(tok),
        api.listTransfers(tok),
        api.listMovements(tok),
        api.listForecasts(tok),
        api.listOptimizations(tok),
        api.getCommandCenter(tok).catch(() => null),
      ]);
      setCommandCenter(cc);
      setHospitals(h);
      setEmergencies(em);
      setAmbulances(amb);
      setBloodInventory(bl);
      setMedicines(med);
      setBatches(bat);
      setTransfers(trf);
      setMovements(mov);
      setForecasts(fc);
      setOptimizations(opt);

      if (canSeePatients) {
        const [pRes, aRes] = await Promise.all([api.listPatients(tok), api.listAppointments(tok)]);
        setPatients(pRes.items);
        setPatientsTotal(pRes.total);
        setAppointments(aRes);
      } else {
        setPatients([]);
        setPatientsTotal(0);
        setAppointments([]);
      }

      if (canSeeAudit) {
        setAuditLogs(await api.listAuditLogs(tok));
      } else {
        setAuditLogs([]);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to load operational data.");
    } finally {
      setLoading(false);
    }
  }, []);

  const handleLogin = async (username: string, password: string) => {
    setLoading(true);
    setErrorMsg("");
    try {
      const s = await api.login(username, password);
      setSession(s);
      setStatusMsg(`Signed in as ${s.user.full_name} (${s.user.role}).`);
      await refreshAll(s.token, s.user.role);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Login failed.");
    } finally {
      setLoading(false);
    }
  };

  const handleLogout = async () => {
    if (session) {
      await api.logout(session.token).catch(() => undefined);
    }
    setSession(null);
    setPage("dashboard");
  };

  if (!session) {
    return <LoginView onLogin={handleLogin} error={errorMsg} busy={loading} />;
  }

  const role = session.user.role;
  const tok = session.token;
  const runAction = async (fn: () => Promise<unknown>, okText: string) => {
    setErrorMsg("");
    try {
      await fn();
      setStatusMsg(okText);
      await refreshAll(tok, role);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Action failed.");
    }
  };

  const alertCount = forecasts.filter((f) => f.risk_level === "critical").length;
  const currentLabel = NAV_ITEMS.find((i) => i.id === page)?.label || "Dashboard";

  return (
    <div className="shell">
      <a className="skip-link" href="#main-content">
        Skip to main content
      </a>

      <aside className={`sidebar ${mobileNavOpen ? "open" : ""}`} aria-label="Primary navigation">
        <div className="sidebar-brand">
          MediGrid AI
          <small>Operations &amp; Emergency Network</small>
        </div>

        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          return (
            <button
              key={item.id}
              type="button"
              className="nav-item"
              aria-current={page === item.id ? "page" : undefined}
              onClick={() => {
                setPage(item.id);
                setMobileNavOpen(false);
              }}
            >
              <Icon size={16} aria-hidden="true" />
              {item.label}
            </button>
          );
        })}
      </aside>

      <div className="main-col">
        <header className="topbar">
          <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
            <button
              type="button"
              className="btn btn-secondary btn-sm mobile-menu-btn"
              onClick={() => setMobileNavOpen((v) => !v)}
              aria-label="Toggle navigation menu"
            >
              <Menu size={16} />
            </button>
            <nav className="breadcrumbs" aria-label="Breadcrumb">
              MediGrid AI / <strong>{currentLabel}</strong>
            </nav>
          </div>

          <div className="topbar-actions">
            <div style={{ display: "flex", alignItems: "center", gap: "0.35rem" }}>
              <Search size={15} aria-hidden="true" />
              <input
                aria-label="Global search"
                placeholder="Quick filter..."
                value={globalSearch}
                onChange={(e) => setGlobalSearch(e.target.value)}
                style={{ padding: "0.3rem 0.5rem", borderRadius: "0.35rem", border: "1px solid var(--border)", background: "var(--bg)", color: "var(--text)" }}
              />
            </div>

            <StatusBadge label={`${alertCount} Critical Alerts`} variant={alertCount > 0 ? "crit" : "good"} />
            <Bell size={16} aria-label={`${alertCount} active notifications`} />

            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => setTheme((t) => (t === "light" ? "dark" : "light"))}
              aria-label="Toggle color theme"
            >
              {theme === "light" ? <Moon size={14} /> : <Sun size={14} />}
            </button>

            <span style={{ fontSize: "0.82rem" }}>
              <strong>{session.user.full_name}</strong> ({role})
            </span>

            <button type="button" className="btn btn-secondary btn-sm" onClick={handleLogout}>
              <LogOut size={14} style={{ marginRight: 4, verticalAlign: "middle" }} aria-hidden="true" />
              Logout
            </button>
          </div>
        </header>

        <main id="main-content" className="content">
          {statusMsg && (
            <div role="status" aria-live="polite" className="banner">
              {statusMsg}
            </div>
          )}
          {errorMsg && (
            <div role="alert" className="banner banner-error">
              {errorMsg}
            </div>
          )}
          {loading && <div className="skeleton" aria-label="Loading operational data" />}

          {page === "dashboard" && (
            <DashboardView
              hospitals={hospitals}
              patientsTotal={patientsTotal}
              emergencies={emergencies}
              ambulances={ambulances}
              batches={batches}
              forecasts={forecasts}
            />
          )}

          {page === "command-center" && (
            <CommandCenterView
              snapshot={commandCenter}
              canApprove={["system_admin", "hospital_admin", "doctor", "emergency_coordinator", "inventory_manager"].includes(role)}
              onTransition={(id, target) =>
                runAction(() => api.transitionEmergency(tok, id, target), `Emergency transitioned to ${target}.`)
              }
              onApprove={(targetType, targetId, decision, reason) =>
                runAction(
                  () =>
                    api.submitApproval(tok, {
                      target_type: targetType,
                      target_id: targetId,
                      decision,
                      reason,
                      idempotency_key: `${targetType}-${targetId}-${decision}`,
                    }),
                  `Approval recorded for ${targetId}.`
                )
              }
            />
          )}

          {page === "hospitals" && (
            <HospitalsView
              hospitals={hospitals}
              canManage={role === "system_admin" || role === "hospital_admin"}
              onCreateHospital={(p) => runAction(() => api.createHospital(tok, p), "Hospital registered.")}
              onUpdateCapacity={(id, icu, er) =>
                runAction(() => api.updateHospital(tok, id, { icu_beds_available: icu, er_beds_available: er }), "Capacity updated.")
              }
            />
          )}

          {page === "patients" && (
            <PatientsView
              patients={patients}
              patientsTotal={patientsTotal}
              appointments={appointments}
              hospitals={hospitals}
              canEdit={["system_admin", "hospital_admin", "doctor"].includes(role)}
              onSearch={async (q) => {
                const res = await api.listPatients(tok, q);
                setPatients(res.items);
                setPatientsTotal(res.total);
              }}
              onCreatePatient={(p) => runAction(() => api.createPatient(tok, p), "Patient registered.")}
              onCreateAppointment={(p) => runAction(() => api.createAppointment(tok, p), "Appointment scheduled.")}
              onTransitionAppointment={(id, act) =>
                runAction(() => api.transitionAppointment(tok, id, act), `Appointment ${act}ed.`)
              }
            />
          )}

          {page === "emergencies" && (
            <EmergenciesView
              emergencies={emergencies}
              ambulances={ambulances}
              hospitals={hospitals}
              bloodInventory={bloodInventory}
              canCoordinate={["system_admin", "hospital_admin", "doctor", "emergency_coordinator"].includes(role)}
              onCreateEmergency={(p) => runAction(() => api.createEmergency(tok, p), "Emergency registered.")}
              onActionEmergency={(id, act) => runAction(() => api.actionEmergency(tok, id, act), `Emergency ${act}d.`)}
              onRequestAmbulance={(ambId, emId, facId) =>
                runAction(() => api.requestAmbulance(tok, ambId, emId, facId), "Ambulance assignment requested.")
              }
              onApproveAmbulance={(ambId) =>
                runAction(() => api.approveAmbulance(tok, ambId), "Ambulance dispatch approved.")
              }
            />
          )}

          {page === "inventory" && (
            <InventoryView
              medicines={medicines}
              batches={batches}
              transfers={transfers}
              movements={movements}
              hospitals={hospitals}
              canManage={["system_admin", "hospital_admin", "inventory_manager"].includes(role)}
              onCreateBatch={(p) => runAction(() => api.createBatch(tok, p), "Batch created.")}
              onConsumeFefo={(p) => runAction(() => api.consumeFefo(tok, p), "FEFO consumption recorded.")}
              onDecideTransfer={(id, d) => runAction(() => api.decideTransfer(tok, id, d), `Transfer ${d}d.`)}
            />
          )}

          {page === "intelligence" && (
            <IntelligenceView forecasts={forecasts} optimizations={optimizations} />
          )}

          {page === "twin" && (
            <DigitalTwinView
              hospitals={hospitals}
              auditLogs={auditLogs}
              canSimulate={["system_admin", "hospital_admin", "analyst"].includes(role)}
              onRunSimulation={(p) => api.runSimulation(tok, p)}
              onRunAgents={(q) => api.runAgents(tok, q)}
            />
          )}
        </main>
      </div>
    </div>
  );
}

export default App;
