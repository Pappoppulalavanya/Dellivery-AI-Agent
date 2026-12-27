"""Idempotent TMS writes.

A write is stored before the HTTP call. The operation id is the Idempotency-Key.
A lost response is reconciled with GET /v1/shipments/{awb}. A new key is never
minted for a retry of the same payload.
"""

from __future__ import annotations

import hashlib
import json
import uuid

from sqlalchemy.orm import Session

from app.models import Operation, Shipment
from app.services.timeline import add_event
from app.tms.errors import AmbiguousTmsError, RateLimitError, TmsRejected


def payload_hash(action: str, payload: dict) -> str:
    body = {key: payload[key] for key in sorted(payload) if key != "note"}
    raw = json.dumps({"action": action, "payload": body}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()


class Ledger:
    def __init__(self, tms):
        self.tms = tms

    async def run(self, db: Session, shipment: Shipment, conversation_id: str | None, action: str, payload: dict) -> Operation:
        op = self._get_or_create(db, shipment, conversation_id, action, payload)
        if op.status == "succeeded":
            return op
        if op.status == "failed" and op.last_error != "rate_limited":
            return op
        if op.status == "uncertain":
            verdict = await self.reconcile(op, shipment)
            if verdict == "match":
                self._succeed(op, shipment)
                db.commit()
                return op
            if verdict != "absent" or op.attempts >= 2:
                db.commit()
                return op
        try:
            response = await self._dispatch(op, shipment)
        except TmsRejected as exc:
            op.status = "failed"
            op.last_error = exc.code[:80]
            op.attempts += 1
            add_event(db, shipment.id, "tms_write_failed", detail=op.last_error, conversation_id=op.conversation_id, operation_id=op.id)
            db.commit()
            return op
        except RateLimitError:
            op.status = "failed"
            op.last_error = "rate_limited"
            op.attempts += 1
            add_event(db, shipment.id, "tms_write_failed", detail="rate_limited", conversation_id=op.conversation_id, operation_id=op.id)
            db.commit()
            return op
        except AmbiguousTmsError:
            op.attempts += 1
            verdict = await self.reconcile(op, shipment)
            if verdict == "match":
                self._succeed(op, shipment)
                add_event(db, shipment.id, "tms_write_confirmed", detail=op.action, conversation_id=op.conversation_id, operation_id=op.id)
            elif verdict == "absent" and op.attempts < 2:
                try:
                    response = await self._dispatch(op, shipment)
                    op.attempts += 1
                    op.response_json = response
                    self._succeed(op, shipment)
                    add_event(db, shipment.id, "tms_write_confirmed", detail=op.action, conversation_id=op.conversation_id, operation_id=op.id)
                except AmbiguousTmsError:
                    op.attempts += 1
                    op.status = "uncertain"
                    op.last_error = "unreconciled"
                    add_event(db, shipment.id, "tms_write_uncertain", detail=op.action, conversation_id=op.conversation_id, operation_id=op.id)
                except TmsRejected as exc:
                    op.status = "failed"
                    op.last_error = exc.code[:80]
                    add_event(db, shipment.id, "tms_write_failed", detail=op.last_error, conversation_id=op.conversation_id, operation_id=op.id)
            else:
                op.status = "uncertain"
                op.last_error = "unreconciled"
                add_event(db, shipment.id, "tms_write_uncertain", detail=op.action, conversation_id=op.conversation_id, operation_id=op.id)
            db.commit()
            return op
        op.attempts += 1
        op.response_json = response
        self._succeed(op, shipment)
        add_event(db, shipment.id, "tms_write_confirmed", detail=op.action, conversation_id=op.conversation_id, operation_id=op.id)
        db.commit()
        return op

    def _get_or_create(self, db: Session, shipment: Shipment, conversation_id: str | None, action: str, payload: dict) -> Operation:
        digest = payload_hash(action, payload)
        existing = (
            db.query(Operation)
            .filter_by(shipment_id=shipment.id, action=action, payload_hash=digest)
            .order_by(Operation.created_at.desc())
            .first()
        )
        if existing:
            return existing
        inflight = (
            db.query(Operation)
            .filter(
                Operation.shipment_id == shipment.id,
                Operation.action == action,
                Operation.status.in_(("pending", "uncertain")),
            )
            .first()
        )
        if inflight:
            return inflight
        op = Operation(
            id=str(uuid.uuid4()),
            shipment_id=shipment.id,
            conversation_id=conversation_id,
            action=action,
            payload_json=payload,
            payload_hash=digest,
            status="pending",
            attempts=0,
        )
        db.add(op)
        add_event(
            db,
            shipment.id,
            "tms_write_initiated",
            detail=action,
            conversation_id=conversation_id,
            operation_id=op.id,
        )
        db.commit()
        return op

    async def _dispatch(self, op: Operation, shipment: Shipment) -> dict:
        payload = op.payload_json or {}
        awb = shipment.awb
        key = op.id
        if op.action == "reattempt":
            return await self.tms.reattempt(awb, payload["date"], payload["slot"], payload.get("note") or "customer confirmed", key)
        if op.action == "address":
            return await self.tms.update_address(awb, payload["line1"], payload["landmark"], payload["city"], payload["pincode"], key)
        if op.action == "prepaid":
            return await self.tms.set_prepaid(awb, key)
        if op.action == "rto":
            return await self.tms.mark_rto(awb, payload.get("reason") or "customer_refused", key)
        if op.action == "opt_out":
            return await self.tms.opt_out(awb, key)
        raise TmsRejected(400, "BAD_ACTION", "Unsupported write")

    async def reconcile(self, op: Operation, shipment: Shipment) -> str:
        try:
            remote = await self.tms.get_shipment(shipment.awb)
        except Exception:
            return "unknown"
        if self._matches(op, remote):
            op.response_json = remote
            return "match"
        return "absent"

    def _matches(self, op: Operation, remote: dict) -> bool:
        payload = op.payload_json or {}
        if op.action == "reattempt":
            nxt = remote.get("next_attempt") or {}
            return nxt.get("date") == payload.get("date") and nxt.get("slot") == payload.get("slot")
        if op.action == "address":
            address = remote.get("address") or {}
            return (
                address.get("line1") == payload.get("line1")
                and address.get("pincode") == payload.get("pincode")
                and address.get("landmark") == payload.get("landmark")
            )
        if op.action == "prepaid":
            return remote.get("payment_mode") == "PREPAID_PENDING"
        if op.action == "rto":
            return remote.get("status") == "RTO_CONFIRMED"
        if op.action == "opt_out":
            return bool(remote.get("opted_out"))
        return False

    def _succeed(self, op: Operation, shipment: Shipment) -> None:
        op.status = "succeeded"
        op.last_error = ""
        response = op.response_json or {}
        payload = op.payload_json or {}
        if op.action == "reattempt":
            nxt = response.get("next_attempt") or {}
            shipment.tms_status = response.get("status") or "REATTEMPT_SCHEDULED"
            shipment.next_attempt_date = nxt.get("date") or payload.get("date")
            shipment.next_attempt_slot = nxt.get("slot") or payload.get("slot")
            shipment.outcome = "reattempt"
        elif op.action == "address":
            address = response.get("address") or payload
            shipment.address_line1 = address.get("line1") or payload.get("line1") or shipment.address_line1
            shipment.address_landmark = address.get("landmark") or payload.get("landmark") or ""
            shipment.address_city = address.get("city") or payload.get("city") or shipment.address_city
            shipment.address_pincode = address.get("pincode") or payload.get("pincode") or shipment.address_pincode
            shipment.tms_status = response.get("status") or shipment.tms_status
            shipment.outcome = "address_update"
        elif op.action == "prepaid":
            shipment.payment_mode = response.get("payment_mode") or "PREPAID_PENDING"
            shipment.payment_link = response.get("payment_link")
            shipment.outcome = "prepaid"
        elif op.action == "rto":
            shipment.tms_status = response.get("status") or "RTO_CONFIRMED"
            shipment.next_attempt_date = None
            shipment.next_attempt_slot = None
            shipment.outcome = "rto"
        elif op.action == "opt_out":
            shipment.opted_out = True
            shipment.outcome = "opt_out"
