export interface StatusBadgeProps {
  label: string;
  variant?: "good" | "warn" | "crit" | "info";
}

export function StatusBadge({ label, variant = "info" }: StatusBadgeProps) {
  const styles: Record<string, { bg: string; fg: string }> = {
    good: { bg: "#064e3b", fg: "#6ee7b7" },
    warn: { bg: "#78350f", fg: "#fcd34d" },
    crit: { bg: "#7f1d1d", fg: "#fca5a5" },
    info: { bg: "#0c4a6e", fg: "#7dd3fc" },
  };
  const palette = styles[variant] ?? styles.info;
  return (
    <span
      style={{
        display: "inline-block",
        padding: "0.15rem 0.55rem",
        borderRadius: "999px",
        fontSize: "0.75rem",
        fontWeight: 700,
        backgroundColor: palette.bg,
        color: palette.fg,
      }}
    >
      {label}
    </span>
  );
}
