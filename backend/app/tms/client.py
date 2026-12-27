"""HTTP client for the documented Dellivery TMS sandbox.

Only the paths published at https://d2fx6o52qv8n2b.cloudfront.net/ are called.
Writes always send the same Idempotency-Key on every retry of one operation.
"""

from __future__ import annotations

import logging
import random
from collections.abc import Awaitable, Callable
from typing import Any

import httpx

from app.tms.errors import AmbiguousTmsError, RateLimitError, TmsRejected
from app.tms.limiter import RateLimiter

logger = logging.getLogger("dellivery.tms")

_LIMITERS: dict[str, RateLimiter] = {}


def shared_limiter(api_key: str, limit: int, window: float) -> RateLimiter:
    bucket = _LIMITERS.get(api_key)
    if bucket is None or bucket.limit != limit:
        bucket = RateLimiter(limit=limit, window_seconds=window)
        _LIMITERS[api_key] = bucket
    return bucket


class TmsClient:
    def __init__(
        self,
        api_key: str,
        base_url: str = "https://d2fx6o52qv8n2b.cloudfront.net",
        transport: httpx.AsyncBaseTransport | None = None,
        limiter: RateLimiter | None = None,
        sleeper: Callable[[float], Awaitable[None]] | None = None,
        max_retries: int = 3,
        limit: int = 30,
        window_seconds: float = 60.0,
        rng: random.Random | None = None,
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.max_retries = max_retries
        self.limiter = limiter or shared_limiter(api_key or "anonymous", limit, window_seconds)
        self.sleeper = sleeper or __import__("asyncio").sleep
        self.rng = rng or random.Random()
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=httpx.Timeout(15.0, connect=5.0),
            transport=transport,
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    def _backoff(self, attempt: int, retry_after: str | None) -> float:
        if retry_after:
            try:
                return max(float(retry_after), 0.0)
            except ValueError:
                pass
        # Exponential backoff with jitter. attempt is 0-based.
        return (0.4 * (2**attempt)) + self.rng.uniform(0, 0.25)

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict | None = None,
        json_body: dict | None = None,
        idempotency_key: str | None = None,
    ) -> Any:
        headers = {"Authorization": f"Bearer {self.api_key}", "Accept": "application/json"}
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        attempt = 0
        while True:
            await self.limiter.acquire()
            try:
                response = await self._client.request(method, path, params=params, json=json_body, headers=headers)
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                logger.warning("tms_transport_error method=%s path=%s", method, path)
                raise AmbiguousTmsError(type(exc).__name__) from exc
            if response.status_code == 429 or response.status_code >= 500:
                if attempt >= self.max_retries:
                    logger.warning("tms_gave_up method=%s path=%s status=%s", method, path, response.status_code)
                    if response.status_code == 429:
                        raise RateLimitError("rate limit persisted")
                    raise AmbiguousTmsError(f"http_{response.status_code}")
                delay = self._backoff(attempt, response.headers.get("Retry-After"))
                logger.warning("tms_retry method=%s path=%s status=%s", method, path, response.status_code)
                await self.sleeper(delay)
                attempt += 1
                continue
            if response.status_code >= 400:
                code, message = _error_parts(response)
                logger.warning("tms_rejected method=%s path=%s status=%s code=%s", method, path, response.status_code, code)
                raise TmsRejected(response.status_code, code, message)
            if not response.content:
                return {}
            return response.json()

    async def list_ndr_page(self, *, status: str = "open", page: int = 1, per_page: int = 50, awb: str | None = None) -> dict:
        params: dict[str, Any] = {"page": page, "per_page": min(per_page, 50)}
        if status:
            params["status"] = status
        if awb:
            params["awb"] = awb
        body = await self._request("GET", "/v1/ndr", params=params)
        if "data" not in body or "next_page" not in body:
            raise TmsRejected(502, "BAD_SHAPE", "NDR page was missing documented fields")
        return body

    async def iter_ndr(self, status: str = "open"):
        page = 1
        while True:
            body = await self.list_ndr_page(status=status, page=page, per_page=50)
            for item in body["data"]:
                yield item
            nxt = body.get("next_page")
            if not nxt:
                break
            page = int(nxt)

    async def get_ndr_by_awb(self, awb: str) -> dict | None:
        body = await self.list_ndr_page(status="", page=1, per_page=1, awb=awb)
        rows = body.get("data") or []
        return rows[0] if rows else None

    async def get_shipment(self, awb: str) -> dict:
        return await self._request("GET", f"/v1/shipments/{awb}")

    async def check_pincode(self, pincode: str) -> dict:
        try:
            return await self._request("GET", f"/v1/pincodes/{pincode}")
        except TmsRejected as exc:
            if exc.status_code == 404:
                return {"pincode": pincode, "valid": False, "serviceable": False}
            raise

    async def reattempt(self, awb: str, date: str, slot: str, note: str, idempotency_key: str) -> dict:
        return await self._request(
            "POST",
            f"/v1/shipments/{awb}/reattempt",
            json_body={"date": date, "slot": slot, "note": note},
            idempotency_key=idempotency_key,
        )

    async def update_address(self, awb: str, line1: str, landmark: str, city: str, pincode: str, idempotency_key: str) -> dict:
        return await self._request(
            "POST",
            f"/v1/shipments/{awb}/address",
            json_body={"line1": line1, "landmark": landmark, "city": city, "pincode": pincode},
            idempotency_key=idempotency_key,
        )

    async def set_prepaid(self, awb: str, idempotency_key: str) -> dict:
        return await self._request(
            "POST",
            f"/v1/shipments/{awb}/payment-mode",
            json_body={"mode": "prepaid"},
            idempotency_key=idempotency_key,
        )

    async def mark_rto(self, awb: str, reason: str, idempotency_key: str) -> dict:
        return await self._request(
            "POST",
            f"/v1/shipments/{awb}/rto",
            json_body={"reason": reason},
            idempotency_key=idempotency_key,
        )

    async def opt_out(self, awb: str, idempotency_key: str) -> dict:
        return await self._request(
            "POST",
            f"/v1/shipments/{awb}/opt-out",
            json_body={},
            idempotency_key=idempotency_key,
        )


def _error_parts(response: httpx.Response) -> tuple[str, str]:
    try:
        body = response.json()
    except Exception:
        return "HTTP_ERROR", "TMS rejected the request"
    error = body.get("error") if isinstance(body, dict) else None
    if isinstance(error, dict):
        return str(error.get("code") or "HTTP_ERROR"), str(error.get("message") or "TMS rejected the request")
    return "HTTP_ERROR", "TMS rejected the request"
