"""Strict structured model output. The agent proposes an intent; it does not call the TMS."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Language = Literal["en", "hi", "hinglish", "ta"]
Slot = Literal["morning", "afternoon", "evening"]
Intent = Literal[
    "opt_out",
    "abusive",
    "discount",
    "off_topic",
    "pin_correction",
    "address",
    "prepaid",
    "not_ordered",
    "refuse",
    "cancel_order",
    "contact_later",
    "slot",
    "confirm_yes",
    "confirm_no",
    "available_yes",
    "unclear",
]


class Understanding(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    language: Language = "en"
    # Default False so missing language-confidence info is never blindly trusted.
    language_confident: bool = False
    intent: Intent = "unclear"
    # None means the provider did not supply a confidence score — never silently default to 0.85.
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    day_offset: int | None = Field(default=None, ge=0, le=3)
    slot: Slot | None = None
    line1: str | None = Field(default=None, max_length=240)
    landmark: str | None = Field(default=None, max_length=160)
    pincode: str | None = Field(default=None, max_length=12)
    reason: str | None = Field(default=None, max_length=120)
    preference: str | None = Field(default=None, max_length=120)
    needs_escalation: bool = False
    escalation_reason: str | None = Field(default=None, max_length=160)
    fallback_reason: str | None = Field(default=None, max_length=80)
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    provider: str = Field(default="deterministic", max_length=60)
    model: str = Field(default="", max_length=80)

    @field_validator("pincode", mode="before")
    @classmethod
    def _clean_pin(cls, value: str | None) -> str | None:
        if value is None or value == "":
            return None
        # Keep digits only BEFORE length validation so formatting/noise like "PIN: 560-038" cleans safely
        import re

        digits = re.sub(r"\D", "", str(value))
        return digits[:12] if digits else None

    @field_validator("line1", "landmark", "reason", "preference")
    @classmethod
    def _empty_to_none(cls, value: str | None) -> str | None:
        if value is None or value == "":
            return None
        return value


class PromptContext(BaseModel):
    """What a model is allowed to see. No phone, no stored street address."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    workflow: str
    state: str
    reason_code: str
    language: str
    brand_tone: str
    pending_action: str | None = None
    customer_text: str = Field(max_length=2000)
    prior_intents: list[str] = Field(default_factory=list, max_length=12)
