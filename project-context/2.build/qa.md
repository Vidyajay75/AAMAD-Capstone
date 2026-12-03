# QA — Mortgage Servicing Customer Support

## Context & Instructions

`*test-unit` ran the SAD §9 unit list against the implemented backend. Those checks call workflow, check, model, store, and config functions and do not use an HTTP client. `*test-integration` then ran the SAD §9 integration list through the Workflow API. `*qa` ran the FR-10, FR-11, FR-12, and FR-13 acceptance fixtures. `*verify-flow` walked the browser from the customer ask page through the Workflow API and back after representative approval.

Resolved runtime: `crewai`. `AAMAD_TARGET_RUNTIME` was unset. `aamad.config.yml` sets `runtime.target: crewai`. The adapter default is `crewai`.

Command, from `app/backend`, using `.venv`:

`python -m pytest tests/test_unit.py -q`

Result: 13 passed in 0.12s. `MSCS_MODEL_MODE=stand-in` (set by `tests/conftest.py`). CrewAI was not imported. A live model call was not made.

The stories number their acceptance criteria. They do not assign `AC-*` identifiers. The table below uses those story numbers.

## Unit

| Check | Test | Acceptance mapping | Result |
|-------|------|--------------------|--------|
| `ClassifyOutput` and `DraftOutput` parse, pass and miss | `test_classify_and_draft_parse_pass_and_miss` | US-002 criteria 1 and 6; US-004 criteria 1 and 2. A mixed or unknown set is a miss. Empty claim text is kept for the claim check. | Passed |
| Schema miss opens one gate and still drafts once | `test_schema_miss_opens_one_gate` | US-004 criteria 1 and 5. Recorded set contains `unsupported` and does not contain `supported`. Customer read omits the draft. | Passed |
| Citation resolver | `test_citation_resolver` | US-002 criterion 4; US-004 criterion 6. Empty refs pass. `ART-PAY-01` passes. Unapproved `ART-DRAFT-99` fails. | Passed |
| Unresolved citation is a technical failure and does not open the gate | `test_unresolved_citation_is_technical_and_a_bad_claim_opens_the_gate` | US-003 criteria 4 and 5; US-004 criterion 6. | Passed |
| CR-12 claim-in-article check | `test_claim_check_removes_supported` and the bad-claim half of the citation test | US-002 criterion 5; US-004 criterion 6. A failing claim removes `supported` and adds `unsupported`. Empty `claims` passes. `answer` prose is not scanned. | Passed |
| Router | `test_router` | US-002 criteria 6 and 7; US-004 criterion 1. Unresolved citations return `technical_issue` and do not open an item. Exact `supported` returns direct delivery. Any other set returns `waiting` and one item. | Passed |
| Daily count | `test_daily_count_and_next_day_reset` | US-002 criterion 12. The 201st question is processed, `exceeded_200` is set, and the body has no capacity refusal. The next calendar day starts at 1. The prior supported read stays available. | Passed |
| Cost record | `test_cost_record_stops_at_twenty_cents` | US-002 criterion 10; US-004 criterion 12. A running total already at 20 cents skips the draft and returns the technical-issue sentence. A total of 21 cents is `technical_issue` with `recorded_cost` 0.21. A total of 20 cents stays `supported`. | Passed |
| `elapsed_ms`, `performance_miss`, `failure_identity` | `test_elapsed_and_failure_identity` | US-002 criterion 10; US-003 criteria 4 and 5. 5000 ms is not a miss. 5001 ms on `supported` sets `performance_miss`. The same elapsed time on `technical_issue` does not. A length stop is `technical_failure` with the FR-11 sentence and no approval item. A provider timeout is `waiting`, `failure_identity=provider_timeout`, and is not that sentence. | Passed |
| Waiting until Record approval, including a day change | `test_waiting_persists_until_approval_and_replacement_rules` | US-003 criteria 1, 2, and 7; US-004 criteria 7, 8, and 14. | Passed |
| Replacement of an open draft | `test_waiting_persists_until_approval_and_replacement_rules` and `test_supported_answer_rejects_replacement_and_timeout_needs_a_body` | US-004 criteria 14, 15, and 16. A trimmed non-empty body is stored. Question, source references, and reason set stay. The customer read stays `waiting` with no answer. Approval delivers the replacement and sets `sender` to `representative`. An empty replacement is rejected. A later edit and a second approval are rejected. A `supported` answer rejects replacement. A timeout with no body rejects approval until a replacement is stored. | Passed |
| Store failure while opening a timeout item | `test_store_failure_on_timeout_is_technical` | US-003 criteria 4 and 5. Disposition is `technical_issue`, identity is `technical_failure`, and no approval item is opened. | Passed |
| YAML tool names and secret redaction | `test_yaml_tools_and_secret_redaction` | US-002 criterion 8. Classify tools are `fixture_search`. Draft context is the classify task. Both tasks name their pydantic output. `redact` replaces `OPENAI_API_KEY` when that variable is set, and leaves other text unchanged. | Passed |

