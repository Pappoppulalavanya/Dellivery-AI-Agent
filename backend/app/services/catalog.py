"""Brand defaults and shipment upserts from the documented NDR shape."""

from datetime import datetime

from sqlalchemy.orm import Session

from app.models import Brand, Shipment

BRAND_NAMES = [
    "Wakefit",
    "Plum",
    "boAt",
    "Sugar Cosmetics",
    "Mamaearth",
    "Bewakoof",
    "Lenskart Lite",
    "Bombay Shaving Co",
    "Snitch",
    "The Souled Store",
]

DEFAULT_TONE = "Warm, brief, and respectful. Never promise refunds, discounts, or compensation."
DEFAULT_ACTIONS = ["reattempt", "address_update", "prepaid", "rto"]
DEFAULT_LANGUAGES = ["en", "hi", "hinglish", "ta"]


def seed_brands(db: Session) -> None:
    for name in BRAND_NAMES:
        if db.query(Brand).filter_by(name=name).first():
            continue
        db.add(
            Brand(
                name=name,
                tone=DEFAULT_TONE,
                languages=list(DEFAULT_LANGUAGES),
                allowed_actions=list(DEFAULT_ACTIONS),
                reminder_limit=1,
                reminder_after_minutes=30,
            )
        )
    db.commit()


def _parse_time(value):
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def upsert_shipment(db: Session, ndr: dict) -> Shipment:
    """Copy an NDR into the local shipment row. Does not erase a resolved outcome."""
    row = db.query(Shipment).filter_by(awb=ndr["awb"]).one_or_none()
    if row is None:
        row = Shipment(awb=ndr["awb"], outcome="open")
        db.add(row)
    customer = ndr.get("customer") or {}
    address = ndr.get("address") or {}
    row.ndr_id = ndr.get("ndr_id") or row.ndr_id
    row.brand_name = ndr.get("brand") or row.brand_name
    row.reason_code = ndr.get("reason_code") or row.reason_code
    row.courier_remark = ndr.get("courier_remark") or ""
    row.attempt_no = int(ndr.get("attempt_no") or 1)
    row.attempted_at = _parse_time(ndr.get("attempted_at"))
    row.cod_amount = int(ndr.get("cod_amount") or 0)
    row.customer_name = customer.get("name") or ""
    row.customer_phone = customer.get("phone") or ""
    row.preferred_language = customer.get("preferred_language")
    if row.outcome != "prepaid":
        row.payment_mode = ndr.get("payment_mode") or row.payment_mode or "COD"
    if row.outcome != "address_update":
        row.address_line1 = address.get("line1") or row.address_line1 or ""
        row.address_city = address.get("city") or row.address_city or ""
        row.address_pincode = address.get("pincode") or row.address_pincode or ""
        row.address_landmark = address.get("landmark") or row.address_landmark or ""
    row.items_json = ndr.get("items") or []
    if ndr.get("status"):
        row.tms_status = ndr["status"]
    elif not row.tms_status:
        row.tms_status = "NDR"
    if not row.outcome:
        row.outcome = "open"
    db.flush()
    return row
