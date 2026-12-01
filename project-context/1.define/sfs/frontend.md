# System Functional Specification — Frontend

## Context & Instructions

This SFS specifies the customer and representative web surfaces for the greenfield MVP. It derives behavior from the PRD, the SAD Workflow API, the approved `ux.md`, and US-001 through US-004. It does not add product requirements, a chat thread, a dashboard, a second entry path, or a second approval gate.

The frontend renders disposition. It does not classify, search, draft, check claims, or route. Those steps stay in the workflow.

## Input Requirements

**PRD Document**: `project-context/1.define/prd.md` — FR-01, FR-05, FR-06, FR-07, FR-08, FR-11, FR-12, FR-13; §6 Interface Requirements and Human–system interaction.  
**User Story / Feature ID**: `frontend` (US-001, US-002, US-003, US-004)  
**Selected Runtime**: `crewai` for the Workflow API the surfaces call. The frontend does not bind CrewAI, fixtures, or the model provider. `AAMAD_TARGET_RUNTIME` is unset. `aamad.config.yml` sets `runtime.target: crewai`. Resolved runtime is `crewai`.

## SFS Structure

### 1. Purpose and Scope

- **Feature ID**: `frontend`
- **Purpose**: Let the mortgage customer submit one servicing question and read the supported answer, the waiting notice, or the technical-issue sentence. Let the mortgage customer support representative open one approval item, replace the draft body while it is open, and record approval so the customer receives the draft as it stands.
- **In Scope**:
  - Two role-separated web pages: customer ask and result; representative open and review.
  - Submit, later read, open item, replace draft, and record approval, using the Workflow API in SAD §4.
  - Client validation that stops an empty question, an empty question id, and an empty or whitespace-only replacement before a request.
  - The approved component inventory, routes, exact customer and representative sentences, and state matrix in `ux.md`.
  - Keyboard operation of the primary task, visible focus, and accessible names (UX-010).
  - Viewports 360, 768, and 1280, with the stacking rules in `ux.md` §6.
  - Stack, operator decision of 2026-11-30: React, Vite, and TypeScript. No UI library. The components in `ux.md` §4 use the CSS custom properties in that section.
- **Out of Scope**:
  - Classification, retrieval, drafting, citation check, claim-in-article check, daily count, cost record, and routing. The UI does not show the reason set, cost, `elapsed_ms`, or `performance_miss`.
  - A second customer entry path, a chat transcript, a ticket queue, a dashboard, or a list of approval items.
  - Reject, a second approver, a second model draft, edit of the question, edit of source references, edit of a supported answer, and edit after Sent. These are absent, not disabled stubs.
  - A live servicing connection, a real identity system, and polling.
  - A claim-in-article check on the representative’s replacement. Operator decision of 2026-11-30: MP-03 stays on the workflow draft. Approval sends the replacement as written.

### 2. Traceability

- **PRD Anchors**: FR-01; FR-05; FR-06; FR-07; FR-08; FR-11; FR-12; FR-13; §6 Interface Requirements; §6 Human–system interaction.
- **User Story**: `project-context/1.define/user-stories/US-001.md`, `US-002.md`, `US-003.md`, `US-004.md`.
- **SAD Anchors**: §3 Frontend Architecture Specification; §4 Workflow API (Submit question, Read question result, Open approval item, Replace draft, Record approval); §6 error propagation; CR-07; CR-08; CR-16; CR-17; CR-18.
- **UX Anchors**: `project-context/1.define/ux.md` §2–§7, UX-001 through UX-019. Approval status is `approved`.

### 3. Inputs

The customer and the representative supply the fields below. The frontend also consumes Workflow API responses. It does not send the hidden expected result, a pre-chosen article set, the reason set, or a model prompt.

