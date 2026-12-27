"""HTTP API for the desk, the simulated customer channel, and the evaluation harness."""

from __future__ import annotations

import hmac
from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agent.gemini import FallbackNlu, GeminiNlu
from app.agent.nlu import DeterministicNlu, is_abusive, is_discount, is_opt_out
from app.models import Brand, Conversation, Message, Operation, Shipment, TimelineEvent
from app.pii import mask_phone, redact_for_llm
from app.services.catalog import upsert_shipment
from app.services.engine import RecoveryService
from app.services.metrics import summary
from app.services.risk import compute_rto_risk
from app.tms.errors import TmsError

router = APIRouter(prefix="/api")
GLOBAL_REMINDER_CAP = 1


class MessageIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class BrandUpdate(BaseModel):
    tone: str | None = None
    languages: list[str] | None = None
    allowed_actions: list[str] | None = None
    reminder_limit: int | None = None
    reminder_after_minutes: int | None = None


class EvalStart(BaseModel):
    awb: str
    tms_api_key: str


class EvalText(BaseModel):
    text: str


class EvalMessage(BaseModel):
    text: str


class EvalStartResponse(BaseModel):
    conversation_id: str
    messages: list[EvalMessage]


class EvalReplyResponse(BaseModel):
    messages: list[EvalMessage]


def db_session(request: Request) -> Session:
    return request.app.state.session_factory()


def build_nlu(settings):
    rules = DeterministicNlu()
    use_gemini = settings.llm_provider == "gemini" or (settings.llm_provider == "auto" and bool(settings.gemini_api_key))
    if settings.llm_provider == "deterministic" or not use_gemini:
        return rules
    return FallbackNlu(GeminiNlu(settings.gemini_api_key, settings.gemini_model), rules)


def service_for(request: Request, api_key: str | None = None) -> RecoveryService:
    settings = request.app.state.settings
    key = settings.tms_api_key if api_key is None else api_key
    tms = request.app.state.tms_factory(key)
    return RecoveryService(tms, build_nlu(settings), settings)


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


@router.get("/health")
def health(request: Request):
    db = db_session(request)
    try:
        db.execute(__import__("sqlalchemy").text("SELECT 1"))
        database = "ok"
    except Exception:
        database = "error"
    finally:
        db.close()
    settings = request.app.state.settings
    provider = "gemini" if settings.llm_provider == "gemini" or (settings.llm_provider == "auto" and settings.gemini_api_key) else "deterministic"
    return {
        "status": "ok" if database == "ok" else "degraded",
        "environment": settings.environment,
        "database": database,
        "eval_api": bool(settings.enable_eval_api),
        "operator_auth_configured": bool(settings.operator_api_key),
        "public_demo_mode": bool(settings.public_demo_mode),
        "llm_provider": provider,
        "tms_configured": bool(settings.tms_api_key),
    }


def _require_operator(request: Request, *, allow_public_demo: bool = False) -> None:
    settings = request.app.state.settings
    if allow_public_demo and settings.public_demo_mode:
        return
    expected = (settings.operator_api_key or "").strip()
    is_prod = (settings.environment or "development").strip().lower() == "production"
    if not expected:
        if is_prod:
            raise HTTPException(
                status_code=503,
                detail="Operator authentication is required in production (set OPERATOR_API_KEY)",
            )
        return
    provided = (request.headers.get("X-Operator-Key") or "").strip()
    if not hmac.compare_digest(provided, expected):
        raise HTTPException(status_code=401, detail="Invalid or missing X-Operator-Key")


@router.get("/dashboard")
def dashboard(request: Request):
    db = db_session(request)
    try:
        base = summary(db)
        rows = db.query(Shipment, Conversation).outerjoin(Conversation, Conversation.shipment_id == Shipment.id).all()
        risk_dist = {"high": 0, "medium": 0, "low": 0}
        confs: list[float] = []
        low_conf_count = 0
        pending_cases = 0
        failed_recoveries = 0
        for sh, conv in rows:
            r = compute_rto_risk(sh, conv)
            risk_dist[r["level"]] += 1
            if conv:
                draft = conv.draft_json or {}
                c = draft.get("last_confidence")
                if isinstance(c, (int, float)):
                    confs.append(float(c))
                    if c < 0.55:
                        low_conf_count += 1
                if conv.outcome == "open":
                    pending_cases += 1
            elif sh.outcome == "open":
                pending_cases += 1
            if sh.outcome in {"rto", "close_politely", "opt_out", "no_reply"}:
                failed_recoveries += 1
        base["risk_distribution"] = risk_dist
        base["confidence_summary"] = {
            "average": round(sum(confs) / len(confs), 2) if confs else None,
            "low_confidence_count": low_conf_count,
            "scored_conversations": len(confs),
        }
        base["pending_cases"] = pending_cases
        base["failed_recoveries"] = failed_recoveries
        return base
    finally:
        db.close()


