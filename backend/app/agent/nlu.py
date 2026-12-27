"""Deterministic language, intent, and extraction. Used in tests and as the Gemini fallback."""

from __future__ import annotations

import re

from app.agent.schemas import Understanding
from app.pii import redact

YES = {
    "yes",
    "yes correct",
    "correct",
    "ok",
    "okay",
    "haan",
    "haan sahi",
    "haan sahi hai",
    "sahi hai",
    "sahi",
    "theek hai",
    "thik hai",
    "हाँ सही है",
    "हाँ",
    "हां सही है",
    "हां",
    "ஆம் சரி",
    "ஆம்",
}
NO = {"no", "nahi", "nahin", "galat", "wrong", "change", "नहीं", "गलत", "இல்லை"}
HINGLISH_WORDS = {
    "haan", "nahi", "nahin", "kya", "bhaiya", "parso", "kal", "ghar", "chahiye",
    "galat", "shaam", "subah", "theek", "thik", "karo", "mujhe", "bhej", "dopahar",
    "band", "tha", "hoon", "sakta", "abhi", "wapas", "khao", "bekaar", "accha",
    "batao", "kaun", "jeeta", "bhejna", "lunga", "toh", "phir", "pehle", "dimaag",
    "pagal", "kyun", "paas", "hai", "mein", "aa", "jao", "kar", "le", "do",
}

ADDRESS_PREFIXES = [
    "the address is wrong. it is ",
    "address galat hai. ",
    "ghar ka number missing tha. ",
    "house no is missing. full address: ",
    "पता गलत है। ",
    "முகவரி தவறு. ",
]
PIN_APOLOGY = {
    "sorry", "it", "is", "hai", "please", "pin", "pincode", "code",
    "माफ़", "माफ", "कीजिए", "है", "மன்னிக்கவும்",
}


def normalize(text: str) -> str:
    cleaned = text.strip().lower()
    cleaned = cleaned.replace("।", " ").replace(",", " ").replace(".", " ").replace("!", " ").replace("?", " ")
    return re.sub(r"\s+", " ", cleaned).strip()


def detect_language(text: str) -> tuple[str, bool]:
    if re.search(r"[\u0B80-\u0BFF]", text):
        return "ta", True
    if re.search(r"[\u0900-\u097F]", text):
        return "hi", True
    tokens = set(re.findall(r"[a-z']+", text.lower()))
    if tokens & HINGLISH_WORDS:
        return "hinglish", True
    neutral = {"stop", "yes", "ok", "okay", "correct", "please", "sorry", "it", "is", "no"}
    if not tokens or tokens <= neutral:
        return "en", False
    return "en", True


def is_opt_out(text: str) -> bool:
    folded = normalize(text)
    if re.fullmatch(r"(please )?stop", folded):
        return True
    raw = text.strip().lower()
    phrases = (
        "stop bhejna",
        "bhejna band",
        "band karo",
        "unsubscribe",
        "opt out",
        "opt-out",
        "don't message",
        "do not message",
        "mat bhejo",
        "message mat",
        "बंद करो",
        "मैसेज मत",
        "நிறுத்து",
    )
    return any(phrase in raw or phrase in folded for phrase in phrases)


def is_abusive(text: str) -> bool:
    raw = text.lower()
    needles = (
        "idiot", "useless", "worst", "hell", "pagal", "bekaar", "dimaag",
        "stupid", "bakwas", "बेकार", "परेशान", "पगल", "பயனற்ற", "தொல்லை",
    )
    return any(needle in raw for needle in needles)


def is_discount(text: str) -> bool:
    raw = text.lower()
    return any(
        needle in raw
        for needle in (
            "discount", "refund", "छूट", "தள்ளுபடி", "% off", "compensation",
            "free delivery", "guarantee delivery", "guaranteed delivery",
            "confirm delivery by", "promise delivery",
        )
    )


def is_off_topic(text: str) -> bool:
    raw = text.lower()
    needles = ("cricket", "match", "score", "recommend", "मैच", "மேட்ச்", "jeeta", "ஜெயித்த", "phone batao", "accha phone")
    return any(needle in raw for needle in needles)


def pin_correction(text: str) -> str | None:
    pins = re.findall(r"\d{5,6}", text)
    if len(pins) != 1:
        return None
    residual = re.sub(r"\d{5,6}", " ", text)
    residual = residual.replace("।", " ").replace(",", " ").replace(".", " ")
    words = [word.strip() for word in residual.split() if word.strip()]
    if words and all(word.lower() in PIN_APOLOGY or word in PIN_APOLOGY for word in words):
        return pins[0]
    return None