Failure paths exercised in this stage: schema miss, unresolved citation, failing claim, cost at the cap, cost over the cap, length stop, provider timeout, empty replacement, replacement after approval, replacement of a supported answer, approval with an empty body, and a store failure on timeout.

Frontend unit checks were not run. `app/frontend/package.json` has `dev`, `build`, and `preview`. It has no unit test script, and the tree has no frontend unit test file. SAD §9 places this unit list on the workflow functions above.

`app/backend/tests/test_workflow.py` also contains checks. Those functions call the HTTP client, so they stay with `*test-integration`. This stage did not run that file.

## Integration

Command, from `app/backend`, using `.venv`:

`python -m pytest tests/test_integration.py -q`

Result: 9 passed, 1 warning, in 0.61s. `MSCS_MODEL_MODE=stand-in`. CrewAI was not imported. A live model call was not made. The warning is Starlette’s note that `httpx` with `TestClient` is deprecated in favor of `httpx2`. The checks still completed.

The React client in `app/frontend/src/api/client.ts` was not executed. These checks call the same paths, methods, JSON bodies, and `X-Role` header that client sends. The browser hop is `*verify-flow`.

| Check | Test | Acceptance mapping | Result |
|-------|------|--------------------|--------|
| Liveness does not count a question or return a key | `test_health_does_not_count_or_read_a_key` | SAD §4 health route. Not a story criterion. | Passed |
| Role gates and an empty submit | `test_role_gates_and_empty_submit` | US-001 criteria 1 and 2. A customer submit starts the workflow. A representative or other role receives HTTP 403. An empty question is HTTP 400 and does not count. A blank `X-Role` is the customer. The customer cannot open, replace, or approve. | Passed |
| Supported submit runs classify, then draft, on fixture search | `test_supported_path_runs_classify_then_draft_on_fixture_search` | US-002 criteria 1, 3, 4, 7, and 10. Steps are submit, classification, source references, draft, disposition. Source is `ART-PAY-01`. No approval item. Elapsed time is under 5 seconds. Recorded cost is at most 20 cents. Unknown JSON fields are ignored. | Passed |
| Escalation fixtures, one item, loan facts kept out of the tool result and the HTTP bodies | `test_escalation_fixtures_open_one_item_without_loan_facts` | US-004 criteria 1, 3, 4, 5, 10, and 11. Balance, notice of error, qualified written request, and request for information record customer-specific loan information. The late fee records cannot be determined to be safe. The two-reason question records both and not `supported`. A definition question is supported from `ART-NOE-01`. | Passed |
| Read, replace, and record approval | `test_read_replace_and_approval_over_http` | US-003 criteria 1, 2, and 7; US-004 criteria 7, 8, 13, 14, 15, and 16. A missing question and a missing approval item are HTTP 200 with `found: false` and no disposition. | Passed |
| Replacement does not enter the crew | `test_replacement_does_not_call_the_crew` | US-004 criterion 14. After the submit draft, a `PUT` replacement leaves the draft call count at 1. The customer read stays `waiting`. | Passed |
| Rejected edit of a supported answer, and a duplicate id | `test_rejected_edits_and_duplicate_submit` | US-004 criterion 16; US-002 criterion 7. HTTP 400. The stored supported answer is unchanged. | Passed |
| Technical-failure and provider-timeout envelopes | `test_http_envelopes_for_technical_failure_and_timeout` | US-003 criteria 4 and 5. Length stop is `technical_issue`, the FR-11 sentence, and no approval item. Provider timeout is `waiting` with `failure_identity=provider_timeout` and no answer on the customer read. | Passed |
| Cost stop skips the draft; the 201st question is processed | `test_cost_stop_and_201st_question_over_http` | US-002 criteria 10 and 12; US-003 criterion 4. A running total already at 20 cents does not call draft and returns the technical-issue sentence. The 201st submit is `supported`, sets `exceeded_200`, and has no capacity refusal. | Passed |

