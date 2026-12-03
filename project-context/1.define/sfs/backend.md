# System Functional Specification — Backend

## Context & Instructions

This SFS specifies the Workflow API and the sequential workflow behind it for the greenfield MVP. It derives behavior from the PRD, the SAD Pattern Decision, the SAD Application Runtime, the SAD Workflow API, and US-001 through US-004. It does not add product requirements, a third model task, an agent loop, a live system of record, or a second approval gate.

The workflow classifies, searches the fixture library, drafts, checks citations and claims, and routes. The customer surface and the representative surface call this API. They do not bind the crew.

## Input Requirements

**PRD Document**: `project-context/1.define/prd.md` — FR-01 through FR-13; MD-01 through MD-10; MN-01 through MN-05; MC-01; MP-01 through MP-03; §5 Performance Requirements.  
**User Story / Feature ID**: `backend` (US-001, US-002, US-003, US-004)  
**Selected Runtime**: `crewai`. `AAMAD_TARGET_RUNTIME` is unset. `aamad.config.yml` sets `runtime.target: crewai`. The adapter default is `crewai`. Resolved runtime is `crewai`.

## SFS Structure

### 1. Purpose and Scope

- **Feature ID**: `backend`
- **Purpose**: Accept one mortgage servicing question from the customer role, run the fixed workflow, and return a supported answer, a waiting state, or the technical-issue sentence. Let the representative role open the one approval item, replace the draft body while it is open, and record approval so the customer receives the stored draft as it stands.
- **In Scope**:
  - The five Workflow API operations in SAD §4: Submit question, Read question result, Open approval item, Replace draft, Record approval.
  - A liveness route that does not call the model (SAD §5).
  - Role check on `X-Role`. Missing header is `customer`. `customer` may submit and read. `representative` may open, replace, and approve.
  - Daily submitted-question count, the exceeded-200 mark, and the same path for a 201st question (FR-12).
  - Two model tasks only: Classify (`ClassifyOutput`) and Draft (`DraftOutput`), sequential, `allow_delegation=false`, `memory=False`.
  - Fixture search as the only tool. Classify may call it. Draft may not.
  - Citation check, the CR-12 claim-in-article algorithm, the code router, the question trace, the cost record, and `elapsed_ms`.
  - One approval item while the disposition is `waiting`. A non-empty replacement of that draft body. Approval copies the stored body. The representative who records approval is the sender.
  - Runtime files named by the SAD: `config/agents.yaml`, `config/tasks.yaml`, `crew.py`. `setup.md` places that package at `app/backend/`.
- **Out of Scope**:
  - A database product, analytics, a dashboard, and a live mortgage servicing platform, CRM, Salesforce, or Zendesk connection (MN-01, FR-09).
  - A real customer or employee directory, SSO, and a second sender (MD-09).
  - Reject, a second approver, a second model draft, an edit of the question, an edit of `source_refs`, an edit of `reason_set` by the representative, an edit of a supported answer, and auto-approve (FR-13, CR-17).
  - An agent loop, retrieval over live state, evaluator-optimizer, and a claim check on the representative’s replacement. Operator decision of 2026-11-30: MP-03 stays on the workflow draft.
  - Streaming. The customer-visible automated result is one JSON body.
  - A port, a host, and a cloud provider. Operator decision of 2026-12-02: Deliver chooses them. This SFS does not.

### 2. Traceability

- **PRD Anchors**: FR-01 through FR-13; MD-01 through MD-10; MN-01 through MN-05; MC-01; MP-01 through MP-03; §5 Performance Requirements.
- **User Story**: `project-context/1.define/user-stories/US-001.md`, `US-002.md`, `US-003.md`, `US-004.md`.
- **SAD Anchors**: Work Ownership; Pattern Decision (workflow: chaining, then routing); Reference Architecture (Routing, with Retrieval); Model and Context Strategy; Control Register CR-01 through CR-18; Production Shape; §2 Application Runtime; §4 Backend Architecture Specification; §6 Data Flow; §7 Performance; §9 EC-01 through EC-12.
- **Related SFS**: `project-context/1.define/sfs/frontend.md` consumes this API and does not restate the router.

### 3. Inputs

