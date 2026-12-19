# CLAUDE.md — AnnaSetu

Surplus-food rescue PWA for the WeMakeDevs × AWS **Winter Hacks** (submit by 20 Dec 2026, midnight IST).
Donors list leftover food by voice + photo → a Food Safety Engine sets a safe-until time and verdict → matching offers it to verified shelters → volunteers deliver with live tracking → an impact dashboard shows confirmed meals.

## Start of every session
1. Read the newest file in `handoffs/` (current state, next steps).
2. Read `DECISIONS.md` for any feature you touch. It is the source of truth; chat history is not.
3. Check `.scratch/<feature>/` for the ticket you are working on.

## Where things live
| Path | What |
|---|---|
| `DECISIONS.md` | Every product/design decision (D1…), with status and tier |
| `GLOSSARY.md` | Domain terms. Use these exact words in code, docs, UI copy |
| `handoffs/` | Session checkpoints, one file per checkpoint |
| `TRACKER.md` | Build progress per ticket; update after each ticket batch |
| `docs/` | personas, flow, architecture, data model, API |
| `docs/specs/` | One spec per feature (UI states, acceptance criteria, test plan) |
| `docs/adr/` | Architecture decision records for changes made during development |
| `docs/agents/` | Config for the Matt Pocock engineering skills |
| `.scratch/<feature>/` | Local issue tracker: one markdown file per ticket |
| `frontend/` | React + TypeScript + Vite PWA |
| `backend/src/annasetu/` | Python Lambdas: `domain/`, `services/` (use cases, ADR 0003), `handlers/`, `adapters/`, `config/` |
| `infra/` | AWS CDK (Python) |
| `scripts/`, `data/seed/` | Seed loader, volunteer simulator, sample data |

## Scope tiers
Every feature is tagged in `DECISIONS.md` and specs:
- **Built**: works for real in the demo.
- **Stubbed**: real interface and data shape, simplified inside.
- **Designed**: documented and ticketed, not built yet.

Docs cover the whole system. Code covers Built first, then Stubbed, then stretch items in the order in the latest handoff.

## Architecture rules
- `backend/src/annasetu/domain/` is pure Python: food safety, matching, job state machine. It imports nothing from AWS; adapters wrap AWS calls and handlers wire the two.
- Rules, weights, model IDs and thresholds live in `config/` as versioned data, so changing them is a data edit.
- Food safety **notifies, never blocks**: the engine returns a verdict + reasons; the person on that step accepts or rejects with a reason, and everyone on the job is notified. Every decision is written to the audit log with the rules version.
- When information is missing, the engine assumes the worst case and states the reason.
- AI (Bedrock) extracts and suggests; the rules engine and people decide safety.
- Location data is need-to-know per role (D27), enforced server-side.
- All data stays in India: region `ap-south-1`, Bedrock via `in.` inference profiles (Claude Haiku 5.5 main, Claude Opus 5.5 fallback on schema failure or low confidence).

## Stack
- Backend: Python, Lambda, API Gateway (REST + WebSocket), DynamoDB, S3, Step Functions, EventBridge Scheduler, Transcribe, Polly, Bedrock, Location Service, SNS, Cognito.
- Infra: AWS CDK (Python). Frontend hosted on Amplify Hosting.
- Frontend: React + TypeScript + Vite, PWA, MapLibre, react-i18next (Hindi/English).
- UI: Material 3 on mobile, Untitled UI on desktop, sharing one set of design tokens in `frontend/src/design/`.
- Tooling: `uv`, `ruff`, `pytest` for Python; `npm` for the frontend.

## Working style
- Test-first (TDD, pytest) for everything in `domain/`. Integration tests for handlers and adapters.
- Organize frontend code by feature under `frontend/src/features/<feature>/`, matching spec and ticket names.
- Work directly on `main` (only the user and Claude work here). No feature branches or PRs.
- Commit messages: short, imperative, concise.
- Commits are granular, one logical change each (industry standard): split work into separate commits by concern (e.g. scaffold, config, each doc, each feature step), never one big catch-all commit.
- No AI attribution anywhere: no `Co-Authored-By: Claude` lines, no "Generated with Claude Code" in commits, PR bodies or pushes. The user is the only author. Applies to every session and sub-session/subagent.
- Record a new decision in `DECISIONS.md`; record a change to an existing architecture choice as an ADR in `docs/adr/`.
- End a long session by writing a new handoff in `handoffs/`.

## Ask the user first
- Installing packages, CLIs, MCP servers or skills.
- Pushing to GitHub or making the repo public (it must be public before submission).
- Anything that creates AWS resources or costs money.
- Deleting files or data.

## Data and privacy
- Seed shelters come from public DUSIB data: area/sector names, capacity, purpose, approximate coordinates. Store no staff names or phone numbers.
- Women/family/children shelters are sensitive: exact address revealed only after a volunteer accepts.
- Store no Aadhaar numbers. Voice recordings are deleted after 30 days.

## Communication with the user
Very concise, simple words, Markdown. Explain technical terms in easy to understand words and flow, cause the user is learning and not an expert. After work: what changed, how it was verified, what they need to know. Separate verified facts, assumptions and open questions.

## Agent skills

### Issue tracker

Local markdown: tickets in `.scratch/<feature>/issues/`, specs in `docs/specs/`. See `docs/agents/issue-tracker.md`.

### Triage labels

Default five roles (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`) as `Status:` lines. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` + `docs/adr/` at repo root. See `docs/agents/domain.md`.
