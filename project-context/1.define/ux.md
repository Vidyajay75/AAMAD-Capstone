# UX Specification — Mortgage Servicing Customer Support

## Context & Instructions

This is the interaction and visual contract for the greenfield MVP. It links the PRD and SAD. It does not add product requirements, backend capabilities, a chat thread, or a dashboard.

## Input Requirements

**PRD**: `project-context/1.define/prd.md`  
**SAD**: `project-context/1.define/sad.md`  
**User Stories**: `project-context/1.define/user-stories/US-001.md`, `US-002.md`, `US-003.md`, `US-004.md`  
**Design-system mode**: `create` (`aamad.config.yml` does not set `ui.design_system_mode`; greenfield default)  
**Design-system source** (adopt): N/A  
**Review / as-is UI** (brownfield): N/A

## UX Specification

### 1. User and task

- **Who is acting**: The mortgage customer is the primary user. The mortgage customer support representative is the secondary user and the only approver.
- **What they need to accomplish**: The customer submits one servicing question in natural language and reads a supported answer with source references, or a waiting notice, or the technical-issue sentence. The representative opens one approval item, reads the question and the draft, may replace the draft text by hand while the item is open, and records approval. That representative is the sender. The customer receives the draft as it stands at approval.
- **The primary action**: Customer — Submit question. Representative — Approve and send (after an optional replacement of the draft body).
- **Constraints that shape the experience**:
  - One customer success path: direct delivery of a supported answer. Not a chat. Not a dashboard. Not a second entry path for account numbers or a representative-started question (US-001).
  - While an approval item is open, the customer must not see the draft as the answer, including after the representative has replaced the text (FR-08, FR-13, CR-07, CR-18). Waiting continues until explicit approval (CR-17). A replacement does not end waiting and does not deliver.
  - The technical-issue sentence is fixed: “We are facing a technical issue at this point. Check back later.” (FR-11).
  - The customer is not required to see the reason set, cost, `elapsed_ms`, or `performance_miss`. The test reads those fields.
  - The representative item holds the question and the draft. It does not show the reason set or the hidden expected result (SAD Control Register).
  - While the item is open, the representative may replace the draft body only. The question, `source_refs`, and the recorded reason set stay as they were (MD-10, FR-13, CR-18). The edit does not call the model.
  - Empty replacement text cannot be stored. After approval, a further edit is not available. A supported answer has no approval item and no edit. Reject, a second approver, a second model draft, and a live servicing lookup are out of scope. Do not render those as disabled stubs.
  - A 201st question in a day uses the same customer UI as questions 1–200. No capacity refusal (FR-12).
  - Fixture/stand-in checking finishes in under 5 seconds. Live checking may be slower; that is a `performance_miss`, not a different screen. Representative edit time is outside that interval.
  - Role distinction is in application code. There is no real identity system.

### 2. Flow and structure

**Channel**: two role-separated web pages. A single-column question form for the customer. A document-review page for the representative. Not a chat transcript. Not a ticket queue.

**Entry points**

| Route | Actor | Purpose |
|-------|-------|---------|
| `/customer` | customer | Submit one question. After a successful submit, the app goes to `/customer/questions/:question_id`. |
| `/customer/questions/:question_id` | customer | Result of that question. Refresh is a later read (CR-17): waiting until approval, then the stored draft as it stands. |
| `/representative/review` | representative | Open one item by question id |
| `/representative/review/:question_id` | representative | Read the question and draft; replace the draft body while open; record approval |

**Navigation**

- Customer: submit on `/customer`. Checking stays on that page until the API returns a `question_id`. Then the app goes to `/customer/questions/:question_id` with that result. The submitted text stays visible and is not editable while checking. Refresh of the result URL is a later read of the same id, not a new empty form. Empty validation stays on `/customer` and does not navigate.
- Representative: open by question id only. No list of items, no metrics, no sidebar of tools.
- A visible role label (“Mortgage customer” or “Support representative”) sits in the header. It is not a product account menu. How the test sets the role is an Open Question for setup.
- Future work (live servicing, a second channel) is not shown as a working control.

**Screen hierarchy**

1. Customer — Ask (`/customer`): heading, one labeled textarea, Submit question.
2. Customer — Result (`/customer/questions/:question_id`, one of): supported answer and sources; waiting notice; technical-issue sentence; or, when the read succeeds and no question exists, “No result for this question id.” with a link to `/customer`.
3. Representative — Open item: labeled question-id field and Open.
4. Representative — Review: question (read-only), draft (editable while proposed), sources (read-only article ids), **Save replacement**, **Approve and send**. After approval: Sent, same question, draft, and sources, all read-only; no save; no second approve.

**Exits**

- Customer with a supported answer or an approved draft: done. Submit is a new question (a new trace).
- Customer with a technical issue: the sentence on `/customer/questions/:question_id` is the end of this question. The submitted question and Submit are absent. A new question starts at `/customer`.
- Customer waiting: stay on `/customer/questions/:question_id`. Refresh or **Check for an answer** re-reads that same id. Until approval, the read still shows waiting, including after a replacement. After approval, that same control or refresh shows the stored draft as it stands.
- Representative after send: the item shows Sent. There is no undo and no further edit.

**Recovery paths**