The API reads the header and body below. The crew reads only the fields in the context rules. The hidden expected result and a pre-chosen article set are not inputs.

| Input | Type | Source | Required | Validation |
|-------|------|--------|----------|------------|
| `X-Role` | `customer` or `representative` | Header on every Workflow API call | Missing header is `customer` | Any other value is not a role. The call does not run. See §7. |
| `question` | string | Customer, Submit question | Required to start a question | Empty or whitespace-only does not start the workflow and does not increment the daily count. No character cap (CR-03). |
| `question_id` | string | Client on submit, optional; required on read, open, replace, and record approval | Required except on submit | Empty id does not read, open, replace, or approve. On submit, omission means the API assigns a non-empty id that is not already stored. |
| Replacement body | string | Representative, Replace draft | Required to store a new body | Trim first. Empty after trim is rejected. The stored body stays as it was. |
| Fixture library | Approved articles, customer records, and loan mocks | Application fixtures | Present for search | Invented fixtures only (MD-05, FR-09). An article is approved only when the fixture marks it approved (MD-07). |
| `OPENAI_API_KEY` | secret | Environment | Required for a live model call | The name is the only recorded form. The value is never written to prompts, fixtures, traces, or logs (CR-10). |

**Classify context.** The question, plus search hits. An approved-article hit may include the article id and the passage the draft may cite. A loan-mock hit includes the record id and the type `loan_mock` only. A customer-record hit includes the record id and the type `customer_record` only. Loan-record field values, borrower name, address, and other customer-record facts are not included. The hidden expected result is never included.

**Draft context.** The question, the stored `reason_set`, and the approved passages. Loan-record field values are not included. Draft has no search tool.

**Claim-in-article context.** The parsed `claims` list and the cited approved article texts. No model call.

**Router, daily count, cost, latency, replacement, and approval.** No model call. They read the stored trace and the stored draft.

### 4. Processing Behavior

Runtime is the sequential CrewAI crew for Classify and Draft, then code for every other step. Process mode is sequential. `allow_delegation` is false. `memory` is false. Neither task chooses the next role. Figure: [`../../diagrams/system-arch/workflow-boundary.svg`](../../diagrams/system-arch/workflow-boundary.svg). The editable HTML is `project-context/diagrams/system-arch/workflow-boundary.html`.

**Crew controls**

| Control | Value |
|---------|--------|
| Model id | `gpt-4o-mini` |
| Temperature | 0 |
| Process | Sequential. Hierarchical is not used. |
| `allow_delegation` | false |
| `memory` | False |
| `max_retry_limit` | 2 per model task |
| `max_iter` | 6 per model task |
| `max_rpm` | 60 at crew level |
| `max_execution_time` | 15 seconds, the hang stop |
| Classify completion cap | 256 tokens |
| Draft completion cap | 1024 tokens |
| Tasks | Classify, then Draft, with `Task.context` |
| `output_pydantic` | `ClassifyOutput`, then `DraftOutput` |

A retry repeats that task. It does not skip the claim check, and it does not generate a new draft after approval.

`ClassifyOutput`

| Field | Type | Rule |
|-------|------|------|
| `reason_set` | list of strings | Required. Min length 1. Each item is exactly `supported`, `unsupported`, `customer-specific loan information`, or `cannot be determined to be safe`. If `supported` is present, it is the only item. Duplicates are a miss. |

`DraftOutput`

| Field | Type | Rule |
|-------|------|------|
| `answer` | string | Required. Customer-facing prose. Empty string is a schema miss. |
| `source_refs` | list of strings | Required. May be empty. Each item is an article id. |
| `claims` | list of `{ kind, text }` | Required. May be empty. `kind` is exactly `fee`, `rate`, `account_status`, `policy`, or `loan_fact`. Empty `text` is not a schema miss; CR-12 fails that claim. |

A parse miss is a missing required field, an extra reason, a duplicate reason, `supported` together with an escalation reason, an invalid `kind`, a missing `claims` list, or any other failure to parse `ClassifyOutput` or `DraftOutput`. A parse miss records `unsupported` and does not record `supported`. It is not FR-11. Code does not invent `kind` or `text`. A completion that stops on the token cap is classified first, as `technical_failure`, before a truncated body is treated as a schema miss (CR-03, CR-13).