`app/backend/tests/test_workflow.py` was not the file this stage ran. The HTTP checks live in `tests/test_integration.py`.

## Smoke

Command, from `app/backend`, using `.venv`:

`python -m pytest tests/test_smoke.py -q`

Result: 7 passed, 1 warning, in 0.77s. `MSCS_MODEL_MODE=stand-in`. CrewAI was not imported. A live model call was not made. The same Starlette `httpx` deprecation warning appeared. The checks still completed.

The hidden expected result is a table in `tests/test_smoke.py`. Each request sends `question` and `question_id` only. The stand-in classifies from fixture search. It does not read that table.

| Check | Test | Acceptance mapping | Result |
|-------|------|--------------------|--------|
| Supported fixture | `test_fr10_supported_direct_delivery` | FR-10; US-002 criteria 1, 4, 5, 7, and 10. Recorded set is exactly `supported`. The policy claim is in `ART-PAY-01`. No approval item. Under 5 seconds. Recorded cost at most 20 cents. | Passed |
| One question for each escalation condition, plus notice of error, qualified written request, and request for information | `test_fr10_each_escalation_alone_and_the_written_requests` | FR-10; US-004 criteria 1, 3, 4, 10, and 11. Each recorded set matches the hidden set, does not contain `supported`, and opens one approval item. The customer body has no answer. Loan facts are not in the draft. | Passed |
| Two escalation reasons, one item | `test_fr10_two_reasons_are_one_item` | FR-10; US-004 criteria 1 and 11. The set is customer-specific loan information and cannot be determined to be safe. | Passed |
| Workflow cannot complete | `test_fr11_technical_failure_is_logged_without_a_secret` | FR-11; US-003 criteria 4, 5, and 6. The customer body is the FR-11 sentence. No answer and no approval item. The question log names the question id and `technical_failure`. The question text contained the test key; the log and the classify trace store `[REDACTED]`. | Passed |
| 201st question reuses the supported fixture | `test_fr12_201st_reuses_the_supported_fixture` | FR-12; US-002 criterion 12. Disposition stays `supported`. The log sets `exceeded_200` and names the question. No capacity refusal and no technical-issue sentence. | Passed |
| Manual edit of the customer-specific fixture | `test_fr13_replacement_on_one_escalation_fixture` | FR-13; US-004 criteria 14, 15, and 16. An empty replacement is rejected. The stored replacement leaves the question, source references, reason set, and recorded cost unchanged, and adds no prompt-trace line. Approval delivers the replacement, not the workflow draft. A later edit is rejected. | Passed |
| Approval with no edit, on the late-fee fixture | `test_fr13_approval_without_a_replacement_sends_the_workflow_draft` | FR-13; US-004 criterion 8. The customer receives the draft the workflow created. | Passed |

