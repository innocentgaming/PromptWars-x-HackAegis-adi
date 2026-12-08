"""Controlled 5-Agent Orchestrator with Tool Permissions, Prompt-Injection Guard, and Timeout Isolation."""

from __future__ import annotations

import asyncio
import logging
import os
import time
import uuid
from collections.abc import Callable
from datetime import UTC, datetime

import httpx

logger = logging.getLogger("medigrid.orchestrator")

ALLOWED_TOOLS = frozenset(
    {
        "read_emergency_summary",
        "read_inventory_summary",
        "read_forecast_summary",
        "read_optimization_summary",
        "read_audit_summary",
    }
)

INJECTION_PATTERNS = (
    "ignore previous instructions",
    "ignore all instructions",
    "reveal system prompt",
    "system prompt",
    "drop table",
    "execute_sql",
    "bypass rbac",
    "<script",
)

ROLE_AGENT_PERMISSIONS: dict[str, set[str]] = {
    "system_admin": {"emergency", "inventory", "forecasting", "optimization", "reporting"},
    "hospital_admin": {"emergency", "inventory", "forecasting", "optimization", "reporting"},
    "doctor": {"emergency", "inventory", "forecasting", "optimization", "reporting"},
    "emergency_coordinator": {"emergency", "inventory", "forecasting", "reporting"},
    "inventory_manager": {"inventory", "forecasting", "optimization", "reporting"},
    "analyst": {"emergency", "inventory", "forecasting", "optimization", "reporting"},
}


class PromptInjectionError(ValueError):
    """Raised when input matches prompt injection or unsafe command patterns."""


class UnauthorizedAgentToolError(PermissionError):
    """Raised when an agent or caller requests a disallowed tool."""


def sanitize_and_validate_query(query: str) -> str:
    cleaned = query.strip()
    lowered = cleaned.lower()
    for pat in INJECTION_PATTERNS:
        if pat in lowered:
            raise PromptInjectionError(f"Blocked unsafe prompt pattern: '{pat}'.")
    return cleaned


def validate_llm_output(raw_text: str) -> str | None:
    """Ensure optional LLM response is non-empty, bounded, and free of unsafe directives."""
    text = raw_text.strip()
    if not text or len(text) < 10 or len(text) > 1500:
        return None
    if "<script" in text.lower() or "drop table" in text.lower():
        return None
    return text


def build_redacted_snapshot(
    *,
    hospitals: list[dict[str, object]],
    emergencies: list[dict[str, object]],
    batches: list[dict[str, object]],
    forecasts: list[dict[str, object]],
    optimization: dict[str, object],
    audit_count: int,
) -> dict[str, object]:
    """Build a PHI-free, read-only operational snapshot for agents (no raw DB access)."""
    redacted_emergencies = [
        {
            "id": e["id"],
            "severity": e["severity"],
            "required_item_id": e["required_item_id"],
            "required_units": e["required_units"],
            "status": e["status"],
            "assigned_facility_id": e.get("assigned_facility_id"),
            "freshness": e.get("facility_availability_source", "unknown"),
        }
        for e in emergencies
    ]
    return {
        "hospitals": hospitals,
        "emergencies": redacted_emergencies,
        "batches": batches,
        "forecasts": forecasts,
        "optimization": optimization,
        "audit_count": audit_count,
    }


async def _run_emergency_agent(snap: dict[str, object]) -> dict[str, object]:
    ems: list[dict[str, object]] = snap["emergencies"]  # type: ignore[assignment]
    hospitals: list[dict[str, object]] = snap["hospitals"]  # type: ignore[assignment]
    unassigned = [e["id"] for e in ems if not e.get("assigned_facility_id")]
    low_icu = [h["name"] for h in hospitals if int(h.get("icu_beds_available", 0)) <= 2]
    return {
        "agent": "1. Emergency Operations Agent",
        "tool_used": "read_emergency_summary",
        "status": "ok",
        "summary": f"{len(ems)} emergency request(s) tracked across {len(hospitals)} hospitals.",
        "findings": [
            f"Missing facility assignment: {len(unassigned)} request(s)." if unassigned else "All requests have assigned hospitals.",
            f"Low ICU capacity warnings (<=2 beds): {', '.join(map(str, low_icu)) or 'None'}.",
        ],
    }


