# AnnaSetu

> Wedding-season leftovers → safe, hot meals at night shelters, before they spoil. Built on AWS.


## What it does
1. A caterer, venue or organizer **speaks** what food is left (Hindi / English / Hinglish) and adds photos.
2. AI fills in the listing; a **Food Safety Engine** (based on FSSAI rules) gives a safe-until time and a verdict.
3. **Smart matching** offers the food to verified shelters that need it most and can receive it in time.
4. Volunteers pick up and deliver, tracked live.
5. A public **impact dashboard** shows confirmed meals.

## Repo layout
| Folder | Contents |
|---|---|
| `frontend/` | React + TypeScript PWA |
| `backend/` | Python Lambdas (domain logic, handlers, AWS adapters) |
| `infra/` | AWS CDK app |
| `docs/` | Architecture, data model, API, specs, ADRs |
| `scripts/`, `data/seed/` | Seed data and volunteer simulator |

Decisions: [`DECISIONS.md`](DECISIONS.md) · Terms: `GLOSSARY.md` · Session checkpoints: [`handoffs/`](handoffs/)

## Getting started

### Backend
Needs [`uv`](https://docs.astral.sh/uv/). It installs Python 3.12 and all packages into `backend/.venv`.

```sh
cd backend
uv sync                      # install
uv run pytest                # all tests
uv run pytest tests/unit     # domain + config only (fast)
uv run pytest -m integration # AWS adapter tests, mocked with moto (no AWS account needed)
uv run ruff check            # lint
uv run ruff format           # format
```

- `domain/` is pure Python; a test fails if it imports anything from AWS.
- Rules, weights, model IDs and thresholds are versioned JSON files in `src/annasetu/config/`, read with `load_config("<name>")`. Each file needs a `"version"` string.

## Data sources
- Night shelter locations and capacity: Delhi Urban Shelter Improvement Board (DUSIB), https://www.delhishelterboard.in/occupancy-report/ (occupancy report of 18 Dec 2026; area names, capacity and approximate coordinates only, no staff names or phones). Used for the demo Sites in `data/seed/world.json`.
- Food safety rules: FSSAI (Recovery and Distribution of Surplus Food) Regulations, 2019, and Licensing & Registration Regulations Schedule 4.

## License
MIT. See [`LICENSE`](LICENSE).