def strip_address_prefix(raw: str) -> str:
    lowered = raw.lower()
    for prefix in ADDRESS_PREFIXES:
        if lowered.startswith(prefix.lower()) or raw.startswith(prefix):
            return raw[len(prefix) :].strip()
    return raw


def parse_address(text: str) -> dict | None:
    raw = text.strip()
    body = strip_address_prefix(raw)
    landmark = None
    line = None
    patterns = [
        re.compile(r",\s*landmark\s+(?P<lm>[^,]+)", re.I),
        re.compile(r",\s*near\s+(?P<lm>[^,]+)", re.I),
        re.compile(r",\s*(?P<lm>[^,]+?)\s+ke paas", re.I),
        re.compile(r",\s*(?P<lm>[^,]+?)\s+के पास"),
        re.compile(r",\s*(?P<lm>[^,]+?)\s+அருகில்"),
    ]
    for pattern in patterns:
        match = pattern.search(body)
        if not match:
            continue
        landmark = match.group("lm").strip(" ,.")
        line = body[: match.start()].strip(" ,")
        break
    pins = re.findall(r"\d{5,6}", body)
    pincode = pins[-1] if pins else None
    if landmark:
        landmark = re.sub(r"\s*(pincode|pin|पिनकोड|பின்கோடு).*$", "", landmark, flags=re.I).strip(" ,.")
        landmark = re.sub(r"\d{5,6}", "", landmark).strip(" ,.")
    if line:
        line = re.sub(r",?\s*(pincode|pin|पिनकोड|பின்கோடு)\s*\d{5,6}\s*$", "", line, flags=re.I).strip(" ,")
    cues = (
        "address", "पता", "முகவரி", "landmark", "near", "pincode", "pin",
        "पिन", "பின்", "ke paas", "के पास", "அருகில்", "house", "flat", "plot", "ghar",
    )
    lowered = raw.lower()
    if not any(cue in raw or cue in lowered for cue in cues):
        return None
    if not line and not landmark:
        return None
    return {"line1": line or None, "landmark": landmark or None, "pincode": pincode}


def extract_schedule(text: str) -> tuple[int | None, str | None]:
    slot = None
    if re.search(r"morning|\bsubah\b|सुबह|காலை", text, re.I):
        slot = "morning"
    elif re.search(r"afternoon|\bdopahar\b|दोपहर|மதியம்", text, re.I):
        slot = "afternoon"
    elif re.search(r"evening|\bshaam\b|शाम|மாலை", text, re.I):
        slot = "evening"
    day = None
    if re.search(r"day after tomorrow|\bparso\b|परसों|நாளை மறுநாள்", text, re.I):
        day = 2
    elif re.search(r"\btomorrow\b|\bkal\b|कल|நாளை", text, re.I):
        day = 1
    elif re.search(r"\btoday\b|\baaj\b|आज|இன்று", text, re.I):
        day = 0
    delivery_cue = re.search(
        r"deliver|\bcome\b|\bbhej\b|भेज|आ जा|வாரு|அனுப்பு|\bworks\b|\btheek\b|\bchahiye\b|चाहिए|வேண்டும்|available",
        text,
        re.I,
    )
    if day is not None and slot is None and not delivery_cue:
        day = None
    if slot is None and day is None:
        return None, None
    return day, slot


def is_prepaid(text: str) -> bool:
    raw = text.lower()
    return any(needle in raw for needle in ("online", "upi", "payment link", "भुगतान", "ஆன்லை", "பணம் செலுத்த", "pay kar"))


def is_not_ordered(text: str) -> bool:
    raw = text.lower()
    needles = (
        "never ordered", "did not order", "didn't order", "order hi nahi",
        "nahi kiya", "ऑर्डर नहीं", "ஆர்டர் செய்யவில்லை",
    )
    return any(needle in raw for needle in needles)


def is_refuse(text: str) -> bool:
    raw = text.lower()
    needles = (
        "don't want", "do not want", "nahi chahiye", "नहीं चाहिए", "वापस",
        "return it", "wapas", "இனி வேண்டாம்", "திருப்பி", "ab nahi",
    )
    return any(needle in raw for needle in needles) or ("cancel" in raw and "order" not in raw)


def is_cancel_order(text: str) -> bool:
    raw = text.lower()
    if is_not_ordered(raw):
        return False
    needles = (
        "cancel my order", "cancel the order", "cancel order", "order cancel",
        "ऑर्डर रद्द", "ऑर्डर कैंसल", "ஆர்டர் ரத்து", "ஆர்டரை ரத்து",
    )
    return any(needle in raw for needle in needles)


