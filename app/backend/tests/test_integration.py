"""SAD §9 integration checks. HTTP operations and the stand-in crew.

The stand-in searches fixtures and does not call a model. A replacement
goes through the API and must not start another draft.
"""

from decimal import Decimal

from fastapi.testclient import TestClient

from api import app
from models import FR11_SENTENCE
from runners import ScriptedRunner, TaskCall
from search import fixture_search, public_hits
from store import STORE
from workflow import set_runner

client = TestClient(app)
CUSTOMER = {"X-Role": "customer"}
REPRESENTATIVE = {"X-Role": "representative"}
PAY = "What can a monthly mortgage payment include?"
BALANCE = "What is my balance?"
LATE_FEE = "What is the late fee?"
NOTICE = "This is a notice of error. The credited month is wrong."
QWR = "This is a qualified written request about the servicing of the loan."
RFI = "This is a request for information about the servicing of the loan."
TWO = "This is a notice of error. What is the late fee?"
DEFINITION = "What is a notice of error?"
LOAN_FACTS = ("100000", "Example Borrower", "6.5%", "Example Lane", "101000")


def test_health_does_not_count_or_read_a_key():
    before = STORE.count
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "live"}
    assert STORE.count == before
    assert "OPENAI_API_KEY" not in response.text


def test_role_gates_and_empty_submit():
    assert client.post("/questions", json={"question": PAY}, headers=REPRESENTATIVE).status_code == 403
    assert client.post("/questions", json={"question": PAY}, headers={"X-Role": "admin"}).status_code == 403
    empty = client.post("/questions", json={"question": "   "}, headers=CUSTOMER)
    assert empty.status_code == 400
    assert empty.json()["error"] == "empty_question"
    assert STORE.count == 0

    created = client.post("/questions", json={"question": BALANCE}, headers=CUSTOMER)
    assert created.status_code == 200
    question_id = created.json()["question_id"]
    assert client.get(f"/questions/{question_id}", headers=REPRESENTATIVE).status_code == 403
    assert client.get(f"/questions/{question_id}/approval", headers=CUSTOMER).status_code == 403
    assert (
        client.put(
            f"/questions/{question_id}/draft",
            json={"replacement": "Changed"},
            headers=CUSTOMER,
        ).status_code
        == 403
    )
    assert client.post(f"/questions/{question_id}/approval", headers=CUSTOMER).status_code == 403
    forbidden = client.get(f"/questions/{question_id}", headers={"X-Role": "admin"})
    assert forbidden.status_code == 403
    assert forbidden.json()["error"] == "forbidden"
    blank = client.post("/questions", json={"question": PAY}, headers={"X-Role": ""})
    assert blank.status_code == 200
    assert blank.json()["disposition"] == "supported"


def test_supported_path_runs_classify_then_draft_on_fixture_search():
    response = client.post("/questions", json={"question": PAY, "ignored": True}, headers=CUSTOMER)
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
    hits = public_hits(PAY)
    article = next(hit for hit in hits if hit["id"] == "ART-PAY-01")
    assert article["type"] == "approved_article"
    assert "principal and interest" in article["passage"]
    opened = client.get(f"/questions/{body['question_id']}/approval", headers=REPRESENTATIVE)
    assert opened.status_code == 200
    assert opened.json()["found"] is False
    assert "disposition" not in opened.json()
    assert "draft" not in opened.json()


