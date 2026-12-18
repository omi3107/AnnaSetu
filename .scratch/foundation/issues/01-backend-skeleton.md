# 01: Backend skeleton

Status: done
Labels: tier:built, foundation
Spec: `docs/architecture.md` (no spec; foundation)
Decisions: D64, D67, D68
Blocked by: None (can start immediately)

**What to build:** A working Python backend project that later tickets build on: package layout (`domain`, `handlers`, `adapters`, `config`), tooling, and a loader for versioned config files (rules, weights, thresholds) so rule changes are a data edit.

- [x] `uv` project with `ruff` and `pytest` configured; `uv run pytest` and `uv run ruff check` pass in a clean checkout
- [x] Package layout matches `docs/architecture.md` §7; `domain/` imports nothing from AWS (checked by a test or lint rule)
- [x] Config loader reads a versioned file, exposes its version, and fails clearly on a missing or malformed file (unit tested)
- [x] One example unit test and one example integration test (moto) show the test pattern
- [x] README section: how to install and run tests

**Notes:** Ask the user before installing any package not already named in CLAUDE.md or the spec.

## Comments

- 2026-12-18: Done on `feat/foundation-backend-skeleton`. Python 3.12 (Lambda-supported), deps: boto3; dev: pytest, ruff, moto[dynamodb]. Config files are JSON `<name>.json` with a top-level `"version"` string; `load_config(name)` returns `VersionedConfig(name, version, data)` with read-only data. Domain purity enforced by `tests/unit/test_domain_is_pure.py` (AST scan). Integration tests get moto + fake creds + ap-south-1 via autouse fixture in `tests/integration/conftest.py`.
