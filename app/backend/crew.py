"""Sequential CrewAI tasks. Draft starts only after the cost check."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import yaml

from models import ClassifyOutput, DraftOutput
from runners import TaskCall
from search import fixture_search

CONFIG_DIR = Path(__file__).resolve().parent / "config"
MODEL_ID = "gpt-4o-mini"
LITELLM_MODEL = "openai/gpt-4o-mini"


def load_config() -> tuple[dict, dict]:
    agents = yaml.safe_load((CONFIG_DIR / "agents.yaml").read_text(encoding="utf-8"))
    tasks = yaml.safe_load((CONFIG_DIR / "tasks.yaml").read_text(encoding="utf-8"))
    validate_config(agents, tasks)
    return agents, tasks


def validate_config(agents: dict, tasks: dict) -> None:
    """YAML tools and the classify → draft context link are checked before kickoff."""

    if agents["classify"].get("tools") != ["fixture_search"]:
        raise RuntimeError("missing_tool")
    if agents["draft"].get("tools") not in ([], None):
        raise RuntimeError("missing_tool")
    if tasks["draft_task"].get("context") != ["classify_task"]:
        raise RuntimeError("context")
    if tasks["classify_task"].get("output_pydantic") != "ClassifyOutput":
        raise RuntimeError("output_pydantic")
    if tasks["draft_task"].get("output_pydantic") != "DraftOutput":
        raise RuntimeError("output_pydantic")
    if agents["crew"]["process"] != "sequential":
        raise RuntimeError("process")
    if agents["crew"]["memory"] is not False:
        raise RuntimeError("memory")


def _reported_cost(agent) -> Decimal:
    """Provider dollars on the LLM, when that version reports them. Otherwise zero."""

    llm = getattr(agent, "llm", None)
    value = getattr(llm, "completion_cost", None)
    if not value:
        return Decimal("0")
    return Decimal(str(value))


def _hit_length(agent, result) -> bool:
    llm = getattr(agent, "llm", None)
    if getattr(llm, "finish_reason", None) == "length":
        return True
    if getattr(result, "stop_reason", None) == "length":
        return True
    for task_output in getattr(result, "tasks_output", []) or []:
        if getattr(task_output, "stop_reason", None) == "length":
            return True
    return False


def _parsed(result):
    parsed = getattr(result, "pydantic", None)
    if parsed is not None:
        return parsed
    raw = getattr(result, "raw", "") or ""
    try:
        return json.loads(raw)
    except Exception:
        return None


def _stop_from_error(exc: Exception) -> str:
    text = type(exc).__name__.lower() + " " + str(exc).lower()
    if "timeout" in text or "execution time" in text:
        return "timeout"
    if "missing_tool" in text or "tool" in text and "not found" in text:
        return "missing_tool"
    return "error"


class LiveRunner:
    """Two kickoffs so a cost at or above 20 cents never starts Draft.

    Draft is built with ``context`` set to the Classify task that just
    finished. ``tasks.yaml`` records that same link. The draft description
    also receives the stored reason set and the approved passages.
    """

    def __init__(self) -> None:
        self._classify_task = None

    def classify(self, question_id: str, question: str) -> TaskCall:
        del question_id
        try:
            _load_env()
            return self._kickoff_classify(question)
        except Exception as exc:
            return TaskCall(stop=_stop_from_error(exc), raw="")

    def draft(
        self,
        question_id: str,
        question: str,
        reason_set: list[str],
        passages: list[dict],
    ) -> TaskCall:
        del question_id
        try:
            return self._kickoff_draft(question, reason_set, passages)
        except Exception as exc:
            return TaskCall(stop=_stop_from_error(exc), raw="")

    def _kickoff_classify(self, question: str) -> TaskCall:
        agents, tasks = load_config()
        crewai, tool = _imports()
        search = tool("fixture_search")(fixture_search)
        agent = _agent(crewai, agents["classify"], tools=[search])
        task = crewai.Task(
            description=tasks["classify_task"]["description"].format(question=question),
            expected_output=tasks["classify_task"]["expected_output"],
            agent=agent,
            output_pydantic=ClassifyOutput,
        )
        crew = _crew(crewai, agents, [agent], [task])
        result = crew.kickoff()
        self._classify_task = task
        call = TaskCall(
            parsed=_parsed(result),
            raw=str(getattr(result, "raw", "") or ""),
            cost_usd=_reported_cost(agent),
        )
        if _hit_length(agent, result):
            call.stop = "length"
        return call

    def _kickoff_draft(self, question: str, reason_set: list[str], passages: list[dict]) -> TaskCall:
        agents, tasks = load_config()
        crewai, _tool = _imports()
        draft_agent = _agent(crewai, agents["draft"], tools=[])
        description = tasks["draft_task"]["description"].format(
            question=question,
            reason_set=json.dumps(reason_set),
            passages=json.dumps(passages),
        )
        kwargs = {
            "description": description,
            "expected_output": tasks["draft_task"]["expected_output"],
            "agent": draft_agent,
            "output_pydantic": DraftOutput,
        }
        if self._classify_task is not None:
            kwargs["context"] = [self._classify_task]
        draft_task = crewai.Task(**kwargs)
        crew = _crew(crewai, agents, [draft_agent], [draft_task])
        result = crew.kickoff()
        call = TaskCall(
            parsed=_parsed(result),
            raw=str(getattr(result, "raw", "") or ""),
            cost_usd=_reported_cost(draft_agent),
        )
        if _hit_length(draft_agent, result):
            call.stop = "length"
        return call


def _load_env() -> None:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def _imports():
    import crewai
    from crewai.tools import tool

    return crewai, tool


def _agent(crewai, spec: dict, tools: list):
    return crewai.Agent(
        role=spec["role"],
        goal=spec["goal"],
        backstory=spec["backstory"],
        tools=tools,
        allow_delegation=False,
        memory=False,
        max_iter=int(spec["max_iter"]),
        max_retry_limit=int(spec["max_retry_limit"]),
        max_execution_time=int(spec["max_execution_time"]),
        llm=crewai.LLM(
            model=LITELLM_MODEL,
            temperature=0,
            max_tokens=int(spec["max_tokens"]),
        ),
        verbose=False,
    )


def _crew(crewai, agents: dict, agent_list: list, task_list: list):
    return crewai.Crew(
        agents=agent_list,
        tasks=task_list,
        process=crewai.Process.sequential,
        memory=False,
        max_rpm=int(agents["crew"]["max_rpm"]),
        verbose=False,
    )