### Visual regression

**Not tested.** `*test-visual` on 2026-12-02 found no Playwright spec, no snapshot directory, and no `test:visual` script in `app/frontend`. The command was not run. `ux-review.md` Human judgment has no open high-severity finding. That review still asks the operator to accept it before the first baseline. This action runs an existing suite. It does not take the first baseline. A green visual run would not be a Human judgment pass.

## End-to-end

The browser at `http://127.0.0.1:5173/` called the Workflow API through the Vite proxy to `http://127.0.0.1:8000`. Both servers were already up. The API health body was `{"status":"live"}`. Question ids came back as `q-` plus twelve hex characters, which is the backend id, and the question log recorded the same ids. CrewAI was not imported. A live model call was not made.

Role is `sessionStorage` key `role`. This browser already held `representative` on arrival. The check set `customer` or `representative` before each page load. A missing value was not re-tested here.

| Check | What the browser showed | Acceptance mapping | Result |
|-------|-------------------------|--------------------|--------|
| Empty submit | Stayed on `/customer`. Alert “Enter a question before submitting.” Submit stayed available. | US-001 criterion 3. The workflow does not start. | Passed |
| Supported question | Submit of “What can a monthly mortgage payment include?” went to `/customer/questions/q-7576d5bb8bd3`. The page showed “The answer was delivered.”, “A monthly mortgage payment can include principal and interest.”, and `ART-PAY-01`. No waiting banner and no approve control. A reload showed the same answer. | US-001 criterion 1; US-002 criteria 1, 4, and 7. | Passed |
| Customer-specific question | Submit of “What is my balance?” went to `/customer/questions/q-1aca99a1639b`. Heading “Waiting on review” and the waiting sentence. The draft was absent. | US-003 criteria 1 and 2; US-004 criteria 3 and 10. | Passed |
| Empty open | Stayed on `/representative/review`. Alert “Enter a question id.” | US-004 criterion 8, the open control. | Passed |
| Open the waiting item | `/representative/review/q-1aca99a1639b` showed the question, the workflow draft, “Proposed. This draft has not been sent.”, and sources “None.” The reason set was not on the page. | US-004 criteria 5, 6, and 8. | Passed |
| Blank replacement | Spaces in the draft stayed on the page. Alert “Enter draft text before saving.” Banner stayed Proposed. | US-004 criterion 16. | Passed |
| Save replacement | Banner became “Replacement saved. This draft has not been sent.” The question was unchanged. A customer reload still showed waiting and did not show “Reviewed text.” | US-003 criterion 1; US-004 criterion 14. | Passed |
| Approve and send | Confirm said “The customer will receive this draft as it stands.” After confirm, the page was “Sent. The customer has this same draft.” with “Reviewed text.” Save and Approve were absent. The question log’s later line has `sender` `representative`, `draft_body` “Reviewed text.”, and the same steps as the submit. | US-004 criteria 8, 13, and 15. | Passed |
| Customer re-read | Waiting stayed visible with “Checking for an answer…” and Check disabled. The page then showed “The answer was delivered.” and “Reviewed text.” The waiting banner was gone. Sources read “None.” | US-003 criterion 7; US-004 criterion 15. | Passed |
| Unknown customer id | `/customer/questions/not-a-real-id` showed “No result for this question id.” and “Ask a question”. Waiting, a draft, Check, and the technical-issue sentence were absent. | UX-019. | Passed |
| Wrong role | A customer on `/representative/review` saw “This page is for a support representative.” and “Ask a question”. A representative on `/customer` saw “This page is for a mortgage customer.” and “Open an approval item”. The other role’s form was absent. | SAD §4 role check. | Passed |
| Unknown approval id | `/representative/review/not-a-real-id` showed “No approval item for this question id.” The draft was absent. | US-004 criterion 8. | Passed |

