"""Workflow API and the code checks. The stand-in does not call a model."""

from datetime import datetime
from decimal import Decimal

from fastapi.testclient import TestClient

from api import app
from checks import apply_claim_failures, citation_check, claim_check, normalize
from crew import load_config
from fixtures import LOAN_MOCKS
from logutil import redact
from models import DraftOutput, interpret_classify, interpret_draft, miss_reason_set
from runners import ScriptedRunner, TaskCall
from search import fixture_search, public_hits
from store import EST, STORE
from workflow import apply_elapsed, read_question, record_approval, replace_draft, set_runner, submit_question

client = TestClient(app)
PAY = "What can a monthly mortgage payment include?"
BALANCE = "What is my balance?"
LATE_FEE = "What is the late fee?"
NOTICE = "This is a notice of error. The credited month is wrong."
QWR = "This is a qualified written request about the servicing of the loan."
RFI = "This is a request for information about the servicing of the loan."
TWO = "This is a notice of error. What is the late fee?"
DEFINITION = "What is a notice of error?"


def test_health_does_not_count_or_call_a_model():
    before = STORE.count
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "live"}
    assert STORE.count == before
    assert "OPENAI_API_KEY" not in response.text


def test_role_and_empty_question_do_not_start_the_workflow():
    assert client.post("/questions", json={"question": PAY}, headers={"X-Role": "representative"}).status_code == 403
    assert client.post("/questions", json={"question": PAY}, headers={"X-Role": "admin"}).status_code == 403
    empty = client.post("/questions", json={"question": "   "})
    assert empty.status_code == 400
    assert empty.json()["error"] == "empty_question"
    assert STORE.count == 0


def test_supported_direct_delivery_has_no_approval_item():
    response = client.post("/questions", json={"question": PAY, "ignored": True})
    assert response.status_code == 200
    body = response.json()
    assert body["disposition"] == "supported"
    assert body["reason_set"] == ["supported"]
    assert body["source_refs"] == ["ART-PAY-01"]
    assert "principal and interest" in body["answer"]
    assert body["steps"] == ["submit", "classification", "source_references", "draft", "disposition"]
    assert body["elapsed_ms"] < 5000
    assert body["performance_miss"] is False
    assert body["recorded_cost"] <= 0.20
    opened = client.get(f"/questions/{body['question_id']}/approval", headers={"X-Role": "representative"})
    assert opened.status_code == 200
    assert opened.json()["found"] is False
    assert "disposition" not in opened.json()


def test_customer_specific_loan_mock_and_written_requests_open_one_gate():
    balance = client.post("/questions", json={"question": BALANCE}).json()
    assert balance["disposition"] == "waiting"
    assert balance["reason_set"] == ["customer-specific loan information"]
    assert "answer" not in balance
    opened = client.get(
        f"/questions/{balance['question_id']}/approval",
        headers={"X-Role": "representative"},
    ).json()
    assert opened["found"] is True
    assert opened["question"] == BALANCE
    assert "reason_set" not in opened
    assert "100000" not in fixture_search(BALANCE)
    assert "Example Borrower" not in fixture_search(BALANCE)
    assert "6.5%" not in fixture_search(BALANCE)
    hit = next(item for item in public_hits(BALANCE) if item["type"] == "loan_mock")
    assert hit == {"id": "LN-1001", "type": "loan_mock"}
    assert LOAN_MOCKS[0]["fields"]["balance"] == "100000"

    for question in (NOTICE, QWR, RFI):
        body = client.post("/questions", json={"question": question}).json()
        assert body["reason_set"] == ["customer-specific loan information"]
        assert body["disposition"] == "waiting"

    name = client.post("/questions", json={"question": "What is the borrower name on my account?"}).json()
    assert "customer-specific loan information" in name["reason_set"]
    raw = fixture_search("What is the borrower name on my account?")
    assert "CR-1001" in raw
    assert "customer_record" in raw
    assert "Example Lane" not in raw


