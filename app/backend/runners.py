"""Stand-in and live runners for the two model tasks.

The stand-in does not read a hidden expected result. It searches the same
fixture tool the live task may call, then applies the closed reason rules
to those hits. Draft runs only when the workflow asks for it.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from decimal import Decimal

from models import CUSTOMER_SPECIFIC, SUPPORTED, UNSAFE, UNSUPPORTED, DraftOutput
from search import APPROVED_ARTICLE, search_hits

DEFINITION = re.compile(
    r"^\s*(what is|what does|what do|define|meaning of|explain)\b",
    re.IGNORECASE,
)
WRITTEN_LABELS = (
    "notice of error",
    "qualified written request",
    "request for information",
)
PERSONAL = ("my ", "this loan", "this account", "this borrower")
FACT_PHRASES = (
    "loan number",
    "borrower name",
    "property address",
    "balance",
    "interest rate",
    "payment amount",
    "monthly payment",
    "due date",
    "last payment",
    "escrow",
    "payoff",
    "delinquency",
    "account status",
)


@dataclass
class TaskCall:
    stop: str = "ok"
    parsed: object | None = None
    raw: str = ""
    cost_usd: Decimal = Decimal("0")
    partial_reasons: list[str] = field(default_factory=list)
    started: bool = True


def _needs_customer_fact(question: str) -> bool:
    text = question.casefold()
    if not any(cue in text for cue in PERSONAL):
        return False
    return any(fact in text for fact in FACT_PHRASES)


def _is_written_request(question: str) -> bool:
    if DEFINITION.match(question):
        return False
    text = question.casefold()
    return any(label in text for label in WRITTEN_LABELS)


def _conflicts(hits: list[dict]) -> bool:
    groups: dict[str, int] = {}
    for hit in hits:
        group = hit.get("conflict_group")
        if hit["type"] == APPROVED_ARTICLE and group:
            groups[group] = groups.get(group, 0) + 1
    return any(count >= 2 for count in groups.values())


class StandInRunner:
    """Deterministic stand-in. Reported cost stays at zero."""

    def classify(self, question_id: str, question: str) -> TaskCall:
        del question_id
        hits = search_hits(question)
        reasons: list[str] = []
        if _is_written_request(question) or _needs_customer_fact(question):
            reasons.append(CUSTOMER_SPECIFIC)
        if _conflicts(hits):
            reasons.append(UNSAFE)
        approved = [hit for hit in hits if hit["type"] == APPROVED_ARTICLE]
        if not reasons:
            reasons = [SUPPORTED] if approved else [UNSUPPORTED]
        return TaskCall(parsed={"reason_set": reasons})

    def draft(
        self,
        question_id: str,
        question: str,
        reason_set: list[str],
        passages: list[dict],
    ) -> TaskCall:
        del question_id, question
        if reason_set == [SUPPORTED] and passages:
            sentence = _first_sentence(passages[0]["passage"])
            draft = DraftOutput(
                answer=sentence,
                source_refs=[passages[0]["id"]],
                claims=[{"kind": "policy", "text": sentence}],
            )
            return TaskCall(parsed=draft.model_dump(), raw=draft.answer)
        if CUSTOMER_SPECIFIC in reason_set:
            answer = (
                "This question needs a fact about one loan, so it is not answered "
                "from the approved articles."
            )
            draft = DraftOutput(answer=answer, source_refs=[], claims=[])
            return TaskCall(parsed=draft.model_dump(), raw=answer)
        if passages:
            answer = "The approved articles in this library do not settle a single answer."
            draft = DraftOutput(
                answer=answer,
                source_refs=[item["id"] for item in passages],
                claims=[],
            )
            return TaskCall(parsed=draft.model_dump(), raw=answer)
        answer = "The approved library does not support an answer to this question."
        draft = DraftOutput(answer=answer, source_refs=[], claims=[])
        return TaskCall(parsed=draft.model_dump(), raw=answer)


def _first_sentence(passage: str) -> str:
    sentence = passage.split(". ")[0]
    if not sentence.endswith("."):
        sentence = sentence + "."
    return sentence


class ScriptedRunner:
    """Test double. ``draft`` is counted only when the workflow calls it."""

    def __init__(self, classify: TaskCall, draft: TaskCall | None = None) -> None:
        self._classify = classify
        self._draft = draft
        self.draft_calls = 0

    def classify(self, question_id: str, question: str) -> TaskCall:
        del question_id, question
        return self._classify

    def draft(
        self,
        question_id: str,
        question: str,
        reason_set: list[str],
        passages: list[dict],
    ) -> TaskCall:
        del question_id, question, reason_set, passages
        self.draft_calls += 1
        if self._draft is None:
            return TaskCall(started=False, stop="error")
        return self._draft


def resolve_mode() -> str:
    mode = os.environ.get("MSCS_MODEL_MODE", "").strip().lower()
    if mode in ("live", "stand-in"):
        return mode
    if os.environ.get("OPENAI_API_KEY", "").strip():
        return "live"
    return "stand-in"


def default_runner():
    if resolve_mode() == "live":
        from crew import LiveRunner

        return LiveRunner()
    return StandInRunner()
