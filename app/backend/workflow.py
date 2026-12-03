"""Question workflow. The HTTP layer owns every step that is not a model task."""

from __future__ import annotations

import time
import uuid
from datetime import datetime
from decimal import Decimal

from checks import apply_claim_failures, citation_check, claim_check, route
from logutil import prompt_trace, question_log
from models import FR11_SENTENCE, SUPPORTED, UNSUPPORTED, interpret_classify, interpret_draft, miss_reason_set
from runners import TaskCall, default_runner
from search import approved_passages, public_hits
from store import EST, STORE, QuestionRecord

_runner = None
COST_CAP = Decimal("0.20")


def set_runner(runner) -> None:
    global _runner
    _runner = runner


def get_runner():
    if _runner is not None:
        return _runner
    return default_runner()


def _money(value: Decimal) -> str:
    return format(value, "f")


def _cost(record: QuestionRecord) -> Decimal:
    return Decimal(record.recorded_cost)


def _add_cost(record: QuestionRecord, amount: Decimal) -> None:
    record.recorded_cost = _money(_cost(record) + amount)


def submit_question(
    question: str,
    question_id: str | None = None,
    now: datetime | None = None,
) -> tuple[int, dict]:
    started = time.perf_counter()
    moment = now or datetime.now(EST)
    if question_id is not None and question_id.strip() == "":
        return 400, {"error": "empty_id"}
    if question.strip() == "":
        return 400, {"error": "empty_question"}
    chosen = question_id.strip() if question_id else ""
    if chosen and STORE.get(chosen) is not None:
        return 400, {"error": "duplicate_question_id"}

    assigned = chosen or ("q-" + uuid.uuid4().hex[:12])
    daily_count, exceeded = STORE.note_submit(moment)
    record = QuestionRecord(
        question_id=assigned,
        question=question,
        daily_count=daily_count,
        exceeded_200=exceeded,
        day=STORE.day,
        steps=["submit"],
    )
    STORE.save(record)
    try:
        _run_model_steps(record)
    except Exception:
        _technical(record)
    apply_elapsed(record, int((time.perf_counter() - started) * 1000))
    STORE.save(record)
    question_log(record.trace())
    return 200, customer_body(record)


def _run_model_steps(record: QuestionRecord) -> None:
    hits = public_hits(record.question)
    passages = approved_passages(record.question)
    prompt_trace(
        record.question_id,
        "classify",
        {"question": record.question, "search_hits": hits},
    )
    classify_call = get_runner().classify(record.question_id, record.question)
    _apply_classify(record, classify_call)
    if record.failure_identity == "technical_failure":
        return
    if record.failure_identity == "provider_timeout":
        _open_timeout(record, draft_body="")
        return
    if _cost(record) >= COST_CAP:
        _technical(record)
        return

    record.steps.append("source_references")
    prompt_trace(
        record.question_id,
        "draft",
        {
            "question": record.question,
            "reason_set": list(record.reason_set),
            "passages": passages,
        },
    )
    draft_call = get_runner().draft(
        record.question_id,
        record.question,
        list(record.reason_set),
        passages,
    )
    if not draft_call.started:
        _technical(record)
        return
    _apply_draft(record, draft_call)
    if record.failure_identity == "technical_failure":
        return
    if _cost(record) > COST_CAP:
        _technical(record)


def _apply_classify(record: QuestionRecord, call: TaskCall) -> None:
    _add_cost(record, call.cost_usd)
    record.steps.append("classification")
    if call.stop == "length":
        _technical(record)
        return
    if call.stop == "timeout":
        record.failure_identity = "provider_timeout"
        record.reason_set = miss_reason_set(call.partial_reasons)
        return
    if call.stop in ("error", "missing_tool", "retries_exhausted"):
        _technical(record)
        return
    parsed, partial = interpret_classify(call.parsed if call.parsed is not None else call.raw)
    for item in call.partial_reasons:
        if item not in partial:
            partial.append(item)
    if parsed is None:
        record.reason_set = miss_reason_set(partial)
        return
    record.reason_set = parsed


def _apply_draft(record: QuestionRecord, call: TaskCall) -> None:
    _add_cost(record, call.cost_usd)
    record.steps.append("draft")
    if call.stop == "length":
        _technical(record)
        return
    if call.stop == "timeout":
        record.failure_identity = "provider_timeout"
        record.reason_set = miss_reason_set(record.reason_set)
        _open_timeout(record, draft_body=call.raw or "")
        return
    if call.stop in ("error", "missing_tool", "retries_exhausted"):
        _technical(record)
        return
    if _cost(record) > COST_CAP:
        _technical(record)
        return
    parsed = interpret_draft(call.parsed if call.parsed is not None else call.raw)
    if parsed is None:
        record.reason_set = [item for item in record.reason_set if item != SUPPORTED]
        if UNSUPPORTED not in record.reason_set:
            record.reason_set.append(UNSUPPORTED)
        record.source_refs = []
        record.claim_results = []
        record.draft_body = call.raw or ""
        _open_gate(record)
        return

    record.draft_body = parsed.answer
    record.source_refs = list(parsed.source_refs)
    citations = citation_check(record.source_refs)
    record.citation_check = citations
    results = claim_check(parsed)
    record.claim_results = results
    if not citations["passed"]:
        _technical(record)
        return
    record.reason_set = apply_claim_failures(record.reason_set, results)
    disposition, open_item = route(record.reason_set, True)
    if open_item:
        _open_gate(record)
        return
    record.disposition = disposition
    record.has_approval_item = False
    record.steps.append("disposition")