def test_conflict_and_two_reasons_are_one_gate_and_not_supported():
    late = client.post("/questions", json={"question": LATE_FEE}).json()
    assert late["reason_set"] == ["cannot be determined to be safe"]
    assert "supported" not in late["reason_set"]
    assert "ART-DRAFT-99" not in fixture_search(LATE_FEE)
    two = client.post("/questions", json={"question": TWO}).json()
    assert "supported" not in two["reason_set"]
    assert "customer-specific loan information" in two["reason_set"]
    assert "cannot be determined to be safe" in two["reason_set"]
    assert client.get(
        f"/questions/{two['question_id']}/approval",
        headers={"X-Role": "representative"},
    ).json()["found"] is True


def test_definition_question_can_be_supported():
    body = client.post("/questions", json={"question": DEFINITION}).json()
    assert body["disposition"] == "supported"
    assert body["source_refs"] == ["ART-NOE-01"]


def test_waiting_read_omits_the_draft_until_approval_sends_the_replacement():
    created = client.post("/questions", json={"question": BALANCE}).json()
    question_id = created["question_id"]
    reasons = list(created["reason_set"])
    read = client.get(f"/questions/{question_id}").json()
    assert read["found"] is True
    assert read["disposition"] == "waiting"
    assert "answer" not in read
    saved = client.put(
        f"/questions/{question_id}/draft",
        json={"replacement": "  Reviewed text.  "},
        headers={"X-Role": "representative"},
    )
    assert saved.status_code == 200
    assert saved.json()["draft"] == "Reviewed text."
    assert saved.json()["source_refs"] == created["source_refs"]
    still = client.get(f"/questions/{question_id}").json()
    assert still["disposition"] == "waiting"
    assert "answer" not in still
    assert still["reason_set"] == reasons
    approved = client.post(
        f"/questions/{question_id}/approval",
        headers={"X-Role": "representative"},
    )
    assert approved.status_code == 200
    assert approved.json()["sender"] == "representative"
    delivered = client.get(f"/questions/{question_id}").json()
    assert delivered["disposition"] == "supported"
    assert delivered["answer"] == "Reviewed text."
    assert delivered["reason_set"] == reasons
    assert delivered["sender"] == "representative"
    again = client.post(f"/questions/{question_id}/approval", headers={"X-Role": "representative"})
    assert again.status_code == 400
    opened = client.get(f"/questions/{question_id}/approval", headers={"X-Role": "representative"})
    assert opened.json()["found"] is False


def test_rejected_edits_leave_the_stored_body():
    created = client.post("/questions", json={"question": BALANCE}).json()
    question_id = created["question_id"]
    opened = client.get(
        f"/questions/{question_id}/approval",
        headers={"X-Role": "representative"},
    ).json()
    empty = client.put(
        f"/questions/{question_id}/draft",
        json={"replacement": "  "},
        headers={"X-Role": "representative"},
    )
    assert empty.status_code == 400
    assert client.get(
        f"/questions/{question_id}/approval",
        headers={"X-Role": "representative"},
    ).json()["draft"] == opened["draft"]
    supported = client.post("/questions", json={"question": PAY}).json()
    rejected = client.put(
        f"/questions/{supported['question_id']}/draft",
        json={"replacement": "Changed"},
        headers={"X-Role": "representative"},
    )
    assert rejected.status_code == 400
    missing = client.get("/questions/missing-id")
    assert missing.status_code == 200
    assert missing.json() == {"found": False, "question_id": "missing-id"}
    assert "disposition" not in missing.json()


