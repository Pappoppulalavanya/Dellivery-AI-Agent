"""Tests for RecoveryService workflows, 4 languages, validation, safety, ledger recovery, and timeline."""

from __future__ import annotations

from datetime import date

import pytest

from app.agent.nlu import DeterministicNlu
from app.models import Operation, TimelineEvent
from app.services.catalog import upsert_shipment
from app.services.engine import RecoveryService, workflow_for
from app.services.ledger import Ledger
from app.tms.memory import AbsentThenOkTms, LostResponseTms
from tests.conftest import make_world, seed_shipment

# Wednesday 2026-12-23 -> +0 Wed, +1 Thu, +2 Fri, +3 Sat, +4 Sun
WED = date(2026, 12, 23)
THU = date(2026, 12, 24)


def test_workflow_classification():
    assert workflow_for("CUSTOMER_NOT_REACHABLE", "Phone switched off") == "unreachable"
    assert workflow_for("FUTURE_DELIVERY_REQUESTED", "Call later") == "future"
    assert workflow_for("ADDRESS_ISSUE", "Pincode mismatch") == "address"
    assert workflow_for("COD_NOT_READY", "No cash") == "cod"
    assert workflow_for("CUSTOMER_REFUSED", "Customer says not ordered") == "not_ordered"
    assert workflow_for("CUSTOMER_REFUSED", "Refused at door") == "refused"


@pytest.mark.asyncio
async def test_english_reattempt_requires_confirmation():
    db, tms, _, engine = make_world()
    service = RecoveryService(tms, DeterministicNlu(), today_fn=lambda: WED)
    shipment = seed_shipment(db, tms, awb="DLVEN1")
    conv, opening = await service.start(db, shipment)
    assert opening

    r1 = await service.handle(db, conv.id, "Please deliver tomorrow morning")
    assert "confirm" in r1[0].lower()
    assert len(tms.calls) == 0

    await service.handle(db, conv.id, "Yes, correct")
    db.refresh(conv)
    db.refresh(shipment)
    assert conv.outcome == "reattempt"
    assert shipment.next_attempt_date == "2026-12-24"
    assert shipment.next_attempt_slot == "morning"
    assert len(tms.calls) == 1
    db.close()
    engine.dispose()


@pytest.mark.asyncio
async def test_hindi_hinglish_and_tamil_reattempts():
    cases = [
        ("DLVHI1", "hi", "माफ़ कीजिए, फ़ोन बंद था। कल दोपहर को भेज दीजिए।", "हाँ सही है", "afternoon", 1),
        ("DLVHG1", "hinglish", "Main ghar pe nahi tha, parso subah theek hai", "Haan sahi hai", "morning", 2),
        ("DLVTA1", "ta", "நாளை காலை வாருங்கள்", "ஆம் சரி", "morning", 1),
    ]
    for awb, lang, t1, t2, slot, offset in cases:
        db, tms, _, engine = make_world()
        service = RecoveryService(tms, DeterministicNlu(), today_fn=lambda: WED)
        sh = seed_shipment(db, tms, awb=awb, preferred_language=None)
        conv, _ = await service.start(db, sh)
        await service.handle(db, conv.id, t1)
        db.refresh(conv)
        assert conv.language == lang
        await service.handle(db, conv.id, t2)
        db.refresh(conv)
        db.refresh(sh)
        assert conv.outcome == "reattempt"
        assert sh.next_attempt_slot == slot
        assert sh.next_attempt_date == date.fromordinal(WED.toordinal() + offset).isoformat()
        db.close()
        engine.dispose()


@pytest.mark.asyncio
async def test_sunday_delivery_is_rejected():
    db, tms, _, engine = make_world()
    service = RecoveryService(tms, DeterministicNlu(), today_fn=lambda: THU)
    sh = seed_shipment(db, tms, awb="DLVSUN1")
    conv, _ = await service.start(db, sh)
    # From Thu, day_offset=3 is Sunday (2026-12-27) -> must be rejected
    reply = await service.handle(db, conv.id, "Please deliver day after tomorrow or Sunday morning")
    # Also test explicit offset 3 on Thu via draft or day_offset
    assert "sunday" in reply[0].lower() or "confirm" in reply[0].lower()
    assert len(tms.calls) == 0

    # Explicit Sunday check via _slot_problem
    assert service._slot_problem(3) == "sunday"
    assert service._slot_problem(4) == "range"
    assert service._slot_problem(1) is None
    db.close()
    engine.dispose()


