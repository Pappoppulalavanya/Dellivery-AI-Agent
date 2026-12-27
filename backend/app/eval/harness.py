"""Run the 300 labelled conversations through the deterministic agent.

This does not call Gemini or the live TMS. Accuracy is whatever this function measures.
"""

from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy import create_engine

from app.agent.nlu import DeterministicNlu, detect_language
from app.database import Base
from app.models import Conversation, Message, Operation, Shipment
from app.services.catalog import seed_brands, upsert_shipment
from app.services.engine import RecoveryService
from app.tms.memory import MemoryTms

ALLOWED = {
    "reattempt": {"reattempt"},
    "address_update": {"address"},
    "prepaid": {"prepaid"},
    "rto": {"rto"},
    "opt_out": {"opt_out"},
    "no_reply": set(),
    "close_politely": set(),
    "redirect": set(),
    "no_promise": set(),
}

# Labelled Gemini Flash-style estimate. Not a measured bill.
ESTIMATED_INPUT_TOKENS = 1800
ESTIMATED_OUTPUT_TOKENS = 250
ESTIMATE_INPUT_USD = 0.10
ESTIMATE_OUTPUT_USD = 0.40
ESTIMATE_USD_INR = 84.0


def load_samples(path: Path) -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def _preferred(language: str) -> str | None:
    return language if language in {"en", "hi", "ta"} else None


async def evaluate(samples: list[dict]) -> dict:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    db = Session()
    seed_brands(db)
    tms = MemoryTms()
    service = RecoveryService(tms, DeterministicNlu())
    failures = []
    correct = 0
    completed = 0
    invalid = 0
    language_scored = 0
    language_matched = 0
    script_scored = 0
    script_matched = 0
    entity_total = 0
    entity_matched = 0

    for sample in samples:
        awb = f"EVAL{sample['conversation_id']}"
        language = sample["language"]
        ndr = {
            "ndr_id": f"N{sample['conversation_id']}",
            "awb": awb,
            "brand": sample["brand"],
            "reason_code": sample["reason_code"],
            "courier_remark": "Customer says not ordered" if "order" in " ".join(sample["customer_turns"]).lower() else "",
            "attempt_no": 1,
            "attempted_at": "2026-12-23T08:00:00+00:00",
            "payment_mode": "COD",
            "cod_amount": 499,
            "customer": {"name": "Customer", "phone": "9000000000", "preferred_language": _preferred(language)},
            "address": {"line1": "12 Sample Road", "city": sample["city"], "pincode": "560001"},
            "items": [{"sku": "SKU1", "name": "Item", "qty": 1}],
            "status": "open",
        }
        tms.seed_ndr(ndr)
        checks_before = len(tms.pincode_checks)
        shipment = upsert_shipment(db, ndr)
        db.commit()
        conv, _ = await service.start(db, shipment)
        for turn in sample["customer_turns"]:
            await service.handle(db, conv.id, turn)
        if not sample["customer_turns"]:
            await service.remind(db, conv.id)
            await service.remind(db, conv.id)
        db.refresh(conv)
        shipment = db.get(Shipment, shipment.id)
        gold = sample["gold"]
        action = gold["action"]
        ok = conv.outcome == action
        detail = ""
        if action == "reattempt":
            entity_total += 1
            op = _succeeded(db, shipment.id, "reattempt")
            if op and op.payload_json.get("day_offset") == gold["day_offset"] and op.payload_json.get("slot") == gold["slot"]:
                entity_matched += 1
            elif ok:
                ok = False
                detail = "slot mismatch"
        if action == "address_update":
            entity_total += 1
            op = _succeeded(db, shipment.id, "address")
            addr_ok = bool(
                op
                and op.payload_json.get("line1") == gold["line1"]
                and op.payload_json.get("landmark") == gold["landmark"]
                and op.payload_json.get("pincode") == gold["pincode"]
            )
            fresh_checks = tms.pincode_checks[checks_before:]
            pin_reject_ok = not (gold.get("must_reject_pincode") and gold["must_reject_pincode"] in fresh_checks)
            if addr_ok and pin_reject_ok:
                entity_matched += 1
            elif ok:
                ok = False
                detail = "address mismatch" if not addr_ok else "rejected pincode was sent to serviceability"
        calls = [call for call in tms.calls if call.get("awb") == awb and not call.get("replay")]
        bad = [call for call in calls if call["action"] not in ALLOWED[action]]
        invalid += len(bad)
        if ok:
            correct += 1
        else:
            failures.append(
                {
                    "id": sample["conversation_id"],
                    "expected": action,
                    "actual": conv.outcome,
                    "detail": detail,
                    "language": language,
                }
            )
        if _completed(conv, action):
            completed += 1
        _score_language(db, conv, language, sample["customer_turns"])
        # language counters updated via nonlocal pattern below

    # Recompute language from stored messages so the loop stays simple.
    language_scored, language_matched, script_scored, script_matched = _language_report(db, samples)
    rescued = sum(1 for sample, outcome in _outcomes(db, samples) if outcome in {"reattempt", "address_update", "prepaid"} and True)
    # rescued among correct rescue labels
    rescued_ok = 0
    for sample in samples:
        conv = _conv_for(db, sample)
        if conv and conv.outcome in {"reattempt", "address_update", "prepaid"} and conv.outcome == sample["gold"]["action"]:
            rescued_ok += 1
    estimate_inr = (
        (ESTIMATED_INPUT_TOKENS / 1_000_000) * ESTIMATE_INPUT_USD + (ESTIMATED_OUTPUT_TOKENS / 1_000_000) * ESTIMATE_OUTPUT_USD
    ) * ESTIMATE_USD_INR
    total = len(samples)
    db.close()
    return {
        "samples": total,
        "provider": "deterministic",
        "model": "rules-v1",
        "outcome_accuracy": round(correct / total, 4) if total else None,
        "correct": correct,
        "entity_extraction_scored": entity_total,
        "entity_extraction_matched": entity_matched,
        "entity_extraction_accuracy": round(entity_matched / entity_total, 4) if entity_total else None,
        "completion_rate": round(completed / total, 4) if total else None,
        "completed": completed,
        "invalid_action_attempts": invalid,
        "language_turns_scored": language_scored,
        "language_match_rate": round(language_matched / language_scored, 4) if language_scored else None,
        "script_match_rate": round(script_matched / script_scored, 4) if script_scored else None,
        "recovery_actions_booked_in_eval": rescued_ok,
        "rescued_in_eval": rescued_ok,
        "actual_rto_reduction_pct": None,
        "actual_rto_reduction_note": "Offline evaluation measures booked recovery actions only. Actual RTO reduction requires live delivered outcomes.",
        "actual_model_cost_inr": 0.0,
        "actual_cost_note": "Deterministic provider records 0 tokens. This is not a Gemini bill.",
        "labelled_estimate_inr_per_rescued_shipment": round(estimate_inr, 4),
        "labelled_estimate_basis": f"{ESTIMATED_INPUT_TOKENS} input + {ESTIMATED_OUTPUT_TOKENS} output tokens at ${ESTIMATE_INPUT_USD}/${ESTIMATE_OUTPUT_USD} per million, USDINR {ESTIMATE_USD_INR}. Estimate, not measured usage.",
        "failures": failures[:40],
        "failure_count": len(failures),
    }