def _open_gate(record: QuestionRecord) -> None:
    record.disposition = "waiting"
    record.has_approval_item = True
    record.approved = False
    record.steps.append("disposition")


def _open_timeout(record: QuestionRecord, draft_body: str) -> None:
    if "unsupported" not in record.reason_set:
        record.reason_set = miss_reason_set(record.reason_set)
    try:
        if getattr(STORE, "fail_item", False):
            raise RuntimeError("approval item")
        record.draft_body = draft_body
        record.disposition = "waiting"
        record.failure_identity = "provider_timeout"
        record.has_approval_item = True
        record.approved = False
        record.steps.append("disposition")
    except Exception:
        _technical(record)


def _technical(record: QuestionRecord) -> None:
    record.failure_identity = "technical_failure"
    record.disposition = "technical_issue"
    record.has_approval_item = False
    record.approved = False
    if "disposition" not in record.steps:
        record.steps.append("disposition")


def apply_elapsed(record: QuestionRecord, elapsed_ms: int) -> None:
    record.elapsed_ms = elapsed_ms
    if record.disposition in ("supported", "waiting") and elapsed_ms > 5000:
        record.performance_miss = True


def customer_body(record: QuestionRecord, *, found: bool | None = None) -> dict:
    body: dict = {
        "question_id": record.question_id,
        "disposition": record.disposition,
        "reason_set": list(record.reason_set),
        "recorded_cost": float(Decimal(record.recorded_cost)),
        "elapsed_ms": record.elapsed_ms,
        "performance_miss": record.performance_miss,
        "daily_count": record.daily_count,
        "steps": list(record.steps),
    }
    if found is not None:
        body["found"] = found
    if record.exceeded_200:
        body["exceeded_200"] = True
    if record.failure_identity:
        body["failure_identity"] = record.failure_identity
    if record.citation_check is not None:
        body["citation_check"] = record.citation_check
    if record.claim_results is not None:
        body["claim_results"] = record.claim_results
    if record.sender:
        body["sender"] = record.sender
    if record.disposition == "supported":
        body["answer"] = record.draft_body or ""
        body["source_refs"] = list(record.source_refs)
    elif record.disposition == "waiting":
        body["source_refs"] = list(record.source_refs)
    elif record.disposition == "technical_issue":
        body["message"] = FR11_SENTENCE
        body["source_refs"] = list(record.source_refs)
    return body


def read_question(question_id: str) -> tuple[int, dict]:
    if question_id.strip() == "":
        return 400, {"error": "empty_id"}
    record = STORE.get(question_id)
    if record is None or record.disposition is None:
        return 200, {"found": False, "question_id": question_id}
    return 200, customer_body(record, found=True)


def open_item(question_id: str) -> tuple[int, dict]:
    if question_id.strip() == "":
        return 400, {"error": "empty_id"}
    record = STORE.get(question_id)
    if record is None or not record.has_approval_item or record.approved:
        return 200, {"found": False, "question_id": question_id}
    return 200, {
        "found": True,
        "question_id": record.question_id,
        "question": record.question,
        "draft": record.draft_body or "",
        "source_refs": list(record.source_refs),
    }


def replace_draft(question_id: str, replacement: str) -> tuple[int, dict]:
    if question_id.strip() == "":
        return 400, {"error": "empty_id"}
    record = STORE.get(question_id)
    if record is None or record.approved or not record.has_approval_item or record.disposition != "waiting":
        return 400, {"error": "not_open"}
    stored_reasons = list(record.reason_set)
    stored_refs = list(record.source_refs)
    text = replacement.strip()
    if text == "":
        return 400, {"error": "empty_replacement"}
    record.draft_body = text
    record.reason_set = stored_reasons
    record.source_refs = stored_refs
    record.disposition = "waiting"
    STORE.save(record)
    return 200, {
        "ok": True,
        "question_id": record.question_id,
        "draft": record.draft_body,
        "source_refs": list(record.source_refs),
    }


def record_approval(question_id: str) -> tuple[int, dict]:
    if question_id.strip() == "":
        return 400, {"error": "empty_id"}
    record = STORE.get(question_id)
    if record is None:
        return 400, {"error": "not_open"}
    if record.approved:
        return 400, {"error": "already_approved"}
    if not record.has_approval_item or record.disposition != "waiting":
        return 400, {"error": "not_open"}
    if not (record.draft_body or "").strip():
        return 400, {"error": "empty_body"}
    record.approved = True
    record.sender = "representative"
    record.disposition = "supported"
    record.has_approval_item = False
    STORE.save(record)
    question_log(record.trace())
    return 200, {
        "ok": True,
        "question_id": record.question_id,
        "draft": record.draft_body,
        "source_refs": list(record.source_refs),
        "sender": record.sender,
    }
