# Frontend — Mortgage Servicing Customer Support

## Context & Instructions

`*develop-fe` implemented the approved MVP UI in `app/frontend/`. The surfaces are the customer ask and result pages and the representative open and review pages from `ux.md`. The UI does not call a server, CrewAI, or a model. `@integration.eng` replaces the client seam with the Workflow API.

## Stack

Operator decision of 2026-11-30, recorded in `setup.md` and the frontend SFS: React, Vite, and TypeScript. No UI library. Tokens are the CSS custom properties in `ux.md` §4, mapped in `app/frontend/src/styles/tokens.css`. View components do not hard-code hex colors.

| Package | Resolved version |
|---------|------------------|
| react | 19.3.1 |
| react-dom | 19.3.1 |
| vite | 7.3.8 |
| typescript | 5.9.3 |
| @vitejs/plugin-react | 5.2.0 |

`npm run build` runs `tsc --noEmit` and `vite build`. No project port is set. Vite’s own default was used only to render the review.

## Routes and components

| Route | Component |
|-------|-----------|
| `/customer` | `QuestionForm` in `PageShell` |
| `/customer/questions/:question_id` | `ResultAnswer`, `ResultWaiting`, `ResultTechnicalIssue`, or the unknown-id screen |
| `/representative/review` | `OpenItemForm` |
| `/representative/review/:question_id` | `ApprovalItem` or `ApprovalSent` |

Shared pieces: `Button`, `StatusBanner`, `SourceList`, `ConfirmDialog`. `/` redirects to `/customer`.

Role is `sessionStorage` key `role` (`customer` or `representative`). A missing value is `customer`. The header shows “Mortgage customer” or “Support representative”. The wrong role sees the permission sentence and a link to that actor’s entry page. The other role’s question, draft, or answer is not shown. `src/role.ts` `roleHeader()` is the `X-Role` value. The stand-in reads it and does not send HTTP.

## Behavior

- Empty question: stay on `/customer`, keep the field, “Enter a question before submitting.” Submit stays available. Only `""` is empty. The draft trim rule is not applied to the question.
- A non-empty submit shows “Checking your question…”, keeps the question read-only, and disables Submit. A returned `question_id` goes to `/customer/questions/:question_id`.
- `supported` shows the answer, “The answer was delivered.”, and `SourceList`. `waiting` shows the waiting sentence and **Check for an answer**, and does not show a draft. `technical_issue` shows the FR-11 sentence as the heading. “Ask a question” links to `/customer` on the supported, technical-issue, and unknown-id screens.
- A later read keeps the last screen for that id until the read returns, then shows “Checking for an answer…”. On waiting, **Check for an answer** is disabled during that read. There is no polling.
- Empty question id: “Enter a question id.” The typed value stays. A non-empty id is trimmed before Open.
- While the item is open, the banner is “Proposed. This draft has not been sent.” until a replacement is stored in this tab. After a successful save it is “Replacement saved. This draft has not been sent.” Save does not send. **Approve and send** opens one confirm dialog: “The customer will receive this draft as it stands.” Cancel keeps the item proposed. Confirm stores a trimmed field when it differs from the stored body, then records approval. Until that returns, the draft and both actions are disabled and the banner stays as it was.
- Empty or whitespace-only draft: “Enter draft text before saving.” or “Enter draft text before sending.” The spaces stay. Confirm does not open. Text that remains after trim is what is stored, and the field shows that trimmed text.
- After approval the banner is “Sent. The customer has this same draft.” The draft is read-only. Save and Approve are absent.
- `SourceList` prints each `source_refs` string, or “None.” The reason set, cost, `elapsed_ms`, and `performance_miss` are not rendered.
- A request that fails before a disposition restores the screen already in use and shows the retry alert from `ux.md`. The FR-11 sentence is only `disposition=technical_issue`.

