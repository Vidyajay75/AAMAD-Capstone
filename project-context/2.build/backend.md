# Backend — Mortgage Servicing Customer Support

## Context & Instructions

`*develop-be` implemented the MVP backend in `app/backend/` for the SAD Pattern Decision: a workflow of chaining, then routing. Classify and Draft are the only model tasks. Search, the citation check, the claim check, the router, the daily count, the cost stop, the replacement store, and approval are code. There is no database, no analytics, and no live servicing connection.

## Runtime

Resolved runtime: `crewai`. `AAMAD_TARGET_RUNTIME` was unset. `aamad.config.yml` sets `runtime.target: crewai`. The adapter default is `crewai`.

| Control | Value |
|---------|--------|
| Process | Sequential |
| Tasks | Classify, then Draft |
| `output_pydantic` | `ClassifyOutput`, then `DraftOutput` |
| `allow_delegation` | false |
| `memory` | False |
| `max_retry_limit` | 2 |
| `max_iter` | 6 per model task |
| `max_rpm` | 60 |
| `max_execution_time` | 15 seconds |
| Classify completion cap | 256 tokens |
| Draft completion cap | 1024 tokens |
| Temperature | 0 |
| Model id | `gpt-4o-mini` (LiteLLM id `openai/gpt-4o-mini`) |
| Credential | `OPENAI_API_KEY` |

Crew files: `app/backend/config/agents.yaml`, `app/backend/config/tasks.yaml`, `app/backend/crew.py`. Draft is a second kickoff. Its CrewAI task sets `context` to the Classify task that just finished, and its description receives the stored `reason_set` and the approved passages. The workflow does not start that kickoff when the running cost is already at or above 20 cents.

`MSCS_MODEL_MODE=live` uses that crew. `MSCS_MODEL_MODE=stand-in` does not import CrewAI and does not read the hidden expected result. When the variable is unset, an empty `OPENAI_API_KEY` selects stand-in, and a non-empty key selects live. The stand-in searches the same fixture tool, then applies the closed reason rules to those hits.

## Workflow API

Non-streaming JSON. The local example is `python -m uvicorn api:app --host 127.0.0.1 --port 8000` from `app/backend`. That port is not a hosting decision.

| Method and path | Actor | Operation |
|-----------------|-------|-----------|
| `GET /health` | none | Liveness. No model call, no key read, no daily count. |
| `POST /questions` | customer | Submit. Body: `question`, optional `question_id`. |
| `GET /questions/{question_id}` | customer | Read. |
| `GET /questions/{question_id}/approval` | representative | Open the approval item. |
| `PUT /questions/{question_id}/draft` | representative | Replace. Body: `replacement`. |
| `POST /questions/{question_id}/approval` | representative | Record approval. The sender is the representative role. |

A missing or blank `X-Role` is `customer`. Any other value than `customer` or `representative` is HTTP 403. The wrong role for an operation is HTTP 403. An empty question, an empty id, a duplicate submit id, an empty replacement, and a replace or approval that is not allowed are HTTP 400. A missing question and a missing approval item are HTTP 200 with `found: false` and no `disposition`.

`technical_issue` includes the sentence “We are facing a technical issue at this point. Check back later.” and `failure_identity=technical_failure`. `provider_timeout` is `waiting`, with the draft omitted on the customer read. `performance_miss` is a flag on a `supported` or `waiting` result whose `elapsed_ms` is over 5000.

The store is in-process. `MSCS_STORE_PATH` optionally writes the same records to a JSON file. Logs go to `project-context/2.build/logs`, or to `MSCS_LOG_DIR` when that is set. `recorded_cost` is the provider-reported dollar cost. CrewAI 1.15.48 exposes `LLM.completion_cost`; this tree does not invent a token price. A test can set the count with `store.STORE.set_daily_count` and can replace the runner with `workflow.set_runner`.

Figure: [`../diagrams/backend-eng/submit-sequence.svg`](../diagrams/backend-eng/submit-sequence.svg). The editable HTML is `project-context/diagrams/backend-eng/submit-sequence.html`. The figure shows the supported submit path. Waiting and the technical-issue sentence are the other exits.

## Verification

