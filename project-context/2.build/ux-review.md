# UX Review — Mortgage Servicing Customer Support

## Context & Instructions

Rendered-interface review against the approved UX contract. Visual claims below come from the Cursor browser on the Shape prototype, not from source inspection alone. An LLM self-rating is not the sole acceptance decision.

## Input Requirements

**UX specification**: `project-context/1.define/ux.md` (Approval: `approved`)  
**PRD / stories**: `project-context/1.define/prd.md`; `US-001.md`–`US-004.md`  
**frontend.md**: N/A — file does not exist. `setup.md` does not exist. No generated application UI.  
**Renderer**: Cursor browser (`http://127.0.0.1:8766/.../representative-approval.html`) plus computed-style and layout measurements  
**Viewports inspected**: 360, 768, 1280 (device metrics override; sizes confirmed with `window.innerWidth`)

## Halt and Report

The greenfield MVP surfaces in `ux.md` (`/customer`, `/customer/questions/:question_id`, `/representative/review`) are not implemented. This review cannot accept the product UI.

**Blockers**

1. No generated frontend, no `frontend.md`, no `setup.md`.
2. The only rendered surface is `project-context/1.define/prototypes/representative-approval.html`.
3. Playwright visual regression is **not tested**. `@ux.designer` does not install Playwright or edit application source.

**Safe retry**

1. `@project.mgr` `*setup-project`.
2. `@frontend.eng` implements the approved `ux.md`.
3. Re-run `@ux.designer` `*review-ui` on the app routes at 360, 768, and 1280.

Do not treat this artifact as MVP UX acceptance.

## Review

### 1. Scope

**Exercised (prototype only)**

| Route stand-in | State | Viewport |
|----------------|-------|----------|
| Prototype of `/representative/review/:question_id` | Proposed (open item) | 360, 768, 1280 |
| Same | Confirm dialog (proposed, not sent) | 1280 |
| Same | Sent (executed), via prototype control | 1280 |

**Not tested**

- `/customer` empty, validation, loading, supported, waiting, technical_issue, permission
- `/customer/questions/:question_id` later read
- `/representative/review` empty and validation
- Missing-item error
- Permission on the wrong role
- Keyboard-only completion of Approve and send (Tab did not move focus in this renderer; the product Approve click is also blocked here as a write action)
- Automated accessibility scan
- Playwright visual snapshots
- 201st-question UI

**Tool**: Cursor browser. **Evidence**: `project-context/2.build/ux-review-evidence/`

### 2. Functional gate

| ID | Route | State | Viewport | Result | Evidence | Notes |
|----|-------|-------|----------|--------|----------|-------|
| F-001 | `/customer` | empty / submit | — | not tested | — | No app. UX-001 |
| F-002 | `/customer` | supported | — | not tested | — | No app. UX-002 |
| F-003 | `/customer` | waiting | — | not tested | — | No app. UX-003 |
| F-004 | `/customer` | technical_issue | — | not tested | — | No app. UX-004 |
| F-005 | `/customer` | after approval | — | not tested | — | No app. UX-005 |
| F-006 | prototype review | proposed + confirm | 1280 | passed | `review-1280-proposed.png`, `review-1280-confirm.png` | Question, draft, sources, role label. Confirm names sender and no undo. Native Approve click not exercised (tool block); dialog opened with `showModal`. |
| F-007 | prototype review | sent | 1280 | failed | `review-1280-sent.png` | Banner changes to Sent, sent note appears, but **Approve and send remains visible**. `.actions { display: flex }` overrides `[hidden]`. UX-007 |
| F-008 | prototype review | proposed | 1280 | passed | computed `reasonHits: []` | No reason-set chips. UX-008 |
| F-009 | `/customer`, `/representative/review` | validation | — | not tested | — | No forms. UX-009 |
| F-010 | prototype review | keyboard | 1280 | not tested | Tab stayed on `body` | UX-010. CSS has `:focus-visible`; keyboard origin was not demonstrated. |
| F-011 | `/customer` | 201st question | — | not tested | — | UX-011 |
| F-012 | prototype review | proposed | 1280 | passed | no Reject / Edit / lookup controls | UX-012 |

### 3. Mechanical gate

| ID | Check | Tool | Result | Evidence | Notes |
|----|-------|------|--------|----------|-------|
| M-001 | Keyboard, primary task | manual (Cursor browser) | not tested | Tab did not leave `body` | Not a pass. Re-test on the implemented app. |
| M-002 | Visible focus | manual | not tested | `:focus-visible { outline: 2px solid #1d4ed8 }` is in the prototype; scripted `focus()` did not paint it | Keyboard-origin focus not observed. |
| M-003 | Contrast spot check | computed styles + WCAG ratio | passed | wait banner `rgb(146, 64, 14)` on `rgb(255, 247, 237)` = 6.68:1; token pairs ink/canvas 16.18, muted/surface 7.63, action-ink/action 6.7, sent 6.81 | Spot check only. Not a WCAG audit. |
| M-004 | Target size | bounding box | passed | Approve 164×44 CSS px at 360/768/1280 | Prototype-bar buttons are test chrome, not product. |
| M-005 | Automated a11y scan | — | not tested | — | No axe or equivalent run. |
| M-006 | Visual regression | Playwright Test | not tested | no spec, no snapshot dir | No generated app. `@ux.designer` does not add Playwright. |

