"""Prompt trace and question logs. Secret values are redacted."""

from __future__ import annotations

import json
import os
from pathlib import Path

LOG_DIR = Path(__file__).resolve().parents[2] / "project-context" / "2.build" / "logs"


def redact(text: str) -> str:
    secret = os.environ.get("OPENAI_API_KEY", "").strip()
    if secret:
        text = text.replace(secret, "[REDACTED]")
    return text


def _write(name: str, payload: dict) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    line = redact(json.dumps(payload, ensure_ascii=True))
    with (LOG_DIR / name).open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def prompt_trace(question_id: str, task: str, fields: dict) -> None:
    _write(
        "prompt-trace.jsonl",
        {"question_id": question_id, "task": task, "fields": fields},
    )


def question_log(trace: dict) -> None:
    _write("questions.jsonl", trace)