- Empty submit: stay on `/customer`. **Submit question** stays available. The field is kept, including when it is empty. Alert on the field: “Enter a question before submitting.” Do not navigate. Do not start a question.
- Failed submit that is FR-11: the API returned a `question_id` and `disposition=technical_issue`. Go to `/customer/questions/:question_id`. Show only “We are facing a technical issue at this point. Check back later.” The submitted question and Submit are absent. A new question starts at `/customer`.
- Failed submit before a `question_id`: stay on `/customer`. “Checking your question…” is gone. Submit is available. The typed question stays. Alert: “The question was not submitted. Try again.” Do not navigate. Do not show the FR-11 sentence.
- Empty replacement: validation on the draft field; the typed (empty) value is kept in the field; the stored body is unchanged.
- Whitespace-only replacement: trim the field first. If nothing remains, use the same empty-draft validation. Do not store it and do not open confirm. The spaces stay in the field. If text remains, the stored or sent body is the trimmed text, and the field shows that trimmed text.
- Failed Replace draft: the page stays proposed. Alert: “The replacement was not saved. Try again.” The typed text stays in the field. The stored body is unchanged. **Save replacement** and **Approve and send** stay available. While that save is in flight, and after it fails, the banner stays exactly as it was. If a replacement is already stored, the banner remains “Replacement saved. This draft has not been sent.” If none is stored, it remains “Proposed. This draft has not been sent.” A failed later save does not switch a replacement-saved banner back to Proposed. The page does not show Sent. The customer view does not change.
- Failed Record approval after that attempt already stored the field: the page stays proposed. Alert: “The draft was not sent. Try again.” Banner: “Replacement saved. This draft has not been sent.” The field keeps the typed text, which is now the stored body. **Approve and send** stays available. The page does not show Sent. The customer still sees waiting.
- Failed Record approval when that attempt did not store a new body: the same alert, “The draft was not sent. Try again.” The banner stays as it was. The field is unchanged.
- Cancel on the approval confirm dialog: the item stays proposed; the stored body is unchanged. Unsaved text in the field is kept.
- Wrong role on a route: permission copy, plus a link to that actor’s entry page.
- Provider timeout uses the waiting gate, not FR-11, so the customer sees the waiting notice.
- Waiting includes **Check for an answer**, which re-reads this `question_id`. It is not a new submit and not polling. Refresh of the same URL still works. While that re-read is in flight, the current screen stays (waiting, the answer, or the technical-issue sentence). **Check for an answer** is disabled, and the page shows “Checking for an answer…” until the re-read returns.
- Failed re-read before a disposition: the screen already showing stays (waiting, the answer, or the technical-issue sentence). “Checking for an answer…” is gone. On the waiting screen, **Check for an answer** is available again. Alert: “The check did not finish. Try again.” Do not replace that screen with the FR-11 sentence.
- Failed Open before an item: stay on `/representative/review`. The typed question id stays. Open is available. Alert: “The item did not open. Try again.” This is not “No approval item for this question id.” Do not show the FR-11 sentence.
- Unknown customer question id: the read of `/customer/questions/:question_id` succeeds and no question exists. The page shows “No result for this question id.” and a link, “Ask a question”, to `/customer`. Waiting, the draft, **Check for an answer**, and the FR-11 sentence are absent. This is not a re-read that failed before a disposition.

**Draft replacement (FR-13 / CR-18)**

- While proposed, the draft is a labeled textarea prefilled with the stored body, including a short, partial, or unparsed body.
- **Save replacement** calls Replace draft with the current field. It does not record approval and does not change the customer view. On success, the banner is exactly “Replacement saved. This draft has not been sent.” One banner. **Save replacement** and **Approve and send** stay available. The page is not Sent. Before any replacement is stored, the banner is exactly “Proposed. This draft has not been sent.”
- **Approve and send** records approval of the stored body. If the field differs from the last stored body, Frontend stores that text first, then records approval. Confirm copy: the customer will receive this draft as it stands. After confirm, the dialog closes. Until Record approval returns, including a store of a dirty field in that same attempt, the draft, **Save replacement**, and **Approve and send** are disabled. The banner stays as it was. The page does not show Sent until approval succeeds.
- An empty field cannot be saved or sent. The confirm dialog does not open. Trim the field before that check. A whitespace-only value is empty after trim. A value that still has text is stored or sent as the trimmed text, and the field shows that trimmed text.
- Sources are a read-only `SourceList` of each `source_refs` string as returned (article ids). Empty `source_refs` shows the Sources heading and “None.” Do not invent titles. Do not offer an edit of sources or of the question.
- After Sent, the draft is read-only prose (or a read-only field). Save and Approve are gone.

Figure: [`../diagrams/ux-designer/customer-visible-flow.svg`](../diagrams/ux-designer/customer-visible-flow.svg). The editable HTML is `project-context/diagrams/ux-designer/customer-visible-flow.html`. Classify, draft internals, the reason set, and the representative edit stay off the figure because they are not customer-visible.

### 3. Visual direction

- **Reference designs**: none in the workspace. Mode is `create`. Borrow the restrained operational tone of a servicing letter, not a marketing landing page and not an analytics dashboard.
- **What to borrow**: one primary column; a clear heading; the question is the first object; the answer is prose plus a short source list; status is a banner, not a chart.
- **What not to copy**: chat bubbles, typing indicators styled as a messenger, KPI tiles, a ticket queue, a side navigation of future tools, or invented testimonials and metrics.