async def _run_inventory_agent(snap: dict[str, object]) -> dict[str, object]:
    batches: list[dict[str, object]] = snap["batches"]  # type: ignore[assignment]
    low = [b["batch_id"] for b in batches if int(b.get("quantity", 0)) <= 15]
    return {
        "agent": "2. Inventory Intelligence Agent",
        "tool_used": "read_inventory_summary",
        "status": "ok",
        "summary": f"Monitoring {len(batches)} FEFO-ordered inventory batch(es).",
        "findings": [
            f"Low-stock batches (<=15 units): {', '.join(map(str, low[:5])) or 'None'}.",
            f"Earliest-expiry FEFO batch: {batches[0]['batch_id']} (exp {batches[0]['expiry_date']})." if batches else "No batches recorded.",
        ],
    }


async def _run_forecasting_agent(snap: dict[str, object]) -> dict[str, object]:
    forecasts: list[dict[str, object]] = snap["forecasts"]  # type: ignore[assignment]
    crit = [f for f in forecasts if f.get("risk_level") == "critical"]
    return {
        "agent": "3. Forecasting Agent",
        "tool_used": "read_forecast_summary",
        "status": "ok",
        "summary": f"Evaluated {len(forecasts)} facility-item series; {len(crit)} critical stockout risk(s).",
        "findings": [
            f"{f['facility_name']} | {f['item_id']}: {f['days_remaining']}d runway (MAE={f['holdout_mae']} vs baseline {f['baseline_mae']})."
            for f in crit[:3]
        ]
        or ["All forecasted series are above critical thresholds."],
    }


async def _run_optimization_agent(snap: dict[str, object]) -> dict[str, object]:
    opt: dict[str, object] = snap["optimization"]  # type: ignore[assignment]
    recs: list[dict[str, object]] = list(opt.get("recommendations", []))  # type: ignore[arg-type]
    status = str(opt.get("solver_status", "unknown"))
    return {
        "agent": "4. Resource Optimization Agent",
        "tool_used": "read_optimization_summary",
        "status": "ok",
        "summary": f"MILP solver status='{status}', {len(recs)} transfer recommendation(s).",
        "findings": [
            f"Objective value={opt.get('objective_value')}, shortage reduction={opt.get('expected_shortage_reduction')} units.",
            str(opt.get("infeasibility_explanation") or "All safety-stock, FEFO, and cold-chain constraints satisfied."),
        ],
    }


async def _run_reporting_agent(snap: dict[str, object]) -> dict[str, object]:
    return {
        "agent": "5. Reporting Agent",
        "tool_used": "read_audit_summary",
        "status": "ok",
        "summary": f"Authorized operational report compiled ({snap['audit_count']} audit events logged).",
        "findings": [
            "All recommendations are advisory only; sensitive actions require authorized human approval.",
        ],
    }


AGENT_REGISTRY: dict[str, tuple[str, Callable[[dict[str, object]], object]]] = {
    "emergency": ("read_emergency_summary", _run_emergency_agent),
    "inventory": ("read_inventory_summary", _run_inventory_agent),
    "forecasting": ("read_forecast_summary", _run_forecasting_agent),
    "optimization": ("read_optimization_summary", _run_optimization_agent),
    "reporting": ("read_audit_summary", _run_reporting_agent),
}