| Input | Type | Source | Required | Validation |
|-------|------|--------|----------|------------|
| Question | string | Customer, `/customer` textarea | Required to start a question | Empty, including a field the customer left blank, does not submit. See §6. |
| `question_id` | string | API on a successful submit; URL on a later read; representative question-id field | Required to read a result, open an item, replace a draft, or record approval | Empty open does not call Open. See §6. |
| Replacement draft | string | Representative textarea while the item is proposed | Required to save or send a changed body | Trim first. Empty after trim is rejected. See §6. |
| Role | `customer` or `representative` | `sessionStorage` key `role`. Missing value is `customer`. Sent as the `X-Role` header on every Workflow API call. | Required on every route and every API call | The wrong role sees permission copy and does not see the other role’s content. `customer` may submit and read a result. `representative` may open, replace, and approve. |
| Submit response | JSON | Workflow API, customer | Present after a returned submit | `question_id`; `disposition` of `supported`, `waiting`, or `technical_issue`. On `supported`: `answer` and `source_refs`. On `waiting`: draft omitted. On `technical_issue`: the FR-11 sentence. Test-readable fields may be present and are not rendered. |
| Read response | JSON | Workflow API, customer | Present on refresh or **Check for an answer** | HTTP 200. `found: true` uses the submit shape. While `waiting`, the draft is omitted until approval. After approval, `disposition=supported`, `answer` is the stored draft as it stands, and `source_refs` is unchanged. `found: false` means no question exists: no `disposition`. That is the unknown-id screen. |
| Open response | JSON | Workflow API, representative | Present when Open returns | HTTP 200. `found: true`: question text, the draft as stored, `source_refs`. Not the hidden expected result. Not the reason set. After a replacement, the draft body is the replacement. `found: false` means no approval item: no draft. |
| Replace response | JSON | Workflow API, representative | Present after **Save replacement** | Item stays open. Stored body is the trimmed replacement. `source_refs` and the reason set are unchanged. |
| Approval response | JSON | Workflow API, representative | Present after **Approve and send** confirms | Approval recorded. Actor is the representative role. This is the only closer of `waiting`. |

`source_refs` is a list of article-id strings. It may be empty. The frontend displays each string as returned. It does not look up titles.

### 4. Processing Behavior

Runtime involvement is the Workflow API only. The API invokes the sequential CrewAI crew. The frontend does not.

**Customer — submit**

1. `/customer` shows the role label “Mortgage customer”, a heading, one labeled textarea, and **Submit question**. **Submit question** stays available when the field is empty.
2. Empty submit stays on `/customer`, keeps the field (including empty), shows “Enter a question before submitting.”, and does not start a question.
3. A non-empty submit disables **Submit question**, keeps the question visible and not editable, and shows “Checking your question…” on `/customer`. This is not the waiting notice and not a blank page.
4. When the API returns a `question_id`, the app goes to `/customer/questions/:question_id` and renders that disposition:
   - `supported`: answer prose and `SourceList`. No waiting banner. No approval call-to-action.
   - `waiting`: the waiting notice only. The draft is absent, including when a representative has already replaced it.
   - `technical_issue`: only “We are facing a technical issue at this point. Check back later.” The submitted question and **Submit question** are absent.
5. A 201st question in a day uses this same path. The customer does not see a capacity refusal.
6. A live result that is slower than 5 seconds still renders the disposition the API returned. The frontend does not replace it with the FR-11 sentence. `performance_miss` is not a screen.
7. Provider timeout is `disposition=waiting`. The customer sees the waiting notice, not the FR-11 sentence.

**Customer — later read**

1. Refresh of `/customer/questions/:question_id` reads that same id. It does not open a new empty form and does not submit a new question.
2. **Check for an answer** is on the waiting screen only. It re-reads that id. It does not poll and it does not start a new question.
3. While a re-read is in flight, the current screen stays (waiting, the answer, or the technical-issue sentence). **Check for an answer** is disabled. The page shows “Checking for an answer…”.
4. A returned `waiting` stays the waiting notice. A returned `supported` shows the stored draft as it stands and its source ids. The waiting banner is gone. If the representative replaced the text, that replacement is the answer. The recorded reason set is not shown and is not rewritten by the UI.
5. HTTP 200 with `found: false` shows “No result for this question id.” and **Ask a question**, which links to `/customer`. Waiting, the draft, **Check for an answer**, and the FR-11 sentence are absent. There is no `disposition`.
6. A new question starts at `/customer`. Submit of that question is a new trace.

**Representative — open**

1. `/representative/review` shows the role label “Support representative”, a labeled question-id field, and **Open**. There is no queue, no metrics, and no tool sidebar.
2. An empty id stays on the page, keeps the field, shows “Enter a question id.”, and does not call Open.
3. A non-empty id calls Open. HTTP 200 with `found: true` shows `/representative/review/:question_id` with the question (read-only), the draft textarea prefilled with the stored body (including a short, partial, or unparsed body), and sources. HTTP 200 with `found: false` shows that same URL with “No approval item for this question id.” The draft is absent.
4. Before any replacement is stored, the banner is exactly “Proposed. This draft has not been sent.”

