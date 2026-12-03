# Integration — Mortgage Servicing Customer Support

## Context & Instructions

This is the wire specification for the MVP primary flow. It says how the four UI routes call the Workflow API. It does not add product requirements, a second entry path, streaming, a live servicing connection, or an agent loop.

`*integrate-api` wired `app/frontend/src/api/client.ts` to the Workflow API. The pages still call `submitQuestion`, `readQuestion`, `openApprovalItem`, `replaceDraft`, and `recordApproval`. `app/frontend/src/api/stand-in.ts` remains in the tree and is not imported. `window.__mscsStandIn` is not set.

Resolved runtime: `crewai`. `AAMAD_TARGET_RUNTIME` is unset. `aamad.config.yml` sets `runtime.target: crewai`. The browser does not bind CrewAI. It calls the HTTP layer in `app/backend/api.py`.

## Surfaces and operations

The four routes in `frontend.md` use the five SAD §4 operations. `GET /health` is the liveness route in `backend.md`. The UI does not call it and does not gain a health control.

| UI route | Function the page calls | Method and path | Actor |
|----------|-------------------------|-----------------|-------|
| `/customer` | `submitQuestion(question)` | `POST /questions` | `customer` |
| `/customer/questions/:question_id` | `readQuestion(questionId)` | `GET /questions/{question_id}` | `customer` |
| `/representative/review` and `/representative/review/:question_id` | `openApprovalItem(questionId)` | `GET /questions/{question_id}/approval` | `representative` |
| `/representative/review/:question_id` | `replaceDraft(questionId, replacement)` | `PUT /questions/{question_id}/draft` | `representative` |
| `/representative/review/:question_id` | `recordApproval(questionId)` | `POST /questions/{question_id}/approval` | `representative` |

The path segment is the question id, percent-encoded. The pages already encode the id when they navigate.

Figure for the in-process chain, not this HTTP hop: [`../diagrams/system-arch/workflow-boundary.svg`](../diagrams/system-arch/workflow-boundary.svg). Figure for the supported submit path inside the API: [`../diagrams/backend-eng/submit-sequence.svg`](../diagrams/backend-eng/submit-sequence.svg).

## Message format

Responses are one JSON object. The customer-visible automated result is not a stream. The UI does not poll. **Check for an answer** and a refresh are a new `GET`. A replacement does not call the crew.

Every Workflow API call sends `X-Role`. The value is `sessionStorage` key `role`. A missing value, a blank header, and a storage read that throws are `customer`. `customer` may submit and read. `representative` may open, replace, and approve. `src/role.ts` `roleHeader()` is that header. The prompt does not grant either role.

`POST` and `PUT` send `Content-Type: application/json`. Unknown body fields are ignored.

| Call | Request body | Success |
|------|----------------|---------|
| Submit | `{ "question": "<string>" }`. The browser omits `question_id`. The API assigns one. | HTTP 200 and the submit shape below. |
| Read | None. | HTTP 200. |
| Open | None. | HTTP 200. |
| Replace | `{ "replacement": "<trimmed string>" }`. The page trims before the call. The API trims again. | HTTP 200 and `{ "ok": true, ... }`. |
| Record approval | None. The sender is the representative role. | HTTP 200 and `{ "ok": true, ... }`. |

The API may also accept an optional `question_id` on submit. The browser client does not send it. A duplicate id is an API concern for tests, not a second customer path.

### Submit and read body

HTTP 200. `disposition` is `supported`, `waiting`, or `technical_issue`.

| Field | When present | What the UI does |
|-------|----------------|------------------|
| `question_id` | Always on a completed submit or a `found: true` read | Navigates to `/customer/questions/:question_id` after submit. |
| `found` | Read only. `true` or `false`. | `false` is the unknown-id screen. It is not a throw. |
| `disposition` | Submit, and a read with `found: true`. Absent when `found` is `false`. | `toCustomerView` chooses the screen. |
| `answer` | `disposition` is `supported` | Answer prose. |
| `source_refs` | List of article-id strings. May be empty. On `waiting` and `technical_issue` the API still sends the list. | Rendered only for `supported`, each string as returned. Waiting does not show a draft or a source list. |
| `message` | `technical_issue`. The sentence is “We are facing a technical issue at this point. Check back later.” | The screen uses that sentence because `disposition` is `technical_issue`. It does not read `message` to invent a different sentence. |
| `reason_set`, `recorded_cost`, `elapsed_ms`, `performance_miss`, `failure_identity`, `citation_check`, `claim_results`, `daily_count`, `steps`, `exceeded_200`, `sender` | Present when the API stored them. Observation from `customer_body` in `app/backend/workflow.py`. | Not rendered. The client returns them on the parsed object. It does not strip them and does not show them. |

