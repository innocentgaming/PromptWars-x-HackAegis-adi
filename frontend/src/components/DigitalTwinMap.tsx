import type {
  AmbulanceUnit,
  Facility,
  ForecastResult,
  TransferRecommendation,
} from "../types";

interface DigitalTwinMapProps {
  facilities: Facility[];
  ambulances: AmbulanceUnit[];
  forecasts: ForecastResult[];
  transfers: TransferRecommendation[];
  selectedFacilityId: string | null;
  onSelectFacility: (id: string) => void;
}

export function DigitalTwinMap({
  facilities,
  ambulances,
  forecasts,
  transfers,
  selectedFacilityId,
  onSelectFacility,
}: DigitalTwinMapProps) {
  const facilityMap = new Map(facilities.map((f) => [f.id, f]));

  const riskForFacility = (facId: string): "critical" | "warning" | "stable" => {
    const items = forecasts.filter((f) => f.facility_id === facId);
    if (items.some((i) => i.risk_level === "critical")) return "critical";
    if (items.some((i) => i.risk_level === "warning")) return "warning";
    return "stable";
  };

  return (
    <section className="card" aria-labelledby="digital-twin-heading">
      <div className="card-header">
        <div>
          <h2 id="digital-twin-heading">Healthcare Regional Digital Twin</h2>
          <p className="muted">
            Live hospital bed capacity, critical stock risk rings, ambulance routes, and MILP transfer corridors.
          </p>
        </div>
        <div className="legend" aria-label="Map status legend">
          <span className="dot stable" /> Stable
          <span className="dot warning" /> Warning
          <span className="dot critical" /> Critical
        </div>
      </div>

      <div className="twin-wrapper">
        <svg
          viewBox="0 0 100 100"
          className="twin-svg"
          role="img"
          aria-label="Regional hospital supply and ambulance coordination map"
        >
          <defs>
            <pattern id="grid" width="10" height="10" patternUnits="userSpaceOnUse">
              <path
                d="M 10 0 L 0 0 0 10"
                fill="none"
                stroke="rgba(148, 163, 184, 0.14)"
                strokeWidth="0.3"
              />
            </pattern>
          </defs>
          <rect width="100" height="100" fill="url(#grid)" rx="2" />

          {/* MILP Transfer Corridors */}
          {transfers.map((trf) => {
            const from = facilityMap.get(trf.from_facility_id);
            const to = facilityMap.get(trf.to_facility_id);
            if (!from || !to) return null;
            const stroke =
              trf.status === "approved"
                ? "#10b981"
                : trf.status === "rejected"
                  ? "#64748b"
                  : "#38bdf8";
            return (
              <g key={trf.id}>
                <line
                  x1={from.x}
                  y1={from.y}
                  x2={to.x}
                  y2={to.y}
                  stroke={stroke}
                  strokeWidth={trf.status === "approved" ? "0.9" : "0.65"}
                  strokeDasharray={trf.status === "recommended" ? "1.5 1.2" : undefined}
                  opacity={0.85}
                />
              </g>
            );
          })}

          {/* Ambulance En-Route Vectors */}
          {ambulances
            .filter((a) => a.status === "en_route" && a.target_facility_id)
            .map((amb) => {
              const target = facilityMap.get(amb.target_facility_id!);
              if (!target) return null;
              return (
                <g key={amb.id}>
                  <line
                    x1={amb.x}
                    y1={amb.y}
                    x2={target.x}
                    y2={target.y}
                    stroke="#f59e0b"
                    strokeWidth="0.7"
                    strokeDasharray="0.9 0.9"
                  />
                  <circle cx={amb.x} cy={amb.y} r="1.5" fill="#f59e0b" />
                  <text x={amb.x + 2} y={amb.y - 1.5} fontSize="2.3" fill="#fcd34d">
                    {amb.callsign} ({amb.eta_minutes}m)
                  </text>
                </g>
              );
            })}

          {/* Hospital Nodes */}
          {facilities.map((fac) => {
            const risk = riskForFacility(fac.id);
            const color =
              risk === "critical" ? "#ef4444" : risk === "warning" ? "#f59e0b" : "#10b981";
            const isSelected = selectedFacilityId === fac.id;
            return (
              <g
                key={fac.id}
                className="twin-node"
                tabIndex={0}
                role="button"
                aria-label={`${fac.name}: ${fac.icu_beds_available} ICU beds free, status ${risk}`}
                onClick={() => onSelectFacility(fac.id)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    onSelectFacility(fac.id);
                  }
                }}
              >
                <circle
                  cx={fac.x}
                  cy={fac.y}
                  r={isSelected ? "4.6" : "3.6"}
                  fill="#0f172a"
                  stroke={color}
                  strokeWidth={isSelected ? "1.3" : "0.9"}
                />
                <circle cx={fac.x} cy={fac.y} r="1.3" fill={color} />
                <text x={fac.x + 4.5} y={fac.y - 0.5} fontSize="2.7" fill="#f8fafc" fontWeight="600">
                  {fac.name.split(" ")[0]}
                </text>
                <text x={fac.x + 4.5} y={fac.y + 2.6} fontSize="2.1" fill="#94a3b8">
                  ICU {fac.icu_beds_available}/{fac.icu_beds_total} · ER {fac.er_beds_available}/{fac.er_beds_total}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
    </section>
  );
}
