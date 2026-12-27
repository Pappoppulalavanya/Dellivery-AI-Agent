"""Append-only shipment timeline. Details stay free of phone numbers and street text."""

from sqlalchemy.orm import Session

from app.models import TimelineEvent
from app.pii import redact


def add_event(
    db: Session,
    shipment_id: int,
    event_type: str,
    detail: str = "",
    conversation_id: str | None = None,
    operation_id: str | None = None,
) -> TimelineEvent:
    event = TimelineEvent(
        shipment_id=shipment_id,
        conversation_id=conversation_id,
        event_type=event_type,
        detail=redact(detail)[:300],
        operation_id=operation_id,
    )
    db.add(event)
    return event