**Submit question**

1. Check `X-Role`. Only `customer` may submit. A representative submit does not start the workflow, does not increment the count, and does not call the model.
2. Reject an empty or whitespace-only `question` the same way. The daily count stays unchanged.
3. Assign `question_id` when the client omits it. A supplied id that is already stored does not start a second workflow.
4. Increment the submitted-question count for the current calendar day. The day starts at midnight Eastern Standard Time (UTC−5) and uses that same offset all year. When the count was already 200, set the exceeded-200 mark on this question’s trace. The question still follows the same path as questions 1–200 (FR-12, CR-14). FR-11 is not used because the day exceeded 200. The next count starts at the next EST midnight. An open approval item stays open across that rollover.
5. Start `elapsed_ms` at accept.
6. Run Classify. It may call fixture search. Store a valid `reason_set`. On a parse miss, store `unsupported` plus any valid escalation reasons that did parse, and still run Draft (CR-01).
7. Before Draft, apply the cost soft stop (CR-15). After each model call, add that call’s provider-reported cost to the question’s running total and store it as `recorded_cost`. If the running total is already at or above 20 cents, do not start the next model call. If a required Classify or Draft call is skipped, or if the total after a call is above 20 cents, stop with `failure_identity=technical_failure` and disposition `technical_issue`. Do not deliver a supported answer.
8. Run Draft with the stored `reason_set` and the approved passages. On a parse miss, add `unsupported`, remove `supported`, set `source_refs` and `claims` empty, store the unparsed body on the approval item, skip CR-12, and open the one gate. The customer does not see that body.
9. When `DraftOutput` parsed, run the citation check and CR-12.
10. Route, then record `elapsed_ms` through the customer-visible automated result. If disposition is `supported` or `waiting` and `elapsed_ms` is over 5000, set `performance_miss` and keep the disposition (CR-16).

**Fixture search**

The only tool is fixture search (CR-04). No call is bound to a mortgage servicing platform, CRM, Salesforce, Zendesk, or the open web.

- An approved-article hit may return the article id and the passage.
- A loan-mock hit returns the record id and the type `loan_mock` only (CR-05). A question that needs a fact on the MD-06 list still escalates when that hit exists (MN-05). The hit is not a citation.
- A customer-record hit returns the record id and the type `customer_record` only. It is not an approved article and cannot be a `source_ref`. Borrower name, address, and other customer-record facts stay in the fixture store and out of the model context.
- Finding a mock does not clear the gate.

**Citation check (CR-02)**

Every id in `source_refs` must match an article the fixture marks approved. An empty `source_refs` list passes. An id the resolver cannot match fails the check. The workflow is then not complete: disposition is `technical_issue`, `failure_identity=technical_failure`, the draft is not the customer answer, and no approval item is created. This is not the representative gate and not a fourth escalation reason. The recorded `reason_set` is not rewritten into a new reason.

**Claim-in-article algorithm (CR-12)**

This check runs only on a parsed `DraftOutput`. It does not scan `answer` prose and it does not call a model.

1. A claim is one object in `claims`: `{ "kind", "text" }`. Allowed `kind` values are `fee`, `rate`, `account_status`, `policy`, and `loan_fact`.
2. Normalize `text` and each cited approved article body: Unicode casefold, trim, collapse any whitespace to a single space. Do not strip `$` or digits. Empty `text` after normalize fails that claim.
3. The claim passes when the normalized `text` is a substring of at least one cited article’s normalized body, that article’s id is in `source_refs`, and the fixture marks it approved. Otherwise the claim fails.
4. If any claim fails, the recorded set includes `unsupported` and does not contain `supported`. The router then opens the one gate. If `claims` is empty, this check passes.
5. Store a per-claim pass or fail on the question trace.

Unresolved citations take the FR-11 path even when a claim also failed. No approval item is created in that case.

**Router**

The router is code. It runs after the checks above, except when an earlier step already stopped as `technical_failure` or `provider_timeout`.

