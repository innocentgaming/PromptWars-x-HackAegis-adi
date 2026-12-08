# Security Policy — MediGrid AI

- **Authentication & Passwords:** Salted PBKDF2-HMAC-SHA256 password hashing and HMAC-SHA256 signed tokens. Production requires `AUTH_SECRET` to be explicitly configured.
- **Authorization:** Server-side RBAC across 6 roles (`system_admin`, `hospital_admin`, `doctor`, `emergency_coordinator`, `inventory_manager`, `analyst`).
- **Clinical Scope Guard:** `GatewayHardeningMiddleware` rejects prohibited clinical/diagnostic terms (`diagnose`, `prescribe`, `prognosis`, `dosage recommendation`).
- **HTTP Hardening:** Explicit `CORS_ORIGINS` allowlist (no wildcard with credentials), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, and sliding-window rate limiting.
- **Data Privacy:** Public demos use 100% synthetic data only.

See [docs/SECURITY_RISK_REGISTER.md](docs/SECURITY_RISK_REGISTER.md).
