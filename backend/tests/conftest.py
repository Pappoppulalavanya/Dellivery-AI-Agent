from datetime import datetime, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.agent.nlu import DeterministicNlu
from app.database import Base
from app.services.catalog import seed_brands, upsert_shipment
from app.services.engine import RecoveryService
from app.tms.memory import MemoryTms


def make_world():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    db = Session()
    seed_brands(db)
    tms = MemoryTms()
    service = RecoveryService(tms, DeterministicNlu())
    return db, tms, service, engine


def seed_shipment(db, tms, **overrides):
    ndr = {
        "ndr_id": "NDR1",
        "awb": "DLVTEST1",
        "brand": "boAt",
        "reason_code": "CUSTOMER_NOT_REACHABLE",
        "courier_remark": "Phone switched off, no answer at door",
        "attempt_no": 1,
        "attempted_at": datetime.now(timezone.utc).isoformat(),
        "payment_mode": "COD",
        "cod_amount": 499,
        "customer": {"name": "A Customer", "phone": "9876543210", "preferred_language": "en"},
        "address": {"line1": "12 Test Road", "city": "Pune", "pincode": "411001"},
        "items": [{"sku": "SKU1", "name": "Earbuds", "qty": 1}],
        "status": "open",
    }
    ndr.update(overrides)
    if "customer" not in overrides and overrides.get("preferred_language"):
        ndr["customer"]["preferred_language"] = overrides["preferred_language"]
    tms.seed_ndr(ndr)
    shipment = upsert_shipment(db, ndr)
    db.commit()
    return shipment