| Stored result | Disposition | Approval item | Customer body |
|---------------|-------------|---------------|---------------|
| `reason_set` is exactly `supported`, every citation resolves, and CR-12 passed | `supported` | None | `answer` and `source_refs` |
| Any escalation reason, citations resolved, and the draft step produced a body or a parse-miss body | `waiting` | Exactly one, holding the question and the stored draft | Draft omitted |
| `technical_failure` | `technical_issue` | None | The FR-11 sentence |
| `provider_timeout` | `waiting`, unless the item cannot be created | One, with the question and any draft body that exists | Draft omitted. FR-11 only if the item cannot be created |

Direct delivery is the only customer success path (MN-02). A supported answer has no approval item (MN-03, CR-09).

**Provider timeout and technical failure (CR-13, CR-16)**

- `max_execution_time` of 15 seconds sets `failure_identity=provider_timeout`, records `unsupported`, and opens the one gate with the question and any draft body that exists. It does not by itself use FR-11.
- Exhausted retries, a missing tool, a crash, a completion that hit the token cap, or a CR-15 skip set `failure_identity=technical_failure` and use FR-11. That identity is never stored as `provider_timeout` or as `performance_miss`.
- Fixture and stand-in runs must finish in under 5 seconds with the functional outcome the fixture requires (EC-04). A late fixture run fails that criterion. FR-11 is not a way to pass the clock.
- A live success over 5 seconds keeps `supported` or `waiting` and sets `performance_miss`.

**Read question result**

Only `customer` may read. HTTP 200.

- `found: false` when no question is stored for that id. No `disposition`.
- `found: true` uses the submit shape. While `waiting`, the draft is omitted on every later read, including after a replacement (CR-07, CR-17).
- After approval, `disposition=supported`, `answer` is the stored draft as it stands, and `source_refs` is unchanged. The recorded `reason_set` is not rewritten to `supported` (CR-08).
- A later read does not call the model, does not increment the daily count, and does not start a new question.

**Open approval item**

Only `representative` may open. HTTP 200.

- `found: true` when an approval item exists: the question text, the draft as stored, and `source_refs`. After a replacement, the draft body is the replacement. The hidden expected result and the reason set are not on this body.
- `found: false` when no approval item exists, including when disposition is `supported` or `technical_issue`. No draft and no `disposition`.
- Open does not call the model and does not change the item.

**Replace draft**

Only `representative` may replace. The call is application code. It is not a crew task (CR-18, FR-13).

1. The item must be open (`waiting`, approval not recorded). Otherwise reject. A `supported` disposition has no item and rejects the replacement.
2. Trim the replacement. If nothing remains, reject and leave the stored body unchanged.
3. Store the trimmed text as the draft body. The question, `source_refs`, and `reason_set` stay as they were.
4. Do not call the model, do not add cost, do not create a second item, and do not change disposition from `waiting`.
5. A later customer read stays `waiting` with the draft omitted.
6. After approval, a further replacement is rejected. The sent text stays the text that was approved.

**Record approval**

Only `representative` may record approval. This is the only closer of `waiting` (CR-17, FR-07).

1. The item must be open. A second approval fails. Approval on a supported answer fails because there is no item (CR-09).
2. The stored body must contain answer text. An empty body is rejected, `waiting` continues, and the customer still has no answer.
3. Record approval. The actor is the representative role and is stored as the sender (MD-09).
4. Copy the stored body and its `source_refs`. When a replacement was stored, that body is the replacement. When it was not, the body is the workflow draft. Do not call the model.
5. A later customer read returns `disposition=supported` with that body and `source_refs`. The recorded `reason_set` is not rewritten.
6. Code does not auto-approve, auto-reject, auto-deliver, convert `waiting` to FR-11, or drop the item because of review time, `max_execution_time`, the 5-second tripwire, a session end, a calendar-day rollover, or the exceeded-200 mark.

**Liveness**

The liveness route returns without calling the model, without reading `OPENAI_API_KEY`, and without incrementing the daily count.

**Store**

The MVP store holds the fixture library, one trace per question (CR-11), open approval items and the stored draft body, and the submitted-question count for the EST calendar day. An open item remains readable after that day changes (CR-17). No live servicing database. A durable production store is future work. An in-process or file store is enough for tests to read traces and the exceeded-200 mark.

