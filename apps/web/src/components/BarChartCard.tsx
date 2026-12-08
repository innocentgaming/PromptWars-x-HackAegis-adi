interface BarDatum {
  label: string;
  value: number;
  secondaryValue?: number;
  color?: string;
}

interface BarChartCardProps {
  title: string;
  subtitle: string;
  data: BarDatum[];
  unit?: string;
}

export function BarChartCard({ title, subtitle, data, unit = "" }: BarChartCardProps) {
  const maxVal = Math.max(1, ...data.map((d) => Math.max(d.value, d.secondaryValue ?? 0)));

  return (
    <section className="card" aria-label={title}>
      <h3>{title}</h3>
      <p className="muted" style={{ marginBottom: "0.75rem" }}>
        {subtitle}
      </p>
      {data.length === 0 ? (
        <p className="muted">No data available for this chart.</p>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: "0.55rem" }}>
          {data.map((d) => (
            <div key={d.label}>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.82rem" }}>
                <span>{d.label}</span>
                <strong>
                  {d.value}
                  {unit}
                  {d.secondaryValue !== undefined ? ` / ${d.secondaryValue}${unit}` : ""}
                </strong>
              </div>
              <div
                style={{
                  height: 10,
                  background: "var(--surface-alt)",
                  borderRadius: 999,
                  overflow: "hidden",
                  marginTop: 3,
                }}
              >
                <div
                  style={{
                    width: `${Math.min(100, (d.value / maxVal) * 100)}%`,
                    height: "100%",
                    background: d.color || "var(--primary)",
                  }}
                />
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
