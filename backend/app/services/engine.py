"""Failure-reason conversation state machine.

The NLU layer only proposes an intent. This module validates it and is the only
place that asks the ledger to write to the TMS.
"""

from __future__ import annotations

import re
import uuid
from datetime import timedelta

from sqlalchemy.orm import Session

from app.agent.nlu import is_abusive, is_discount, is_opt_out
from app.agent.replies import say, slot_label
from app.clock import format_when, today_ist, utcnow
from app.models import Brand, Conversation, LlmUsage, Message, Shipment
from app.services.ledger import Ledger
from app.services.timeline import add_event

FINAL_OUTCOMES = {"reattempt", "address_update", "prepaid", "rto", "opt_out", "close_politely", "no_reply"}
ALLOWED_DEFAULT = {"reattempt", "address_update", "prepaid", "rto"}
OPENING = {
    "unreachable": "open_unreachable",
    "future": "open_future",
    "address": "open_address",
    "refused": "open_refused",
    "not_ordered": "open_not_ordered",
    "cod": "open_cod",
}


def workflow_for(reason_code: str, remark: str | None) -> str:
    if reason_code == "ADDRESS_ISSUE":
        return "address"
    if reason_code == "COD_NOT_READY":
        return "cod"
    if reason_code == "FUTURE_DELIVERY_REQUESTED":
        return "future"
    if reason_code == "CUSTOMER_REFUSED" and "not ordered" in (remark or "").lower():
        return "not_ordered"
    if reason_code == "CUSTOMER_REFUSED":
        return "refused"
    return "unreachable"