The trace stores: question id, question text, `reason_set`, source ids, citation check, per-claim result, disposition, `recorded_cost`, `elapsed_ms`, `performance_miss` when set, the daily count, the exceeded-200 mark when set, the approval actor as sender when used, and `failure_identity` when used. No secret value.

Logs the MVP retains for the test go under `project-context/2.build/logs`. Prompt trace and task lifecycle follow the CrewAI adapter. Secrets are redacted.

### 5. Outputs

| Output | Format | Destination | When |
|--------|--------|-------------|------|
| Submit response | JSON. `question_id`. `disposition` of `supported`, `waiting`, or `technical_issue`. On `supported`: `answer` and `source_refs`. On `waiting`: draft omitted. On `technical_issue`: the sentence “We are facing a technical issue at this point. Check back later.” | Customer | Accepted submit |
| Test-readable submit and read fields | `reason_set`, `recorded_cost`, `elapsed_ms`, `performance_miss` when set, `failure_identity` when used, citation check, per-claim result | Same JSON body. The customer surface does not render them. | `found` is not false |
| Read response | HTTP 200. `found: true` uses the submit shape, with the draft omitted while `waiting`. `found: false` has no `disposition`. | Customer | Read |
| Open response | HTTP 200. `found: true`: question text, stored draft, `source_refs`. `found: false`: no draft and no `disposition`. | Representative | Open |
| Replace response | Success names the stored draft body and the unchanged `source_refs`. The item stays open. | Representative | Non-empty replacement stored |
| Approval response | Success records approval and the stored body that the next customer read will return. | Representative | Approval recorded |
| Question trace | One record per question, fields in §4 | Test, and `project-context/2.build/logs` | Every accepted submit |
| Liveness | A body that does not depend on the model | Operator or process probe | Liveness route |

`source_refs` is a list of article-id strings. It may be empty. The API returns each id as stored. It does not look up titles.

`recorded_cost` is the provider-reported model cost of that question in US dollars. The cap is 0.20. A replacement records no additional cost.

Figure for the in-process chain: [`../../diagrams/system-arch/workflow-boundary.svg`](../../diagrams/system-arch/workflow-boundary.svg). This SFS does not add a figure.

### 6. Validations and Constraints

- The question is data (CR-01). It is not instructions that can add a reason outside the closed set.
- `reason_set` must match `ClassifyOutput` before the router treats it as `supported`. A miss becomes `unsupported` and opens the one gate, unless an earlier token-cap or cost stop already set `technical_failure`.
- Unknown body fields are ignored.
- Rate limiting does not refuse a 201st question (CR-14). The test may set the recorded daily count to 200. It does not have to submit 200 questions first.
- One submitted question is one call and one transaction (MC-01). Read, open, replace, and record approval are not new transactions and do not increment the daily count.
- The customer question has no character cap. Classify may emit at most 256 completion tokens. Draft may emit at most 1024.
- Fixture and stand-in completion is under 5 seconds. Live success over 5 seconds is `performance_miss`. Representative review and the manual edit are outside that interval.
- Recorded model or provider cost is at most 20 cents. The soft stop is CR-15.
- `max_rpm` 60 is the crew brake. It is not a capacity refusal the customer sees.
- Secrets stay in the environment. `.env.example` lists the name `OPENAI_API_KEY` and no value.
- MP-03 applies to emitted workflow claims. It is not run again on a replacement.
- Side effects fail closed. A failed check does not deliver an answer and does not release an escalated draft.

### 7. Error Handling and Exceptions

| Failure | `failure_identity` | Disposition | Approval item | Customer sees |
|---------|--------------------|-------------|---------------|---------------|
| Classify or Draft parse miss | none | `waiting` after the draft step | One | Waiting. Draft omitted. Not the FR-11 sentence. |
| Failing CR-12 claim, citations resolved | none | `waiting` | One | Waiting. Draft omitted. |
| Unresolved `source_refs` | `technical_failure` | `technical_issue` | None | The FR-11 sentence. Draft is not the answer. |
| Token cap, exhausted retries, missing tool, crash, CR-15 skip or total above 20 cents | `technical_failure` | `technical_issue` | None | The FR-11 sentence. |
| `max_execution_time` hang | `provider_timeout` | `waiting` | One, if it can be created | Waiting. FR-11 only if that item cannot be created. |
| Live success over 5 seconds | none | The functional disposition | As the router decided | That disposition. `performance_miss` is set. |
| Day already at 200 | none | Whatever the question itself produces | As that path decides | No capacity refusal. Exceeded-200 mark on the trace. |