While `waiting`, `answer` is absent. A replacement does not put the draft on the customer read. After approval, the read is `disposition=supported`, `answer` is the stored draft as it stands, and `source_refs` is unchanged. The recorded `reason_set` is not rewritten.

`found: false` is `{ "found": false, "question_id": "<id>" }` and has no `disposition`.

### Open body

| Field | `found: true` | `found: false` |
|-------|----------------|----------------|
| `question_id` | The opened id | The requested id |
| `question` | Question text | Absent |
| `draft` | Stored body, including a replacement | Absent |
| `source_refs` | Article ids as stored | Absent |
| `disposition`, `reason_set` | Absent | Absent |

`found: false` includes a supported answer, a technical-issue result, a missing id, and an item that is already approved. The Sent screen on refresh comes from the tab record in `ui-memory.ts`, not from a new API field.

### Replace and approval body

Success is HTTP 200:

| Field | Replace | Record approval |
|-------|---------|-----------------|
| `ok` | `true` | `true` |
| `question_id` | The id | The id |
| `draft` | Trimmed stored body | Stored body the next customer read returns |
| `source_refs` | Unchanged list | Unchanged list |
| `sender` | Absent | `representative` |

The page reads `ok`, `draft`, and `source_refs`. It does not render `sender`.

## Error envelope

Two different failures stay distinct.

A completed workflow failure is HTTP 200 and a disposition. `technical_issue` shows the FR-11 sentence. `waiting` shows the waiting notice, including `failure_identity=provider_timeout`. `performance_miss` is not a screen and is not this envelope.

A call that fails before a disposition is any response that is not HTTP 200, or a response the browser never receives. The client throws. The page catch path shows the retry sentence already in the frontend SFS §7. It does not navigate, it does not show the FR-11 sentence, and it does not treat the call as `found: false`.

| HTTP status | Body, observation from `app/backend/api.py` and `workflow.py` | Client result |
|-------------|----------------|---------------|
| 200 | Operation bodies above | Return the JSON. |
| 400 | `{ "error": "empty_question" \| "empty_id" \| "duplicate_question_id" \| "empty_replacement" \| "not_open" \| "already_approved" \| "empty_body" }` | Throw. |
| 403 | `{ "error": "forbidden" }` for a role that may not call that operation, or for a header value other than `customer` or `representative`. | Throw. |
| 422 | FastAPI validation when the JSON body cannot be read. | Throw. |
| Other, or no response | Not the `technical_issue` envelope. | Throw. |

The UI does not display `error`. Empty question, empty question id, and empty replacement are stopped in the page before a request. The API still rejects them if they arrive.

Replace and approval are not retried by the client. The representative activates **Save replacement** or **Approve and send** again. A customer retry is another **Submit question**, another **Check for an answer**, or a refresh.

## Local origin

Operator decision of 2026-12-02: during integration the page calls relative paths such as `/questions`. The Vite dev server proxies those paths to `127.0.0.1:8000`. The browser and the API share the page origin, so the five calls do not need a cross-origin policy. `8000` stays the local example from `backend.md`. Deliver still chooses the hosting port. `app/frontend/vite.config.ts` proxies `/questions` to `http://127.0.0.1:8000`. There is no base-URL environment variable. A production `vite build` does not include that proxy.

## Client seam

`app/frontend/src/api/client.ts` calls the paths above. Pages keep their imports. A non-200 response and a body that is not JSON throw. HTTP 200 returns the parsed object, including `found: false`.

| Function | Returns | Throws |
|----------|---------|--------|
| `submitQuestion(question: string)` | Submit JSON | Non-200 or no response |
| `readQuestion(questionId: string)` | Read JSON, including `found: false` | Non-200 or no response |
| `openApprovalItem(questionId: string)` | Open JSON, including `found: false` | Non-200 or no response |
| `replaceDraft(questionId, replacement)` | `{ ok: true, draft, source_refs }` | Non-200 or no response |
| `recordApproval(questionId)` | `{ ok: true, draft, source_refs, sender }` | Non-200 or no response |

