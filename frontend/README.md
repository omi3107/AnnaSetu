# AnnaSetu frontend

React + TypeScript + Vite PWA. Hindi/English. See `docs/architecture.md` §4.1.

## Commands
| | |
|---|---|
| `npm install` | Install dependencies |
| `npm run dev` | Dev server |
| `npm test` | Component and unit tests (Vitest, jsdom) |
| `npm run build` | Type-check + production build (with service worker) |
| `npm run preview` | Serve the build (test PWA install here, not in dev) |

Copy `.env.example` to `.env.local` and set `VITE_API_BASE_URL`.

## Layout
| Path | What |
|---|---|
| `src/app/` | Router, mobile (Material 3) and desktop (Untitled UI) shells, navigation |
| `src/design/` | Design tokens, the only place for colours, spacing, type, breakpoints. Exposed as `--as-*` CSS variables |
| `src/features/<feature>/` | One folder per spec in `docs/specs/` |
| `src/i18n/` | i18next setup, `locales/en.json` + `hi.json`, language switch |
| `src/lib/api/` | REST client: auth token, `X-Active-Role`, `Idempotency-Key`, typed errors |
| `scripts/generate-icons.mjs` | Placeholder PWA icons |

## Rules
- All UI text goes through `t('…')`. Keys are typed (a typo fails `tsc`); `locales.test.ts` fails if `hi` and `en` differ or a used key is missing.
- Style with token variables only (`var(--as-color-primary)`), never raw values.
- `POST` retries must pass the same `idempotencyKey`.