`python -m pytest tests -q` from `app/backend` passed 14 tests on the stand-in. The run covered role rejection, direct delivery, the loan-mock and customer-record hit shape, the three written-request labels, the late-fee conflict, a two-reason question, replacement and approval, the 201st-question mark, schema miss, the token-cap stop, the 20-cent stop, citation failure, a failing claim, and provider timeout. CrewAI was not imported. A live model call was not made.

## Sources

- `project-context/1.define/prd.md` — FR-01 through FR-13, MD-06, MD-07, MD-08, MC-01, MP-03.
- `project-context/1.define/sad.md` — Pattern Decision, §2, §4, CR-01 through CR-18.
- `project-context/1.define/sfs/backend.md` — Workflow API behavior and rejected-call statuses.
- `project-context/2.build/setup.md` — package root `app/backend/`, crew file names, `OPENAI_API_KEY`.
- `aamad.config.yml` — `project.mode: greenfield`, `runtime.target: crewai`.
- `.cursor/rules/adapter-crewai.mdc` — YAML config, sequential process, `memory=False`.
- CrewAI 1.15.48 package metadata — `Requires-Python: <3.14,>=3.10`. `LLM.finish_reason` and `LLM.completion_cost` are the live signals this code reads.

## Assumptions

- The SAD does not name URL paths. The six routes above are the Workflow API.
- FastAPI is the HTTP layer. The SAD does not name a framework.
- `8000` in the uvicorn example is a local port only. Deliver still chooses the hosting port.
- A blank `X-Role` is treated as missing, so the role is `customer`.
- Success for submit, replace, and record approval is HTTP 200. Replace and approval bodies include `ok: true`, `draft`, and `source_refs`. Approval also includes `sender`.
- The customer read of a `waiting` question includes `source_refs` and omits `answer`. The draft text is not in that body.
- After approval, a later open is `found: false` because the item is no longer open. The customer read returns `disposition=supported` and the stored body. `reason_set` is not rewritten.
- When `MSCS_MODEL_MODE` is unset and `OPENAI_API_KEY` is empty, the API uses the stand-in so a fixture run does not require a key.
- `recorded_cost` stays 0 when the provider does not report dollars. The 20-cent stop still applies to a reported cost, including a cost a test injects.
- A completion cap is `technical_failure` only when the live LLM reports `finish_reason=length`. A parse miss without that signal opens the one gate.
- The stand-in is the fixture path. It is not the live classifier. Phrase rules for MD-06 and MD-08, and a shared `conflict_group` on the late-fee articles, are how it proposes a reason set without a hidden answer key.

## Open Questions

- Which Python version should the install pin? This machine has Python 3.14.5. CrewAI 1.15.48 requires Python >=3.10 and <3.14, so the live package is not installed here.
- Which host and port should Deliver use? Inherited from the SAD. This file does not choose them.

## Audit

- Timestamp: 2026-12-02T18:32:40-05:00
- Persona id: `backend-eng`
- Action: `develop-be`
- Resolved runtime: `crewai`. `AAMAD_TARGET_RUNTIME` was unset. `aamad.config.yml` `runtime.target` is `crewai`. The adapter default is `crewai`. Warning: the environment variable was unset, so the config value was used; it matches the default.
- Model: `gpt-4o-mini`. Temperature 0. Classify max tokens 256. Draft max tokens 1024. `max_iter` 6. `max_retry_limit` 2. `max_rpm` 60. `max_execution_time` 15. `memory=False`.
- Prompt trace: the API writes one redacted line per model task under `project-context/2.build/logs/prompt-trace.jsonl` before the task runs. This artifact is not a production model response.
- Tests: 14 passed, stand-in only. Live CrewAI was not executed.
- Diagram: `project-context/diagrams/backend-eng/submit-sequence.html` and `submit-sequence.svg`. Type: sequence. Tool: diagram-design, commit `0b9b10cab3dbf695642fa1a6c4b4f60df9083689`.
- Scope honored: MVP backend and this file. No change to the PRD, SAD, or Review artifacts. No database, analytics, or external integration.
- Doc sync: operator approved all six `setup.md` updates on 2026-12-02T18:35:00-05:00. Applied in that file under `sync-docs`.

- Timestamp: 2026-12-02T18:35:00-05:00
- Persona id: `backend-eng`
- Action: `sync-docs`
- Operator choice: approve all. Six sentences in `setup.md` were updated. No item was rejected.