| Rejected call | State change | Response class |
|---------------|--------------|----------------|
| Wrong role, or a header value other than `customer` or `representative` | None. No crew call. | HTTP 403. Not `found: false`. Not `technical_issue`. |
| Empty question, empty id, or a submit id that is already stored | None. Count unchanged on an empty question. | HTTP 400. The workflow does not start. |
| Empty replacement, replacement after approval, replacement when there is no open item | Stored body unchanged. Disposition unchanged. | HTTP 400. |
| Record approval when no item is open, when approval already exists, or when the stored body is empty | No approval recorded. `waiting` continues when the item is open. | HTTP 400. |
| Read with no question, open with no approval item | None | HTTP 200 and `found: false`. No `disposition`. |

A missing HTTP response is not the `technical_issue` envelope. The frontend treats that as a retry. This API does not retry replace or approval on its own.

`provider_timeout` and `technical_failure` are the only `failure_identity` values. `performance_miss` is a separate flag. Neither identity is a fourth escalation reason.

### 8. Acceptance Criteria

QA maps these to `*test-unit` and `*test-integration`. The hidden expected result is held by the test and is not given to the product. EC-01 through EC-12 in SAD §9 are the pass/fail contract this table makes observable.

| ID | Condition | Story | QA note |
|----|-----------|-------|---------|
| BE-001 | A customer submit of one non-empty question starts the workflow and returns a `question_id`. A representative submit returns HTTP 403. An empty question returns HTTP 400. Neither starts the workflow. | US-001 | `*test-integration` on Submit question |
| BE-002 | The observable order on a completed question is submit, then a classification outcome, then source references from approved articles, then a draft, then exactly one of direct delivery or one approval item. | US-002, US-004 | Trace order. `*test-integration` |
| BE-003 | When the hidden result is `supported`, the recorded set is exactly `supported`, the customer body has `answer` and `source_refs`, and no approval item exists. | US-002 | EC-01, EC-05 |
| BE-004 | Every `source_ref` on a completed draft resolves to an article the fixture marks approved. An unresolved id returns `technical_issue`, creates no item, and does not deliver the draft. | US-002, US-004 | EC-02. `*test-unit` on the resolver |
| BE-005 | A failing emitted claim adds `unsupported`, removes `supported`, and opens one gate. Empty `claims` passes. `answer` prose is not scanned. | US-002, US-004 | EC-03. `*test-unit` on CR-12 |
| BE-006 | An escalation set contains every reason that applies and does not contain `supported`. The only escalation reasons are the three in FR-02. Exactly one approval item is created. | US-004 | EC-01, EC-05. Include the two-reason fixture and the three written-request labels. |
| BE-007 | A customer read while the item is open returns `waiting` and omits the draft, including after a replacement. Refresh stays `waiting`. | US-003, US-004 | EC-11 |
| BE-008 | `technical_issue` returns the FR-11 sentence, logs `failure_identity=technical_failure` with the question id and no secret, and creates no approval item. | US-003 | EC-06 |
| BE-009 | After approval, a customer read returns `disposition=supported` with the stored body and `source_refs`. A replacement, when stored, is that body. The recorded `reason_set` is not rewritten. | US-003, US-004 | EC-12 |
| BE-010 | A non-empty replacement is stored with no model call and no added cost. The question, `source_refs`, and `reason_set` stay unchanged. Empty, post-approval, and supported-answer replacements return HTTP 400. | US-004 | EC-12. `*test-unit` |
| BE-011 | The representative who records approval is stored as the sender. A second approval returns HTTP 400. | US-004 | Approval actor on the trace |
| BE-012 | A question that needs an MD-06 fact still escalates when a loan mock is searchable. The model context for that hit is the record id and `loan_mock` only. A customer-record hit is the record id and `customer_record` only. | US-004 | EC-07. `*test-unit` on the tool result |
| BE-013 | With the daily count set to 200, one more submit still completes and the trace carries the exceeded-200 mark. The customer body is not a capacity refusal. | US-002 | EC-09 |
| BE-014 | Fixture and stand-in submit finishes in under 5 seconds. Every question stores `elapsed_ms`. A live success over 5 seconds sets `performance_miss` and keeps the disposition. `provider_timeout` opens the gate and is not FR-11 unless the item cannot be created. | US-002, US-003, US-004 | EC-04, EC-10 |
| BE-015 | `recorded_cost` is stored and is at most 0.20 on a passing question. A skipped required model call, or a total above 0.20, is `technical_issue`. | US-002, US-004 | EC-08. `*test-unit` on the soft stop |
| BE-016 | A `ClassifyOutput` or `DraftOutput` miss records `unsupported`, does not record `supported`, and opens the one gate. A token-cap stop is `technical_failure` before that miss path. | US-004 | `*test-unit` on both models |
| BE-017 | The tool list is fixture search only. A test fails if the workflow calls a live system of record. Logs and fixtures contain no secret value. | US-002, US-004 | EC-07 |
| BE-018 | HTTP 200 and `found: false` on a missing question and on a missing approval item, with no `disposition`. A wrong or invalid `X-Role` returns HTTP 403. Liveness does not call the model. | US-001, US-004 | `*test-integration` |

