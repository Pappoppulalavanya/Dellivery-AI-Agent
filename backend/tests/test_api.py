"""API tests for both mandatory evaluation endpoints, health, dashboard, takeover, and PII masking."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.tms.memory import MemoryTms


def _make_ndr(awb: str) -> dict:
    return {
        "ndr_id": f"NDR{awb}",
        "awb": awb,
        "brand": "Wakefit",
        "reason_code": "CUSTOMER_NOT_REACHABLE",
        "courier_remark": "Phone switched off",
        "attempt_no": 1,
        "attempted_at": "2026-12-27T08:00:00Z",
        "payment_mode": "COD",
        "cod_amount": 799,
        "customer": {"name": "Test Buyer", "phone": "9876543210", "preferred_language": "en"},
        "address": {"line1": "10, MG Road", "city": "Bengaluru", "pincode": "560038"},
        "items": [],
        "status": "open",
    }


def _client(enable_eval: bool = True):
    tms = MemoryTms()
    cfg = Settings(
        database_url="sqlite:///:memory:",
        tms_api_key="test-key",
        enable_eval_api=enable_eval,
        llm_provider="deterministic",
    )
    app = create_app(settings=cfg)
    app.state.tms_factory = lambda _key: tms
    return TestClient(app), tms


def test_eval_endpoints_disabled_by_default():
    client, _ = _client(enable_eval=False)
    assert client.post("/api/eval/conversations", json={"awb": "DLV1", "tms_api_key": "k"}).status_code == 404
    assert client.post("/api/eval/conversations/abc/messages", json={"text": "hi"}).status_code == 404


def test_eval_endpoints_exact_contract_and_sync_writeback():
    client, tms = _client(enable_eval=True)
    tms.seed_ndr(_make_ndr("DLVEVALAPI1"))

    assert client.get("/health").status_code == 200
    assert client.get("/api/health").json()["status"] == "ok"

    start = client.post("/api/eval/conversations", json={"awb": "DLVEVALAPI1", "tms_api_key": "sandbox-key"})
    assert start.status_code == 200
    body = start.json()
    assert "conversation_id" in body
    assert isinstance(body["messages"], list) and "text" in body["messages"][0]
    cid = body["conversation_id"]

    t1 = client.post(f"/api/eval/conversations/{cid}/messages", json={"text": "Please deliver tomorrow morning"})
    assert t1.status_code == 200
    assert len(tms.calls) == 0

    t2 = client.post(f"/api/eval/conversations/{cid}/messages", json={"text": "Yes, correct"})
    assert t2.status_code == 200
    assert len(tms.calls) == 1
    assert tms.shipments["DLVEVALAPI1"]["status"] == "REATTEMPT_SCHEDULED"

    detail = client.get("/api/shipments/DLVEVALAPI1").json()
    ev_types = [e["event_type"] for e in detail["timeline"]]
    assert "tms_write_initiated" in ev_types
    assert "tms_write_confirmed" in ev_types
    assert detail["phone_masked"] == "98XXXXXX10"
    assert "customer_phone" not in detail

    dash = client.get("/api/dashboard").json()
    assert dash["total_ndr"] == 1
    assert dash["shipments_rescued"] == 1


def test_takeover_release_operations_and_brands_api():
    client, tms = _client(enable_eval=True)
    tms.seed_ndr(_make_ndr("DLVOPS1"))
    cid = client.post("/api/eval/conversations", json={"awb": "DLVOPS1", "tms_api_key": "k"}).json()["conversation_id"]

    assert client.post(f"/api/conversations/{cid}/takeover").json()["owner"] == "human"
    hr = client.post(f"/api/conversations/{cid}/messages?author=human", json={"text": "Hi from NDR desk"})
    assert hr.status_code == 200
    assert client.post(f"/api/conversations/{cid}/release").json()["owner"] == "ai"

    assert client.get("/api/operations").status_code == 200
    assert len(client.get("/api/brands").json()["brands"]) >= 1
