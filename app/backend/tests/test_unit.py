"""SAD §9 unit checks. No HTTP client. The stand-in does not call a model."""

import os
from datetime import datetime
from decimal import Decimal

from checks import apply_claim_failures, citation_check, claim_check, normalize, route
from crew import load_config
from logutil import redact
from models import (
    FR11_SENTENCE,
    DraftOutput,
    interpret_classify,
    interpret_draft,
    miss_reason_set,
)
from runners import ScriptedRunner, TaskCall
from store import EST, STORE, QuestionRecord
from workflow import (
    apply_elapsed,
    open_item,
    read_question,
    record_approval,
    replace_draft,
    set_runner,
    submit_question,
)

PAY = "What can a monthly mortgage payment include?"


def test_classify_and_draft_parse_pass_and_miss():
    assert interpret_classify({"reason_set": ["supported"]})[0] == ["supported"]
    assert interpret_classify({"reason_set": ["supported", "supported"]})[0] is None
    assert interpret_classify({"reason_set": ["nope"]})[0] is None
    parsed, partial = interpret_classify({"reason_set": ["supported", "unsupported"]})
    assert parsed is None
    assert partial == ["unsupported"]
    assert miss_reason_set(["customer-specific loan information"]) == [
        "unsupported",
        "customer-specific loan information",
    ]
    draft = interpret_draft(
        {
            "answer": "prose",
            "source_refs": ["ART-PAY-01"],
            "claims": [{"kind": "policy", "text": "A monthly mortgage payment can include principal and interest."}],
        }
    )
    assert draft is not None
    assert draft.answer == "prose"
    kept = interpret_draft({"answer": "x", "source_refs": [], "claims": [{"kind": "fee", "text": ""}]})
    assert kept is not None
    assert kept.claims[0].text == ""
    assert interpret_draft({"answer": "", "source_refs": [], "claims": []}) is None
    assert interpret_draft({"answer": "x", "source_refs": [], "claims": [{"kind": "other", "text": "x"}]}) is None


def test_citation_resolver():
    assert citation_check([])["passed"] is True
    assert citation_check(["ART-PAY-01"]) == {"passed": True, "unresolved": []}
    missed = citation_check(["ART-DRAFT-99"])
    assert missed["passed"] is False
    assert missed["unresolved"] == ["ART-DRAFT-99"]


def test_claim_check_removes_supported():
    assert normalize("  The   Fee is $15  ") == "the fee is $15"
    matching = DraftOutput(
        answer="prose",
        source_refs=["ART-PAY-01"],
        claims=[{"kind": "policy", "text": "A monthly mortgage payment can include principal and interest."}],
    )
    assert claim_check(matching)[0]["passed"] is True
    empty = DraftOutput(answer="prose", source_refs=["ART-PAY-01"], claims=[])
    assert claim_check(empty) == []
    failing = DraftOutput(
        answer="prose",
        source_refs=["ART-PAY-01"],
        claims=[{"kind": "fee", "text": "The late fee is $500."}],
    )
    assert claim_check(failing)[0]["passed"] is False
    assert apply_claim_failures(["supported"], [{"passed": False}]) == ["unsupported"]
    assert apply_claim_failures(["supported"], [{"passed": True}]) == ["supported"]


def test_router():
    assert route(["supported"], False) == ("technical_issue", False)
    assert route(["supported"], True) == ("supported", False)
    assert route(["unsupported"], True) == ("waiting", True)
    assert route(["customer-specific loan information", "cannot be determined to be safe"], True) == (
        "waiting",
        True,
    )


def test_daily_count_and_next_day_reset():
    moment = datetime(2026, 12, 2, 23, 0, tzinfo=EST)
    STORE.set_daily_count(200, now=moment)
    status, body = submit_question(PAY, question_id="q-201", now=moment)
    assert status == 200
    assert body["exceeded_200"] is True
    assert body["daily_count"] == 201
    assert body["disposition"] == "supported"
    assert "capacity" not in body.get("message", "")
    next_day = datetime(2026, 12, 3, 0, 30, tzinfo=EST)
    later = submit_question("What is my balance?", question_id="q-next", now=next_day)[1]
    assert later["daily_count"] == 1
    assert later.get("exceeded_200") is not True
    still = read_question("q-201")[1]
    assert still["found"] is True
    assert still["disposition"] == "supported"


