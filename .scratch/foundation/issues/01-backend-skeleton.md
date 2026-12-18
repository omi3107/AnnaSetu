# 01: Backend skeleton

Status: ready-for-agent
Labels: tier:built, foundation
Spec: `docs/architecture.md` (no spec; foundation)
Decisions: D64, D67, D68
Blocked by: None (can start immediately)

**What to build:** A working Python backend project that later tickets build on: package layout (`domain`, `handlers`, `adapters`, `config`), tooling, and a loader for versioned config files (rules, weights, thresholds) so rule changes are a data edit.

- [ ] `uv` project with `ruff` and `pytest` configured; `uv run pytest` and `uv run ruff check` pass in a clean checkout
- [ ] Package layout matches `docs/architecture.md` §7; `domain/` imports nothing from AWS (checked by a test or lint rule)
- [ ] Config loader reads a versioned file, exposes its version, and fails clearly on a missing or malformed file (unit tested)
- [ ] One example unit test and one example integration test (moto) show the test pattern
- [ ] README section: how to install and run tests

**Notes:** Ask the user before installing any package not already named in CLAUDE.md or the spec.

## Comments