### 4. System references

- **Canonical source**: `create` inventory in this file. No adopted brand document. No live UI.
- **Semantic color roles** (enforceable values for this increment):

| Role | Value | Use |
|------|-------|-----|
| canvas | `#f7f6f3` | Page background |
| surface | `#ffffff` | Panels, form, dialog |
| ink | `#1c1917` | Body and headings |
| muted | `#57534e` | Secondary text, role label |
| border | `#d6d3d1` | Panel and input edges |
| action | `#1d4ed8` | Primary buttons |
| action-ink | `#ffffff` | Text on action |
| focus | `#1d4ed8` | Focus ring |
| wait | `#92400e` on `#fff7ed` | Proposed / waiting banners |
| sent | `#166534` on `#f0fdf4` | Sent / delivered banners |
| danger | `#991b1b` on `#fef2f2` | Validation and FR-11 |

Ordinary text on canvas or surface meets 4.5:1. Do not use wait, sent, or danger as the only way to tell states apart; each banner also has a text label.

- **Typography scale**: system UI sans (`"Segoe UI", system-ui, sans-serif`). Heading 1.75rem / 1.2 / 600. Body 1rem / 1.5 / 400. Small 0.875rem / 1.4 / 400. Label 0.875rem / 1.4 / 600.
- **Spacing scale**: 4, 8, 12, 16, 24, 32, 48. Panel radius 6px. No drop shadows.
- **Approved components and variants this increment may add**:
  - `PageShell` — role label + main
  - `QuestionForm` — labeled textarea + Submit question
  - `ResultAnswer` — answer prose + `SourceList`
  - `ResultWaiting` — waiting banner, no draft, **Check for an answer**
  - `ResultTechnicalIssue` — FR-11 sentence
  - `OpenItemForm` — question-id field + Open
  - `ApprovalItem` — question (read-only), draft textarea, `SourceList`, **Save replacement**, **Approve and send**
  - `ApprovalSent` — same content read-only, Sent status, no save, no approve
  - `SourceList` — each article id from `source_refs`, or “None”
  - `Button` — primary, secondary
  - `StatusBanner` — wait, sent, danger
  - `ConfirmDialog` — approve-and-send only
- **Do not add**: chat composer, queue table, reject button, source-edit field, question-edit field, reason-set chips on the customer view, cost or latency display, a claim-in-article check on the replacement.
- **Token mapping target**: CSS custom properties on `:root`, then mapped into whatever stack `setup.md` records. Do not hard-code hex in view components once tokens exist.

### 5. State matrix