Runtime constraint recorded for traceability: responses are non-streaming JSON. There is no streaming UI. A slow result uses the same disposition screen. `performance_miss` is not a screen. A 201st question uses the same screens. The stand-in has no daily cap.

## Client seam

`app/frontend/src/api/client.ts` exports the five SAD §4 operations and currently calls `stand-in.ts`. The stand-in keeps questions in `sessionStorage` key `mscs-stand-in`. It does not call a server. Phrase matches exist only so the screens can be rendered before integration:

- “technical issue” → `technical_issue`
- “my loan”, “my account”, or “my payment” → `waiting`
- otherwise → `supported`
- “no article” → empty `source_refs`
- “two articles” → `SVC-GEN-04` and `SVC-GEN-11`

`window.__mscsStandIn` exposes `armFailure` and `resetStandIn` for a rendered failure check. It is not a product control.

The open response has no field for “a replacement was already stored.” This tab records a successful save and a successful send so a refresh can keep the replacement-saved banner or the Sent screen. A later Open of a sent id is `found: false` in the stand-in. The Sent screen on refresh comes from that tab record, not from a new API field.

## Verification in this action

Rendered in the Cursor browser at `http://127.0.0.1:5173/`. Details and the paths that were not exercised are in `project-context/2.build/ux-review.md`. `npm run build` succeeded. Playwright is not added. Visual regression is **not tested**.

## Sources

- `project-context/1.define/ux.md` — approved 2026-11-25, UX-001 through UX-019
- `project-context/1.define/sad.md` — §3 Frontend Architecture, §4 Workflow API, role decision of 2026-11-30
- `project-context/1.define/sfs/frontend.md`
- `project-context/2.build/setup.md` — React, Vite, TypeScript, no UI library
- `aamad.config.yml` — `project.mode: greenfield`, `runtime.target: crewai`

## Assumptions

- `app/frontend` is the Vite root named in `setup.md`.
- The permission link goes to the actor’s entry page, which is the recovery path in `ux.md` §2. The frontend SFS names the other route. See Open Questions.
- “Opening this item…” is the representative open-in-flight line. `ux.md` does not give that sentence.
- The technical-issue screen includes “Ask a question” so the next action in the state matrix is on the page. The FR-11 sentence is the only status. The submitted question and Submit are absent.
- A question of only spaces is not treated as empty. The trim rule in `ux.md` is for the draft.
- The dialog scrim uses the ink color at 45% opacity. It is not a new brand color.

## Open Questions

- The frontend SFS says a customer on `/representative/*` gets a link to `/representative/review`, and a representative on `/customer` gets a link to `/customer`. Those links return the same permission page. This UI links to the actor’s own entry, as `ux.md` §2 says. `@ux.designer` or `@system.arch` can confirm which sentence stays.
- Should a refresh of an already-replaced item show “Replacement saved…” when the Open body does not say a replacement was stored? This tab remembers its own save. A new tab would show “Proposed…” with the stored draft text.
- Playwright visual regression is not set up. The first baseline waits for operator acceptance of `ux-review.md`.

## Audit

- Persona id: `frontend-eng`
- Action: `develop-fe`
- Timestamp: 2026-12-01T17:05:45-05:00
- Resolved runtime: `crewai` (`AAMAD_TARGET_RUNTIME` unset; `aamad.config.yml` `runtime.target: crewai`). The UI does not bind the crew.
- Stack resolved from the lockfile: React 19.3.1, Vite 7.3.8, TypeScript 5.9.3.
- Prompt trace: omitted. This file records the approved UX contract and the UI that was built. It is not a production model response.
- Doc sync: operator approved all three `setup.md` updates on 2026-12-01T17:15:00-05:00. Applied in that file under `sync-docs`.

- Timestamp: 2026-12-01T17:15:00-05:00
- Persona id: `frontend-eng`
- Action: `sync-docs`
- Operator choice: approve all. Three sentences in `setup.md` were updated. No item was rejected.