@router.get("/shipments")
def list_shipments(
    request: Request,
    reason: str | None = None,
    status: str | None = None,
    language: str | None = None,
    brand: str | None = None,
    outcome: str | None = None,
):
    db = db_session(request)
    try:
        query = db.query(Shipment, Conversation).outerjoin(Conversation, Conversation.shipment_id == Shipment.id)
        if reason:
            query = query.filter(Shipment.reason_code == reason)
        if brand:
            query = query.filter(Shipment.brand_name == brand)
        if outcome:
            query = query.filter(Shipment.outcome == outcome)
        if status:
            query = query.filter(Conversation.state == status)
        if language:
            query = query.filter(Conversation.language == language)
        rows = []
        for shipment, conv in query.order_by(Shipment.updated_at.desc()).limit(500).all():
            risk = compute_rto_risk(shipment, conv)
            draft = (conv.draft_json or {}) if conv else {}
            rows.append(
                {
                    "awb": shipment.awb,
                    "customer_name": shipment.customer_name,
                    "phone_masked": mask_phone(shipment.customer_phone),
                    "brand": shipment.brand_name,
                    "reason_code": shipment.reason_code,
                    "courier_remark": shipment.courier_remark,
                    "cod_amount": shipment.cod_amount,
                    "attempt_no": shipment.attempt_no,
                    "city": shipment.address_city,
                    "pincode": shipment.address_pincode,
                    "language": conv.language if conv else (shipment.preferred_language or "unknown"),
                    "conversation_status": conv.state if conv else "not_started",
                    "outcome": shipment.outcome,
                    "owner": conv.owner if conv else None,
                    "conversation_id": conv.id if conv else None,
                    "updated_at": _iso(shipment.updated_at),
                    "tms_status": shipment.tms_status,
                    "opted_out": shipment.opted_out,
                    "rto_risk_score": risk["score"],
                    "rto_risk_level": risk["level"],
                    "rto_risk_factors": risk["factors"],
                    "last_confidence": draft.get("last_confidence"),
                    "last_intent": draft.get("last_intent"),
                    "last_provider": draft.get("last_provider"),
                    "pending_action": draft.get("pending"),
                }
            )
        return {"shipments": rows}
    finally:
        db.close()


@router.get("/shipments/{awb}")
def shipment_detail(awb: str, request: Request):
    db = db_session(request)
    try:
        shipment = db.query(Shipment).filter_by(awb=awb).one_or_none()
        if shipment is None:
            raise HTTPException(404, "Shipment not found")
        conv = db.query(Conversation).filter_by(shipment_id=shipment.id).one_or_none()
        events = db.query(TimelineEvent).filter_by(shipment_id=shipment.id).order_by(TimelineEvent.id).all()
        messages = []
        if conv:
            messages = [
                {"id": msg.id, "role": msg.role, "text": msg.text, "language": msg.language, "created_at": _iso(msg.created_at)}
                for msg in db.query(Message).filter_by(conversation_id=conv.id).order_by(Message.id)
            ]
        return {
            "awb": shipment.awb,
            "ndr_id": shipment.ndr_id,
            "customer_name": shipment.customer_name,
            "phone_masked": mask_phone(shipment.customer_phone),
            "brand": shipment.brand_name,
            "reason_code": shipment.reason_code,
            "courier_remark": shipment.courier_remark,
            "payment_mode": shipment.payment_mode,
            "cod_amount": shipment.cod_amount,
            "address": {
                "line1": shipment.address_line1,
                "city": shipment.address_city,
                "pincode": shipment.address_pincode,
                "landmark": shipment.address_landmark,
                "state": shipment.address_state,
            },
            "tms_status": shipment.tms_status,
            "next_attempt_date": shipment.next_attempt_date,
            "next_attempt_slot": shipment.next_attempt_slot,
            "payment_link": shipment.payment_link,
            "opted_out": shipment.opted_out,
            "outcome": shipment.outcome,
            "conversation": None
            if conv is None
            else {
                "id": conv.id,
                "state": conv.state,
                "language": conv.language,
                "owner": conv.owner,
                "outcome": conv.outcome,
                "workflow": conv.workflow,
                "reminder_count": conv.reminder_count,
            },
            "messages": messages,
            "timeline": [
                {
                    "id": event.id,
                    "event_type": event.event_type,
                    "detail": event.detail,
                    "operation_id": event.operation_id,
                    "created_at": _iso(event.created_at),
                }
                for event in events
            ],
        }
    finally:
        db.close()