| State | Screen / route | What the user sees | Next useful action |
|-------|----------------|--------------------|--------------------|
| Empty | `/customer` | Labeled question field. **Submit question** stays available when the field is empty. Activating it does not submit. No fake answer. | Type a question, or submit the empty field and correct the validation |
| Validation | `/customer` | “Enter a question before submitting.” The typed text, if any, is kept. | Fix the field and submit |
| Loading (running) | `/customer` after submit, before navigation | “Checking your question…” Submit is disabled. The question text stays visible. Not a blank page. Not the waiting notice. | Wait for the automated result |
| Error (submit did not return) | `/customer` when submit fails before a `question_id` | “Checking your question…” is gone. The typed question stays. Submit is available. Alert: “The question was not submitted. Try again.” Not the FR-11 sentence. Not a result URL. | Submit again |
| Populated | `/customer/questions/:question_id` when `disposition=supported` | The answer and its source references (article ids as returned). No approval item copy. Status may read that the answer was delivered. This is also the post-approval later read: the stored draft as it stands (replacement when one was stored), no new model call. | Read the answer; a later question starts on `/customer` |
| Waiting (approval-required) | `/customer/questions/:question_id` when `disposition=waiting` and `answer` omitted | “Your question is waiting on representative review. You will see the answer here after a representative reviews it.” The draft is omitted, including after a replacement. This is not loading and not FR-11. **Check for an answer** re-reads this id. Refresh of this URL still shows waiting until approval. After approval, that later read is `disposition=supported` and uses Populated. | Check for an answer, or refresh this URL |
| Loading (re-read) | `/customer/questions/:question_id` while Check for an answer or a refresh read is in flight | The current screen stays: waiting, the answer, or the technical-issue sentence. **Check for an answer** is disabled. The page shows “Checking for an answer…” This is not a new submit and not the first-submit “Checking your question…” screen. | Wait for the re-read |
| Error (re-read did not return) | `/customer/questions/:question_id` when that re-read fails before a disposition | The screen already showing stays. “Checking for an answer…” is gone. On waiting, **Check for an answer** is available. Alert: “The check did not finish. Try again.” The FR-11 sentence is not substituted for that screen. | Try the check again |
| Error (failed / technical_issue) | `/customer/questions/:question_id` when `disposition=technical_issue` | “We are facing a technical issue at this point. Check back later.” The submitted question, the draft, and Submit are absent. No approval item is implied. | Start a new question at `/customer` |
| Error (no question) | `/customer/questions/:question_id` when the read succeeds and no question exists | “No result for this question id.” Link “Ask a question” to `/customer`. Waiting, the draft, **Check for an answer**, and the FR-11 sentence are absent. | Ask a question |
| Permission | `/representative/*` as customer, or `/customer` as representative | “This page is for a support representative.” or “This page is for a mortgage customer.” Plus a link to the matching entry route. | Use the matching entry |
| Unavailable | any | Reject, live lookup, a second approver, edit of sources, edit of the question, and edit after Sent are not on the page. They are not shown as disabled controls. | Use the controls that exist |
| Empty | `/representative/review` | Labeled question-id field and Open. No queue. | Enter an id and open |
| Populated (proposed) | `/representative/review/:question_id` while waiting | Question (read-only). Draft textarea with the stored body. Sources as article ids, or “None.” Before a replacement is stored, banner: “Proposed. This draft has not been sent.” After a successful save, one banner: “Replacement saved. This draft has not been sent.” **Save replacement** and **Approve and send**. Reason set is not shown. | Edit and save, review then approve, or cancel the confirm dialog |
| Loading (saving) | `/representative/review/:question_id` while Replace draft is in flight | Draft field and actions disabled. Banner stays as it was: “Replacement saved. This draft has not been sent.” when a replacement is already stored, otherwise “Proposed. This draft has not been sent.” Not Sent. Not the customer waiting notice. | Wait for the store to finish |
| Loading (sending) | `/representative/review/:question_id` after confirm, until Record approval returns | Confirm dialog is closed. Draft, **Save replacement**, and **Approve and send** are disabled, including while a dirty field is stored in that same attempt. Banner stays as it was. Not Sent. | Wait for approval to finish |
| Validation | `/representative/review` | “Enter a question id.” Input kept. | Enter an id |
| Error (open did not return) | `/representative/review` when Open fails before an item | The typed question id stays. Open is available. Alert: “The item did not open. Try again.” This is not the missing-item error. Not the FR-11 sentence. | Try Open again |
| Validation (empty draft) | `/representative/review/:question_id` while proposed | “Enter draft text before saving.” or “Enter draft text before sending.” The field is kept, including when it holds only spaces. The stored body is unchanged. Confirm does not open. A field that still has text after trim shows and stores that trimmed text. | Type non-empty text, then save or approve |
| Error | `/representative/review/:question_id` when no item | “No approval item for this question id.” | Try another id |
| Error (save or send failed) | `/representative/review/:question_id` while still proposed | Alert “The replacement was not saved. Try again.” or “The draft was not sent. Try again.” The typed draft stays in the field. Not Sent. A failed Replace draft leaves the banner as it was and leaves the stored body unchanged. When a replacement is already stored, that banner stays “Replacement saved. This draft has not been sent.” When none is stored, it stays “Proposed. This draft has not been sent.” If the store in a send attempt succeeded, the banner is “Replacement saved. This draft has not been sent.” **Save replacement** and **Approve and send** stay available. | Try save or approve again |
| Approval-required vs executed | `/representative/review/:question_id` after approval | Banner: “Sent. The customer has this same draft.” Same question, draft, and sources, all read-only. Save and Approve and send are gone. | Done |
| Permission | `/representative/review/:question_id` as customer | Permission copy. The draft is not shown. | Leave |

Agent and runtime states that exist in the SAD, mapped to the rows above:

| State | User-visible meaning |
|-------|----------------------|
| Running | “Checking your question…” until the automated result; brief disable while a replacement is stored |
| Approval-required | Customer waiting notice; representative proposed item |
| Failed | FR-11 sentence on the customer result |
| Cancelled | Not in the SAD. Omit. |
| Partial | Not in the SAD. Omit. |
| Waiting-for-input | The draft textarea (replacement) and the representative confirm dialog. Both are still the same open item. Confirm remains the same approval action, not a second gate. |

A **proposed** draft is the open representative item, including after a saved replacement. An **executed** send is the Sent item and the customer’s later read of that same stored body. The interface must not present a proposed draft as if it had already been sent. Saving a replacement is not execution.

### 6. Responsive behavior

Viewport sizes to design and later inspect: **360**, **768**, **1280**.

Pointer targets are at least 24px at 360, 768, and 1280. Primary actions are at least 44px at those same widths.

| Viewport | What stacks, hides, or moves | What stays persistent |
|----------|------------------------------|------------------------|
| 360 | Single column. Representative question panel above the draft. Confirm dialog is full width minus 16px. Long draft and source ids wrap. Role label wraps. Save and Approve wrap in the action row. | Primary actions, status banner, validation, the FR-11 sentence, retry alerts, and “No result for this question id.” No horizontal clip of the question or the draft. |
| 768 | Customer measure stays about 40rem, centered. Representative still stacks. Confirm dialog is a centered surface no wider than 40rem. | Same persistent items. |
| 1280 | Customer remains a single centered column (max 40rem). Representative uses two columns: question (16rem) and draft plus actions. Not a dashboard grid. Confirm dialog is a centered surface no wider than 40rem. | Save replacement and Approve and send stay with the draft column. Status banner stays at the top of main. Retry alerts and “No result for this question id.” stay visible. |

Do not hide the waiting notice, the FR-11 sentence, retry alerts, “No result for this question id.”, source references, the draft field, Save replacement, or the approve control at any of these sizes while those controls apply.

### 7. Acceptance criteria

