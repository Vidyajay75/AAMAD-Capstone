# UX Review — Mortgage Servicing Customer Support

## Context & Instructions

Rendered-interface review of the MVP surfaces after `*develop-fe`. Visual claims come from the Cursor browser. An LLM critique is not the sole acceptance decision. The earlier review of the Shape prototype is superseded for the product UI.

## Input Requirements

**UX specification**: `project-context/1.define/ux.md` (Approval: `approved`)  
**PRD / stories**: `project-context/1.define/prd.md`; `US-001.md`–`US-004.md`  
**frontend.md**: `project-context/2.build/frontend.md`  
**Renderer**: Cursor browser at `http://127.0.0.1:5173/` (Vite dev server)  
**Viewports inspected**: 360, 768, 1280 (`window.innerWidth` matched each override)

## Review

### 1. Scope

**Exercised**

| Route | State | Viewport |
|-------|-------|----------|
| `/customer` | Empty, empty-submit validation, checking, submit failure before a `question_id` | 360 for the empty ask screen; other states at the browser width before the override |
| `/customer/questions/q-0001` | `supported` | default |
| `/customer/questions/q-0002` | `waiting`, re-read in flight, then `supported` with the stored replacement | 768 for the delivered answer |
| `/customer/questions/q-0003` | `technical_issue` | default |
| `/customer/questions/not-a-real-id` | unknown id | default |
| `/representative/review` | Empty, empty-id validation, open in flight | default |
| `/representative/review/q-0002` | Proposed, save in flight, replacement saved, confirm open, cancel, Sent | 1280 for Sent |
| `/representative/review/not-a-real-id` | no approval item | default |
| `/customer` as representative, `/representative/review` as customer | permission | default |

**Not tested**

- Whitespace-only draft, failed Replace draft, failed Record approval, failed Open, failed re-read
- Empty `source_refs` and two source ids
- Keyboard-only pass through the confirm dialog
- Automated accessibility scan
- Playwright visual regression

Evidence: `project-context/2.build/ux-review-evidence/app-ask-360.png`, `app-answer-768.png`, `app-sent-1280.png`.

### 2. Functional gate

| ID | Route | State | Viewport | Result | Evidence | Notes |
|----|-------|-------|----------|--------|----------|-------|
| F-001 | `/customer` | Empty submit | default | passed | snapshot | Stayed on `/customer`. Alert “Enter a question before submitting.” Submit stayed available. |
| F-002 | `/customer` | Checking, then supported | default | passed | snapshot | “Checking your question…” Then `/customer/questions/q-0001` with the answer and `SVC-GEN-04`. No waiting banner and no approve control. |
| F-003 | `/customer/questions/q-0002` | Waiting | default | passed | snapshot | Waiting sentence visible. Draft body absent. |
| F-004 | `/customer/questions/q-0002` | Re-read in flight, then delivered | 768 | passed | snapshot; `app-answer-768.png` | Waiting stayed, **Check for an answer** disabled, “Checking for an answer…” Then “The fee is $15.” and `SVC-GEN-04`. Waiting banner gone. |
| F-005 | `/customer/questions/q-0003` | Technical issue | default | passed | snapshot | FR-11 sentence visible. Submitted question and Submit absent. |
| F-006 | `/customer` | Submit failed before a `question_id` | default | passed | snapshot | Stayed on `/customer`. Question kept. “The question was not submitted. Try again.” FR-11 sentence absent. |
| F-007 | `/customer/questions/not-a-real-id` | Unknown id | default | passed | snapshot | “No result for this question id.” Link “Ask a question”. Waiting, draft, Check, and FR-11 absent. |
| F-008 | `/representative/review` | Empty id | default | passed | snapshot | “Enter a question id.” Stayed on the form. |
| F-009 | `/representative/review/q-0002` | Proposed, save, cancel, Sent | 1280 for Sent | passed | snapshot; `app-sent-1280.png` | Proposed banner, then “Replacement saved. This draft has not been sent.” Cancel left that banner. Sent is read-only. Save and Approve are absent. |
| F-010 | `/representative/review/not-a-real-id` | No item | default | passed | snapshot | “No approval item for this question id.” Draft absent. |
| F-011 | Both trees | Wrong role | default | passed | snapshot | Permission sentence and a link to the actor’s entry. The other role’s content was absent. |
| F-012 | Review | Failed save, failed send, failed open, failed re-read, whitespace draft | — | not tested | — | Not exercised in this browser pass. |

The reason set string was not in the customer or representative text that was read back.

### 3. Mechanical gate

