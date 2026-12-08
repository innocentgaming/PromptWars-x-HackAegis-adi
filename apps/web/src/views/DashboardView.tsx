import { BarChartCard } from "../components/BarChartCard";

interface DashboardViewProps {
  hospitals: any[];
  patientsTotal: number;
  emergencies: any[];
  ambulances: any[];
  batches: any[];
  forecasts: any[];
}

export function DashboardView({
  hospitals,
  patientsTotal,
  emergencies,
  ambulances,
  batches,
  forecasts,
}: DashboardViewProps) {
  const icuAvail = hospitals.reduce((s, h) => s + (h.icu_beds_available ?? 0), 0);
  const icuTotal = hospitals.reduce((s, h) => s + (h.icu_beds_total ?? 0), 0);
  const activeEm = emergencies.filter((e) => e.status !== "closed").length;
  const activeAmb = ambulances.filter((a) => a.status !== "idle").length;
  const lowStock = batches.filter((b) => b.quantity <= 15).length;
  const criticalForecasts = forecasts.filter((f) => f.risk_level === "critical").length;

  return (
    <div>
      <div className="kpi-grid" aria-label="Backend-connected operational metrics">
        <div className="kpi-card">
          <div className="kpi-label">Registered Hospitals</div>
          <div className="kpi-value">{hospitals.length}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Active Patients</div>
          <div className="kpi-value">{patientsTotal}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">ICU Availability</div>
          <div className="kpi-value">
            {icuAvail}/{icuTotal}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Active Emergencies / Ambulances</div>
          <div className="kpi-value">
            {activeEm} / {activeAmb}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Low-Stock Batches</div>
          <div className="kpi-value">{lowStock}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Predicted Stockout Risks</div>
          <div className="kpi-value">{criticalForecasts}</div>
        </div>
      </div>

      <div className="grid-2">
        <BarChartCard
          title="Hospital ICU Capacity (Live API)"
          subtitle="Available vs. total ICU beds per registered facility"
          data={hospitals.map((h) => ({
            label: `${h.name} (${h.availability_source})`,
            value: h.icu_beds_available,
            secondaryValue: h.icu_beds_total,
            color: h.icu_beds_available <= 2 ? "var(--crit)" : "var(--good)",
          }))}
          unit=" beds"
        />

        <BarChartCard
          title="Medicine Demand Forecast Runway"
          subtitle="ML-predicted days remaining before stockout"
          data={forecasts.slice(0, 6).map((f) => ({
            label: `${f.facility_name.split(" ")[0]} · ${f.item_id}`,
            value: f.days_remaining,
            color: f.risk_level === "critical" ? "var(--crit)" : f.risk_level === "warning" ? "var(--warn)" : "var(--good)",
          }))}
          unit="d"
        />

        <BarChartCard
          title="Inventory Batch Quantities (FEFO Order)"
          subtitle="Earliest-expiring batches across facilities"
          data={batches.slice(0, 6).map((b) => ({
            label: `${b.batch_id} (exp ${b.expiry_date})`,
            value: b.quantity,
            color: b.quantity <= 15 ? "var(--warn)" : "var(--primary)",
          }))}
          unit=" u"
        />

        <BarChartCard
          title="Emergency Activity by Severity"
          subtitle="Live distribution of registered emergency requests"
          data={[
            { label: "Critical", value: emergencies.filter((e) => e.severity === "critical").length, color: "var(--crit)" },
            { label: "High", value: emergencies.filter((e) => e.severity === "high").length, color: "var(--warn)" },
            { label: "Moderate", value: emergencies.filter((e) => e.severity === "moderate").length, color: "var(--primary)" },
          ]}
        />
      </div>
    </div>
  );
}