| ID | Criterion | Story | How it is observed |
|----|-----------|-------|--------------------|
| UX-001 | The customer can submit one natural-language question from `/customer` without a second entry path. After a successful submit, the URL is `/customer/questions/:question_id`. | US-001 | Rendered form: one textarea, Submit question. No account-number form. Keyboard: tab to field, type, activate submit. Then the result URL contains that question id. |
| UX-002 | After a supported result, the customer sees the answer and its source references, and does not see an approval call-to-action. | US-002 | ResultAnswer is visible on `/customer/questions/:question_id`. No “waiting” banner. No draft-as-pending copy. |
| UX-003 | While the item is open, the customer sees the waiting notice and does not see the draft, including after a replacement. Refresh of that URL still waits. | US-003, US-004 | Waiting copy is visible on `/customer/questions/:question_id`. Draft body is absent from the DOM of the customer result. |
| UX-004 | On a technical failure that returns a `question_id`, the customer sees exactly “We are facing a technical issue at this point. Check back later.” on `/customer/questions/:question_id`. | US-003 | That sentence is visible. The submitted question, the draft, and Submit are absent. A new question starts at `/customer`. |
| UX-005 | After approval, the customer sees the stored draft as it stands and its source ids, not the waiting notice. **Check for an answer** (or refresh) on the waiting URL is how they get it. If the representative replaced the text, that replacement is what they see. | US-003, US-004 | Activate Check for an answer. Waiting banner is gone. Draft text matches the representative item as last stored. |
| UX-006 | The representative can open one item, read the question and draft, replace the draft body while open, and record approval as send. | US-004 | ApprovalItem shows question, editable draft, sources. Save replacement does not change to Sent. Confirm, then Sent. |
| UX-007 | Proposed and executed are distinct on the representative screen. A saved replacement stays proposed. | US-004 | Before a save: “Proposed. This draft has not been sent.” After a successful save: exactly “Replacement saved. This draft has not been sent.” One banner. Save replacement and Approve and send stay available. After confirm: “Sent,” read-only draft, no save, no approve. |
| UX-008 | The reason set is not shown to the customer or on the representative item. | US-002, US-004 | No “unsupported” / “customer-specific” chips on those surfaces. |
| UX-009 | Empty submit, empty open-item, and empty draft replacement keep the user’s input and name the field to fix. **Submit question** stays available when the question field is empty. | US-001, US-004 | Activate Submit on an empty question: stay on `/customer`, field still empty, “Enter a question before submitting.” Typed value remains on the other two fields. Stored draft unchanged on empty save. |
| UX-010 | Primary task is operable with keyboard only; focus is visible; controls have accessible names. | US-001, US-004 | Tab order through Ask and through the draft field, Save replacement, and Approve and send, including the confirm dialog. |
| UX-011 | A 201st question does not show a capacity refusal. | US-002 | Same checking and result UI as an earlier question. |
| UX-012 | Reject, live lookup, a second approver, edit of sources, and edit of the question are absent, not disabled. | US-004 | Those controls are not in the rendered review page. The draft textarea is present while proposed. |
| UX-013 | An empty or whitespace-only replacement cannot be stored or sent. After Sent, the draft cannot be edited. Text that remains after trim is what is stored or sent. | US-004 | Clear the field, or type only spaces, and activate Save or Approve: validation, still proposed, spaces kept. A sentence with surrounding spaces is stored without those spaces. After Sent, the field is not editable. |
| UX-014 | `SourceList` shows each `source_refs` article id as returned, or “None” when the list is empty. | US-002, US-004 | Source rows match the payload ids. No invented titles. |
| UX-015 | A failed save or a failed approval stays on the proposed page, keeps the typed draft, and does not show Sent. A failed save after a stored replacement keeps the replacement-saved banner. | US-004 | After a failed Replace draft, the alert is “The replacement was not saved. Try again.” and the field still shows what was typed. If a replacement is already stored, the banner stays “Replacement saved. This draft has not been sent.” If none is stored, it stays “Proposed. This draft has not been sent.” After a failed approval whose store succeeded, the alert is “The draft was not sent. Try again.” and the banner says the replacement was saved and has not been sent. **Approve and send** is still available. |
| UX-016 | While Record approval is in flight, the representative cannot edit or send again. | US-004 | After confirm, the dialog is closed. The draft, **Save replacement**, and **Approve and send** are disabled until the call returns. The banner is not Sent. |
| UX-017 | A customer re-read keeps the current result screen until the new read returns. | US-003 | On **Check for an answer** or a refresh of `/customer/questions/:question_id`, the waiting notice, answer, or technical-issue sentence stays visible. **Check for an answer** is disabled. “Checking for an answer…” is visible until the re-read returns. |
| UX-018 | A submit, a re-read, or an Open that fails before a disposition restores the screen already in use and names a retry. It does not show the FR-11 sentence. | US-001, US-003, US-004 | Submit stays on `/customer` with the question and “The question was not submitted. Try again.” Check stays on the waiting, answer, or technical-issue screen, with “Checking for an answer…” gone and “The check did not finish. Try again.” Open stays on `/representative/review` with the id and “The item did not open. Try again.” |
| UX-019 | A customer result URL whose read succeeds with no question shows that the id has no result and a way to ask a question. | US-001 | On `/customer/questions/not-a-real-id`, “No result for this question id.” is visible. “Ask a question” goes to `/customer`. Waiting copy, a draft, **Check for an answer**, and the FR-11 sentence are absent. |

### 8. Prototype (when the surface is new)

