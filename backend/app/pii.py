"""Redact personal data (phones, emails, IDs, addresses) before logs or LLM prompts."""

import re

PHONE_RE = re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)")
EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w.-]+\.\w+\b")
AADHAAR_RE = re.compile(r"\b\d{4}\s?\d{4}\s?\d{4}\b")
PAN_RE = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
ADDRESS_SEGMENT_RE = re.compile(
    r"\b(?:flat|house|plot|door|apt|apartment|h\.?\s*no\.?|bldg|building|sector|lane|street|road|cross)\b[^.\n]{3,80}",
    re.I,
)
PIN_RE = re.compile(r"(?<!\d)[1-9]\d{5}(?!\d)")


def redact(text: str | None) -> str:
    """Mask phone numbers, emails, Aadhaar-like IDs, and PANs."""
    if not text:
        return ""
    cleaned = PHONE_RE.sub("[phone]", text)
    cleaned = EMAIL_RE.sub("[email]", cleaned)
    cleaned = AADHAAR_RE.sub("[id]", cleaned)
    cleaned = PAN_RE.sub("[pan]", cleaned)
    return cleaned


def redact_for_llm(text: str | None) -> str:
    """Stricter redaction for logs and third-party LLM prompts (also masks addresses & PINs)."""
    cleaned = redact(text)
    if not cleaned:
        return ""
    cleaned = ADDRESS_SEGMENT_RE.sub("[address]", cleaned)
    cleaned = PIN_RE.sub("[pincode]", cleaned)
    return cleaned


def mask_phone(phone: str | None) -> str:
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) < 4:
        return "—"
    return f"{digits[:2]}XXXXXX{digits[-2:]}"


def mask_address(line1: str | None, city: str | None = "", pincode: str | None = "") -> str:
    """Return a non-sensitive summary suitable for logs or public previews."""
    city_part = (city or "").strip()
    pin_part = (pincode or "").strip()
    masked_pin = f"{pin_part[:2]}XXXX" if len(pin_part) == 6 else ""
    if not line1 and not city_part:
        return "—"
    parts = ["[masked address]"]
    if city_part:
        parts.append(city_part)
    if masked_pin:
        parts.append(masked_pin)
    return ", ".join(parts)