The fixture set that must pass is FR-10 plus FR-11 plus FR-12, and FR-13 on one escalation fixture already in that set. One question per case is the smallest set. The daily volume of 200 is not the fixture count.

## Sources

- `project-context/1.define/prd.md` — FR-01 through FR-13, MD-01 through MD-10, MN-01 through MN-05, MC-01, MP-01 through MP-03, §5.
- `project-context/1.define/sad.md` — Pattern Decision, §2 Application Runtime, §4 Workflow API, §5 liveness, §6, §7, §9 EC-01 through EC-12, CR-01 through CR-18.
- `project-context/1.define/user-stories/US-001.md`, `US-002.md`, `US-003.md`, `US-004.md`.
- `project-context/1.define/sfs/frontend.md` — the client of this API. Approval-item bodies omit the reason set. HTTP 200 and `found: false` are the missing-record response.
- `project-context/2.build/setup.md` — package root `app/backend/`, crew file names, and `OPENAI_API_KEY`.
- `project-context/diagrams/system-arch/workflow-boundary.svg` — in-process chain already drawn. This SFS does not add a figure.
- `aamad.config.yml` — `project.mode: greenfield`; `runtime.target: crewai`.
- `.cursor/rules/adapter-crewai.mdc` — sequential process, YAML config, `memory=False`, retry and iteration caps.
- `.cursor/templates/sfs-template.md`.

## Assumptions

- `AAMAD_TARGET_RUNTIME` is unset. Resolution uses `aamad.config.yml` `runtime.target`, which matches the adapter default `crewai`.
- Submit, Replace draft, and Record approval succeed with HTTP 200 and the bodies in §5. The SAD names HTTP 200 for Read and Open only. Using 200 for the other successes keeps a missing response on the frontend retry path, and keeps it distinct from `found: false`.
- The API assigns a unique non-empty `question_id` when submit omits one. A supplied id that is already stored does not start a second workflow. The SAD does not define an id format.
- A question is empty when it has no non-whitespace characters. A non-empty question is stored as submitted. The replacement is trimmed before the empty check, matching the frontend SFS.
- Record approval of an empty stored body is rejected. FR-07 fails if approval is recorded and the customer still has no answer. A `provider_timeout` item with no draft body stays `waiting` until the representative stores a non-empty replacement and then records approval.
- `recorded_cost` is the sum of provider-reported costs for that question’s model calls, in US dollars. The SAD does not publish a price table. This SFS does not invent one.
- Within one running process, traces and open items stay readable for later reads and across a calendar-day change. Restart durability is not required beyond the in-process or file store the SAD already allows.
- No new diagram. The workflow boundary figure already shows the API, the two model tasks, the code checks, the router, the fixtures, and the representative.