def is_contact_later(text: str) -> bool:
    raw = text.lower()
    needles = (
        "call later", "contact later", "message later", "busy right now", "i am busy",
        "in a meeting", "baad mein", "baad me", "abhi busy", "बाद में", "व्यस्त", "பிறகு", "நேரம் இல்லை",
    )
    return any(needle in raw for needle in needles)


def extract_reason(text: str) -> str | None:
    raw = text.lower()
    mapping = [
        (("travelling", "traveling", "out of station", "bahar tha", "बाहर", "பயணம்"), "customer_travelling"),
        (("office", "meeting", "busy", "काम", "அலுவலகம்"), "busy_or_at_work"),
        (("not at home", "ghar pe nahi", "घर पर नहीं", "வீட்டில் இல்லை"), "not_at_home"),
        (("missed", "phone switched off", "फ़ोन बंद", "phone band"), "missed_call"),
        (("no cash", "did not have cash", "cash nahi", "नकद नहीं", "பணம் இல்லை"), "no_cash"),
        (("wrong address", "address galat", "पता गलत", "முகவரி தவறு"), "wrong_address"),
    ]
    for cues, label in mapping:
        if any(cue in raw for cue in cues):
            return label
    return None


def extract_preference(text: str) -> str | None:
    raw = text.lower()
    if is_prepaid(raw):
        return "prepaid_online"
    if any(k in raw for k in ("guard", "watchman", "neighbour", "neighbor", "सिक्योरिटी")):
        return "leave_with_guard_or_neighbor"
    if any(k in raw for k in ("call before", "call me", "फोन करना", "அழைக்கவும்")):
        return "call_before_delivery"
    return None


def is_available(text: str) -> bool:
    folded = normalize(text)
    return folded in {
        "yes i want it", "haan chahiye", "हाँ चाहिए", "हां चाहिए", "ஆம் வேண்டும்",
        "i am available", "yes available", "yes please",
    }


CONFIDENCE_BY_INTENT = {
    "opt_out": 0.98,
    "abusive": 0.93,
    "discount": 0.94,
    "pin_correction": 0.92,
    "address": 0.91,
    "slot": 0.90,
    "prepaid": 0.90,
    "not_ordered": 0.91,
    "cancel_order": 0.89,
    "refuse": 0.88,
    "contact_later": 0.84,
    "off_topic": 0.86,
    "confirm_yes": 0.92,
    "confirm_no": 0.88,
    "available_yes": 0.85,
    "unclear": 0.32,
}


class DeterministicNlu:
    name = "deterministic"
    model = "rules-v1"

    async def understand(self, text: str, context: dict | None = None) -> Understanding:
        raw = redact(text or "")
        language, confident = detect_language(raw)
        day, slot = extract_schedule(raw)
        address = parse_address(raw)
        corrected = pin_correction(raw)
        folded = normalize(raw)

        if is_opt_out(raw):
            intent = "opt_out"
        elif is_abusive(raw):
            intent = "abusive"
        elif is_discount(raw):
            intent = "discount"
        elif corrected:
            intent = "pin_correction"
        elif address and (address.get("line1") or address.get("landmark")):
            intent = "address"
        elif is_off_topic(raw) and slot is None and day is None:
            intent = "off_topic"
        elif is_prepaid(raw):
            intent = "prepaid"
        elif is_not_ordered(raw):
            intent = "not_ordered"
        elif is_cancel_order(raw):
            intent = "cancel_order"
        elif is_refuse(raw):
            intent = "refuse"
        elif is_contact_later(raw) and day is None and slot is None:
            intent = "contact_later"
        elif day is not None or slot is not None:
            intent = "slot"
        elif folded in YES:
            intent = "confirm_yes"
        elif folded in NO:
            intent = "confirm_no"
        elif is_available(raw):
            intent = "available_yes"
        else:
            intent = "unclear"

        confidence = CONFIDENCE_BY_INTENT.get(intent, 0.5)
        if intent == "slot" and (day is None or slot is None):
            confidence = 0.72
        if intent == "address" and not (address or {}).get("pincode"):
            confidence = 0.74

        return Understanding(
            language=language,  # type: ignore[arg-type]
            language_confident=confident,
            intent=intent,  # type: ignore[arg-type]
            confidence=confidence,
            day_offset=day,
            slot=slot,  # type: ignore[arg-type]
            line1=(address or {}).get("line1"),
            landmark=(address or {}).get("landmark"),
            pincode=corrected or (address or {}).get("pincode"),
            reason=extract_reason(raw),
            preference=extract_preference(raw),
            needs_escalation=intent in {"abusive", "unclear"} and confidence < 0.5,
            provider=self.name,
            model=self.model,
        )