### 3b. Visual regression

- Command: none
- Browser channel and viewports: n/a
- Snapshot directory: n/a
- Last baseline Audit: none
- **Skip rationale**: no generated MVP UI. First baseline waits for Human judgment on the implemented app with no open high-severity findings, then `@frontend.eng` scaffolds specs.

### 4. Human judgment gate

| ID | Finding | Route | State | Viewport | User impact | Severity | Resolution | Evidence |
|----|---------|-------|-------|----------|-------------|----------|------------|----------|
| H-001 | Approve and send stays on screen after Sent. `[hidden]` is overridden by `display: flex` on `.actions`. Proposed vs executed is not visually exclusive. | prototype review | sent | 1280 | Representative can treat an executed send as still proposed and activate Approve again. | high | open | `ux-review-evidence/review-1280-sent.png`; `actionHidden: true` while `offsetParent` still set |
| H-002 | “Sources” sits in the same uppercase label style as the section title and runs against the draft body. | prototype review | proposed | 768, 1280 | Source list is easy to miss. | medium | open | `review-768-proposed.png`, `review-1280-proposed.png` |
| H-003 | At 768, Approve is in normal flow, not a persistent bar. `ux.md` asks the primary action to stay persistent at 768 as at 360. | prototype review | proposed | 768 | Long draft pushes send below the fold. | medium | open | `review-768-proposed.png`; `position: static` |
| H-004 | Confirm dialog and page both expose a control named “Approve and send”. | prototype review | confirm | 1280 | Duplicate name while the dialog is open. | medium | open | `review-1280-confirm.png` |
| H-005 | Two-column review at 1280, stacked at 768/360, letter-like density, no chat or dashboard chrome. Matches visual direction. | prototype review | proposed | 360, 768, 1280 | Intended representative task is readable. | low | accepted | all evidence PNGs; `gridTemplateColumns` 256px 696px at 1280, single column at 768/360 |
| H-006 | Prototype control bar is extra chrome. It is labeled “not product UI”. | prototype | all | all | Fine for Shape. Must not ship. | low | accepted | `review-1280-proposed.png` |

### 5. Findings

1. **H-001 / F-007 — high — open.** Prototype review, sent, 1280. Approve remains visible after Sent. Evidence: `project-context/2.build/ux-review-evidence/review-1280-sent.png`. Impact: executed send is not distinct from proposed. Resolution for `@frontend.eng`: hide or remove the approve control with a rule that wins over `display: flex` (for example `[hidden] { display: none !important }` or do not keep the node in the tree).
2. **H-002 — medium — open.** Sources heading density. Evidence: `review-768-proposed.png`. Give Sources a block heading and space above the list.
3. **H-003 — medium — open.** 768 persistence. Keep Approve in view at 768, not only below 768px.
4. **H-004 — medium — open.** Unique accessible name on the dialog’s confirm control (for example “Confirm and send”).
5. Customer happy path, waiting, FR-11, open-by-id, permission, validation, keyboard, visual regression — **not tested**. Do not collapse these to passed.

### 6. Remaining limitations

- This increment has no implemented UI to accept.
- Open prototype findings H-001 through H-004 should not be copied into production.
- H-005 and H-006 are accepted for the prototype only.
- Checks recorded as **not tested**: F-001–F-005, F-009–F-011, M-001, M-002, M-005, M-006.
- No brownfield surfaces.

## Sources

- `project-context/1.define/ux.md`
- `project-context/1.define/prd.md`
- `project-context/1.define/user-stories/US-001.md`–`US-004.md`
- `project-context/1.define/prototypes/representative-approval.html`
- `project-context/2.build/ux-review-evidence/review-1280-proposed.png`
- `project-context/2.build/ux-review-evidence/review-1280-sent.png`
- `project-context/2.build/ux-review-evidence/review-1280-confirm.png`
- `project-context/2.build/ux-review-evidence/review-768-proposed.png`
- `project-context/2.build/ux-review-evidence/review-360-proposed.png`
- `.cursor/skills/product-design/SKILL.md`, `reference.md`, `accessibility.md`
- `.cursor/skills/visual-regression/SKILL.md`

## Assumptions

- Reviewing the Shape prototype is the only honest rendered check until Build exists. It is not a substitute for reviewing `/customer` and `/representative/review`.
- Screenshot frames from the IDE browser can crop a 1280 layout; overflow claims used `scrollWidth` / `clientWidth`, not the crop. Draft `scrollWidth` equaled `clientWidth` (646px) at 1280.
- Contrast spot check used live computed colors for the wait banner and specified token pairs for the rest.
- `frontend.md` skip rationale: the file is absent because Setup and Frontend have not run.

## Open Questions

- When should `*review-ui` be re-run: immediately after `*develop-fe`, or after Integration wires live dispositions?
- Should H-001 be fixed in the prototype before Frontend copies it, or only in the app?

## Audit

- Persona id: `ux-designer`
- Action: `review-ui`
- Timestamp: 2026-11-25T09:52:00-05:00
- Renderer: Cursor browser
- Viewports: 360, 768, 1280
- Resolved `project.mode`: `greenfield`
- Resolved `ui.design_system_mode`: `create`
- Prompt trace: omitted. This is a review record, not a production model response.
- Visual regression: **not tested** (no generated app).
- Scope honored: Review only. No production frontend edits. Prototype not patched in this action.
