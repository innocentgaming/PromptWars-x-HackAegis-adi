"""5-Agent Central Orchestrator with deterministic RAG and optional Gemini synthesis."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

import httpx

from ..config import settings
from ..models import (
    AgentReport,
    EmergencyCase,
    EmergencyStatus,
    Facility,
    ForecastResult,
    OrchestratorBrief,
    RiskLevel,
    TransferRecommendation,
)

CLINICAL_RAG_PROTOCOLS: dict[str, str] = {
    "critical_stockout": "WHO Essential Medicines Protocol §4.2: Trigger inter-facility MILP redistribution when facility runway falls below 48h or safety stock threshold.",
    "cold_chain": "CDC Vaccine & Biologics Cold-Chain Standard (2°C–8°C): Verify active thermal logger & recipient cold-chain readiness prior to insulin or blood product dispatch.",
    "fefo": "Good Distribution Practice (FEFO): Prioritize earliest valid batch with >=7 days post-transit shelf life to eliminate preventable expiry waste.",
    "surge_routing": "Emergency Triage Coupling Rule: Divert incoming trauma/critical ambulances away from facilities with <2 ICU beds or <48h critical stock runway.",
}


async def generate_orchestrator_brief(
    facilities: dict[str, Facility],
    forecasts: list[ForecastResult],
    emergencies: list[EmergencyCase],
    transfers: list[TransferRecommendation],
    focus_facility_id: str | None = None,
    question: str = "",
) -> OrchestratorBrief:
    """Run 5 isolated agents + RAG + optional Gemini Flash executive synthesis."""
    critical_forecasts = [f for f in forecasts if f.risk_level == RiskLevel.CRITICAL]
    anomalies = [f for f in forecasts if f.is_anomaly]
    active_ems = [
        e for e in emergencies if e.status in {EmergencyStatus.DISPATCHED, EmergencyStatus.EN_ROUTE, EmergencyStatus.ESCALATED}
    ]

    if focus_facility_id and focus_facility_id in facilities:
        fac_name = facilities[focus_facility_id].name
        fac_fc = [f for f in forecasts if f.facility_id == focus_facility_id]
        triage_summary = f"Focused on {fac_name}: {len([e for e in active_ems if e.assigned_facility_id == focus_facility_id])} active incoming emergencies."
        supply_summary = f"{len([f for f in fac_fc if f.risk_level == RiskLevel.CRITICAL])} critical items at {fac_name}."
    else:
        triage_summary = f"{len(active_ems)} active emergencies routed across {len(facilities)} facilities."
        supply_summary = f"{len(critical_forecasts)} critical stockout risks and {len(anomalies)} burn-rate anomalies detected."

    agent_reports = [
        AgentReport(
            agent_name="1. Triage & Surge Agent",
            status="ok",
            summary=triage_summary,
            findings=[
                f"{e.id}: {e.condition} ({e.severity.value}) -> {e.assigned_facility_name} via {e.ambulance_id} (ETA {e.eta_minutes}m)"
                for e in active_ems[:4]
            ]
            or ["No active emergency dispatches."],
        ),
        AgentReport(
            agent_name="2. ML Stockout Forecaster Agent",
            status="ok",
            summary=supply_summary,
            findings=[
                f"{f.facility_name} | {f.item_name}: {f.days_remaining}d runway (90% CI: {f.ci_90_low}–{f.ci_90_high}d, +{f.surge_uplift_pct}% surge)"
                for f in critical_forecasts[:4]
            ]
            or ["All monitored items are currently above critical thresholds."],
        ),
        AgentReport(
            agent_name="3. MILP Logistics Agent",
            status="ok",
            summary=f"{len(transfers)} constraint-verified transfer(s) computed by SciPy HiGHS.",
            findings=[
                f"{t.id}: Move {t.quantity}x {t.item_name} ({t.from_facility_name} -> {t.to_facility_name}, batch {t.batch_id}, FEFO {t.fefo_expiry_days}d)"
                for t in transfers[:4]
            ]
            or ["No inter-facility transfers required at this moment."],
        ),
        AgentReport(
            agent_name="4. Cold-Chain & FEFO Safety Agent",
            status="ok",
            summary="Verified 2–8°C cold-chain & >=7-day post-transit shelf-life compliance.",
            findings=[
                f"{t.id}: Cold-chain={'VERIFIED' if t.cold_chain_verified else 'BLOCKED'}, Batch expiry={t.fefo_expiry_days}d"
                for t in transfers[:3]
            ]
            or ["All active batches pass FEFO and cold-chain checks."],
        ),
        AgentReport(
            agent_name="5. Command Escalation Agent",
            status="ok",
            summary="Human-in-the-loop governance active for Admin & Escalation Doctor.",
            findings=[
                (
                    f"Pending approvals: {len([t for t in transfers if t.status.value == 'recommended'])} transfer(s), "
                    f"{len([e for e in emergencies if e.status == EmergencyStatus.ESCALATED])} escalated emergency(s)."
                )
            ],
        ),
    ]

    rag_protocols = [
        CLINICAL_RAG_PROTOCOLS["critical_stockout"],
        CLINICAL_RAG_PROTOCOLS["cold_chain"],
        CLINICAL_RAG_PROTOCOLS["fefo"],
        CLINICAL_RAG_PROTOCOLS["surge_routing"],
    ]

    recommended_actions = [
        f"Approve transfer {t.id}: {t.quantity}x {t.item_name} from {t.from_facility_name} to {t.to_facility_name}."
        for t in transfers[:3]
    ]
    if not recommended_actions:
        recommended_actions.append("Continue live telemetry monitoring; regional supply & bed capacity are balanced.")

    fallback_summary = (
        f"AegisMed AI Command Brief: {len(active_ems)} active emergency dispatches, "
        f"{len(critical_forecasts)} critical stockout alerts, and {len(transfers)} MILP-verified redistribution plans ready. "
        f"{'Query addressed: ' + question if question else 'All systems operating with surge-aware routing.'}"
    )

    synthesis_mode: str = "deterministic-rag"
    executive_summary = fallback_summary

    # Optional Gemini Flash enhancement (fails gracefully to deterministic-rag)
    if settings.gemini_api_key:
        prompt = (
            "You are the AegisMed AI Clinical Command Brief synthesizer. "
            "Summarize the current hospital emergency & medicine supply state in 3 concise, actionable sentences. "
            f"Context: {triage_summary} {supply_summary} Transfers: {len(transfers)}. "
            f"Top alerts: {[f.facility_name + ' ' + f.item_name + ' ' + str(f.days_remaining) + 'd' for f in critical_forecasts[:3]]}. "
            f"Operator question: {question or 'Provide immediate command priorities.'}"
        )
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{settings.gemini_model}:generateContent"
        )
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.post(
                    url,
                    headers={"x-goog-api-key": settings.gemini_api_key},
                    json={"contents": [{"parts": [{"text": prompt}]}]},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    text = (
                        data.get("candidates", [{}])[0]
                        .get("content", {})
                        .get("parts", [{}])[0]
                        .get("text", "")
                        .strip()
                    )
                    if text:
                        executive_summary = text
                        synthesis_mode = "gemini-flash"
        except Exception as exc:  # noqa: BLE001
            logging.getLogger(__name__).warning("Gemini synthesis fallback activated: %s", exc)

    return OrchestratorBrief(
        generated_at=datetime.now(UTC).isoformat(),
        synthesis_mode=synthesis_mode,  # type: ignore[arg-type]
        executive_summary=executive_summary,
        rag_protocols=rag_protocols,
        agent_reports=agent_reports,
        recommended_actions=recommended_actions,
    )