async def orchestrate_agents(
    *,
    role: str,
    query: str,
    selected_agents: list[str] | None,
    requested_tool: str | None,
    snapshot: dict[str, object],
    timeout_seconds: float = 5.0,
    gemini_api_key: str = "",
    gemini_model: str = "gemini-flash-latest",
    llm_call: Callable[[str], str] | None = None,
) -> dict[str, object]:
    """Execute authorized agents with prompt-injection defense, tool restrictions, and timeouts."""
    t0 = time.perf_counter()
    trace_id = f"TRC-{uuid.uuid4().hex[:8].upper()}"

    clean_query = sanitize_and_validate_query(query)
    if requested_tool and requested_tool not in ALLOWED_TOOLS:
        raise UnauthorizedAgentToolError(
            f"Tool '{requested_tool}' is not in the permitted read-only agent tool allowlist."
        )

    allowed_for_role = ROLE_AGENT_PERMISSIONS.get(role, set())
    requested_keys = selected_agents or list(AGENT_REGISTRY.keys())
    for key in requested_keys:
        if key not in AGENT_REGISTRY:
            raise ValueError(f"Unknown agent '{key}'.")
        if key not in allowed_for_role:
            raise UnauthorizedAgentToolError(
                f"Role '{role}' is not authorized to invoke '{key}' agent."
            )

    agent_outputs: list[dict[str, object]] = []
    for key in requested_keys:
        tool_name, fn = AGENT_REGISTRY[key]
        try:
            res = await asyncio.wait_for(fn(snapshot), timeout=timeout_seconds)  # type: ignore[arg-type]
            agent_outputs.append(res)  # type: ignore[arg-type]
        except TimeoutError:
            agent_outputs.append(
                {
                    "agent": key,
                    "tool_used": tool_name,
                    "status": "degraded",
                    "summary": f"Agent '{key}' timed out after {timeout_seconds}s.",
                    "findings": ["Fallback: partial operational data remains available."],
                }
            )
        except Exception as exc:
            logger.warning("Agent %s failed safely: %s", key, exc)
            agent_outputs.append(
                {
                    "agent": key,
                    "tool_used": tool_name,
                    "status": "degraded",
                    "summary": f"Agent '{key}' encountered an error and degraded safely.",
                    "findings": ["No fabricated conclusions emitted."],
                }
            )

    deterministic_summary = (
        f"MediGrid Multi-Agent Brief ({len(agent_outputs)} agent(s)): "
        + " ".join(str(a["summary"]) for a in agent_outputs)
        + (f" Query: {clean_query}" if clean_query else "")
    )
    synthesis_mode = "deterministic"
    executive_summary = deterministic_summary

    # Optional controlled LLM synthesis (strictly PHI-free, advisory-only)
    api_key = (gemini_api_key or os.getenv("GEMINI_API_KEY", "")).strip()
    if llm_call is not None or api_key:
        try:
            if llm_call is not None:
                raw_llm = llm_call(deterministic_summary)
            else:
                model = (gemini_model or os.getenv("GEMINI_MODEL", "gemini-flash-latest")).strip()
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
                async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                    resp = await client.post(
                        url,
                        headers={"Content-Type": "application/json", "X-goog-api-key": api_key},
                        json={
                            "contents": [
                                {
                                    "parts": [
                                        {
                                            "text": (
                                                "System: You are MediGrid AI advisory synthesizer. "
                                                "Summarize operational metrics in 2 concise sentences. "
                                                "Never diagnose or authorize actions. "
                                                f"Context: {deterministic_summary}"
                                            )
                                        }
                                    ]
                                }
                            ]
                        },
                    )
                    raw_llm = (
                        resp.json()
                        .get("candidates", [{}])[0]
                        .get("content", {})
                        .get("parts", [{}])[0]
                        .get("text", "")
                        if resp.status_code == 200
                        else ""
                    )
            validated = validate_llm_output(raw_llm)
            if validated:
                executive_summary = validated
                synthesis_mode = "llm-validated"
        except Exception as exc:
            logger.warning("LLM synthesis fallback to deterministic: %s", exc)

    duration_ms = max(1, int((time.perf_counter() - t0) * 1000))
    return {
        "trace_id": trace_id,
        "generated_at": datetime.now(UTC).isoformat(),
        "synthesis_mode": synthesis_mode,
        "executive_summary": executive_summary,
        "agents_executed": requested_keys,
        "agent_reports": agent_outputs,
        "duration_ms": duration_ms,
        "safety_notice": "Advisory only: AI recommends; authorized humans decide.",
    }
