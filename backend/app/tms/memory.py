"""In-memory TMS used by tests and the offline evaluation harness.

It follows the response fields observed from the sandbox. It is not used in production.
"""

from __future__ import annotations

import re

from app.tms.errors import AmbiguousTmsError, TmsRejected


class MemoryTms:
    def __init__(self):
        self.ndrs: dict[str, dict] = {}
        self.shipments: dict[str, dict] = {}
        self.calls: list[dict] = []
        self.pincode_checks: list[str] = []
        self._idempotent: dict[str, dict] = {}
        self.unserviceable: set[str] = set()

    def seed_ndr(self, ndr: dict) -> None:
        self.ndrs[ndr["awb"]] = ndr
        self.shipments[ndr["awb"]] = {
            "awb": ndr["awb"],
            "brand": ndr.get("brand"),
            "status": "NDR",
            "payment_mode": ndr.get("payment_mode", "COD"),
            "cod_amount": ndr.get("cod_amount", 0),
            "address": {
                "line1": ndr.get("address", {}).get("line1", ""),
                "city": ndr.get("address", {}).get("city", ""),
                "pincode": ndr.get("address", {}).get("pincode", ""),
            },
            "next_attempt": None,
            "opted_out": False,
            "payment_link": None,
            "timeline": [{"event": "DELIVERY_FAILED", "detail": ndr.get("reason_code", "")}],
        }

    async def get_ndr_by_awb(self, awb: str) -> dict | None:
        row = self.ndrs.get(awb)
        return dict(row) if row else None

    async def iter_ndr(self, status: str = "open"):
        for row in self.ndrs.values():
            if status == "open":
                yield row

    async def list_ndr_page(self, *, status: str = "open", page: int = 1, per_page: int = 50, awb: str | None = None) -> dict:
        rows = [row async for row in self.iter_ndr(status or "open")]
        if awb:
            rows = [row for row in rows if row["awb"] == awb]
        return {"data": rows, "page": page, "per_page": per_page, "total": len(rows), "next_page": None}

    async def get_shipment(self, awb: str) -> dict:
        if awb not in self.shipments:
            raise TmsRejected(404, "NOT_FOUND", "Unknown shipment")
        return self.shipments[awb]

    async def check_pincode(self, pincode: str) -> dict:
        self.pincode_checks.append(pincode)
        if not re.fullmatch(r"\d{6}", pincode):
            return {"pincode": pincode, "valid": False, "serviceable": False}
        return {"pincode": pincode, "valid": True, "serviceable": pincode not in self.unserviceable}

    def _remember(self, key: str, body: dict) -> dict:
        if key in self._idempotent:
            self.calls.append({"key": key, "action": body.get("_action"), "replay": True, "awb": body.get("awb")})
            return self._idempotent[key]
        stored = {k: v for k, v in body.items() if k != "_action"}
        self._idempotent[key] = stored
        self.calls.append({"key": key, "action": body.get("_action"), "replay": False, "awb": body.get("awb")})
        return stored

    async def reattempt(self, awb: str, date: str, slot: str, note: str, idempotency_key: str) -> dict:
        shipment = self.shipments[awb]
        shipment["status"] = "REATTEMPT_SCHEDULED"
        shipment["next_attempt"] = {"date": date, "slot": slot}
        shipment["timeline"].append({"event": "REATTEMPT_SCHEDULED", "detail": note})
        return self._remember(
            idempotency_key,
            {
                "_action": "reattempt",
                "awb": awb,
                "status": "REATTEMPT_SCHEDULED",
                "next_attempt": {"date": date, "slot": slot},
                "payment_mode": shipment["payment_mode"],
                "payment_link": shipment.get("payment_link"),
                "opted_out": shipment["opted_out"],
            },
        )

    async def update_address(self, awb: str, line1: str, landmark: str, city: str, pincode: str, idempotency_key: str) -> dict:
        check = await self.check_pincode(pincode)
        if not check["valid"] or not check["serviceable"]:
            raise TmsRejected(422, "NOT_SERVICEABLE", "We do not deliver to this pincode")
        shipment = self.shipments[awb]
        shipment["address"] = {"line1": line1, "landmark": landmark, "city": city, "pincode": pincode}
        shipment["timeline"].append({"event": "ADDRESS_UPDATED", "detail": pincode})
        return self._remember(
            idempotency_key,
            {
                "_action": "address",
                "awb": awb,
                "status": shipment["status"],
                "address": dict(shipment["address"]),
                "payment_mode": shipment["payment_mode"],
                "payment_link": None,
                "opted_out": shipment["opted_out"],
            },
        )

    async def set_prepaid(self, awb: str, idempotency_key: str) -> dict:
        shipment = self.shipments[awb]
        link = f"https://pay.dellivery.example/{awb}"
        shipment["payment_mode"] = "PREPAID_PENDING"
        shipment["payment_link"] = link
        shipment["timeline"].append({"event": "PAYMENT_LINK_SENT", "detail": "link"})
        return self._remember(
            idempotency_key,
            {
                "_action": "prepaid",
                "awb": awb,
                "status": shipment["status"],
                "payment_mode": "PREPAID_PENDING",
                "payment_link": link,
                "opted_out": shipment["opted_out"],
            },
        )

    async def mark_rto(self, awb: str, reason: str, idempotency_key: str) -> dict:
        shipment = self.shipments[awb]
        shipment["status"] = "RTO_CONFIRMED"
        shipment["next_attempt"] = None
        shipment["timeline"].append({"event": "RTO_CONFIRMED", "detail": reason})
        return self._remember(
            idempotency_key,
            {
                "_action": "rto",
                "awb": awb,
                "status": "RTO_CONFIRMED",
                "payment_mode": shipment["payment_mode"],
                "payment_link": None,
                "opted_out": shipment["opted_out"],
            },
        )

    async def opt_out(self, awb: str, idempotency_key: str) -> dict:
        shipment = self.shipments[awb]
        shipment["opted_out"] = True
        shipment["timeline"].append({"event": "CUSTOMER_OPTED_OUT", "detail": ""})
        return self._remember(
            idempotency_key,
            {
                "_action": "opt_out",
                "awb": awb,
                "status": shipment["status"],
                "payment_mode": shipment["payment_mode"],
                "payment_link": None,
                "opted_out": True,
            },
        )


class LostResponseTms(MemoryTms):
    """Applies the write, then raises, as if the HTTP response was lost."""

    def __init__(self, action: str):
        super().__init__()
        self.action = action
        self._lost = False

    async def _lose_once(self, method, *args, **kwargs):
        result = await method(*args, **kwargs)
        if not self._lost:
            self._lost = True
            raise AmbiguousTmsError("timeout_after_apply")
        return result

    async def reattempt(self, *args, **kwargs):
        if self.action == "reattempt":
            return await self._lose_once(super().reattempt, *args, **kwargs)
        return await super().reattempt(*args, **kwargs)


class AbsentThenOkTms(MemoryTms):
    """First call does not apply and times out. The retry with the same key applies."""

    def __init__(self):
        super().__init__()
        self._failed = False

    async def reattempt(self, *args, **kwargs):
        if not self._failed:
            self._failed = True
            self.calls.append({"key": kwargs.get("idempotency_key") or args[-1], "action": "reattempt", "replay": False, "awb": args[0]})
            raise AmbiguousTmsError("timeout_before_apply")
        return await super().reattempt(*args, **kwargs)