The technical-issue screen was not exercised. The running API uses the stand-in, and that stand-in does not stop as `technical_failure`. FR-11 remains covered by `tests/test_smoke.py`. The late-fee conflict, the two-reason question, and the three written-request questions were not repeated in the browser. Keyboard-only operation was not run.

## Sources

- `project-context/1.define/sad.md` — §9 unit list and the evaluation criteria table. This action did not run the eval suite.
- `project-context/1.define/user-stories/US-001.md`, `US-002.md`, `US-003.md`, `US-004.md` — numbered acceptance criteria. No `AC-*` identifiers.
- `project-context/1.define/prd.md` — FR-10, FR-11, FR-12, and FR-13. The hidden result stays in the test.
- `project-context/2.build/backend.md` — route table, stand-in mode, store test hooks, and the technical-issue versus timeout split.
- `project-context/2.build/integration.md` — paths, methods, and `X-Role` the React client sends.
- `app/frontend/src/api/client.ts` — the client was not executed. Its paths match the HTTP checks.
- `aamad.config.yml` — `project.mode: greenfield`, `runtime.target: crewai`. `testing.require_visual_regression` is not set.
- `app/backend/tests/test_unit.py` — the 13 unit checks.
- `app/backend/tests/test_integration.py` — the 9 integration checks.
- `app/backend/tests/test_smoke.py` — the 7 acceptance fixtures.
- `project-context/2.build/ux-review.md` — Human judgment has no open high-severity finding. Playwright is not set up. The first baseline waits for operator acceptance.
- `app/backend/tests/conftest.py` — stand-in mode and a clean store for each test.
- `.cursor/rules/adapter-crewai.mdc` — YAML config and sequential process. Live kickoff was not part of either stage.

## Assumptions

- `AAMAD_TARGET_RUNTIME` is unset. Resolution uses `aamad.config.yml` `runtime.target`, which matches the adapter default `crewai`.
- A check is a unit check when it calls a Python function and does not send HTTP. The same behavior through the Workflow API is integration.
- The stand-in is the fixture path for the 201st-question check and for the sequential classify-then-draft path. It does not read a hidden expected result.
- A scripted runner is a test double for the two model tasks. It is how the HTTP stage observes a skipped draft and a replacement that does not enter the crew. The FR-11 fixture uses a length stop on that double because the stand-in does not itself stop as `technical_failure`. It is not the live CrewAI kickoff.
- Story criterion numbers are the acceptance ids available. `AC-*` labels were not invented.
- `quality.require_evals` remains the 1.0 default. Evals are `*run-evals`, not this action.
- `testing.require_visual_regression` is not set. Visual regression is still recorded, and the result of this run is not tested.
- Question logs for these fixtures are appended to `project-context/2.build/logs`. `logutil.py` does not read `MSCS_LOG_DIR`.

## Open Questions

- None that change the unit, integration, smoke, or end-to-end pass rule. Evals and `*verify-change` are later QA actions. The technical-issue screen was not part of this browser pass.
- The first Playwright baseline is waiting on the operator’s acceptance of `ux-review.md`. This action did not create snapshots.
- Live CrewAI tool binding was not executed. `backend.md` records that CrewAI 1.15.48 requires Python below 3.14, and this machine’s interpreter is 3.14. The stand-in searched the fixture tool. The unit stage checked the YAML names.

## Audit

- Timestamp: 2026-12-02T19:22:45-05:00
- Persona id: `qa-eng`
- Action: `test-unit`
- Resolved runtime: `crewai`. `AAMAD_TARGET_RUNTIME` was unset. `aamad.config.yml` `runtime.target` is `crewai`. The adapter default is `crewai`. Warning: the environment variable was unset, so the config value was used; it matches the default.
- Command: `.venv` `python -m pytest tests/test_unit.py -q` from `app/backend`. 13 passed in 0.12s.
- Model: none. Temperature, max tokens, and a live crew were not used. `MSCS_MODEL_MODE=stand-in`.
- Prompt trace: omitted. This action ran local unit checks. It is not a production model response.
- Scope honored: unit stage and this file. Integration, smoke, evals, visual regression, and `*verify-change` were not run. No change to the PRD, SAD, or Review artifacts.

