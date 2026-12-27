import httpx
import pytest

from app.pii import mask_phone, redact
from app.tms.client import TmsClient
from app.tms.errors import AmbiguousTmsError, TmsRejected
from app.tms.limiter import RateLimiter


@pytest.mark.asyncio
async def test_rate_limiter_waits_before_exceeding_window():
    now = {"t": 0.0}
    slept = []

    async def sleep(seconds):
        slept.append(seconds)
        now["t"] += seconds

    limiter = RateLimiter(2, 10, clock=lambda: now["t"], sleep=sleep)
    await limiter.acquire()
    await limiter.acquire()
    await limiter.acquire()
    assert slept
    assert slept[0] >= 9


@pytest.mark.asyncio
async def test_pagination_retries_and_idempotency_header():
    seen = {"pages": [], "keys": [], "writes": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/reattempt"):
            seen["writes"] += 1
            seen["keys"].append(request.headers.get("Idempotency-Key"))
            if seen["writes"] == 1:
                return httpx.Response(500, json={"error": {"code": "FLAKY", "message": "down"}})
            return httpx.Response(200, json={"awb": "A", "status": "REATTEMPT_SCHEDULED", "next_attempt": {"date": "2026-12-24", "slot": "morning"}})
        page = int(request.url.params.get("page", "1"))
        seen["pages"].append(page)
        if page == 1:
            return httpx.Response(200, json={"data": [{"awb": "A1"}], "page": 1, "per_page": 50, "total": 2, "next_page": 2})
        return httpx.Response(200, json={"data": [{"awb": "A2"}], "page": 2, "per_page": 50, "total": 2, "next_page": None})

    client = TmsClient("test-key", transport=httpx.MockTransport(handler), limiter=RateLimiter(100, 60), max_retries=2, rng=__import__("random").Random(1))
    rows = [row async for row in client.iter_ndr("open")]
    assert [row["awb"] for row in rows] == ["A1", "A2"]
    assert seen["pages"] == [1, 2]
    body = await client.reattempt("A", "2026-12-24", "morning", "note", "op-1")
    assert body["status"] == "REATTEMPT_SCHEDULED"
    assert seen["keys"] == ["op-1", "op-1"]
    await client.aclose()


@pytest.mark.asyncio
async def test_timeout_is_ambiguous_and_rejection_is_not_retried():
    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    client = TmsClient("k", transport=httpx.MockTransport(timeout_handler), limiter=RateLimiter(100, 60))
    with pytest.raises(AmbiguousTmsError):
        await client.get_shipment("AWB1")
    await client.aclose()

    calls = {"n": 0}

    def reject(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(422, json={"error": {"code": "BAD_SLOT", "message": "slot must be morning, afternoon or evening"}})

    client = TmsClient("k", transport=httpx.MockTransport(reject), limiter=RateLimiter(100, 60))
    with pytest.raises(TmsRejected) as caught:
        await client.reattempt("A", "2026-12-24", "night", "n", "op")
    assert caught.value.code == "BAD_SLOT"
    assert calls["n"] == 1
    await client.aclose()


def test_pii_redaction_masks_phone_numbers():
    assert redact("call 9876543210 now") == "call [phone] now"
    assert "9876" not in mask_phone("9876543210")
    assert mask_phone("9876543210").endswith("10")