`armFailure` and `resetStandIn` stay in `stand-in.ts`. Nothing in the page imports them.

The API store is the backend process (`MSCS_STORE_PATH` when set). A customer submit and a representative open in two sessions read the same question. Tab-local banners (“Replacement saved…”, “Sent…”) stay in `ui-memory.ts`.

The browser does not send the hidden expected result, a pre-chosen article set, the reason set, or a model prompt. It does not read `OPENAI_API_KEY`.

## Round trip

Run on 2026-12-02 in the Cursor browser at `http://127.0.0.1:5174/`. Vite chose 5174 because 5173 was already in use. That port is not a project decision. The API was `python -m uvicorn api:app --host 127.0.0.1 --port 8000` from `app/backend`, with `MSCS_MODEL_MODE=stand-in`. `npm run build` in `app/frontend` succeeded.

| ID | Result |
|----|--------|
| INT-01 | Pass. “What is a monthly mortgage payment?” returned `q-17c5a599db95`, `supported`, the answer “A monthly mortgage payment can include principal and interest.”, and source `ART-PAY-01`. |
| INT-02 | Pass. “What is my monthly payment?” showed the waiting notice and no draft (`q-568ec41077ca`). After approval, a fresh load of that URL showed `supported` and the stored replacement. |
| INT-03 | Pass for the open. The representative opened `q-568ec41077ca` and saw the question and the stored draft. Sources were “None.” A customer read of `does-not-exist` rendered “No result for this question id.” An open of a missing approval item was not exercised in the page. |
| INT-04 | Pass. Save stored “A representative reviewed this question and is sending this draft.” The banner stayed “Replacement saved. This draft has not been sent.” Confirm then showed “Sent. The customer has this same draft.” The later customer read returned that body. The customer screen was not refreshed in the moment between save and approval. |
| INT-05 | Pass for HTTP 400. A question of only spaces stayed on `/customer` and showed “The question was not submitted. Try again.” An empty field never called the API and showed “Enter a question before submitting.” A page `fetch` of submit with `X-Role: representative` returned HTTP 403 `{ "error": "forbidden" }`. The rendered page does not send the wrong role, so that 403 was not shown as a retry alert. A lost response was not exercised. |
| INT-06 | Pass for this run. The browser called only `/questions` on the Vite origin. The API used the stand-in runner and the fixture library. No live servicing system was called. |

`*verify-messageflow` on 2026-12-02 repeated the flow in the same browser at `http://127.0.0.1:5174/`. The API was still the stand-in on `127.0.0.1:8000`. `python -m pytest tests -q` from `app/backend` passed 14 tests.

| Check | Result |
|-------|--------|
| Direct answer | Pass. “What is a monthly mortgage payment?” returned `q-ed088e0c9dbd`, the payment sentence, and source `ART-PAY-01`. |
| Waiting, then a later read | Pass. “What is my payment amount?” returned `q-865cb2980abb`. **Check for an answer** stayed on the waiting notice. The draft was absent. |
| Replacement does not deliver | Pass. After save, a fresh customer load of that id was still waiting. The draft was absent. |
| Approval delivers the stored body | Pass. The customer then saw “The representative saved this draft and has not sent it yet.” |
| Missing approval item | Pass. Open of `no-such-item` showed “No approval item for this question id.” The draft was absent. |
| Open after approval | Pass. With the tab’s Sent record cleared, open of `q-865cb2980abb` showed the same missing-item sentence. |
| Wrong role | Pass. A customer on `/representative/review` saw “This page is for a support representative.” and a link to Ask a question. The review form was absent. |
| Lost response and a rendered HTTP 403 alert | Not run. The page does not send the wrong role, so 403 stays off the screen. Stopping the API to drop a response was not part of this pass. |

## Sources

- `project-context/1.define/prd.md` — Integration Requirements. No live system of record. Role is distinguished in the test. Secrets stay out of logs.
- `project-context/1.define/sad.md` — §3 frontend talks only to the Workflow API; §4 operations, non-streaming JSON, `X-Role`, error envelope; §6 request path. Field names may be refined in `backend.md`.
- `project-context/1.define/sfs/frontend.md` — §3 response shapes, §7 retry sentences, `found: false` screens.
- `project-context/1.define/sfs/backend.md` — §5 outputs, §7 rejected-call statuses.
- `project-context/2.build/frontend.md` — routes, `roleHeader()`, and the wired client seam.
- `project-context/2.build/backend.md` — six routes, status classes, local uvicorn example.
- `project-context/2.build/setup.md` — `X-Role`, `OPENAI_API_KEY`, `MSCS_MODEL_MODE`, `MSCS_STORE_PATH`, `MSCS_LOG_DIR`. No project port.
- `app/frontend/src/api/client.ts`, `types.ts`, `role.ts` — current function names and the fields the pages read.
- `app/backend/api.py`, `app/backend/workflow.py` — implemented paths, JSON keys, and `error` codes. Observation of the built API.