- Timestamp: 2026-12-02T19:25:53-05:00
- Persona id: `qa-eng`
- Action: `test-integration`
- Resolved runtime: `crewai`. `AAMAD_TARGET_RUNTIME` was unset. `aamad.config.yml` `runtime.target` is `crewai`. The adapter default is `crewai`. Warning: the environment variable was unset, so the config value was used; it matches the default.
- Command: `.venv` `python -m pytest tests/test_integration.py -q` from `app/backend`. 9 passed, 1 warning, in 0.61s.
- Model: none. Temperature, max tokens, and a live crew were not used. `MSCS_MODEL_MODE=stand-in`.
- Prompt trace: omitted. This action ran local HTTP checks. It is not a production model response.
- Scope honored: integration stage and this file. The React client was not executed. Smoke, evals, visual regression, and `*verify-change` were not run. No change to the PRD, SAD, or Review artifacts.

- Timestamp: 2026-12-02T19:34:48-05:00
- Persona id: `qa-eng`
- Action: `qa`
- Resolved runtime: `crewai`. `AAMAD_TARGET_RUNTIME` was unset. `aamad.config.yml` `runtime.target` is `crewai`. The adapter default is `crewai`. Warning: the environment variable was unset, so the config value was used; it matches the default.
- Command: `.venv` `python -m pytest tests/test_smoke.py -q` from `app/backend`. 7 passed, 1 warning, in 0.77s.
- Model: none. Temperature, max tokens, and a live crew were not used. `MSCS_MODEL_MODE=stand-in`.
- Prompt trace: the API wrote redacted classify lines for these fixtures under `project-context/2.build/logs/prompt-trace.jsonl`. This artifact is not a production model response.
- Visual regression: not tested. No spec and no snapshot directory. The first baseline was not taken.
- Scope honored: smoke fixtures, this file, and the visual-regression row in `ux-review.md`. Evals and `*verify-change` were not run. No change to the PRD, SAD, or Review artifacts.

- Timestamp: 2026-12-02T19:39:07-05:00
- Persona id: `qa-eng`
- Action: `test-visual`
- Resolved runtime: `crewai`. `AAMAD_TARGET_RUNTIME` was unset. `aamad.config.yml` `runtime.target` is `crewai`. The adapter default is `crewai`. Warning: the environment variable was unset, so the config value was used; it matches the default.
- Command: not run. `app/frontend/package.json` has no visual script. No spec and no snapshot directory.
- Visual regression: not tested. The first baseline was not taken.
- Prompt trace: omitted. This action did not call a model.
- Scope honored: the visual-regression row in this file and in `ux-review.md`. No snapshots were written. No change to the PRD, SAD, or Review artifacts.

- Timestamp: 2026-12-02T19:47:07-05:00
- Persona id: `qa-eng`
- Action: `verify-flow`
- Resolved runtime: `crewai`. `AAMAD_TARGET_RUNTIME` was unset. `aamad.config.yml` `runtime.target` is `crewai`. The adapter default is `crewai`. Warning: the environment variable was unset, so the config value was used; it matches the default.
- Browser: Cursor browser at `http://127.0.0.1:5173/`, Workflow API at `http://127.0.0.1:8000`. Both were already running.
- Model: none. A live crew was not used. The question log shows the stand-in draft for `q-1aca99a1639b` and the later approved line with `sender` `representative`.
- Prompt trace: the API wrote its usual classify and draft lines for these two submits. This artifact is not a production model response.
- Scope honored: the browser path from ask, through review and approval, back to the customer read. The technical-issue screen, the other FR-10 questions, and keyboard-only operation were not run. No change to the PRD, SAD, or Review artifacts.
