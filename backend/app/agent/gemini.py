"""Gemini adapter isolated behind the same understand() interface as DeterministicNlu.

CRITICAL PRIVACY & ACCURACY ORDER:
1. Extract address fields (line1, landmark, pincode) and PIN corrections LOCALLY
   from the raw customer message so they are NEVER lost to redaction.
2. Redact phones, emails, Aadhaar/PAN IDs, street addresses, and 6-digit PINs
   BEFORE sending any text to the third-party Gemini API.
3. Validate Gemini's JSON strictly via Pydantic (no silent 0.85 confidence default).
4. Merge the locally extracted address/PIN fields back into the validated result.
5. Automatically fall back to DeterministicNlu on timeout, quota, key, or schema failure.
"""

from __future__ import annotations

import asyncio
import json
import logging

from pydantic import ValidationError

from app.agent.nlu import parse_address, pin_correction
from app.agent.prompts import EXTRACT_PROMPT, INTENT_PROMPT, LANGUAGE_PROMPT, REPLY_PROMPT, SYSTEM_PROMPT
from app.agent.schemas import Understanding
from app.pii import redact_for_llm

logger = logging.getLogger("dellivery.llm")


class GeminiNlu:
    name = "gemini"

    def __init__(self, api_key: str, model: str, timeout_seconds: float = 12.0):
        self.api_key = api_key
        self.model = model
        self.timeout_seconds = timeout_seconds
        self._client = None

    def _get_client(self):
        if self._client is None:
            from google import genai

            self._client = genai.Client(api_key=self.api_key)
        return self._client

    async def understand(self, text: str, context: dict | None = None) -> Understanding:
        raw_text = text or ""
        # Step 1: Extract address & PIN locally BEFORE redaction (raw PII never leaves host).
        local_addr = parse_address(raw_text) or {}
        local_pin = pin_correction(raw_text)

        # Step 2: Strict PII redaction before calling Gemini.
        safe_text = redact_for_llm(raw_text)
        context = context or {}
        prompt = "\n".join(
            [
                SYSTEM_PROMPT,
                LANGUAGE_PROMPT,
                INTENT_PROMPT,
                EXTRACT_PROMPT,
                REPLY_PROMPT,
                f"workflow={context.get('workflow')}",
                f"state={context.get('state')}",
                f"reason_code={context.get('reason_code')}",
                f"brand_tone={context.get('brand_tone')}",
                f"pending_action={context.get('pending_action')}",
                f"prior_intents={context.get('prior_intents')}",
                f"local_address_detected={bool(local_addr.get('line1') or local_addr.get('landmark'))}",
                f"local_pincode_detected={bool(local_pin or local_addr.get('pincode'))}",
                "<customer_message>",
                safe_text,
                "</customer_message>",
            ]
        )
        client = self._get_client()
        response = await asyncio.wait_for(
            client.aio.models.generate_content(
                model=self.model,
                contents=prompt,
                config={"response_mime_type": "application/json", "temperature": 0},
            ),
            timeout=self.timeout_seconds,
        )
        raw = response.text or "{}"
        try:
            payload = json.loads(raw)
            parsed = Understanding.model_validate(payload)
        except (json.JSONDecodeError, ValidationError) as exc:
            logger.warning("gemini_invalid_json model=%s", self.model)
            raise ValueError("invalid model json") from exc

        # Step 3: Restore locally extracted address/PIN fields so redaction never drops data.
        if local_addr.get("line1") and not parsed.line1:
            parsed.line1 = local_addr["line1"]
        if local_addr.get("landmark") and not parsed.landmark:
            parsed.landmark = local_addr["landmark"]
        if (local_pin or local_addr.get("pincode")) and not parsed.pincode:
            parsed.pincode = local_pin or local_addr.get("pincode")
        # If local parser detected a valid address/PIN correction and model left intent unclear, promote it.
        if parsed.intent == "unclear":
            if local_pin:
                parsed.intent = "pin_correction"
            elif local_addr.get("line1") or local_addr.get("landmark"):
                parsed.intent = "address"

        usage = getattr(response, "usage_metadata", None)
        parsed.provider = self.name
        parsed.model = self.model
        parsed.input_tokens = int(getattr(usage, "prompt_token_count", 0) or 0)
        parsed.output_tokens = int(getattr(usage, "candidates_token_count", 0) or 0)
        return parsed


class FallbackNlu:
    """Try primary LLM, then deterministic parser. Business rules still enforce safety."""

    def __init__(self, primary, fallback):
        self.primary = primary
        self.fallback = fallback
        self.name = getattr(primary, "name", "fallback")
        self.model = getattr(primary, "model", "")

    async def understand(self, text: str, context: dict | None = None) -> Understanding:
        try:
            return await self.primary.understand(text, context)
        except Exception as exc:
            reason = type(exc).__name__
            logger.warning("llm_fallback provider=%s reason=%s", self.name, reason)
            understood = await self.fallback.understand(text, context)
            understood.provider = f"{self.name}-fallback"
            understood.fallback_reason = reason
            return understood
