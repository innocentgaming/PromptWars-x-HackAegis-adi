# Phase 6 — Agent Security & LLM Governance Report

- **No Unrestricted Database Access:** Agents never receive a SQLAlchemy `Session`; they receive only a pre-filtered, read-only `dict` via `build_redacted_snapshot`.
- **PHI Redaction:** `patient_alias` and personal identifiers are stripped before agent execution or optional LLM synthesis.
- **Tool Allowlist:** `ALLOWED_TOOLS` permits only 5 read-only summary tools; disallowed tool requests (e.g., `execute_sql`) return `403 Forbidden`.
- **Role-Aware Access:** `ROLE_AGENT_PERMISSIONS` enforces server-side agent permissions per PRD role (e.g., `inventory_manager` cannot invoke `emergency` agent).
- **Prompt Injection Defense:** `sanitize_and_validate_query` blocks injection patterns (`ignore previous instructions`, `reveal system prompt`, `drop table`, `execute_sql`, `<script`) with `400 Bad Request`.
- **LLM Output Validation & Fallback:** Optional Gemini Flash integration reads `GEMINI_API_KEY` from environment only, applies strict advisory-only system prompts, validates output via `validate_llm_output`, and falls back deterministically on malformed/empty output or errors.