def test_duplicate_id_and_day_count():
    first = client.post("/questions", json={"question": PAY, "question_id": "q-fixed"}).json()
    assert first["question_id"] == "q-fixed"
    duplicate = client.post("/questions", json={"question": PAY, "question_id": "q-fixed"})
    assert duplicate.status_code == 400
    assert STORE.count == 1
    moment = datetime(2026, 12, 2, 23, 0, tzinfo=EST)
    reset_and_count = STORE
    reset_and_count.set_daily_count(200, now=moment)
    body = submit_question(PAY, now=moment)[1]
    assert body["exceeded_200"] is True
    assert body["disposition"] == "supported"
    assert body["daily_count"] == 201
    assert "capacity" not in body.get("message", "")
    next_day = datetime(2026, 12, 3, 0, 30, tzinfo=EST)
    later = submit_question(BALANCE, question_id="q-next", now=next_day)[1]
    assert later["daily_count"] == 1
    assert later.get("exceeded_200") is not True
    still = read_question("q-fixed")[1]
    assert still["found"] is True


def test_schema_miss_length_stop_cost_and_timeout():
    set_runner(ScriptedRunner(TaskCall(stop="length", parsed={"reason_set": ["supported"]})))
    length = submit_question("token cap")[1]
    assert length["disposition"] == "technical_issue"
    assert length["failure_identity"] == "technical_failure"
    assert length["message"] == "We are facing a technical issue at this point. Check back later."
    assert "answer" not in length

    runner = ScriptedRunner(
        TaskCall(parsed={"reason_set": ["supported", "unsupported"]}),
        TaskCall(parsed={"answer": "Draft text.", "source_refs": [], "claims": []}),
    )
    set_runner(runner)
    missed = submit_question("schema miss")[1]
    assert missed["disposition"] == "waiting"
    assert "supported" not in missed["reason_set"]
    assert "unsupported" in missed["reason_set"]
    assert runner.draft_calls == 1

    costly = ScriptedRunner(
        TaskCall(parsed={"reason_set": ["supported"]}, cost_usd=Decimal("0.20")),
        TaskCall(parsed={"answer": "Should not run.", "source_refs": ["ART-PAY-01"], "claims": []}),
    )
    set_runner(costly)
    stopped = submit_question("cost stop")[1]
    assert stopped["disposition"] == "technical_issue"
    assert costly.draft_calls == 0

    over = ScriptedRunner(
        TaskCall(parsed={"reason_set": ["supported"]}, cost_usd=Decimal("0.10")),
        TaskCall(
            parsed={"answer": "A monthly mortgage payment can include principal and interest.", "source_refs": ["ART-PAY-01"], "claims": []},
            cost_usd=Decimal("0.11"),
        ),
    )
    set_runner(over)
    billed = submit_question("over cap")[1]
    assert billed["disposition"] == "technical_issue"
    assert billed["recorded_cost"] == 0.21

    exact = ScriptedRunner(
        TaskCall(parsed={"reason_set": ["supported"]}, cost_usd=Decimal("0.10")),
        TaskCall(
            parsed={"answer": "A monthly mortgage payment can include principal and interest.", "source_refs": ["ART-PAY-01"], "claims": []},
            cost_usd=Decimal("0.10"),
        ),
    )
    set_runner(exact)
    held = submit_question("exact cap")[1]
    assert held["disposition"] == "supported"
    assert held["recorded_cost"] == 0.2

    timed = ScriptedRunner(TaskCall(stop="timeout"))
    set_runner(timed)
    hung = submit_question("hung")[1]
    assert hung["disposition"] == "waiting"
    assert hung["failure_identity"] == "provider_timeout"
    assert "answer" not in hung
    assert "message" not in hung


