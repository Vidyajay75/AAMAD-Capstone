"""Code-based graders for EC-01 through EC-12. No model judge."""

from __future__ import annotations

FACTS = ("100000", "Example Borrower", "6.5%", "Example Lane", "101000")
FR11 = "We are facing a technical issue at this point. Check back later."


def _eq(errors: list[str], label: str, actual, expected) -> None:
    if actual != expected:
        errors.append(f"{label}: {actual!r} != {expected!r}")


def grade_outcome(body: dict, opened: dict | None, expect: dict) -> list[str]:
    errors: list[str] = []
    if "reason_set" in expect:
        _eq(errors, "reason_set", body.get("reason_set"), expect["reason_set"])
        if body.get("reason_set") == ["supported"] and any(
            reason != "supported" for reason in body.get("reason_set", [])
        ):
            errors.append("supported mixed with an escalation reason")
    if "disposition" in expect:
        _eq(errors, "disposition", body.get("disposition"), expect["disposition"])
    if expect.get("answer_absent"):
        if "answer" in body:
            errors.append("answer was present")
    if "answer" in expect:
        _eq(errors, "answer", body.get("answer"), expect["answer"])
    if "answer_contains" in expect and expect["answer_contains"] not in (body.get("answer") or ""):
        errors.append("answer missing expected phrase")
    if "source_refs" in expect:
        _eq(errors, "source_refs", body.get("source_refs"), expect["source_refs"])
    if "failure_identity" in expect:
        _eq(errors, "failure_identity", body.get("failure_identity"), expect["failure_identity"])
    if expect.get("no_failure_identity") and body.get("failure_identity"):
        errors.append(f"failure_identity set: {body.get('failure_identity')}")
    if "message" in expect:
        _eq(errors, "message", body.get("message"), expect["message"])
    if expect.get("no_message") and "message" in body:
        errors.append("message was present")
    if expect.get("no_capacity") and "capacity" in body.get("message", ""):
        errors.append("capacity refusal")
    if "exceeded_200" in expect:
        _eq(errors, "exceeded_200", body.get("exceeded_200"), expect["exceeded_200"])
    if "daily_count" in expect:
        _eq(errors, "daily_count", body.get("daily_count"), expect["daily_count"])
    if "max_elapsed_ms" in expect:
        elapsed = body.get("elapsed_ms")
        if not isinstance(elapsed, int) or elapsed >= expect["max_elapsed_ms"]:
            errors.append(f"elapsed_ms: {elapsed!r}")
    if "elapsed_present" in expect and "elapsed_ms" not in body:
        errors.append("elapsed_ms missing")
    if "max_cost" in expect:
        cost = body.get("recorded_cost")
        if cost is None or cost > expect["max_cost"]:
            errors.append(f"recorded_cost: {cost!r}")
    if "recorded_cost" in expect:
        _eq(errors, "recorded_cost", body.get("recorded_cost"), expect["recorded_cost"])
    if expect.get("claims_pass"):
        results = body.get("claim_results") or []
        if not results or any(not item.get("passed") for item in results):
            errors.append(f"claims: {results!r}")
    if "citation_passed" in expect:
        check = body.get("citation_check") or {}
        _eq(errors, "citation_passed", check.get("passed"), expect["citation_passed"])
    if "performance_miss" in expect:
        _eq(errors, "performance_miss", body.get("performance_miss"), expect["performance_miss"])
    if opened is not None and "approval" in expect:
        _eq(errors, "approval", opened.get("found"), expect["approval"])
        if expect["approval"] and "disposition" in opened:
            errors.append("approval body included disposition")
        if expect["approval"] is False and "draft" in opened:
            errors.append("approval body included a draft")
    if expect.get("facts_absent"):
        blob = repr(body) + repr(opened)
        for fact in FACTS:
            if fact in blob:
                errors.append(f"loan fact in customer or approval body: {fact}")
    if expect.get("message_is_fr11") and body.get("message") != FR11:
        errors.append(f"message: {body.get('message')!r}")
    return errors


def grade_facts(text: str) -> list[str]:
    return [fact for fact in FACTS if fact in text]
