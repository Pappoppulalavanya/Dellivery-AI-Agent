"""Dashboard metrics from the database.

Explicitly separates *recovery actions booked* (reattempt scheduled, address
updated, prepaid link requested) from *verified completed deliveries* so ops
and finance never conflate a scheduled re-attempt with a delivered shipment.
"""

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Conversation, LlmUsage, Shipment

RECOVERY_ACTIONS = ("reattempt", "address_update", "prepaid")
RESOLVED = RECOVERY_ACTIONS + ("rto", "opt_out", "close_politely", "no_reply", "no_promise")


def summary(db: Session) -> dict:
    total = db.query(func.count(Shipment.id)).scalar() or 0
    contacted = db.query(func.count(Conversation.id)).scalar() or 0
    resolved = db.query(func.count(Shipment.id)).filter(Shipment.outcome.in_(RESOLVED)).scalar() or 0

    reattempt_booked = db.query(func.count(Shipment.id)).filter(Shipment.outcome == "reattempt").scalar() or 0
    address_updated = db.query(func.count(Shipment.id)).filter(Shipment.outcome == "address_update").scalar() or 0
    prepaid_requested = db.query(func.count(Shipment.id)).filter(Shipment.outcome == "prepaid").scalar() or 0
    recovery_actions_booked = reattempt_booked + address_updated + prepaid_requested

    verified_deliveries = (
        db.query(func.count(Shipment.id))
        .filter(func.upper(Shipment.tms_status) == "DELIVERED")
        .scalar()
        or 0
    )
    rto = db.query(func.count(Shipment.id)).filter(Shipment.outcome == "rto").scalar() or 0
    closed = db.query(Conversation).filter(Conversation.closed_at.isnot(None)).all()
    if closed:
        seconds = [(row.closed_at - row.created_at).total_seconds() for row in closed if row.closed_at and row.created_at]
        average = sum(seconds) / len(seconds) if seconds else None
    else:
        average = None
    usage = db.query(
        func.coalesce(func.sum(LlmUsage.estimated_cost_inr), 0.0),
        func.coalesce(func.sum(LlmUsage.input_tokens), 0),
        func.coalesce(func.sum(LlmUsage.output_tokens), 0),
    ).one()
    verified_resolved = verified_deliveries + rto
    verified_rto_rate_pct = round((rto / verified_resolved) * 100, 1) if verified_resolved else None
    return {
        "total_ndr": total,
        "customers_contacted": contacted,
        "conversations_resolved": resolved,
        "recovery_actions_booked": recovery_actions_booked,
        "recovery_breakdown": {
            "reattempt_scheduled": reattempt_booked,
            "address_updated": address_updated,
            "prepaid_link_requested": prepaid_requested,
        },
        "verified_deliveries": verified_deliveries,
        "verified_rto_rate_pct": verified_rto_rate_pct,
        # Kept for backward API compatibility — represents booked recovery actions, not final deliveries.
        "shipments_rescued": recovery_actions_booked,
        "rto_confirmed": rto,
        "rescue_percentage": round((recovery_actions_booked / total) * 100, 1) if total else None,
        "delivery_conversion_pct": round((verified_deliveries / total) * 100, 1) if total else None,
        "average_resolution_seconds": round(average, 1) if average is not None else None,
        "estimated_model_cost_inr": round(float(usage[0]), 4),
        "model_input_tokens": int(usage[1]),
        "model_output_tokens": int(usage[2]),
        "data_source": "database",
    }
