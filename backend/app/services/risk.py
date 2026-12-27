"""Deterministic Smart RTO Risk Score (0-100) for prioritizing NDR desk intervention.

Distinguishes:
- Verified delivered shipments (0 risk)
- Booked recovery actions awaiting final courier delivery (residual pending risk)
- Open/unrecovered NDRs (full weighted risk including attempt count, age, value, and AI signals)
- Terminal RTO / opt-out cases (finalized high risk)
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.models import Conversation, Shipment

REASON_WEIGHTS = {
    "CUSTOMER_REFUSED": 42,
    "ADDRESS_ISSUE": 28,
    "COD_NOT_READY": 22,
    "CUSTOMER_NOT_REACHABLE": 18,
    "FUTURE_DELIVERY_REQUESTED": 10,
}


def compute_rto_risk(shipment: Shipment, conv: Conversation | None = None, now: datetime | None = None) -> dict[str, Any]:
    """Estimate return-to-origin risk using real shipment and conversation signals."""
    status_upper = (shipment.tms_status or "").upper()
    if status_upper == "DELIVERED":
        return {"score": 0, "level": "low", "factors": ["verified_delivered"]}
    if shipment.outcome == "rto" or status_upper == "RTO_CONFIRMED":
        return {"score": 100, "level": "high", "factors": ["rto_confirmed"]}
    if shipment.opted_out or shipment.outcome == "opt_out":
        return {"score": 90, "level": "high", "factors": ["customer_opted_out"]}

    # Booked recovery actions are NOT yet delivered — keep a realistic residual pending risk.
    if shipment.outcome in {"reattempt", "address_update", "prepaid"}:
        score = 18 if shipment.outcome == "reattempt" else 24
        factors = [f"pending_delivery_after_{shipment.outcome}"]
        if shipment.outcome == "prepaid" and (shipment.payment_mode or "").upper() == "PREPAID_PENDING":
            score += 14
            factors.append("awaiting_customer_payment")
        if (shipment.attempt_no or 1) >= 2:
            score += 12
            factors.append("prior_multiple_attempts")
        level = "medium" if score >= 40 else "low"
        return {"score": min(score, 60), "level": level, "factors": factors}

    score = 15
    factors: list[str] = []

    reason_pts = REASON_WEIGHTS.get((shipment.reason_code or "").upper(), 15)
    score += reason_pts
    if reason_pts >= 28:
        factors.append(f"reason:{shipment.reason_code.lower()}")

    remark = (shipment.courier_remark or "").lower()
    if "not ordered" in remark:
        score += 18
        factors.append("not_ordered_claim")
    elif "refused" in remark:
        score += 12
        factors.append("refused_at_door")
    elif "pincode" in remark:
        score += 10
        factors.append("pincode_mismatch")

    if (shipment.attempt_no or 1) >= 2:
        score += 16
        factors.append("multiple_failed_attempts")

    if (shipment.cod_amount or 0) >= 1500:
        score += 10
        factors.append("high_cod_value")
    elif (shipment.cod_amount or 0) >= 800:
        score += 5
        factors.append("mid_cod_value")

    # Age of unresolved NDR increases urgency
    if shipment.attempted_at is not None:
        current = now or datetime.now(timezone.utc)
        attempted = shipment.attempted_at
        if attempted.tzinfo is None:
            attempted = attempted.replace(tzinfo=timezone.utc)
        hours_open = (current - attempted).total_seconds() / 3600.0
        if hours_open >= 48:
            score += 14
            factors.append("stale_ndr_48h_plus")
        elif hours_open >= 24:
            score += 8
            factors.append("aging_ndr_24h_plus")

    if conv is not None:
        if conv.reminder_count >= 1 and conv.outcome == "open":
            score += 12
            factors.append("no_reply_after_reminder")
        draft = conv.draft_json or {}
        if draft.get("pending"):
            score += 6
            factors.append("awaiting_confirmation")
        conf = draft.get("last_confidence")
        if isinstance(conf, (int, float)) and conf < 0.55:
            score += 10
            factors.append("low_ai_confidence")
        if draft.get("needs_escalation"):
            score += 12
            factors.append("ai_flagged_escalation")
        if conv.state == "handed_to_ops" or conv.owner == "human":
            score += 8
            factors.append("needs_human_attention")

    score = max(0, min(100, score))
    level = "high" if score >= 65 else "medium" if score >= 40 else "low"
    return {"score": score, "level": level, "factors": factors or ["baseline_ndr"]}