**Representative — replace**

1. **Save replacement** sends the current field after trim. It does not record approval and does not change the customer view.
2. While the save is in flight, the draft field and the actions are disabled. The banner stays as it was.
3. On success there is one banner, exactly “Replacement saved. This draft has not been sent.” **Save replacement** and **Approve and send** stay available. The page is not Sent. The field shows the trimmed text.
4. The question, `source_refs`, and the reason set are not editable and are not changed by this action.

**Representative — approve**

1. **Approve and send** opens a confirm dialog. The copy states that the customer will receive this draft as it stands. The dialog is the same approval, not a second gate and not a second approver.
2. An empty or whitespace-only field does not open the dialog.
3. Cancel closes the dialog. The item stays proposed. The stored body is unchanged. Unsaved text in the field is kept.
4. Confirm closes the dialog. If the field differs from the last stored body, the frontend stores that trimmed text first, then records approval. Until Record approval returns, including that store, the draft, **Save replacement**, and **Approve and send** are disabled. The banner stays as it was. The page does not show Sent.
5. On success the banner is “Sent. The customer has this same draft.” The question, draft, and sources are read-only. **Save replacement** and **Approve and send** are gone. There is no undo.
6. The representative who recorded approval is the sender. The frontend does not offer a separate sender action.

**Role and future work**

- Operator decision of 2026-11-30: the role is the `sessionStorage` key `role`, with value `customer` or `representative`. A missing value is `customer`. The same tab keeps the value across refresh. Each test browser session sets its own value. A representative test writes `representative` before opening `/representative/review`.
- Every Workflow API request sends that value in the `X-Role` header. `customer` may submit and read a result. `representative` may open, replace, and approve.
- `/representative/*` as the customer shows “This page is for a support representative.” and a link to `/representative/review`. The draft is not shown.
- `/customer` routes as the representative show “This page is for a mortgage customer.” and a link to `/customer`.
- The header shows the role label only. Future work, including a live servicing connection, is not shown as a working control.

**State changes and side effects**

| Action | Customer view | Representative view | Model call |
|--------|---------------|---------------------|------------|
| Submit, `supported` | Answer and sources on the result URL | No approval item | None from the UI. The API may call the model. |
| Submit, `waiting` | Waiting notice. Draft omitted. | One proposed item | None from the UI |
| Submit, `technical_issue` | FR-11 sentence only | No approval item | None from the UI |
| Save replacement | Still waiting. Draft still omitted. | Stays proposed. Replacement-saved banner. | No |
| Record approval | Next read of that id is `supported` with the stored body | Sent. Read-only. | No |
| Failed request before a disposition | Screen already in use, plus a retry alert | Screen already in use, plus a retry alert | No |

### 5. Outputs

The frontend writes the screens below and the API requests in SAD §4. It does not write traces, the daily count, or the reason set.

| Output | Format | Destination | When |
|--------|--------|-------------|------|
| Ask screen | `PageShell` + `QuestionForm` | `/customer` | Customer entry, and after **Ask a question** |
| Supported result | `ResultAnswer`: answer prose + `SourceList` | `/customer/questions/:question_id` | `disposition=supported`, including the post-approval later read |
| Waiting result | `ResultWaiting`: wait banner, no draft, **Check for an answer** | `/customer/questions/:question_id` | `disposition=waiting` |
| Technical-issue result | `ResultTechnicalIssue`: the FR-11 sentence only | `/customer/questions/:question_id` | `disposition=technical_issue` |
| Unknown id | “No result for this question id.” and link “Ask a question” | `/customer/questions/:question_id` | HTTP 200 and `found: false` |
| Open form | `OpenItemForm` | `/representative/review` | Representative entry |
| Proposed item | `ApprovalItem`: read-only question, draft textarea, `SourceList`, **Save replacement**, **Approve and send**, `StatusBanner`, `ConfirmDialog` | `/representative/review/:question_id` | Item is open |
| Sent item | `ApprovalSent`: same content read-only, Sent banner, no save, no approve | `/representative/review/:question_id` | Approval succeeded |
| Submit request | `question` string. `question_id` omitted unless the API already supplied one. | Workflow API Submit question | Non-empty question |
| Read request | `question_id` from the URL | Workflow API Read question result | Refresh or **Check for an answer** |
| Open request | `question_id` | Workflow API Open approval item | Non-empty id |
| Replace request | `question_id`; trimmed non-empty replacement string | Workflow API Replace draft | **Save replacement**, or the store step inside **Approve and send** when the field differs from the stored body |
| Approval request | `question_id`; actor is the representative role | Workflow API Record approval | Confirm on **Approve and send** |

