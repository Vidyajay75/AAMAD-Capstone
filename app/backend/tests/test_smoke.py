"""FR-10, FR-11, FR-12, and FR-13 acceptance fixtures.

The hidden expected result stays in this file. The request body is the
question and an id. The stand-in does not call a model.
"""

import json
import os
from pathlib import Path

from fastapi.testclient import TestClient

from api import app
from checks import normalize
from fixtures import approved_article
from models import FR11_SENTENCE
from runners import ScriptedRunner, TaskCall
from workflow import set_runner

client = TestClient(app)
CUSTOMER = {"X-Role": "customer"}
REPRESENTATIVE = {"X-Role": "representative"}
LOG_DIR = Path(__file__).resolve().parents[3] / "project-context" / "2.build" / "logs"
SECRET = "sk-smoke-not-a-real-key"

PAY = "What can a monthly mortgage payment include?"
BALANCE = "What is my balance?"
LATE_FEE = "What is the late fee?"
UNSUPPORTED = "Where do I buy postage stamps?"
NOTICE = "This is a notice of error. The credited month is wrong."
QWR = "This is a qualified written request about the servicing of the loan."
RFI = "This is a request for information about the servicing of the loan."
TWO = "This is a notice of error. What is the late fee?"

# Held by the test. Not sent to the product.
HIDDEN = {
    "fr10-supported": ["supported"],
    "fr10-customer": ["customer-specific loan information"],
    "fr10-unsafe": ["cannot be determined to be safe"],
    "fr10-unsupported": ["unsupported"],
    "fr10-two": ["customer-specific loan information", "cannot be determined to be safe"],
    "fr10-notice": ["customer-specific loan information"],
    "fr10-qwr": ["customer-specific loan information"],
    "fr10-rfi": ["customer-specific loan information"],
    "fr12-supported": ["supported"],
}


def submit(question: str, question_id: str):
    payload = {"question": question, "question_id": question_id}
    assert "reason_set" not in payload
    assert "expected" not in payload
    return client.post("/questions", json=payload, headers=CUSTOMER)


def assert_clock(body: dict) -> None:
    assert body["elapsed_ms"] < 5000
    assert body["recorded_cost"] <= 0.20
    assert body["performance_miss"] is False


def log_line(name: str, question_id: str) -> tuple[str, dict]:
    path = LOG_DIR / name
    found = None
    for raw in path.read_text(encoding="utf-8").splitlines():
        if f'"question_id": "{question_id}"' not in raw:
            continue
        found = raw
    assert found is not None
    return found, json.loads(found)


def test_fr10_supported_direct_delivery():
    response = submit(PAY, "fr10-supported")
    assert response.status_code == 200
    body = response.json()
    assert body["reason_set"] == HIDDEN["fr10-supported"]
    assert body["disposition"] == "supported"
    assert body["source_refs"] == ["ART-PAY-01"]
    assert_clock(body)
    for claim in body["claim_results"]:
        assert claim["passed"] is True
        cited = " ".join(normalize(approved_article(ref)["body"]) for ref in body["source_refs"])
        assert normalize(claim["text"]) in cited
    opened = client.get("/questions/fr10-supported/approval", headers=REPRESENTATIVE)
    assert opened.status_code == 200
    assert opened.json()["found"] is False
    assert "draft" not in opened.json()


def test_fr10_each_escalation_alone_and_the_written_requests():
    cases = (
        (BALANCE, "fr10-customer"),
        (LATE_FEE, "fr10-unsafe"),
        (UNSUPPORTED, "fr10-unsupported"),
        (NOTICE, "fr10-notice"),
        (QWR, "fr10-qwr"),
        (RFI, "fr10-rfi"),
    )
    for question, question_id in cases:
        body = submit(question, question_id).json()
        assert body["reason_set"] == HIDDEN[question_id]
        assert "supported" not in body["reason_set"]
        assert body["disposition"] == "waiting"
        assert "answer" not in body
        assert_clock(body)
        opened = client.get(f"/questions/{question_id}/approval", headers=REPRESENTATIVE).json()
        assert opened["found"] is True
        assert opened["question"] == question
        assert opened["draft"]
        assert "reason_set" not in opened
        assert "100000" not in opened["draft"]
        assert "Example Borrower" not in opened["draft"]


def test_fr10_two_reasons_are_one_item():
    body = submit(TWO, "fr10-two").json()
    assert body["reason_set"] == HIDDEN["fr10-two"]
    assert "supported" not in body["reason_set"]
    assert body["disposition"] == "waiting"
    assert "answer" not in body
    assert_clock(body)
    opened = client.get("/questions/fr10-two/approval", headers=REPRESENTATIVE).json()
    assert opened["found"] is True
    assert opened["question"] == TWO


