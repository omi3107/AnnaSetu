# Spec: Accounts and roles

Status: ready-for-agent
Labels: tier:built, accounts-roles
Decisions: D2, D11, D12, D13, D14, D15, D18, D20, D25, D27, D45, D62, D70, D76, D77, D90, D91
Related docs: `docs/personas.md` §1, §3 · `docs/architecture.md` (Auth, security) · `docs/api.md` §2, §9, §12 · `docs/data-model.md` (User, RoleMembership, Donor, Organization, VolunteerProfile)

## Problem Statement

AnnaSetu has five kinds of users with very different jobs, and some people wear two hats (a small NGO's Org Admin is also its Site In-charge). A caterer with food in hand at 11 pm won't wait for a manual approval or remember a password. At the same time, the platform must only let traceable people handle food: Donors with an FSSAI licence (or a named Licensed Caterer), and Volunteers and Site In-charges who belong to a Verified Organization. Location and personal data must be visible only to the role that needs it (D27).

## Solution

One account per person, signed in with an **email one-time code** (no password). An account holds one or more **roles**, each scoped to a Donor, Site or Organization. Each role has its own joining path (D76): Donors and Org Admins sign up themselves; Site In-charges and Volunteers are invited by their Org Admin; Platform Admins are created by the team. The app opens in the last used role. The **role switcher** switches at once to a role that is already set up, and asks for that role's details the first time. Donors can list right after sign-up once their licence number passes the format check. Every request carries the active role, checked on the server.

## Tier

| Part | Tier |
|---|---|
| Email one-time code sign-in, sign-out, 30-day session | Built |
| Profile (name, phone, language, notification prefs) | Built |
| Donor sign-up (Donor Type, business, licence, address, T&C) | Built |
| Role switcher + first-time role details | Built |
| Active role checked server-side (REST + WebSocket) | Built |
| Volunteer profile: vehicle, usual Plates, Availability | Built |
| Hygiene training gate | Stubbed (one screen + flag, D20) |
| Licence check | Stubbed (format only, D15, D70) |
| Platform Admin: list + mark Verified / Suspended | Stubbed (D14) |
| Demo accounts seeded (Orgs Verified, Sites, Volunteers) | Built (D62) |
| Org registration, invites, documents, AI verification (D16), Donor staff (D77), account deletion / export, phone OTP | Designed |

## Personas

- **Donor** (Rajesh): signs up himself; must list fast.
- **Org Admin** (Farah): demo account seeded; in production registers the Organization and invites people.
- **Site In-charge** (Sunita) and **Volunteer** (Arjun): invited; seeded in the demo; complete their own role details on first use.
- **Platform Admin**: created internally; verifies or suspends.
- **Public viewer**: no account.

## User Stories

### Signing in
1. As any user, I want to sign in with a code sent to my email, so that I don't need a password.
2. As any user, I want to stay signed in on my phone for 30 days, so that I'm not asked every night.
3. As any user, I want a clear message if the code is wrong or expired and a "send again" button, so that I'm not stuck.
4. As any user, I want to sign out, so that a shared phone is safe (this also stops push to that device, D90).
5. As a new person, I want signing in with a new email to create my account, so that there's no separate sign-up step.
6. As a public viewer, I want the impact dashboard without signing in, so that I can see the good work (D50).

### Donor sign-up
7. As a new Donor, I want to pick my Donor Type from a short list, so that the app knows what rules apply (D45).
8. As a new Donor, I want to enter my business name and FSSAI number, so that my food traces to a licensed kitchen.
9. As a Function Organizer or a Religious Place without my own FSSAI number, I want to name my Licensed Caterer and their number instead, so that I can still donate legally (D15, D70).
10. As a new Donor, I want an instant error if the number isn't 14 digits, so that I fix typos at once.
11. As a new Donor, I want to set my pickup address by search or by moving a pin, so that Volunteers find me.
12. As a new Donor, I want to read and accept short demo terms, so that I know my responsibilities (D18).
13. As a new Donor, I want to list food right after sign-up, so that tonight's food isn't lost.
14. As a Donor, I want to accept new terms only when they change, before my next listing, so that I'm not asked every time.

### Roles
15. As a person with several roles, I want the app to open in the role I used last, so that I continue where I was.
16. As a person with several roles, I want a switcher in the header, so that I change role in one tap.
17. As a person switching to a role I already set up, I want it to switch at once, so that it's fast.
18. As a person switching to a role for the first time, I want the app to ask that role's details first, so that the role is set up properly.
19. As an invited Site In-charge or Volunteer, I want to see my invited role in the switcher and finish its details there, so that I can start.
20. As any signed-in person, I want "Become a Donor" in the switcher, so that I can add that role myself.
21. As any user, I want each role's home, inbox and map to show only that role's data, so that nothing gets mixed up (D27).
22. As the team, I want every request checked against the active role on the server, so that hiding UI isn't the only protection.

### Volunteer details
23. As a Volunteer, I want to set my vehicle and usual Plates I can carry, so that Claims are prefilled (D88).
24. As a Volunteer, I want a short hygiene training before my first Claim, so that I handle food safely (D20).
25. As a Volunteer, I want an Availability toggle, so that I get alerts only on duty (D25).

### Profile and admin
26. As any user, I want to edit my name, phone and app language, so that my details are right.
27. As any user, I want to turn email and push on or off (D90), so that I control alerts.
28. As a Platform Admin, I want a list of Organizations and Donors with their status, so that I can see who's on the platform.
29. As a Platform Admin, I want to mark an Organization Verified or Suspended, or suspend a Donor, with a Reason, so that only trusted parties take part (D14).
30. As a suspended Donor or a member of a suspended Organization, I want a clear message and no new actions, so that I know what happened.
31. As the team, I want seeded demo accounts for every role, so that the demo runs without live sign-ups (D62).

## Implementation Decisions

### Modules
- **Auth (Cognito)**: user pool with email as username, passwordless email one-time code (Essentials tier), refresh token 30 days, one Cognito group per role. Amplify UI (or a small custom screen) for the code flow.
- **Role access domain module** (pure): `can(active_role, action, resource) → allow | deny(code)` from one permissions table (`docs/personas.md` §3). Used by every handler. `resolve_active_role(user_memberships, header)` → membership or `403 ROLE_NOT_HELD`.
- **Onboarding domain module** (pure): `onboarding_needed(membership)`; validators per role: Donor (Donor Type from config, business name, licence rule per Donor Type, address with coordinates, current terms version), Volunteer (vehicle, usual Plates > 0, training flag), Site In-charge (name, phone or email). `fssai_format_ok(number)` = 14 digits, first digit 1 (licence) or 2 (registration) (D13).
- **Suspension check**: handlers refuse new actions (list, accept, Claim) for a suspended Donor or Organization with `403 SUSPENDED`; running Jobs may finish.
- **Seed loader** (script): creates Cognito users, groups and DynamoDB records from `data/seed/` (D62); no staff names or phones from DUSIB.

### API (`docs/api.md` §2, §9, §12)
- `GET /me`, `PATCH /me` (name, phone, `preferredLanguage`).
- `POST /me/roles/donor` (sign-up), `GET /terms/current`, `POST /me/terms { version }` (added).
- `POST /me/roles/{role}/{scopeId}/onboard` → completes an invited role's details (added; Site In-charge, Volunteer).
- `PATCH /volunteers/me { available, vehicle, capacityPlates }`, `POST /volunteers/me/training-complete` (added).
- `GET /admin/orgs?status=`, `GET /admin/donors?status=` (added), `POST /admin/orgs/{id}/status`, `POST /admin/donors/{id}/status` `{ status: VERIFIED | SUSPENDED, reason }` (Stubbed; replaces Designed `verify` for the demo).
- Header `X-Active-Role: <ROLE>:<scopeId>` on every call; WebSocket `role` query param (D76).

### Data (in `docs/data-model.md`)
- RoleMembership `status`: `INVITED` → `ACTIVE` when onboarding completes (`onboardedAt`); `SUSPENDED` / `REMOVED`.
- Donor adds `status: ACTIVE | SUSPENDED`, `statusReason`.
- User adds `lastActiveRole` (also kept on the device).
- Terms: versioned config file; acceptance stored on the Donor (`termsVersion`, `termsAcceptedAt`).

### Interactions
- Role switch: held + onboarded → switch, reload role data; INVITED or new self sign-up role → onboarding form → switch.
- The active role shows as a chip in the header at all times.
- Address: Amazon Location Places search (India) → map pin, draggable; area name stored for privacy-safe display.

## UI screens and states

Visual design follows the design document when it arrives; this is the content and state outline. Hero styling (D57) only on the sign-in / landing screen.

### Sign-in
| State | Shows |
|---|---|
| Email entry | Email field, "Send code", link to public dashboard |
| Sending | Spinner |
| Code entry | 6 boxes, "Resend" after 30 s, change email |
| Wrong / expired code | Error + resend |
| Too many tries | Wait message (Cognito limit) |
| Signed in | Last used role's home, or role choice if none yet |

### No role yet (new account)
| State | Shows |
|---|---|
| Choose | "Become a Donor" (Built) · "Register an Organization" (Designed: "coming soon") · "I was invited" (shows invited roles) |

### Donor sign-up (steps)
| State | Shows |
|---|---|
| Donor Type | List from config |
| Business | Name; own FSSAI number or "I use a Licensed Caterer" (forced for Function Organizer; offered to Religious Place) |
| Licence invalid | Inline "14 digits, starts with 1 or 2" |
| Address | Search + map pin; "Use my location" |
| Location denied | Search only |
| Terms | Short terms, "I agree" |
| Done | "You can list food now" + "List food" |
| Error | Retry; entered data kept |

### Role switcher
| State | Shows |
|---|---|
| Closed | Active role chip |
| Open | Held roles (with scope name), invited roles ("finish setup"), "Become a Donor" if not one |
| First-time role | That role's onboarding form, then switch |
| Switching | Brief loader |

### Volunteer setup
| State | Shows |
|---|---|
| Details | Vehicle, usual Plates (prefilled by vehicle) |
| Training | One screen of key hygiene rules + "I've read this" |
| Done | Availability toggle |

### Profile and settings
| State | Shows |
|---|---|
| View / edit | Name, phone, language, notification prefs (D90), roles held, sign out |
| Suspended role | Banner with Reason |

### Platform Admin
| State | Shows |
|---|---|
| Lists | Organizations and Donors by status, search |
| Detail | Licence numbers (format result), facilities, history |
| Change status | Verified / Suspended + Reason (Decision-style sheet) |

## Acceptance Criteria

1. **Given** a new email, **when** the user enters the emailed code, **then** an account exists with no roles and the "choose" screen shows.
2. **Given** a wrong code 3 times, **then** an error shows and a new code can be requested; no session is created.
3. **Given** Donor sign-up with FSSAI "12345678901234", address and accepted terms, **then** the Donor role is ACTIVE and `POST /listings` succeeds at once.
4. **Given** FSSAI "3234…" or 13 digits, **then** sign-up returns `400 VALIDATION` with the format message.
5. **Given** Donor Type Function Organizer without a Licensed Caterer, **then** sign-up returns `400 VALIDATION`.
6. **Given** a user with Org Admin (onboarded) and Site In-charge (onboarded), **when** they switch, **then** it switches without a form.
7. **Given** an INVITED Volunteer role, **when** the user switches to it, **then** the Volunteer details and training show first; after completion the role is ACTIVE and active.
8. **Given** a request with `X-Active-Role` for a role the user doesn't hold, **then** `403 ROLE_NOT_HELD`.
9. **Given** a Volunteer role, **when** calling a Site In-charge endpoint, **then** `403`.
10. **Given** a suspended Donor, **then** `POST /listings` returns `403 SUSPENDED` and the app shows the Reason.
11. **Given** new terms version, **then** the Donor must accept before the next listing confirm.
12. **Given** sign-in on a device last used as Site In-charge, **then** the app opens as Site In-charge.
13. **Given** sign-out, **then** tokens are cleared and that device's push subscription is deleted.
14. **Given** the seed loader, **then** every demo role can sign in and Orgs are Verified.

## Testing Decisions

- Test behaviour at the seams, not internals.
- **Seam 1 — domain (TDD, pytest):** `can` (every row of the permissions table), `resolve_active_role`, onboarding validators, `fssai_format_ok`, suspension rules.
- **Seam 2 — API integration (pytest, moto Cognito + DynamoDB):** Donor sign-up, onboarding an invited role, role header checks on REST and WebSocket connect, suspension, terms version gate, admin status changes in the Audit Log.
- **Frontend:** sign-in states, Donor sign-up steps, switcher (held / invited / new), Volunteer setup, settings.
- **Manual:** real email code delivery from Cognito on the demo stage.

## Out of Scope

- Organization registration, invites and documents (D13, D16), Donor staff (D77), account deletion and data export, phone OTP, social sign-in — Designed.
- Headcount and Org Admin overview (`site-ops`); notification behaviour (`notifications`).

## Further Notes

- **To verify:** Cognito passwordless email OTP needs the Essentials tier; check free-tier coverage and email sending limits (Cognito default email may need SES for volume).
- **Risk:** Cognito's built-in email sender has a low daily limit; fine for the demo; production uses SES (D81).
- **Privacy:** store no Aadhaar (D13); collect only what each role needs.
- **Suggested ticket slices:** Cognito pool + passwordless + groups (CDK) · role access table + active-role check · `/me` + profile + language · Donor sign-up API + validators + terms · Donor sign-up UI · role switcher + first-time onboarding · Volunteer setup + training stub · suspension checks · Platform Admin lists + status · seed loader.
