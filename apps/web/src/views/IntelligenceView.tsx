import { StatusBadge } from "../../../../packages/ui/src/StatusBadge";
import { BarChartCard } from "../components/BarChartCard";

interface IntelligenceViewProps {
  forecasts: any[];
  optimizations: any[];
}

export function IntelligenceView({ forecasts, optimizations }: IntelligenceViewProps) {
  return (
    <div>
      <BarChartCard
        title="Model Accuracy: ML Ensemble MAE vs. Naive Baseline MAE"
        subtitle="Lower MAE indicates stronger 5-day holdout accuracy (Ridge + RandomForest + GradientBoosting)"
        data={forecasts.slice(0, 6).map((f) => ({
          label: `${f.facility_name.split(" ")[0]} · ${f.item_id}`,
          value: f.holdout_mae,
          secondaryValue: f.baseline_mae,
          color: "var(--primary)",
        }))}
      />

      <section className="card" aria-labelledby="fc-title">
        <h2 id="fc-title">AI Demand Forecasts &amp; Anomaly Investigation</h2>
        <p className="muted" style={{ marginBottom: "0.75rem" }}>
          Anomalies are investigation signals, not proof of misconduct. Model: {forecasts[0]?.model_version || "medigrid-ml-v1.0"}.
        </p>
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>Facility</th><th>Item</th><th>Burn/Day</th><th>Runway (90% CI)</th><th>Risk</th><th>Anomaly Signal</th></tr>
            </thead>
            <tbody>
              {forecasts.map((f) => (
                <tr key={`${f.facility_id}-${f.item_id}`}>
                  <td>{f.facility_name}</td><td>{f.item_name}</td><td>{f.predicted_daily_burn}</td>
                  <td>{f.days_remaining}d ({f.ci_90_low}–{f.ci_90_high}d)</td>
                  <td><StatusBadge label={f.risk_level} variant={f.risk_level === "critical" ? "crit" : f.risk_level === "warning" ? "warn" : "good"} /></td>
                  <td>{f.is_anomaly ? <StatusBadge label={`Signal (${f.anomaly_score})`} variant="warn" /> : "Normal"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="card" aria-labelledby="opt-title">
        <h2 id="opt-title">SciPy HiGHS MILP Optimization Recommendations</h2>
        <p className="muted" style={{ marginBottom: "0.75rem" }}>
          Advisory only — all recommended transfers preserve donor safety stock and require human approval.
        </p>
        {optimizations.length === 0 ? (
          <p className="muted">No inter-hospital redistributions required under current stock levels.</p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>ID</th><th>Route</th><th>Item &amp; Batch</th><th>Qty</th><th>Cold-Chain</th><th>Assumptions</th></tr>
              </thead>
              <tbody>
                {optimizations.map((o) => (
                  <tr key={o.id}>
                    <td>{o.id}</td><td>{o.from_facility_name} → {o.to_facility_name}</td>
                    <td>{o.item_name} ({o.batch_id})</td><td>{o.quantity}</td>
                    <td>{o.cold_chain_verified ? "Verified" : "Standard"}</td>
                    <td className="muted">{o.assumptions}</td>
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
