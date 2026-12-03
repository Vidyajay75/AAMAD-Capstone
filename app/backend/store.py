"""In-process question store. An optional JSON file keeps traces for a later read."""

from __future__ import annotations

import json
import os
import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

EST = timezone(timedelta(hours=-5))


def calendar_day(now: datetime) -> str:
    """Eastern Standard Time (UTC-5) all year. The day starts at that midnight."""

    if now.tzinfo is None:
        now = now.replace(tzinfo=EST)
    return now.astimezone(EST).date().isoformat()


@dataclass
class QuestionRecord:
    question_id: str
    question: str
    reason_set: list[str] = field(default_factory=list)
    source_refs: list[str] = field(default_factory=list)
    citation_check: dict | None = None
    claim_results: list[dict] | None = None
    disposition: str | None = None
    recorded_cost: str = "0"
    elapsed_ms: int | None = None
    performance_miss: bool = False
    daily_count: int = 0
    exceeded_200: bool = False
    sender: str | None = None
    failure_identity: str | None = None
    draft_body: str | None = None
    approved: bool = False
    has_approval_item: bool = False
    day: str = ""
    steps: list[str] = field(default_factory=list)

    def trace(self) -> dict:
        return asdict(self)


class Store:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.questions: dict[str, QuestionRecord] = {}
        self.count = 0
        self.day = ""
        self.fail_item = False

    def reset(self) -> None:
        with self._lock:
            self.questions.clear()
            self.count = 0
            self.day = ""
            self.fail_item = False
            self._save_locked()

    def set_daily_count(self, count: int, now: datetime | None = None) -> None:
        """Let a test set the recorded count without submitting 200 questions."""

        with self._lock:
            self.count = count
            self.day = calendar_day(now or datetime.now(EST))
            self._save_locked()

    def note_submit(self, now: datetime) -> tuple[int, bool]:
        with self._lock:
            day = calendar_day(now)
            if self.day != day:
                self.day = day
                self.count = 0
            exceeded = self.count >= 200
            self.count += 1
            counted = self.count
            self._save_locked()
            return counted, exceeded

    def get(self, question_id: str) -> QuestionRecord | None:
        with self._lock:
            return self.questions.get(question_id)

    def save(self, record: QuestionRecord) -> None:
        with self._lock:
            self.questions[record.question_id] = record
            self._save_locked()

    def _path(self) -> Path | None:
        raw = os.environ.get("MSCS_STORE_PATH", "").strip()
        if not raw:
            return None
        return Path(raw)

    def _save_locked(self) -> None:
        path = self._path()
        if path is None:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "count": self.count,
            "day": self.day,
            "questions": {key: record.trace() for key, record in self.questions.items()},
        }
        path.write_text(json.dumps(payload, ensure_ascii=True), encoding="utf-8")

    def load(self) -> None:
        path = self._path()
        if path is None or not path.exists():
            return
        data = json.loads(path.read_text(encoding="utf-8"))
        with self._lock:
            self.count = int(data.get("count", 0))
            self.day = str(data.get("day", ""))
            self.questions = {}
            for key, raw in data.get("questions", {}).items():
                self.questions[key] = QuestionRecord(**raw)


STORE = Store()


def reset_store() -> None:
    STORE.reset()
