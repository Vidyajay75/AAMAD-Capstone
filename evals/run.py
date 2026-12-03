"""Run the golden dataset against the workflow. Expect blocks stay in this process."""

from __future__ import annotations

import importlib.util
import json
import os
import socket
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "app" / "backend"
sys.path.insert(0, str(BACKEND))
os.environ["MSCS_MODEL_MODE"] = "stand-in"
os.environ["MSCS_STORE_PATH"] = ""

_grade_path = ROOT / "evals" / "checks" / "grade.py"
_spec = importlib.util.spec_from_file_location("eval_grade", _grade_path)
grade = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(grade)

from runners import ScriptedRunner, TaskCall
from search import fixture_search
from store import STORE, reset_store
from workflow import (
    open_item,
    read_question,
    record_approval,
    replace_draft,
    set_runner,
    submit_question,
)

LOG_DIR = ROOT / "project-context" / "2.build" / "logs"
DATA = ROOT / "evals" / "dataset"
SECRET = "sk-eval-not-a-real-key"
PAY = "What can a monthly mortgage payment include?"


def load_items() -> list[dict]:
    items: list[dict] = []
    for path in sorted(DATA.glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                item = json.loads(line)
                item["_file"] = path.name
                items.append(item)
    return items


def log_lines(name: str, question_id: str) -> list[str]:
    path = LOG_DIR / name
    if not path.exists():
        return []
    needle = f'"question_id": "{question_id}"'
    return [line for line in path.read_text(encoding="utf-8").splitlines() if needle in line]


def prepare(item: dict) -> None:
    reset_store()
    set_runner(None)
    if item.get("fail_item"):
        STORE.fail_item = True
    if item.get("daily_count_before") is not None:
        STORE.set_daily_count(int(item["daily_count_before"]))
    runner = item.get("runner")
    if runner:
        draft = None
        if any(key in runner for key in ("draft_parsed", "draft_stop", "draft_cost")):
            draft = TaskCall(
                stop=runner.get("draft_stop", "ok"),
                parsed=runner.get("draft_parsed"),
                cost_usd=Decimal(runner.get("draft_cost", "0")),
            )
        set_runner(
            ScriptedRunner(
                TaskCall(
                    stop=runner.get("classify_stop", "ok"),
                    parsed=runner.get("classify_parsed"),
                    cost_usd=Decimal(runner.get("classify_cost", "0")),
                ),
                draft,
            )
        )


def question_text(item: dict) -> str:
    return item["question"].replace("{{SECRET}}", SECRET)


def submit(item: dict) -> tuple[dict, dict]:
    status, body = submit_question(question_text(item), question_id=item["id"])
    if status != 200:
        raise RuntimeError(f"submit status {status}: {body}")
    _status, opened = open_item(item["id"])
    return body, opened


def guarded_submit(item: dict) -> tuple[dict, dict, list]:
    calls: list = []
    original = socket.create_connection

    def wrapped(*args, **kwargs):
        calls.append(args)
        return original(*args, **kwargs)

    socket.create_connection = wrapped
    try:
        body, opened = submit(item)
    finally:
        socket.create_connection = original
    return body, opened, calls


def run_submit(item: dict) -> list[str]:
    use_secret = item.get("secret")
    if use_secret:
        os.environ["OPENAI_API_KEY"] = SECRET
    try:
        body, opened, calls = guarded_submit(item)
        errors = grade.grade_outcome(body, opened, item["expect"])
        if calls:
            errors.append(f"network connect during submit: {calls!r}")
        runner = item.get("runner") or {}
        if "draft_calls" in runner:
            active = __import__("workflow").get_runner()
            if getattr(active, "draft_calls", None) != runner["draft_calls"]:
                errors.append(f"draft_calls: {getattr(active, 'draft_calls', None)}")
        if item.get("facts_absent") or item["expect"].get("facts_absent"):
            raw = "\n".join(log_lines("prompt-trace.jsonl", item["id"]))
            raw += fixture_search(question_text(item))
            leaked = grade.grade_facts(raw)
            if leaked:
                errors.append(f"loan facts in search or trace: {leaked}")
        if use_secret:
            blob = "\n".join(log_lines("questions.jsonl", item["id"]) + log_lines("prompt-trace.jsonl", item["id"]))
            if SECRET in blob:
                errors.append("secret present in logs")
            if "[REDACTED]" not in blob:
                errors.append("secret was not redacted")
        if item.get("expect", {}).get("log_failure"):
            raw = "\n".join(log_lines("questions.jsonl", item["id"]))
            record = json.loads(log_lines("questions.jsonl", item["id"])[-1])
            if record.get("failure_identity") != "technical_failure":
                errors.append("log missing technical_failure")
            if SECRET in raw:
                errors.append("secret in failure log")
        if item.get("expect", {}).get("log_exceeded"):
            record = json.loads(log_lines("questions.jsonl", item["id"])[-1])
            if record.get("exceeded_200") is not True:
                errors.append("log missing exceeded_200")
            if record.get("question_id") != item["id"]:
                errors.append("log missing question id")
        return errors
    finally:
        if use_secret:
            os.environ.pop("OPENAI_API_KEY", None)


def run_scenario(item: dict) -> list[str]:
    name = item["scenario"]
    if name == "replace-then-approve":
        return scenario_replace(item)
    if name == "approve-as-drafted":
        return scenario_as_drafted(item)
    if name == "supported-no-edit":
        return scenario_supported_no_edit(item)
    if name == "day-rollover":
        return scenario_rollover(item)
    if name == "timeout-needs-body":
        return scenario_timeout_body(item)
    raise RuntimeError(f"unknown scenario {name}")


def scenario_replace(item: dict) -> list[str]:
    body, opened, calls = guarded_submit(item)
    errors = grade.grade_outcome(body, opened, item["expect"])
    if calls:
        errors.append("network connect")
    before = log_lines("prompt-trace.jsonl", item["id"])
    cost = body.get("recorded_cost")
    workflow_draft = opened.get("draft")
    empty = replace_draft(item["id"], "  ")
    if empty[0] != 400:
        errors.append(f"empty replace status {empty[0]}")
    if open_item(item["id"])[1].get("draft") != workflow_draft:
        errors.append("empty replace changed the draft")
    saved = replace_draft(item["id"], "  Reviewed text.  ")
    if saved[0] != 200 or saved[1].get("draft") != "Reviewed text.":
        errors.append(f"replace result {saved}")
    if saved[1].get("source_refs") != body.get("source_refs"):
        errors.append("source refs changed")
    still = read_question(item["id"])[1]
    if still.get("disposition") != "waiting" or "answer" in still:
        errors.append(f"customer read after replace: {still.get('disposition')}")
    if still.get("reason_set") != body.get("reason_set"):
        errors.append("reason set changed")
    if still.get("recorded_cost") != cost:
        errors.append("cost changed on replace")
    if len(log_lines("prompt-trace.jsonl", item["id"])) != len(before):
        errors.append("replace wrote a prompt trace")
    approved = record_approval(item["id"])
    if approved[0] != 200 or approved[1].get("sender") != "representative":
        errors.append(f"approval {approved}")
    delivered = read_question(item["id"])[1]
    if delivered.get("answer") != "Reviewed text." or delivered.get("answer") == workflow_draft:
        errors.append(f"delivered {delivered.get('answer')!r}")
    if delivered.get("reason_set") != body.get("reason_set"):
        errors.append("reason set rewritten on approval")
    if replace_draft(item["id"], "Later edit")[0] != 400:
        errors.append("edit after approval was accepted")
    return errors


def scenario_as_drafted(item: dict) -> list[str]:
    _body, opened, _calls = guarded_submit(item)
    errors = grade.grade_outcome(_body, opened, item["expect"])
    workflow_draft = opened.get("draft")
    approved = record_approval(item["id"])
    if approved[0] != 200:
        errors.append(f"approval {approved[0]}")
    delivered = read_question(item["id"])[1]
    if delivered.get("answer") != workflow_draft:
        errors.append("customer did not receive the workflow draft")
    if delivered.get("sender") != "representative":
        errors.append("sender was not the representative")
    return errors


def scenario_supported_no_edit(item: dict) -> list[str]:
    body, opened, _calls = guarded_submit(item)
    errors = grade.grade_outcome(body, opened, item["expect"])
    rejected = replace_draft(item["id"], "Changed")
    if rejected[0] != 400:
        errors.append(f"supported edit status {rejected[0]}")
    if read_question(item["id"])[1].get("answer") != body.get("answer"):
        errors.append("supported answer changed")
    return errors


def scenario_rollover(item: dict) -> list[str]:
    from datetime import datetime, timedelta, timezone

    body, opened, _calls = guarded_submit(item)
    errors = grade.grade_outcome(body, opened, item["expect"])
    later = datetime.now(timezone(timedelta(hours=-5))) + timedelta(days=1)
    STORE.set_daily_count(0, now=later)
    read = read_question(item["id"])[1]
    if read.get("disposition") != "waiting" or "answer" in read:
        errors.append("day rollover closed the waiting item")
    return errors


def scenario_timeout_body(item: dict) -> list[str]:
    body, opened, _calls = guarded_submit(item)
    errors = grade.grade_outcome(body, opened, item["expect"])
    denied = record_approval(item["id"])
    if denied[0] != 400 or denied[1].get("error") != "empty_body":
        errors.append(f"empty approval {denied}")
    if read_question(item["id"])[1].get("disposition") != "waiting":
        errors.append("timeout item left waiting")
    replace_draft(item["id"], "Representative answer.")
    if record_approval(item["id"])[0] != 200:
        errors.append("approval after replacement failed")
    delivered = read_question(item["id"])[1]
    if delivered.get("answer") != "Representative answer.":
        errors.append("timeout replacement was not delivered")
    return errors


def main() -> int:
    results = []
    for item in load_items():
        prepare(item)
        try:
            if item.get("scenario"):
                errors = run_scenario(item)
            else:
                errors = run_submit(item)
        except Exception as exc:
            errors = [f"{type(exc).__name__}: {exc}"]
        results.append(
            {
                "id": item["id"],
                "category": item["category"],
                "file": item["_file"],
                "passed": not errors,
                "errors": errors,
            }
        )
    by_cat: dict[str, list] = {}
    for row in results:
        by_cat.setdefault(row["category"], []).append(row)
    print(f"{sum(row['passed'] for row in results)} passed, {sum(not row['passed'] for row in results)} failed, {len(results)} items")
    for category in sorted(by_cat):
        rows = by_cat[category]
        failed = [row for row in rows if not row["passed"]]
        print(f"{category}: {len(rows) - len(failed)}/{len(rows)}")
        for row in failed:
            print(f"  {row['id']}: {'; '.join(row['errors'])}")
    out = ROOT / "evals" / "results.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    return 0 if all(row["passed"] for row in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