| ID | Check | Tool | Result | Evidence | Notes |
|----|-------|------|--------|----------|-------|
| M-001 | Keyboard, primary task | manual | not tested | — | Controls are `button`, `textarea`, `input`, and `a`. A Tab pass through Ask, the draft, both actions, and the dialog was not done. |
| M-002 | Visible focus | manual | not tested | CSS `:focus-visible` | Programmatic focus on Submit at 360 reported `outline` `none`, which matches a non-keyboard focus. Keyboard focus was not checked. |
| M-003 | Contrast spot check | computed style not used; tokens inspected in the rendered page | passed | screenshots | Canvas, ink, action, wait, sent, and danger match `ux.md` §4. No contrast calculator was run. |
| M-004 | Target size | `getBoundingClientRect` | passed | 360 | Submit was 44px tall. No horizontal overflow at 360, 768, or 1280. |
| M-005 | Automated a11y scan | — | not tested | — | No scanner was run. |
| M-006 | Visual regression | Playwright Test | not tested | — | No spec and no snapshot directory. `*test-visual` on 2026-12-02 did not run a suite and did not take the first baseline. |

### 3b. Visual regression

- Command: not added
- Browser channel: not installed
- Snapshot directory: none
- Last baseline Audit: none
- Skip rationale: first baseline waits for the operator to accept this review. `ux.md` viewports were inspected in the IDE browser. A matching baseline is not required to record that inspection. `*test-visual` on 2026-12-02 found no spec and did not add one.

### 4. Human judgment gate

| ID | Finding | Route | State | Viewport | User impact | Severity | Resolution | Evidence |
|----|---------|-------|-------|----------|-------------|----------|------------|----------|
| H-001 | No high-severity divergence. The ask page is one column and one action. The answer is prose plus sources. The review page separates the question and the draft. Proposed, replacement-saved, and Sent use the three sentences. | `/customer`, `/customer/questions/q-0002`, `/representative/review/q-0002` | Empty, delivered, Sent | 360, 768, 1280 | The primary task is readable without dashboard or chat chrome. | low | fixed | `app-ask-360.png`, `app-answer-768.png`, `app-sent-1280.png` |

At 1280 the review grid measured `256px 744px` (16rem plus the draft column). The confirm dialog was read open at the pre-override width: “The customer will receive this draft as it stands.” It was not screenshotted at 360.

### 5. Findings

No open high-severity finding. Keyboard operation, the failure paths in F-012, and visual regression stay **not tested**, not passed.

### 6. Remaining limitations

- The stand-in, not the Workflow API, produced the dispositions. Phrase matches are documented in `frontend.md`.
- “Opening this item…” is implementation copy for the open-in-flight state.
- A refresh of Sent uses this tab’s record of the send. The stand-in Open of a sent id is `found: false`.
- Playwright is not set up.

## Sources

- `project-context/1.define/ux.md`
- `project-context/1.define/prd.md`
- `project-context/1.define/user-stories/US-001.md` through `US-004.md`
- `project-context/2.build/frontend.md`
- `project-context/2.build/ux-review-evidence/app-ask-360.png`
- `project-context/2.build/ux-review-evidence/app-answer-768.png`
- `project-context/2.build/ux-review-evidence/app-sent-1280.png`

## Assumptions

- The IDE browser at the three `innerWidth` values is the inspection set from `ux.md` §6.
- Token colors matching the approved values are the contrast spot check. A numeric contrast tool was not run.

## Open Questions

- Will the operator accept this review so the first Playwright baseline can be taken?
- The permission-link difference between `ux.md` and the frontend SFS is recorded in `frontend.md`.

## Audit

- Persona id: `frontend-eng`
- Action: `review-ui` (definition of done for `develop-fe`)
- Timestamp: 2026-12-01T17:05:45-05:00
- Renderer: Cursor browser, Vite dev server `http://127.0.0.1:5173/`
- Viewports: 360, 768, 1280
- Resolved `project.mode`: `greenfield`
- Prompt trace: omitted. This file records what was rendered. It is not a production model response.

- Persona id: `qa-eng`
- Action: `qa` (`*test-visual` included)
- Timestamp: 2026-12-02T19:34:48-05:00
- Visual regression: not tested. No Playwright spec, no snapshot directory, no browser channel. The first baseline was not taken. Human judgment in this file is unchanged. A missing suite is not a pass.

- Persona id: `qa-eng`
- Action: `test-visual`
- Timestamp: 2026-12-02T19:39:07-05:00
- Visual regression: not tested. No command was run. No snapshots were written. Human judgment in this file is unchanged.
