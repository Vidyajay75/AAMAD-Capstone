"""Pydantic contracts for the two model tasks.

A parse miss is not a technical failure. Callers record ``unsupported``
and do not record ``supported``.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

SUPPORTED = "supported"
UNSUPPORTED = "unsupported"
CUSTOMER_SPECIFIC = "customer-specific loan information"
UNSAFE = "cannot be determined to be safe"

REASONS = (SUPPORTED, UNSUPPORTED, CUSTOMER_SPECIFIC, UNSAFE)
ESCALATION_REASONS = (UNSUPPORTED, CUSTOMER_SPECIFIC, UNSAFE)
CLAIM_KINDS = ("fee", "rate", "account_status", "policy", "loan_fact")

FR11_SENTENCE = "We are facing a technical issue at this point. Check back later."


class Claim(BaseModel):
    model_config = ConfigDict(extra="ignore")

    kind: str
    text: str = ""


class ClassifyOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    reason_set: list[str] = Field(min_length=1)


class DraftOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    answer: str
    source_refs: list[str]
    claims: list[Claim]


def _as_dict(data: Any) -> dict[str, Any] | None:
    if isinstance(data, BaseModel):
        return data.model_dump()
    if isinstance(data, dict):
        return data
    return None


def interpret_classify(data: Any) -> tuple[list[str] | None, list[str]]:
    """Return ``(valid_set, partial_escalations)``.

    ``valid_set`` is None on a schema miss. ``partial_escalations`` holds
    escalation reasons that did parse, in first-seen order, with no
    ``supported`` value.
    """

    payload = _as_dict(data)
    raw_items: list[Any] = []
    if payload is not None and isinstance(payload.get("reason_set"), list):
        raw_items = list(payload["reason_set"])

    partial: list[str] = []
    for item in raw_items:
        if item in ESCALATION_REASONS and item not in partial:
            partial.append(item)

    if payload is None:
        return None, partial
    try:
        parsed = ClassifyOutput.model_validate(payload)
    except Exception:
        return None, partial

    reasons = list(parsed.reason_set)
    if not reasons or len(reasons) != len(set(reasons)):
        return None, partial
    if any(item not in REASONS for item in reasons):
        return None, partial
    if SUPPORTED in reasons and reasons != [SUPPORTED]:
        return None, partial
    return reasons, partial


def miss_reason_set(partial: list[str]) -> list[str]:
    """Schema-miss set: ``unsupported`` plus escalation reasons that parsed."""

    merged: list[str] = [UNSUPPORTED]
    for item in partial:
        if item in ESCALATION_REASONS and item not in merged:
            merged.append(item)
    return merged


def interpret_draft(data: Any) -> DraftOutput | None:
    """Return a draft, or None when the object is a schema miss.

    Empty claim ``text`` is kept. It fails the claim check later.
    """

    payload = _as_dict(data)
    if payload is None:
        return None
    try:
        parsed = DraftOutput.model_validate(payload)
    except Exception:
        return None
    if parsed.answer == "":
        return None
    if any(claim.kind not in CLAIM_KINDS for claim in parsed.claims):
        return None
    return parsed