`SourceList` renders each `source_refs` string, or the Sources heading and “None.” when the list is empty.

Customer-visible sentences:

- Waiting: “Your question is waiting on representative review. You will see the answer here after a representative reviews it.”
- Technical issue: “We are facing a technical issue at this point. Check back later.”
- Checking submit: “Checking your question…”
- Checking re-read: “Checking for an answer…”

Representative banners:

- Before a stored replacement: “Proposed. This draft has not been sent.”
- After a successful save, and after a send attempt whose store succeeded while approval has not: “Replacement saved. This draft has not been sent.”
- After approval: “Sent. The customer has this same draft.”

Status is a labeled banner. Color is not the only distinction. Tokens, type, and spacing are `ux.md` §4. The frontend does not invent a second palette.

Allowed components for this increment: `PageShell`, `QuestionForm`, `ResultAnswer`, `ResultWaiting`, `ResultTechnicalIssue`, `OpenItemForm`, `ApprovalItem`, `ApprovalSent`, `SourceList`, `Button`, `StatusBanner`, `ConfirmDialog`.

The frontend does not add a chat composer, a queue table, a reject button, a source-edit field, a question-edit field, reason-set chips, a cost display, a latency display, or a claim check on the replacement.

Figure for the customer path: [`../../diagrams/ux-designer/customer-visible-flow.svg`](../../diagrams/ux-designer/customer-visible-flow.svg). Classify, draft, the reason set, and the representative edit stay off that figure.

### 6. Validations and Constraints

- Empty question: stay on `/customer`. Alert: “Enter a question before submitting.” Field kept. No request.
- Empty question id: stay on `/representative/review`. Alert: “Enter a question id.” Field kept. No request.
- Empty draft on save: “Enter draft text before saving.” Field kept, including spaces. Stored body unchanged. No request.
- Empty draft on send: “Enter draft text before sending.” Confirm does not open. Stored body unchanged. No request.
- Whitespace-only draft: trim first. If nothing remains, use the empty-draft rule and keep the spaces in the field. If text remains, store or send the trimmed text and show that trimmed text in the field.
- A replacement that the API rejects as empty does not change the stored body. The frontend’s trim check is what stops that request.
- After Sent, the draft is not editable. A further edit is not offered.
- A `supported` customer result has no approval item and no edit control.
- The customer is not required to see the reason set. The representative item does not show it either.
- Waiting does not time out into the FR-11 sentence, into auto-delivery, or into a new submit. Only a later read that returns `disposition=supported` replaces the waiting notice.
- The frontend does not poll.
- The frontend does not call the model on replace or approve.
- Pointer targets are at least 24px at 360, 768, and 1280. Primary actions are at least 44px at those widths.
- At 360 the layout is one column. At 768 the customer column stays about 40rem and centered. At 1280 the customer column stays a single centered column (max 40rem) and the representative page uses two columns: question (16rem) and draft plus actions. The confirm dialog is full width minus 16px at 360, and a centered surface no wider than 40rem at 768 and 1280.
- Do not hide the waiting notice, the FR-11 sentence, retry alerts, “No result for this question id.”, source references, the draft field, **Save replacement**, or **Approve and send** at those widths while that control applies.
- Primary actions are operable by keyboard. Focus is visible. Controls have accessible names. Tab order includes the question field and **Submit question**, and the draft field, **Save replacement**, **Approve and send**, and the confirm dialog.
- Fixture and stand-in completion under 5 seconds, and the 20-cent cost cap, are workflow constraints (MC-01, CR-15, CR-16). The frontend records neither clock nor cost on screen.

### 7. Error Handling and Exceptions

The frontend does not invent a customer sentence. The FR-11 sentence is used only when `disposition=technical_issue`. A request that fails before a disposition restores the screen already in use and names a retry.