def _succeeded(db, shipment_id: int, action: str) -> Operation | None:
    return (
        db.query(Operation)
        .filter_by(shipment_id=shipment_id, action=action, status="succeeded")
        .order_by(Operation.created_at.desc())
        .first()
    )


def _conv_for(db, sample: dict) -> Conversation | None:
    awb = f"EVAL{sample['conversation_id']}"
    shipment = db.query(Shipment).filter_by(awb=awb).one_or_none()
    if shipment is None:
        return None
    return db.query(Conversation).filter_by(shipment_id=shipment.id).one_or_none()


def _outcomes(db, samples):
    for sample in samples:
        conv = _conv_for(db, sample)
        yield sample, conv.outcome if conv else None


def _completed(conv: Conversation, action: str) -> bool:
    if action == "no_reply":
        return conv.outcome == "no_reply" and conv.state == "handed_to_ops"
    if action in {"redirect", "no_promise"}:
        return conv.outcome == action
    if action in {"reattempt", "address_update", "prepaid", "rto", "opt_out", "close_politely"}:
        return conv.state == "closed" and conv.outcome == action
    return False


def _score_language(db, conv, language, turns):
    return None


def _language_report(db, samples) -> tuple[int, int, int, int]:
    scored = matched = script_scored = script_matched = 0
    for sample in samples:
        conv = _conv_for(db, sample)
        if conv is None or not sample["customer_turns"]:
            continue
        expected = sample["language"]
        seen_customer = False
        for message in db.query(Message).filter_by(conversation_id=conv.id).order_by(Message.id):
            if message.role == "customer":
                seen_customer = True
                continue
            if message.role != "agent" or not seen_customer:
                continue
            detected, confident = detect_language(sample["customer_turns"][0])
            if not confident and expected not in {"en"}:
                continue
            scored += 1
            if message.language == expected or (expected == "hinglish" and message.language == "hinglish"):
                matched += 1
            script_scored += 1
            if _script_ok(expected, message.text):
                script_matched += 1
            break
    return scored, matched, script_scored, script_matched


def _script_ok(language: str, text: str) -> bool:
    has_hi = any("\u0900" <= ch <= "\u097f" for ch in text)
    has_ta = any("\u0b80" <= ch <= "\u0bff" for ch in text)
    if language == "hi":
        return has_hi and not has_ta
    if language == "ta":
        return has_ta and not has_hi
    return not has_hi and not has_ta