- **Hardest screen and why**: Representative review. It is the one human gate, it is irreversible, it must distinguish a proposed draft (including a saved replacement) from a send that actually executed, and it must let the representative replace the body without sending, without showing the reason set.
- **Path**: `project-context/1.define/prototypes/representative-approval.html`
- **States in the file**: Open item (proposed) with editable draft, Save replacement, and confirm dialog; empty-draft validation; save failed before any replacement is stored; save failed after a replacement is stored (banner stays “Replacement saved. This draft has not been sent.”); approval in flight; send failed after a successful store; Sent (executed, read-only). Prototype-control buttons are labeled as not product UI.

## Assumptions and approval

**Approval status**: `approved`

Allowed values: `pending` | `approved` | `approved-with-changes` | `rejected`.  
`@frontend.eng` implements material UI only when status is `approved` or `approved-with-changes`.

Operator recorded `approved` on 2026-11-25 for this FR-13 revision (no requested changes). The earlier 2026-11-25 approval applied to the no-edit contract and is superseded.

- Operator 2026-11-25 (gap 1): after submit, go to `/customer/questions/:question_id`. Refresh of that URL is a later read (CR-17). Empty validation stays on `/customer`.
- Operator 2026-11-25 (gap 2): waiting includes **Check for an answer**, which re-reads this `question_id`. Refresh still works. No interval polling.
- Operator 2026-11-25 (gap 3) and 2026-11-27: after approval, a later customer read returns `disposition=supported` with that same stored draft and `source_refs`. Frontend shows ResultAnswer when `disposition=supported`. SAD §4 now names that disposition. The recorded reason set is not rewritten.
- Operator 2026-11-25 (PRD FR-13 / SAD CR-18): while the item is open, the representative can replace the draft text by hand, and approval sends the text as it stands. Layout in this file: editable textarea, **Save replacement** (does not send), **Approve and send** stores a dirty field then records approval. Empty text cannot be stored. Sources stay read-only article ids.
- Operator 2026-11-27 (failed save or send): stay on the proposed page, show an error, and keep the text in the draft field. If the save in that attempt already succeeded, the banner says the replacement is saved and has not been sent, and **Approve and send** stays available. The page does not show Sent.
- Operator 2026-11-27 (approval in flight): after confirm, close the dialog and disable the draft, **Save replacement**, and **Approve and send** until Record approval returns, including a store of a dirty field in that same attempt. Stay proposed until approval succeeds.
- Operator 2026-11-27 (customer re-read): while **Check for an answer** or a refresh of the result URL is in flight, keep the current screen, disable **Check for an answer**, and show “Checking for an answer…”.
- Operator 2026-11-27 (whitespace): trim the draft before save or send. If nothing remains, reject it like an empty field and keep the spaces in the field. If text remains, store or send the trimmed text.
- Operator 2026-11-27 (saved banner): after a successful save, one banner, exactly “Replacement saved. This draft has not been sent.” **Save replacement** and **Approve and send** stay available. The page is not Sent. Before any replacement is stored, the banner is exactly “Proposed. This draft has not been sent.”
- Operator 2026-11-28 (failed save after a stored replacement): while that save is in flight, and after it fails, the banner stays as it was. A stored “The fee is $15.” keeps “Replacement saved. This draft has not been sent.” when a later “The fee is $20.” does not store. The alert is “The replacement was not saved. Try again.” The field keeps “The fee is $20.” The stored body stays “The fee is $15.”
- Operator 2026-11-28 (request fails before a disposition): leave the screen already in use, turn the in-flight message off, and turn the action back on. Check shows “The check did not finish. Try again.” Submit stays on the form with the question and shows “The question was not submitted. Try again.” Open keeps the id and shows “The item did not open. Try again.” These are not the FR-11 sentence.
- Operator 2026-11-28 (unknown customer question id): a successful read of `/customer/questions/not-a-real-id` shows “No result for this question id.” and “Ask a question”, which links to `/customer`. Waiting, the draft, **Check for an answer**, and the FR-11 sentence are absent.
- Channel is two web routes, not email, phone, or chat. The PRD left channel to this file.
- Waiting-notice wording is the sentence in the state matrix. US-003 left those words to this file.
- A confirm dialog is the same representative approval, not a second gate and not a second approver.
- CSS variables are the token target because `aamad.config.yml` does not name a UI library. `@project.mgr` still chooses the stack in `setup.md`.
- Viewports 360 / 768 / 1280 are this file’s inspect set. The PRD named no device size.
- Operator 2026-11-28 (responsive): pointer targets are at least 24px at 360, 768, and 1280, and primary actions are at least 44px. The confirm dialog is full width minus 16px at 360, and a centered surface no wider than 40rem at 768 and 1280. Retry alerts and “No result for this question id.” stay visible at every width.
- Operator 2026-11-30 (empty submit): **Submit question** stays available when the field is empty. Activating it stays on `/customer`, keeps the empty field, and shows “Enter a question before submitting.” No question starts.
- Operator 2026-11-30 (technical issue): a submit that returns a `question_id` and `disposition=technical_issue` goes to `/customer/questions/:question_id` and shows only the FR-11 sentence. The submitted question and Submit are absent. A new question starts at `/customer`. A submit that never returns a `question_id` stays on the form with “The question was not submitted. Try again.”
- Operator 2026-11-30 (acceptance rows): UX-001 through UX-019 stay the acceptance table. “No approval item for this question id.”, cancel on the confirm dialog, Approve and send of a field that differs from the stored body, and the permission sentence stay in the flow and the state matrix. They are not separate acceptance rows.
- The accessibility baseline in `.cursor/skills/product-design/accessibility.md` is in scope for the primary task. Full WCAG audit and assistive-technology lab testing stay deferred unless the operator asks.
- Operator decision of 2026-11-14, confirmed for this file on 2026-12-01: “Easy to understand” stays intent. No readability score and no readability test.
- Diagram type is flowchart, size `doc-inline` (960×600). Cut from the figure: classify, draft, citation check, daily count, cost, `performance_miss`, representative edit.
- Operator decision of 2026-11-30: this file does not add a claim-in-article pass on the replacement. MP-03 stays on the workflow draft. Approval sends the replacement as written. The representative who records approval is the sender.