def test_escalation_fixtures_open_one_item_without_loan_facts():
    balance = client.post("/questions", json={"question": BALANCE}, headers=CUSTOMER).json()
    assert balance["disposition"] == "waiting"
    assert balance["reason_set"] == ["customer-specific loan information"]
    assert balance["steps"] == ["submit", "classification", "source_references", "draft", "disposition"]
    assert "answer" not in balance
    raw = fixture_search(BALANCE)
    for fact in LOAN_FACTS:
        assert fact not in raw
        assert fact not in str(balance)
    hit = next(item for item in public_hits(BALANCE) if item["type"] == "loan_mock")
    assert hit == {"id": "LN-1001", "type": "loan_mock"}
    opened = client.get(f"/questions/{balance['question_id']}/approval", headers=REPRESENTATIVE)
    assert opened.status_code == 200
    item = opened.json()
    assert item["found"] is True
    assert item["question"] == BALANCE
    assert item["draft"]
    assert "reason_set" not in item
    assert "disposition" not in item
    for fact in LOAN_FACTS:
        assert fact not in item["draft"]
        assert fact not in str(item)

    for question in (NOTICE, QWR, RFI):
        body = client.post("/questions", json={"question": question}, headers=CUSTOMER).json()
        assert body["disposition"] == "waiting"
        assert body["reason_set"] == ["customer-specific loan information"]
        assert "answer" not in body
        assert (
            client.get(f"/questions/{body['question_id']}/approval", headers=REPRESENTATIVE).json()["found"]
            is True
        )

    late = client.post("/questions", json={"question": LATE_FEE}, headers=CUSTOMER).json()
    assert late["reason_set"] == ["cannot be determined to be safe"]
    assert late["disposition"] == "waiting"
    assert "ART-DRAFT-99" not in fixture_search(LATE_FEE)

    two = client.post("/questions", json={"question": TWO}, headers=CUSTOMER).json()
    assert two["disposition"] == "waiting"
    assert "supported" not in two["reason_set"]
    assert "customer-specific loan information" in two["reason_set"]
    assert "cannot be determined to be safe" in two["reason_set"]
    assert client.get(f"/questions/{two['question_id']}/approval", headers=REPRESENTATIVE).json()["found"] is True

    defined = client.post("/questions", json={"question": DEFINITION}, headers=CUSTOMER).json()
    assert defined["disposition"] == "supported"
    assert defined["source_refs"] == ["ART-NOE-01"]


def test_read_replace_and_approval_over_http():
    created = client.post("/questions", json={"question": BALANCE}, headers=CUSTOMER).json()
    question_id = created["question_id"]
    reasons = list(created["reason_set"])
    read = client.get(f"/questions/{question_id}", headers=CUSTOMER)
    assert read.status_code == 200
    assert read.json()["found"] is True
    assert read.json()["disposition"] == "waiting"
    assert "answer" not in read.json()

    missing = client.get("/questions/missing-id", headers=CUSTOMER)
    assert missing.status_code == 200
    assert missing.json() == {"found": False, "question_id": "missing-id"}
    absent = client.get("/questions/missing-id/approval", headers=REPRESENTATIVE)
    assert absent.status_code == 200
    assert absent.json()["found"] is False
    assert "disposition" not in absent.json()

    empty = client.put(
        f"/questions/{question_id}/draft",
        json={"replacement": "  "},
        headers=REPRESENTATIVE,
    )
    assert empty.status_code == 400
    opened = client.get(f"/questions/{question_id}/approval", headers=REPRESENTATIVE).json()
    assert opened["draft"]

    saved = client.put(
        f"/questions/{question_id}/draft",
        json={"replacement": "  Reviewed text.  "},
        headers=REPRESENTATIVE,
    )
    assert saved.status_code == 200
    assert saved.json()["ok"] is True
    assert saved.json()["draft"] == "Reviewed text."
    assert saved.json()["source_refs"] == created["source_refs"]
    still = client.get(f"/questions/{question_id}", headers=CUSTOMER).json()
    assert still["disposition"] == "waiting"
    assert "answer" not in still
    assert still["reason_set"] == reasons
    reread = client.get(f"/questions/{question_id}/approval", headers=REPRESENTATIVE).json()
    assert reread["draft"] == "Reviewed text."
    assert reread["question"] == BALANCE

    approved = client.post(f"/questions/{question_id}/approval", headers=REPRESENTATIVE)
    assert approved.status_code == 200
    assert approved.json()["sender"] == "representative"
    assert approved.json()["draft"] == "Reviewed text."
    delivered = client.get(f"/questions/{question_id}", headers=CUSTOMER).json()
    assert delivered["disposition"] == "supported"
    assert delivered["answer"] == "Reviewed text."
    assert delivered["reason_set"] == reasons
    assert delivered["sender"] == "representative"
    again = client.post(f"/questions/{question_id}/approval", headers=REPRESENTATIVE)
    assert again.status_code == 400
    closed = client.get(f"/questions/{question_id}/approval", headers=REPRESENTATIVE)
    assert closed.json()["found"] is False


