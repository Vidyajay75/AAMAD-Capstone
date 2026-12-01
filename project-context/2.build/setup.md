# Setup — Mortgage Servicing Customer Support

## Context & Instructions

This is the Build setup record for the greenfield MVP. It logs the operator’s frontend stack and the environment already named in the SAD. It does not add product requirements, and it does not contain application code.

`*setup-project` created `app/backend/config/` and `project-context/2.build/logs/`. It left `app/frontend/` unchanged. `*install-dependencies` has not installed packages. `*configure-env` has not written `.env.example`.

## 1. Mode and runtime

- **Project mode**: `greenfield` (`aamad.config.yml`).
- **Selected runtime**: `crewai`. `AAMAD_TARGET_RUNTIME` is unset. `aamad.config.yml` sets `runtime.target: crewai`. The adapter default is `crewai`.
- **Backend language**: Python, as the CrewAI adapter consequence. `aamad.config.yml` does not set `language.primary`.
- **Frontend language**: TypeScript.

## 2. Frontend stack

Operator decision of 2026-11-30, recorded in the SAD and in `project-context/1.define/sfs/frontend.md`:

| Choice | Value |
|--------|--------|
| Framework | React |
| Build tool | Vite |
| Language | TypeScript |
| UI library | None |
| Styling | CSS custom properties from `ux.md` §4. No second palette. |
| Viewports | 360, 768, 1280 (`ux.md` §6) |
| Routes | `/customer`, `/customer/questions/:question_id`, `/representative/review`, `/representative/review/:question_id` |

Package versions are pinned in `app/frontend/package-lock.json`: React 19.3.1, React DOM 19.3.1, Vite 7.3.8, TypeScript 5.9.3, and `@vitejs/plugin-react` 5.2.0. The component inventory is `ux.md` §4: `PageShell`, `QuestionForm`, `ResultAnswer`, `ResultWaiting`, `ResultTechnicalIssue`, `OpenItemForm`, `ApprovalItem`, `ApprovalSent`, `SourceList`, `Button`, `StatusBanner`, `ConfirmDialog`.

The frontend talks only to the Workflow API in SAD §4. It does not bind CrewAI, fixtures, or the model provider.

## 3. Backend runtime

From the SAD and `.cursor/rules/adapter-crewai.mdc`. Versions are not pinned. No virtual environment and no `requirements` file exist.

| Control | Value |
|---------|--------|
| Process | Sequential. Hierarchical is not used. |
| Tasks | Classify, then draft, with `Task.context` |
| `output_pydantic` | `ClassifyOutput`, then `DraftOutput` |
| `allow_delegation` | `false` |
| `memory` | `False` |
| `max_retry_limit` | 2 |
| `max_iter` | 6 per model task |
| `max_rpm` | 60 |
| `max_execution_time` | 15 seconds (hang stop) |
| Classify completion cap | 256 tokens (CR-03) |
| Draft completion cap | 1024 tokens (CR-03) |
| Temperature | 0 |
| Model id | `gpt-4o-mini` |
| Credential env var | `OPENAI_API_KEY` |

Crew files named by the SAD, not created by this action: `app/backend/config/agents.yaml`, `app/backend/config/tasks.yaml`, `app/backend/crew.py`. The `app/backend/config/` directory exists. The files do not.

The HTTP layer owns the daily count, citation check, claim check, router, replacement store, approval copy, cost record, and the wait until Record approval. A replacement is not a crew task.

Logs the MVP retains for the test go under `project-context/2.build/logs`. `*setup-project` created that directory. `.gitignore` ignores it.

## 4. Environment variables

Names only. No secret values.

| Name | Use |
|------|-----|
| `OPENAI_API_KEY` | Model credential for the crew. Read from the environment. Never written into prompts, fixtures, logs, or this file. |
| `AAMAD_TARGET_RUNTIME` | Optional. Unset in this session. When unset, resolution is `crewai`. |

`.env.example` is not in the tree. The next `*configure-env` writes the name `OPENAI_API_KEY` there and does not write a value.

Role is distinguished in application code. No customer or employee directory, and no auth secret, is in scope.

Operator decision of 2026-11-30:

| Item | Value |
|------|--------|
| Browser store | `sessionStorage` key `role` |
| Allowed values | `customer`, `representative` |
| Missing value | `customer` |
| API header | `X-Role` on every Workflow API call |
| `customer` | Submit and read a result |
| `representative` | Open, replace, and approve |

A representative test writes `role` in its own browser session before opening `/representative/review`. The same tab keeps the value across refresh. The header shows the role label only.

Operator decision of 2026-11-30 for a missing record: a customer read and an open return HTTP 200. `found: true` is the existing Workflow API body. `found: false` has no `disposition`. On a read, `found` means a question exists. On an open, `found` means an approval item exists. A missing response stays the retry alert. `disposition: technical_issue` stays the only path to the technical-issue sentence.

## 5. Directory scaffold

`*setup-project` on 2026-12-01. No application source was written.

| Path | Action | Why |
|------|--------|-----|
| `app/frontend/` | Vite app | `@frontend.eng` replaced the earlier static files. `package.json` and `package-lock.json` are present. |
| `app/backend/config/` | Created | Directory for the CrewAI YAML named in SAD §2. `agents.yaml` and `tasks.yaml` are not in this directory. |
| `project-context/2.build/logs/` | Created | SAD §4 log directory. `.gitignore` ignores this path, so the directory is local only. |

Not created: `crew.py`, agent YAML, Pydantic models, the Workflow API, a Vite project, `package.json`, a Python requirements file, `.env`, or `.env.example`.

## 6. Actions in this record

- Created `app/backend/config/` (with `.gitkeep`) and `project-context/2.build/logs/`.
- Did not modify the files already in `app/frontend/`.
- Did not create a Vite app, a Python package, crew YAML, or `crew.py`.
- Did not install npm or Python packages.
- Did not write `.env.example`.
- Did not choose a port, a host, or a cloud provider.

## 7. Next for each downstream agent

- **@frontend.eng** — `*develop-fe` has built the React, Vite, and TypeScript app in `app/frontend/` and has not wired the Workflow API. No Playwright visual script exists yet.
- **@backend.eng** — `*develop-be` in `app/backend/` for the sequential CrewAI workflow and the Workflow API in SAD §4. Create `config/agents.yaml`, `config/tasks.yaml`, and `crew.py`. Create `.env.example` with the name `OPENAI_API_KEY`.
- **@integration.eng** — After frontend and backend exist, wire the four routes to that API.
- **@qa.eng** — After integration. Eval criteria are EC-01 through EC-12 in the SAD.
- **@devops.eng** — After the QA gate. Lint, test, and build follow this stack. Port and hosting stay open.

## Sources

- `aamad.config.yml` — `project.mode: greenfield`; `runtime.target: crewai`. `language` and `ui` are unset.
- `project-context/1.define/sad.md` — §2 runtime pins, §3 frontend stack, §4 API and `OPENAI_API_KEY`, §5 hosting left open. Operator stack decision of 2026-11-30.
- `project-context/1.define/sfs/frontend.md` — React, Vite, TypeScript, no UI library.
- `project-context/1.define/ux.md` — routes, components, tokens, viewports. Approval status `approved`.
- `.cursor/rules/adapter-crewai.mdc` — crew files, env names, sequential process.
- `.cursor/skills/visual-regression/reference.md` — where the visual script is recorded once the frontend adds it.

## Assumptions

- This file is the setup record. It is not evidence that packages are installed or that a dev server runs.
- Python is the backend language because the resolved runtime is CrewAI. The config file does not say `language.primary`.
- Node.js is required for Vite. No Node version is sourced. No Python version is sourced.
- Package versions stay unpinned until an install writes a lockfile.
- The Vite app root is `app/frontend` and the CrewAI package root is `app/backend`. The SAD does not name those roots. `app/frontend` was already the only application directory, so the crew package was placed beside it. Correct these roots before `*install-dependencies` if they are wrong.
- The visual-test script name, browser install command, and base URL stay unset until `@frontend.eng` adds Playwright.
- A port is not selected. Vite’s own default is not a project decision.

## Open Questions

- Which Node.js version and which Python version should the install pin?
- What hosting target and port should Deliver use? Inherited from the SAD. This file does not answer it.