## Sources

- `project-context/1.define/prd.md` — FR-01, FR-06, FR-07, FR-08, FR-11, FR-12, FR-13, MD-09, MD-10, §6 Interface Requirements
- `project-context/1.define/sad.md` — Frontend Architecture, Workflow API operations (including Replace draft), CR-07, CR-08, CR-16, CR-17, CR-18
- `project-context/1.define/user-stories/US-001.md`, `US-002.md`, `US-003.md`, `US-004.md`
- Operator decision 2026-11-25: manual edit of the open draft
- `aamad.config.yml` — `project.mode: greenfield`; `ui.design_system_mode` unset → `create`
- `.cursor/templates/ux-template.md`
- `.cursor/skills/product-design/SKILL.md`, `reference.md`, `states.md`, `accessibility.md`

## Open Questions

- Which frontend framework and UI library should `setup.md` record? Tokens above are CSS variables until that choice exists.
- How does the test set customer vs representative role on the two route trees? This file specifies labels and permission copy, not cookies or headers.
- Closed for this file on 2026-11-27: after approval, the customer read is `disposition=supported` with the stored draft and `source_refs`. SAD §4 records that. The recorded reason set stays as it was.
- Closed for this file on 2026-12-01: “Easy to understand” stays intent. No readability score and no readability test. The PRD closed this on 2026-11-14.
- Closed for this file: `source_refs` display is each article id as returned, or “None.” Closed for this file: the representative draft is editable while proposed (FR-13). Operator approved this revision on 2026-11-25.

## Audit

- Persona id: `ux-designer`
- Action: `design-ux` (revision: operator confirmed no readability test)
- Timestamp: 2026-12-01T15:36:00-05:00
- Operator choice: “Easy to understand” stays intent. No readability score.
- Scope honored: the leftover open question. No production frontend. No other UX change.

- Persona id: `ux-designer`
- Action: `design-ux` (revision: operator closed the replacement MP-03 question)
- Timestamp: 2026-11-30T17:51:00-05:00
- Operator choice: MP-03 stays on the workflow draft. Approval sends the replacement as written. The representative who records approval is the sender.
- Scope honored: the sentence that pointed at the PRD open question. No production frontend. No other UX change.

- Persona id: `ux-designer`
- Action: `design-ux`
- Timestamp: 2026-11-30T09:40:00-05:00
- Operator choice: UX-001 through UX-019 stay the acceptance table. The no-item sentence, confirm cancel, Approve and send of a differing field, and the permission sentence stay in the flow and the state matrix.
- Scope honored: UX contract only. No production frontend. No PRD or SAD rewrite.

- Persona id: `ux-designer`
- Action: `design-ux`
- Timestamp: 2026-11-30T09:20:00-05:00
- Operator choice: a submit that returns a `question_id` and `disposition=technical_issue` goes to `/customer/questions/:question_id` and shows only the FR-11 sentence. The submitted question and Submit are absent. A new question starts at `/customer`.
- Scope honored: UX contract only. No production frontend. No PRD or SAD rewrite.

- Persona id: `ux-designer`
- Action: `design-ux`
- Timestamp: 2026-11-30T09:10:00-05:00
- Operator choice: an empty question keeps **Submit question** available. Activating it stays on `/customer`, keeps the empty field, and shows “Enter a question before submitting.” No question starts.
- Scope honored: UX contract only. No production frontend. No PRD or SAD rewrite.

- Persona id: `ux-designer`
- Action: `design-ux`
- Timestamp: 2026-11-28T17:10:00-05:00
- Operator choice: pointer targets are at least 24px at 360, 768, and 1280, and primary actions are at least 44px. The confirm dialog is full width minus 16px at 360, and a centered surface no wider than 40rem at 768 and 1280. Retry alerts and “No result for this question id.” stay visible at every width.
- Scope honored: UX contract only. No production frontend. No PRD or SAD rewrite.

- Persona id: `ux-designer`
- Action: `design-ux`
- Timestamp: 2026-11-28T16:00:00-05:00
- Operator choice: a successful read of a customer question id that does not exist shows “No result for this question id.” and a link, “Ask a question”, to `/customer`. Waiting, the draft, Check for an answer, and the FR-11 sentence stay off that screen.
- Scope honored: UX contract only. No customer prototype. No production frontend. No PRD or SAD rewrite.