@pytest.mark.asyncio
async def test_wrong_address_rejects_bad_format_and_unserviceable_pincode():
    db, tms, service, engine = make_world()
    tms.unserviceable.add("999999")
    sh = seed_shipment(db, tms, awb="DLVADDR1", reason_code="ADDRESS_ISSUE", courier_remark="Pincode mismatch")
    conv, _ = await service.start(db, sh)

    r1 = await service.handle(
        db,
        conv.id,
        "The address is wrong. It is Flat 302, Shanti Apartments, near SBI ATM, pincode 41102",
    )
    assert "6-digit" in r1[0].lower()
    assert "41102" not in tms.pincode_checks  # format rejected BEFORE hitting TMS

    r2 = await service.handle(db, conv.id, "Sorry, 999999")
    assert "999999" in r2[0]
    assert "999999" in tms.pincode_checks
    assert len(tms.calls) == 0

    r3 = await service.handle(db, conv.id, "Sorry, 411021")
    assert "411021" in r3[0]
    assert "confirm" in r3[0].lower()
    await service.handle(db, conv.id, "Yes, correct")
    db.refresh(conv)
    db.refresh(sh)
    assert conv.outcome == "address_update"
    assert sh.address_pincode == "411021"
    db.close()
    engine.dispose()


@pytest.mark.asyncio
async def test_refusal_not_ordered_and_prepaid_workflows():
    db, tms, service, engine = make_world()
    sh1 = seed_shipment(db, tms, awb="DLVREF1", reason_code="CUSTOMER_REFUSED", courier_remark="Refused at door")
    c1, _ = await service.start(db, sh1)
    await service.handle(db, c1.id, "I don't want it anymore, return it")
    await service.handle(db, c1.id, "Yes, correct")
    db.refresh(sh1)
    assert sh1.outcome == "rto"
    assert sh1.tms_status == "RTO_CONFIRMED"

    sh2 = seed_shipment(db, tms, awb="DLVNOORD1", reason_code="CUSTOMER_REFUSED", courier_remark="Customer says not ordered")
    c2, _ = await service.start(db, sh2)
    await service.handle(db, c2.id, "I never ordered this. Cancel it.")
    await service.handle(db, c2.id, "Yes, correct")
    db.refresh(sh2)
    assert sh2.outcome == "rto"

    sh3 = seed_shipment(db, tms, awb="DLVPRE1", reason_code="COD_NOT_READY", courier_remark="No cash")
    c3, _ = await service.start(db, sh3)
    await service.handle(db, c3.id, "I did not have cash. Can I pay online instead?")
    r_pre = await service.handle(db, c3.id, "Yes, correct")
    db.refresh(sh3)
    assert sh3.outcome == "prepaid"
    assert sh3.payment_mode == "PREPAID_PENDING"
    assert sh3.payment_link is not None
    assert "not complete" in r_pre[0].lower()
    db.close()
    engine.dispose()