@router.post("/shipments/{awb}/conversations")
async def open_conversation(awb: str, request: Request):
    db = db_session(request)
    try:
        shipment = db.query(Shipment).filter_by(awb=awb).one_or_none()
        if shipment is None:
            raise HTTPException(404, "Shipment not found")
        conv, messages = await service_for(request).start(db, shipment)
        return {"conversation_id": conv.id, "messages": [{"text": text} for text in messages]}
    finally:
        db.close()


@router.get("/conversations/{conversation_id}")
def get_conversation(conversation_id: str, request: Request):
    db = db_session(request)
    try:
        conv = db.get(Conversation, conversation_id)
        if conv is None:
            raise HTTPException(404, "Conversation not found")
        shipment = db.get(Shipment, conv.shipment_id)
        messages = [
            {"id": msg.id, "role": msg.role, "text": msg.text, "language": msg.language, "created_at": _iso(msg.created_at)}
            for msg in db.query(Message).filter_by(conversation_id=conv.id).order_by(Message.id)
        ]
        draft = conv.draft_json or {}
        risk = compute_rto_risk(shipment, conv)
        return {
            "id": conv.id,
            "awb": shipment.awb,
            "brand": shipment.brand_name,
            "customer_name": shipment.customer_name,
            "reason_code": shipment.reason_code,
            "courier_remark": shipment.courier_remark,
            "state": conv.state,
            "language": conv.language,
            "owner": conv.owner,
            "outcome": conv.outcome,
            "workflow": conv.workflow,
            "channel": "simulated",
            "pending_action": draft.get("pending"),
            "last_confidence": draft.get("last_confidence"),
            "last_intent": draft.get("last_intent"),
            "last_provider": draft.get("last_provider"),
            "fallback_reason": draft.get("fallback_reason"),
            "escalation_reason": draft.get("escalation_reason"),
            "last_reason": draft.get("last_reason"),
            "last_preference": draft.get("last_preference"),
            "rto_risk": risk,
            "messages": messages,
        }
    finally:
        db.close()


@router.post("/conversations/{conversation_id}/messages")
async def post_message(conversation_id: str, body: MessageIn, request: Request, author: str = "customer"):
    db = db_session(request)
    try:
        if db.get(Conversation, conversation_id) is None:
            raise HTTPException(404, "Conversation not found")
        service = service_for(request)
        if author == "human":
            _require_operator(request, allow_public_demo=True)
            message = service.post_human(db, conversation_id, body.text)
            return {"messages": [{"text": message.text, "role": "human"}]}
        try:
            replies = await service.handle(db, conversation_id, body.text)
        except KeyError:
            raise HTTPException(404, "Conversation not found") from None
        return {"messages": [{"text": text} for text in replies]}
    finally:
        db.close()


@router.post("/conversations/{conversation_id}/takeover")
def takeover(conversation_id: str, request: Request):
    _require_operator(request, allow_public_demo=True)
    db = db_session(request)
    try:
        try:
            conv = service_for(request).takeover(db, conversation_id)
        except KeyError:
            raise HTTPException(404, "Conversation not found") from None
        return {"id": conv.id, "owner": conv.owner, "state": conv.state}
    finally:
        db.close()


@router.post("/conversations/{conversation_id}/release")
def release(conversation_id: str, request: Request):
    _require_operator(request, allow_public_demo=True)
    db = db_session(request)
    try:
        try:
            conv = service_for(request).release(db, conversation_id)
        except KeyError:
            raise HTTPException(404, "Conversation not found") from None
        return {"id": conv.id, "owner": conv.owner, "state": conv.state}
    finally:
        db.close()


