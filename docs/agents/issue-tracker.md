# Issue tracker: Local Markdown

Issues for this repo live as markdown files in `.scratch/`. Specs live in `docs/specs/` (DECISIONS D68).

## Conventions

- One feature per directory: `.scratch/<feature-slug>/`. Feature slug = spec file name = `frontend/src/features/<feature>/` name.
- The spec is `docs/specs/<feature-slug>.md` (not `.scratch/<feature-slug>/spec.md`).
- Implementation issues are one file per ticket at `.scratch/<feature-slug>/issues/<NN>-<slug>.md`, numbered from `01`, never a single combined tickets file.
- Near the top of each issue file:
  - `Status:` triage state (role strings in `triage-labels.md`), or `in-progress` / `done` once work starts.
  - `Labels:` one tier label (`tier:built`, `tier:stubbed`, `tier:designed`) + the feature slug.
  - `Spec:` path to `docs/specs/<feature-slug>.md`.
  - `Decisions:` the D-numbers it implements.
  - `Blocked by:` ticket numbers, if any.
- Comments and conversation history append to the bottom of the file under a `## Comments` heading.
- Branch per ticket: `feat/<feature-slug>-<short-name>` (CLAUDE.md).

## When a skill says "publish to the issue tracker"

- A **spec**: write `docs/specs/<feature-slug>.md`.
- A **ticket**: create a new file under `.scratch/<feature-slug>/issues/` (creating the directory if needed).

## When a skill says "fetch the relevant ticket"

Read the file at the referenced path. The user will normally pass the path or the issue number directly.

## Wayfinding operations

Used by `/wayfinder`. The **map** is a file with one **child** file per ticket.

- **Map**: `.scratch/<effort>/map.md` (the Notes / Decisions-so-far / Fog body).
- **Child ticket**: `.scratch/<effort>/issues/NN-<slug>.md`, numbered from `01`, with the question in the body. A `Type:` line records the ticket type (`research`/`prototype`/`grilling`/`task`); a `Status:` line records `claimed`/`resolved`.
- **Blocking**: a `Blocked by: NN, NN` line near the top. A ticket is unblocked when every file it lists is `resolved`.
- **Frontier**: scan `.scratch/<effort>/issues/` for files that are open, unblocked, and unclaimed; first by number wins.
- **Claim**: set `Status: claimed` and save before any work.
- **Resolve**: append the answer under an `## Answer` heading, set `Status: resolved`, then append a context pointer (gist + link) to the map's Decisions-so-far in `map.md`.