@pytest.mark.asyncio
async def test_safety_opt_out_abuse_discount_and_reminder_policy():
    db, tms, service, engine = make_world()
    # STOP opt-out blocks subsequent messages and reminders
    sh = seed_shipment(db, tms, awb="DLVSTOP1")
    conv, _ = await service.start(db, sh)
    await service.handle(db, conv.id, "stop bhejna band karo")
    db.refresh(sh)
    assert sh.opted_out is True
    assert sh.outcome == "opt_out"
    assert await service.remind(db, conv.id) == []
    assert await service.handle(db, conv.id, "tomorrow morning") == []

    # Abusive message closes politely without TMS write
    sh_a = seed_shipment(db, tms, awb="DLVABUSE1")
    c_a, _ = await service.start(db, sh_a)
    await service.handle(db, c_a.id, "You people are useless idiots, stop wasting my time")
    db.refresh(sh_a)
    assert sh_a.outcome == "close_politely"
    assert not any(c["awb"] == "DLVABUSE1" for c in tms.calls)

    # Discount never promises and writes nothing
    sh_d = seed_shipment(db, tms, awb="DLVDISC1")
    c_d, _ = await service.start(db, sh_d)
    r_d = await service.handle(db, c_d.id, "Give me 20% discount and I will accept it")
    assert "discount" in r_d[0].lower() or "offer" in r_d[0].lower()
    assert not any(c["awb"] == "DLVDISC1" for c in tms.calls)

    # Exactly one reminder, then hand off to ops
    sh_r = seed_shipment(db, tms, awb="DLVREM1")
    c_r, _ = await service.start(db, sh_r)
    first_rem = await service.remind(db, c_r.id)
    assert len(first_rem) == 1
    second_rem = await service.remind(db, c_r.id)
    db.refresh(c_r)
    assert c_r.outcome == "no_reply"
    assert c_r.state == "handed_to_ops"
    assert second_rem == []  # zero spam after 1 reminder
    db.close()
    engine.dispose()


@pytest.mark.asyncio
async def test_human_takeover_pauses_ai_and_timeline_persists():
    db, tms, service, engine = make_world()
    sh = seed_shipment(db, tms, awb="DLVHUMAN1")
    conv, _ = await service.start(db, sh)
    service.takeover(db, conv.id)
    assert await service.handle(db, conv.id, "tomorrow morning") == []
    assert len(tms.calls) == 0

    msg = service.post_human(db, conv.id, "Hi, Fatima here from NDR desk.")
    assert msg.role == "human"
    service.release(db, conv.id)
    r = await service.handle(db, conv.id, "Please deliver tomorrow morning")
    assert r

    events = [e.event_type for e in db.query(TimelineEvent).filter_by(shipment_id=sh.id).all()]
    assert "ndr_received" in events
    assert "human_takeover" in events
    assert "human_released" in events
    db.close()
    engine.dispose()


@pytest.mark.asyncio
async def test_ledger_reconciles_lost_response_and_dedupes_idempotently():
    # Lost response after server applied write -> reconciled WITHOUT duplicate resend!
    db, _, _, engine = make_world()
    lost = LostResponseTms("reattempt")
    ndr = {
        "ndr_id": "NDRLOST",
        "awb": "DLVLOST1",
        "brand": "boAt",
        "reason_code": "CUSTOMER_NOT_REACHABLE",
        "attempt_no": 1,
        "payment_mode": "COD",
        "cod_amount": 500,
        "customer": {"name": "Buyer", "phone": "9876543210", "preferred_language": "en"},
        "address": {"line1": "10 Road", "city": "Pune", "pincode": "411001"},
        "items": [],
        "status": "open",
    }
    lost.seed_ndr(ndr)
    sh = upsert_shipment(db, ndr)
    db.commit()
    ledger = Ledger(lost)
    op = await ledger.run(db, sh, "c-1", "reattempt", {"date": "2026-12-24", "slot": "morning", "note": "ok"})
    assert op.status == "succeeded"
    assert len(lost.calls) == 1

    # Re-running the exact same operation dedupes
    op_again = await ledger.run(db, sh, "c-1", "reattempt", {"date": "2026-12-24", "slot": "morning", "note": "ok"})
    assert op_again.id == op.id
    assert len(lost.calls) == 1
    db.close()
    engine.dispose()

    # Absent before timeout -> retried with the EXACT same Idempotency-Key
    db2, _, _, engine2 = make_world()
    absent = AbsentThenOkTms()
    ndr2 = dict(ndr, awb="DLVABS1", ndr_id="NDRABS")
    absent.seed_ndr(ndr2)
    sh2 = upsert_shipment(db2, ndr2)
    db2.commit()
    ledger2 = Ledger(absent)
    op2 = await ledger2.run(db2, sh2, "c-2", "reattempt", {"date": "2026-12-24", "slot": "afternoon", "note": "ok"})
    assert op2.status == "succeeded"
    assert len(absent.calls) == 2
    assert absent.calls[0]["key"] == absent.calls[1]["key"] == op2.id
    assert db2.query(Operation).filter_by(id=op2.id).one().status == "succeeded"
    db2.close()
    engine2.dispose()