- Persona id: `ux-designer`
- Action: `design-ux`
- Timestamp: 2026-11-28T15:50:00-05:00
- Operator choice: a submit, re-read, or Open that fails before a disposition restores the screen already in use and shows a retry alert. The FR-11 sentence stays reserved for `disposition=technical_issue`.
- Scope honored: UX contract only. No customer prototype. No production frontend. No PRD or SAD rewrite.

- Persona id: `ux-designer`
- Action: `design-ux`
- Timestamp: 2026-11-28T15:40:00-05:00
- Operator choice: a failed save after a stored replacement keeps the banner as it was. “Replacement saved. This draft has not been sent.” stays when a later save does not store. The typed field is kept. The stored body is unchanged.
- Scope honored: UX contract and the representative prototype. No production frontend. No PRD or SAD rewrite.

- Persona id: `ux-designer`
- Action: `design-ux`
- Timestamp: 2026-11-27T11:00:00-05:00
- Operator choice: after approval, the customer read is `disposition=supported` with the stored draft and `source_refs`. That value is recorded in the SAD. The open question in this file is closed.
- Scope honored: UX contract note only. The disposition row was written in `sad.md`.

- Persona id: `ux-designer`
- Action: `design-ux`
- Timestamp: 2026-11-27T10:50:00-05:00
- Operator choice: a successful save shows one banner, exactly “Replacement saved. This draft has not been sent.” Save replacement and Approve and send stay available. The page is not Sent.
- Scope honored: UX contract. The representative prototype already used that sentence. No production frontend. No PRD or SAD rewrite.

- Persona id: `ux-designer`
- Action: `design-ux`
- Timestamp: 2026-11-27T10:40:00-05:00
- Operator choice: trim the draft before save or send. Whitespace-only text is rejected like an empty field. Text that remains is stored or sent trimmed.
- Scope honored: UX contract and the representative prototype. No production frontend. No PRD or SAD rewrite.

- Persona id: `ux-designer`
- Action: `design-ux`
- Timestamp: 2026-11-27T10:30:00-05:00
- Operator choice: a customer re-read keeps the current result screen, disables Check for an answer, and shows “Checking for an answer…” until the re-read returns.
- Scope honored: UX contract only. No production frontend. No PRD or SAD rewrite.

- Persona id: `ux-designer`
- Action: `design-ux`
- Timestamp: 2026-11-27T10:20:00-05:00
- Operator choice: while Record approval is in flight, the draft, Save replacement, and Approve and send are disabled, the confirm dialog is closed, and the page stays proposed until approval succeeds.
- Scope honored: UX contract and the representative prototype. No production frontend. No PRD or SAD rewrite.

- Persona id: `ux-designer`
- Action: `design-ux`
- Timestamp: 2026-11-27T10:10:00-05:00
- Operator choice: a failed Replace draft or Record approval stays proposed, keeps the typed draft, and does not show Sent. If that attempt already stored the text, the banner says the replacement is saved and has not been sent.
- Scope honored: UX contract and the representative prototype. No production frontend. No PRD or SAD rewrite.

- Persona id: `ux-designer`
- Action: `design-ux`
- Timestamp: 2026-11-25T11:20:00-05:00
- Approval: operator recorded `approved` for the FR-13 revision (no requested changes).

- Persona id: `ux-designer`
- Action: `design-ux`
- Timestamp: 2026-11-25T11:10:00-05:00
- Revision: FR-13 / MD-10 / CR-18 manual edit of the open draft. Approval was `pending` until the operator recorded `approved`.
- `source_refs`: `SourceList` shows article ids as returned (gap 5 closed in this file).
- Prototype updated: `project-context/1.define/prototypes/representative-approval.html`
- Scope honored: Shape only. No production frontend. No PRD or SAD rewrite.

- Persona id: `ux-designer`
- Action: `design-ux`
- Timestamp: 2026-11-25T10:15:00-05:00
- Gap 3: post-approval later read is `disposition=supported` with the stored draft (operator choice `backend_supported`). SAD §4 still needs that row.
- Gap 2: waiting **Check for an answer** re-reads the same `question_id` (operator choice `check_again`).
- Gap 1: after submit, navigate to `/customer/questions/:question_id` (operator choice `navigate_to_id`).

- Persona id: `ux-designer`
- Action: `design-ux`
- Timestamp: 2026-11-25T09:55:00-05:00
- Approval: operator recorded `approved` (no requested changes). That approval applied to the no-edit contract and does not cover this revision.

- Persona id: `ux-designer`
- Action: `design-ux`
- Timestamp: 2026-11-25T09:45:00-05:00
- Resolved `ui.design_system_mode`: `create` (unset in `aamad.config.yml`; greenfield default)
- Resolved `project.mode`: `greenfield`
- Resolved runtime: not applied. Runtime stays `crewai` in the SAD. This action does not change it.
- Prompt trace: omitted. This artifact is a Define-phase UX contract traced to the PRD and SAD. It is not a production model response.
- Diagram: `project-context/diagrams/ux-designer/customer-visible-flow.html`, `project-context/diagrams/ux-designer/customer-visible-flow.svg`. Type: flowchart. Size: `doc-inline`. diagram-design commit `0b9b10cab3dbf695642fa1a6c4b4f60df9083689`.
- Prototype: `project-context/1.define/prototypes/representative-approval.html`
- Scope honored: Shape only. No production frontend. Approval left `pending`.
