"""Integration tests for Phase 1-6 upgrades: intents, PII masking, fallback, HITL, risk, auth, simulator, audit & eval lab."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.agent.gemini import FallbackNlu
from app.agent.nlu import DeterministicNlu
from app.config import Settings
from app.main import create_app
from app.pii import mask_address, redact_for_llm
from app.services.catalog import seed_brands, upsert_shipment
from app.services.engine import RecoveryService
from app.services.risk import compute_rto_risk
from app.tms.memory import MemoryTms


def _make_ndr(awb: str, reason: str = "CUSTOMER_NOT_REACHABLE", remark: str = "", cod: int = 999, attempt: int = 1) -> dict:
    return {
        "ndr_id": f"NDR{awb}",
        "awb": awb,
        "brand": "Wakefit",
        "reason_code": reason,
        "courier_remark": remark,
        "attempt_no": attempt,
        "attempted_at": "2026-12-27T08:00:00Z",
        "payment_mode": "COD",
        "cod_amount": cod,
        "customer": {"name": "Asha Rao", "phone": "9876543210", "preferred_language": None},
        "address": {"line1": "Flat 402, MG Road", "city": "Bengaluru", "pincode": "560038"},
        "items": [],
        "status": "open",
    }


def _client(settings: Settings | None = None, tms: MemoryTms | None = None):
    cfg = settings or Settings(
        database_url="sqlite:///:memory:",
        tms_api_key="test-key",
        llm_provider="deterministic",
        enable_eval_api=True,
    )
    app = create_app(settings=cfg)
    mem = tms or MemoryTms()
    mem.unserviceable.add("999999")
    app.state.tms_factory = lambda _key: mem
    return TestClient(app), mem, app


def test_pii_redaction_masks_phone_email_id_address_and_pincode():
    sample = "Call 9876543210, mail a@b.com, id 1234 5678 9012, Flat 302, Shanti Apartments, Sector 21, 560038"
    cleaned = redact_for_llm(sample)
    assert "9876543210" not in cleaned
    assert "a@b.com" not in cleaned
    assert "1234 5678 9012" not in cleaned
    assert "Flat 302" not in cleaned
    assert "560038" not in cleaned
    assert "[phone]" in cleaned
    assert "[email]" in cleaned
    assert "[address]" in cleaned
    assert mask_address("Flat 302, MG Road", "Bengaluru", "560038") == "[masked address], Bengaluru, 56XXXX"


@pytest.mark.asyncio
async def test_gemini_failure_falls_back_cleanly_with_reason():
    class BoomLlm:
        name = "gemini"
        model = "gemini-3.8-flash"

        async def understand(self, text, context=None):
            raise RuntimeError("503 high demand")

    fallback = FallbackNlu(BoomLlm(), DeterministicNlu())
    res = await fallback.understand("Please deliver tomorrow morning")
    assert res.provider == "gemini-fallback"
    assert res.fallback_reason == "RuntimeError"
    assert res.intent == "slot"
    assert res.slot == "morning"
    assert res.confidence >= 0.8


@pytest.mark.asyncio
async def test_cancel_order_and_contact_later_intents():
    nlu = DeterministicNlu()
    u_cancel = await nlu.understand("Please cancel my order")
    assert u_cancel.intent == "cancel_order"
    assert u_cancel.confidence >= 0.85

    u_later = await nlu.understand("I am busy right now, please contact later")
    assert u_later.intent == "contact_later"
    assert u_later.reason == "busy_or_at_work"

    u_pref = await nlu.understand("Deliver tomorrow morning, call before delivery please")
    assert u_pref.intent == "slot"
    assert u_pref.preference == "call_before_delivery"


@pytest.mark.asyncio
async def test_low_confidence_auto_escalates_and_hitl_decision_works():
    client, mem, app = _client()
    ndr = _make_ndr("DLVHITL1")
    mem.seed_ndr(ndr)
    with app.state.session_factory() as db:
        seed_brands(db)
        sh = upsert_shipment(db, ndr)
        db.commit()

    start = client.post("/api/shipments/DLVHITL1/conversations").json()
    cid = start["conversation_id"]

    # Stage a slot proposal then approve via HITL endpoint
    client.post(f"/api/conversations/{cid}/messages", json={"text": "Please deliver tomorrow morning"})
    conv = client.get(f"/api/conversations/{cid}").json()
    assert conv["pending_action"] == "reattempt"
    assert conv["last_confidence"] >= 0.85

    approved = client.post(f"/api/conversations/{cid}/decision", json={"decision": "approve"})
    assert approved.status_code == 200
    assert mem.shipments["DLVHITL1"]["status"] == "REATTEMPT_SCHEDULED"

    # Second shipment: test repeated unclear -> low-confidence human escalation
    ndr2 = _make_ndr("DLVESC1")
    mem.seed_ndr(ndr2)
    with app.state.session_factory() as db:
        upsert_shipment(db, ndr2)
        db.commit()
    c2 = client.post("/api/shipments/DLVESC1/conversations").json()["conversation_id"]
    client.post(f"/api/conversations/{c2}/messages", json={"text": "hmm maybe"})
    client.post(f"/api/conversations/{c2}/messages", json={"text": "blarg xyz"})
    state2 = client.get(f"/api/conversations/{c2}").json()
    assert state2["owner"] == "human"
    assert state2["state"] == "handed_to_ops"


def test_rto_risk_score_prioritizes_high_risk_shipments():
    client, mem, app = _client()
    with app.state.session_factory() as db:
        low_sh = upsert_shipment(db, _make_ndr("DLVLOW", reason="FUTURE_DELIVERY_REQUESTED", cod=300, attempt=1))
        high_sh = upsert_shipment(db, _make_ndr("DLVHIGH", reason="CUSTOMER_REFUSED", remark="Customer says not ordered", cod=2200, attempt=2))
        r_low = compute_rto_risk(low_sh)
        r_high = compute_rto_risk(high_sh)
        assert r_high["score"] > r_low["score"]
        assert r_high["level"] == "high"
        assert r_low["level"] == "low"


def test_simulator_audit_and_operator_auth():
    cfg = Settings(
        database_url="sqlite:///:memory:",
        tms_api_key="test-key",
        llm_provider="deterministic",
        operator_api_key="secret-ops-key",
    )
    client, mem, app = _client(settings=cfg)
    ndr = _make_ndr("DLVAUTH1")
    mem.seed_ndr(ndr)
    with app.state.session_factory() as db:
        seed_brands(db)
        upsert_shipment(db, ndr)
        db.commit()

    # Simulator works without mutating TMS and masks PII
    sim = client.post(
        "/api/simulator/analyze",
        json={"text": "Call 9876543210, give me 20% discount or Flat 12, MG Road 560001"},
    )
    assert sim.status_code == 200
    body = sim.json()
    assert body["intent"] == "discount"
    assert "DISCOUNT_PROMISE_BLOCKED" in body["safety_flags"]
    assert "PII_MASKED_FOR_LLM" in body["safety_flags"]
    assert "9876543210" not in body["redacted_prompt_preview"]
    assert len(mem.calls) == 0

    # Operator auth enforced on takeover when OPERATOR_API_KEY is set
    cid = client.post("/api/shipments/DLVAUTH1/conversations").json()["conversation_id"]
    unauth = client.post(f"/api/conversations/{cid}/takeover")
    assert unauth.status_code == 401
    ok = client.post(f"/api/conversations/{cid}/takeover", headers={"X-Operator-Key": "secret-ops-key"})
    assert ok.status_code == 200

    # Audit log returns redacted events
    audit = client.get("/api/audit")
    assert audit.status_code == 200
    assert any(e["event_type"] == "human_takeover" for e in audit.json()["items"])


def test_eval_lab_endpoint_measures_100_plus_conversations():
    client, _, _ = _client()
    r = client.post("/api/eval/run", json={"limit": 120})
    assert r.status_code == 200
    rep = r.json()
    assert rep["samples"] == 120
    assert rep["outcome_accuracy"] >= 0.95
    assert rep["opt_out_recall"] == 1.0
    assert rep["false_action_rate"] == 0.0