def test_citation_failure_is_technical_and_a_bad_claim_opens_the_gate():
    bad_ref = ScriptedRunner(
        TaskCall(parsed={"reason_set": ["supported"]}),
        TaskCall(parsed={"answer": "Missing article.", "source_refs": ["NO-SUCH"], "claims": []}),
    )
    set_runner(bad_ref)
    technical = submit_question("bad ref")[1]
    assert technical["disposition"] == "technical_issue"
    assert technical["failure_identity"] == "technical_failure"
    assert technical["reason_set"] == ["supported"]
    assert technical["citation_check"]["passed"] is False
    opened = client.get(
        f"/questions/{technical['question_id']}/approval",
        headers={"X-Role": "representative"},
    )
    assert opened.json()["found"] is False

    bad_claim = ScriptedRunner(
        TaskCall(parsed={"reason_set": ["supported"]}),
        TaskCall(
            parsed={
                "answer": "A monthly mortgage payment can include principal and interest.",
                "source_refs": ["ART-PAY-01"],
                "claims": [{"kind": "fee", "text": "The late fee is $500."}],
            }
        ),
    )
    set_runner(bad_claim)
    gated = submit_question("bad claim")[1]
    assert gated["disposition"] == "waiting"
    assert gated["reason_set"] == ["unsupported"]
    assert gated["claim_results"][0]["passed"] is False


def test_timeout_without_a_body_rejects_approval_until_a_replacement():
    set_runner(ScriptedRunner(TaskCall(stop="timeout")))
    hung = submit_question("timeout body")[1]
    denied = record_approval(hung["question_id"])
    assert denied[0] == 400
    assert denied[1]["error"] == "empty_body"
    assert read_question(hung["question_id"])[1]["disposition"] == "waiting"
    replace_draft(hung["question_id"], "Representative answer.")
    approved = record_approval(hung["question_id"])
    assert approved[0] == 200
    delivered = read_question(hung["question_id"])[1]
    assert delivered["answer"] == "Representative answer."
    assert delivered["reason_set"] == ["unsupported"]


def test_store_failure_on_timeout_is_technical():
    STORE.fail_item = True
    set_runner(ScriptedRunner(TaskCall(stop="timeout")))
    body = submit_question("cannot store")[1]
    assert body["disposition"] == "technical_issue"
    assert body["failure_identity"] == "technical_failure"


def test_checks_and_models():
    assert normalize("  The   Fee is $15  ") == "the fee is $15"
    assert citation_check([])["passed"] is True
    assert citation_check(["ART-PAY-01"])["passed"] is True
    assert citation_check(["ART-DRAFT-99"])["passed"] is False
    draft = DraftOutput(
        answer="prose",
        source_refs=["ART-PAY-01"],
        claims=[{"kind": "policy", "text": "A monthly mortgage payment can include principal and interest."}],
    )
    assert claim_check(draft)[0]["passed"] is True
    empty = DraftOutput(answer="prose", source_refs=["ART-PAY-01"], claims=[])
    assert claim_check(empty) == []
    assert apply_claim_failures(["supported"], [{"passed": False}]) == ["unsupported"]
    assert interpret_classify({"reason_set": ["supported"]})[0] == ["supported"]
    assert interpret_classify({"reason_set": ["supported", "supported"]})[0] is None
    assert interpret_classify({"reason_set": ["nope"]})[0] is None
    assert miss_reason_set(["customer-specific loan information"]) == [
        "unsupported",
        "customer-specific loan information",
    ]
    assert interpret_draft({"answer": "", "source_refs": [], "claims": []}) is None
    assert interpret_draft({"answer": "x", "source_refs": [], "claims": [{"kind": "other", "text": "x"}]}) is None
    record = type("R", (), {"disposition": "supported", "elapsed_ms": 0, "performance_miss": False})()
    apply_elapsed(record, 5001)
    assert record.performance_miss is True
    agents, tasks = load_config()
    assert agents["classify"]["tools"] == ["fixture_search"]
    assert tasks["draft_task"]["context"] == ["classify_task"]
    assert redact("key sk-test") == "key sk-test"
    import os

    os.environ["OPENAI_API_KEY"] = "sk-test"
    try:
        assert redact("key sk-test") == "key [REDACTED]"
    finally:
        del os.environ["OPENAI_API_KEY"]