def test_replacement_does_not_call_the_crew():
    runner = ScriptedRunner(
        TaskCall(parsed={"reason_set": ["customer-specific loan information"]}),
        TaskCall(
            parsed={
                "answer": "Workflow draft.",
                "source_refs": ["ART-PAY-01"],
                "claims": [],
            }
        ),
    )
    set_runner(runner)
    created = client.post("/questions", json={"question": BALANCE}, headers=CUSTOMER)
    assert created.status_code == 200
    question_id = created.json()["question_id"]
    assert runner.draft_calls == 1
    saved = client.put(
        f"/questions/{question_id}/draft",
        json={"replacement": "Representative answer."},
        headers=REPRESENTATIVE,
    )
    assert saved.status_code == 200
    assert runner.draft_calls == 1
    assert client.get(f"/questions/{question_id}", headers=CUSTOMER).json()["disposition"] == "waiting"


def test_rejected_edits_and_duplicate_submit():
    created = client.post("/questions", json={"question": BALANCE}, headers=CUSTOMER).json()
    supported = client.post("/questions", json={"question": PAY, "question_id": "q-fixed"}, headers=CUSTOMER)
    assert supported.status_code == 200
    assert supported.json()["question_id"] == "q-fixed"
    duplicate = client.post("/questions", json={"question": PAY, "question_id": "q-fixed"}, headers=CUSTOMER)
    assert duplicate.status_code == 400
    assert duplicate.json()["error"] == "duplicate_question_id"
    rejected = client.put(
        f"/questions/{supported.json()['question_id']}/draft",
        json={"replacement": "Changed"},
        headers=REPRESENTATIVE,
    )
    assert rejected.status_code == 400
    assert client.get("/questions/q-fixed", headers=CUSTOMER).json()["answer"].startswith(
        "A monthly mortgage payment"
    )
    assert created["question_id"] != "q-fixed"


def test_http_envelopes_for_technical_failure_and_timeout():
    set_runner(ScriptedRunner(TaskCall(stop="length", parsed={"reason_set": ["supported"]})))
    length = client.post("/questions", json={"question": "token cap"}, headers=CUSTOMER)
    assert length.status_code == 200
    body = length.json()
    assert body["disposition"] == "technical_issue"
    assert body["failure_identity"] == "technical_failure"
    assert body["message"] == FR11_SENTENCE
    assert "answer" not in body
    assert (
        client.get(f"/questions/{body['question_id']}/approval", headers=REPRESENTATIVE).json()["found"]
        is False
    )

    set_runner(ScriptedRunner(TaskCall(stop="timeout")))
    hung = client.post("/questions", json={"question": "hung"}, headers=CUSTOMER).json()
    assert hung["disposition"] == "waiting"
    assert hung["failure_identity"] == "provider_timeout"
    assert "answer" not in hung
    assert "message" not in hung
    read = client.get(f"/questions/{hung['question_id']}", headers=CUSTOMER).json()
    assert read["disposition"] == "waiting"
    assert "answer" not in read


def test_cost_stop_and_201st_question_over_http():
    costly = ScriptedRunner(
        TaskCall(parsed={"reason_set": ["supported"]}, cost_usd=Decimal("0.20")),
        TaskCall(parsed={"answer": "Should not run.", "source_refs": ["ART-PAY-01"], "claims": []}),
    )
    set_runner(costly)
    stopped = client.post("/questions", json={"question": "cost stop"}, headers=CUSTOMER).json()
    assert stopped["disposition"] == "technical_issue"
    assert stopped["message"] == FR11_SENTENCE
    assert costly.draft_calls == 0

    set_runner(None)
    STORE.set_daily_count(200)
    body = client.post("/questions", json={"question": PAY}, headers=CUSTOMER).json()
    assert body["exceeded_200"] is True
    assert body["daily_count"] == 201
    assert body["disposition"] == "supported"
    assert "capacity" not in body.get("message", "")