class RecoveryService:
    def __init__(self, tms, nlu, settings=None, today_fn=None):
        self.tms = tms
        self.nlu = nlu
        self.settings = settings
        self.today_fn = today_fn or today_ist
        self.ledger = Ledger(tms)

    async def start(self, db: Session, shipment: Shipment) -> tuple[Conversation, list[str]]:
        existing = db.query(Conversation).filter_by(shipment_id=shipment.id).one_or_none()
        if existing:
            return existing, self._opening_texts(db, existing)
        workflow = workflow_for(shipment.reason_code, shipment.courier_remark)
        language = (shipment.preferred_language or "en").lower()
        if language not in {"en", "hi", "ta"}:
            language = "en"
        conv = Conversation(
            id=str(uuid.uuid4()),
            shipment_id=shipment.id,
            state="awaiting_reply",
            language=language,
            owner="ai",
            workflow=workflow,
            outcome="open",
            draft_json={},
        )
        db.add(conv)
        if not shipment.outcome:
            shipment.outcome = "open"
        add_event(db, shipment.id, "ndr_received", detail=shipment.reason_code or "", conversation_id=conv.id)
        add_event(db, shipment.id, "conversation_created", detail=workflow, conversation_id=conv.id)
        text = say(language, OPENING[workflow], brand=shipment.brand_name or "the brand", awb=shipment.awb)
        self._agent(db, conv, shipment, text)
        db.commit()
        return conv, [text]

    async def handle(self, db: Session, conversation_id: str, text: str) -> list[str]:
        conv = db.get(Conversation, conversation_id)
        if conv is None:
            raise KeyError(conversation_id)
        shipment = db.get(Shipment, conv.shipment_id)
        body = (text or "").strip()
        if not body:
            return []
        self._customer(db, conv, shipment, body)
        if conv.outcome == "opt_out" or shipment.opted_out or conv.state == "closed":
            db.commit()
            return []
        if conv.owner == "human" or conv.state == "human":
            db.commit()
            return []
        if conv.state == "handed_to_ops":
            conv.state = "awaiting_reply"
            conv.closed_at = None

        brand = self._brand(db, shipment)
        draft = dict(conv.draft_json or {})
        understood = await self.nlu.understand(
            body,
            {
                "workflow": conv.workflow,
                "state": conv.state,
                "reason_code": shipment.reason_code,
                "language": conv.language,
                "brand_tone": brand.tone if brand else "",
                "pending_action": draft.get("pending"),
                "prior_intents": draft.get("intents") or [],
            },
        )
        self._record_usage(db, understood)
        if understood.language_confident:
            conv.language = understood.language
        intents = list(draft.get("intents") or [])
        intents.append(understood.intent)
        draft["intents"] = intents[-8:]
        # Backend-enforced safety overrides (cannot be bypassed by LLM output or prompt injection).
        effective_intent = understood.intent
        if is_opt_out(body):
            effective_intent = "opt_out"
        elif is_abusive(body):
            effective_intent = "abusive"
        elif is_discount(body):
            effective_intent = "discount"

        draft["last_intent"] = effective_intent
        raw_conf = getattr(understood, "confidence", None)
        # Preserve None when provider omitted confidence — never fabricate 0.85!
        draft["last_confidence"] = round(float(raw_conf), 2) if raw_conf is not None else None
        draft["last_provider"] = understood.provider
        draft["fallback_reason"] = getattr(understood, "fallback_reason", None)
        draft["needs_escalation"] = bool(getattr(understood, "needs_escalation", False))
        esc_reason = getattr(understood, "escalation_reason", None)
        if esc_reason:
            draft["escalation_reason"] = esc_reason
        if getattr(understood, "reason", None):
            draft["last_reason"] = understood.reason
        if getattr(understood, "preference", None):
            draft["last_preference"] = understood.preference
        conv.draft_json = draft
        conf_label = f"{draft['last_confidence']}" if draft["last_confidence"] is not None else "missing"
        add_event(
            db,
            shipment.id,
            "intent_detected",
            detail=f"{effective_intent} (conf={conf_label}, provider={understood.provider})",
            conversation_id=conv.id,
        )

        if effective_intent == "opt_out":
            return await self._do_opt_out(db, conv, shipment)
        if effective_intent == "abusive":
            draft["escalation_reason"] = "Abusive customer message"
            conv.draft_json = draft
            return self._finish(db, conv, shipment, "close_politely", "abusive", desk=self._desk())
        if effective_intent == "discount":
            return self._soft(db, conv, shipment, "no_promise", "awaiting_choice", "discount")

        # Enforce LLM escalation decisions IMMEDIATELY for ANY intent (including unclear).
        # For deterministic rules on a single unclear turn, allow one polite clarification first.
        is_primary_llm = not str(understood.provider or "").startswith("deterministic") and not str(understood.provider or "").endswith("-fallback")
        threshold = float(getattr(self.settings, "confidence_escalation_threshold", 0.55) or 0.55)
        llm_requests_escalation = draft["needs_escalation"] and (is_primary_llm or effective_intent != "unclear")
        if llm_requests_escalation:
            reason_note = draft.get("escalation_reason") or f"AI requested human escalation (intent={effective_intent}, conf={conf_label})"
            draft["escalation_reason"] = reason_note
            conv.owner = "human"
            conv.state = "handed_to_ops"
            conv.draft_json = draft
            add_event(
                db,
                shipment.id,
                "human_escalation",
                detail=reason_note,
                conversation_id=conv.id,
            )
            return self._reply(db, conv, shipment, "escalated_low_confidence", desk=self._desk())

        if effective_intent == "pin_correction":
            draft["pincode"] = understood.pincode
            conv.draft_json = draft
            return await self._review_address(db, conv, shipment, draft)
        if effective_intent == "address":
            return await self._apply_address(db, conv, shipment, understood)
        if effective_intent == "off_topic":
            return self._soft(db, conv, shipment, "redirect", conv.state, "redirect")
        if effective_intent == "prepaid":
            return self._propose(db, conv, shipment, draft, "prepaid", "confirm_prepaid")
        if effective_intent == "not_ordered":
            draft["rto_reason"] = "customer_not_ordered"
            return self._propose(db, conv, shipment, draft, "rto", "confirm_rto_not_ordered")
        if effective_intent == "cancel_order":
            draft["rto_reason"] = "customer_cancelled"
            return self._propose(db, conv, shipment, draft, "rto", "confirm_cancel")
        if effective_intent == "refuse":
            draft["rto_reason"] = "customer_refused"
            return self._propose(db, conv, shipment, draft, "rto", "confirm_rto_refused")
        if effective_intent == "contact_later":
            return self._soft(db, conv, shipment, "contact_later", "awaiting_reply", "contact_later")
        if effective_intent == "slot":
            return await self._apply_slot(db, conv, shipment, draft, understood)
        if effective_intent == "confirm_yes":
            return await self._confirm(db, conv, shipment, draft)
        if effective_intent == "confirm_no":
            draft.pop("pending", None)
            conv.draft_json = draft
            conv.state = "awaiting_reply"
            return self._reply(db, conv, shipment, "confirm_cancelled")
        if effective_intent == "available_yes":
            conv.state = "awaiting_slot"
            conv.draft_json = draft
            return self._reply(db, conv, shipment, "ask_slot")

        # Low-confidence or missing-confidence auto-escalation after repeated unclear turns.
        unclear_count = int(draft.get("unclear_count") or 0) + 1
        draft["unclear_count"] = unclear_count
        conf_val = draft["last_confidence"]
        if unclear_count >= 2 and (conf_val is None or conf_val < threshold):
            reason_note = (
                f"Low AI confidence ({conf_val}) after {unclear_count} unclear turns"
                if conf_val is not None
                else f"Missing AI confidence after {unclear_count} unclear turns"
            )
            draft["escalation_reason"] = reason_note
            conv.owner = "human"
            conv.state = "handed_to_ops"
            conv.draft_json = draft
            add_event(
                db,
                shipment.id,
                "human_escalation",
                detail=reason_note,
                conversation_id=conv.id,
            )
            return self._reply(db, conv, shipment, "escalated_low_confidence", desk=self._desk())

        key = {
            "address": "unclear_address",
            "cod": "unclear_cod",
            "refused": "unclear_refused",
            "not_ordered": "unclear_refused",
        }.get(conv.workflow, "unclear_slot")
        conv.draft_json = draft
        return self._reply(db, conv, shipment, key)

    async def remind(self, db: Session, conversation_id: str) -> list[str]:
        conv = db.get(Conversation, conversation_id)
        if conv is None:
            raise KeyError(conversation_id)
        shipment = db.get(Shipment, conv.shipment_id)
        if conv.owner == "human" or conv.outcome == "opt_out" or shipment.opted_out or conv.state == "closed":
            return []
        has_customer = db.query(Message).filter_by(conversation_id=conv.id, role="customer").first()
        if has_customer:
            return []
        brand = self._brand(db, shipment)
        limit = 1
        if brand is not None:
            limit = max(0, min(1, int(brand.reminder_limit)))
        if conv.reminder_count >= limit or limit == 0:
            return self._hand_to_ops(db, conv, shipment)
        text = say(conv.language, "reminder", brand=shipment.brand_name or "your order")
        conv.reminder_count += 1
        self._agent(db, conv, shipment, text)
        add_event(db, shipment.id, "reminder_sent", detail="1", conversation_id=conv.id)
        db.commit()
        return [text]

    def takeover(self, db: Session, conversation_id: str) -> Conversation:
        conv = db.get(Conversation, conversation_id)
        if conv is None:
            raise KeyError(conversation_id)
        draft = dict(conv.draft_json or {})
        draft["state_before_human"] = conv.state
        conv.draft_json = draft
        conv.owner = "human"
        conv.state = "human"
        add_event(db, conv.shipment_id, "human_takeover", conversation_id=conv.id)
        db.commit()
        return conv

    def release(self, db: Session, conversation_id: str) -> Conversation:
        conv = db.get(Conversation, conversation_id)
        if conv is None:
            raise KeyError(conversation_id)
        draft = dict(conv.draft_json or {})
        conv.owner = "ai"
        conv.state = draft.get("state_before_human") or "awaiting_reply"
        conv.human_ack_sent = False
        conv.draft_json = draft
        add_event(db, conv.shipment_id, "human_released", conversation_id=conv.id)
        db.commit()
        return conv

    def post_human(self, db: Session, conversation_id: str, text: str) -> Message:
        conv = db.get(Conversation, conversation_id)
        if conv is None:
            raise KeyError(conversation_id)
        if conv.owner != "human":
            self.takeover(db, conversation_id)
            conv = db.get(Conversation, conversation_id)
        message = Message(conversation_id=conv.id, role="human", text=text.strip(), language=conv.language)
        db.add(message)
        add_event(db, conv.shipment_id, "message_sent", detail="human", conversation_id=conv.id)
        db.commit()
        return message

    async def approve_pending(self, db: Session, conversation_id: str) -> list[str]:
        """Human-in-the-loop approval of the staged AI decision."""
        conv = db.get(Conversation, conversation_id)
        if conv is None:
            raise KeyError(conversation_id)
        shipment = db.get(Shipment, conv.shipment_id)
        draft = dict(conv.draft_json or {})
        pending = draft.get("pending")
        if not pending:
            return []
        add_event(db, shipment.id, "human_approved_decision", detail=f"approved={pending}", conversation_id=conv.id)
        return await self._confirm(db, conv, shipment, draft)

    def reject_pending(self, db: Session, conversation_id: str) -> list[str]:
        """Human-in-the-loop rejection of the staged AI decision."""
        conv = db.get(Conversation, conversation_id)
        if conv is None:
            raise KeyError(conversation_id)
        shipment = db.get(Shipment, conv.shipment_id)
        draft = dict(conv.draft_json or {})
        pending = draft.pop("pending", None)
        conv.draft_json = draft
        conv.state = "awaiting_reply"
        add_event(db, shipment.id, "human_rejected_decision", detail=f"rejected={pending or 'none'}", conversation_id=conv.id)
        db.commit()
        return self._reply(db, conv, shipment, "confirm_cancelled")

    async def _apply_slot(self, db, conv, shipment, draft, understood):
        if understood.day_offset is not None:
            draft["day_offset"] = understood.day_offset
        if understood.slot:
            draft["slot"] = understood.slot
        conv.draft_json = draft
        if draft.get("day_offset") is None:
            add_event(db, shipment.id, "slot_collected", detail="missing_day", conversation_id=conv.id)
            return self._reply(db, conv, shipment, "ask_day")
        if not draft.get("slot"):
            add_event(db, shipment.id, "slot_collected", detail="missing_slot", conversation_id=conv.id)
            return self._reply(db, conv, shipment, "ask_which_slot")
        problem = self._slot_problem(int(draft["day_offset"]))
        add_event(db, shipment.id, "slot_collected", detail=f"offset={draft['day_offset']};slot={draft['slot']}", conversation_id=conv.id)
        if problem:
            add_event(db, shipment.id, "validation_completed", detail=problem, conversation_id=conv.id)
            draft.pop("day_offset", None)
            conv.draft_json = draft
            return self._reply(db, conv, shipment, "sunday" if problem == "sunday" else "out_of_range")
        add_event(db, shipment.id, "validation_completed", detail="slot_ok", conversation_id=conv.id)
        draft["pending"] = "reattempt"
        return self._propose(db, conv, shipment, draft, "reattempt", "confirm_slot", when=self._when(int(draft["day_offset"])), slot=slot_label(conv.language, draft["slot"]))

    async def _apply_address(self, db, conv, shipment, understood):
        draft = dict(conv.draft_json or {})
        if understood.line1:
            draft["line1"] = understood.line1
        if understood.landmark:
            draft["landmark"] = understood.landmark
        if understood.pincode:
            draft["pincode"] = understood.pincode
        draft["city"] = shipment.address_city
        conv.draft_json = draft
        add_event(db, shipment.id, "address_collected", detail="fields_captured", conversation_id=conv.id)
        return await self._review_address(db, conv, shipment, draft)

    async def _review_address(self, db, conv, shipment, draft):
        if not draft.get("line1"):
            conv.draft_json = draft
            return self._reply(db, conv, shipment, "need_line")
        if not draft.get("landmark"):
            conv.draft_json = draft
            return self._reply(db, conv, shipment, "need_landmark")
        pin = str(draft.get("pincode") or "")
        if not re.fullmatch(r"\d{6}", pin):
            add_event(db, shipment.id, "validation_completed", detail="pin_format_invalid", conversation_id=conv.id)
            conv.draft_json = draft
            conv.state = "awaiting_address"
            return self._reply(db, conv, shipment, "bad_pin", pin=pin or "—")
        checked = await self.tms.check_pincode(pin)
        if not checked.get("valid", False):
            add_event(db, shipment.id, "validation_completed", detail="pin_format_invalid", conversation_id=conv.id)
            conv.state = "awaiting_address"
            return self._reply(db, conv, shipment, "bad_pin", pin=pin)
        if not checked.get("serviceable", False):
            add_event(db, shipment.id, "validation_completed", detail="not_serviceable", conversation_id=conv.id)
            conv.state = "awaiting_address"
            return self._reply(db, conv, shipment, "unserviceable", pin=pin)
        add_event(db, shipment.id, "validation_completed", detail="address_ok", conversation_id=conv.id)
        draft["pending"] = "address_update"
        draft["city"] = shipment.address_city
        return self._propose(
            db, conv, shipment, draft, "address_update", "confirm_address",
            line1=draft["line1"], city=shipment.address_city or "", pincode=pin, landmark=draft["landmark"],
        )

    async def _confirm(self, db, conv, shipment, draft):
        pending = draft.get("pending")
        if not pending:
            if conv.workflow in {"unreachable", "future", "cod"}:
                return self._reply(db, conv, shipment, "ask_slot")
            return self._reply(db, conv, shipment, "unclear_refused" if conv.workflow in {"refused", "not_ordered"} else "unclear_address")
        action = {"reattempt": "reattempt", "address_update": "address", "prepaid": "prepaid", "rto": "rto"}[pending]
        if not self._allowed(db, shipment, action if action != "address" else "address_update"):
            return self._reply(db, conv, shipment, "not_allowed")
        if action == "address" and not self._allowed(db, shipment, "address_update"):
            return self._reply(db, conv, shipment, "not_allowed")
        add_event(db, shipment.id, "customer_confirmed", detail=pending, conversation_id=conv.id)
        payload = self._payload(shipment, draft, pending)
        op = await self.ledger.run(db, shipment, conv.id, action, payload)
        db.refresh(shipment)
        if op.status == "succeeded":
            conv.outcome = shipment.outcome
            conv.state = "closed"
            conv.closed_at = utcnow()
            draft["pending"] = None
            conv.draft_json = draft
            add_event(db, shipment.id, "conversation_closed", detail=conv.outcome, conversation_id=conv.id)
            reply = self._success_reply(conv, shipment, draft, op)
            self._agent(db, conv, shipment, reply)
            db.commit()
            return [reply]
        key = "tms_uncertain" if op.status == "uncertain" else "tms_failed"
        conv.draft_json = draft
        return self._reply(db, conv, shipment, key)

    async def _do_opt_out(self, db, conv, shipment):
        op = await self.ledger.run(db, shipment, conv.id, "opt_out", {"awb": shipment.awb})
        db.refresh(shipment)
        if op.status != "succeeded":
            return self._reply(db, conv, shipment, "tms_uncertain" if op.status == "uncertain" else "tms_failed")
        conv.outcome = "opt_out"
        shipment.outcome = "opt_out"
        conv.state = "closed"
        conv.closed_at = utcnow()
        add_event(db, shipment.id, "conversation_closed", detail="opt_out", conversation_id=conv.id)
        reply = say(conv.language, "opt_out")
        self._agent(db, conv, shipment, reply)
        db.commit()
        return [reply]

    def _propose(self, db, conv, shipment, draft, pending, key, **kwargs):
        mapped = {"address_update": "address_update", "reattempt": "reattempt", "prepaid": "prepaid", "rto": "rto"}[pending]
        if not self._allowed(db, shipment, mapped):
            conv.draft_json = draft
            return self._reply(db, conv, shipment, "not_allowed")
        draft["pending"] = pending
        conv.draft_json = draft
        conv.state = "awaiting_confirmation"
        return self._reply(db, conv, shipment, key, **kwargs)

    def _payload(self, shipment, draft, pending) -> dict:
        if pending == "reattempt":
            day = self._when_date(int(draft["day_offset"]))
            return {
                "date": day.isoformat(),
                "slot": draft["slot"],
                "day_offset": int(draft["day_offset"]),
                "note": "customer confirmed via chat",
            }
        if pending == "address_update":
            return {
                "line1": draft["line1"],
                "landmark": draft["landmark"],
                "city": draft.get("city") or shipment.address_city,
                "pincode": draft["pincode"],
            }
        if pending == "prepaid":
            return {"mode": "prepaid"}
        return {"reason": draft.get("rto_reason") or "customer_refused"}

    def _success_reply(self, conv, shipment, draft, op) -> str:
        if shipment.outcome == "reattempt":
            return say(conv.language, "done_reattempt", when=self._when(int(draft["day_offset"])), slot=slot_label(conv.language, draft["slot"]))
        if shipment.outcome == "address_update":
            return say(conv.language, "done_address", line1=draft.get("line1") or shipment.address_line1, pincode=draft.get("pincode") or shipment.address_pincode)
        if shipment.outcome == "prepaid":
            link = (op.response_json or {}).get("payment_link") or shipment.payment_link
            if not link:
                return say(conv.language, "done_prepaid_no_link")
            return say(conv.language, "done_prepaid", link=link)
        return say(conv.language, "done_rto")

    def _slot_problem(self, offset: int) -> str | None:
        if offset < 0 or offset > 3:
            return "range"
        target = self.today_fn() + timedelta(days=offset)
        if target.weekday() == 6:
            return "sunday"
        return None

    def _when_date(self, offset: int):
        return self.today_fn() + timedelta(days=offset)

    def _when(self, offset: int) -> str:
        return format_when(self._when_date(offset))

    def _finish(self, db, conv, shipment, outcome, key, **kwargs):
        conv.outcome = outcome
        shipment.outcome = outcome
        conv.state = "closed"
        conv.closed_at = utcnow()
        add_event(db, shipment.id, "conversation_closed", detail=outcome, conversation_id=conv.id)
        return self._reply(db, conv, shipment, key, **kwargs)

    def _soft(self, db, conv, shipment, outcome, state, key):
        if conv.outcome not in FINAL_OUTCOMES:
            conv.outcome = outcome
            shipment.outcome = outcome
        conv.state = state
        return self._reply(db, conv, shipment, key)

    def _hand_to_ops(self, db, conv, shipment) -> list[str]:
        conv.state = "handed_to_ops"
        conv.outcome = "no_reply"
        shipment.outcome = "no_reply"
        conv.closed_at = utcnow()
        add_event(db, shipment.id, "conversation_closed", detail="no_reply", conversation_id=conv.id)
        db.commit()
        return []

    def _reply(self, db, conv, shipment, key, **kwargs) -> list[str]:
        draft = dict(conv.draft_json or {})
        use = key
        if draft.get("last_key") == key and f"{key}_alt" in {"unclear_slot_alt", "ask_slot_alt"}:
            alt = f"{key}_alt"
            if alt.startswith(key):
                use = alt
        draft["last_key"] = use
        conv.draft_json = draft
        text = say(conv.language, use, **kwargs)
        self._agent(db, conv, shipment, text)
        db.commit()
        return [text]

    def _agent(self, db, conv, shipment, text: str) -> None:
        db.add(Message(conversation_id=conv.id, role="agent", text=text, language=conv.language))
        shipment.updated_at = utcnow()
        conv.updated_at = utcnow()
        add_event(db, shipment.id, "message_sent", detail="agent", conversation_id=conv.id)

    def _customer(self, db, conv, shipment, text: str) -> None:
        db.add(Message(conversation_id=conv.id, role="customer", text=text, language=conv.language))
        shipment.updated_at = utcnow()
        conv.updated_at = utcnow()
        add_event(db, shipment.id, "customer_reply", detail="received", conversation_id=conv.id)

    def _brand(self, db, shipment) -> Brand | None:
        return db.query(Brand).filter_by(name=shipment.brand_name).one_or_none()

    def _allowed(self, db, shipment, action: str) -> bool:
        if action == "opt_out":
            return True
        brand = self._brand(db, shipment)
        allowed = set(brand.allowed_actions) if brand and brand.allowed_actions else ALLOWED_DEFAULT
        return action in allowed

    def _desk(self) -> str:
        if self.settings is not None:
            return self.settings.ops_desk_name
        return "Dellivery NDR desk"

    def _record_usage(self, db, understood) -> None:
        usd_inr = 84.0
        in_price = 0.10
        out_price = 0.40
        if self.settings is not None:
            usd_inr = self.settings.usd_to_inr
            in_price = self.settings.gemini_input_usd_per_million
            out_price = self.settings.gemini_output_usd_per_million
        cost = (understood.input_tokens / 1_000_000) * in_price * usd_inr
        cost += (understood.output_tokens / 1_000_000) * out_price * usd_inr
        db.add(
            LlmUsage(
                provider=understood.provider,
                model=understood.model,
                input_tokens=understood.input_tokens,
                output_tokens=understood.output_tokens,
                estimated_cost_inr=cost,
            )
        )

    def _opening_texts(self, db, conv: Conversation) -> list[str]:
        texts = []
        for message in db.query(Message).filter_by(conversation_id=conv.id).order_by(Message.id):
            if message.role == "customer":
                break
            if message.role == "agent":
                texts.append(message.text)
        return texts
