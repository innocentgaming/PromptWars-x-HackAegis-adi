import { FormEvent, useState } from "react";
import { StatusBadge } from "../../../../packages/ui/src/StatusBadge";

interface LoginViewProps {
  onLogin: (username: string, password: string) => Promise<void>;
  error: string;
  busy: boolean;
}

const DEMO_ACCOUNTS = [
  { username: "sysadmin", label: "System Admin" },
  { username: "hospadmin", label: "Hospital Admin" },
  { username: "doctor", label: "Doctor" },
  { username: "coordinator", label: "Emergency Coordinator" },
  { username: "inventory", label: "Inventory Manager" },
  { username: "analyst", label: "Analyst" },
];

export function LoginView({ onLogin, error, busy }: LoginViewProps) {
  const [username, setUsername] = useState("sysadmin");
  const [password, setPassword] = useState("medigrid-demo");
  const [validationErr, setValidationErr] = useState("");

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (username.trim().length < 2) {
      setValidationErr("Username must be at least 2 characters.");
      return;
    }
    if (password.length < 4) {
      setValidationErr("Password must be at least 4 characters.");
      return;
    }
    setValidationErr("");
    await onLogin(username.trim(), password);
  };

  return (
    <main style={{ maxWidth: 460, margin: "4rem auto", padding: "1rem" }}>
      <section className="card" aria-labelledby="login-title">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.75rem" }}>
          <h1 id="login-title" style={{ margin: 0, fontSize: "1.35rem" }}>
            MediGrid AI Sign In
          </h1>
          <StatusBadge label="SYNTHETIC DEMO" variant="info" />
        </div>
        <p className="muted" style={{ marginBottom: "1rem" }}>
          Intelligent Healthcare Operations. Connected Emergency Response.
        </p>

        {(validationErr || error) && (
          <div role="alert" className="banner banner-error">
            {validationErr || error}
          </div>
        )}

        <form onSubmit={submit}>
          <div className="field" style={{ marginBottom: "0.75rem" }}>
            <label htmlFor="login-username">Username</label>
            <input
              id="login-username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              autoComplete="username"
              required
            />
          </div>
          <div className="field" style={{ marginBottom: "1rem" }}>
            <label htmlFor="login-password">Password</label>
            <input
              id="login-password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
              required
            />
          </div>
          <button type="submit" className="btn" disabled={busy} style={{ width: "100%" }}>
            {busy ? "Signing in..." : "Sign In"}
          </button>
        </form>

        <div style={{ marginTop: "1rem", borderTop: "1px solid var(--border)", paddingTop: "0.75rem" }}>
          <p className="muted" style={{ marginBottom: "0.45rem" }}>
            Quick-fill demo role (password: <code>medigrid-demo</code>):
          </p>
          <div style={{ display: "flex", flexWrap: "wrap", gap: "0.35rem" }}>
            {DEMO_ACCOUNTS.map((acc) => (
              <button
                key={acc.username}
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => {
                  setUsername(acc.username);
                  setPassword("medigrid-demo");
                }}
              >
                {acc.label}
              </button>
            ))}
          </div>
        </div>
      </section>
    </main>
  );
}