| Failure | Screen | Alert | What stays | What does not happen |
|---------|--------|-------|------------|----------------------|
| Submit fails before a `question_id` | `/customer` | “The question was not submitted. Try again.” | Typed question. **Submit question** available. “Checking your question…” is gone. | No navigation. No FR-11 sentence. |
| Submit returns `technical_issue` | `/customer/questions/:question_id` | The FR-11 sentence is the screen, not an extra alert. | That sentence only. | Submitted question, draft, and **Submit question** are absent. No approval item is implied. |
| Re-read fails before a disposition | The result URL already showing | “The check did not finish. Try again.” | Waiting, the answer, or the technical-issue sentence. On waiting, **Check for an answer** is available. “Checking for an answer…” is gone. | The FR-11 sentence is not substituted. |
| Open fails before an item | `/representative/review` | “The item did not open. Try again.” | Typed question id. **Open** available. | This is not “No approval item for this question id.” No FR-11 sentence. |
| HTTP 200 and `found: false` on Open | `/representative/review/:question_id` | “No approval item for this question id.” | The page for that id. | The draft is absent. This is not a retry and not the FR-11 sentence. |
| Replace fails | Proposed review page | “The replacement was not saved. Try again.” | Typed text in the field. Banner unchanged: replacement-saved if a replacement is already stored, otherwise “Proposed. This draft has not been sent.” Both actions available. Stored body unchanged. | Not Sent. Customer view unchanged. A failed later save does not switch a replacement-saved banner back to Proposed. |
| Record approval fails after that attempt stored the field | Proposed review page | “The draft was not sent. Try again.” | Banner: “Replacement saved. This draft has not been sent.” Field keeps the typed text, which is now the stored body. **Approve and send** available. | Not Sent. Customer still sees waiting. |
| Record approval fails and that attempt did not store a new body | Proposed review page | “The draft was not sent. Try again.” | Banner stays as it was. Field unchanged. **Approve and send** available. | Not Sent. |
| Wrong role | The route the actor opened | Permission sentence in §4 | Link to that actor’s entry page | The other role’s draft or answer is not shown. |
| HTTP 200 and `found: false` on a customer read | Result URL | “No result for this question id.” | Link “Ask a question” | Waiting, the draft, **Check for an answer**, and the FR-11 sentence are absent. There is no `disposition`. |

Replace and approval are not retried by the frontend on their own. The representative activates **Save replacement** or **Approve and send** again. A customer retry of a failed submit is another activation of **Submit question** on the same form. A customer retry of a failed re-read is another **Check for an answer** or a refresh.

Cancelled is not a SAD state. The only cancel in this feature is closing the confirm dialog, which leaves the item proposed.

### 8. Acceptance Criteria

Conditions UX-001 through UX-019 in `ux.md` §7 are the UI pass rules. QA maps them to rendered checks. The story rules below are the ones this surface must make observable. Workflow pass rules that the UI does not render (the hidden reason set, citation checks, cost, and `elapsed_ms`) stay on the API and the trace.

| ID | Condition | Story | QA note |
|----|-----------|-------|---------|
| UX-001 | One textarea and **Submit question** on `/customer`. No account-number form. After a successful submit the URL is `/customer/questions/:question_id`. | US-001 | `*test-integration` on the rendered form and the result URL |
| UX-002 | `disposition=supported` shows the answer and source ids and no approval call-to-action. | US-002 | Rendered `ResultAnswer` |
| UX-003 | While the item is open, the waiting notice is visible and the draft body is absent from the customer result, including after a replacement. Refresh still waits. | US-003, US-004 | DOM of the customer result |
| UX-004 | `disposition=technical_issue` shows only the FR-11 sentence. The submitted question, the draft, and **Submit question** are absent. | US-003 | Rendered result URL |
| UX-005 | **Check for an answer** or refresh after approval shows the stored draft as it stands and its source ids. The waiting banner is gone. A replacement, when stored, is that text. | US-003, US-004 | Later read |
| UX-006 | The representative can open one item, read the question and draft, save a replacement without Sent, and record approval as send. | US-004 | `ApprovalItem` then `ApprovalSent` |
| UX-007 | Proposed, replacement-saved, and Sent use the three banners in §5. A saved replacement stays proposed. After Sent there is no save and no approve. | US-004 | One banner at a time |
| UX-008 | The reason set is absent on the customer result and on the representative item. | US-002, US-004 | No reason chips |
| UX-009 | Empty submit, empty open, and empty draft keep the user’s input and name the field. **Submit question** stays available on an empty question. | US-001, US-004 | No request on those activations |
| UX-010 | Keyboard-only primary task, visible focus, accessible names. | US-001, US-004 | Tab order through Ask, the draft, both representative actions, and confirm |
| UX-011 | A 201st question shows the same checking and result UI. No capacity refusal. | US-002 | Same components as an earlier question |
| UX-012 | Reject, live lookup, a second approver, edit of sources, and edit of the question are absent. The draft textarea is present while proposed. | US-004 | Rendered review page |
| UX-013 | Empty or whitespace-only replacement is not stored or sent. Text that remains after trim is what is stored or sent. After Sent the draft is not editable. | US-004 | Field and stored body |
| UX-014 | `SourceList` matches `source_refs` or shows “None.” | US-002, US-004 | No invented titles |
| UX-015 | A failed save or a failed approval stays proposed, keeps the typed draft, and does not show Sent. A failed save after a stored replacement keeps the replacement-saved banner. | US-004 | Alerts in §7 |
| UX-016 | After confirm, until Record approval returns, the dialog is closed and the draft, **Save replacement**, and **Approve and send** are disabled. The banner is not Sent. | US-004 | In-flight state |
| UX-017 | A re-read keeps the current result screen and shows “Checking for an answer…” until the new read returns. | US-003 | Waiting, answer, or FR-11 stays visible |
| UX-018 | Submit, re-read, or Open that fails before a disposition restores the screen already in use and shows the retry alert in §7. Not the FR-11 sentence. | US-001, US-003, US-004 | Three retry alerts |
| UX-019 | A successful read of an unknown customer id shows “No result for this question id.” and **Ask a question** to `/customer`. | US-001 | `/customer/questions/not-a-real-id` |