## Assumptions

- The six paths in `backend.md` are the Workflow API. The SAD names operations and does not name URL paths.
- Success for submit, replace, and record approval is HTTP 200, as `backend.md` records. The SAD names HTTP 200 for Read and Open.
- A non-200 response throws in the client. The stand-in sometimes returns `{ ok: false }` instead of throwing. The page catch path already treats both as the same retry alert. The HTTP client uses throw for every non-200 so 400 and 403 stay off the `technical_issue` screen.
- The customer read of a `waiting` question includes `source_refs` and omits `answer`. The waiting screen does not list those ids. This matches `backend.md`.
- `technical_issue` includes `message` and `source_refs`. The screen keys off `disposition`.
- A blank `X-Role` is `customer`, matching `api.py` and `backend.md`.
- The Vite proxy target `127.0.0.1:8000` is the local API process. A production build does not use that proxy. Deliver names the hosted origin later.
- Operator decision of 2026-12-02: a question of only spaces is still submitted. The frontend treats only `""` as empty. The API treats a whitespace-only question as `empty_question` and returns HTTP 400. The page shows “The question was not submitted. Try again.” Neither rule changes.

## Open Questions

None.

## Audit

- Timestamp: 2026-12-02T18:44:00-05:00
- Persona id: `integration-eng`
- Action: `log-integration`
- Resolved runtime: `crewai`. `AAMAD_TARGET_RUNTIME` was unset. `aamad.config.yml` `runtime.target` is `crewai`. The adapter default is `crewai`. Warning: the environment variable was unset, so the config value was used; it matches the default.
- Streaming: non-streaming JSON. No SSE and no polling.
- Prompt trace: omitted. This file records the existing PRD, SAD, SFS, and build contracts. It is not a production model response.
- Scope honored: `project-context/2.build/integration.md` only. No application code, no change to the client seam, no round trip, no edit to the PRD, SAD, or SFS. `*sync-docs` was not run. This change is not application source, runtime config, an env example, or deploy/CI config.

- Timestamp: 2026-12-02T18:47:00-05:00
- Persona id: `integration-eng`
- Action: `log-integration`
- Operator choice: the page calls relative paths, and the Vite dev server proxies them to `127.0.0.1:8000`. Same origin, so no cross-origin policy for this local wire. Deliver still chooses the hosting port.

- Timestamp: 2026-12-02T18:49:00-05:00
- Persona id: `integration-eng`
- Action: `log-integration`
- Operator choice: a question of only spaces still submits. HTTP 400 `empty_question` shows “The question was not submitted. Try again.” The frontend empty-field rule and the API whitespace rule both stay.

- Timestamp: 2026-12-02T18:55:00-05:00
- Persona id: `integration-eng`
- Action: `integrate-api`
- Resolved runtime: `crewai`. `AAMAD_TARGET_RUNTIME` was unset. Verification server: `MSCS_MODEL_MODE=stand-in`. No live model call.
- Changed: `app/frontend/src/api/client.ts`, `app/frontend/src/main.tsx`, `app/frontend/src/vite-env.d.ts`, `app/frontend/vite.config.ts`.
- Prompt trace: omitted. This action wires HTTP. It does not generate a model response. The stand-in runner wrote no prompt-trace line for these questions.
- Round trip: INT-01 through INT-06 as recorded above. Gaps: missing-approval open screen, rendered 403 alert, and a lost response.

- Timestamp: 2026-12-02T19:02:00-05:00
- Persona id: `integration-eng`
- Action: `sync-docs`
- Operator choice: approve all. Seven descriptive updates applied in `frontend.md` and `setup.md`. No item was rejected. No spec drift.

- Timestamp: 2026-12-02T19:08:00-05:00
- Persona id: `integration-eng`
- Action: `verify-messageflow`
- Backend tests: 14 passed, stand-in. Browser flow recorded in the round-trip section. Lost response and a rendered 403 alert were not run.