Closed by this action on 2026-12-01, as an assumption rather than a SAD requirement:

- Which directory should hold the Vite app, and which should hold the CrewAI package? `app/frontend` and `app/backend`. The SAD names crew files and routes. It does not name these roots.

Closed by the operator on 2026-11-30:

- How does the test set customer versus representative? `sessionStorage` key `role`, values `customer` or `representative`, header `X-Role`. A missing value is `customer`. `customer` may submit and read a result. `representative` may open, replace, and approve.
- Which response means a read or an open completed with no record? HTTP 200 and `found: false`, with no `disposition`. On a read, `found` means a question exists. On an open, `found` means an approval item exists.

## Audit

- Timestamp: 2026-12-01T17:15:00-05:00
- Persona id: `frontend-eng`
- Action: `sync-docs`
- Operator choice: approve all descriptive updates.
- Applied: §2 package versions, §5 `app/frontend/` row, §7 frontend next step.
- Left unchanged: the historical `*setup-project` action lines.
- Prompt trace: omitted. This records the operator’s approval of sentences the frontend change made false.

- Timestamp: 2026-12-01T16:00:55-05:00
- Persona id: `project-mgr`
- Action: `setup-project`
- Resolved runtime: `crewai`. `AAMAD_TARGET_RUNTIME` was unset. `aamad.config.yml` `runtime.target` is `crewai`. The adapter default is `crewai`.
- Created: `app/backend/config/` and `project-context/2.build/logs/`.
- Left unchanged: `app/frontend/` (static HTML, CSS, and JavaScript already present).
- Prompt trace: omitted. This action creates directories. It does not call a model and it does not write a secret.
- Scope honored: directory scaffold and this file. No application code, no dependency install, no `.env.example`, no edit to the PRD, SAD, `ux.md`, or SFS. `*sync-docs` was not run. This change is not application source, runtime config, an env example, or deploy/CI config.

- Timestamp: 2026-12-01T15:56:00-05:00
- Persona id: `project-mgr`
- Action: `document-setup` (revision: operator set the CR-03 completion caps)
- Resolved runtime: `crewai`. Unchanged by this revision.
- Operator choice: Classify 256 completion tokens. Draft 1024 completion tokens. No character cap on the customer question.
- Prompt trace: omitted. This revision copies the SAD decision into the runtime table.
- Scope honored: `setup.md` runtime table. No application scaffold. The SAD was updated in the same decision.

- Timestamp: 2026-11-30T17:29:00-05:00
- Persona id: `project-mgr`
- Action: `document-setup` (revision: operator accepted the missing-record response)
- Resolved runtime: `crewai`. Unchanged by this revision.
- Operator choice: HTTP 200, `found: false`, no `disposition`, when a read has no question or an open has no approval item.
- Prompt trace: omitted. This revision records the operator’s acceptance of the missing-record response.
- Scope honored: `setup.md`, the frontend SFS, and SAD §4. No application scaffold. `ux.md` was not edited.

- Timestamp: 2026-11-30T17:15:00-05:00
- Persona id: `project-mgr`
- Action: `document-setup` (revision: operator accepted the role mechanism)
- Resolved runtime: `crewai`. Unchanged by this revision.
- Operator choice: `sessionStorage` key `role`, header `X-Role`, missing value is `customer`.
- Prompt trace: omitted. This revision records the operator’s acceptance of the role recommendation.
- Scope honored: `setup.md`, the frontend SFS, and the SAD identity lines. No application scaffold. `ux.md` was not edited.

- Timestamp: 2026-11-30T09:29:00-05:00
- Persona id: `project-mgr`
- Action: `document-setup`
- Resolved runtime: `crewai`. `AAMAD_TARGET_RUNTIME` was unset. `aamad.config.yml` `runtime.target` is `crewai`. The adapter default is `crewai`.
- Operator stack: React, Vite, and TypeScript. No UI library.
- Prompt trace: omitted. This file records the SAD, the frontend SFS, and the operator stack decision. It is not a production model response.
- Scope honored: `project-context/2.build/setup.md` only. No application scaffold, no dependency install, no `.env.example`, no edit to the PRD, SAD, `ux.md`, or SFS.