“No approval item for this question id.”, cancel on the confirm dialog, **Approve and send** of a field that differs from the stored body, and the permission sentences are in §4 and §7. They are not extra acceptance rows. `ux.md` records that operator choice.

## Sources

- `project-context/1.define/prd.md` — FR-01, FR-05, FR-06, FR-07, FR-08, FR-11, FR-12, FR-13, §6.
- `project-context/1.define/sad.md` — §3 Frontend Architecture, §4 Workflow API, §6, CR-07, CR-08, CR-16, CR-17, CR-18.
- `project-context/1.define/ux.md` — §1–§7, UX-001–UX-019. Approval status `approved`.
- `project-context/1.define/user-stories/US-001.md`, `US-002.md`, `US-003.md`, `US-004.md`.
- `project-context/diagrams/ux-designer/customer-visible-flow.svg` — customer path already drawn. This SFS does not add a figure.
- `aamad.config.yml` — `project.mode: greenfield`; `runtime.target: crewai`.
- `.cursor/templates/sfs-template.md`.

## Assumptions

- “The workflow starts” for US-001 is a successful submit that returns a `question_id` and navigates to that result. An empty question does not start it.
- The exact waiting sentence, routes, and component names are the approved `ux.md`. US-003 left the waiting words to `@ux.designer`. This SFS uses those words. It does not treat them as a new product requirement.
- The SAD §4 response fields are the only response contract. Test-readable fields (`reason_set`, `recorded_cost`, `elapsed_ms`, `performance_miss`, `failure_identity`, citation and claim-check results) may travel with the JSON. The frontend does not render them.
- Operator decision of 2026-11-30: a customer read and an open both return HTTP 200. `found: true` is the existing body. `found: false` has no `disposition`. On a read, `found` means a question exists. On an open, `found` means an approval item exists. A missing response stays the retry alert. `disposition: technical_issue` stays the only path to the FR-11 sentence.
- Operator decision of 2026-11-30: role is `sessionStorage` key `role` (`customer` or `representative`) and the `X-Role` header. A missing value is `customer`. There is no login and no directory.
- Operator decision of 2026-11-30: the frontend stack is React, Vite, and TypeScript, with no UI library. Tokens stay the CSS custom properties in `ux.md` §4. `@project.mgr` still records that stack in `setup.md`. Viewports 360, 768, and 1280 are the inspect set from `ux.md`.
- No new diagram. The customer flow already has a figure. The representative path is the processing steps in §4.

## Open Questions

Closed by the operator on 2026-11-30:

- Which frontend framework and UI library should `setup.md` record? React, Vite, and TypeScript. No UI library. The components in `ux.md` §4 are the inventory. Tokens stay the CSS custom properties in `ux.md` §4.
- How does the test set customer versus representative on the two route trees? `sessionStorage` key `role`, values `customer` or `representative`. A missing value is `customer`. Every Workflow API call sends `X-Role`. `customer` may submit and read a result. `representative` may open, replace, and approve. A representative test sets `role` in its own browser session before opening `/representative/review`.
- Which response means a read or an open completed with no record? HTTP 200 and `found: false`, with no `disposition`. On a read, `found` means a question exists. On an open, `found` means an approval item exists.
- Whether a representative’s replacement must satisfy MP-03 before approval? No. MP-03 stays on the workflow draft. Approval sends the replacement as written. The representative who records approval is the sender.
- What evidence shows that an answer is easy to understand? “Easy to understand” stays intent. No readability score and no readability test. The PRD closed this on 2026-11-14. The operator confirmed the leftover copy on 2026-12-01.

## Audit

- Timestamp: 2026-12-01T15:36:00-05:00
- Persona id: `system-arch`
- Action: `create-sfs` (revision: operator confirmed no readability test)
- Feature id: `frontend`
- Operator choice: “Easy to understand” stays intent. No readability score. Pass or fail stays the checks already written.
- Resolved runtime: `crewai`. Unchanged by this revision.
- Prompt trace: omitted. This revision records the operator’s confirmation of the PRD decision of 2026-11-14. It is not a production model response.
- Scope honored: frontend SFS, SAD, and `ux.md`. No application code. The PRD was already closed.

- Timestamp: 2026-11-30T17:51:00-05:00
- Persona id: `system-arch`
- Action: `create-sfs` (revision: operator closed the replacement MP-03 question)
- Feature id: `frontend`
- Operator choice: MP-03 stays on the workflow draft. Approval sends the replacement as written. The representative who records approval is the sender.
- Resolved runtime: `crewai`. Unchanged by this revision.
- Prompt trace: omitted. This revision records the operator’s acceptance. It is not a production model response.
- Scope honored: frontend SFS, PRD, US-004, SAD, and the `ux.md` sentence that pointed at this question. No application code.

- Timestamp: 2026-11-30T17:29:00-05:00
- Persona id: `system-arch`
- Action: `create-sfs` (revision: operator accepted the missing-record response)
- Feature id: `frontend`
- Operator choice: HTTP 200. `found: false` and no `disposition` when a read has no question or an open has no approval item. `found: true` keeps the existing body.
- Resolved runtime: `crewai`. Unchanged by this revision.
- Prompt trace: omitted. This revision records the operator’s acceptance of the missing-record response. It is not a production model response.
- Scope honored: frontend SFS, SAD §4, and `setup.md`. No application code. `ux.md` was not edited.

- Timestamp: 2026-11-30T17:15:00-05:00
- Persona id: `system-arch`
- Action: `create-sfs` (revision: operator accepted the role mechanism)
- Feature id: `frontend`
- Operator choice: `sessionStorage` key `role` (`customer` or `representative`), header `X-Role`, missing value is `customer`. `customer` may submit and read. `representative` may open, replace, and approve.
- Resolved runtime: `crewai`. Unchanged by this revision.
- Prompt trace: omitted. This revision records the operator’s acceptance of the role recommendation. It is not a production model response.
- Scope honored: frontend SFS, the SAD identity lines, and `setup.md`. No application code. `ux.md` was not edited.

- Timestamp: 2026-11-30T09:27:00-05:00
- Persona id: `system-arch`
- Action: `create-sfs` (revision: operator accepted the frontend stack)
- Feature id: `frontend`
- Operator choice: React, Vite, and TypeScript. No UI library. CSS custom properties in `ux.md` §4 stay the tokens.
- Resolved runtime: `crewai`. Unchanged by this revision.
- Prompt trace: omitted. This revision records the operator’s acceptance of the stack recommendation. It is not a production model response.
- Scope honored: frontend SFS and the matching SAD stack lines. No application code. `ux.md` was not edited. `setup.md` does not exist yet.

- Timestamp: 2026-11-30T09:16:00-05:00
- Persona id: `system-arch`
- Action: `create-sfs`
- Feature id: `frontend`
- Resolved runtime: `crewai`. `AAMAD_TARGET_RUNTIME` was unset. `aamad.config.yml` `runtime.target` is `crewai`. The adapter default is `crewai`. The frontend calls the Workflow API and does not bind the crew.
- Prompt trace: omitted. This SFS restates the PRD, SAD, and approved `ux.md` for the two surfaces. It is not a production model response.
- Scope honored: one frontend SFS. No application code. No change to the PRD, SAD, `ux.md`, or user stories.