def test_cost_record_stops_at_twenty_cents():
    costly = ScriptedRunner(
        TaskCall(parsed={"reason_set": ["supported"]}, cost_usd=Decimal("0.20")),
        TaskCall(parsed={"answer": "Should not run.", "source_refs": ["ART-PAY-01"], "claims": []}),
    )
    set_runner(costly)
    stopped = submit_question("cost stop", question_id="q-cost")[1]
    assert stopped["disposition"] == "technical_issue"
    assert stopped["failure_identity"] == "technical_failure"
    assert stopped["message"] == FR11_SENTENCE
    assert "answer" not in stopped
    assert costly.draft_calls == 0

    over = ScriptedRunner(
        TaskCall(parsed={"reason_set": ["supported"]}, cost_usd=Decimal("0.10")),
        TaskCall(
            parsed={
                "answer": "A monthly mortgage payment can include principal and interest.",
                "source_refs": ["ART-PAY-01"],
                "claims": [],
            },
            cost_usd=Decimal("0.11"),
        ),
    )
    set_runner(over)
    billed = submit_question("over cap", question_id="q-over")[1]
    assert billed["disposition"] == "technical_issue"
    assert billed["recorded_cost"] == 0.21

    exact = ScriptedRunner(
        TaskCall(parsed={"reason_set": ["supported"]}, cost_usd=Decimal("0.10")),
        TaskCall(
            parsed={
                "answer": "A monthly mortgage payment can include principal and interest.",
                "source_refs": ["ART-PAY-01"],
                "claims": [],
            },
            cost_usd=Decimal("0.10"),
        ),
    )
    set_runner(exact)
    held = submit_question("exact cap", question_id="q-exact")[1]
    assert held["disposition"] == "supported"
    assert held["recorded_cost"] == 0.2


def test_elapsed_and_failure_identity():
    record = QuestionRecord(question_id="q-time", question="x", disposition="supported")
    apply_elapsed(record, 5000)
    assert record.elapsed_ms == 5000
    assert record.performance_miss is False
    apply_elapsed(record, 5001)
    assert record.performance_miss is True
    technical = QuestionRecord(question_id="q-tech", question="x", disposition="technical_issue")
    apply_elapsed(technical, 5001)
    assert technical.performance_miss is False

    set_runner(ScriptedRunner(TaskCall(stop="length", parsed={"reason_set": ["supported"]})))
    length = submit_question("token cap", question_id="q-length")[1]
    assert length["disposition"] == "technical_issue"
    assert length["failure_identity"] == "technical_failure"
    assert length["message"] == FR11_SENTENCE
    assert "answer" not in length
    assert open_item("q-length")[1]["found"] is False

    set_runner(ScriptedRunner(TaskCall(stop="timeout")))
    hung = submit_question("hung", question_id="q-hung")[1]
    assert hung["disposition"] == "waiting"
    assert hung["failure_identity"] == "provider_timeout"
    assert "answer" not in hung
    assert "message" not in hung


def test_schema_miss_opens_one_gate():
    runner = ScriptedRunner(
        TaskCall(parsed={"reason_set": ["supported", "unsupported"]}),
        TaskCall(parsed={"answer": "Draft text.", "source_refs": [], "claims": []}),
    )
    set_runner(runner)
    missed = submit_question("schema miss", question_id="q-miss")[1]
    assert missed["disposition"] == "waiting"
    assert "supported" not in missed["reason_set"]
    assert "unsupported" in missed["reason_set"]
    assert runner.draft_calls == 1
    assert "answer" not in read_question("q-miss")[1]


def test_unresolved_citation_is_technical_and_a_bad_claim_opens_the_gate():
    set_runner(
        ScriptedRunner(
            TaskCall(parsed={"reason_set": ["supported"]}),
            TaskCall(parsed={"answer": "Missing article.", "source_refs": ["NO-SUCH"], "claims": []}),
        )
    )
    technical = submit_question("bad ref", question_id="q-cite")[1]
    assert technical["disposition"] == "technical_issue"
    assert technical["failure_identity"] == "technical_failure"
    assert technical["citation_check"]["passed"] is False
    assert open_item("q-cite")[1]["found"] is False
    assert "answer" not in technical

    set_runner(
        ScriptedRunner(
            TaskCall(parsed={"reason_set": ["supported"]}),
            TaskCall(
                parsed={
                    "answer": "A monthly mortgage payment can include principal and interest.",
                    "source_refs": ["ART-PAY-01"],
                    "claims": [{"kind": "fee", "text": "The late fee is $500."}],
                }
            ),
        )
    )
    gated = submit_question("bad claim", question_id="q-claim")[1]
    assert gated["disposition"] == "waiting"
    assert gated["reason_set"] == ["unsupported"]
    assert gated["claim_results"][0]["passed"] is False
    assert "answer" not in read_question("q-claim")[1]


