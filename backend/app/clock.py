"""Clock helpers. Delivery dates are interpreted in India Standard Time."""

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def today_ist(now: datetime | None = None) -> date:
    current = now or datetime.now(IST)
    if current.tzinfo is None:
        current = current.replace(tzinfo=IST)
    return current.astimezone(IST).date()


def slot_date(day_offset: int, today: date | None = None) -> date:
    return (today or today_ist()) + timedelta(days=day_offset)


def format_when(day: date) -> str:
    return day.strftime("%d %b %Y (%a)")