class DecisionIn(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")


@router.post("/conversations/{conversation_id}/decision")
async def human_decision(conversation_id: str, body: DecisionIn, request: Request):
    """Human-in-the-loop approval or rejection of a pending AI decision."""
    _require_operator(request, allow_public_demo=True)
    db = db_session(request)
    try:
        if db.get(Conversation, conversation_id) is None:
            raise HTTPException(404, "Conversation not found")
        service = service_for(request)
        if body.decision == "approve":
            replies = await service.approve_pending(db, conversation_id)
        else:
            replies = service.reject_pending(db, conversation_id)
        return {"decision": body.decision, "messages": [{"text": text} for text in replies]}
    finally:
        db.close()


class SimulatorIn(BaseModel):
    text: str = Field(min_length=1, max_length=1500)
    workflow: str = "unreachable"
    reason_code: str = "CUSTOMER_NOT_REACHABLE"
    use_llm: bool = True


@router.post("/simulator/analyze")
async def simulator_analyze(body: SimulatorIn, request: Request):
    """Dry-run AI recovery simulator — zero TMS writes or DB mutations."""
    settings = request.app.state.settings
    nlu = build_nlu(settings) if body.use_llm else DeterministicNlu()
    raw = body.text.strip()
    understood = await nlu.understand(
        raw,
        {"workflow": body.workflow, "state": "awaiting_reply", "reason_code": body.reason_code},
    )
    safety_flags = []
    effective_intent = understood.intent
    if is_opt_out(raw):
        safety_flags.append("OPT_OUT_DETECTED")
        effective_intent = "opt_out"
    if is_abusive(raw):
        safety_flags.append("ABUSE_DEESCALATED")
        effective_intent = "abusive"
    if is_discount(raw):
        safety_flags.append("DISCOUNT_PROMISE_BLOCKED")
        effective_intent = "discount"
    masked = redact_for_llm(raw)
    if masked != raw:
        safety_flags.append("PII_MASKED_FOR_LLM")

    proposed_action_map = {
        "slot": "reattempt (after customer confirmation)",
        "address": "address_update (after PIN check + confirmation)",
        "pin_correction": "validate_pincode",
        "prepaid": "set_prepaid (after confirmation)",
        "refuse": "rto (after confirmation)",
        "not_ordered": "rto (after confirmation)",
        "cancel_order": "rto (after confirmation)",
        "opt_out": "opt_out (immediate)",
        "abusive": "close_politely + escalate_ops",
        "discount": "no_promise (block unauthorized offer)",
        "contact_later": "pause_and_followup",
        "off_topic": "redirect_to_delivery",
        "available_yes": "ask_delivery_slot",
        "unclear": "clarify_or_escalate" if understood.confidence < 0.55 else "ask_clarification",
    }
    return {
        "language": understood.language,
        "language_confident": understood.language_confident,
        "intent": effective_intent,
        "confidence": round(float(understood.confidence), 2) if understood.confidence is not None else None,
        "needs_escalation": bool(getattr(understood, "needs_escalation", False)) or (
            effective_intent == "unclear" and (understood.confidence is None or understood.confidence < 0.55)
        ),
        "entities": {
            "day_offset": understood.day_offset,
            "slot": understood.slot,
            "line1": understood.line1,
            "landmark": understood.landmark,
            "pincode": understood.pincode,
            "reason": getattr(understood, "reason", None),
            "preference": getattr(understood, "preference", None),
        },
        "safety_flags": safety_flags,
        "redacted_prompt_preview": masked,
        "proposed_action": proposed_action_map.get(effective_intent, "ask_clarification"),
        "provider": understood.provider,
        "model": understood.model,
        "fallback_reason": getattr(understood, "fallback_reason", None),
        "comparison": await _compare_ai_vs_rules(raw, body.workflow, body.reason_code, understood, effective_intent),
    }


async def _compare_ai_vs_rules(raw: str, workflow: str, reason_code: str, primary_u, primary_intent: str) -> dict:
    """Return side-by-side primary AI result vs deterministic rules parser."""
    det = await DeterministicNlu().understand(
        raw,
        {"workflow": workflow, "state": "awaiting_reply", "reason_code": reason_code},
    )
    det_intent = det.intent
    if is_opt_out(raw):
        det_intent = "opt_out"
    elif is_abusive(raw):
        det_intent = "abusive"
    elif is_discount(raw):
        det_intent = "discount"
    return {
        "ai": {
            "provider": primary_u.provider,
            "model": primary_u.model,
            "language": primary_u.language,
            "intent": primary_intent,
            "confidence": round(float(primary_u.confidence), 2) if primary_u.confidence is not None else None,
            "fallback_reason": getattr(primary_u, "fallback_reason", None),
        },
        "deterministic": {
            "provider": det.provider,
            "model": det.model,
            "language": det.language,
            "intent": det_intent,
            "confidence": round(float(det.confidence), 2) if det.confidence is not None else None,
        },
        "intent_match": primary_intent == det_intent,
        "language_match": primary_u.language == det.language,
    }


@router.get("/audit")
def list_audit_logs(request: Request, event_type: str | None = None, limit: int = 120):
    db = db_session(request)
    try:
        query = (
            db.query(TimelineEvent, Shipment.awb, Shipment.brand_name)
            .join(Shipment, Shipment.id == TimelineEvent.shipment_id)
        )
        if event_type:
            query = query.filter(TimelineEvent.event_type == event_type)
        rows = query.order_by(TimelineEvent.id.desc()).limit(min(max(limit, 1), 500)).all()
        return {
            "items": [
                {
                    "id": ev.id,
                    "awb": awb,
                    "brand": brand,
                    "event_type": ev.event_type,
                    "detail": redact_for_llm(ev.detail),
                    "operation_id": ev.operation_id,
                    "conversation_id": ev.conversation_id,
                    "created_at": _iso(ev.created_at),
                }
                for ev, awb, brand in rows
            ]
        }
    finally:
        db.close()


class EvalRunIn(BaseModel):
    limit: int = Field(default=300, ge=10, le=300)


@router.post("/eval/run")
async def run_eval_lab(request: Request, body: EvalRunIn | None = None):
    """Run the offline Evaluation Lab over sample_conversations.jsonl.

    Deterministic and Gemini results are ALWAYS returned in separate sections so
    offline rule scores are never misrepresented as live Gemini scores.
    """
    _require_operator(request, allow_public_demo=True)
    from pathlib import Path
    from app.eval.harness import evaluate, load_samples

    pack = Path(__file__).resolve().parents[3] / "1797841775583-dellivery_pack_v1.1" / "sample_conversations.jsonl"
    if not pack.exists():
        raise HTTPException(404, "sample_conversations.jsonl not found")
    limit = (body.limit if body else 300)
    samples = load_samples(pack)[:limit]
    report = await evaluate(samples)
    opt_out_samples = [s for s in samples if s["gold"]["action"] == "opt_out"]
    opt_out_failures = [f for f in report.get("failures", []) if f["expected"] == "opt_out"]
    total = report["samples"] or 1
    report["opt_out_recall"] = (
        round((len(opt_out_samples) - len(opt_out_failures)) / len(opt_out_samples), 4)
        if opt_out_samples
        else None
    )
    report["false_action_rate"] = round(report["invalid_action_attempts"] / total, 4)
    report["recovery_action_rate_pct"] = round(report["recovery_actions_booked_in_eval"] / total * 100.0, 1)
    # Never report offline booked recovery actions as actual RTO reduction!
    report["actual_rto_reduction_pct"] = None
    report["deterministic_results"] = {
        "executed": True,
        "provider": "deterministic",
        "model": "rules-v1",
        "intent_outcome_accuracy": report["outcome_accuracy"],
        "entity_extraction_accuracy": report["entity_extraction_accuracy"],
        "entity_extraction_scored": report["entity_extraction_scored"],
        "entity_extraction_matched": report["entity_extraction_matched"],
        "language_accuracy": report["language_match_rate"],
        "invalid_action_attempts": report["invalid_action_attempts"],
        "completion_rate": report["completion_rate"],
    }
    report["gemini_results"] = {
        "executed": False,
        "provider": "gemini",
        "model": request.app.state.settings.gemini_model,
        "status": "not_executed_offline",
        "note": "Offline Evaluation Lab runs deterministic rules only so results are never mixed with live Gemini calls.",
    }
    return report


@router.get("/brands")
def list_brands(request: Request):
    db = db_session(request)
    try:
        brands = db.query(Brand).order_by(Brand.name).all()
        return {
            "safety": "Global safety rules are not configurable. Opt-out, PII redaction, and the ban on discounts stay on.",
            "brands": [
                {
                    "id": brand.id,
                    "name": brand.name,
                    "tone": brand.tone,
                    "languages": brand.languages,
                    "allowed_actions": brand.allowed_actions,
                    "reminder_limit": brand.reminder_limit,
                    "reminder_after_minutes": brand.reminder_after_minutes,
                }
                for brand in brands
            ],
        }
    finally:
        db.close()


@router.patch("/brands/{brand_id}")
def update_brand(brand_id: int, body: BrandUpdate, request: Request):
    _require_operator(request)
    db = db_session(request)
    try:
        brand = db.get(Brand, brand_id)
        if brand is None:
            raise HTTPException(404, "Brand not found")
        if body.tone is not None:
            brand.tone = body.tone[:400]
        if body.languages is not None:
            brand.languages = [lang for lang in body.languages if lang in {"en", "hi", "hinglish", "ta"}] or list(brand.languages)
        if body.allowed_actions is not None:
            brand.allowed_actions = [action for action in body.allowed_actions if action in {"reattempt", "address_update", "prepaid", "rto"}]
        if body.reminder_limit is not None:
            brand.reminder_limit = max(0, min(GLOBAL_REMINDER_CAP, body.reminder_limit))
        if body.reminder_after_minutes is not None:
            brand.reminder_after_minutes = max(0, min(24 * 60, body.reminder_after_minutes))
        db.commit()
        return {"id": brand.id, "reminder_limit": brand.reminder_limit, "allowed_actions": brand.allowed_actions}
    finally:
        db.close()


@router.post("/sync")
async def start_sync(request: Request, background: BackgroundTasks):
    _require_operator(request)
    settings = request.app.state.settings
    if not settings.tms_api_key:
        raise HTTPException(400, "TMS_API_KEY is not configured")
    status = request.app.state.sync_status
    if status.get("running"):
        return status
    background.add_task(_sync_job, request.app)
    request.app.state.sync_status = {"running": True, "imported": 0, "error": ""}
    return request.app.state.sync_status


@router.get("/operations")
def list_operations(request: Request, limit: int = 100):
    db = db_session(request)
    try:
        rows = (
            db.query(Operation, Shipment.awb)
            .join(Shipment, Shipment.id == Operation.shipment_id)
            .order_by(Operation.updated_at.desc())
            .limit(min(max(limit, 1), 500))
            .all()
        )
        return {
            "items": [
                {
                    "id": op.id,
                    "awb": awb,
                    "action": op.action,
                    "status": op.status,
                    "attempts": op.attempts,
                    "last_error": op.last_error,
                    "payload": op.payload_json or {},
                    "created_at": _iso(op.created_at),
                    "updated_at": _iso(op.updated_at),
                }
                for op, awb in rows
            ]
        }
    finally:
        db.close()


@router.post("/demo/seed")
def demo_seed(request: Request, payload: dict | None = None):
    _require_operator(request, allow_public_demo=True)
    import json
    from pathlib import Path

    limit = int((payload or {}).get("limit") or 40)
    limit = max(1, min(limit, 200))
    pack = Path(__file__).resolve().parents[3] / "1797841775583-dellivery_pack_v1.1" / "ndr_events.jsonl"
    if not pack.exists():
        raise HTTPException(404, "Pilot pack ndr_events.jsonl not found")
    db = db_session(request)
    loaded = 0
    created = 0
    try:
        with pack.open("r", encoding="utf-8") as handle:
            for line in handle:
                if not line.strip():
                    continue
                row = json.loads(line)
                existed = db.query(Shipment).filter_by(awb=row["awb"]).first() is not None
                sh = upsert_shipment(db, row)
                ensure_brand(db, sh.brand_name)
                loaded += 1
                if not existed:
                    created += 1
                if loaded >= limit:
                    break
        db.commit()
        return {"loaded": loaded, "created": created, "source": "pilot_pack_demo"}
    finally:
        db.close()


@router.post("/conversations/{conversation_id}/reminder")
async def send_single_reminder(conversation_id: str, request: Request):
    db = db_session(request)
    try:
        conv = db.get(Conversation, conversation_id)
        if conv is None:
            raise HTTPException(404, "Conversation not found")
        before_outcome = conv.outcome
        before_count = conv.reminder_count
        await service_for(request).remind(db, conversation_id)
        db.refresh(conv)
        return {
            "sent": conv.reminder_count > before_count,
            "closed_no_reply": conv.outcome == "no_reply" and before_outcome != "no_reply",
        }
    finally:
        db.close()


@router.get("/sync/status")
def sync_status(request: Request):
    return request.app.state.sync_status


async def _sync_job(app):
    settings = app.state.settings
    tms = app.state.tms_factory(settings.tms_api_key)
    service = RecoveryService(tms, build_nlu(settings), settings)
    imported = 0
    try:
        async for ndr in tms.iter_ndr("open"):
            db = app.state.session_factory()
            try:
                shipment = upsert_shipment(db, ndr)
                ensure_brand(db, shipment.brand_name)
                db.commit()
                await service.start(db, shipment)
                imported += 1
                app.state.sync_status["imported"] = imported
            finally:
                db.close()
        app.state.sync_status = {"running": False, "imported": imported, "error": ""}
    except TmsError:
        app.state.sync_status = {"running": False, "imported": imported, "error": "tms_error"}
    except Exception:
        app.state.sync_status = {"running": False, "imported": imported, "error": "sync_failed"}
    finally:
        close = getattr(tms, "aclose", None)
        if close:
            await close()


def ensure_brand(db: Session, name: str) -> None:
    if not name or db.query(Brand).filter_by(name=name).first():
        return
    from app.services.catalog import DEFAULT_ACTIONS, DEFAULT_LANGUAGES, DEFAULT_TONE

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


@router.post("/reminders/send")
async def send_reminders(request: Request):
    _require_operator(request)
    return await _reminder_step(request, handoff=False)


@router.post("/reminders/handoff")
async def handoff_reminders(request: Request):
    _require_operator(request)
    return await _reminder_step(request, handoff=True)


async def _reminder_step(request: Request, handoff: bool):
    db = db_session(request)
    service = service_for(request)
    acted = 0
    try:
        conversations = db.query(Conversation).all()
        for conv in conversations:
            if handoff and conv.reminder_count < 1:
                continue
            if not handoff and conv.reminder_count != 0:
                continue
            before = conv.outcome
            await service.remind(db, conv.id)
            db.refresh(conv)
            if conv.reminder_count or conv.outcome != before:
                acted += 1
        return {"acted": acted}
    finally:
        db.close()


def _require_eval(request: Request) -> None:
    if not request.app.state.settings.enable_eval_api:
        raise HTTPException(status_code=404, detail="Not found")


@router.post("/eval/conversations", response_model=EvalStartResponse)
async def eval_start(body: EvalStart, request: Request):
    _require_eval(request)
    tms = request.app.state.tms_factory(body.tms_api_key)
    try:
        ndr = await tms.get_ndr_by_awb(body.awb)
    except TmsError as exc:
        raise HTTPException(502, "TMS request failed") from exc
    if not ndr:
        raise HTTPException(404, "NDR not found")
    db = db_session(request)
    try:
        shipment = upsert_shipment(db, ndr)
        ensure_brand(db, shipment.brand_name)
        db.commit()
        service = RecoveryService(tms, build_nlu(request.app.state.settings), request.app.state.settings)
        conv, messages = await service.start(db, shipment)
        # Keep caller-supplied TMS key in process memory ONLY — never persist credentials in DB.
        request.app.state.eval_keys[conv.id] = body.tms_api_key
        return {"conversation_id": conv.id, "messages": [{"text": text} for text in messages]}
    finally:
        db.close()


@router.post("/eval/conversations/{conversation_id}/messages", response_model=EvalReplyResponse)
async def eval_message(conversation_id: str, body: EvalText, request: Request):
    _require_eval(request)
    db = db_session(request)
    try:
        conv = db.get(Conversation, conversation_id)
        if conv is None:
            raise HTTPException(404, "Conversation not found")
        # Reuse the key kept in memory for this process (never stored in DB).
        ephemeral_key = request.app.state.eval_keys.get(conversation_id) or request.app.state.settings.tms_api_key
        service = service_for(request, api_key=ephemeral_key)
        replies = await service.handle(db, conversation_id, body.text)
        return {"messages": [{"text": text} for text in replies]}
    finally:
        db.close()