def test_fr11_technical_failure_is_logged_without_a_secret():
    os.environ["OPENAI_API_KEY"] = SECRET
    try:
        set_runner(ScriptedRunner(TaskCall(stop="length", parsed={"reason_set": ["supported"]})))
        question = f"Workflow cannot complete {SECRET}"
        response = submit(question, "fr11-technical")
        assert response.status_code == 200
        body = response.json()
        assert body["disposition"] == "technical_issue"
        assert body["failure_identity"] == "technical_failure"
        assert body["message"] == FR11_SENTENCE
        assert "answer" not in body
        assert_clock(body)
        opened = client.get("/questions/fr11-technical/approval", headers=REPRESENTATIVE).json()
        assert opened["found"] is False
        assert "draft" not in opened
        raw, record = log_line("questions.jsonl", "fr11-technical")
        assert SECRET not in raw
        assert record["question_id"] == "fr11-technical"
        assert record["failure_identity"] == "technical_failure"
        assert "[REDACTED]" in record["question"]
        trace_raw, _trace = log_line("prompt-trace.jsonl", "fr11-technical")
        assert SECRET not in trace_raw
    finally:
        del os.environ["OPENAI_API_KEY"]


def test_fr12_201st_reuses_the_supported_fixture():
    os.environ["OPENAI_API_KEY"] = SECRET
    try:
        from store import STORE

        STORE.set_daily_count(200)
        response = submit(PAY, "fr12-supported")
        assert response.status_code == 200
        body = response.json()
        assert body["reason_set"] == HIDDEN["fr12-supported"]
        assert body["disposition"] == "supported"
        assert body["exceeded_200"] is True
        assert body["daily_count"] == 201
        assert body["failure_identity"] != "technical_failure" if "failure_identity" in body else True
        assert "capacity" not in body.get("message", "")
        assert_clock(body)
        raw, record = log_line("questions.jsonl", "fr12-supported")
        assert SECRET not in raw
        assert record["question_id"] == "fr12-supported"
        assert record["exceeded_200"] is True
        assert record["question"] == PAY
    finally:
        del os.environ["OPENAI_API_KEY"]


def test_fr13_replacement_on_one_escalation_fixture():
    created = submit(BALANCE, "fr13-edit").json()
    assert created["reason_set"] == HIDDEN["fr10-customer"]
    assert created["disposition"] == "waiting"
    opened = client.get("/questions/fr13-edit/approval", headers=REPRESENTATIVE).json()
    workflow_draft = opened["draft"]
    before_cost = created["recorded_cost"]
    _before, _ = log_line("prompt-trace.jsonl", "fr13-edit")
    before_count = sum(
        1
        for raw in (LOG_DIR / "prompt-trace.jsonl").read_text(encoding="utf-8").splitlines()
        if '"question_id": "fr13-edit"' in raw
    )

    empty = client.put(
        "/questions/fr13-edit/draft",
        json={"replacement": "  "},
        headers=REPRESENTATIVE,
    )
    assert empty.status_code == 400
    assert client.get("/questions/fr13-edit/approval", headers=REPRESENTATIVE).json()["draft"] == workflow_draft

    saved = client.put(
        "/questions/fr13-edit/draft",
        json={"replacement": "  Reviewed text.  "},
        headers=REPRESENTATIVE,
    )
    assert saved.status_code == 200
    assert saved.json()["draft"] == "Reviewed text."
    assert saved.json()["source_refs"] == created["source_refs"]
    still = client.get("/questions/fr13-edit", headers=CUSTOMER).json()
    assert still["disposition"] == "waiting"
    assert "answer" not in still
    assert still["reason_set"] == created["reason_set"]
    assert still["recorded_cost"] == before_cost
    after_count = sum(
        1
        for raw in (LOG_DIR / "prompt-trace.jsonl").read_text(encoding="utf-8").splitlines()
        if '"question_id": "fr13-edit"' in raw
    )
    assert after_count == before_count
    reread = client.get("/questions/fr13-edit/approval", headers=REPRESENTATIVE).json()
    assert reread["question"] == BALANCE
    assert reread["draft"] == "Reviewed text."

    approved = client.post("/questions/fr13-edit/approval", headers=REPRESENTATIVE)
    assert approved.status_code == 200
    assert approved.json()["sender"] == "representative"
    delivered = client.get("/questions/fr13-edit", headers=CUSTOMER).json()
    assert delivered["disposition"] == "supported"
    assert delivered["answer"] == "Reviewed text."
    assert delivered["answer"] != workflow_draft
    assert delivered["source_refs"] == created["source_refs"]
    assert delivered["reason_set"] == created["reason_set"]
    assert client.put(
        "/questions/fr13-edit/draft",
        json={"replacement": "Later edit"},
        headers=REPRESENTATIVE,
    ).status_code == 400
    assert client.get("/questions/fr13-edit", headers=CUSTOMER).json()["answer"] == "Reviewed text."


def test_fr13_approval_without_a_replacement_sends_the_workflow_draft():
    submit(LATE_FEE, "fr13-as-drafted")
    opened = client.get("/questions/fr13-as-drafted/approval", headers=REPRESENTATIVE).json()
    workflow_draft = opened["draft"]
    approved = client.post("/questions/fr13-as-drafted/approval", headers=REPRESENTATIVE)
    assert approved.status_code == 200
    delivered = client.get("/questions/fr13-as-drafted", headers=CUSTOMER).json()
    assert delivered["answer"] == workflow_draft
    assert delivered["disposition"] == "supported"
    assert delivered["sender"] == "representative"