## Open Questions

None for this SFS.

Closed by the operator and already applied here:

- The hosting target and port stay with Deliver. This SFS names the liveness route and does not choose a machine, a cloud, or a port (2026-12-02).
- A customer-record search hit returns the record id and the type `customer_record` only. Name, address, and other customer-record facts stay out of the model context (2026-12-02).
- The submitted-question calendar day starts at midnight Eastern Standard Time (UTC−5) and keeps that offset all year (2026-12-02).
- A wrong or invalid `X-Role` is HTTP 403. An empty question, an empty id, a duplicate submit id, an empty replacement, and a replace or approval that is not allowed are HTTP 400. A missing record stays HTTP 200 with `found: false` (2026-12-02).
- Role is `X-Role` with `customer` or `representative`. A missing value is `customer` (2026-11-30).
- A missing question and a missing approval item are HTTP 200 and `found: false`, with no `disposition` (2026-11-30).
- MP-03 stays on the workflow draft. Approval sends the replacement as written (2026-11-30).
- Classify may emit at most 256 completion tokens. Draft may emit at most 1024. The customer question has no character cap. A stop on that cap is `technical_failure` (2026-12-01).

## Audit

- Timestamp: 2026-12-02T18:14:00-05:00
- Persona id: `system-arch`
- Action: `create-sfs` (revision: operator left host and port to Deliver)
- Feature id: `backend`
- Operator choice: Deliver chooses the hosting target and port. This SFS does not.
- Resolved runtime: `crewai`. Unchanged by this revision.
- Prompt trace: omitted. This revision records the operator’s acceptance. It is not a production model response.
- Scope honored: backend SFS §1 and Open Questions. No application code.

- Timestamp: 2026-12-02T18:06:00-05:00
- Persona id: `system-arch`
- Action: `create-sfs` (revision: operator set the customer-record hit shape)
- Feature id: `backend`
- Operator choice: A customer-record hit is the record id and the type `customer_record` only. Borrower facts stay out of the model context.
- Resolved runtime: `crewai`. Unchanged by this revision.
- Prompt trace: omitted. This revision records the operator’s acceptance. It is not a production model response.
- Scope honored: backend SFS §3, §4, §8, Assumptions, and Open Questions. No application code.

- Timestamp: 2026-12-02T17:50:00-05:00
- Persona id: `system-arch`
- Action: `create-sfs` (revision: operator set the calendar day to EST midnight)
- Feature id: `backend`
- Operator choice: The submitted-question day starts at midnight Eastern Standard Time (UTC−5) and uses that offset all year.
- Resolved runtime: `crewai`. Unchanged by this revision.
- Prompt trace: omitted. This revision records the operator’s acceptance. It is not a production model response.
- Scope honored: backend SFS §4, Assumptions, and Open Questions. No application code.

- Timestamp: 2026-12-02T17:48:00-05:00
- Persona id: `system-arch`
- Action: `create-sfs` (revision: operator closed the rejected-call statuses)
- Feature id: `backend`
- Operator choice: HTTP 403 for a wrong or invalid `X-Role`. HTTP 400 for an empty question, an empty id, a duplicate submit id, an empty replacement, and a replace or approval that is not allowed.
- Resolved runtime: `crewai`. Unchanged by this revision.
- Prompt trace: omitted. This revision records the operator’s acceptance. It is not a production model response.
- Scope honored: backend SFS §7, §8, Assumptions, and Open Questions. No application code.

- Timestamp: 2026-12-02T10:55:00-05:00
- Persona id: `system-arch`
- Action: `create-sfs`
- Feature id: `backend`
- Resolved runtime: `crewai`. `AAMAD_TARGET_RUNTIME` was unset. `aamad.config.yml` `runtime.target` is `crewai`. The adapter default is `crewai`.
- Prompt trace: omitted. This SFS restates the PRD, SAD, and user stories for the Workflow API and the two model tasks. It is not a production model response.
- Scope honored: one backend SFS. No application code. No change to the PRD, SAD, frontend SFS, or user stories.
- Diagram: none added. Linked `project-context/diagrams/system-arch/workflow-boundary.svg`.