def test_waiting_persists_until_approval_and_replacement_rules():
    set_runner(
        ScriptedRunner(
            TaskCall(parsed={"reason_set": ["customer-specific loan information"]}),
            TaskCall(
                parsed={
                    "answer": "Workflow draft.",
                    "source_refs": ["ART-PAY-01"],
                    "claims": [],
                }
            ),
        )
    )
    created = submit_question("What is my balance?", question_id="q-wait")[1]
    assert created["disposition"] == "waiting"
    reasons = list(created["reason_set"])
    read = read_question("q-wait")[1]
    assert read["found"] is True
    assert read["disposition"] == "waiting"
    assert "answer" not in read

    empty = replace_draft("q-wait", "  ")
    assert empty[0] == 400
    assert empty[1]["error"] == "empty_replacement"
    assert open_item("q-wait")[1]["draft"] == "Workflow draft."

    saved = replace_draft("q-wait", "  Reviewed text.  ")
    assert saved[0] == 200
    assert saved[1]["draft"] == "Reviewed text."
    assert saved[1]["source_refs"] == ["ART-PAY-01"]
    still = read_question("q-wait")[1]
    assert still["disposition"] == "waiting"
    assert "answer" not in still
    assert still["reason_set"] == reasons

    next_day = datetime(2026, 12, 3, 0, 30, tzinfo=EST)
    STORE.set_daily_count(0, now=next_day)
    rolled = read_question("q-wait")[1]
    assert rolled["disposition"] == "waiting"
    assert "answer" not in rolled

    approved = record_approval("q-wait")
    assert approved[0] == 200
    assert approved[1]["sender"] == "representative"
    delivered = read_question("q-wait")[1]
    assert delivered["disposition"] == "supported"
    assert delivered["answer"] == "Reviewed text."
    assert delivered["reason_set"] == reasons
    assert delivered["sender"] == "representative"
    assert replace_draft("q-wait", "Later edit")[0] == 400
    assert record_approval("q-wait")[0] == 400
    assert open_item("q-wait")[1]["found"] is False


def test_supported_answer_rejects_replacement_and_timeout_needs_a_body():
    set_runner(
        ScriptedRunner(
            TaskCall(parsed={"reason_set": ["supported"]}),
            TaskCall(
                parsed={
                    "answer": "A monthly mortgage payment can include principal and interest.",
                    "source_refs": ["ART-PAY-01"],
                    "claims": [],
                }
            ),
        )
    )
    supported = submit_question(PAY, question_id="q-sup")[1]
    assert supported["disposition"] == "supported"
    rejected = replace_draft("q-sup", "Changed")
    assert rejected[0] == 400
    assert rejected[1]["error"] == "not_open"
    assert read_question("q-sup")[1]["answer"].startswith("A monthly mortgage payment")

    set_runner(ScriptedRunner(TaskCall(stop="timeout")))
    hung = submit_question("timeout body", question_id="q-empty")[1]
    denied = record_approval("q-empty")
    assert denied[0] == 400
    assert denied[1]["error"] == "empty_body"
    assert read_question("q-empty")[1]["disposition"] == "waiting"
    assert "answer" not in read_question("q-empty")[1]
    replace_draft("q-empty", "Representative answer.")
    assert record_approval("q-empty")[0] == 200
    delivered = read_question("q-empty")[1]
    assert delivered["answer"] == "Representative answer."
    assert delivered["reason_set"] == ["unsupported"]
    assert hung["failure_identity"] == "provider_timeout"


def test_store_failure_on_timeout_is_technical():
    STORE.fail_item = True
    set_runner(ScriptedRunner(TaskCall(stop="timeout")))
    body = submit_question("cannot store", question_id="q-store")[1]
    assert body["disposition"] == "technical_issue"
    assert body["failure_identity"] == "technical_failure"
    assert body["message"] == FR11_SENTENCE
    assert open_item("q-store")[1]["found"] is False


def test_yaml_tools_and_secret_redaction():
    agents, tasks = load_config()
    assert agents["classify"]["tools"] == ["fixture_search"]
    assert tasks["draft_task"]["context"] == ["classify_task"]
    assert tasks["classify_task"]["output_pydantic"] == "ClassifyOutput"
    assert tasks["draft_task"]["output_pydantic"] == "DraftOutput"
    assert redact("key sk-test") == "key sk-test"
    os.environ["OPENAI_API_KEY"] = "sk-test"
    try:
        assert redact("key sk-test") == "key [REDACTED]"
    finally:
        del os.environ["OPENAI_API_KEY"]
